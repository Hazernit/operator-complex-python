"""Install a trusted, locally built DEB in a private dpkg root, test it and remove it."""

import argparse
import configparser
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def check(package: Path, handoff: Path | None, dashboard: Path | None = None) -> None:
    with package.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    if package.with_suffix(".deb.sha256").read_text(encoding="ascii") != f"{sha}  {package.name}\n":
        raise ValueError(f"DEB checksum mismatch: {package.name}")
    print(f"SHA256 {sha}  {package.name}", flush=True)
    with tempfile.TemporaryDirectory(prefix="operator-install-") as directory:
        root = Path(directory)
        home = root / "home/test"
        runtime = home / "runtime"
        runtime.mkdir(mode=0o700, parents=True)
        recording = home / "lesson.txt"
        recording.write_bytes(b"keep this recording")
        environment = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(home / "share"),
                           XDG_CONFIG_HOME=str(home / ".config"), XDG_CACHE_HOME=str(home / ".cache"),
                           XDG_RUNTIME_DIR=str(runtime), QT_QPA_PLATFORM="offscreen")

        def run(*command):
            subprocess.run(command, env=environment, cwd=home, check=True, timeout=240)

        # Mirror installed dependency versions and file ownership, without host scripts or triggers.
        database = root / "var/lib/dpkg"
        for name in ("info", "parts", "triggers", "updates"):
            (database / name).mkdir(parents=True)
        shutil.copyfile("/var/lib/dpkg/status", database / "status")
        for path in Path("/var/lib/dpkg/info").glob("*.list"):
            shutil.copyfile(path, database / "info" / path.name)
        dpkg = ["fakeroot", "dpkg", f"--root={root}", f"--log={root}/dpkg.log", "--no-triggers"]
        run("dpkg-deb", "--control", package, root / "metadata")
        if {path.name for path in (root / "metadata").iterdir()} != {"control"}:
            raise ValueError("Unexpected control scripts in the Desktop package")
        run(*dpkg, "--install", package)
        shortcut = root / "usr/share/applications/operator-complex.desktop"
        icon = root / "usr/share/icons/hicolor/scalable/apps/operator-complex.svg"
        bundle = root / "opt/operator-complex"
        run("desktop-file-validate", shortcut)
        entry = configparser.ConfigParser(interpolation=None)
        entry.read(shortcut, encoding="utf-8")
        launcher = bundle / "launcher/OperatorComplex.Launcher"
        desktop = bundle / "OperatorComplexNewInterface/OperatorComplexNewInterface"
        for key in ("Exec", "TryExec"):
            if entry["Desktop Entry"][key] != "/" + str(launcher.relative_to(root)):
                raise ValueError(f"Unexpected shortcut {key}")
        if entry["Desktop Entry"]["Icon"] != icon.stem or not icon.is_file():
            raise ValueError("Missing application icon")
        for binary in (launcher, desktop):
            for flag in ("--verify-bundle", "--smoke-test"):
                run(binary, flag)
        dashboard_args = ["--dashboard-fixture", "--smoke-test"]
        if handoff:
            environment["QT_QPA_PLATFORM"] = "xcb"
            driver = Path(__file__).resolve().parents[2] / "scripts/check_launcher_handoff.py"
            run(sys.executable, driver, bundle, "--evidence", handoff)
            dashboard_args.extend(["--screenshot", handoff / "dashboard-fixture.png"])
        run(desktop, *dashboard_args)
        if dashboard:
            driver = Path(__file__).resolve().parents[2] / "tests/integration/check_installed_dashboard.py"
            environment["QT_QPA_PLATFORM"] = "xcb"
            run("dbus-run-session", "--", "bash", "-ec", """
export QT_ACCESSIBILITY=1 QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 NO_AT_BRIDGE=0
for property in IsEnabled ScreenReaderEnabled; do
    gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus \\
        --method org.freedesktop.DBus.Properties.Set org.a11y.Status "$property" '<true>'
done
exec "$@"
""", "bash", sys.executable, driver, desktop, "--evidence", dashboard)
        run(*dpkg, "--remove", "operator-complex")
        if any(path.exists() for path in (shortcut, icon, bundle)):
            raise ValueError("Installed components remain after removal")
        if recording.read_bytes() != b"keep this recording":
            raise ValueError("Removal changed user data")
        print((root / "dpkg.log").read_text(encoding="utf-8"))
        print("PASS: private dpkg installation, shortcut, both bundles, removal and recording retention")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--handoff", type=Path, help="Record a native X11 handoff in a fresh directory")
    parser.add_argument("--dashboard-evidence", type=Path, help="Check the installed live Dashboard in X11")
    args = parser.parse_args()
    check(args.package.resolve(strict=True), args.handoff.resolve() if args.handoff else None,
          args.dashboard_evidence.resolve() if args.dashboard_evidence else None)
