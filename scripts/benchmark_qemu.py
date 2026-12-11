#!/usr/bin/env python3
"""Measure uncompressed images and boot and inference inside both guests."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import statistics
import subprocess

from qemu_guest import CPU, CPUS, MACHINE, QEMU, RAM_MIB, WORK
from test_qemu import EVIDENCE, boot


def image_reduction(custom, baseline):
    if custom <= 0 or baseline <= 0:
        raise ValueError("Image sizes must be positive")
    return 100 * (baseline - custom) / baseline


def size(root, *names):
    files = {name: (root / name).stat().st_size for name in names}
    if not all(files.values()):
        raise ValueError(f"An image artifact in {root} is empty")
    return files


def measure(boots):
    custom_dir = WORK / "custom/images"
    baseline_dir = WORK / "baseline"
    custom_sizes = size(custom_dir, "Image", "rootfs.ext4")
    baseline_sizes = size(baseline_dir, "vmlinuz", "initrd.img", "prepared.raw", "seed.raw", "payload.raw")
    stock_size = size(baseline_dir, "stock.raw")["stock.raw"]
    manifest = WORK / "artifacts/buildroot-packages.csv"
    with manifest.open(newline="") as source:
        packages = list(csv.DictReader(source))
    if not packages:
        raise ValueError("Buildroot target package manifest is empty")

    wheel_count = len(list((WORK / "artifacts/wheel-notices").glob("*.dist-info/METADATA")))
    if wheel_count != 3:
        raise ValueError("Expected three installed ML wheel inventories")
    guests = {}
    for target in ("custom", "baseline"):
        full = boot(target, run_name=f"{target}-run1")
        times = [full.pop("boot_seconds_to_login_prompt")]
        for n in range(2, boots + 1):
            trial = boot(target, run_name=f"{target}-run{n}", full=False)
            times.append(trial["boot_seconds_to_login_prompt"])
        full["boot_seconds_samples"] = times
        full["boot_seconds_median"] = statistics.median(times)
        guests[target] = full

    custom, baseline = guests["custom"], guests["baseline"]
    for guest in guests.values():
        guest["system"]["ml_wheel_packages"] = wheel_count
    custom["system"].update({
        "kernel_image_bytes": custom_sizes["Image"],
        "rootfs_image_bytes": custom_sizes["rootfs.ext4"],
        "runtime_image_bytes": sum(custom_sizes.values()),
        "buildroot_manifest_entries": len(packages),
    })
    baseline["system"].update({
        "kernel_image_bytes": baseline_sizes["vmlinuz"],
        "rootfs_disk_image_bytes": baseline_sizes["prepared.raw"],
        "factory_stock_raw_bytes": stock_size,
        "runtime_image_bytes": sum(baseline_sizes.values()),
    })
    reduction = image_reduction(custom["system"]["runtime_image_bytes"], stock_size)

    return {
        "measured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "host": platform.platform(),
        "qemu": {
            "version": subprocess.check_output([QEMU, "--version"], text=True).splitlines()[0],
            "machine": MACHINE, "accelerator": "tcg", "cpu": CPU, "vcpus": CPUS, "ram_mib": RAM_MIB,
            "network": "virtio-net-device, restricted user backend, no forwarding",
            "storage": "raw, virtio-blk-device",
        },
        "custom": custom, "baseline": baseline,
        "sizes": {
            "custom_uncompressed_files": custom_sizes,
            "baseline_uncompressed_files": baseline_sizes,
            "relative_to_factory_stock_percent": reduction,
            "relative_to_launched_baseline_percent": image_reduction(
                custom["system"]["runtime_image_bytes"], baseline["system"]["runtime_image_bytes"]
            ),
            "relative_to_stock_rootfs_used_percent": image_reduction(
                custom["system"]["rootfs_used_kib"], baseline["system"]["rootfs_used_kib"]
            ),
            "target_percent": 40,
            "target_met": reduction >= 40,
        },
    }


def markdown(data):
    custom, baseline = data["custom"], data["baseline"]
    cs, bs = custom["system"], baseline["system"]
    ml, bl = custom["machine_learning"], baseline["machine_learning"]

    def mib(value):
        return f"{value / 1048576:,.2f}"

    lines = [
        "# Measured QEMU comparison",
        "",
        "| Metric | EdgeOS-ML | Stock Debian 12 ARM64 |",
        "| --- | ---: | ---: |",
        f"| Kernel artifact (MiB) | {mib(cs['kernel_image_bytes'])} | {mib(bs['kernel_image_bytes'])} |",
        f"| Root disk artifact (MiB) | {mib(cs['rootfs_image_bytes'])} | {mib(bs['rootfs_disk_image_bytes'])} |",
        f"| Guest root filesystem capacity (MiB) | {cs['rootfs_capacity_kib']/1024:.2f} | {bs['rootfs_capacity_kib']/1024:.2f} |",
        f"| Guest root filesystem used (MiB) | {cs['rootfs_used_kib']/1024:.2f} | {bs['rootfs_used_kib']/1024:.2f} |",
        f"| Factory bootable artifacts (MiB) | {mib(cs['runtime_image_bytes'])} | {mib(bs['factory_stock_raw_bytes'])} |",
        f"| Artifacts attached or passed at launch (MiB) | {mib(cs['runtime_image_bytes'])} | {mib(bs['runtime_image_bytes'])} |",
        f"| Median boot to serial login (s) | {custom['boot_seconds_median']:.3f} | {baseline['boot_seconds_median']:.3f} |",
        f"| Idle RAM (MiB) | {cs['idle_ram_kib']/1024:.2f} | {bs['idle_ram_kib']/1024:.2f} |",
        f"| Base package inventory entries | {cs['buildroot_manifest_entries']} | {bs['dpkg_package_count']} |",
        f"| ML wheel packages | {cs['ml_wheel_packages']} | {bs['ml_wheel_packages']} |",
    ]
    for label, key in (
        ("Model load (ms)", "model_load_ms"), ("Mean inference (ms)", "mean_ms"),
        ("Median inference (ms)", "median_ms"), ("P95 inference (ms)", "p95_ms"),
        ("Inference throughput (FPS)", "inference_fps"), ("Process peak RSS (KiB)", "peak_rss_kib"),
    ):
        lines.append(f"| {label} | {ml[key]:.2f} | {bl[key]:.2f} |")
    reduction = data["sizes"]["relative_to_factory_stock_percent"]
    lines.extend((
        "",
        f"Factory image-size reduction **{reduction:.2f}%** against the 40% target.",
        f"Guest root filesystem used-space reduction **{data['sizes']['relative_to_stock_rootfs_used_percent']:.2f}%**.",
        "",
    ))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boots", type=int, default=3, help="serial readiness trials per guest")
    parser.add_argument("--output", type=Path, default=EVIDENCE / "benchmark_results_qemu.json")
    args = parser.parse_args()
    if args.boots < 1:
        parser.error("--boots must be positive")
    data = measure(args.boots)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    table = markdown(data)
    (args.output.parent / "comparison.md").write_text(table)
    print(table)


if __name__ == "__main__":
    main()
