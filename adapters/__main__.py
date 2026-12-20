"""Print one bundled lesson, without network, simulated time or device access."""

import argparse
import sys

from . import MockUAV, MockUGV, MockUSV


def main() -> int:
    sources = {"uav": MockUAV, "ugv": MockUGV, "usv": MockUSV}
    parser = argparse.ArgumentParser(description="Вывести фиксированную учебную запись Dashboard v1.")
    parser.add_argument("platform", choices=sources)
    args = parser.parse_args()
    try:
        payload = sources[args.platform]().read_recording()
    except (OSError, ValueError) as error:
        parser.exit(1, f"Не удалось прочитать учебную запись. {error}\n")
    sys.stdout.buffer.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
