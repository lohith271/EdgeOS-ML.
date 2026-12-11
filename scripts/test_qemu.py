#!/usr/bin/env python3
"""Boot, inspect, and shut down actual ARM64 guests over their serial consoles."""
import argparse
import json
import os
from pathlib import Path
import time

from guest_measurements import benchmark_results, dtb_from_console, parse_system, sample_results
from qemu_guest import WORK, command
from qemu_serial import Console

EVIDENCE = Path(os.environ.get("EDGEOS_EVIDENCE_DIR", WORK / "evidence"))
BASELINE_USER = "edgeosdemo"
BASELINE_PASSWORD = "edgeos-demo-only"
APP = "/opt/ml_app/guest_workload.py"
LOG = "/var/log/edgeos-ml/startup.log"
ENV = "OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1"
SYSTEM = r"""awk '/^MemTotal:/ {total=$2} /^MemAvailable:/ {available=$2}
    END {printf "EDGEOS_SYSTEM idle_ram_kib %d\n", total-available}' /proc/meminfo"""
DISK = r"""df -kP / | awk 'NR==2 {printf "EDGEOS_SYSTEM rootfs_capacity_kib %d\nEDGEOS_SYSTEM rootfs_used_kib %d\n", $2,$3}'"""


def login(console, target, provision):
    if provision:
        console.expect(rb"EDGEOS_BASELINE_PROVISIONED", seconds=300)
        console.send("")
    console.expect(rb"login: ")
    boot_seconds = time.monotonic() - console.start
    console.send("root" if target == "custom" else BASELINE_USER)
    if target == "baseline":
        console.expect(rb"Password: ?")
        console.send(BASELINE_PASSWORD)
        console.expect(rb"edgeosdemo@edgeos-baseline:[^\r\n]*\$ ")
    else:
        console.expect(rb"(?m)^[^\r\n]*# ")
    return boot_seconds


def custom_checks(console, run_name):
    console.run("edgeos-checks")
    console.run(
        f"n=0; while ! grep -qx EDGEOS_SAMPLE_BATCH_OK {LOG} 2>/dev/null && [ \"$n\" -lt 90 ]; "
        "do /etc/init.d/S99edge_ml status >/dev/null || break; sleep 1; n=$((n+1)); done; "
        f"grep -qx EDGEOS_SAMPLE_BATCH_OK {LOG} || {{ cat {LOG}; false; }}; "
        f"/etc/init.d/S99edge_ml status && "
        f"test \"$(stat -c %a {LOG})\" = 640", seconds=105,
    )
    service = console.run(f"cat {LOG}")
    model, predictions = sample_results(service)
    if model["uid"] <= 0:
        raise ValueError("The automatic ML service is running as root")
    (EVIDENCE / f"{run_name}-service.txt").write_text(service)
    console.run(
        '/etc/init.d/S99edge_ml stop && { /etc/init.d/S99edge_ml status; test "$?" = 3; }'
    )
    dtb = console.run(
        "echo EDGEOS_DTB_BEGIN; gzip -c /sys/firmware/fdt | base64; echo EDGEOS_DTB_END"
    )
    dtb_from_console(dtb, EVIDENCE / "qemu-guest.dtb")
    return predictions


def baseline_setup(console):
    console.run("cloud-init status --wait && test \"$(uname -m)\" = aarch64 && uname -a", seconds=180)
    console.run("sudo -n mount -o ro /dev/disk/by-label/EDGEOSML /mnt && /usr/bin/python3 --version")


def benchmark_guest(console, target, run_name):
    system = parse_system(console.run(f"{SYSTEM}; {DISK}"))
    expected = {"idle_ram_kib", "rootfs_capacity_kib", "rootfs_used_kib"}
    if set(system) != expected or not all(value > 0 for value in system.values()):
        raise ValueError(f"Missing guest system metrics: {system}")
    if target == "custom":
        workload = f"{ENV} python3 {APP}"
    else:
        workload = f"{ENV} PYTHONPATH=/mnt/site /usr/bin/python3 /mnt/guest_workload.py"
        fmt = r"${db:Status-Abbrev}|${Package}|${Version}\n"
        output = console.run(f"dpkg-query -W -f='{fmt}' | grep '^ii '")
        packages = [line for line in output.splitlines() if line.startswith("ii |")]
        if not packages:
            raise ValueError("No installed Debian packages were reported")
        (EVIDENCE / "debian-packages.txt").write_text("\n".join(packages) + "\n")
        system["dpkg_package_count"] = len(packages)
        _, predictions = sample_results(console.run(f"{workload} samples"))
        (EVIDENCE / f"{run_name}-predictions.json").write_text(json.dumps(predictions, indent=2) + "\n")
    timing = benchmark_results(console.run(f"{workload} benchmark", seconds=360))
    return {"system": system, "machine_learning": timing}


def boot(target, *, run_name=None, provision=False, full=True):
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    run_name = run_name or (f"{target}-provision" if provision else target)
    logfile = EVIDENCE / f"{run_name}-serial.txt"
    with Console(command(target, provision=provision), logfile) as console:
        seconds = login(console, target, provision)
        result = {"boot_seconds_to_login_prompt": seconds}
        if target == "baseline" and (full or provision):
            baseline_setup(console)
        if full and not provision:
            if target == "custom":
                result["predictions"] = custom_checks(console, run_name)
            result.update(benchmark_guest(console, target, run_name))
        console.shutdown("poweroff" if target == "custom" else "sudo -n poweroff")
    print(f"PASS {run_name} boot, serial shell and clean shutdown ({seconds:.3f} s to login)")
    if full and not provision:
        for prediction in result.get("predictions", []):
            print(
                f"{prediction['image']:19s} {prediction['predicted_class']:22s} "
                f"{prediction['confidence']:6.2%} {prediction['latency_ms']:.1f} ms"
            )
        ml = result["machine_learning"]
        print(f"Mean {ml['mean_ms']:.1f} ms, P95 {ml['p95_ms']:.1f} ms, {ml['inference_fps']:.2f} FPS")
        print(f"PASS {run_name} real sample inference and benchmark. Evidence {logfile}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("custom", "baseline"), default="custom")
    parser.add_argument("--provision", action="store_true")
    parser.add_argument("--boot-only", action="store_true")
    args = parser.parse_args()
    if args.provision:
        boot("baseline", provision=True)
        (WORK / "baseline/provisioned").write_text("Debian cloud-init completed and guest powered off.\n")
    else:
        boot(args.target, full=not args.boot_only)


if __name__ == "__main__":
    main()
