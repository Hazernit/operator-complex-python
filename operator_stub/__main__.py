"""Legacy import alias. Both paths refer to the same Desktop module."""
import sys

from frontend.desktop import app as _desktop

if __name__ == "__main__":
    raise SystemExit(_desktop.main())

sys.modules[__name__] = _desktop
