"""Package an already verified native Desktop/Launcher pair, then test the installation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile

if __package__:
    from . import release_preflight as release
else:
    import release_preflight as release

ROOT = release.ROOT
CONTRACT = ROOT / "scripts/native_installer/release.component.json"
DESKTOP = "OperatorComplexNewInterface"
HOST = "OperatorComplex.Launcher"
APP = "Operator Complex.app"
WINDOWS = "Windows-x64"
MAC = "macOS-arm64"
require = release.require


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def contract(tag, sha, target):
    plan = release.plan(tag)
    require(re.fullmatch(r"[a-f0-9]{40}", sha) and tag.endswith("." + sha[:12]),
            "Source SHA does not match the DEV tag")
    data = read_json(CONTRACT)
    require(data["component"] == "installer" and data["distribution"] == "verified-dev-installer"
            and release.VERSION.fullmatch(data["version"]), "Invalid installer identity")
    require(set(data["targets"]) == {WINDOWS, MAC} and target in data["targets"], "Invalid installer target")
    spec = data["targets"][target]
    suffix = "Windows-x64-Setup.exe" if target == WINDOWS else "macOS-arm64.dmg"
    name = spec["entry"].format(tag=tag, version=data["version"])
    require(spec["format"] == suffix.split(".")[-1] and spec["output"] == "native-installers"
            and name == f"OperatorComplex-{tag}-installer-v{data['version']}-{suffix}", "Invalid installer filename")
    require(spec["build"] == [["python", "scripts/build_native_installer.py", "build"]]
            and spec["smoke"] == [["python", "scripts/build_native_installer.py", "check", "--entry", "{entry}"]],
            "Invalid installer commands")
    launcher = next(c for c in plan["components"] if c["component"] == "launcher")
    return {"target": target, "tag": tag, "sha": sha, "version": plan["version"],
            "launcher_version": launcher["version"], "entry": ROOT / spec["output"] / name}


def run(*args, timeout=180, **kwargs):
    print("+", *args, flush=True)
    subprocess.run(args, check=True, timeout=timeout, **kwargs)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() + "  " + path.name + "\n"


def verify_pair(desktop, launcher, info):
    windows = info["target"] == WINDOWS
    resources = desktop / "_internal" if windows else desktop / "Contents/Resources"
    meta = read_json((desktop if windows else resources) / "RELEASE_INFO.json")
    require(meta.get("edition") == "new-interface" and meta.get("version") == info["version"]
            and meta.get("release_tag") == info["tag"] and meta.get("source_commit") == info["sha"]
            and meta.get("built_on") == ("Windows" if windows else "Darwin")
            and meta.get("architecture") in ({"amd64", "x86_64"} if windows else {"arm64", "aarch64"}),
            "Desktop metadata does not match the requested release")
    require(read_json(launcher / "RELEASE_INFO.json") == {
        "component": "launcher", "version": info["launcher_version"], "tag": info["tag"], "target": info["target"],
    }, "Launcher metadata does not match the requested release")
    require(read_json(launcher / "launcher.manifest.json").get("version") == info["version"],
            "Launcher expects a different Desktop version")
    desktop_exe = desktop / (DESKTOP + ".exe") if windows else desktop / "Contents/MacOS" / DESKTOP
    launcher_exe = launcher / (HOST + ".exe" if windows else HOST)
    for folder in (desktop, launcher):
        require(not folder.is_symlink() and not (hasattr(folder, "is_junction") and folder.is_junction()), f"Linked component directory: {folder}")
    for path in (desktop_exe, launcher_exe):
        require(path.is_file() and not path.is_symlink(), f"Missing or linked executable: {path}")
        if windows:
            with path.open("rb") as stream:
                header = stream.read(64)
                stream.seek(int.from_bytes(header[60:64], "little"))
                require(header[:2] == b"MZ" and stream.read(6) == b"PE\0\0\x64\x86",
                        f"Expected an x64 PE binary: {path}")
        else:
            require(os.access(path, os.X_OK), f"Missing execute permission: {path}")
            run("lipo", path, "-verify_arch", "arm64")
    for path in (resources / "config/demo_platforms.json", resources / "frontend/web/dist/index.html",
                 launcher / ("coreclr.dll" if windows else "libcoreclr.dylib")):
        require(path.is_file(), f"Missing runtime resource: {path}")
    return desktop_exe, launcher_exe


def build_setup(desktop, launcher, info):
    entry = info["entry"]
    compiler = Path(os.environ["ProgramFiles(x86)"]) / "Inno Setup 6/ISCC.exe"
    require(compiler.is_file(), "Install Inno Setup 6.3+ in the standard location")
    run(compiler, "/Qp", f"/DDesktopVersion={info['version']}", f"/DReleaseTag={info['tag']}",
        f"/DOutputFolder={entry.parent}", f"/DOutputName={entry.stem}", f"/DDesktopFolder={desktop}",
        f"/DLauncherFolder={launcher}", ROOT / "installer/windows/OperatorComplex.iss", timeout=600)


def build_dmg(desktop, launcher, info):
    with tempfile.TemporaryDirectory() as work:
        volume = Path(work) / "volume"
        contents = volume / APP / "Contents"
        runtime = contents / "Resources/Runtime"
        runtime.mkdir(parents=True)
        executable = contents / "MacOS/OperatorComplex"
        executable.parent.mkdir()
        run("ditto", desktop, runtime / desktop.name)
        run("ditto", launcher, runtime / launcher.name)
        run("codesign", "--verify", "--deep", runtime / desktop.name)
        plist = {
            "CFBundleIdentifier": "org.operatorcomplex.launcher", "CFBundleName": "Operator Complex",
            "CFBundleDisplayName": "Operator Complex", "CFBundlePackageType": "APPL",
            "CFBundleExecutable": executable.name, "CFBundleShortVersionString": info["version"],
            "CFBundleVersion": info["version"], "NSHighResolutionCapable": True,
        }
        (contents / "Info.plist").write_bytes(plistlib.dumps(plist))
        run("xcrun", "clang", "-arch", "arm64", "-framework", "Cocoa", ROOT / "installer/macos/main.m",
            "-o", executable)
        run("codesign", "--force", "--sign", "-", contents.parent)
        run("codesign", "--verify", "--deep", "--strict", contents.parent)
        (volume / "Applications").symlink_to("/Applications", target_is_directory=True)
        run("hdiutil", "create", "-volname", "Operator Complex", "-srcfolder", volume,
            "-fs", "HFS+", "-format", "UDZO", info["entry"], timeout=600)


def extract(archive, directory, component, target):
    """Use ditto on macOS to restore framework links, Finder metadata and executable bits."""
    with zipfile.ZipFile(archive) as source:
        entries = source.infolist()
        require(0 < len(entries) <= 50000 and sum(item.file_size for item in entries) <= 4 * 1024**3,
                f"Invalid archive size: {archive}")
        symlinks = set()
        names = set()
        for item in entries:
            # ZipInfo normalizes backslashes on Windows and strips trailing
            # content after a NUL. Validate original and extracted names alike.
            require(item.orig_filename == item.filename, f"Unexpected archive path: {item.orig_filename!r}")
            path = PurePosixPath(item.filename)
            roots = {component, "__MACOSX"} if target == MAC else {component}
            require(path.parts and path.parts[0] in roots and ".." not in path.parts
                    and "\\" not in item.filename and ":" not in item.filename and path not in names,
                    f"Unexpected archive path: {item.filename}")
            names.add(path)
            if stat.S_ISLNK(item.external_attr >> 16):
                require(target == MAC and path.parts[0] == component and len(path.parts) > 1
                        and item.file_size <= 4096, f"Unexpected link: {path}")
                link = PurePosixPath(source.read(item).decode("utf-8"))
                depth = len(path.parts) - 2
                require(not link.is_absolute(), f"Absolute link: {path}")
                for part in link.parts:
                    depth += -1 if part == ".." else 1
                    require(depth >= 0, f"Link escapes bundle: {path}")
                symlinks.add(path)
        require(not any(parent in symlinks for path in names for parent in path.parents),
                "Archive writes through a symbolic link")
        require(source.testzip() is None, f"ZIP CRC failure: {archive}")
        directory.mkdir()
        if target == WINDOWS:
            source.extractall(directory)
    if target == MAC:
        run("ditto", "-x", "-k", archive, directory)
    root = directory / component
    require(root.is_dir() and not root.is_symlink(), f"Missing extracted component: {root}")
    for path in root.rglob("*"):
        if path.is_symlink():
            require(path.resolve(strict=True).is_relative_to(root.resolve()), f"External bundle link: {path}")
    return root


def build(info):
    packages = ROOT / "packages"
    entry = info["entry"]
    tag, target = info["tag"], info["target"]
    windows = target == WINDOWS
    desktop = extract(packages / release.filename(tag, "new-interface", target), packages / "desktop-verified",
                      DESKTOP if windows else DESKTOP + ".app", target)
    launcher = extract(packages / release.filename(tag, "launcher", target, info["launcher_version"]),
                       packages / "launcher-verified", "launcher", target)
    verify_pair(desktop, launcher, info)
    entry.parent.mkdir(exist_ok=False)
    (build_setup if windows else build_dmg)(desktop, launcher, info)
    require(entry.is_file() and entry.stat().st_size > 0, "Installer missing or empty")
    entry.with_name(entry.name + ".sha256").write_text(digest(entry), encoding="ascii", newline="\n")
    print("Built", entry, flush=True)


def smoke(root, info, evidence, *, app_entry=None):
    windows = info["target"] == WINDOWS
    desktop, launcher = verify_pair(root / (DESKTOP if windows else DESKTOP + ".app"), root / "launcher", info)
    env = dict(os.environ, QT_QPA_PLATFORM="windows" if windows else "cocoa",
               QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu")
    for exe in (app_entry or launcher, desktop):
        for flag in ("--verify-bundle", "--smoke-test"):
            run(exe, flag, env=env)
    run(desktop, "--smoke-recordings", env=env)
    run(desktop, "--dashboard-fixture", "--smoke-test", "--screenshot", evidence / "dashboard-fixture.png", env=env)


def verify_launch_services(target, evidence, version, *, timeout=60):
    # A short-lived --verify-bundle can exit before open -W registers its
    # kevent. Require positive evidence from the launched process itself.
    marker = (evidence / "launch-services.log").resolve()
    marker.touch(exist_ok=False)
    run("open", "-n", "--stdout", marker, "--stderr", (evidence / "launch-errors.log").resolve(),
        target, "--args", "--verify-bundle")
    until = time.monotonic() + timeout
    while True:
        lines = marker.read_text(encoding="utf-8", errors="replace").splitlines()
        if any(s.startswith("Launcher bundle verified: ") and s.endswith(" " + version) for s in lines):
            return
        if time.monotonic() >= until:
            raise TimeoutError("LaunchServices started no verified Launcher for this version")
        time.sleep(0.1)


def check_dmg(info, evidence):
    entry = info["entry"]
    run("hdiutil", "verify", entry)
    with tempfile.TemporaryDirectory() as temp:
        mount = Path(temp) / "mounted"
        target = Path(temp) / "Test Applications" / APP
        target.parent.mkdir()
        mount.mkdir()
        run("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, entry)
        try:
            require((mount / "Applications").readlink() == Path("/Applications"), "Missing Applications link")
            run("ditto", mount / APP, target)
        finally:
            run("hdiutil", "detach", mount)
        run("codesign", "--verify", "--deep", "--strict", target)
        contents = target / "Contents"
        plist = plistlib.loads((contents / "Info.plist").read_bytes())
        require(plist["CFBundleShortVersionString"] == plist["CFBundleVersion"] == info["version"]
                and plist["CFBundleExecutable"] == "OperatorComplex", "Wrong installed application metadata")
        executable = contents / "MacOS" / plist["CFBundleExecutable"]
        run("lipo", executable, "-verify_arch", "arm64")
        runtime = contents / "Resources/Runtime"
        run("codesign", "--verify", "--deep", runtime / (DESKTOP + ".app"))
        smoke(runtime, info, evidence, app_entry=executable)
        # Gatekeeper policy and ad-hoc integrity are different checks. Record
        # the policy outcome, including a rejection, without changing settings.
        assessment = subprocess.run(["spctl", "--assess", "--type", "execute", "--verbose=4", target],
                                    capture_output=True, timeout=60, text=True)
        (evidence / "gatekeeper.log").write_text(
            f"spctl exit={assessment.returncode}\n{assessment.stdout}{assessment.stderr}", encoding="utf-8")
        print("Gatekeeper assessment", assessment.returncode, assessment.stderr, flush=True)
        verify_launch_services(target, evidence, info["version"])
        run(sys.executable, ROOT / "scripts/check_launcher_handoff.py", runtime, "--evidence", evidence / "handoff",
            timeout=300)
        shutil.rmtree(target)
        require(not target.exists(), "Application was not removed")


def check_setup(info, evidence):
    import winreg

    uninstall = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\OperatorComplex.Desktop_is1"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, uninstall):
            raise RuntimeError("Installer check requires an unused Windows profile")
    except FileNotFoundError:
        pass
    with tempfile.TemporaryDirectory() as temp:
        # GetTempPath on hosted Windows may use an 8.3 user name. Give
        # Setup the long path used by Explorer and the uninstall registry.
        root = Path(temp).resolve(strict=True) / "Operator Complex"
        options = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS"]
        check = ROOT / "installer/windows/check_shortcuts.ps1"
        def shortcuts(phase):
            run("pwsh", "-NoProfile", "-NonInteractive", "-File", check, "-Root", root, "-Phase", phase,
                "-Python", sys.executable)
        shortcuts("Before")
        args = [info["entry"], *options, "/SP-", f"/DIR={root}", "/TASKS=desktopicon"]
        run(*args, f"/LOG={evidence / 'install.log'}", timeout=480)
        uninstaller = root / "unins000.exe"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, uninstall) as key:
                require(winreg.QueryValueEx(key, "DisplayVersion")[0] == info["version"], "Wrong installed version")
                registered = winreg.QueryValueEx(key, "UninstallString")[0].strip('"')
                require(Path(registered) == uninstaller, "Unexpected registered uninstaller")
            marker = root / "user-recording.txt"
            marker.write_bytes(b"keep")
            run(*args, f"/LOG={evidence / 'reinstall.log'}", timeout=480)
            smoke(root, info, evidence)
            shortcuts("Installed")
        finally:
            run(uninstaller, *options[:3], f"/LOG={evidence / 'uninstall.log'}", timeout=480)
        require(marker.read_bytes() == b"keep", "Uninstaller deleted user data")
        require(not (root / "launcher").exists() and not (root / DESKTOP).exists(), "Program files remain")
        shortcuts("After")
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, uninstall):
                raise RuntimeError("Uninstall registration remains")
        except FileNotFoundError:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "check"])
    parser.add_argument("--entry", type=Path)
    args = parser.parse_args()
    target = os.environ["PLATFORM"]
    require(release.native_platform() == target, f"Use the native {target} runner")
    info = contract(os.environ["TAG"], os.environ["SOURCE_SHA"], target)
    if args.command == "build":
        build(info)
        return
    entry = info["entry"]
    if args.entry is not None:
        require(args.entry.resolve() == entry, "Unexpected installer entry")
    require(entry.with_name(entry.name + ".sha256").read_text(encoding="ascii") == digest(entry),
            "Installer SHA-256 mismatch")
    evidence = ROOT / "native-qa"
    evidence.mkdir(exist_ok=False)
    (check_setup if target == WINDOWS else check_dmg)(info, evidence)
    (evidence / "verified.json").write_text(json.dumps({**info, "entry": entry.name, "sha256": digest(entry).split()[0]},
                                                       indent=2) + "\n", encoding="utf-8")
    print("Verified installation, startup and removal:", entry.name, flush=True)
    print(digest(entry).rstrip(), flush=True)


if __name__ == "__main__":
    main()
