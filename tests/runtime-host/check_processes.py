"""Exercise the published .NET package in an independent host with real local processes."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[1]


def wait_for(predicate, seconds=15):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        result = predicate()
        if result:
            return result
        time.sleep(0.025)
    raise AssertionError("Timed out waiting for the Runtime Manager fixture")


def prepare_manifest(path, root, profile):
    example = REPOSITORY / "contracts" / "runtime" / "v1" / "examples" / f"{profile}.json"
    manifest = json.loads(example.read_text(encoding="utf-8"))
    installed_child = shutil.copyfile(HERE / "child.py", root / "child.py")
    digest = hashlib.sha256(installed_child.read_bytes()).hexdigest()
    for component in manifest["distribution"]["components"].values():
        component["entrypoint"] = {"path": "child.py", "sha256": digest}
        component["resources"] = []
    manifest["configuration"].update(ready_timeout_seconds=10, stop_timeout_seconds=3)
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest["installation"]["installation_id"]


def read_snapshot(directory):
    snapshot = directory / "session.json"
    if snapshot.is_file():
        return json.loads(snapshot.read_text(encoding="utf-8"))
    return {}


def pid_exists(pid):
    return Path(f"/proc/{pid}").exists()


def run_profile(host, work, profile, foreign):
    root, state = work / "installed", work / "state"
    root.mkdir(parents=True)
    state.mkdir(mode=0o700)
    manifest = work / "manifest.json"
    installation = state / prepare_manifest(manifest, root, profile)
    command = [str(host), str(manifest), str(root), str(state), sys.executable]
    for cycle in range(1, 11):
        old = set(installation.glob("*/session.json"))
        # This producer ends immediately after handing off to the independent host.
        # The test runner reaps the host after observing it outlive this Launcher, below.
        launcher = subprocess.run([sys.executable, __file__, "--launcher", str(work / "host.log"), *command],
                                  capture_output=True, text=True, timeout=10, check=True)
        host_pid = int(launcher.stdout)

        def ready_directory():
            for path in set(installation.glob("*/session.json")) - old:
                snapshot = read_snapshot(path.parent)
                if snapshot.get("phase") == "ready":
                    assert snapshot["generation"] == cycle
                    return path.parent
                assert snapshot.get("phase") != "failed", snapshot
            return None

        attempt = wait_for(ready_directory)
        if cycle == 1:
            competitor = subprocess.run(command, capture_output=True, text=True, timeout=10, check=True)
            assert json.loads(competitor.stdout)["outcome"] == "Existing", competitor.stdout
        (attempt / "close-desktop").touch()
        wait_for(lambda: read_snapshot(attempt).get("phase") == "stopped"
                 and not (installation / "active.json").exists())
        records = [json.loads(line) for line in (attempt / "journal.jsonl").read_text(encoding="utf-8").splitlines()]
        expected = ["desktop"] if profile == "desktop" else ["desktop", "scene-runtime", "simulation"]
        launched = {record["component"]: record["pid"] for record in records if record["action"] == "process_started"}
        assert list(launched) == expected, launched
        assert [record["component"] for record in records if record["action"] == "component_stopped"] == expected[::-1]
        wait_for(lambda: all(not pid_exists(pid) for pid in launched.values()))
        _, host_status = wait_for(lambda: wait_for_host(host_pid))
        assert os.waitstatus_to_exitcode(host_status) == 0
        assert foreign.poll() is None
        print(f"{profile} {cycle:02}/10: generation={cycle}; launched={launched}; stopped; foreign_alive", flush=True)


def wait_for_host(pid):
    result = os.waitpid(pid, os.WNOHANG)
    return result if result[0] else None


def main():
    host = Path(sys.argv[1]).resolve()
    os.environ["PYTHONPATH"] = str(REPOSITORY)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    # Adopt orphaned fixture hosts after Launcher exit so PID 1 does not retain child zombies.
    import ctypes
    if ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "prctl(PR_SET_CHILD_SUBREAPER) failed")
    with tempfile.TemporaryDirectory(prefix="runtime-processes-") as directory:
        foreign = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(180)"])
        try:
            for profile in ("desktop", "simulation"):
                run_profile(host, Path(directory) / profile, profile, foreign)
        except Exception:
            for log in Path(directory).glob("*/host.log"):
                print(log.read_text(encoding="utf-8"), file=sys.stderr)
            raise
        finally:
            # This subprocess was created by this test, outside all Runtime Manager sessions.
            foreign.terminate()
            foreign.wait(timeout=10)
            while True:
                try:
                    pid, _ = os.waitpid(-1, os.WNOHANG)
                except ChildProcessError:
                    break
                if pid == 0:
                    break


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--launcher":
        with open(sys.argv[2], "ab") as log:
            host = subprocess.Popen(sys.argv[3:], stdout=log, stderr=log, start_new_session=True)
            print(host.pid)
    else:
        main()
