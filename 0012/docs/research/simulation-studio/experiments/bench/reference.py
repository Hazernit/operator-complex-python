"""Nonlinear damped compound pendulum. RK4 reference uses only the standard library."""

import json
import math
import statistics as st
import sys
import time
from math import sin, cos
from pathlib import Path

# SI units. The inertia about the pivot includes the parallel-axis term.
L = 1.3
g = 9.8
m = 1.0
b = 0.006
I = 0.01 + m * L**2
pivot = -0.734035 + L * sin(0.6)


def rhs(q, w):
    return w, (-m * g * L * sin(q) - b * w) / I


def rk(dt):
    q = 0.6
    w = 0.0
    trace = {}
    for i in range(1, round(5.3 / dt) + 1):
        a, c = rhs(q, w)
        d, e = rhs(q + a * dt / 2, w + c * dt / 2)
        f, h = rhs(q + d * dt / 2, w + e * dt / 2)
        u, v = rhs(q + f * dt, w + h * dt)
        q += dt * (a + 2 * d + 2 * f + u) / 6
        w += dt * (c + 2 * e + 2 * h + v) / 6
        if i % round(0.001 / dt) == 0:
            trace[round(i * dt * 1000)] = pivot - L * sin(q)
    return trace


ref = rk(0.0001)
fine = rk(0.00005)
print("max RK refinement delta", max(abs(v - fine[k]) for k, v in ref.items()))
out = Path("pendulum")
(out / "reference.json").write_text(
    json.dumps({k: v for k, v in ref.items() if k % 100 == 0})
)
if "--run" in sys.argv:
    import mujoco as mj

    print(mj.__version__)
    for ms in (2, 4):
        xml = f"""<mujoco><option timestep="{ms / 1000}" gravity="0 0 -9.8" integrator="Euler"/>
<worldbody><body name="bob" pos="{pivot} 0 {1.327064 + L * cos(0.6)}">
<joint type="hinge" axis="0 1 0" damping="0.006"/>
<inertial pos="0 0 -1.3" mass="1" diaginertia="0.01 0.01 0.01"/>
<geom type="sphere" pos="0 0 -1.3" size="0.16"/>
</body></worldbody></mujoco>"""
        (out / f"mj-{ms}.xml").write_text(xml)
        for i in range(1, 11):
            t = time.perf_counter()
            model = mj.MjModel.from_xml_string(xml)
            data = mj.MjData(model)
            data.qpos[0] = 0.6
            init = time.perf_counter() - t
            trace = []
            t = time.perf_counter()
            for step in range(1, 5300 // ms + 1):
                mj.mj_step(model, data)
                if step * ms % 100 == 0:
                    trace.append([data.time, pivot - L * sin(data.qpos[0])])
            elapsed = time.perf_counter() - t
            (out / f"mj-{ms}-{i:02}.json").write_text(
                json.dumps(dict(run=i, ms=ms, odom=trace, setup=init, loop=elapsed))
            )
rows = []
for file in sorted(out.glob("??-?-??.json")):
    rec = json.loads(file.read_text())
    points = [
        (round(t * 1000), x) for t, x, *_ in rec["odom"] if 0.5 - 1e-8 <= t <= 5 + 1e-8
    ]
    # Compare X to the same numerical reference (metres -> millimetres).
    dx = [1000 * (x - ref[k]) for k, x in points]
    s = dict(
        engine=file.stem[:2],
        step_ms=rec["ms"],
        trial=rec["run"],
        points=len(dx),
        rmse_mm=math.sqrt(st.mean(d * d for d in dx)),
        max_mm=max(map(abs, dx)),
    )
    if "stats" in rec:
        stats = [z for z in rec["stats"] if 0.5 <= z[0] <= 5]
        a, c = stats[0], stats[-1]
        s.update(
            first_s=rec["odom"][0][3],
            rtf=(c[0] - a[0]) / (c[1] - a[1]),
            exit=rec["exit"],
        )
    else:
        s.update(setup_ms=rec["setup"] * 1000, loop_ms=rec["loop"] * 1000)
    rows.append(s)
(out / "compare.json").write_text(json.dumps(rows, indent=2))
for kind in ["gz", "mj"]:
    for ms in [4, 2]:
        group = [x for x in rows if x["engine"] == kind and x["step_ms"] == ms]
        if group:
            print(
                kind,
                ms,
                len(group),
                {
                    k: round(st.median(x[k] for x in group), 7)
                    for k in group[0]
                    if k not in ("engine", "trial")
                },
            )
