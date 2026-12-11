#!/bin/sh
set -eu
target=$1
repo=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
# Buildroot normally links /var/log to /tmp. Our fstab mounts each independently.
if [ -L "$target/var/log" ]; then
    rm "$target/var/log"
fi
install -d -m 0755 "$target/var/log"
install -d -m 0755 "$target/opt/ml_app/models" "$target/opt/ml_app/test_images" "$target/var/lib/edgeos"
install -m 0644 "$repo/app/inference.py" "$target/opt/ml_app/"
install -m 0644 "$repo/board/qemu-edge-ml/guest_workload.py" "$target/opt/ml_app/"
install -m 0755 "$repo/board/qemu-edge-ml/guest_checks.sh" "$target/usr/bin/edgeos-checks"
install -m 0644 "$repo/models/mobilenet.tflite" "$repo/models/labels.txt" "$target/opt/ml_app/models/"
install -m 0644 "$repo/board/qemu-edge-ml/samples.txt" "$target/opt/ml_app/"
while IFS= read -r image; do
    install -m 0644 "$repo/test_images/$image" "$target/opt/ml_app/test_images/"
done < "$target/opt/ml_app/samples.txt"
install -m 0644 "$repo/rootfs_overlay/etc/sysctl.conf" "$target/etc/sysctl.conf"
chmod 0755 "$target"/etc/init.d/S??edge*
# The QEMU firewall service installs the complete ruleset before networking.
rm -f "$target/etc/init.d/S35iptables" "$target/etc/iptables.conf"
# QEMU supplies boot entropy through its generated DTB and VirtIO RNG.
rm -f "$target/etc/init.d/S01seedrng"

# Buildroot converts wheel RPATH entries to RUNPATH. The dynamic linker
# does not inherit RUNPATH for transitive dependencies, so expose the
# already vendored, uniquely named libraries at the standard library path.
site=python3.11/site-packages
for vendor in numpy.libs pillow.libs; do
    for library in "$target/usr/lib/$site/$vendor/"*.so*; do
        [ -f "$library" ] || continue
        name=${library##*/}
        ln -sfn "$site/$vendor/$name" "$target/usr/lib/$name"
    done
done
