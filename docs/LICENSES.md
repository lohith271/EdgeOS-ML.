# License inventory

Use the generated Buildroot target manifest in `~/edgeos-qemu/artifacts/buildroot-packages.csv` alongside `~/edgeos-qemu/custom/legal-info/`. Buildroot's legal output covers the selected Buildroot packages and includes the license text and sources it can collect. An evidence copy includes the exact Arm toolchain license, Linux license, wheel metadata and build warnings. [QEMU license evidence](../evidence/qemu/licenses/) The wheel lock records the arm64 files shipped in the image.

| Component | Version | License or source of licensing terms |
| --- | --- | --- |
| Linux kernel | 6.1.160 | GPL-2.0-only with Linux syscall exception for applicable headers |
| BusyBox | 1.36.1 | GPL-2.0 and bundled bzip2 notice |
| GNU libc and C++ runtime | Arm GNU Toolchain 13.2.Rel1 | LGPL-2.1-or-later for glibc. GNU C++ runtime terms include the GCC Runtime Library Exception. Consult the toolchain notices. |
| libffi | 3.4.4 | MIT |
| zlib | 1.3.1 | Zlib license |
| CPython | 3.11.8 | PSF license and bundled component notices |
| iptables | 1.8.9 | GPL-2.0 |
| TensorFlow Lite runtime | 2.14.0 | Apache-2.0 and bundled notices |
| NumPy | 1.26.4 | BSD-3-Clause and wheel notices for bundled dependencies |
| Pillow | 10.4.0 | HPND and wheel notices for bundled libraries |
| Stock Debian | Bookworm GenericCloud ARM64 build 20261117-2665 | Debian package copyright files in `/usr/share/doc/` |
| MobileNetV2, labels, and JPEGs | Repository assets | Asset provenance and redistribution terms require confirmation for the exact files. |
| EdgeOS-ML original code | Repository | Check with the project authors for redistribution terms. |

Wheel metadata and license files are under the corresponding `*.dist-info` directories. The Raspberry Pi firmware configuration and applicable firmware terms are separate from the QEMU image. Archive the build inputs, source hashes, legal notices and any required corresponding sources before redistributing a binary image.
