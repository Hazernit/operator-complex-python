"""Interleaved process-level benchmark, no UI. Run in a fresh directory, in an isolated netns."""

import json
import os
import signal
import subprocess as sp
import sys
import threading
from pathlib import Path
from time import monotonic as now

import psutil

if not __debug__:
    raise SystemExit("Assertions required. Unset PYTHONOPTIMIZE and remove -O.")

script = Path(sys.argv[1]).resolve()
out = Path("harbor")
out.mkdir()


def bench(i, transport):
    key = f"{i:02}-{transport}"
    run = out / key
    run.mkdir()
    t0 = now()
    with (run / "stderr.log").open("w") as err:
        p = sp.Popen(
            [
                "/usr/bin/python3",
                "-u",
                str(script),
                "--transport",
                transport,
                "--output-dir",
                str(run),
                "--headless",
            ],
            stdout=sp.PIPE,
            stdin=sp.PIPE,
            stderr=err,
            start_new_session=True,
        )
        root = psutil.Process(p.pid)
        samples = []
        stop = threading.Event()

        def monitor():
            while not stop.wait(0.05):
                try:
                    group = [root] + root.children(recursive=True)
                    cpu = [j.cpu_times() for j in group]
                    samples.append(
                        (
                            now() - t0,
                            sum(z.user + z.system for z in cpu),
                            sum(j.memory_info().rss for j in group) / 2**20,
                        )
                    )
                except psutil.Error:
                    pass

        th = threading.Thread(target=monitor)
        th.start()
        events = []
        recv = []
        frames = []
        code = None

        def abort():
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGTERM)

        timer = threading.Timer(48, abort)
        timer.start()
        try:
            for line in p.stdout:
                t = now() - t0
                e = json.loads(line)
                events.append(e)
                recv.append(t)
                if e["type"] == "frame":
                    frames.append((t, e))
                    if len(frames) == 18:
                        p.stdin.write(b"stop\n")
                        p.stdin.flush()
            code = p.wait(12)
        finally:
            stop.set()
            th.join()
            timer.cancel()
            if p.poll() is None:
                abort()
                p.wait(12)
        # Check the emitted journal before replacing the local output path.
        journal = next(run.glob("*.jsonl"))
        assert events == [json.loads(s) for s in journal.read_text().splitlines()]
        for e in events:
            if "result_path" in e:
                e["result_path"] = journal.name
        journal.write_text(
            "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events)
        )
        (run / "samples.json").write_text(
            json.dumps(dict(receipt_s=recv, wall_s_cpu_s_rss_mib=samples))
        )
        assert code == 0 and [e["type"] for e in events] == ["starting", "ready"] + [
            "frame"
        ] * 18 + ["stopped"], events[-1]
        assert all(
            {z["id"] for z in e["vehicles"]} == {"uav", "ugv", "usv"}
            and k == e["sequence"]
            for k, (_, e) in enumerate(frames, 1)
        )
        ts = [e["sim_time_s"] for t, e in frames]
        gaps = [b - a for a, b in zip(ts, ts[1:])]
        assert min(gaps) > 0
        start, end = frames[0][0], frames[-1][0]
        # CPU covers the active window. Peak summed RSS covers the entire run
        # and can count pages shared by several processes more than once.
        active = [s for s in samples if start <= s[0] <= end]
        a, b = active[0], active[-1]
        return dict(
            run=i,
            channel=transport,
            first_s=start,
            elapsed_s=end - start,
            sim_s=ts[-1] - ts[0],
            delivery_ratio=(ts[-1] - ts[0]) / (end - start),
            cpu_pct=100 * (b[1] - a[1]) / (b[0] - a[0]),
            peak_sum_rss_mib=max(r[2] for r in samples),
            max_gap_s=max(gaps),
            stop_s=now() - t0 - end,
            exit=code,
        )


with (out / "results.jsonl").open("w") as f:
    for i in range(1, 11):
        for ch in ["gazebo", "ros2"] if i % 2 else ["ros2", "gazebo"]:
            row = bench(i, ch)
            print(row, flush=True)
            print(json.dumps(row), file=f, flush=True)
