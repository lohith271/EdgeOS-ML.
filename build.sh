#!/bin/bash
# ==============================================================================
# Unified Build Automation Script for Track A (Edge ML Custom Linux)
# Reproducible end-to-end build pipeline
# ==============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILDROOT_DIR="${HOME}/buildroot"
LOG_FILE="${HOME}/build_log.txt"

echo "=============================================================="
echo "    Track A: Custom Linux Distribution for Edge ML"
echo "    Target: Raspberry Pi 4 (AArch64 / Cortex-A72)"
echo "=============================================================="

# Ensure clean PATH without Windows spaces
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

# Verify Buildroot source exists
if [ ! -d "${BUILDROOT_DIR}" ]; then
    echo "[-] Buildroot directory not found at ${BUILDROOT_DIR}. Cloning..."
    git clone --depth 1 -b 2024.02 https://github.com/buildroot/buildroot.git "${BUILDROOT_DIR}"
fi

cd "${BUILDROOT_DIR}"

MODE="${1:-baseline}"

if [ "$MODE" == "custom" ]; then
    echo "[+] Mode: Custom ML Distro (Phase 2 Optimized Kernel)"
    # Copy kernel config directly into buildroot board dir
    mkdir -p "${BUILDROOT_DIR}/board/raspberrypi4-64"
    cp "${SCRIPT_DIR}/configs/rpi4_ml_kernel_defconfig" "${BUILDROOT_DIR}/board/raspberrypi4-64/rpi4_ml_kernel_defconfig"
    cp "${SCRIPT_DIR}/configs/rpi4_ml_distro_defconfig" "${BUILDROOT_DIR}/configs/rpi4_ml_distro_defconfig"
    make rpi4_ml_distro_defconfig
else
    echo "[+] Mode: Baseline Stock RPi4 (Phase 1 Baseline)"
    make raspberrypi4_64_defconfig
fi

NPROC=$(nproc)
echo "[+] Starting Buildroot build on ${NPROC} parallel CPU cores..."
echo "[+] Logging output to ${LOG_FILE}"

make -j"${NPROC}"

echo "=============================================================="
echo "[+] BUILD COMPLETED SUCCESSFULLY!"
echo "[+] Generated Bootable Images in: ${BUILDROOT_DIR}/output/images/"
ls -lh "${BUILDROOT_DIR}/output/images/"
echo "=============================================================="
