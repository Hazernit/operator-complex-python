"""Reproduce the two-block import experiment using only the adjacent trusted Xacro."""
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET


SOURCE = Path(__file__).with_name("sample.urdf.xacro")
TRIALS = 10
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def run(folder, *cmd):
    process = subprocess.run(cmd, cwd=folder, text=True, capture_output=True, timeout=15)
    process.check_returncode()
    return process.stdout, ANSI.sub("", process.stderr).strip()


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def trial(folder, preserve, complete):
    urdf, xacro_log = run(
        folder, "xacro", SOURCE.name, "preserve:=" + str(preserve).lower(),
        "complete:=" + str(complete).lower()
    )
    (folder / "test.urdf").write_text(urdf, encoding="utf-8")
    sdf, convert_log = run(folder, "gz", "sdf", "-p", "test.urdf")
    (folder / "test.sdf").write_text(sdf, encoding="utf-8")
    validated, check_log = run(folder, "gz", "sdf", "-k", "test.sdf")
    stats, stats_log = run(folder, "gz", "sdf", "--inertial-stats", "test.sdf")
    model = ET.fromstring(sdf).find("model")
    mass = float(re.search(r"Total mass of the model:\s*(\S+)", stats).group(1))
    center = [float(re.search(rf"^{key}:\s*(\S+)", stats, re.M).group(1)) for key in "XYZ"]
    inventory = {element: [node.attrib["name"] for node in model.iter(element)]
                 for element in ("link", "joint", "frame", "collision", "visual")}
    # Independent reference, uniform cuboids. This task expects a massive marker in all cases.
    valid = (math.isclose(mass, 1.2, rel_tol=0, abs_tol=1e-6)
             and math.dist(center, [0.09 / 6, 0, 0.08 / 6]) <= 1e-6
             and len(inventory["visual"]) == len(inventory["collision"]) == 2
             and "marker" in inventory["link"] + inventory["frame"]
             and (not preserve or "mount" in inventory["joint"]))
    return {"urdf_sha256": digest(urdf), "sdf_sha256": digest(sdf),
            "exit_codes": {"xacro": 0, "convert": 0, "check": 0, "stats": 0},
            "diagnostics": [xacro_log, convert_log, check_log, stats_log],
            "validation": validated.strip(), "stats": [line.rstrip() for line in stats.splitlines()],
            "inventory": inventory, "mass_kg": mass, "center_m": center,
            "semantic_acceptance": valid}


def main():
    report = {"os": platform.freedesktop_os_release()["PRETTY_NAME"],
              "arch": platform.machine(), "python": platform.python_version(),
              "xacro_sha256": sha256(SOURCE.read_bytes()).hexdigest(), "cases": []}
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        shutil.copyfile(SOURCE, folder / SOURCE.name)
        report["sdformat"] = run(folder, "gz", "sdf", "--versions")[0].strip()
        report["xacro"] = run(folder, "dpkg-query", "-W", "-f=${Version}", "ros-jazzy-xacro")[0]
        for preserve in (False, True):
            for complete in (True, False):
                distinct = {}
                for index in range(1, TRIALS + 1):
                    result = trial(folder, preserve, complete)
                    key = digest(json.dumps(result, sort_keys=True))
                    group = distinct.setdefault(key, {"runs": [], "output": result})
                    group["runs"].append(index)
                report["cases"].append({"preserve": preserve, "complete": complete,
                                        "observations": list(distinct.values())})
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if any(len(case["observations"]) != 1
           or case["observations"][0]["output"]["semantic_acceptance"] != case["complete"]
           for case in report["cases"]):
        raise SystemExit("Results differ from the documented reference. Inspect the JSON.")


if __name__ == "__main__":
    main()
