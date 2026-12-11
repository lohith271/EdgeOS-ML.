# EdgeOS-ML

**EdgeOS-ML** is an application-specific embedded Linux distribution (**Track A: Edge Machine Learning Inference**) built with **Buildroot 2024.02 LTS** and a custom-pruned **Linux 6.1.160 ARM64** kernel. It packages a headless Python 3.11 userland, **TensorFlow Lite (`tflite_runtime 2.14.0`)**, and a quantized **UInt8 MobileNetV2** model for image classification on ARM64 edge hardware.

The system is verified end-to-end on **QEMU AArch64 (`virt`, Cortex-A72)** via Ubuntu WSL2 against a pinned **Debian 12 ARM64** baseline, while preserving the **Raspberry Pi 4 Model B** board configuration under `configs/` and `board/raspberrypi4-64/`.

---

## Measured Results (EdgeOS-ML vs. Stock Debian 12 ARM64)

Paired measurements collected under identical QEMU TCG resources (`cortex-a72`, 2 vCPUs, 1 GiB RAM, raw VirtIO storage; see [comparison.md](evidence/qemu/comparison.md) and [benchmark_results_qemu.json](evidence/qemu/benchmark_results_qemu.json)):

| Metric | EdgeOS-ML | Stock Debian 12 ARM64 | Result |
| --- | ---: | ---: | --- |
| **Kernel artifact** | **8.10 MiB** | 26.04 MiB | 68.9% smaller |
| **Factory bootable artifacts** | **136.10 MiB** | 3,072.00 MiB | **95.57% smaller** |
| **Guest rootfs used space** | **101.83 MiB** | 736.02 MiB | **86.16% less space used** |
| **Median boot to serial login** | **4.701 s** | 61.271 s | **13x faster boot** |
| **Idle RAM** | **124.58 MiB** | 144.21 MiB | 19.63 MiB lower |
| **Base package inventory** | **7 entries** | 323 packages | Minimal attack surface |
| **ML runtime & accuracy** | **6 / 6 JPEGs** | 6 / 6 JPEGs | Identical top predictions |

---

## Quick Start

### 1. Host Demo & Unit Tests (Windows / Linux)

Run the 28-test verification suite, batch classifier, or interactive web UI directly on the host:

```bash
python -m unittest discover -s tests
python scripts/test_ml_run.py --batch
python scripts/web_demo.py
```

Open `http://localhost:8080` in a browser to test live MobileNetV2 classification on sample or uploaded images.

### 2. Build & Boot ARM64 EdgeOS-ML in QEMU (WSL2 Ubuntu)

Run from the repository root inside WSL2 Ubuntu (outputs default to `~/edgeos-qemu` on the Linux filesystem):

```bash
bash scripts/setup_environment.sh --install
bash scripts/build_qemu.sh
bash run_qemu.sh
```

Log in with `root` at the serial prompt and inspect the running appliance:

```sh
uname -a
/etc/init.d/S99edge_ml status
cat /var/log/edgeos-ml/startup.log
edgeos-checks
OPENBLAS_NUM_THREADS=1 python3 /opt/ml_app/guest_workload.py samples
OPENBLAS_NUM_THREADS=1 python3 /opt/ml_app/guest_workload.py benchmark
poweroff
```

> Set `EDGEOS_BUILDROOT_DIR=$HOME/buildroot`, `EDGEOS_DL_DIR=$HOME/buildroot/dl`, `EDGEOS_WORK_DIR`, or `EDGEOS_JOBS` before building to reuse an existing Buildroot 2024.02 cache or tune make concurrency.

### 3. Automated Verification & Baseline Comparison

Compare against the pinned Debian 12 GenericCloud ARM64 baseline (`20261117-2665`) or run the automated demo:

```bash
bash scripts/prepare_baseline.sh
export EDGEOS_EVIDENCE_DIR="$PWD/evidence/qemu"
bash scripts/verify_project.sh
bash scripts/demo_qemu.sh
```

---

## Security & Resilience Highlights

- **Immutable Root Filesystem:** Root (`/`) is mounted read-only (`ext4 ro`); `/tmp`, `/run`, `/var/log`, and `/dev/shm` use `tmpfs`, and `/var/lib/edgeos` uses RAM-backed `OverlayFS`.
- **Default-Deny Firewall:** `iptables` enforces `INPUT DROP` and `FORWARD DROP`, allowing only loopback, DHCP replies, and `ESTABLISHED,RELATED` traffic (`S11edge_security`).
- **Kernel & Privilege Hardening:** `CONFIG_STRICT_KERNEL_RWX=y`, `CONFIG_STACKPROTECTOR_STRONG=y`, `CONFIG_RANDOMIZE_BASE=y`, `dmesg_restrict=1`, `kptr_restrict=2`, `tcp_syncookies=1`, and non-root service execution under UID `100` (`edgeos`).

---

## Repository Structure

| Path | Description |
| --- | --- |
| `app/` | Core TensorFlow Lite / LiteRT MobileNetV2 inference engine (`inference.py`) |
| `models/`, `test_images/` | Quantized `mobilenet.tflite`, 1,001 ImageNet `labels.txt`, and 6 test JPEGs |
| `configs/` | Buildroot & kernel defconfigs for QEMU `virt` and Raspberry Pi 4 |
| `board/qemu-edge-ml/` | QEMU overlay, init scripts, `edgeos-checks`, `guest_workload.py`, and post-build hook |
| `board/raspberrypi4-64/`, `rootfs_overlay/` | Raspberry Pi 4 BSP scripts, firmware config, and rootfs overlay |
| `package/edgeos-ml-wheels/` | SHA-256 pinned ARM64 wheels (`tflite_runtime`, `numpy`, `pillow`) |
| `scripts/` | Build, baseline prep, QEMU automation, verification, and host demo tools |
| `tests/` | 28 unit tests covering configs, preprocessing, model paths, inference, and measurements |
| `docs/` | Technical report, benchmarks, security, testing, demo, and license docs |
| `evidence/qemu/` | Captured serial transcripts, `comparison.md`, benchmark JSON, DTB/DTS, and demo MP4 |

## Documentation

- [Technical Report](docs/TECHNICAL_REPORT.md) · [Requirement Matrix](docs/FINAL_REQUIREMENT_MATRIX.md)
- [Demo Guide](docs/DEMO_GUIDE.md) · [Benchmarks](docs/BENCHMARKS.md) · [Testing](docs/TESTING.md)
- [Security Design](docs/SECURITY.md) · [Hardware Validation (RPi4)](docs/HARDWARE_VALIDATION.md) · [Licenses](docs/LICENSES.md)
