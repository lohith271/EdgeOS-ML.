#!/bin/bash
# ==============================================================================
# Script: Apply Custom Kernel Defconfig & Rebuild (Phase 2)
# ==============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILDROOT_DIR="${HOME}/buildroot"
KERNEL_DEFCONFIG="${SCRIPT_DIR}/configs/rpi4_ml_kernel_defconfig"

echo "=============================================================="
echo "    Applying Phase 2 Custom Kernel Configuration"
echo "=============================================================="

export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
cd "${BUILDROOT_DIR}"

# Locate extracted Linux build tree
LINUX_DIR=$(ls -d output/build/linux-[0-9]* 2>/dev/null || ls -d output/build/linux-custom 2>/dev/null || true)

if [ -z "${LINUX_DIR}" ] || [ ! -d "${LINUX_DIR}" ]; then
    echo "[-] Linux kernel source has not been unpacked yet in output/build."
    echo "[-] Run 'make linux-extract' or full 'make' first."
    exit 1
fi

echo "[+] Linux build directory found at: ${LINUX_DIR}"
echo "[+] Copying custom kernel defconfig..."
cp "${KERNEL_DEFCONFIG}" "${LINUX_DIR}/arch/arm64/configs/rpi4_ml_defconfig"

# Reconfigure kernel with custom defconfig
echo "[+] Rebuilding kernel with optimized settings..."
make linux-dirclean
make linux-rebuild -j$(nproc)

echo "[+] Updating bootable SD card image..."
make -j$(nproc)

echo "=============================================================="
echo "[+] Custom Kernel Build Finished!"
ls -lh output/images/Image output/images/sdcard.img
echo "=============================================================="
