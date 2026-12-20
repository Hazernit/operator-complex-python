#!/usr/bin/env bash
set -eo pipefail
: "${WEBOTS_HOME:?Set WEBOTS_HOME to the unpacked Webots folder}"
if [[ -n ${X11_ROOT:-} ]]; then
  export PATH="$X11_ROOT/usr/bin:/usr/bin:/bin"
  export LD_LIBRARY_PATH="$X11_ROOT/usr/lib/x86_64-linux-gnu"
  export XDG_DATA_DIRS="$X11_ROOT/usr/share:/usr/share" XDG_CONFIG_DIRS="$X11_ROOT/etc/xdg:/etc/xdg"
fi
export HOME="$(mktemp -d /tmp/oc-pair-XXXXXXXX)"
unset WAYLAND_DISPLAY DISPLAY DBUS_SESSION_BUS_ADDRESS QT_QPA_PLATFORM LIBGL_ALWAYS_SOFTWARE
export XDG_RUNTIME_DIR="$HOME/run" XDG_DATA_HOME="$HOME/data" XDG_CONFIG_HOME="$HOME/conf" XDG_CACHE_HOME="$HOME/cache"
mkdir -m 700 "$XDG_RUNTIME_DIR" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME"
ip link set lo up
ip -br a
export GZ_IP=127.0.0.1 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
exec xvfb-run -a -s '-screen 0 1600x1000x24 -nolisten tcp' bash -ec '
openbox >"$HOME/wm.log" 2>&1 &
wm=$!
trap "kill $wm 2>/dev/null || true" EXIT
sleep .35
"$@"
' test "$@"
