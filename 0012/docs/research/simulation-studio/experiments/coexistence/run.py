"""Isolated study of two local processes on Linux. Use ../paired/isolate.sh in a private namespace."""
import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

import psutil

paired = Path(__file__).resolve().parents[1] / "paired"
sys.path.insert(0, str(paired))
from stage import write

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("out", type=Path)
parser.add_argument("--cycles", type=int, default=5)
parser.add_argument("--overlaps", type=int, default=3, help="per stop direction")
parser.add_argument("--capture", action="store_true", help="separate display session only")
args = parser.parse_args()
if set(psutil.net_if_addrs()) != {"lo"} or not os.getenv("DISPLAY"):
    parser.error("Use a private loopback-only namespace and virtual display")
if args.cycles < 1 or args.overlaps < 1:
    parser.error("use positive counts")
out = args.out.resolve()
out.mkdir()
web = Path(os.environ["WEBOTS_HOME"]).resolve()
gz = Path("/opt/ros/jazzy")
assert (gz / "setup.bash").is_file() and (web / "webots").is_file()
clock = time.monotonic_ns
token = uuid.uuid4().hex
base = clock()
G, W = "gazebo", "webots"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def du(path, *flags):
    return int(sp.check_output(["du", "-sB1", *flags, str(path)], text=True).split()[0])


def resources():
    disk = {name: {"allocated": du(p), "apparent": du(p, "--apparent-size")}
            for name, p in (("ros_jazzy_prefix", gz), ("webots", web))}
    save = web.parent / "webots.tar.bz2"
    if save.exists():
        disk["webots_archive"] = save.stat().st_size
    return disk


def check_pids():
    # Report only processes in our private network namespace or marked by this run.
    mine = os.readlink("/proc/self/ns/net")
    rows = []
    for proc in psutil.process_iter(["name", "pid"]):
        try:
            if proc.pid == os.getpid():
                continue
            if os.readlink(f"/proc/{proc.pid}/ns/net") != mine:
                continue
            if proc.environ().get("OC_STUDY_ID") == token:
                rows.append([proc.pid, proc.info["name"]])
        except (OSError, psutil.Error):
            pass
    return rows


def capture(path):
    import gi
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk
    window = Gdk.get_default_root_window()
    image = Gdk.pixbuf_get_from_window(window, 0, 0, 1280, 360)
    if not image or not image.savev(str(path), "png", [], []):
        raise RuntimeError("no screenshot")


def stage(name, engine, frames, bad=False):
    d = out / name
    d.mkdir()
    geometry = write(d)
    sdf, wbt = d / "drop.sdf", d / "worlds/drop.wbt"
    sdf.write_text(sdf.read_text().replace("<shadows>true", "<shadows>false")
                   .replace("<cast_shadows>true", "<cast_shadows>false")
                   .replace('<physics name="step"', '<physics name="time_step"')
                   .replace("</geometry></collision>", "</geometry><surface><bounce>"
                            "<restitution_coefficient>0</restitution_coefficient><threshold>0.01"
                            "</threshold></bounce></surface></collision>"))
    wbt.write_text(wbt.read_text().replace("castShadows TRUE", "castShadows FALSE")
                   .replace("basicTimeStep 10", 'basicTimeStep 10 contactProperties [ ContactProperties '
                            '{ bounce 0 bounceVelocity 0.01 bumpSound "" rollSound "" slideSound "" } ]'))
    if bad:
        sdf.write_text('<sdf version="1.10"><world name="broken">')
    model = sdf if engine == G else wbt
    return dict(name=name, engine=engine, frames=frames, geometry=geometry, invalid=bad,
                world=hashlib.sha256(model.read_bytes()).hexdigest())


