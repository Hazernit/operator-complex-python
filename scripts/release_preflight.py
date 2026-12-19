"""Release contract: discover real components, plan exact assets, build and verify them."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tomllib
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = {"Windows-x64": "win-x64", "macOS-arm64": "osx-arm64", "Linux-x64": "linux-x64"}
VERSION = re.compile(r"\d+\.\d+\.\d+")
COMPONENT = re.compile(r"[a-z][a-z0-9-]*")
TAG = re.compile(r"v\d+\.\d+\.\d+-dev\.\d{8}T\d{6}Z\.r\d+\.a\d+\.[0-9a-f]{12}")
AREAS = ("launcher", "installer", "backend", "frontend", "adapters", "simulation", "infrastructure")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked_path(value, base=ROOT):
    require(isinstance(value, str) and value, "Provide a nonempty relative path")
    path = (base / value).resolve()
    require(path.is_relative_to(base.resolve()), f"Path escapes component directory: {value}")
    return path


def native_platform():
    arch = platform.machine().lower()
    return {("Windows", "amd64"): "Windows-x64", ("Windows", "x86_64"): "Windows-x64",
            ("Darwin", "arm64"): "macOS-arm64", ("Linux", "x86_64"): "Linux-x64"}.get((platform.system(), arch))


def runtime_version():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    require(isinstance(version, str) and VERSION.fullmatch(version), "pyproject.toml: project.version must be X.Y.Z")
    for path in ("operator_stub/__main__.py", "frontend/__main__.py", "frontend/desktop/design.py",
                 "scripts/package_desktop.py", "scripts/desktop_release_entry.py",
                 "config/demo_platforms.json", "examples/lidar-room.txt", "examples/sonar-route.txt", "examples/mixed-route.txt"):
        require((ROOT / path).is_file(), f"Python runtime: restore missing required file {path}")
    return version


def commands(value, field):
    require(isinstance(value, list) and value and all(isinstance(cmd, list) and cmd and
            all(isinstance(x, str) and x for x in cmd) for cmd in value), f"{field}: use nonempty arrays of command arguments, not shell strings")


def discover():
    version = runtime_version()
    components = []
    statuses = [{"component": "new-interface", "version": version, "status": "configured", "targets": list(PLATFORMS)}]
    for area in AREAS:
        directory = ROOT / area
        manifests = sorted(directory.rglob("release.component.json"))
        for manifest in manifests:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            name = data.get("component")
            v = data.get("version")
            require(isinstance(name, str) and COMPONENT.fullmatch(name) and name != "new-interface", f"{manifest}: invalid component ID")
            require(isinstance(v, str) and VERSION.fullmatch(v), f"{manifest}: set component version X.Y.Z")
            require(not any(c["component"] == name for c in components), f"Duplicate component: {name}")
            targets = data.get("targets")
            require(isinstance(targets, dict) and targets, f"{manifest}: declare at least one target")
            for target, spec in targets.items():
                require(target in PLATFORMS, f"{manifest}: unsupported target {target}; add a native CI runner first")
                commands(spec.get("build"), f"{name}/{target}/build")
                commands(spec.get("smoke"), f"{name}/{target}/smoke")
                require(all(any("{entry}" in arg for arg in cmd) for cmd in spec["smoke"]), f"{name}/{target}: every smoke command must exercise {{entry}}")
                fmt = spec.get("format", "archive")
                require(fmt == "archive" or (fmt == "exe" and target == "Windows-x64"), f"{name}/{target}: format must be archive or Windows exe")
                if fmt == "exe":
                    require(str(spec.get("entry", "")).lower().endswith(".exe"), f"{name}: standalone entry must be an EXE")
                for key in ("output", "entry"):
                    require(isinstance(spec.get(key), str) and spec[key], f"{name}/{target}: missing {key}")
                checked_path(spec["output"], manifest.parent)
                checked_path(spec["entry"], checked_path(spec["output"], manifest.parent))
                for source in spec.get("requires", []):
                    require(checked_path(source, manifest.parent).is_file(), f"{name}/{target}: restore source {source}")
            components.append({"component": name, "version": v, "kind": "manifest",
                               "directory": manifest.parent.relative_to(ROOT).as_posix(), "targets": targets})
            statuses.append({"component": name, "version": v, "status": "configured", "targets": list(targets)})
        if area == "launcher" and not manifests:
            projects = sorted(p for p in directory.rglob("*.csproj") if not any(x in ("bin", "obj") for x in p.relative_to(directory).parts))
            if projects:
                require(len(projects) == 1, "Launcher: multiple csproj files; provide release.component.json to select the application")
                project = projects[0]
                root = ET.parse(project).getroot()
                def prop(name):
                    return next((e.text.strip() for e in root.iter() if e.tag.split("}")[-1] == name and e.text and e.text.strip()), None)
                v = prop("Version")
                name = prop("AssemblyName") or project.stem
                require(v and VERSION.fullmatch(v), f"{project}: set explicit <Version>X.Y.Z</Version>")
                require(re.fullmatch(r"[A-Za-z0-9_.-]+", name), f"{project}: invalid AssemblyName")
                tfm = prop("TargetFramework")
                match = re.fullmatch(r"net(\d+)\.\d+", tfm or "")
                require(match and int(match.group(1)) >= 8, f"{project}: set a cross-platform net8.0+ TargetFramework or explicit manifest")
                sdk = match.group(1) + ".0.x"
                sdk_config = ROOT / "global.json"
                if sdk_config.is_file():
                    sdk = json.loads(sdk_config.read_text(encoding="utf-8"))["sdk"]["version"]
                    require(isinstance(sdk, str) and VERSION.fullmatch(sdk), "global.json: sdk.version must be X.Y.Z")
                components.append({"component": "launcher", "version": v, "kind": "dotnet",
                                   "project": project.relative_to(ROOT).as_posix(), "assembly": name, "sdk": sdk,
                                   "targets": {key: {} for key in PLATFORMS}})
                statuses.append({"component": "launcher", "version": v, "status": "configured", "targets": list(PLATFORMS)})
                continue
        if not manifests:
            statuses.append({"component": area, "status": "not configured for native distribution",
                             "fix": "When a distributable is ready, add release.component.json (launcher: single versioned csproj also supported)."})
    return version, components, statuses


def filename(tag, component, target, version=None, fmt="archive"):
    suffix = "exe" if fmt == "exe" else ("tar.gz" if target == "Linux-x64" else "zip")
    identity = component if version is None else f"{component}-v{version}"
    return f"OperatorComplex-{tag}-{identity}-{target}.{suffix}"


def plan(tag):
    version, components, statuses = discover()
    require(TAG.fullmatch(tag) and tag.startswith(f"v{version}-dev."), "Tag does not match the runtime version/DEV format")
    assets = [filename(tag, "new-interface", target) for target in PLATFORMS]
    for c in components:
        assets.extend(filename(tag, c["component"], target, c["version"], spec.get("format", "archive")) for target, spec in c["targets"].items())
    require(len(assets) == len(set(assets)), "Duplicate release asset names")
    return {"version": version, "tag": tag, "components": components, "statuses": statuses, "assets": sorted(assets),
            "dotnet_sdk": next((c["sdk"] for c in components if c["kind"] == "dotnet"), "")}


def run(cmd, cwd=ROOT, timeout=600):
    print("+", json.dumps(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True, timeout=timeout)


def archive_directory(source, destination):
    if destination.name.endswith(".tar.gz"):
        with tarfile.open(destination, "w:gz", dereference=False) as archive:
            archive.add(source, arcname=source.name)
    elif platform.system() == "Darwin":
        run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(source), str(destination)])
    else:
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for file in sorted(source.rglob("*")):
                if file.is_file():
                    archive.write(file, arcname=(Path(source.name) / file.relative_to(source)).as_posix())


def build_extras(tag, target, out):
    require(native_platform() == target, f"Native target required: {target}; detected {native_platform()}")
    info = plan(tag)
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    staging = out / "_components"
    staging.mkdir(exist_ok=True)
    for c in info["components"]:
        if target not in c["targets"]:
            continue
        name = c["component"]
        fmt = c["targets"][target].get("format", "archive")
        destination = out / filename(tag, name, target, c["version"], fmt)
        folder = staging / name
        if folder.exists():
            shutil.rmtree(folder)
        if c["kind"] == "dotnet":
            require(shutil.which("dotnet"), "Launcher: install the .NET SDK matching TargetFramework/global.json")
            project = ROOT / c["project"]
            run(["dotnet", "publish", str(project), "-c", "Release", "-r", PLATFORMS[target],
                 "--self-contained", "true", "-p:RestoreLockedMode=true", "-o", str(folder)])
            manifest_name = "launcher.manifest.json"
            manifest = json.loads(project.with_name(manifest_name).read_text(encoding="utf-8"))
            manifest["version"] = info["version"]
            (folder / manifest_name).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            entry = c["assembly"] + (".exe" if target == "Windows-x64" else "")
            smoke = [["{entry}", "--verify-bundle"], ["{entry}", "--smoke-test"]]
        else:
            spec = c["targets"][target]
            directory = checked_path(c["directory"])
            output = checked_path(spec["output"], directory)
            require(not output.exists(), f"{name}: output already exists; use a clean checkout/output directory")
            for cmd in spec["build"]:
                run(cmd, cwd=directory)
            require(output.is_dir(), f"{name}: build did not produce output directory {output}")
            shutil.copytree(output, folder, symlinks=True)
            entry, smoke = spec["entry"], spec["smoke"]
        require(checked_path(entry, folder).is_file(), f"{name}: expected entry {entry} missing; fix publish/output settings")
        if fmt == "exe":
            require(len(list(folder.iterdir())) == 1 and (folder / entry).is_file(), f"{name}: standalone EXE output must contain only one root executable; use archive if dependencies are required")
            shutil.copy2(checked_path(entry, folder), destination)
            for cmd in smoke:
                run([arg.replace("{entry}", str(destination)).replace("{root}", str(out)) for arg in cmd], cwd=out, timeout=120)
            continue
        (folder / "RELEASE_INFO.json").write_text(json.dumps({"component": name, "version": c["version"],
            "tag": tag, "target": target}, indent=2) + "\n", encoding="utf-8")
        archive_directory(folder, destination)
        verify = staging / (name + "-verified")
        if verify.exists():
            shutil.rmtree(verify)
        verify.mkdir()
        if target == "Linux-x64":
            with tarfile.open(destination, "r:gz") as archive:
                archive.extractall(verify, filter="data")
        elif target == "macOS-arm64":
            run(["ditto", "-x", "-k", str(destination), str(verify)])
        else:
            with zipfile.ZipFile(destination) as archive:
                require(archive.testzip() is None, f"{name}: invalid ZIP")
                archive.extractall(verify)
        extracted = verify / name
        executable = checked_path(entry, extracted)
        require(executable.is_file(), f"{name}: missing extracted executable")
        expected = {"component": name, "version": c["version"], "tag": tag, "target": target}
        metadata = json.loads((extracted / "RELEASE_INFO.json").read_text(encoding="utf-8"))
        require(metadata == expected, f"{name}: extracted release metadata {metadata!r}, expected {expected!r}")
        if c["kind"] == "dotnet":
            actual = json.loads((extracted / manifest_name).read_text(encoding="utf-8")).get("version")
            require(actual == info["version"], f"Launcher: extracted desktop version {actual!r}, expected {info['version']}")
        if target != "Windows-x64":
            require(os.access(executable, os.X_OK), f"{name}: extracted entry is not executable")
        for cmd in smoke:
            require(any("{entry}" in arg for arg in cmd), f"{name}: smoke must exercise the extracted entry via {{entry}}")
            run([arg.replace("{entry}", str(executable)).replace("{root}", str(extracted)) for arg in cmd],
                cwd=extracted, timeout=120)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag")
    parser.add_argument("--build-extras", choices=PLATFORMS)
    parser.add_argument("--out", type=Path, default=ROOT / "packages")
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args()
    version, _, statuses = discover()
    for item in statuses:
        print(json.dumps(item, ensure_ascii=False))
    if args.tag:
        info = plan(args.tag)
        if args.github_output:
            with args.github_output.open("a", encoding="utf-8") as stream:
                print("assets=" + json.dumps(info["assets"], separators=(",", ":")), file=stream)
                print("dotnet_sdk=" + info["dotnet_sdk"], file=stream)
        if args.build_extras:
            build_extras(args.tag, args.build_extras, args.out)
    elif args.build_extras or args.github_output:
        parser.error("--tag is required for build/CI plan")
    print("Preflight passed (contract only; native build/smoke results must be checked separately).")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(f"RELEASE BLOCKED: {error}", file=sys.stderr)
        sys.exit(1)
