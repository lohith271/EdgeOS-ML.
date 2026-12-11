# Verification

```bash
export EDGEOS_EVIDENCE_DIR="$PWD/evidence/qemu"
bash scripts/verify_project.sh
```

Run this in Ubuntu after building the custom image and preparing the Debian baseline. The entry point checks host tools, shell syntax, Python tests, the effective Buildroot configuration and image artifacts. Then it logs in to actual ARM64 guests, verifies guest filesystem, kernel, network, firewall and service state, runs real inference and calculates the comparative benchmarks. `--static` deliberately skips guest runs.

- `PASS` means a test ran and succeeded or an artifact was inspected.
- `FAIL` means an executed check failed. The entry point exits 1.
- `NOT VERIFIED` means a required artifact was absent. The entry point exits 2 if static mode was omitted.
- `SKIPPED` records a check explicitly excluded by mode.

```bash
bash scripts/test_qemu.sh --boot-only
bash scripts/test_qemu.sh
bash scripts/test_qemu.sh --target baseline
python3 -m unittest discover -s tests -v
```

Look in the evidence directory for `verification.txt`, per-boot serial transcripts, the custom startup log and guest DTB, and the benchmark results. The runs require real model output carrying the repository model's SHA-256 digest, six distinct JPEG results, the `tflite_runtime` backend and valid timings. The Raspberry Pi configuration and its hardware validation remain under [HARDWARE_VALIDATION.md](HARDWARE_VALIDATION.md).

The final run passed 28 host tests, the ARM64 image and effective configuration checks, both guest runs and the benchmark collection. The [verification log](../evidence/qemu/verification.txt) comes from a clean rerun with one boot trial per guest. The [published comparison](../evidence/qemu/comparison.md) uses three trials per guest. The raw image hashes and read-only ext4 integrity check are also recorded. [Image integrity](../evidence/qemu/image-integrity.txt)
