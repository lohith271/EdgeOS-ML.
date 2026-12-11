# Assignment requirement matrix

| ID | Requirement | Status | Evidence |
| --- | --- | --- | --- |
| 1 | Separate ARM64 QEMU Buildroot configuration | PASS | Buildroot 2024.02 resolves the defconfig |
| 2 | Linux kernel successfully built | PASS | Built artifact and SHA-256 under evidence/qemu |
| 3 | Minimal root filesystem image built | PASS | Built artifact and SHA-256 under evidence/qemu |
| 4 | Custom OS boots under QEMU | PASS | Linux 6.1.160-edgeos-ml booted and powered off |
| 5 | AArch64 guest shell accessible | PASS | Serial login and uname show aarch64 |
| 6 | Genuine TensorFlow Lite interpreter works | PASS | tflite_runtime 2.14.0 ran inside EdgeOS-ML |
| 7 | MobileNetV2 inference on all six JPEGs | PASS | Real predictions on six JPEGs with the repository model digest |
| 8 | Automatic sample service start and status | PASS | UID 100 startup batch complete, service status and stop verified |
| 9 | Custom kernel drivers and mitigations | PASS | VirtIO, PL011, ext4, OverlayFS, W^X configuration and stack protector checked in /proc/config.gz |
| 10 | Read-only root, writable OverlayFS and tmpfs | PASS | Guest mount types and actual read/write tests passed |
| 11 | Three or more independent hardening measures | PASS | Live firewall, sysctl and service/model permission checks passed |
| 12 | Reproducible stock ARM64 baseline | PASS | Pinned Debian image, ARM64 serial login, real workload and clean shutdown verified |
| 13 | Image, boot, RAM, package and ML benchmarks | PASS | Paired guest data with three boot trials per system and 20 measured inference calls per system |
| 14 | 40% measured storage reduction or justified shortfall | PASS | 95.57% reduction in raw factory boot artifacts and 86.16% reduction in guest root used space |
| 15 | Reproducible build and assets | PASS | Buildroot 2024.02 compiled the independent ARM64 images and exported metadata |
| 16 | Automated validation | PASS | 28 host tests and the full ARM64 validation entry point passed with clean exit |
| 17 | Effective kernel config, DTB and package manifest | PASS | Effective configs, manifest, DTB and decoded DTS saved under evidence/qemu |
| 18 | Report and license list | PASS | Academic report, measured comparison, package licenses and documented asset provenance limits |
| 19 | Live demo and recording | PASS | Live demo executed and captured to the verified MP4 |
| 20 | Hardware and emulation constraints | PASS | Documented in the report |
