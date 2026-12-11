# QEMU benchmark methodology and results

Automated measurement uses `python3 scripts/benchmark_qemu.py`. It saves raw per-run values, predictions, boot times, environment settings and image sizes to `benchmark_results_qemu.json` in the evidence directory. It also generates `comparison.md` from the same data.

## System measurements

- **Image size** is the logical byte size of uncompressed boot artifacts. The factory comparison uses the custom kernel plus raw ext4 image and the stock Debian raw disk, which contains a kernel and boot files. The report also gives the total of the files passed to each launch command, including Debian's extracted kernel, initramfs, provisioning seed and separate workload disk. Raw image capacity includes unused space. Guest root filesystem used bytes provide another view of storage use.
- **Boot time** is host monotonic elapsed time from spawning QEMU to the serial login prompt. The default comparison takes the median of three sequential boots per guest. Debian's initial cloud-init provisioning is excluded.
- **Idle RAM** is guest `MemTotal - MemAvailable` at the serial shell with no inference actively running. On EdgeOS-ML the automatic sample batch has completed. On Debian cloud-init has completed and the workload disk is mounted.
- **Package count** uses target entries in Buildroot's legal-info manifest and installed package entries from Debian's `dpkg-query`. The three workload wheels are counted separately using installed metadata. Debian uses those same wheels from the attached workload disk. Buildroot and Debian counts describe different packaging units.
- **Storage target** is a 40% reduction. The script computes `100 * (1 - custom_bytes / stock_bytes)` from the logical lengths of the uncompressed files.

## Machine learning measurements

Both guests use the same model bytes, image assets, classifier, three pinned ARM64 CPython wheels and one TensorFlow Lite worker. Each measured process initializes the classifier, preprocesses the six JPEGs into in-memory tensors, warms up for three calls, and measures 20 calls cycling through the tensors. The classifier times input tensor copy, interpreter invocation and output tensor retrieval. JPEG decoding and probability ranking are outside that timed section. Model load includes classifier construction, labels and tensor allocation. P95 is nearest rank, FPS is the reciprocal of mean elapsed time per call, and peak RSS is Linux `ru_maxrss` over the whole benchmark process in KiB.

The paired run measured a 95.57% reduction in raw bootable size and an 86.16% reduction in guest root filesystem used space. Both guests classified all six inputs with identical top labels and confidence values. See [the complete comparison](../evidence/qemu/comparison.md) and [machine-readable measurements](../evidence/qemu/benchmark_results_qemu.json). These are emulation measurements under QEMU TCG in WSL2. Physical Raspberry Pi performance, thermal behavior and electrical power remain unmeasured.
