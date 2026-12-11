#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
work=${EDGEOS_WORK_DIR:-"$HOME/edgeos-qemu"}
base="$work/baseline"
version=20261117-2665
file="debian-12-genericcloud-arm64-$version.qcow2"
digest=32d67577a3d5631839edb684da1c3b28018c3660285a73368b047321cc530a49f205b042373ff8b5852f6a43df2342014b1dbb260b7cd1289e44a367e699b9b0
mkdir -p "$base"
cd "$base"
exec 9>.prepare.lock
flock 9
if [[ ! -f $file ]]; then
    url="https://cloud.debian.org/images/cloud/bookworm/$version/$file"
    for attempt in 1 2 3 4; do
        if curl -fsSL -C - --connect-timeout 20 --max-time 600 -o "$file.part" "$url"; then break; fi
        if [[ $attempt == 4 ]]; then exit 1; fi
        sleep 2
    done
    printf '%s  %s\n' "$digest" "$file.part" | sha512sum -c -
    mv "$file.part" "$file"
fi
printf '%s  %s\n' "$digest" "$file" | sha512sum -c -
if [[ ! -f stock.raw ]]; then
    qemu-img convert -f qcow2 -O raw "$file" stock.raw.tmp
    mv stock.raw.tmp stock.raw
fi
if [[ ! -s vmlinuz || ! -s initrd.img || ! -s root-partition ]]; then
    partition=$(partx --raw --noheadings -o NR,START,SECTORS,UUID stock.raw | sort -rn -k3,3 | head -n 1)
    read -r part start sectors uuid <<< "$partition"
    dd if=stock.raw of=stock-ext4.tmp bs=4M iflag=skip_bytes,count_bytes \
        skip="$((start * 512))" count="$((sectors * 512))" conv=sparse status=none
    versioned_kernel=$(debugfs -R 'ls -p /boot' stock-ext4.tmp 2>/dev/null | awk -F/ '$6 ~ /^vmlinuz-/ {print $6}')
    [[ "$versioned_kernel" == vmlinuz-* ]]
    debugfs -R "dump /boot/$versioned_kernel vmlinuz.tmp" stock-ext4.tmp
    debugfs -R "dump /boot/initrd.img-${versioned_kernel#vmlinuz-} initrd.img.tmp" stock-ext4.tmp
    test -s vmlinuz.tmp && test -s initrd.img.tmp
    mv vmlinuz.tmp vmlinuz
    mv initrd.img.tmp initrd.img
    printf 'PARTUUID=%s\n' "$uuid" > root-partition
    rm -f stock-ext4.tmp
fi
seed=$(mktemp -d "$base/seed.XXXXXX")
trap 'rm -rf "$seed"' EXIT
password=$(openssl passwd -6 -salt EdgeOSQEMU edgeos-demo-only)
cat > "$seed/user-data" <<DATA
#cloud-config
hostname: edgeos-baseline
manage_etc_hosts: true
ssh_pwauth: false
users:
  - name: edgeosdemo
    shell: /bin/bash
    groups: [sudo]
    sudo: 'ALL=(ALL) NOPASSWD:ALL'
    lock_passwd: false
    passwd: '$password'
package_update: false
package_upgrade: false
runcmd:
  - [sh, -c, 'echo EDGEOS_BASELINE_PROVISIONED >/dev/ttyAMA0']
DATA
printf '%s\n' 'instance-id: edgeos-debian-12-20261117' 'local-hostname: edgeos-baseline' > "$seed/meta-data"
cloud-localds seed.raw.tmp "$seed/user-data" "$seed/meta-data"
mv seed.raw.tmp seed.raw

payload="$seed/payload"
mkdir -p "$payload/models" "$payload/test_images"
install -m 0644 "$repo/app/inference.py" "$repo/board/qemu-edge-ml/guest_workload.py" "$payload/"
install -m 0644 "$repo/models/mobilenet.tflite" "$repo/models/labels.txt" "$payload/models/"
install -m 0644 "$repo/board/qemu-edge-ml/samples.txt" "$payload/"
while IFS= read -r image; do
    install -m 0644 "$repo/test_images/$image" "$payload/test_images/"
done < "$payload/samples.txt"
python3 "$repo/scripts/install_ml_wheels.py" "${EDGEOS_DL_DIR:-"$work/downloads"}/edgeos-wheels" "$payload/site"
mkfs.ext4 -q -F -d "$payload" -L EDGEOSML "$base/payload.raw.tmp" 128M
mv "$base/payload.raw.tmp" "$base/payload.raw"
if [[ ! -s provisioned || ! -f prepared.raw ]]; then
    cp --sparse=always stock.raw prepared.raw.tmp
    mv prepared.raw.tmp prepared.raw
    python3 "$repo/scripts/test_qemu.py" --provision
fi
