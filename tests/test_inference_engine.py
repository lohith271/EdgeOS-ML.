"""
Unit Tests for Machine Learning Inference Engine
Track A: Edge ML Inference Appliance
"""

import os
import sys
import unittest
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
APP_DIR = os.path.join(PROJECT_ROOT, "app")
sys.path.insert(0, APP_DIR)

from inference import (
    EdgeClassifier,
    STATUS_REAL_INFERENCE,
    STATUS_SIMULATION,
    STATUS_RUNTIME_UNAVAILABLE,
    STATUS_MODEL_UNAVAILABLE,
    STATUS_ERROR,
    HAS_TFLITE_RUNTIME,
)


class TestInferenceEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.model_path = os.path.join(PROJECT_ROOT, "models", "mobilenet.tflite")
        cls.labels_path = os.path.join(PROJECT_ROOT, "models", "labels.txt")
        cls.classifier = EdgeClassifier(model_path=cls.model_path, labels_path=cls.labels_path, num_threads=2)

    # -------------------------------------------------------------------------
    # Environment-Dependent Tests (Require real TFLite / LiteRT runtime)
    # -------------------------------------------------------------------------

    @unittest.skipUnless(HAS_TFLITE_RUNTIME, "TensorFlow Lite / LiteRT runtime engine is not installed in current environment")
    def test_classifier_initialization(self):
        """Classifier must initialize interpreter and load labels when runtime is present."""
        self.assertIsNotNone(self.classifier.interpreter)
        self.assertEqual(len(self.classifier.labels), 1001)
        self.assertTrue(self.classifier.is_quantized)
        self.assertEqual(self.classifier.init_status, STATUS_REAL_INFERENCE)

    @unittest.skipUnless(HAS_TFLITE_RUNTIME, "TensorFlow Lite / LiteRT runtime engine is not installed in current environment")
    def test_single_prediction_structure(self):
        """Predict returns top 5 detections with class_id, label, confidence, and latency."""
        tensor = self.classifier.preprocess_image("synthetic_frame")
        results, latency_ms, is_real = self.classifier.predict(tensor, top_k=5)

        self.assertTrue(is_real)
        self.assertGreater(latency_ms, 0.0)
        self.assertEqual(len(results), 5)

        for res in results:
            self.assertIn("class_id", res)
            self.assertIn("label", res)
            self.assertIn("confidence", res)
            self.assertIsInstance(res["class_id"], int)
            self.assertIsInstance(res["confidence"], float)
            self.assertGreaterEqual(res["confidence"], 0.0)
            self.assertLessEqual(res["confidence"], 1.0)

    @unittest.skipUnless(HAS_TFLITE_RUNTIME, "TensorFlow Lite / LiteRT runtime engine is not installed in current environment")
    def test_predict_detailed_schema(self):
        """predict_detailed must return full documented schema with explicit status."""
        tensor = self.classifier.preprocess_image("synthetic_frame")
        detailed = self.classifier.predict_detailed(tensor, top_k=3)

        self.assertEqual(detailed["status"], STATUS_REAL_INFERENCE)
        self.assertTrue(detailed["is_real_inference"])
        self.assertIsNotNone(detailed["runtime_backend"])
        self.assertEqual(detailed["model_name"], "mobilenet.tflite")
        self.assertGreater(detailed["latency_ms"], 0.0)
        self.assertEqual(len(detailed["top_predictions"]), 3)
        self.assertIsNone(detailed["error"])

    @unittest.skipUnless(HAS_TFLITE_RUNTIME, "TensorFlow Lite / LiteRT runtime engine is not installed in current environment")
    def test_dog_image_accuracy(self):
        """Test image dog.jpg must classify as Samoyed with high confidence on real runtime."""
        dog_path = os.path.join(PROJECT_ROOT, "test_images", "dog.jpg")
        if os.path.exists(dog_path):
            tensor = self.classifier.preprocess_image(dog_path)
            results, _, is_real = self.classifier.predict(tensor, top_k=3)
            self.assertTrue(is_real)
            top_prediction = results[0]
            self.assertEqual(top_prediction["class_id"], 259)
            self.assertEqual(top_prediction["label"], "Samoyed, Samoyede")
            self.assertGreater(top_prediction["confidence"], 0.90)

    @unittest.skipUnless(HAS_TFLITE_RUNTIME, "TensorFlow Lite / LiteRT runtime engine is not installed in current environment")
    def test_benchmark_statistics(self):
        """Benchmark routine must return valid distribution metrics on real runtime."""
        stats = self.classifier.benchmark(warmup_runs=2, test_runs=5)
        self.assertEqual(stats["total_iterations"], 5)
        self.assertGreater(stats["avg_latency_ms"], 0.0)
        self.assertGreater(stats["throughput_fps"], 0.0)
        self.assertLessEqual(stats["min_latency_ms"], stats["max_latency_ms"])

    # -------------------------------------------------------------------------
    # Environment-Independent Tests (Always execute regardless of runtime)
    # -------------------------------------------------------------------------

    def test_simulation_honesty(self):
        """When forced into emulation, system must not fabricate fake latency or predictions."""
        emulated_classifier = EdgeClassifier(
            model_path=self.model_path,
            labels_path=self.labels_path,
            num_threads=1,
            force_emulation=True
        )
        tensor = emulated_classifier.preprocess_image("synthetic_frame")
        detailed = emulated_classifier.predict_detailed(tensor)

        self.assertEqual(detailed["status"], STATUS_SIMULATION)
        self.assertFalse(detailed["is_real_inference"])
        self.assertEqual(detailed["latency_ms"], 0.0)
        self.assertEqual(detailed["confidence"], 0.0)
        self.assertIn("SIMULATION", detailed["predicted_class"])

    def test_camera_graceful_fallback(self):
        """Camera capture must not crash when no physical camera hardware is connected."""
        frame, msg = self.classifier.capture_frame(camera_id=99)
        self.assertIsNone(frame)
        self.assertIsInstance(msg, str)

    def test_missing_model_error_handling(self):
        """Missing model file must produce clean MODEL_UNAVAILABLE status without crashing."""
        missing_classifier = EdgeClassifier(
            model_path=os.path.join(PROJECT_ROOT, "models", "non_existent_model_xyz.tflite"),
            labels_path=self.labels_path,
            num_threads=1
        )
        self.assertEqual(missing_classifier.init_status, STATUS_MODEL_UNAVAILABLE)
        self.assertIsNone(missing_classifier.interpreter)

    def test_corrupt_model_error_handling(self):
        """Corrupt or truncated model file (< 1MB) must produce clean ERROR status."""
        # Use an existing non-model text file as a stub
        corrupt_path = os.path.join(PROJECT_ROOT, "models", "labels.txt")
        corrupt_classifier = EdgeClassifier(
            model_path=corrupt_path,
            labels_path=self.labels_path,
            num_threads=1
        )
        self.assertEqual(corrupt_classifier.init_status, STATUS_ERROR)
        self.assertIsNone(corrupt_classifier.interpreter)


if __name__ == "__main__":
    unittest.main()
