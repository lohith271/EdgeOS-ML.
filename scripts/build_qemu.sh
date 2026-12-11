#!/usr/bin/env bash
set -euo pipefail
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
work=${EDGEOS_WORK_DIR:-"$HOME/edgeos-qemu"}
source_dir=${EDGEOS_BUILDROOT_DIR:-"$work/buildroot-2024.02"}
if [[ -z ${EDGEOS_BUILDROOT_DIR:-} ]] && grep -qsx 'export BR2_VERSION := 2024.02' "$HOME/buildroot/Makefile"; then
    source_dir="$HOME/buildroot"
fi
out="$work/custom"
jobs=${EDGEOS_JOBS:-4}
mkdir -p "$work" "$out"
if [[ ! -x "$repo/board/qemu-edge-ml/post-build.sh" ]]; then
    chmod +x "$repo/board/qemu-edge-ml/post-build.sh"
fi
case "$(realpath "$out")" in /mnt/*) echo 'Set EDGEOS_WORK_DIR to a Linux-native path.' >&2; exit 2 ;; esac
if [[ ! -d "$source_dir" ]]; then
    git clone --depth 1 --branch 2024.02 https://github.com/buildroot/buildroot.git "$source_dir"
fi
if ! grep -qx 'export BR2_VERSION := 2024.02' "$source_dir/Makefile"; then
    echo "Expected Buildroot 2024.02 at $source_dir" >&2
    exit 2
fi
if [[ -z ${EDGEOS_DL_DIR:-} && "$source_dir" == "$HOME/buildroot" && -d "$source_dir/dl" ]]; then
    export BR2_DL_DIR="$source_dir/dl"
else
    export BR2_DL_DIR=${EDGEOS_DL_DIR:-"$work/downloads"}
fi
make_args=(-C "$source_dir" "O=$out" "BR2_EXTERNAL=$repo")
make "${make_args[@]}" qemu_edge_ml_defconfig
grep -qx 'BR2_PACKAGE_EDGEOS_ML_WHEELS=y' "$out/.config"
grep -qx 'BR2_TOOLCHAIN_EXTERNAL_ARM_AARCH64=y' "$out/.config"
if [[ ${1:-} == --configure ]]; then exit 0; fi
make "${make_args[@]}" -j"$jobs" 2>&1 | tee "$work/custom-build.log"
make "${make_args[@]}" legal-info 2>&1 | tee "$work/custom-legal.log"
mkdir -p "$work/artifacts"
cp "$out"/build/linux-6.1.160/.config "$work/artifacts/kernel.config"
cp "$out"/legal-info/manifest.csv "$work/artifacts/buildroot-packages.csv"
cp "$repo/package/edgeos-ml-wheels/wheels.txt" "$work/artifacts/arm64-wheels.txt"
mkdir -p "$work/artifacts/wheel-notices"
for metadata in "$out"/target/usr/lib/python3.11/site-packages/*.dist-info; do
    name=$(basename "$metadata")
    mkdir -p "$work/artifacts/wheel-notices/$name"
    find "$metadata" -maxdepth 1 -type f \
        \( -name 'LICENSE*' -o -name 'NOTICE*' -o -name METADATA \) \
        -exec cp '{}' "$work/artifacts/wheel-notices/$name/" ';'
done
sha256sum "$out/images/Image" "$out/images/rootfs.ext4" > "$work/artifacts/images.sha256"
printf 'Kernel: %s\nFilesystem: %s\n' "$out/images/Image" "$out/images/rootfs.ext4"
