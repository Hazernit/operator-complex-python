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
sys.path.insert(0, str(ROOT))

from backend.main import create_app
from backend.recordings import InMemoryRecordings
from backend.vehicles.memory import InMemoryVehicleRepository
from backend.vehicles.models import VehiclesSnapshot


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
            run = json.loads(outcome.read_bytes())["run"]
            requests, assertions = (run["stats"][key] for key in ("requests", "assertions"))
            if (not requests["total"] or not assertions["total"] or requests["failed"]
                    or assertions["failed"] or run["failures"]):
                raise RuntimeError(f"Invalid or failing Newman results in {outcome}.")
            print(f"{profile}: {requests['total']} requests, {assertions['total']} assertions passed", flush=True)
        finally:
            server.should_exit = True
            await asyncio.wait_for(server_task, timeout=10)


async def check_collection(newman, directory):
    for profile in ("demo", "empty"):
        await check_profile(profile, newman, directory)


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
    asyncio.run(check_collection(str(Path(runner).resolve()), output))


if __name__ == "__main__":
    main()
