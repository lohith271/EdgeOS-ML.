#!/bin/sh
# ==============================================================================
# Buildroot Post-Build Script for Raspberry Pi 4 (AArch64 / Track A)
# Executed after package build and target rootfs creation, before packaging.
# ==============================================================================

set -u
set -e

BOARD_DIR="$(dirname "$0")"

# 1. Enable serial console and HDMI console on tty1
if [ -e "${TARGET_DIR}/etc/inittab" ]; then
    grep -qE '^tty1::' "${TARGET_DIR}/etc/inittab" || \
    sed -i '/GENERIC_SERIAL/a\
tty1::respawn:/sbin/getty -L tty1 0 vt100 # HDMI console' "${TARGET_DIR}/etc/inittab"
elif [ -d "${TARGET_DIR}/etc/systemd" ]; then
    mkdir -p "${TARGET_DIR}/etc/systemd/system/getty.target.wants"
    ln -sf /lib/systemd/system/getty@.service \
       "${TARGET_DIR}/etc/systemd/system/getty.target.wants/getty@tty1.service"
fi

# 2. Ensure permissions on init scripts and ML application
if [ -d "${TARGET_DIR}/etc/init.d" ]; then
    chmod 755 "${TARGET_DIR}"/etc/init.d/S* 2>/dev/null || true
fi

if [ -f "${TARGET_DIR}/opt/ml_app/inference.py" ]; then
    chmod 755 "${TARGET_DIR}/opt/ml_app/inference.py"
fi

# 3. Create persistent/mount points if needed
mkdir -p "${TARGET_DIR}/tmp" "${TARGET_DIR}/run" "${TARGET_DIR}/var/log"

exit 0
