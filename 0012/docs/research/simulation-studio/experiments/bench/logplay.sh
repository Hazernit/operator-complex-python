#!/bin/bash
set -eo pipefail

export GZ_PARTITION="oc-journal-$$"
mkdir replay
gz sim -s -r -v 3 --seed 2026 --iterations 625 \
  --record-path "$PWD/replay/trial" \
  --record-topic /model/lesson_pendulum/odometry \
  "$PWD/pendulum.sdf" >replay/write.log 2>&1

timeout -k 6s -s INT 17s gz sim -s -r -v 4 \
  --playback "$PWD/replay/trial" --iterations 350 >replay/play.log 2>&1
echo "Playback exit $?"
