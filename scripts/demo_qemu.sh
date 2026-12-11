#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
work=${EDGEOS_WORK_DIR:-"$HOME/edgeos-qemu"}
evidence=${EDGEOS_EVIDENCE_DIR:-"$work/evidence"}
printf '\n--- EdgeOS-ML ARM64 Buildroot configuration ---\n'
cat configs/qemu_edge_ml_defconfig
printf '\n--- Kernel and raw filesystem ---\n'
ls -lh "$work/custom/images/Image" "$work/custom/images/rootfs.ext4"
python3 scripts/qemu_guest.py --show-command
printf '\n--- Live ARM64 guest boot, service, predictions, security and inference timing ---\n'
EDGEOS_EVIDENCE_DIR="$evidence/demo" EDGEOS_LIVE_SERIAL=1 bash scripts/test_qemu.sh
printf '\n--- Measured custom versus Debian comparison ---\n'
if [[ -s "$evidence/comparison.md" ]]; then
    cat "$evidence/comparison.md"
else
    python3 scripts/benchmark_qemu.py --boots 1
fi
printf '\n--- Assignment checklist ---\n'
awk -F'|' '
    $2 ~ /^[[:space:]]+[0-9]+[[:space:]]+$/ {
        gsub(/^[[:space:]]+|[[:space:]]+$/, "", $3)
        gsub(/^[[:space:]]+|[[:space:]]+$/, "", $4)
        printf "%2d  %-62s %s\n", $2, $3, $4
    }
' docs/FINAL_REQUIREMENT_MATRIX.md
