#!/bin/sh
set -eu

check() {
    label=$1
    shift
    if "$@"; then
        printf 'EDGEOS_CHECK PASS %s\n' "$label"
    else
        printf 'EDGEOS_CHECK FAIL %s\n' "$label" >&2
        exit 1
    fi
}

is_mount() {
    awk -v path="$1" -v type="$2" -v mode="$3" '
        $2 == path && $3 == type && $4 ~ "(^|,)" mode "(,|$)" {found=1}
        END {exit !found}
    ' /proc/mounts
}

is_value() {
    [ "$(sysctl -n "$1")" = "$2" ]
}

immutable() {
    if touch /.edgeos-write-test 2>/dev/null; then
        rm -f /.edgeos-write-test
        return 1
    fi
}

writable() {
    probe="$1/.edgeos-write-test"
    (umask 077; printf 'edgeos\n' > "$probe") &&
        grep -qx edgeos "$probe" && rm -f "$probe"
}

firewall() {
    rules=$(iptables -S) &&
        printf '%s\n' "$rules" &&
        printf '%s\n' "$rules" | grep -qx -- "-P $1 DROP"
}

network() {
    ip -4 addr show dev eth0 | grep -q 'inet '
}

kernel_feature() {
    zcat /proc/config.gz | grep -qx "$1=y"
}

uname -a
check aarch64 test "$(uname -m)" = aarch64
case "$(uname -r)" in *-edgeos-ml) echo 'EDGEOS_CHECK PASS custom-kernel' ;; *) exit 1 ;; esac
check root-read-only is_mount / ext4 ro
check reject-root-writes immutable
check overlayfs is_mount /var/lib/edgeos overlay rw
check overlay-writes writable /var/lib/edgeos
for dir in /tmp /run /var/log; do
    check "tmpfs-$dir" is_mount "$dir" tmpfs rw
    check "writable-$dir" writable "$dir"
done
for symbol in CONFIG_VIRTIO_MMIO CONFIG_VIRTIO_BLK CONFIG_VIRTIO_NET CONFIG_SERIAL_AMBA_PL011_CONSOLE CONFIG_EXT4_FS CONFIG_OVERLAY_FS CONFIG_STRICT_KERNEL_RWX CONFIG_STACKPROTECTOR_STRONG CONFIG_RANDOMIZE_BASE; do
    check "$symbol" kernel_feature "$symbol"
done
check firewall-input firewall INPUT
check firewall-forward firewall FORWARD
check forwarding-disabled is_value net.ipv4.ip_forward 0
check reverse-path-filter is_value net.ipv4.conf.all.rp_filter 1
check redirects-disabled is_value net.ipv4.conf.all.accept_redirects 0
check syn-cookies is_value net.ipv4.tcp_syncookies 1
check dmesg-restricted is_value kernel.dmesg_restrict 1
check kernel-pointers-restricted is_value kernel.kptr_restrict 2
check protected-model test "$(stat -c '%u:%a' /opt/ml_app/models/mobilenet.tflite)" = 0:644
check virtual-network network
check guest-device-tree test -s /sys/firmware/fdt
check installed-model test -s /opt/ml_app/models/mobilenet.tflite
