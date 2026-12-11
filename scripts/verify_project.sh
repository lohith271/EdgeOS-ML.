#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
work=${EDGEOS_WORK_DIR:-"$HOME/edgeos-qemu"}
export EDGEOS_EVIDENCE_DIR=${EDGEOS_EVIDENCE_DIR:-"$work/evidence"}
mkdir -p "$EDGEOS_EVIDENCE_DIR"
exec > >(tee "$EDGEOS_EVIDENCE_DIR/verification.txt") 2>&1
failed=0
incomplete=0

check() {
    local label=$1
    shift
    if "$@"; then printf 'PASS %s\n' "$label"
    else printf 'FAIL %s\n' "$label"; failed=1
    fi
}

shell_syntax() {
    local script
    for script in scripts/{build_qemu,prepare_baseline,run_qemu,setup_environment,test_qemu,verify_project,demo_qemu,record_qemu_demo}.sh; do
        bash -n "$script" || return 1
    done
    for script in board/qemu-edge-ml/post-build.sh board/qemu-edge-ml/guest_checks.sh board/qemu-edge-ml/overlay/etc/init.d/*; do
        sh -n "$script" || return 1
    done
}

artifact_check() {
    local images="$work/custom/images"
    test -s "$images/Image" && test -s "$images/rootfs.ext4" &&
        file "$images/Image" | grep -iq 'ARM64' &&
        file -L "$images/rootfs.ext4" | grep -qi 'ext4 filesystem' &&
        grep -qx 'CONFIG_ARM64=y' "$work/artifacts/kernel.config" &&
        test -s "$work/artifacts/buildroot-packages.csv"
}

check 'QEMU host tools' bash scripts/setup_environment.sh
check 'Shell script syntax' shell_syntax
check 'Host unit tests' python3 -m unittest discover -s tests -v
check 'Buildroot 2024.02 resolves the QEMU defconfig' bash scripts/build_qemu.sh --configure
if [[ ${1:-} == --static ]]; then
    printf 'SKIPPED guest runs and comparison requested by --static\n'
elif [[ -s "$work/custom/images/Image" && -s "$work/custom/images/rootfs.ext4" ]]; then
    check 'ARM64 kernel, ext4 image, effective config and package manifest' artifact_check
    check 'Custom boot and shell, real inference and startup service, mounts, firewall and hardening' bash scripts/test_qemu.sh
    if [[ -s "$work/baseline/provisioned" ]]; then
        check 'Debian baseline and measured comparative benchmarks' python3 scripts/benchmark_qemu.py --boots "${EDGEOS_BENCHMARK_BOOTS:-3}"
    else
        printf 'NOT VERIFIED Debian guest and comparison. No provisioned stock disk.\n'
        incomplete=1
    fi
else
    printf 'NOT VERIFIED guest boots, inference, runtime security and benchmarks. No built custom images.\n'
    incomplete=1
fi
if ((failed)); then exit 1; fi
if ((incomplete)); then exit 2; fi
