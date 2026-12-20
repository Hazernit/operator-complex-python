"""Legacy import alias. Both paths refer to the same Desktop module."""
import sys

from frontend.desktop import presentation as _desktop

sys.modules[__name__] = _desktop
