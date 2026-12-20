"""Recompute the camera and replay summaries in an unpacked measurement directory."""
import csv
import json
import math
import statistics as st
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text())


def series():
    for backend in ("gpu", "xvfb"):
        for trial in range(1, 11):
            folder = Path("camera-" + backend + (f"-{trial}" if trial > 1 else ""))
            data = load(folder / "data.json")
            renderer = (folder / "renderer.txt").read_text()
            expected = "RTX 4070" if backend == "gpu" else "llvmpipe"
            if expected not in renderer or data["exit"] or len(data["samples"]) < 240:
                raise ValueError(f"Check the driver, device and trial {folder}")
            frames = data["samples"][30:]
            dt = frames[-1][0] - frames[0][0]
            gaps = sorted(1000 * (v[0] - u[0]) for u, v in zip(frames, frames[1:]))
            stats = data["stats"][15:]
            rtf = (stats[-1][1] - stats[0][1]) / (stats[-1][2] - stats[0][2])
            row = dict(backend=backend, trial=trial, frames=len(data["samples"]),
                       first_s=data["samples"][0][0], fps=len(gaps)/dt, rtf=rtf,
                       p95_ms=gaps[math.ceil(0.95 * len(gaps))-1], worst_ms=gaps[-1])
            if backend == "gpu":
                with (folder / "gpu.csv").open() as source:
                    probe = list(csv.reader(source))[1:]
                row["board_pct"] = st.median(int(z[1].split()[0]) for z in probe)
                row["peak_board_mib"] = max(int(z[2].split()[0]) for z in probe)
            yield row


def compare_replay():
    log = load("replay/check.json")
    trace = log["replayed_x"]
    delta = []
    for stamp, value in log["logged_x"].items():
        t = int(stamp)
        if trace[0][0] <= t <= trace[-1][0]:
            a, b = next((p, q) for p, q in zip(trace, trace[1:]) if p[0] <= t <= q[0])
            actual = a[1] + (b[1]-a[1]) * (t-a[0]) / (b[0]-a[0])
            delta.append(1000 * (value-actual))
    return dict(pairs=len(delta), rmse_mm=math.sqrt(st.mean(d*d for d in delta)),
                max_abs_mm=max(map(abs, delta)))


if __name__ == "__main__":
    rows = list(series())
    Path("cameras.json").write_text(json.dumps(rows, indent=2))
    for backend in ("gpu", "xvfb"):
        group = [r for r in rows if r["backend"] == backend]
        for field in list(group[0])[2:]:
            x = [r[field] for r in group]
            print(backend, field, "min / median / max", min(x), st.median(x), max(x))
    print("Replay", compare_replay())
