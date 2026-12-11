#!/bin/bash
# ==============================================================================
# Unified Build Automation Script for Track A (Edge ML Custom Linux)
# Target Architecture: Raspberry Pi 4 Model B (AArch64 / Cortex-A72)
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILDROOT_DIR="${HOME}/buildroot"
BUILDROOT_VERSION="2024.02"
LOG_FILE="${SCRIPT_DIR}/build_log.txt"

echo "=============================================================="
echo "    Track A: Application-Specific Linux Distribution for ML"
echo "    Target Platform: Raspberry Pi 4 Model B (ARM64)"
echo "    Build Pipeline : Buildroot ${BUILDROOT_VERSION} LTS"
echo "=============================================================="

# Check host build dependencies
MISSING_DEPS=()
for tool in git make gcc g++ bison flex sed perl which patch gzip bzip2 tar; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        MISSING_DEPS+=("$tool")
    fi
done

if [ ${#MISSING_DEPS[@]} -gt 0 ]; then
    echo "[-] ERROR: Missing required host build tools: ${MISSING_DEPS[*]}"
    echo "    On Debian/Ubuntu: sudo apt update && sudo apt install -y build-essential libncurses-dev git bison flex libssl-dev"
    exit 1
fi

# Ensure clean PATH without Windows spaces
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

# Verify Buildroot repository and release version
if [ ! -d "${BUILDROOT_DIR}" ]; then
    echo "[+] Cloning Buildroot ${BUILDROOT_VERSION} LTS into ${BUILDROOT_DIR}..."
    git clone --depth 1 -b "${BUILDROOT_VERSION}" https://github.com/buildroot/buildroot.git "${BUILDROOT_DIR}"
else
    echo "[+] Found existing Buildroot workspace at ${BUILDROOT_DIR}"
    DETECTED_VER=""
    if [ -f "${BUILDROOT_DIR}/Makefile" ]; then
        DETECTED_VER=$(grep -E "^export BR2_VERSION := " "${BUILDROOT_DIR}/Makefile" 2>/dev/null | awk '{print $4}' || true)
    fi
    if [ -z "${DETECTED_VER}" ] && [ -d "${BUILDROOT_DIR}/.git" ]; then
        DETECTED_VER=$(git -C "${BUILDROOT_DIR}" describe --tags --always 2>/dev/null || true)
    fi

    if [ -n "${DETECTED_VER}" ]; then
        case "${DETECTED_VER}" in
            *${BUILDROOT_VERSION}*)
                echo "[+] Verified existing Buildroot workspace matches intended release: ${DETECTED_VER}"
                ;;
            *)
                echo "[-] ERROR: Existing Buildroot workspace version '${DETECTED_VER}' does not match intended release '${BUILDROOT_VERSION}'."
                echo "    To guarantee build reproducibility, please checkout '${BUILDROOT_VERSION}' in ${BUILDROOT_DIR}"
                echo "    or remove the existing workspace and re-run to clone cleanly:"
                echo "    rm -rf ${BUILDROOT_DIR} && ./build.sh ${MODE}"
                exit 1
                ;;
        esac
    else
        echo "[!] WARNING: Could not verify Buildroot release version in ${BUILDROOT_DIR}. Proceeding with caution."
    fi
fi

cd "${BUILDROOT_DIR}"

MODE="${1:-custom}"

if [ "$MODE" = "custom" ]; then
    echo "[+] Selected Mode: Custom ML Distro (Track A Optimized)"
    
    # 1. Sync board scripts and custom kernel configuration
    mkdir -p "${BUILDROOT_DIR}/board/raspberrypi4-64"
    if [ -d "${SCRIPT_DIR}/board/raspberrypi4-64" ]; then
        echo "[+] Syncing board scripts and configuration..."
        cp -r "${SCRIPT_DIR}/board/raspberrypi4-64/"* "${BUILDROOT_DIR}/board/raspberrypi4-64/"
        chmod +x "${BUILDROOT_DIR}/board/raspberrypi4-64/"*.sh 2>/dev/null || true
    fi
    cp "${SCRIPT_DIR}/configs/rpi4_ml_kernel_defconfig" "${BUILDROOT_DIR}/board/raspberrypi4-64/rpi4_ml_kernel_defconfig"
    
    # 2. Sync rootfs overlay into buildroot directory
    echo "[+] Syncing rootfs overlay into Buildroot workspace..."
    rm -rf "${BUILDROOT_DIR}/rootfs_overlay"
    cp -r "${SCRIPT_DIR}/rootfs_overlay" "${BUILDROOT_DIR}/rootfs_overlay"
    
    # Ensure proper permissions on overlay binaries and scripts
    chmod 755 "${BUILDROOT_DIR}/rootfs_overlay/etc/init.d/"*
    chmod 755 "${BUILDROOT_DIR}/rootfs_overlay/opt/ml_app/inference.py"
    
    # 3. Apply custom defconfig
    cp "${SCRIPT_DIR}/configs/rpi4_ml_distro_defconfig" "${BUILDROOT_DIR}/configs/rpi4_ml_distro_defconfig"
    make rpi4_ml_distro_defconfig
else
    echo "[+] Selected Mode: Baseline Stock RPi4"
    make raspberrypi4_64_defconfig
fi

NPROC=$(nproc || echo 4)
echo "[+] Starting Buildroot compilation across ${NPROC} parallel threads..."
echo "[+] Logging output to ${LOG_FILE}"

make -j"${NPROC}" 2>&1 | tee "${LOG_FILE}"

echo "=============================================================="
echo "[+] BUILD COMPLETED SUCCESSFULLY!"
echo "[+] Output artifacts in: ${BUILDROOT_DIR}/output/images/"
ls -lh "${BUILDROOT_DIR}/output/images/"
echo "=============================================================="
