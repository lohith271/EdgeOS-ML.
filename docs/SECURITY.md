# QEMU security design

The appliance serves local image inference on a private virtual network. `virtio-net` uses QEMU user networking with restricted mode and no host forwarding. The serial root login is for the local demonstration. The custom guest installs no SSH server.

| Control | Implementation | Live check |
| --- | --- | --- |
| Read-only system | QEMU attaches the ext4 device read-only and the kernel mounts `/` read-only. Buildroot omits the init remount. | `edgeos-checks` reads `/proc/mounts` and attempts to write at the root. |
| Volatile writable state | `/run`, `/tmp`, `/var/log` and `/dev/shm` use tmpfs. OverlayFS mounts `/var/lib/edgeos` using its original rootfs directory as lowerdir and `/run` as backing for upper and work directories. | The guest test records mount types and performs writes on the overlay and temporary mounts. |
| Inbound filtering | iptables loads a ruleset with default DROP for INPUT and FORWARD. Loopback, DHCP replies and established/related traffic are allowed. The guest kernel disables IPv6. | `iptables -S` plus an assigned IPv4 address on the VirtIO interface. |
| Network and kernel sysctls | Forwarding and redirect acceptance are disabled. Reverse-path filtering and SYN cookies are enabled. Kernel pointer access and unprivileged dmesg are restricted. | `sysctl -n` probes the effective settings. |
| Compile-time mitigation | Strict kernel write/execute permissions, stack protector and KASLR support in the effective ARM64 kernel configuration. | Inspect `/proc/config.gz`. This check verifies configuration. |
| Application permissions | The automatic finite workload runs as the dedicated `edgeos` user. Application assets are root-owned. Service logs use a 0750 directory and 0640 log file. | Check UID in the sample output, model ownership and mode, and service log mode. |

`S10edge_storage`, `S11edge_security` and `S99edge_ml` run from BusyBox init. Service and scratch data is cleared on reboot because OverlayFS and runtime writes are backed by RAM. A read-only guest mount reduces application writes to its boot media. Physical flash endurance and power interruption behavior require board testing.
