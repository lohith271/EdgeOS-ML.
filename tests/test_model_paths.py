"""
Unit Tests for Model Path Resolution and Asset Integrity
Track A: Edge ML Inference Appliance
"""

import os
import sys
import unittest

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
APP_DIR = os.path.join(PROJECT_ROOT, "app")
sys.path.insert(0, APP_DIR)

from inference import resolve_default_path, EdgeClassifier


class TestModelPaths(unittest.TestCase):

    def test_model_file_exists(self):
        """Model file must exist and be greater than 3 MB."""
        model_path = os.path.join(PROJECT_ROOT, "models", "mobilenet.tflite")
        self.assertTrue(os.path.exists(model_path), f"Missing model at {model_path}")
        size = os.path.getsize(model_path)
        self.assertGreater(size, 3 * 1024 * 1024, "Model file size unexpectedly small")

    def test_labels_file_exists_and_complete(self):
        """Labels file must contain 1001 ImageNet categories."""
        labels_path = os.path.join(PROJECT_ROOT, "models", "labels.txt")
        self.assertTrue(os.path.exists(labels_path), f"Missing labels at {labels_path}")
        with open(labels_path, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f.readlines()]
        self.assertEqual(len(lines), 1001, "Expected 1001 ImageNet classes in labels.txt")
        self.assertEqual(lines[0], "background")
        self.assertIn("Samoyed, Samoyede", lines)

    def test_path_resolver(self):
        """resolve_default_path should correctly locate mobilenet.tflite in repository."""
        resolved = resolve_default_path("mobilenet.tflite", "models")
        self.assertTrue(os.path.exists(resolved))
        self.assertTrue(resolved.endswith("mobilenet.tflite"))

    def test_rootfs_overlay_sync(self):
        """Verify models and application are mirrored in rootfs_overlay for Buildroot packaging."""
        overlay_model = os.path.join(PROJECT_ROOT, "rootfs_overlay", "opt", "ml_app", "models", "mobilenet.tflite")
        overlay_labels = os.path.join(PROJECT_ROOT, "rootfs_overlay", "opt", "ml_app", "models", "labels.txt")
        overlay_app = os.path.join(PROJECT_ROOT, "rootfs_overlay", "opt", "ml_app", "inference.py")

        self.assertTrue(os.path.exists(overlay_model), "Model not staged in rootfs_overlay")
        self.assertTrue(os.path.exists(overlay_labels), "Labels not staged in rootfs_overlay")
        self.assertTrue(os.path.exists(overlay_app), "Application not staged in rootfs_overlay")


if __name__ == "__main__":
    unittest.main()
