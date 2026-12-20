"""Rebuild all benchmark tables without starting Gazebo, Webots, ROS or the network."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "paired"))
from analyse import read_frames, require  # shared stage B journal checks, from ../paired


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compact(rows, target):
    with target.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 5) if isinstance(v, float) else v for k, v in row.items()})


def median_or_none(items):
    return median(items) if items else None


def compute(source, destination):
    destination.mkdir(parents=True, exist_ok=True)
    layout = read(source / "layout.json")
    groups = [n for names in layout for n in names]
    require(len(groups) == len(set(groups)), "duplicate IDs")
    board, host = (read(source / (key + ".json")) for key in ("board", "host"))
    trials, clocks, output, windows, switches, overlaps = {}, {}, [], [], [], []
    worlds = {"webots": set(), "gazebo": set()}
    partitions = set()
    body = None

    def platform(label, begin, end, rows):
        gpu = [r for r in board if begin <= r[0] <= end]
        pc = [r for r in host if begin <= r[0] <= end]
        cpu, timepoints = 0, []
        for series in rows:
            samples = [v for v in series if begin <= v[0] <= end]
            require(len(samples) >= 5, label)
            a, b = samples[0], samples[-1]
            require(all(y[1] >= x[1] for x, y in zip(samples, samples[1:])), "process left window")
            cpu += (b[1] - a[1]) * 100e9 / (b[0] - a[0])
            timepoints.append(samples)
        # One sample per live tree per sweep. Reject samples separated by more than 25 ms.
        combined = []
        if rows:
            for t, _, _, _ in timepoints[0]:
                near = [min(s, key=lambda a: abs(a[0] - t)) for s in timepoints]
                if max(abs(x[0] - t) for x in near) <= 25e6:
                    combined.append(sum(x[2] for x in near) / 2**20)
            require(len(combined) >= 5, "unpaired RSS")
        windows.append(dict(window=label, start_s=begin / 1e9, seconds=(end-begin)/1e9,
                            cpu_pct=cpu, peak_rss_mib=max(combined, default=0), matched_samples=len(combined),
                            board_gpu_pct=median_or_none([x[1] for x in gpu]),
                            board_peak_mib=max([x[2] for x in gpu], default=None),
                            board_samples=len(gpu), host_cpu_pct=median_or_none([x[1] for x in pc]),
                            host_ram_mib=median_or_none([x[2]/2**20 for x in pc])))

    for label in ("before", "after"):
        idle = read(source / (label + ".json"))
        require(len(idle["checks"]) == 25 and not any(r[1] for r in idle["checks"]), label)
        platform(label, idle["start"], idle["end"], [])
    for name in groups:
        d = source / name
        plan = trials[name] = read(d / "trial.json")
        mode = plan["engine"]
        require(plan["name"] == name and not plan["after_group"], name)
        require(plan["geometry"] == sha(d / "scene.json"), "source mismatch")
        if body is None:
            body = plan["geometry"]
        require(body == plan["geometry"], "new geometry")
        if mode == "gazebo":
            require(plan["partition"] and plan["partition"] not in partitions, "shared transport")
            partitions.add(plan["partition"])
        world = d / ("drop.sdf" if mode == "gazebo" else "worlds/drop.wbt")
        require(sha(world) == plan["world"], "world mismatch")
        stream = d / "observations.jsonl"
        common = dict(name=name, engine=mode, start_s=plan["start"]/1e9, end_s=plan["end"]/1e9,
                      exit=plan["exit"], remaining=len(plan["after_group"]))
        if plan["invalid"]:
            require(name == "broken-g" and plan["exit"] != 0 and not stream.read_text(), "incorrect fallback")
            output.append(dict(**common, frames=0))
            continue
        require(plan["exit"] == 0, "unexpected return")
        worlds[mode].add(plan["world"])
        frames = read_frames(stream, mode, body, plan["frames"])
        stamps = clocks[name] = [plan["start"] + r["rx_ns"] for r in frames]
        require(stamps[-1] < plan["end"], "clock")
        a, b = stamps[10], stamps[-1]
        seconds = (b-a) / 1e9
        output.append(dict(**common, frames=len(frames), first_s=frames[0]["rx_ns"]/1e9,
                           fps=(len(frames)-11)/seconds, rtf=(frames[-1]["sim_ns"]-frames[10]["sim_ns"])/(b-a),
                           exit_tail_s=(plan["end"]-stamps[-1])/1e9,
                           full_peak_mib=max(r[2] for r in plan["samples"])/2**20,
                           observations_sha256=sha(stream)))
        if name.startswith("s") and not name.startswith("screen"):
            platform(name, a, b, [plan["samples"]])
    require(all(len(s) == 1 for s in worlds.values()), "different worlds")
    for previous, following in zip(layout, layout[1:]):
        if not (len(previous) == len(following) == 1):
            continue
        old, new = previous[0], following[0]
        if old.startswith("s") and new.startswith("s"):
            require(trials[old]["end"] <= trials[new]["start"], "overlap")
            switches.append(dict(previous=old, next=new, direction=old[-1]+"-"+new[-1],
                                 last_to_first_s=(clocks[new][0]-clocks[old][-1])/1e9,
                                 exit_to_first_s=(clocks[new][0]-trials[old]["end"])/1e9))
    for group in layout:
        if len(group) != 2:
            continue
        early, late = sorted(group, key=lambda n: trials[n]["end"])
        begin = max(clocks[n][10] for n in group)
        end = min(clocks[n][-1] for n in group)
        require(end > begin and not (set(trials[early]["seen"]) & set(trials[late]["seen"])), "isolation")
        more = [t for t in clocks[late] if t > trials[early]["end"]]
        require(more, "peer stopped too early")
        label = group[0].rsplit("-", 1)[0]
        platform(label, begin, end, [trials[n]["samples"] for n in group])
        g,w = [trials[n]["samples"] for n in group]
        total = [sum(x[2] for x in (a,b))/2**20 for a in g
                 if abs((b := min(w, key=lambda x: abs(a[0]-x[0])))[0]-a[0]) <= 25e6]
        peak = max(max(row[2] for row in g+w)/2**20, max(total))
        info = dict(pair=label, full_peak_mib=peak, ended_first=early, continued=late, frames_after_exit=len(more),
                    joint_s=(end-begin)/1e9, continued_s=(more[-1]-trials[early]["end"])/1e9)
        for n in group:
            stamps = [t for t in clocks[n] if begin <= t <= end]
            info[n[-1]+"_joint_fps"] = (len(stamps)-1)*1e9/(stamps[-1]-stamps[0])
        overlaps.append(info)
    require("broken-g" in trials and trials["broken-g"]["end"] <= trials["retry-g"]["start"], "recovery")
    for name, rows in (("runs",output),("switches",switches),("overlap",overlaps),("resources",windows)):
        compact(rows, destination / (name+".csv"))
    result = dict(geometry=body, worlds={k: next(iter(v)) for k,v in worlds.items()},
                  storage=read(source/"storage.json"), runs=len(output), frames=sum(r["frames"] for r in output),
                  switches=len(switches), overlap=len(overlaps), idle_checks=50,
                  shortest_continuation=min(r["frames_after_exit"] for r in overlaps),
                  recovery_s=(clocks["retry-g"][0]-trials["broken-g"]["end"])/1e9)
    (destination / "study.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    compute(Path(sys.argv[1]), Path(sys.argv[2]))
