"""
Unit Tests for Buildroot, Linux Kernel, Board Scripts, and Security Configurations
Track A: Edge ML Inference Appliance
"""

import os
import unittest

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
CONFIGS_DIR = os.path.join(PROJECT_ROOT, "configs")
OVERLAY_DIR = os.path.join(PROJECT_ROOT, "rootfs_overlay")
BOARD_DIR = os.path.join(PROJECT_ROOT, "board", "raspberrypi4-64")


class TestSystemConfigurations(unittest.TestCase):

    def test_buildroot_defconfig_symbols(self):
        """Verify rpi4_ml_distro_defconfig includes all required userspace packages."""
        defconfig = os.path.join(CONFIGS_DIR, "rpi4_ml_distro_defconfig")
        self.assertTrue(os.path.exists(defconfig))
        with open(defconfig, "r", encoding="utf-8") as f:
            content = f.read()

        required_symbols = [
            "BR2_aarch64=y",
            "BR2_cortex_a72=y",
            "BR2_PACKAGE_PYTHON3=y",
            "BR2_PACKAGE_PYTHON_NUMPY=y",
            "BR2_PACKAGE_LIBFLATBUFFERS=y",
            "BR2_PACKAGE_IPTABLES=y",
            "BR2_PACKAGE_DROPBEAR=y",
            "BR2_ROOTFS_OVERLAY=\"rootfs_overlay\"",
            "BR2_TARGET_ROOTFS_EXT2_SIZE=\"250M\""
        ]
        for sym in required_symbols:
            self.assertIn(sym, content, f"Defconfig missing mandatory symbol: {sym}")

    def test_kernel_defconfig_tuning(self):
        """Verify rpi4_ml_kernel_defconfig applies ML memory tuning and security hardening."""
        kdefconfig = os.path.join(CONFIGS_DIR, "rpi4_ml_kernel_defconfig")
        self.assertTrue(os.path.exists(kdefconfig))
        with open(kdefconfig, "r", encoding="utf-8") as f:
            content = f.read()

        mandatory_kernel_opts = [
            "CONFIG_ARM64=y",
            "CONFIG_CMA=y",
            "CONFIG_CMA_SIZE_MBYTES=128",
            "CONFIG_TRANSPARENT_HUGEPAGE=y",
            "CONFIG_STRICT_KERNEL_RWX=y",
            "CONFIG_RANDOMIZE_BASE=y",
            "CONFIG_BCMGENET=y",
            "CONFIG_VIDEO_V4L2=y"
        ]
        for opt in mandatory_kernel_opts:
            self.assertIn(opt, content, f"Kernel defconfig missing option: {opt}")

        pruned_subsystems = [
            "# CONFIG_BT is not set",
            "# CONFIG_SOUND is not set",
            "# CONFIG_NFS_FS is not set"
        ]
        for opt in pruned_subsystems:
            self.assertIn(opt, content, f"Kernel defconfig did not prune: {opt}")

    def test_fstab_mount_options(self):
        """Verify rootfs is configured as read-only and ephemeral directories use tmpfs."""
        fstab = os.path.join(OVERLAY_DIR, "etc", "fstab")
        self.assertTrue(os.path.exists(fstab))
        with open(fstab, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f.readlines() if l.strip() and not l.startswith("#")]

        # Check root mount
        root_lines = [l for l in lines if "/dev/root" in l or " / " in l]
        self.assertTrue(len(root_lines) > 0, "Missing root mount in fstab")
        self.assertIn("ro", root_lines[0], "Root mount is not read-only (ro)")

        # Check tmpfs mounts
        tmp_lines = [l for l in lines if "/tmp" in l]
        self.assertTrue(len(tmp_lines) > 0, "Missing /tmp tmpfs mount in fstab")
        self.assertIn("tmpfs", tmp_lines[0])

    def test_board_scripts_and_firmware_config(self):
        """Verify referenced board scripts and firmware configs exist and are non-empty."""
        post_build = os.path.join(BOARD_DIR, "post-build.sh")
        post_image = os.path.join(BOARD_DIR, "post-image.sh")
        config_4 = os.path.join(BOARD_DIR, "config_4_64bit.txt")
        cmdline = os.path.join(BOARD_DIR, "cmdline.txt")

        self.assertTrue(os.path.isfile(post_build), "board/raspberrypi4-64/post-build.sh is missing")
        self.assertTrue(os.path.isfile(post_image), "board/raspberrypi4-64/post-image.sh is missing")
        self.assertTrue(os.path.isfile(config_4), "board/raspberrypi4-64/config_4_64bit.txt is missing")
        self.assertTrue(os.path.isfile(cmdline), "board/raspberrypi4-64/cmdline.txt is missing")

        self.assertGreater(os.path.getsize(post_build), 50)
        self.assertGreater(os.path.getsize(post_image), 50)
        self.assertGreater(os.path.getsize(config_4), 50)

    def test_firewall_hardening_configuration(self):
        """Verify firewall configuration enforces safe management subnet and RFC1918 safe fallback."""
        conf_path = os.path.join(OVERLAY_DIR, "etc", "firewall.conf")
        init_path = os.path.join(OVERLAY_DIR, "etc", "init.d", "S01firewall")

        self.assertTrue(os.path.isfile(conf_path))
        self.assertTrue(os.path.isfile(init_path))

        with open(conf_path, "r", encoding="utf-8") as f:
            conf_text = f.read()
        self.assertIn("MGMT_SUBNET=", conf_text)
        self.assertIn("ALLOW_UNRESTRICTED_SSH=", conf_text)

        with open(init_path, "r", encoding="utf-8") as f:
            init_text = f.read()
        self.assertIn("10.0.0.0/8", init_text)
        self.assertIn("172.16.0.0/12", init_text)
        self.assertIn("192.168.0.0/16", init_text)


if __name__ == "__main__":
    unittest.main()
