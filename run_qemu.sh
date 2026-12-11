#!/bin/bash
# The ARM64 virt target is the default. Keep the earlier board experiment available.
if [ "${1:-}" != --raspi3-experimental ]; then
    script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
    exec bash "$script_dir/scripts/run_qemu.sh" "$@"
fi
shift

# ==============================================================================
# QEMU Emulation Launcher & Hardware Limitation Documentation
# Target Architecture: Raspberry Pi 4 Model B (AArch64 / Cortex-A72)
# ==============================================================================

set -euo pipefail

IMAGES_DIR="${HOME}/buildroot/output/images"
KERNEL="${IMAGES_DIR}/Image"
DTB="${IMAGES_DIR}/bcm2711-rpi-4-b.dtb"
SD="${IMAGES_DIR}/sdcard.img"

echo "=============================================================="
echo "    EdgeOS-ML QEMU AArch64 Emulation Launcher                 "
echo "=============================================================="

# Pre-flight checks
if [ ! -f "${KERNEL}" ] || [ ! -f "${SD}" ]; then
    echo "[-] Error: Built firmware images not found in ${IMAGES_DIR}."
    echo "    Please run './build.sh custom' first to generate target images."
    exit 1
fi

echo "[*] ARCHITECTURAL EMULATION LIMITATION NOTICE:"
echo "    1. The target SoC for Track A is Broadcom BCM2711 (Raspberry Pi 4)."
echo "    2. Standard upstream QEMU (v8.2.x) supports 'raspi3b' (BCM2837 / Cortex-A53),"
echo "       but does NOT include a complete peripheral model for BCM2711 (Raspberry Pi 4B)."
echo "    3. Attempting to boot a BCM2711 device tree (bcm2711-rpi-4-b.dtb) on a raspi3b"
echo "       machine model will fail or stall during peripheral clock initialization."
echo ""
echo "    Options for emulation & testing:"
echo "    A) Physical Hardware: Flash '${SD}' to MicroSD card and boot on Raspberry Pi 4B."
echo "    B) QEMU Virt Platform: Compile a kernel with CONFIG_VIRTIO support and boot with -M virt."
echo "    C) Experimental: Attempt boot using raspi3b compatibility mode."
echo "=============================================================="

read -p "Do you want to attempt experimental raspi3b boot? [y/N]: " choice || choice="n"
if [[ "$choice" =~ ^[Yy]$ ]]; then
    echo "[+] Launching QEMU (Press Ctrl+A then X to terminate)..."
    exec qemu-system-aarch64 \
        -M raspi3b \
        -cpu cortex-a53 \
        -m 1G \
        -kernel "${KERNEL}" \
        -dtb "${DTB}" \
        -drive file="${SD}",format=raw,if=sd \
        -append "console=ttyAMA0,115200 root=/dev/mmcblk0p2 ro rootwait" \
        -nographic
else
    echo "[+] Exited. For physical deployment, use 'dd if=${SD} of=/dev/sdX bs=4M status=progress'."
fi