class Trial:
    def __init__(self, plan, sandbox):
        self.info = plan
        self.name = plan["name"]
        self.engine = engine = plan["engine"]
        self.d = out / self.name
        home = sandbox / self.name
        home.mkdir()
        for sub in ("config", "cache", "data", "run"):
            (home / sub).mkdir(mode=0o700)
        env = {k: os.environ[k] for k in ("PATH", "DISPLAY", "XAUTHORITY", "XDG_DATA_DIRS",
               "XDG_CONFIG_DIRS", "LD_LIBRARY_PATH", "LANG", "GZ_IP") if k in os.environ}
        env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_CACHE_HOME=str(home / "cache"),
                   XDG_DATA_HOME=str(home / "data"), XDG_RUNTIME_DIR=str(home / "run"),
                   OC_STUDY_ID=token, OC_MODE=engine, OC_VIEW=str(sandbox / (engine + ".so")),
                   OC_OUT=str(self.d), OC_N=str(plan["frames"]), OC_SCENE=plan["geometry"],
                   OC_VIDEO=str(int(args.capture)), GZ_PARTITION="oc-c-" + uuid.uuid4().hex,
                   ROS_AUTOMATIC_DISCOVERY_RANGE="LOCALHOST", PYTHONDONTWRITEBYTECODE="1")
        if engine == G:
            cmd = ["bash", "-ec", 'source /opt/ros/jazzy/setup.bash; exec /usr/bin/python3 "$1"',
                   "observer", str(paired / "observe.py")]
        else:
            env["WEBOTS_HOME"] = str(web)
            cmd = [str(web / "webots"), "--batch", "--mode=realtime", "--stdout", "--stderr",
                   "--no-rendering", "--minimize", "--port=12451", str(self.d / "worlds/drop.wbt")]
        with (self.d / "run.log").open("w") as stream:
            plan["start"] = clock() - base
            env["OC_T0"] = str(base + plan["start"])
            self.p = sp.Popen(cmd, cwd=self.d, env=env, stdout=stream, stderr=sp.STDOUT, start_new_session=True)
        self.root = psutil.Process(self.p.pid)
        self.seen = {}
        plan["pid"] = self.p.pid
        plan["partition"] = env["GZ_PARTITION"] if engine == G else None
        plan["samples"] = []
        self.alive = True

    def poll(self):
        if not self.alive:
            return
        t = clock() - base
        if self.p.poll() is not None:
            self.info.update(exit=self.p.returncode, end=t)
            self.alive = False
            self.info["seen"] = self.seen
            return
        if (t - self.info["start"]) > 50e9:
            self.stop()
            raise TimeoutError(self.name)
        try:
            tree = [self.root, *self.root.children(recursive=True)]
            rss, cpu = 0, 0
            for proc in tree:
                with proc.oneshot():
                    times = proc.cpu_times()
                    cpu += times.user + times.system
                    rss += proc.memory_info().rss
                    self.seen[proc.pid] = proc.name()
            self.info["samples"].append([t, round(cpu, 4), rss, len(tree)])
        except psutil.Error:
            pass

    def stop(self):
        if self.p.poll() is None:
            os.killpg(self.p.pid, signal.SIGTERM)
            try:
                self.p.wait(5)
            except sp.TimeoutExpired:
                os.killpg(self.p.pid, signal.SIGKILL)
                self.p.wait()


def host_sample():
    ram = psutil.virtual_memory()
    host.append([clock() - base, psutil.cpu_percent(), ram.total - ram.available])


def idle(label):
    start = clock() - base
    log = []
    for _ in range(25):
        host_sample()
        log.append([clock() - base, check_pids()])
        time.sleep(.2)
    write_json(out / (label + ".json"), dict(start=start, end=clock()-base, checks=log))


def board_reader(process):
    for line in process.stdout:
        try:
            gpu, mem = map(int, line.strip().split(","))
        except ValueError:
            continue
        board.append([clock() - base, gpu, mem])


def group(plans, sandbox):
    active = []
    captured = 0
    try:
        for plan in plans:
            active.append(Trial(plan, sandbox))
        while any(item.alive for item in active):
            for item in active:
                item.poll()
            host_sample()
            if args.capture and captured < 3 and all(item.alive for item in active):
                if all((t.d / "observations.jsonl").exists() and
                       len((t.d / "observations.jsonl").read_text().splitlines()) >= (3, 24, 70)[captured]
                       for t in active):
                    capture(out / ("windows-" + str(captured) + ".png"))
                    captured += 1
            time.sleep(.05)
    finally:
        for item in active:
            item.stop()
    leftovers = check_pids()
    for trial in active:
        plan = trial.info
        plan["after_group"] = leftovers
        write_json(trial.d / "trial.json", plan)
        print(trial.name, plan["exit"], "remaining", leftovers, flush=True)
    if leftovers:
        raise RuntimeError("lingering processes")


if __name__ == "__main__":
    host, board = [], []
    with tempfile.TemporaryDirectory(prefix="coexist-", dir=Path.home()) as tmp:
        sandbox = Path(tmp)
        for engine, x in ((G, 0), (W, 640)):
            code = (paired / "view.c").read_text().replace("RootWindow(d,i),0,0,640", f"RootWindow(d,i),{x},0,640")
            sp.run(["gcc", "-O2", "-fPIC", "-shared", "-x", "c", "-", "-lX11", "-o",
                    str(sandbox / (engine + ".so"))], text=True, input=code, check=True)
        tests = []
        if args.capture:
            tests.append([stage("screen-g", G, 130), stage("screen-w", W, 180)])
        else:
            for i in range(1, args.cycles + 1):
                for engine in (G, W):
                    tests.append([stage(f"s{i:02}-{engine[0]}", engine, 110)])
            tests.append([stage("s-final-g", G, 110)])
            for i in range(1, args.overlaps + 1):
                for short in (G, W):
                    tests.append([stage(f"p{i:02}-{short[0]}first-{engine[0]}", engine,
                                        145 if engine == short else 310) for engine in (G, W)])
            tests += [[stage("broken-g", G, 110, bad=True)], [stage("retry-g", G, 110)]]
        write_json(out / "storage.json", resources())
        write_json(out / "layout.json", [[p["name"] for p in group_] for group_ in tests])
        probe = None
        if shutil.which("nvidia-smi"):
            probe = sp.Popen(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used",
                              "--format=csv,nounits,noheader", "-lms", "200"],
                             stdout=sp.PIPE, stderr=sp.DEVNULL, text=True)
            reader = threading.Thread(target=board_reader, args=(probe,), daemon=True)
            reader.start()
        try:
            psutil.cpu_percent()
            idle("before")
            for plans in tests:
                group(plans, sandbox)
            idle("after")
        finally:
            if probe:
                probe.terminate()
                probe.wait()
                reader.join(2)
            write_json(out / "board.json", board)
            write_json(out / "host.json", host)
