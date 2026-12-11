# Professor demonstration

Use Ubuntu WSL2 from the project directory. Build the images and prepare the Debian baseline before the presentation.

```bash
export EDGEOS_EVIDENCE_DIR="$PWD/evidence/qemu"
bash scripts/build_qemu.sh
bash scripts/prepare_baseline.sh
bash scripts/verify_project.sh
```

## Automated live demo

```bash
bash scripts/demo_qemu.sh
```

The demo prints the Buildroot defconfig, lists the actual kernel and ext4 files, shows the QEMU launch arguments and streams the serial console. Point out the ARM64 guest boot, `uname -a`, the automatic sample service, six real predictions with confidences, the security checks and the inference timings. It finishes with the measured Debian comparison and the requirement checklist.

## Interactive demo

```bash
bash run_qemu.sh
```

Enter `root` at the serial login. Run these commands inside EdgeOS-ML.

```sh
uname -a
/etc/init.d/S99edge_ml status
cat /var/log/edgeos-ml/startup.log
edgeos-checks
OPENBLAS_NUM_THREADS=1 python3 /opt/ml_app/guest_workload.py samples
OPENBLAS_NUM_THREADS=1 python3 /opt/ml_app/guest_workload.py benchmark
poweroff
```

After the guest exits, show `evidence/qemu/comparison.md`, `evidence/qemu/qemu-guest.dtb` and the generated effective config and package manifest under `~/edgeos-qemu/artifacts/`.

## Recording

To record a video of the live terminal using a dedicated virtual display:

```bash
sudo apt-get install --no-install-recommends ffmpeg xvfb xterm xauth
bash scripts/record_qemu_demo.sh
```

The recorded live demonstration is available as an H.264 MP4. [Download the demo video](../evidence/qemu/edgeos-ml-demo.mp4) To capture a text transcript with original timing:

```bash
mkdir -p evidence/qemu
script -qef -T evidence/qemu/demo.timing -c 'bash scripts/demo_qemu.sh' evidence/qemu/demo.typescript
scriptreplay -T evidence/qemu/demo.timing -B evidence/qemu/demo.typescript
```

For a screen video, start a window capture of Windows Terminal in the recorder, run `bash scripts/demo_qemu.sh`, then stop and export the recording. This records the running guest and actual outputs.
