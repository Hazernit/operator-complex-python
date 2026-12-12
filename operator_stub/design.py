"""Keep the original Qt design imports working during desktop migration."""

from frontend.desktop.design import (
    COLORS,
    MOTION,
    SPACE,
    STYLE,
    FleetCardWidget,
    PlatformDelegate,
    Sparkline,
    draw_symbol,
    icon,
)

__all__ = [
    "COLORS",
    "MOTION",
    "SPACE",
    "STYLE",
    "FleetCardWidget",
    "PlatformDelegate",
    "Sparkline",
    "draw_symbol",
    "icon",
]
