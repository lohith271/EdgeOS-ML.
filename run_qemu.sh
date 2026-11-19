#!/bin/bash
# ==============================================================================
# QEMU Emulation Launcher for Track A Linux Distribution
# Single continuous command line - zero line-break errors
# ==============================================================================

KERNEL="${HOME}/buildroot/output/images/Image"
DTB="${HOME}/buildroot/output/images/bcm2711-rpi-4-b.dtb"
SD="${HOME}/buildroot/output/images/sdcard.img"

if [ ! -f "${KERNEL}" ] || [ ! -f "${SD}" ]; then
    echo "[-] Error: Built images not found."
    exit 1
fi

qemu-img resize -f raw "${SD}" 256M > /dev/null 2>&1 || true

echo "=============================================================="
echo "    Starting QEMU AArch64 Emulation"
echo "    Press 'Ctrl+A' then 'X' to exit QEMU"
echo "=============================================================="

exec qemu-system-aarch64 -M raspi3b -cpu cortex-a53 -m 1G -kernel "${KERNEL}" -dtb "${DTB}" -drive file="${SD}",format=raw,if=sd -append "console=ttyAMA0,115200 root=/dev/mmcblk0p2 rw rootwait" -nographic
