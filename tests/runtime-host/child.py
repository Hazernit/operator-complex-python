"""Qt Desktop and cooperative Simulation stand-ins for the Linux process fixture."""
import json
import sys
import time
from pathlib import Path


def main():
    component, root, installation_id, launch_id, generation = sys.argv[1:]
    root = Path(root)
    ready = root / "observations" / component
    stop = root / "commands" / component / "1.json"
    expires = time.monotonic() + 45

    def should_stop():
        if time.monotonic() >= expires:
            return True
        if not stop.is_file():
            return False
        command = json.loads(stop.read_text(encoding="utf-8"))
        return (
            command["event"] == "stop_requested"
            and command["component"] == component
            and command["installation_id"] == installation_id
            and command["launch_id"] == launch_id
            and command["generation"] == int(generation)
        )

    if component == "desktop":
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        from operator_stub.__main__ import main as desktop_main

        application = QApplication([sys.argv[0]])
        timer = QTimer()
        timer.setInterval(25)

        def close_if_requested():
            if should_stop() or (root / "close-desktop").exists():
                application.closeAllWindows()
                application.quit()

        timer.timeout.connect(close_if_requested)
        timer.start()
        return desktop_main(["--launcher-ready-file", str(ready / "ready.json"), "--launcher-launch-id", launch_id])

    temporary = ready / "1.tmp"
    temporary.write_text(json.dumps({
        "schema_version": 1, "installation_id": installation_id, "launch_id": launch_id,
        "generation": int(generation), "sequence": 1, "component": component, "event": "ready",
    }), encoding="utf-8")
    temporary.replace(ready / "1.json")
    while not should_stop():
        time.sleep(0.025)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
