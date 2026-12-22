"""Standalone Gazebo Harmonic graphics probe for Ubuntu. See gazebo_graphics.md."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess as sp
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simulation.gazebo.fleet_scene import build_world, gui_config, read_catalog


def renderer(log):
    return dict(re.findall(r"\b(GL_RENDERER|GL_VENDOR|GL_VERSION)\s*[:=]\s*([^\r\n]+)", log))


def diagnostics(log):
    return sorted(set(re.findall(
        r'module "[^"]+" is not installed|\S+\.so[.\d]*: cannot open shared object file|'
        r'\[Err\][^\n]+|Segmentation fault|OGRE EXCEPTION[^\n]+', log)))[:30]


def probe(args, env):
    try:
        p = sp.run(args, env=env, stdout=sp.PIPE, stderr=sp.STDOUT,
                   timeout=10, text=True, errors="replace")
        return {"code": p.returncode, "output": p.stdout[:65536]}
    except (OSError, sp.TimeoutExpired) as exc:
        return {"error": str(exc)}


def stop(p):
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, sig)
        except ProcessLookupError:
            break
        for _ in range(50):
            p.poll()
            try:
                os.killpg(p.pid, 0)
            except ProcessLookupError:
                return
            time.sleep(.1)
    p.wait(timeout=3)


def run(out, mesa, seconds):
    out.mkdir(parents=True)
    home = out / "profile"
    home.mkdir(mode=0o700)
    env = dict(os.environ, HOME=str(home), GZ_HOMEDIR=str(home),
               GZ_PARTITION="graphics-" + uuid.uuid4().hex, GZ_IP="127.0.0.1",
               QT_QPA_PLATFORM="xcb", XDG_CONFIG_HOME=str(home / "config"),
               XDG_CACHE_HOME=str(home / "cache"))
    if "XAUTHORITY" not in env:
        env["XAUTHORITY"] = str(Path.home() / ".Xauthority")
    if mesa:
        env.update(LIBGL_ALWAYS_SOFTWARE="1", GALLIUM_DRIVER="llvmpipe",
                   __EGL_VENDOR_LIBRARY_FILENAMES="/usr/share/glvnd/egl_vendor.d/50_mesa.json")
    report = dict(system=platform.platform(), os=platform.freedesktop_os_release()["PRETTY_NAME"],
                  settings={k: env.get(k) for k in ("DISPLAY", "LIBGL_ALWAYS_SOFTWARE",
                            "GALLIUM_DRIVER", "__EGL_VENDOR_LIBRARY_FILENAMES",
                            "MESA_D3D12_DEFAULT_ADAPTER_NAME", "MESA_LOADER_DRIVER_OVERRIDE", "QT_QPA_PLATFORM")},
                  seconds=seconds, status="error", processes={})
    processes = {}
    try:
        for name, cmd in {
            "gpu": ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv"],
            "pci": ["lspci", "-nnk"],
            "gazebo": ["gz", "sim", "--force-version", "8", "--versions"],
            "glx": ["glxinfo", "-B"], "egl": ["eglinfo", "-B"],
        }.items():
            report[name] = probe(cmd, env)
        if report["gazebo"].get("code") != 0:
            report["status"] = "gazebo_unavailable"
            return report
        if report["glx"].get("code", 0) != 0 or not env.get("DISPLAY"):
            report["status"] = "display_unavailable"
            return report
        world, config = out / "harbor.sdf", out / "gui.config"
        world.write_bytes(build_world(read_catalog()))
        config.write_bytes(gui_config())
        for role, flags in (("server", ["-s", "-r", str(world)]),
                            ("gui", ["-g", "--gui-config", str(config)])):
            with (out / (role + ".log")).open("wb") as stream:
                processes[role] = sp.Popen(
                    ["gz", "sim", "--force-version", "8", "-v", "4", *flags],
                    env=env, stdout=stream, stderr=sp.STDOUT, start_new_session=True)
        end = time.monotonic() + seconds
        while time.monotonic() < end and all(p.poll() is None for p in processes.values()):
            time.sleep(.2)
        report["status"] = "observed"
    except OSError as exc:
        report["error"] = str(exc)
    finally:
        for role, p in processes.items():
            report["processes"][role] = {"before_stop": p.poll()}
        for role, p in reversed(processes.items()):
            stop(p)
            report["processes"][role]["exit"] = p.returncode
        logs = list(home.rglob("ogre2.log"))
        raw = "\n".join(f.read_text(errors="replace") for f in logs)
        (out / "ogre.log").write_text(raw)
        report["ogre"] = renderer(raw)
        report["ogre_version"] = re.findall(r"Version \d+\.\d+\.\d+[^\n]*", raw)
        report["errors"] = diagnostics("\n".join(
            (out / (role + ".log")).read_text(errors="replace") for role in processes))
        report["egl_vendors"] = sorted(set(re.findall(
            r"EGL vendor string: ([^\n]+)", report.get("egl", {}).get("output", ""))))
        if report["status"] == "observed":
            report["status"] = classify(report["processes"], report["ogre"], report["errors"])
        (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    return report


def classify(processes, info, errors):
    for role, state in processes.items():
        if state["before_stop"] is not None:
            return role + "_exited"
    if any(s["exit"] not in (0, -2) for s in processes.values()):
        return "shutdown_error"
    if errors:
        return "runtime_error"
    return "renderer_observed" if info.get("GL_RENDERER") else "renderer_unknown"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for this run")
    parser.add_argument("--mesa", action="store_true", help="Force llvmpipe in child processes")
    parser.add_argument("--seconds", type=int, default=15, choices=range(1, 121), metavar="1..120")
    args = parser.parse_args()
    if sys.platform != "linux" or args.output.exists():
        parser.error("Use Linux and a new output directory")
    result = run(args.output.resolve(), args.mesa, args.seconds)
    print(result["status"], result["ogre"], result["processes"])
    sys.exit(0 if result["status"] == "renderer_observed" else 1)
