"""
Unit Tests for Image Preprocessing Pipeline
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

from inference import EdgeClassifier, HAS_TFLITE_RUNTIME


class TestPreprocessing(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        model_path = os.path.join(PROJECT_ROOT, "models", "mobilenet.tflite")
        labels_path = os.path.join(PROJECT_ROOT, "models", "labels.txt")
        cls.classifier = EdgeClassifier(model_path=model_path, labels_path=labels_path, num_threads=1)

    def test_synthetic_input_shape(self):
        """Verify synthetic input produces (1, 224, 224, 3) tensor."""
        tensor = self.classifier.preprocess_image("synthetic_frame")
        self.assertIsNotNone(tensor)
        self.assertEqual(tensor.shape, (1, 224, 224, 3))

    def test_tensor_dtype_matches_model(self):
        """Preprocessing must inspect model input metadata and produce matching tensor dtype."""
        if self.classifier.input_details and len(self.classifier.input_details) > 0:
            expected_dtype = self.classifier.input_details[0]['dtype']
        else:
            expected_dtype = np.uint8 if self.classifier.is_quantized else np.float32

        tensor = self.classifier.preprocess_image("synthetic_frame")
        self.assertEqual(tensor.dtype, expected_dtype)
        if expected_dtype == np.uint8:
            self.assertTrue(np.all(tensor >= 0))
            self.assertTrue(np.all(tensor <= 255))
        elif expected_dtype == np.int8:
            self.assertTrue(np.all(tensor >= -128))
            self.assertTrue(np.all(tensor <= 127))

    def test_real_image_preprocessing(self):
        """Verify existing test image loads and converts accurately to matching dtype."""
        sample_img = os.path.join(PROJECT_ROOT, "test_images", "dog.jpg")
        if os.path.exists(sample_img):
            tensor = self.classifier.preprocess_image(sample_img)
            self.assertEqual(tensor.shape, (1, 224, 224, 3))
            if self.classifier.input_details and len(self.classifier.input_details) > 0:
                expected_dtype = self.classifier.input_details[0]['dtype']
            else:
                expected_dtype = np.uint8 if self.classifier.is_quantized else np.float32
            self.assertEqual(tensor.dtype, expected_dtype)

    def test_numpy_array_input(self):
        """Verify direct numpy array input is correctly shaped."""
        raw_arr = np.zeros((224, 224, 3), dtype=np.uint8)
        tensor = self.classifier.preprocess_image(raw_arr)
        self.assertEqual(tensor.shape, (1, 224, 224, 3))

    def test_preprocessing_target_dtype_override(self):
        """Verify preprocessing adapts correctly to float32, int8, and uint8 without blind forcing."""
        # Test Float32 normalization: [-1.0, 1.0]
        f32_tensor = self.classifier.preprocess_image("synthetic_frame", target_dtype=np.float32)
        self.assertEqual(f32_tensor.dtype, np.float32)
        self.assertTrue(np.all(f32_tensor >= -1.0))
        self.assertTrue(np.all(f32_tensor <= 1.0))

        # Test Int8 quantized range: [-128, 127]
        i8_tensor = self.classifier.preprocess_image("synthetic_frame", target_dtype=np.int8)
        self.assertEqual(i8_tensor.dtype, np.int8)
        self.assertTrue(np.all(i8_tensor >= -128))
        self.assertTrue(np.all(i8_tensor <= 127))

        # Test UInt8 quantized range: [0, 255]
        u8_tensor = self.classifier.preprocess_image("synthetic_frame", target_dtype=np.uint8)
        self.assertEqual(u8_tensor.dtype, np.uint8)
        self.assertTrue(np.all(u8_tensor >= 0))
        self.assertTrue(np.all(u8_tensor <= 255))

    def test_float_image_array_scaling(self):
        """Verify float input arrays in [0.0, 1.0] are scaled rather than truncated to zero."""
        half_gray = np.full((224, 224, 3), 0.5, dtype=np.float32)
        u8_tensor = self.classifier.preprocess_image(half_gray, target_dtype=np.uint8)
        self.assertEqual(u8_tensor.dtype, np.uint8)
        # 0.5 * 255 = 127 or 128, not 0
        self.assertTrue(np.all(u8_tensor >= 120))
        self.assertTrue(np.all(u8_tensor <= 135))

    def test_missing_image_raises_error(self):
        """Verify non-existent image file raises FileNotFoundError instead of silent fallback."""
        missing_path = os.path.join(PROJECT_ROOT, "test_images", "non_existent_image_12345.jpg")
        with self.assertRaises(FileNotFoundError):
            self.classifier.preprocess_image(missing_path)


if __name__ == "__main__":
    unittest.main()
