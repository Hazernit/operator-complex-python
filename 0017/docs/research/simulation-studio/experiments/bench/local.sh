#!/bin/bash
# Run only inside the private network namespace created for this experiment.
set -eo pipefail

interfaces="$(ip -o link show)"
if [[ $interfaces != *": lo: "* || $interfaces == *$'\n'* ]]; then
  echo 'Expected a separate network namespace with loopback only.' >&2
  exit 1
fi

HOME="$(mktemp -d /tmp/oc-studio-home-XXXXXXXX)"
export HOME
export XDG_RUNTIME_DIR="$HOME/run" GZ_IP=127.0.0.1
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
mkdir -m 700 "$XDG_RUNTIME_DIR"
source /opt/ros/jazzy/setup.bash
ip link set lo up
ip -br a
exec "$@"
