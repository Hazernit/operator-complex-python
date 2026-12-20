"""Exercise the published Linux host against a temporary cooperative Desktop fixture."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time
from uuid import UUID


DESKTOP = "OperatorComplexNewInterface"
CHILD = """#!/usr/bin/python3
import json, os, sys, time
from pathlib import Path
from uuid import uuid4

assert sys.argv[1] == '--launcher-ready-file' and sys.argv[3] == '--launcher-launch-id'
ready, attempt = Path(sys.argv[2]), sys.argv[4]
mode = os.environ['FIXTURE_MODE']
assert 'OPERATOR_LAUNCH_PROFILE' not in os.environ
if mode == 'exit':
    sys.exit(4)
if mode != 'cancel':
    token = str(uuid4()) if mode == 'stale' else attempt
    temporary = ready.with_suffix('.tmp')
    temporary.write_text(json.dumps(dict(schema_version=1, launch_id=token, event='ready')))
    temporary.replace(ready)
deadline = time.monotonic() + 16
while time.monotonic() < deadline:
    stop = ready.with_name('stop.request')
    if stop.is_file() and stop.read_text() == attempt:
        stop.with_name('stopped-by-fixture').touch()
        sys.exit(0)
    if mode == 'normal' and ready.with_name('close-fixture').exists():
        sys.exit(0)
    time.sleep(.025)
sys.exit(9)
"""


def make_bundle(root: Path, source: Path) -> Path:
    launcher = root / "launcher"
    shutil.copytree(source, launcher)
    desktop = root / DESKTOP
    (desktop / "_internal/config").mkdir(parents=True)
    (desktop / "_internal/config/demo_platforms.json").write_text("{}")
    (desktop / DESKTOP).write_text(CHILD)
    (desktop / DESKTOP).chmod(0o700)
    files = [desktop / DESKTOP, desktop / "_internal/config/demo_platforms.json"]
    checksums = {p.relative_to(desktop).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (desktop / "RELEASE_INFO.json").write_text(json.dumps(dict(
        edition="new-interface", version="0.4.0", release_tag="test-release", built_on="Linux", runtime_assets=checksums)))
    (launcher / "RELEASE_INFO.json").write_text(json.dumps(dict(
        component="launcher", version="0.1.0", tag="test-release", target="Linux-x64")))
    return launcher / "OperatorComplex.Launcher"


def read(host: subprocess.Popen, expected: str) -> str:
    if not select.select([host.stdout], [], [], 10)[0]:
        raise TimeoutError(expected)
    phase, token = host.stdout.readline().decode("ascii").split()
    assert phase == expected and UUID(token).int
    return token


def exercise(root: Path, executable: Path, mode: str) -> None:
    env = dict(os.environ, HOME=str(root), XDG_DATA_HOME=str(root / "share"), OPERATOR_LAUNCH_PROFILE="simulation",
               FIXTURE_MODE=mode)
    command = [executable, "--runtime-host", "desktop", "2"]
    with subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as host:
        try:
            token = read(host, "checking")
            assert token == read(host, "starting")
            session = next((root / "share/OperatorComplex/runtime").glob(f"*/{token}"))
            if mode == "cancel":
                host.stdin.close()
            elif mode in ("normal", "wrong-ack"):
                assert token == read(host, "ready")
                if mode == "normal":
                    host.stdin.write(f"accept {token}\n".encode("ascii"))
                    host.stdin.close()
                    competing = subprocess.run(command, env=env, input=b"", capture_output=True, timeout=8)
                    assert competing.returncode != 0 and not competing.stdout
                    assert host.poll() is None
                    (session / "close-fixture").touch()
                else:
                    host.stdin.write(b"accept foreign\n")
                    host.stdin.close()
            code = host.wait(timeout=12)
            assert (code == 0) == (mode == "normal"), (mode, code)
            snapshot = json.loads((session / "session.json").read_text())
            assert snapshot["profile"] == "desktop" and snapshot["launch_id"] == token
            assert snapshot["phase"] in ("failed", "stopped")
            assert not (session.parent / "active.json").exists()
            if mode in ("stale", "wrong-ack"):
                assert (session / "stopped-by-fixture").exists()
            if mode == "stale":
                assert snapshot["error"]["code"] == "ready_timeout"
            print(mode, "generation", snapshot["generation"], snapshot["phase"], "exit", code, flush=True)
        finally:
            if host.poll() is None:
                host.stdin.close()
                host.wait(timeout=20)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("launcher", type=Path, help="directory containing a trusted, published Linux x64 apphost")
    parser.add_argument("--cycles", type=int, default=3)
    args = parser.parse_args()
    if sys.platform != "linux" or args.cycles < 1:
        parser.error("Linux is required, cycles must be positive")
    with tempfile.TemporaryDirectory(prefix="operator-profile-test-") as directory:
        root = Path(directory)
        binary = make_bundle(root, args.launcher.resolve(strict=True))
        for _ in range(args.cycles):
            for mode in ("normal", "stale", "cancel", "wrong-ack", "exit"):
                exercise(root, binary, mode)
    print("PASS: packaged host fixture and private handoff. No simulator or physical equipment used.")
