"""Run #52's REST collection against two disposable loopback-only API profiles."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import socket
import sys

import uvicorn

ROOT = Path(__file__).resolve().parents[2]
COLLECTION = Path(__file__).with_name("postman") / "dashboard-readonly.postman_collection.json"
EXPECTED_REQUESTS = 7
EXPECTED_ASSERTIONS = 19
sys.path.insert(0, str(ROOT))

from backend.main import create_app
from backend.recordings import InMemoryRecordings
from backend.vehicles.memory import InMemoryVehicleRepository
from backend.vehicles.models import VehiclesSnapshot


def require_complete_report(outcome):
    try:
        run = json.loads(outcome.read_bytes())["run"]
        requests, assertions = (run["stats"][key] for key in ("requests", "assertions"))
        executions = run["executions"]
        checks = [check for item in executions for check in item["assertions"]]
        skipped = sum(check["skipped"] is not False for check in checks)
        has_errors = any(check.get("error") for check in checks) or bool(run["failures"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise RuntimeError(f"Invalid Newman report {outcome}.") from error

    expected_stats = {"total": EXPECTED_REQUESTS, "pending": 0, "failed": 0}
    expected_assertions = {"total": EXPECTED_ASSERTIONS, "pending": 0, "failed": 0}
    if (requests != expected_stats or assertions != expected_assertions
            or len(executions) != EXPECTED_REQUESTS or len(checks) != EXPECTED_ASSERTIONS
            or skipped or has_errors):
        raise RuntimeError(
            f"Incomplete or failing Newman report {outcome}. "
            f"Expected {EXPECTED_REQUESTS} requests and {EXPECTED_ASSERTIONS} assertions without skips or errors. "
            f"Recorded {len(executions)} requests, {len(checks)} assertions and {skipped} skips."
        )


async def check_profile(profile, newman, directory):
    kwargs = {}
    if profile == "empty":
        empty_snapshot = VehiclesSnapshot(schema_version=1, stream_id="empty", sequence=0, vehicles=())
        kwargs = {
            "repository": InMemoryVehicleRepository(empty_snapshot),
            "recordings": InMemoryRecordings(b'{"schemaVersion":1,"recordings":[]}'),
        }
    server = uvicorn.Server(uvicorn.Config(create_app(**kwargs), access_log=False, log_level="warning"))
    env = {k: v for k, v in os.environ.items()
           if k.lower() not in ("http_proxy", "https_proxy", "all_proxy", "no_proxy")}
    outcome = directory / f"{profile}.json"
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        address = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server_task = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    if server_task.done():
                        await server_task
                        raise RuntimeError("The local API stopped before it could accept requests.")
                    await asyncio.sleep(0.05)

            runner = await asyncio.create_subprocess_exec(
                newman, "run", str(COLLECTION),
                "--env-var", f"baseUrl={address}", "--env-var", f"fixtureProfile={profile}",
                "--ignore-redirects", "--timeout", "45000",
                "--reporters", "cli,json", "--reporter-json-export", str(outcome), env=env,
            )
            try:
                status = await asyncio.wait_for(runner.wait(), timeout=55)
            finally:
                if runner.returncode is None:
                    runner.kill()
                    await runner.wait()
            if status or not outcome.is_file():
                raise RuntimeError(f"Newman failed in the {profile} profile. See {outcome}.")
            require_complete_report(outcome)
            print(f"{profile}: {EXPECTED_REQUESTS} requests, {EXPECTED_ASSERTIONS} assertions passed", flush=True)
        finally:
            server.should_exit = True
            await asyncio.wait_for(server_task, timeout=10)


async def check_collection(newman, directory):
    errors = []
    for profile in ("demo", "empty"):
        try:
            await check_profile(profile, newman, directory)
        except (RuntimeError, OSError) as error:
            errors.append(f"{profile}: {type(error).__name__}: {error}")
    if errors:
        raise RuntimeError("\n".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--newman", default="newman", help="Path to the Newman executable (or on PATH)")
    parser.add_argument("--output", type=Path, required=True, help="New directory for the two JSON reports")
    args = parser.parse_args()
    runner = shutil.which(args.newman)
    if runner is None:
        parser.error("Newman executable not found. See docs/qa/dashboard-contracts-52.md.")
    if not COLLECTION.is_file():
        parser.error(f"Missing collection: {COLLECTION}")
    output = args.output.resolve()
    output.mkdir(parents=True)
    try:
        asyncio.run(check_collection(str(Path(runner).resolve()), output))
    except RuntimeError as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
