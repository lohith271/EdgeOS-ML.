#!/usr/bin/env bash
set -euo pipefail
packages=(build-essential git curl cpio rsync file bc bison flex libncurses-dev libssl-dev unzip
    wget openssl python3 python3-numpy python3-pil qemu-system-arm qemu-utils qemu-efi-aarch64 cloud-image-utils device-tree-compiler e2fsprogs)
if [[ ${1:-} == --install ]]; then
    sudo apt-get update
    sudo apt-get install --no-install-recommends -y "${packages[@]}"
fi
uname -srmo
cat /etc/os-release
free -h
df -h "$HOME"
printf 'Logical CPUs %s\n' "$(nproc)"
for tool in git gcc g++ make python3 qemu-system-aarch64 qemu-img cloud-localds dtc mkfs.ext4; do
    command -v "$tool" || { echo "Missing $tool. Run this script with --install." >&2; exit 1; }
done
qemu-system-aarch64 --version
