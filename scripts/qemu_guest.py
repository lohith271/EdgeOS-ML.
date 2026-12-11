#!/usr/bin/env python3
"""Launch the EdgeOS-ML or Debian ARM64 virtual machine."""
import argparse
import os
from pathlib import Path
import shlex

WORK = Path(os.environ.get("EDGEOS_WORK_DIR", Path.home() / "edgeos-qemu")).resolve()
MACHINE = "virt"
CPU = "cortex-a72"
CPUS = 2
RAM_MIB = 1024
QEMU = "qemu-system-aarch64"


def command(target, *, provision=False, dump_dtb=None):
    machine = MACHINE if dump_dtb is None else f"{MACHINE},dumpdtb={dump_dtb}"
    argv = [
        QEMU, "-M", machine, "-accel", "tcg", "-cpu", CPU,
        "-smp", str(CPUS), "-m", str(RAM_MIB), "-display", "none", "-monitor", "none",
        "-serial", "stdio", "-no-reboot",
        "-netdev", "user,id=net,restrict=on",
        "-device", "virtio-net-device,netdev=net,mac=52:54:00:12:34:56",
        "-device", "virtio-rng-device",
    ]

    def file(path):
        if not path.is_file() or not path.stat().st_size:
            raise FileNotFoundError(f"Required image artifact is missing: {path}")
        return str(path).replace(",", ",,")

    def disk(path, name, readonly=False):
        options = f"file={file(path)},format=raw,if=none,id={name}"
        if readonly:
            options += ",readonly=on"
        return ["-drive", options, "-device", f"virtio-blk-device,drive={name}"]

    console = "console=ttyAMA0,115200"
    if target == "custom":
        images = WORK / "custom/images"
        return argv + [
            "-kernel", file(images / "Image"),
            "-append", f"{console} root=/dev/vda ro rootwait",
        ] + disk(images / "rootfs.ext4", "root", readonly=True)

    base = WORK / "baseline"
    partition = (base / "root-partition").read_text().strip()
    argv += [
        "-kernel", file(base / "vmlinuz"), "-initrd", file(base / "initrd.img"),
        "-append", f"{console} root={partition} rw rootwait",
    ] + disk(base / "prepared.raw", "root")
    if not provision:
        argv += ["-snapshot"]
    argv += disk(base / "seed.raw", "seed", readonly=True)
    argv += disk(base / "payload.raw", "payload", readonly=True)
    return argv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("custom", "baseline"), default="custom", nargs="?")
    parser.add_argument("--show-command", action="store_true")
    parser.add_argument("--dump-dtb", type=Path)
    args = parser.parse_args()
    argv = command(args.target, dump_dtb=args.dump_dtb)
    if args.show_command:
        print(shlex.join(argv))
    else:
        os.execvp(argv[0], argv)


if __name__ == "__main__":
    main()
