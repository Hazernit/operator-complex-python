#!/bin/bash
# Trial 1 is captured separately for each renderer, with extra sample images.
set -eo pipefail
unset DISPLAY WAYLAND_DISPLAY LIBGL_ALWAYS_SOFTWARE DBUS_SESSION_BUS_ADDRESS QT_QPA_PLATFORM

run_camera() {
  local mode="$1" trial="$2"
  local cmd=(/usr/bin/python3 ../scripts/camera.py ../src168/simulation/gazebo "$mode" "$trial")
  if [[ "$mode" == gpu ]]; then
    __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json "${cmd[@]}"
  else
    xvfb-run -a -s '-screen 0 1600x1000x24 -nolisten tcp' "${cmd[@]}"
  fi
}

for trial in {2..10}; do
  if ((trial % 2)); then
    modes=(gpu xvfb)
  else
    modes=(xvfb gpu)
  fi
  for mode in "${modes[@]}"; do
    run_camera "$mode" "$trial"
  done
done
