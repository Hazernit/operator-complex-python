"""Build a native portable ZIP from either operator-complex source track.

Install PyInstaller and PySide6 into a clean environment on the target OS.
This script never publishes or modifies a Git tag or release.
"""
from __future__ import annotations

import argparse
import hashlib
from importlib.util import find_spec
import json
import os
from pathlib import Path
import plistlib
import platform
import re
import tarfile
import shutil
import subprocess
import sys
import tomllib
import zipfile

TOOLS = Path(__file__).resolve().parent
TRACKS = {
    "technical": ("OperatorComplex", "ru.operatorcomplex.desktop"),
    "new-interface": ("OperatorComplexNewInterface", "ru.operatorcomplex.newinterface"),
}


def run(command: list[str], *, cwd: Path | None = None) -> None:
    print("+", " ".join(map(str, command)), flush=True)
    subprocess.run(command, check=True, cwd=cwd)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--edition", required=True, choices=TRACKS)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--with-recordings", action="store_true", help="Bundle the built React panel and Qt WebEngine")
    args = parser.parse_args()

    if not re.fullmatch(r"v\d+\.\d+\.\d+-(?:beta\.\d+|dev\.\d{8}T\d{6}Z\.r\d+\.a\d+\.[0-9a-f]{12})", args.tag):
        parser.error("tag must be a versioned beta or timestamped dev tag")
    if not (len(args.source_sha) == 40 and all(c in "0123456789abcdef" for c in args.source_sha)):
        parser.error("source-sha must be a full lowercase Git commit SHA")

    source = args.source.resolve(strict=True)
    version = args.tag[1:].split("-", 1)[0]
    if "-dev." in args.tag:
        project_version = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
        if version != project_version:
            parser.error(f"DEV tag version {version} does not match pyproject.toml ({project_version})")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    for required in ("operator_stub/__main__.py", "config/demo_platforms.json", "examples/lidar-room.txt"):
        if not (source / required).is_file():
            parser.error(f"Missing required source file: {source / required}")

    os_name = platform.system()
    arch = platform.machine().lower()
    if os_name not in ("Windows", "Darwin", "Linux"):
        parser.error(f"Unsupported packaging OS: {os_name}")
    if os_name == "Linux" and arch not in ("x86_64", "amd64"):
        parser.error(f"Linux x64 required, got {arch}")
    if os_name == "Windows" and arch not in ("amd64", "x86_64"):
        parser.error(f"Windows x64 required, got {arch}")
    if os_name == "Darwin" and arch not in ("arm64", "aarch64"):
        parser.error(f"macOS Apple Silicon required, got {arch}")

    exe_name, bundle_id = TRACKS[args.edition]
    staging = out / "_staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir()
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--windowed", "--onedir", "--name", exe_name,
        "--distpath", str(staging / "dist"),
        "--workpath", str(staging / "build"),
        "--specpath", str(staging / "spec"),
        "--paths", str(source),
        "--add-data", f"{source / 'config'}{os.pathsep}config",
        "--add-data", f"{source / 'examples'}{os.pathsep}examples",
        "--hidden-import", "PySide6.QtTest",
    ]
    fleet = ("fleet_lesson.py", "fleet_scene.py", "fleet_stream.py", "fleet_models.json")
    include_fleet = args.edition == "new-interface" and (source / "simulation/gazebo/fleet_lesson.py").is_file()
    if include_fleet:
        for name in fleet:
            command.extend(["--add-data", f"{source / 'simulation/gazebo' / name}{os.pathsep}simulation/gazebo"])
    if (source / "backend/desktop_demo.py").is_file() and args.edition == "new-interface":
        command.extend(["--collect-submodules", "uvicorn"])
        catalog = source / "backend/demo-recordings.json"
        if catalog.is_file():
            command.extend(["--add-data", f"{catalog}{os.pathsep}backend"])
    if args.with_recordings:
        web = source / "frontend" / "web" / "dist"
        if not (web / "index.html").is_file() or not (web / "assets").is_dir():
            parser.error("--with-recordings requires the production build in frontend/web/dist")
        if not find_spec("PySide6") or not find_spec("PySide6.QtWebEngineWidgets"):
            parser.error("--with-recordings requires the project's [webengine] extra")
        command.extend(["--add-data", f"{web}{os.pathsep}frontend/web/dist"])
    else:
        command.extend(["--exclude-module", "PySide6.QtWebEngineCore",
                        "--exclude-module", "PySide6.QtWebEngineWidgets"])
    if os_name == "Darwin":
        command.extend(["--osx-bundle-identifier", bundle_id])
    command.append(str(TOOLS / "desktop_release_entry.py"))
    run(command)

    release_info = {"edition": args.edition, "version": version, "release_tag": args.tag, "source_commit": args.source_sha,
                    "built_on": os_name, "architecture": arch, "unsigned_beta": True}
    platform_name = {"Windows": "Windows-x64", "Darwin": "macOS-arm64", "Linux": "Linux-x64"}[os_name]
    extension = "tar.gz" if os_name == "Linux" else "zip"
    release_name = f"OperatorComplex-{args.tag}-{args.edition}-{platform_name}.{extension}"
    result_zip = out / release_name

    if os_name == "Windows":
        folder = staging / "dist" / exe_name
        exe = folder / f"{exe_name}.exe"
        if not exe.is_file():
            raise RuntimeError(f"PyInstaller executable missing: {exe}")
        start = folder / f"Start-{exe_name}.bat"
        start.write_bytes((f'@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
            f'"%~dp0{exe_name}.exe" %*\r\nset "CODE=%ERRORLEVEL%"\r\n'
            f'if not "%CODE%"=="0" pause\r\nexit /b %CODE%\r\n').encode("ascii"))
        (folder / "RELEASE_INFO.json").write_text(json.dumps(release_info, indent=2) + "\n", encoding="utf-8")
        # The application is a folder, not a standalone EXE: its _internal/ Qt DLLs are required.
        with zipfile.ZipFile(result_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for file in sorted(folder.rglob("*")):
                if file.is_file():
                    z.write(file, arcname=f"{exe_name}/{file.relative_to(folder).as_posix()}")
    elif os_name == "Linux":
        folder = staging / "dist" / exe_name
        executable = folder / exe_name
        if not executable.is_file() or not os.access(executable, os.X_OK):
            raise RuntimeError(f"Linux executable missing or not executable: {executable}")
        if include_fleet:
            assets = [exe_name, "_internal/config/demo_platforms.json",
                      *(f"_internal/simulation/gazebo/{name}" for name in fleet)]
            release_info["runtime_assets"] = {
                name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in assets
            }
        (folder / "RELEASE_INFO.json").write_text(json.dumps(release_info, indent=2) + "\n", encoding="utf-8")
        # tar preserves executable bits and PyInstaller symbolic links.
        with tarfile.open(result_zip, "w:gz", dereference=False) as archive:
            archive.add(folder, arcname=exe_name)
    else:
        bundle = staging / "dist" / f"{exe_name}.app"
        macos_exe = bundle / "Contents" / "MacOS" / exe_name
        if not macos_exe.is_file():
            raise RuntimeError(f"PyInstaller .app executable missing: {macos_exe}")
        resources = bundle / "Contents" / "Resources"
        (resources / "RELEASE_INFO.json").write_text(json.dumps(release_info, indent=2) + "\n", encoding="utf-8")
        info_path = bundle / "Contents" / "Info.plist"
        with info_path.open("rb") as stream:
            info = plistlib.load(stream)
        info.update(CFBundleShortVersionString=version, CFBundleVersion=version,
                    CFBundleIdentifier=bundle_id, CFBundleName=exe_name)
        with info_path.open("wb") as stream:
            plistlib.dump(info, stream)
        # Ad-hoc signature: not a Developer ID signature and not notarization.
        run(["codesign", "--force", "--deep", "--sign", "-", str(bundle)])
        run(["codesign", "--verify", "--deep", str(bundle)])
        run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(bundle), str(result_zip)])

    if not result_zip.is_file() or not result_zip.stat().st_size:
        raise RuntimeError("Release artifact is missing or empty")
    if os_name == "Linux":
        with tarfile.open(result_zip, "r:gz") as archive:
            if not archive.getmembers():
                raise RuntimeError("Empty tar archive")
    else:
        with zipfile.ZipFile(result_zip) as z:
            if z.testzip():
                raise RuntimeError("ZIP CRC verification failed")
    digest = hashlib.file_digest(result_zip.open("rb"), "sha256").hexdigest()
    print(json.dumps({"artifact": str(result_zip), "bytes": result_zip.stat().st_size,
                      "sha256": digest, "edition": args.edition, "tag": args.tag}, indent=2), flush=True)


if __name__ == "__main__":
    main()
