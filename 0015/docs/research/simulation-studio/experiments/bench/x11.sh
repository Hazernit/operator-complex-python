#!/bin/bash
set -eo pipefail
unset LIBGL_ALWAYS_SOFTWARE
unset WAYLAND_DISPLAY DISPLAY DBUS_SESSION_BUS_ADDRESS QT_QPA_PLATFORM

xvfb-run -a -s '-screen 0 1600x1000x24 -nolisten tcp' bash -ec '
  openbox >"$HOME/wm.log" 2>&1 &
  wm=$!
  trap "kill $wm 2>/dev/null || true" EXIT
  sleep .4
  /usr/bin/python3 ../scripts/gui.py ../src168/simulation/gazebo gui
  /usr/bin/python3 ../scripts/camera.py ../src168/simulation/gazebo xvfb
'
