"""Fault-injection exercise in a temporary directory, using only two locally generated lesson files.

Never reads installation state, installs an app, downloads a package or grants privileges.
The expected file list lives in this test. It is not a trusted distribution service.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "paired"))
from stage import write


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, name):
    if not condition:
        raise ValueError(name)
    print("ok", name)


def test(root):
    cache = root / "local-media"
    cache.mkdir()
    write(cache)
    target = root / "managed"
    target.mkdir()
    external, history = root / "external.txt", root / "my-recording.txt"
    external.write_text("external placeholder")
    history.write_text("student work")
    before = [digest(external), digest(history)]
    active = target / "current"
    a, b = target / "A", target / "B"
    # Slots use only the two known data files. No third-party redistributables.
    files = ("scene.json", "drop.sdf")
    manifest = {f: digest(cache / f) for f in files}

    def valid(slot, expected):
        return all((slot / f).is_file() and digest(slot / f) == h for f, h in expected.items())

    def stage(slot, required, capacity):
        if any(not (cache / f).is_file() for f in required):
            return "missing"
        if sum((cache / f).stat().st_size for f in required) > capacity:
            return "space"
        slot.mkdir(exist_ok=True)
        for f in required:
            shutil.copyfile(cache / f, slot / f)
        return "verified" if valid(slot, required) else "corrupt"

    def select(slot, expected):
        if not valid(slot, expected):
            return False
        pending = target / "pending"
        pending.write_text(slot.name)
        os.replace(pending, active)
        return True

    def current():
        return target / active.read_text()

    def probe(slot):
        # A narrowly defined content check, not a simulator start.
        return json.loads((slot / "scene.json").read_text())["hz"] == 25

    total = sum((cache / f).stat().st_size for f in files)
    check(stage(a, manifest, total - 1) == "space" and not a.exists(), "space model refuses one byte short")
    check(stage(a, manifest, total) == "verified" and select(a, manifest) and probe(current()), "first local activation")
    check({f.name for f in a.iterdir()} == set(files), "unselected WBT absent")
    original = (cache / "drop.sdf").read_bytes()
    (cache / "drop.sdf").unlink()
    check(stage(b, manifest, total) == "missing" and current() == a, "missing medium leaves A active")
    (cache / "drop.sdf").write_bytes(b"!" + original[1:])
    check(stage(b, manifest, total) == "corrupt" and not select(b, manifest) and current() == a,
          "same-size corruption rejected before activation")
    (cache / "drop.sdf").write_bytes(original)
    spec = json.loads((cache / "scene.json").read_text())
    spec["hz"] = 20
    (cache / "scene.json").write_text(json.dumps(spec, sort_keys=True))
    changed = {f: digest(cache / f) for f in files}
    check(stage(b, changed, total) == "verified" and current() == a, "staged interruption preserves A")
    check(select(b, changed) and not probe(current()), "valid digest with wrong lesson rate fails content check")
    check(select(a, manifest) and probe(current()), "previous set restored")
    shutil.copyfile(a / "scene.json", cache / "scene.json")
    (a / "drop.sdf").write_bytes(b"truncated")
    check(not valid(current(), manifest) and stage(b, manifest, total) == "verified" and select(b, manifest)
          and valid(current(), manifest), "repair from local medium in alternate slot")
    active.unlink()
    for slot in (a, b):
        for f in files:
            (slot / f).unlink()
        slot.rmdir()
    check(not list(target.iterdir()) and before == [digest(external), digest(history)],
          "remove managed lesson only, external file and history intact")
    print("Bytes per selected slot", total)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp))
