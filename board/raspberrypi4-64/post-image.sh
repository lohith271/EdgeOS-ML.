#!/bin/bash
# ==============================================================================
# Buildroot Post-Image Script for Raspberry Pi 4 (AArch64 / Track A)
# Assembles boot partition, kernel, device trees, and rootfs into sdcard.img
# ==============================================================================

set -e

BOARD_DIR="$(dirname "$0")"
BOARD_NAME="$(basename "${BOARD_DIR}")"
GENIMAGE_CFG="${BOARD_DIR}/genimage-${BOARD_NAME}.cfg"
GENIMAGE_TMP="${BUILD_DIR}/genimage.tmp"

# Ensure custom cmdline.txt and config.txt from BOARD_DIR are staged into BINARIES_DIR/rpi-firmware
mkdir -p "${BINARIES_DIR}/rpi-firmware"
if [ -f "${BOARD_DIR}/cmdline.txt" ]; then
    cp "${BOARD_DIR}/cmdline.txt" "${BINARIES_DIR}/rpi-firmware/cmdline.txt"
fi
if [ -f "${BOARD_DIR}/config_4_64bit.txt" ]; then
    cp "${BOARD_DIR}/config_4_64bit.txt" "${BINARIES_DIR}/rpi-firmware/config.txt"
fi

# Generate genimage configuration if board-specific file does not exist
if [ ! -e "${GENIMAGE_CFG}" ]; then
    GENIMAGE_CFG="${BINARIES_DIR}/genimage.cfg"
    FILES=()

    for i in "${BINARIES_DIR}"/*.dtb "${BINARIES_DIR}"/rpi-firmware/*; do
        if [ -e "$i" ]; then
            FILES+=( "${i#${BINARIES_DIR}/}" )
        fi
    done

    KERNEL=$(sed -n 's/^kernel=//p' "${BINARIES_DIR}/rpi-firmware/config.txt" 2>/dev/null || echo "Image")
    FILES+=( "${KERNEL}" )

    BOOT_FILES=$(printf '\t\t\t"%s",\n' "${FILES[@]}")
    if [ -f "${BOARD_DIR}/genimage.cfg.in" ]; then
        sed "s|#BOOT_FILES#|${BOOT_FILES}|" "${BOARD_DIR}/genimage.cfg.in" > "${GENIMAGE_CFG}"
    fi
fi

# Prepare temp directory
trap 'rm -rf "${ROOTPATH_TMP}"' EXIT
ROOTPATH_TMP="$(mktemp -d)"

rm -rf "${GENIMAGE_TMP}"

# Execute genimage to generate final SD card image
genimage \
    --rootpath "${ROOTPATH_TMP}"   \
    --tmppath "${GENIMAGE_TMP}"    \
    --inputpath "${BINARIES_DIR}"  \
    --outputpath "${BINARIES_DIR}" \
    --config "${GENIMAGE_CFG}"

exit $?
