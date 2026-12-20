#!/usr/bin/env bash
# Ubuntu 24.04 + Jazzy. No installation, access to the user's display or shared ROS graph.
set -eo pipefail
umask 077
if [[ $# != 1 || -z "$1" ]]; then
    echo "Использование: bash tests/integration/gazebo_tb3_acceptance.sh НОВЫЙ_КАТАЛОГ" >&2
    exit 2
fi
mkdir -m 700 -- "$1"
out=$(realpath -- "$1")
cd "$(dirname "$0")/../.."
work=$(mktemp -d /tmp/operator-tb3-XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
# An optional unpacked X11 toolchain may be used on hosts without system Xvfb.
x11=${OC_X11_TOOLS:-/}
unshare -Urni /usr/bin/env -i HOME="$work" QA="$out" LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 \
    PATH="/usr/sbin:/usr/bin:/bin:$x11/usr/bin" X11_ROOT="$x11" \
    /bin/bash -eo pipefail <<'ISOLATED' 2>&1 | tee "$out/run.log"
ip link set lo up
test "$(ip -o link show | wc -l)" = 1
ip -br address
export XDG_RUNTIME_DIR="$HOME/run" ROS_LOCALHOST_ONLY=1 FASTDDS_BUILTIN_TRANSPORTS=UDPv4
export ROS_DOMAIN_ID=$((1 + RANDOM % 100)) GZ_IP=127.0.0.1 GZ_PARTITION="tb3-qa-$$"
mkdir -m 700 "$XDG_RUNTIME_DIR"
if [[ "$X11_ROOT" != / ]]; then
    export LD_LIBRARY_PATH="$X11_ROOT/usr/lib/x86_64-linux-gnu"
    export XDG_DATA_DIRS="$X11_ROOT/usr/share:/usr/share" XDG_CONFIG_DIRS="$X11_ROOT/etc/xdg:/etc/xdg"
fi
source /opt/ros/jazzy/setup.bash
test "$ROS_DISTRO" = jazzy
date -u +%FT%TZ
git rev-parse HEAD
uname -m
grep PRETTY_NAME /etc/os-release
/usr/bin/python3 -V
cmake --version
gz sim --versions
dpkg-query -W python3-colcon-core python3-pytest ros-jazzy-ament-cmake ros-jazzy-rclpy \
    ros-jazzy-xacro ros-jazzy-nav2-minimal-tb3-sim ros-jazzy-ros-gz-bridge ros-jazzy-sdformat-vendor
src="$PWD/simulation/learning/src"
sha256sum simulation/gazebo/tb3* simulation/learning/src/operator_text_lesson/{CMakeLists.txt,package.xml,text_exchange.py} \
    tests/integration/gazebo_tb3* contracts/training-v1.schema.json >"$QA/sources.sha256"
set -x
mkdir "$HOME/workspace"
(
    cd "$HOME/workspace"
    colcon build --base-paths "$src" --packages-select operator_text_lesson \
        --cmake-args -DPython3_EXECUTABLE=/usr/bin/python3
    colcon test --base-paths "$src" --packages-select operator_text_lesson \
        --event-handlers console_direct+ --return-code-on-test-failure
    colcon test-result --verbose
    cp build/operator_text_lesson/test_results/operator_text_lesson/text_exchange.xunit.xml "$QA/"
)
# A zero-test build must not pass even if colcon returns success.
/usr/bin/python3 -c 'from xml.etree import ElementTree as E
import sys
cases = E.parse(sys.argv[1]).findall(".//testcase")
if len(cases) != 1 or cases[0].get("name") != "test_text_exchange" or any(
        cases[0].find(k) is not None for k in ("skipped", "failure", "error")):
    sys.exit("Тест ROS 2 не прошёл либо не был выполнен")' "$QA/text_exchange.xunit.xml"
/usr/bin/python3 simulation/gazebo/tb3_lesson.py --check
/usr/bin/python3 simulation/gazebo/tb3_lesson.py --probe
/usr/bin/python3 simulation/gazebo/tb3_lesson.py --record "$QA/waffle.json"
/usr/bin/python3 -I -S simulation/gazebo/tb3_recording.py "$QA/waffle.json" --training-v1 "$QA/training.jsonl"
/usr/bin/python3 -I -c 'from jsonschema import Draft202012Validator
import json, sys
from pathlib import Path
schema = Draft202012Validator(json.loads(Path("contracts/training-v1.schema.json").read_bytes()))
lines = Path(sys.argv[1]).read_text().splitlines()
if not 5 <= len(lines) <= 10:
    sys.exit("Неожиданное число меток в учебной телеметрии")
for line in lines:
    schema.validate(json.loads(line))
print("training-v1 PASS", len(lines))' "$QA/training.jsonl"
xvfb-run -a -s '-screen 0 1600x1000x24 -nolisten tcp' \
    /usr/bin/python3 -u tests/integration/gazebo_tb3_gui.py "$QA"
find "$HOME/.gz" -type f -name '*.log' -exec grep -hE 'GL_(RENDERER|VERSION|VENDOR) =' {} + \
    | sort -u || echo "Сведения о рендерере не найдены в журналах Ogre"
sha256sum -c "$QA/sources.sha256"
set +x
echo "Готовы измерения, снимки и протокол. Проверьте визуально оба кадра и журнал."
ISOLATED
(cd "$out" && sha256sum run.log sources.sha256 text_exchange.xunit.xml waffle.json training.jsonl \
    world.png waffle.png >SHA256SUMS.txt)
