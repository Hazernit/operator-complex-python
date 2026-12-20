"""Generate local SDFormat fixtures. Compare file validation and one lesson invariant.

No simulator, GUI, external assets or robot connections are used. Only evaluate the
closed set generated below. This is intentionally not an arbitrary SDF parser.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import itertools
import json
import math
import platform
import shutil
import subprocess
import xml.etree.ElementTree as ET


CASES = {
    # collision side lengths, x-offset, expected course result
    "matched": ("0.50 0.50 0.10", 0.0, "pass"),
    "thin": ("0.50 0.50 0.01", 0.0, "fail"),
    "offset": ("0.50 0.50 0.10", 0.02, "fail"),
    "decor": (None, 0.0, "fail"),
    "bad_xml": ("0.50 0.50 0.10", 0.0, "unreadable"),
}
TOLERANCE_M = 0.001


def make_xml(name, size, offset):
    collision = "" if size is None else f"""
      <collision name="contact">
        <pose>{offset} 0 0 0 0 0</pose>
        <geometry><box><size>{size}</size></box></geometry>
      </collision>"""
    xml = f"""<sdf version="1.11">
  <model name="plate">
    <static>true</static>
    <link name="plate_body">
      <visual name="paint">
        <pose>0 0 0 0 0 0</pose>
        <geometry><box><size>0.50 0.50 0.10</size></box></geometry>
        <material><diffuse>0 1 0 1</diffuse></material>
      </visual>{collision}
    </link>
  </model>
</sdf>
"""
    return xml.replace("</model>", "</wrong_tag>") if name == "bad_xml" else xml


def faces(part):
    center = [float(v) for v in part.findtext("pose").split()]
    size = [float(v) for v in part.findtext("geometry/box/size").split()]
    if center[3:] != [0, 0, 0] or len(size) != 3 or min(size) <= 0:
        raise ValueError("outside the axis-aligned plate profile")
    return [center[a] + sign * size[a] / 2 for a, sign in itertools.product(range(3), (-1, 1))]


def check_course_goal(path):
    try:
        body = ET.parse(path).find("model/link")
    except ET.ParseError:
        return "unreadable", None
    if body.find("collision") is None:
        return "fail", None
    visual = faces(body.find("visual"))
    collision = faces(body.find("collision"))
    delta = max(abs(x - y) for x, y in zip(visual, collision, strict=True))
    return ("pass" if delta <= TOLERANCE_M else "fail"), round(delta * 1000, 6)


def main():
    if not shutil.which("gz"):
        raise SystemExit("Load the Gazebo environment first.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="New directory for all fixtures and results")
    root = parser.parse_args().output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    version = subprocess.run(["gz", "sdf", "--versions"], capture_output=True, text=True, check=True)
    env = {"os": platform.freedesktop_os_release().get("PRETTY_NAME"),
           "machine": platform.machine(), "python": platform.python_version(),
           "gz_sdf_versions": (version.stdout + version.stderr).strip(),
           "tolerance_m": TOLERANCE_M}
    rows, logs = [], {}
    for case, (size, offset, expected) in CASES.items():
        path = root / (case + ".sdf")
        path.write_text(make_xml(case, size, offset), encoding="utf-8")
        args = ["gz", "sdf", "-k", path.name]
        proc = subprocess.run(args, cwd=root, text=True, capture_output=True, timeout=15)
        result, delta = check_course_goal(path)
        if result != expected or (delta is not None and not math.isfinite(delta)):
            raise ValueError(case)
        logs[case] = {"command": args, "returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr.replace(str(root) + "/", "")}
        rows.append({"case": case, "gz_exit": proc.returncode, "max_face_delta_mm": delta,
                     "course": result, "sdf_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    with (root / "results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (root / "run.json").write_text(json.dumps({"environment": env, "cases": logs}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
