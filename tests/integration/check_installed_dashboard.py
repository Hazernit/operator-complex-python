"""Exercise the normal Ubuntu Desktop Dashboard through X11 and AT-SPI."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import parse_qs

try:
    import gi
except ImportError:
    # Ubuntu installs PyGObject for system Python. The test Backend may run in
    # a Python 3.12 virtual environment with its own application dependencies.
    sys.path.append("/usr/lib/python3/dist-packages")
    import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib
from PIL import ImageGrab

from dashboard_test_backend import local_backend


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from adapters import MockUAV, MockUGV, MockUSV

PANEL = "Оператор · Локальная телеметрия"
MAIN = "Оператор · Единый комплекс · DEMO"
READY = "Данные актуальны"
EMPTY = "Нет данных"
STALE = "Данные устарели"


def wait_for(read, description, timeout=7):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        value = read()
        if value is not None and value is not False:
            return value
        time.sleep(0.08)
    raise AssertionError(f"Timed out: {description}")


def elements(root):
    yield root
    for index in range(root.get_child_count()):
        child = root.get_child_at_index(index)
        if child is not None:
            yield from elements(child)


def accessible(root, name):
    return next((element for element in elements(root) if element.get_name() == name), None)


def application(pid):
    desktop = Atspi.get_desktop(0)
    for index in range(desktop.get_child_count()):
        child = desktop.get_child_at_index(index)
        if child is not None and child.get_process_id() == pid:
            return child
    return None


def mouse(control):
    box = control.get_component_iface().get_extents(Atspi.CoordType.SCREEN)
    assert box.width > 0 and box.height > 0
    xdo("mousemove", box.x + box.width // 2, box.y + box.height // 2, "click", 1)


def xdo(*args):
    return subprocess.run(["xdotool", *map(str, args)], capture_output=True, text=True, timeout=5)


def window(pid, title):
    windows = xdo("search", "--onlyvisible", "--pid", pid).stdout.split()
    return next((wid for wid in windows if xdo("getwindowname", wid).stdout.strip() == title), None)


def popup_open(pid):
    windows = xdo("search", "--onlyvisible", "--pid", pid).stdout.split()
    return any("_NET_WM_WINDOW_TYPE_POPUP_MENU" in subprocess.run(
        ["xprop", "-id", wid, "_NET_WM_WINDOW_TYPE"], capture_output=True, text=True, timeout=3,
    ).stdout for wid in windows)


def open_panel(app, pid):
    menu = wait_for(lambda: accessible(app, "Дополнительные разделы платформы"), "normal Desktop menu", 20)
    mouse(menu)
    # Qt exports this menu as a separate X11 popup. Its last action is
    # «Учебная телеметрия API», selected from the unselected menu by Up.
    wait_for(lambda: popup_open(pid), "Desktop menu popup")
    assert xdo("key", "Up", "Return").returncode == 0
    panel_window = wait_for(lambda: window(pid, PANEL), "live Dashboard window")
    app.clear_cache()
    return wait_for(lambda: accessible(app, PANEL), "live Dashboard accessibility"), panel_window


def set_port(panel, port):
    control = accessible(panel, "Локальный порт API")
    assert control is not None
    value = control.get_value_iface()
    value.set_current_value(float(port))
    if value.get_current_value() != port:
        mouse(control)
        assert xdo("key", "ctrl+a").returncode == 0
        assert xdo("type", "--clearmodifiers", port).returncode == 0
        assert xdo("key", "Tab").returncode == 0
    wait_for(lambda: value.get_current_value() == port, "entered the ephemeral loopback port")


def rows(table):
    table.clear_cache()
    grid = table.get_table_iface()
    height, width = grid.get_n_rows(), grid.get_n_columns()
    return [[grid.get_accessible_at(row, col).get_name() for col in range(width)] for row in range(height)]


def point(value):
    return "—" if value is None else f"{value['x_m']:g} / {value['y_m']:g}"


def cell(value):
    return "—" if value is None else f"{value:g}"


def expected_rows(vehicles, states):
    return [[row["label"], state, point(row["position"]),
             *(cell(row[key]) for key in ("heading_deg", "speed_mps", "battery_pct", "link_pct"))]
            for row, state in zip(vehicles, states, strict=True)]


def capture(panel, path):
    size = panel.get_component_iface().get_extents(Atspi.CoordType.SCREEN)
    assert size.width >= 880 and size.height >= 320
    bounds = (size.x, size.y, size.x + size.width, size.y + size.height)
    ImageGrab.grab(bbox=bounds, xdisplay=os.environ["DISPLAY"]).save(path)


def close_window(wid):
    result = xdo("windowactivate", "--sync", wid, "key", "alt+F4")
    assert result.returncode == 0, result.stderr


def read_trace(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.endswith("}")]


def verify_live(app, pid, evidence):
    panel, panel_window = open_panel(app, pid)
    tables = [node for node in elements(panel) if node.get_role() == Atspi.Role.TABLE]
    table, = [node for node in tables if node.get_table_iface().get_n_columns() == 7]
    sources = (MockUAV(), MockUGV(), MockUSV())
    lessons = [json.loads(source.read_recording()) for source in sources]
    vehicles = [lesson["snapshot"]["vehicles"][0] for lesson in lessons]
    updates = [[event["vehicle"] for event in lesson["updates"]] for lesson in lessons]
    stream_id = "installed-triad-10"
    initial = {"schema_version": 1, "stream_id": stream_id, "sequence": 0, "vehicles": vehicles.copy()}
    observed, sent = [], []
    trace = evidence / "network.jsonl"

    with local_backend(initial, ROOT, trace=trace) as backend:
        def publish(index, source):
            row = source | {"observed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}
            event = {"schema_version": 1, "type": "vehicle_update", "stream_id": stream_id,
                     "sequence": len(sent) + 1, "vehicle": row}
            backend.command("publish", event)
            vehicles[index] = row
            sent.append(event | {"fixture_observed_at": source["observed_at"]})

        def observe(phase, states, *, keep_fresh=None):
            actual = []

            def sample():
                nonlocal actual
                if keep_fresh is not None:
                    keep_fresh()
                try:
                    actual = rows(table)
                except (GLib.Error, AttributeError):
                    # Individual accessibility children can be replaced while
                    # Qt creates the next row. Retrying reads the next render.
                    return None
                return actual == expected_rows(vehicles, states)

            try:
                wait_for(sample, phase)
            except AssertionError as error:
                raise AssertionError(f"{phase}: actual {actual}; expected {expected_rows(vehicles, states)}") from error
            observed.append({"phase": phase, "rows": actual, "sequence": len(sent)})
            print(phase, actual, flush=True)
            capture(panel, evidence / f"dashboard-{phase}.png")

        set_port(panel, backend.port)
        publish(0, vehicles[0])
        publish(1, vehicles[1])
        mouse(wait_for(lambda: accessible(panel, "Подключиться"), "connect button"))
        observe("initial", (READY, READY, EMPTY))
        wait_for(lambda: any(item["type"] == "websocket" for item in read_trace(trace)), "WebSocket subscription")

        publish(2, updates[2][0])
        publish(1, updates[1][0])
        publish(0, updates[0][0])
        observe("all-current", (READY, READY, READY))
        next_refresh = time.monotonic()

        def refresh_other_sources():
            nonlocal next_refresh
            if time.monotonic() >= next_refresh:
                publish(1, updates[1][0])
                publish(2, updates[2][0])
                next_refresh = time.monotonic() + 0.45

        observe("uav-stale", (STALE, READY, READY), keep_fresh=refresh_other_sources)
        publish(0, updates[0][1])
        observe("recovered", (READY, READY, READY), keep_fresh=refresh_other_sources)
        close_window(panel_window)
        wait_for(lambda: window(pid, PANEL) is None, "panel closed")
        wait_for(lambda: any(item["event"] == "disconnect" for item in read_trace(trace)), "WebSocket closed")
        assert window(pid, MAIN) and backend.process.is_alive()

        requests = [item for item in read_trace(trace) if item["event"] == "request"]
        assert len(requests) == 2 and all(item["client"] == "127.0.0.1" for item in requests), requests
        get, websocket = requests
        assert (get["type"], get["method"], get["path"]) == ("http", "GET", "/api/v1/vehicles"), get
        assert (websocket["type"], websocket["path"]) == ("websocket", "/api/v1/telemetry/live"), websocket
        assert parse_qs(websocket["query"]) == {"stream_id": [stream_id], "after": ["2"]}, websocket
        status, _, snapshot = backend.read_snapshot()
        assert status == 200 and json.loads(snapshot) == initial | {"sequence": len(sent), "vehicles": vehicles}

    assert backend.exit_code == 0
    (evidence / "dashboard-state.json").write_text(json.dumps(observed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (evidence / "synthetic-updates.json").write_text(json.dumps(sent, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def check(binary, evidence):
    assert sys.platform.startswith("linux") and os.environ.get("DBUS_SESSION_BUS_ADDRESS") and os.environ.get("DISPLAY")
    assert Atspi.init() == 0
    with (evidence / "desktop-process.log").open("w") as log:
        desktop = subprocess.Popen([binary], cwd=evidence, stdout=log, stderr=subprocess.STDOUT)
        try:
            app = wait_for(lambda: application(desktop.pid), "the installed Qt application", 18)
            verify_live(app, desktop.pid, evidence)
            close_window(wait_for(lambda: window(desktop.pid, MAIN), "Desktop still visible"))
            assert desktop.wait(timeout=12) == 0
        finally:
            if desktop.poll() is None:
                desktop.terminate()
                try:
                    desktop.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    desktop.kill()
                    desktop.wait(timeout=5)
    print("PASS installed Qt Desktop / local REST+WebSocket / three sources / independent staleness and recovery")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=False)
    check(args.binary.resolve(strict=True), args.evidence.resolve())
