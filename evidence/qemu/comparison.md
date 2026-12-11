# Measured QEMU comparison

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
