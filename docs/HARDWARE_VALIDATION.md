# Target Hardware Validation Plan: Raspberry Pi 4 Model B

This checklist defines all test procedures that require physical deployment on a Raspberry Pi 4 Model B single-board computer (BCM2711 SoC, Quad-Core Cortex-A72 @ 1.5 GHz).

---

## 1. Physical Target Checklist

| Item | Hardware Requirement | Purpose |
|---|---|---|
| **Board** | Raspberry Pi 4 Model B (2GB, 4GB, or 8GB) | Target SoC platform (BCM2711) |
| **Storage** | MicroSD Card (Class 10, U3, 8GB minimum) | Boot media for `sdcard.img` |
| **Power Supply** | Official Raspberry Pi 5.1V / 3.0A USB-C Power Supply | Prevents under-voltage throttling |
| **Camera** | Raspberry Pi Camera Module v2 (Sony IMX219) via CSI-2 | Real-time V4L2 zero-copy video input |
| **Network** | Cat5e / Cat6 Ethernet connected to DHCP router | Telemetry, SSH, and model updates |
| **Serial Debug** | USB-to-UART 3.3V serial adapter (GPIO 14 TX, GPIO 15 RX) | Early kernel dmesg telemetry capture |

---

## 2. Hardware Test Matrix

### Test HW-1: Firmware Flashing & First Boot
- **Objective**: Verify that the generated raw disk image partitions properly and executes the Broadcom bootloader.
- **Command / Procedure**:
  ```bash
  # Flash image to SD card (replace sdX with actual card reader block device)
  sudo dd if=~/buildroot/output/images/sdcard.img of=/dev/sdX bs=4M status=progress conv=fsync
  ```
- **Expected Outcome**:
  - Green ACT LED flashes periodically.
  - VideoCore bootloader loads `Image` and `bcm2711-rpi-4-b.dtb`.
  - Serial console outputs kernel boot logs at 115200 baud.
- **Evidence to Capture**: Serial UART log from power-on through `login:` prompt.

---

### Test HW-2: Cold Boot Time Measurement
- **Objective**: Measure true cold-boot time from power application to userspace ML daemon execution.
- **Procedure**:
  - Measure GPIO 14 3.3V electrical transition using a digital oscilloscope or logic analyzer.
  - Alternatively, check kernel uptime at daemon launch:
    ```sh
    cat /var/log/ml_app.log | head -n 5
    cat /proc/uptime
    ```
- **Expected Outcome**: Cold boot time under 5.0 seconds.
- **Evidence to Capture**: Oscilloscope trace screenshot or dmesg timestamp of `/init`.

---

### Test HW-3: Idle and Active Memory Telemetry
- **Objective**: Verify that the system consumes under 35 MB RAM at idle and that CMA buffer allocates 128 MB.
- **Command**:
  ```sh
  cat /proc/meminfo | grep -E "MemTotal|MemFree|MemAvailable|CmaTotal"
  ```
- **Expected Outcome**:
  - `CmaTotal`: 131072 kB (128 MB reserved for zero-copy DMA).
  - `MemAvailable`: > 85% of total system RAM remaining.
- **Evidence to Capture**: Terminal output of `cat /proc/meminfo` and `free -m`.

---

### Test HW-4: CSI Camera Module Capture (V4L2)
- **Objective**: Validate real-time zero-copy camera frame capture via V4L2 driver.
- **Command**:
  ```sh
  v4l2-ctl --list-devices
  v4l2-ctl --set-fmt-video=width=224,height=224,pixelformat=RGB3
  ```
- **Expected Outcome**: `/dev/video0` is present, supports 224x224 RGB capture at 30 FPS.
- **Evidence to Capture**: V4L2 device capability output.

---

### Test HW-5: Edge TPU Hardware Acceleration (Optional)
- **Objective**: Verify Google Coral USB Accelerator detection over USB 3.0 XHCI.
- **Command**:
  ```sh
  lsusb
  # Expected: Google Inc. or Global Unichip Corp.
  dmesg | grep -i usb
  ```
- **Evidence to Capture**: `lsusb` and `dmesg` outputs.

---

### Test HW-6: Power & Thermal Stability
- **Objective**: Measure electrical power draw and SoC thermal behavior under continuous 100% CPU inference load.
- **Procedure**:
  - Connect inline USB-C power meter to measure voltage (V) and current (A).
  - Run continuous inference for 10 minutes:
    ```sh
    python3 /opt/ml_app/inference.py --daemon
    vcgencmd measure_temp
    ```
- **Expected Outcome**: Idle power < 2.5W, full load power < 5.0W, thermal ceiling < 70°C without throttling.
- **Evidence to Capture**: Temperature log graph and meter readings.
