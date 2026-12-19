"""Combine a verified Desktop and Launcher DEV pair into an Ubuntu 24.04 DEB."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile

if __package__:
    from . import release_preflight as release
else:
    import release_preflight as release


TARGET = "Linux-x64"
DESKTOP = "OperatorComplexNewInterface"
RESOURCES = Path(__file__).resolve().parents[1] / "installer/linux"
PACKAGE = "operator-complex"
DEPENDENCIES = (
    "libc6 (>= 2.39), libgcc-s1, libstdc++6, libicu74, libssl3t64, libkrb5-3, zlib1g, "
    "libfontconfig1, libdbus-1-3, libegl1, libgl1, libopengl0, libdrm2, libx11-6, "
    "libx11-xcb1, libxext6, libxi6, libxrandr2, libxcursor1, libxrender1, libxcb1, "
    "libxkbcommon-x11-0, libwayland-client0, libwayland-cursor0, libwayland-egl1"
)


def checksums(path: Path) -> dict[str, str]:
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.+-]+)", line)
        if not match or match[2] in result:
            raise ValueError(f"{path.name}: invalid or duplicate checksum entry")
        result[match[2]] = match[1]
    return result


def extract(archive: Path, expected: str | None, target: Path, component: str) -> None:
    # Each input gets a private root, independent even if a link targets its sibling.
    with tempfile.TemporaryDirectory(dir=target.parent) as temp, archive.open("rb") as stream:
        if not expected or hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Missing or incorrect SHA-256 for {archive.name}")
        stream.seek(0)
        seen = set()
        total = 0
        with tarfile.open(fileobj=stream, mode="r:gz") as source:
            for member in source:
                name = PurePosixPath(member.name)
                if (not name.parts or name.parts[0] != component or ".." in name.parts
                        or name in seen or not (member.isfile() or member.isdir() or member.issym())):
                    raise ValueError(f"Unexpected archive member: {member.name}")
                seen.add(name)
                total += member.size
                if len(seen) > 25_000 or total > 2 * 1024**3:
                    raise ValueError("Component exceeds the Desktop DEV archive limits")
                source.extract(member, temp, filter="data")
        root = Path(temp) / component
        if root.is_symlink() or not root.is_dir():
            raise ValueError(f"Missing component directory: {component}")
        for path in root.rglob("*"):
            if path.is_symlink():
                if not path.resolve(strict=True).is_relative_to(root) or not path.is_file():
                    raise ValueError(f"Invalid component link: {path.name}")
        root.rename(target / component)


def verify_bundle(bundle: Path, tag: str, version: str, launcher_version: str) -> None:
    desktop = bundle / DESKTOP
    launcher = bundle / "launcher"
    info = json.loads((desktop / "RELEASE_INFO.json").read_text(encoding="utf-8"))
    sha = info.get("source_commit")
    if (info.get("edition") != "new-interface" or info.get("version") != version
            or info.get("release_tag") != tag or info.get("built_on") != "Linux"
            or info.get("architecture") not in {"x86_64", "amd64"}
            or not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{40}", sha)
            or not tag.endswith("." + sha[:12])):
        raise ValueError("Desktop metadata does not match the requested Linux DEV release")
    expected = {"component": "launcher", "version": launcher_version, "tag": tag, "target": TARGET}
    if json.loads((launcher / "RELEASE_INFO.json").read_text(encoding="utf-8")) != expected:
        raise ValueError("Launcher metadata does not match the requested Linux DEV release")
    manifest = json.loads((launcher / "launcher.manifest.json").read_text(encoding="utf-8"))
    if manifest.get("version") != version:
        raise ValueError("Launcher manifest targets another Desktop version")
    for entry in (desktop / DESKTOP, launcher / "OperatorComplex.Launcher"):
        if entry.is_symlink() or not entry.is_file() or not entry.stat().st_mode & 0o100:
            raise ValueError(f"Missing executable: {entry.name}")
        with entry.open("rb") as stream:
            header = stream.read(20)
        if header[:6] != b"\x7fELF\x02\x01" or header[18:20] != b"\x3e\x00":
            raise ValueError(f"Expected an x86-64 ELF binary: {entry.name}")
    for path in ("config/demo_platforms.json", "examples/lidar-room.txt",
                 "examples/sonar-route.txt", "examples/mixed-route.txt", "libxcb-cursor.so.0"):
        if not (desktop / "_internal" / path).is_file():
            raise ValueError(f"Missing Desktop resource: {path}")


def build(packages: Path, tag: str, out: Path) -> Path:
    if release.native_platform() != TARGET:
        raise ValueError("Build on Ubuntu 24.04 x64 with dpkg-deb")
    plan = release.plan(tag)
    launcher = next(c for c in plan["components"] if c["component"] == "launcher")
    version = plan["version"]
    deb_version = tag[1:].replace("-dev.", "~dev.")
    timestamp = dt.datetime.strptime(tag.split("-dev.")[1].split(".")[0], "%Y%m%dT%H%M%SZ")
    epoch = int(timestamp.replace(tzinfo=dt.timezone.utc).timestamp())
    sums = checksums(packages / "SHA256SUMS.txt")
    out.mkdir(parents=True, exist_ok=True)
    artifact = out / f"OperatorComplex-{tag}-desktop-installer-Linux-x64.deb"
    digest = artifact.with_suffix(".deb.sha256")
    if artifact.exists() or digest.exists():
        raise FileExistsError(f"Use an empty output directory for {artifact.name}")
    with tempfile.TemporaryDirectory(dir=out) as temp:
        root = Path(temp) / "root"
        bundle = root / "opt" / PACKAGE
        bundle.mkdir(parents=True)
        for folder, name in (
            (DESKTOP, release.filename(tag, "new-interface", TARGET)),
            ("launcher", release.filename(tag, "launcher", TARGET, launcher["version"])),
        ):
            extract(packages / name, sums.get(name), bundle, folder)
        verify_bundle(bundle, tag, version, launcher["version"])
        for suffix, directory in (("desktop", "applications"), ("svg", "icons/hicolor/scalable/apps")):
            folder = root / "usr/share" / directory
            folder.mkdir(parents=True)
            shutil.copyfile(RESOURCES / f"{PACKAGE}.{suffix}", folder / f"{PACKAGE}.{suffix}")
        size = sum((p.lstat().st_size + 1023) // 1024 for p in root.rglob("*"))
        control = root / "DEBIAN/control"
        control.parent.mkdir()
        control.write_text(
            f"Package: {PACKAGE}\nVersion: {deb_version}\nArchitecture: amd64\n"
            "Section: education\nPriority: optional\n"
            "Maintainer: Hazernit <40500293+Hazernit@users.noreply.github.com>\n"
            "Homepage: https://github.com/Hazernit/operator-complex-python\n"
            f"Installed-Size: {size}\nDepends: {DEPENDENCIES}\n"
            "Description: Operator Complex desktop training simulator (DEV)\n"
            " Local virtual platforms and recorded data with the bundled Launcher.\n"
            " No physical devices or additional simulation services are required.\n",
            encoding="utf-8",
        )
        for path in root.rglob("*"):
            if not path.is_symlink():
                path.chmod(0o755 if path.is_dir() or path.stat().st_mode & 0o100 else 0o644)
        staged = Path(temp) / artifact.name
        subprocess.run(["dpkg-deb", "--root-owner-group", "-Zzstd", "--build", root, staged],
                       env=dict(os.environ, SOURCE_DATE_EPOCH=str(epoch)), check=True, timeout=300)
        with staged.open("rb") as stream:
            sha = hashlib.file_digest(stream, "sha256").hexdigest()
        # Hard-linking a complete file cannot replace an existing release.
        os.link(staged, artifact)
        with digest.open("x", encoding="ascii") as stream:
            stream.write(f"{sha}  {artifact.name}\n")
        return artifact


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(build(args.packages, args.tag, args.out))
    except (ValueError, OSError, tarfile.TarError, subprocess.SubprocessError) as error:
        parser.exit(1, f"DEB build failed: {error}\n")
