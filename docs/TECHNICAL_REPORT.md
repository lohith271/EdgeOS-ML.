# EdgeOS-ML technical report

**Assignment** Application-Specific Linux Distribution for ML, IoT, CUDA and FPGA Platforms  
**Selected track** Track A, machine learning inference at the edge  
**Original board** Raspberry Pi 4 Model B  
**Evaluation target** ARM64 QEMU `virt` on Ubuntu WSL2

## Problem and requirements

A general-purpose Linux image includes services and packages that a dedicated image-classification appliance does not need. EdgeOS-ML uses a smaller operating system with a quantized model, a write-protected system image, constrained network ingress and a reproducible test procedure. The evaluation requires an ARM64 guest boot, automatic inference, security verification, a stock distribution comparison and a demonstration.

The original Raspberry Pi 4 uses a Broadcom BCM2711, four Cortex-A72 cores, LPDDR4 RAM, a microSD boot path and board peripherals such as Gigabit Ethernet, USB and a camera connector. [Raspberry Pi 4 hardware specification](https://www.raspberrypi.com/products/raspberry-pi-4-model-b/) The project preserves its board defconfig, kernel config, device-tree material and image-generation scripts. The evaluation instead uses an ARM64 Cortex-A72 virtual CPU, two vCPUs, 1 GiB RAM, a PL011 UART and VirtIO storage, networking and entropy. The virtual target uses the device tree QEMU supplies at boot. [QEMU ARM virt platform](https://www.qemu.org/docs/master/system/arm/virt.html)

## Distribution build and Linux architecture

Buildroot 2024.02 provides Kconfig package selection, cross-compilation and image assembly through a small set of make targets. Yocto offers a layer and recipe ecosystem, package feeds and more distribution policy controls. Buildroot suits this assignment's small number of target packages and dedicated filesystem. A Yocto layer would be appropriate for maintaining a larger, configurable family of appliances. [Buildroot manual](https://buildroot.org/downloads/manual/manual.html) · [Yocto overview](https://docs.yoctoproject.org/overview-manual/yp-intro.html)

The project adds a Buildroot external tree, a QEMU defconfig and a source kernel defconfig. The x86_64 WSL2 host uses the Arm GNU AArch64 toolchain to build the userspace and Linux 6.1.160. At guest boot, the kernel discovers the virtual devices using QEMU's flattened device tree, mounts the VirtIO ext4 disk and hands PID 1 to BusyBox. PL011 provides a serial login. The kernel builds the essential drivers into its image, retaining ext4, OverlayFS, tmpfs, basic memory controls and Netfilter. Board-specific firmware and drivers are outside the QEMU target.

## Userland and model execution

The custom ext4 image contains BusyBox, CPython 3.11, iptables, the original Python classifier, a quantized MobileNetV2 model, 1,001 labels and six JPEGs. Pinned ARM64 wheels provide TensorFlow Lite 2.14.0, NumPy 1.26.4 and Pillow 10.4.0. The wheels target the guest's CPython ABI and glibc environment. The startup service schedules one finite batch as a dedicated account and logs the result to `/var/log/edgeos-ml/startup.log`.

Pillow decodes each JPEG, converts to RGB and resizes it to 224 × 224. The bundled model accepts a uint8 tensor of shape 1 × 224 × 224 × 3. The classifier invokes the real interpreter, dequantizes the uint8 output using the model's scale and zero point, normalizes the scores and maps the highest-ranked classes to the label file. The verification code checks the model hash and refuses absent, simulated or failed inference records.

## Filesystem and security

The custom root block device is read-only. OverlayFS provides writable application state at `/var/lib/edgeos` with a read-only lower directory and volatile upper and work directories. Temporary data and logs live on tmpfs. System startup loads a default-deny IPv4 firewall, permits DHCP and established replies, and applies network and kernel sysctls. The report's live checks cover the active mount flags, policy, effective kernel config, process privileges and model permissions. [Security controls and commands](SECURITY.md)

## Stock comparison and measurement

The stock reference is Debian 12 GenericCloud ARM64 build 20261117-2665. A SHA-512 digest pins its download. The extracted stock kernel and initramfs boot the raw Debian disk by PARTUUID. The two guests run sequentially with identical QEMU machine, accelerator, CPU, CPU count, RAM and virtual disk and network device types. Debian retains its normal package inventory and systemd services. A separate read-only disk carries the same model, application, test images and Python wheels.

Boot time measures process creation to serial login. Guest memory uses `/proc/meminfo`, package count uses the build and distro manifests, and logical image size uses raw artifact lengths. The ML test runs one interpreter worker with three warmups and 20 timed calls per guest. [Measurement definitions and results](BENCHMARKS.md)

### Measured results
| Metric | EdgeOS-ML | Stock Debian 12 ARM64 |
| --- | ---: | ---: |
| Kernel artifact (MiB) | 8.10 | 26.04 |
| Root disk artifact (MiB) | 128.00 | 3,072.00 |
| Guest root filesystem capacity (MiB) | 114.46 | 2824.17 |
| Guest root filesystem used (MiB) | 101.83 | 736.02 |
| Factory bootable artifacts (MiB) | 136.10 | 3,072.00 |
| Artifacts attached or passed at launch (MiB) | 136.10 | 3,239.70 |
| Median boot to serial login (s) | 4.701 | 61.271 |
| Idle RAM (MiB) | 124.58 | 144.21 |
| Base package inventory entries | 7 | 323 |
| ML wheel packages | 3 | 3 |
| Model load (ms) | 82.84 | 65.14 |
| Mean inference (ms) | 542.38 | 508.42 |
| Median inference (ms) | 534.41 | 505.54 |
| P95 inference (ms) | 614.84 | 533.67 |
| Inference throughput (FPS) | 1.84 | 1.97 |
| Process peak RSS (KiB) | 61116.00 | 70936.00 |

Factory image-size reduction **95.57%** against the 40% target.
Guest root filesystem used-space reduction **86.16%**.

The primary size comparison is 136.10 MiB against 3,072.00 MiB using raw uncompressed artifacts. Filesystem used space also dropped by 86.16%. Median time to the serial login prompt came from three QEMU processes per system. Debian completed mean inference in 508.42 ms and EdgeOS-ML in 542.38 ms in the paired run. Both systems produced the same six top labels and confidences. The measured footprint and boot savings are the main benefits of the appliance. [Underlying measurements](../evidence/qemu/benchmark_results_qemu.json)

## Reproduction and submission artifacts

```bash
bash scripts/setup_environment.sh --install
bash scripts/build_qemu.sh
bash scripts/prepare_baseline.sh
export EDGEOS_EVIDENCE_DIR="$PWD/evidence/qemu"
bash scripts/verify_project.sh
bash scripts/demo_qemu.sh
```

The build generates the ARM64 `Image` and raw ext4 image, an effective Linux `.config`, and a target package manifest. Automated validation also exports the guest's effective DTB from `/sys/firmware/fdt`, the serial transcript, model predictions and benchmark data. [Testing](TESTING.md) · [Licenses](LICENSES.md) · [Demo](DEMO_GUIDE.md)

## Limitations and conclusion

QEMU TCG is a software emulator. Its timings apply to this host, QEMU version and guest configuration. It cannot validate Raspberry Pi boot firmware, camera, SD controller, real network throughput, thermal throttling or electrical power. The assignment's image-size comparison uses a fixed Debian cloud image. A different stock image or storage provisioning policy would produce a different percentage. The [acceptance matrix](FINAL_REQUIREMENT_MATRIX.md) records verified results and remaining work.
