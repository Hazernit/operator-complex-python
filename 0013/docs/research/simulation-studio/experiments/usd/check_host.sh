#!/usr/bin/env bash
# Read local hardware information. Requires a C compiler and libvulkan-dev.
set -euo pipefail
export LC_ALL=C
cd -- "$(dirname -- "$0")"
printf 'Capture UTC = %s\n' "$(date -u +%FT%TZ)"
grep ^PRETTY_NAME= /etc/os-release
uname -smr
grep -m1 -E '^model name' /proc/cpuinfo
grep -m1 -E '^cpu cores' /proc/cpuinfo
printf 'Logical processors online = %s\n' "$(getconf _NPROCESSORS_ONLN)"
grep ^MemTotal /proc/meminfo
printf 'Space available in work area (bytes) = %s\n' "$(df -B1 --output=avail . | tail -1 | tr -d ' ')"
backing=$(findmnt -no SOURCE --target .)
if [[ -b "$backing" ]]; then
    printf 'Storage ROTA,TYPE,TRAN\n'
    lsblk -inso ROTA,TYPE,TRAN "$backing"
fi
python3 --version
for cmd in isaacsim isaac-sim.sh isaac-sim.compatibility_check.sh; do
    if command -v "$cmd" >/dev/null; then
        printf '%s in PATH = yes\n' "$cmd"
    else
        printf '%s in PATH = no\n' "$cmd"
    fi
done
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free,compute_cap --format=csv
binary=$(mktemp)
trap 'rm -f -- "$binary"' EXIT
cc -Wall -Wextra -Werror -std=c11 vulkan_probe.c -o "$binary" -lvulkan
VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.json "$binary"
