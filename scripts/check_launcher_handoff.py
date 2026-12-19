"""Click the packaged Launcher in a native GUI session and observe Desktop afterward."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time


MACOS = sys.platform == "darwin"
APP = "OperatorComplexNewInterface"


def poll(read, description, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if result := read():
            return result
        time.sleep(0.10)
    raise TimeoutError(f"Timed out waiting for {description}")


def window(pid, driver):
    if MACOS:
        rows = json.loads(subprocess.check_output([driver, "windows"], timeout=5))
        windows = [row for row in rows if row["pid"] == pid and row["width"] >= 320 and row["height"] >= 240]
    else:
        search = subprocess.run(
            ["xdotool", "search", "--onlyvisible", "--pid", str(pid)],
            text=True, capture_output=True, timeout=5,
        )
        windows = []
        for identifier in search.stdout.split():
            geometry = subprocess.run(
                ["xdotool", "getwindowgeometry", "--shell", identifier],
                text=True, capture_output=True, timeout=5,
            )
            size = dict(re.findall(r"^([A-Z]+)=(\d+)$", geometry.stdout, re.MULTILINE))
            if int(size.get("WIDTH", 0)) >= 320 and int(size.get("HEIGHT", 0)) >= 240:
                windows.append({"id": int(identifier), "width": int(size["WIDTH"]), "height": int(size["HEIGHT"])})
    return max(windows, key=lambda row: row["width"] * row["height"], default=None)


def click_start(pid, bounds, driver):
    x = bounds["width"] // 2
    # Cocoa can clip the footer to the runner's visible work area.
    y = bounds["height"] - (32 if MACOS else 63)
    if MACOS:
        command = [driver, "click", str(pid), str(bounds["x"] + x), str(bounds["y"] + y)]
    else:
        identifier = str(bounds["id"])
        command = ["xdotool", "windowactivate", "--sync", identifier,
                   "mousemove", "--sync", "--window", identifier, str(x), str(y), "click", "1"]
    subprocess.run(command, check=True, timeout=10)


def screenshot(bounds, path):
    identifier = str(bounds["id"])
    if MACOS:
        command = ["screencapture", "-x", "-l", identifier, str(path)]
    else:
        command = ["import", "-window", identifier, str(path)]
    if subprocess.run(command, timeout=10).returncode:
        print(f"Screenshot unavailable for window {identifier}", flush=True)


def desktop_process(executable, process_group):
    lines = subprocess.check_output(["ps", "-axww", "-o", "pid=,pgid=,command="], text=True, timeout=5)
    for line in lines.splitlines():
        fields = line.split(maxsplit=2)
        if len(fields) != 3 or fields[1] != str(process_group):
            continue
        pid, _, command = fields
        if command.startswith(f"{executable} --launcher-ready-file "):
            launch_id = command.rsplit(" --launcher-launch-id ", 1)[-1]
            if re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", launch_id):
                return int(pid), launch_id
    return None


def check(bundle, evidence):
    evidence.mkdir(parents=True, exist_ok=True)
    caller = evidence.parent / "working directory outside bundle"
    caller.mkdir()
    profile = evidence.parent / "local profile"
    profile.mkdir()
    home = Path.home() if MACOS else profile
    env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(profile / "share"), TMPDIR=str(profile))
    env["QT_QPA_PLATFORM"] = "cocoa" if MACOS else "xcb"
    candidates = (profile / "share", home / ".local" / "share", home / "Library" / "Application Support", caller)
    journals = [base / "OperatorComplex" / "logs" / "launcher.log" for base in candidates]
    log_offsets = {path: path.stat().st_size if path.is_file() else 0 for path in journals}
    driver = evidence.parent / "macos-ui"
    if MACOS:
        subprocess.run(["swiftc", str(Path(__file__).with_name("macos_ui.swift")), "-o", driver], check=True, timeout=90)
    launcher = bundle / "launcher" / "OperatorComplex.Launcher"
    desktop = (bundle / f"{APP}.app" / "Contents" / "MacOS" / APP
               if MACOS else bundle / APP / APP)
    assert launcher.is_file() and desktop.is_file(), (launcher, desktop)

    with (evidence / "process.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [launcher], cwd=caller, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        try:
            welcome = poll(lambda: window(process.pid, driver), "the visible Launcher window")
            print(f"Launcher {process.pid} opened its window {welcome} without arguments", flush=True)
            screenshot(welcome, evidence / "launcher.png")
            click_start(process.pid, welcome, driver)

            pid, launch_id = poll(lambda: desktop_process(desktop, process.pid), "Desktop started from the bundle with a launch UUID")
            assert process.wait(timeout=65) == 0, f"Launcher exit code {process.returncode}"
            visible = poll(lambda: window(pid, driver), "the Desktop window after Launcher exited")
            print(f"Launcher exit=0 | Desktop {pid} visible {visible} | launch_id={launch_id}", flush=True)
            screenshot(visible, evidence / "desktop.png")
            lines = [line for path, offset in log_offsets.items() if path.is_file()
                     for line in path.read_bytes()[offset:].decode("utf-8").splitlines()]
            assert lines and lines[-1].endswith("checks=3/3 outcome=ready"), (journals, lines)
            assert not list(profile.glob("operator-complex-ready-*")), "Launcher left a ready directory"
        finally:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            if process.poll() is None:
                process.wait(timeout=10)
            for journal, offset in log_offsets.items():
                if journal.is_file() and journal.stat().st_size > offset:
                    data = journal.read_bytes()[offset:]
                    (evidence / "launcher.log").write_bytes(data)
                    print(data.decode("utf-8").strip(), flush=True)
                    break
            desktop_log = (home / "Library" / "Logs" / "OperatorComplex" / "application.log"
                           if MACOS else profile / ".local" / "state" / "OperatorComplex" / "logs" / "application.log")
            if desktop_log.is_file():
                shutil.copyfile(desktop_log, evidence / "desktop.log")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    check(args.bundle.resolve(strict=True), args.evidence.resolve())
