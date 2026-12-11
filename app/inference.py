#!/usr/bin/env python3
"""
Edge ML Inference Engine - Track A: MobileNetV2 Image Classification
Target Platform: Custom Embedded Linux (Raspberry Pi 4 / ARM64 & Host Evaluation)
Runtime Engine: TensorFlow Lite / LiteRT FlatBuffers Interpreter
"""

import os
import sys
import time
import argparse
import logging
from typing import List, Tuple, Dict, Any, Optional

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("EdgeML-Inference")

# Status Constants for Honest Operational Reporting
STATUS_REAL_INFERENCE = "REAL_INFERENCE"
STATUS_SIMULATION = "SIMULATION"
STATUS_RUNTIME_UNAVAILABLE = "RUNTIME_UNAVAILABLE"
STATUS_MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
STATUS_ERROR = "ERROR"

# Multi-backend loader for TensorFlow Lite / LiteRT
TFLITE_BACKEND = None
tflite_interpreter = None

try:
    # Priority 1: Google LiteRT (modern runtime for Python 3.11/3.12+)
    import ai_edge_litert.interpreter as tflite
    tflite_interpreter = tflite.Interpreter
    TFLITE_BACKEND = "ai_edge_litert"
except ImportError:
    try:
        # Priority 2: Standalone tflite_runtime (standard on embedded Linux)
        import tflite_runtime.interpreter as tflite
        tflite_interpreter = tflite.Interpreter
        TFLITE_BACKEND = "tflite_runtime"
    except ImportError:
        try:
            # Priority 3: Full TensorFlow Lite module (common on development hosts)
            import tensorflow.lite as tflite
            tflite_interpreter = tflite.Interpreter
            TFLITE_BACKEND = "tensorflow.lite"
        except ImportError:
            TFLITE_BACKEND = None
            tflite_interpreter = None
            logger.warning("[BACKEND] No TFLite runtime backend found. Real inference unavailable.")

HAS_TFLITE_RUNTIME = (tflite_interpreter is not None)

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    logger.error("NumPy is required for tensor manipulation.")

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


def resolve_default_path(filename: str, subfolder: str = "models") -> str:
    """Finds a file across common repository and rootfs installation locations."""
    candidates = [
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), subfolder, filename),
        os.path.join("/opt/ml_app", subfolder, filename),
        os.path.join("/opt/ml_app", filename),
        os.path.join(os.getcwd(), subfolder, filename),
        os.path.join(os.getcwd(), filename),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]


class EdgeClassifier:
    """Manages TensorFlow Lite model loading, preprocessing, and inference execution."""

    def __init__(self, model_path: Optional[str] = None, labels_path: Optional[str] = None, num_threads: int = 4, force_emulation: bool = False):
        self.model_path = model_path or resolve_default_path("mobilenet.tflite", "models")
        self.labels_path = labels_path or resolve_default_path("labels.txt", "models")
        self.num_threads = num_threads
        self.force_emulation = force_emulation
        self.interpreter = None
        self.input_details = None
        self.output_details = None
        self.labels: List[str] = []
        self.backend = None
        self.is_quantized = False
        # Default quantization expectation based on model naming when runtime is absent
        if self.model_path and "mobilenet" in os.path.basename(self.model_path).lower():
            self.is_quantized = True
        self.init_status = STATUS_SIMULATION if force_emulation else STATUS_RUNTIME_UNAVAILABLE

        self._load_labels()
        if not self.force_emulation:
            self._init_interpreter()
        else:
            self.init_status = STATUS_SIMULATION
            logger.warning("[MODE: EXPLICIT EMULATION] Skipping hardware runtime initialization.")

    @property
    def has_real_runtime(self) -> bool:
        """Returns True if a real TFLite/LiteRT interpreter is initialized and ready."""
        return self.interpreter is not None and self.init_status == STATUS_REAL_INFERENCE

    def _load_labels(self):
        """Loads ImageNet label mapping file."""
        if os.path.exists(self.labels_path):
            with open(self.labels_path, 'r', encoding='utf-8') as f:
                self.labels = [line.strip() for line in f.readlines()]
            logger.info(f"Loaded {len(self.labels)} class labels from {self.labels_path}")
        else:
            logger.warning(f"Label file not found at {self.labels_path}. Using fallback numeric indices.")
            self.labels = [f"Class_{i}" for i in range(1001)]

    def _init_interpreter(self):
        """Initializes the TFLite Interpreter, validates model integrity, and allocates tensor buffers."""
        if not self.model_path or not os.path.exists(self.model_path):
            self.init_status = STATUS_MODEL_UNAVAILABLE
            logger.error(f"[MODEL MISSING] Model file not found at: {self.model_path}")
            return

        model_size = os.path.getsize(self.model_path)
        if model_size < 1000000:
            self.init_status = STATUS_ERROR
            logger.error(f"[MODEL CORRUPT] Model size unexpectedly small: {model_size} bytes")
            return

        if tflite_interpreter is None:
            self.init_status = STATUS_RUNTIME_UNAVAILABLE
            logger.warning("[NO ENGINE] Neither ai_edge_litert, tflite_runtime, nor tensorflow.lite is available.")
            return

        try:
            t0 = time.perf_counter()
            logger.info(f"Loading TFLite model from: {self.model_path} via backend: {TFLITE_BACKEND}")
            self.interpreter = tflite_interpreter(
                model_path=self.model_path,
                num_threads=self.num_threads
            )
            self.interpreter.allocate_tensors()
            load_time = (time.perf_counter() - t0) * 1000.0

            self.input_details = self.interpreter.get_input_details()
            self.output_details = self.interpreter.get_output_details()
            self.backend = TFLITE_BACKEND

            input_dtype = self.input_details[0]['dtype']
            self.is_quantized = (input_dtype in (np.uint8, np.int8))
            self.init_status = STATUS_REAL_INFERENCE

            logger.info(f"Model Loaded in {load_time:.2f} ms")
            logger.info(f"Input Tensor : Shape={self.input_details[0]['shape']}, DType={input_dtype}")
            logger.info(f"Output Tensor: Shape={self.output_details[0]['shape']}, DType={self.output_details[0]['dtype']}")
        except Exception as e:
            self.init_status = STATUS_ERROR
            self.interpreter = None
            logger.error(f"Failed to initialize interpreter: {str(e)}")

    def capture_frame(self, camera_id: int = 0) -> Tuple[Optional[np.ndarray], str]:
        """
        Attempts to capture a single frame from physical camera device (V4L2/USB).
        Returns: (rgb_numpy_array or None, status_message)
        """
        if not CV2_AVAILABLE:
            return None, "OpenCV (cv2) is not available for camera capture."
        try:
            cap = cv2.VideoCapture(camera_id)
            if not cap.isOpened():
                return None, f"Camera device {camera_id} could not be opened (no hardware camera attached)."
            ret, frame = cap.read()
            cap.release()
            if not ret or frame is None:
                return None, f"Failed to retrieve frame from camera device {camera_id}."
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            return rgb_frame, "SUCCESS"
        except Exception as e:
            return None, f"Camera capture error: {str(e)}"

    def preprocess_image(self, image_input: Any, target_dtype: Optional[Any] = None) -> np.ndarray:
        """
        Preprocesses input image to matching tensor dimensions (1x224x224x3).
        Inspects model input metadata when interpreter is available or accepts explicit target_dtype.
        Does not blindly force uint8 when the active model expects float32 or int8.
        """
        if not NUMPY_AVAILABLE:
            raise RuntimeError("NumPy is required for preprocessing.")

        img_rgb = None
        synthetic_tokens = {"synthetic_frame", "benchmark_synthetic", "live_frame"}

        if isinstance(image_input, str):
            if image_input in synthetic_tokens:
                # Deterministic synthetic test pattern
                img_rgb = np.zeros((224, 224, 3), dtype=np.uint8)
                img_rgb[:, :, 0] = 120
                img_rgb[:, :, 1] = 180
                img_rgb[:, :, 2] = 220
            elif os.path.exists(image_input):
                if PIL_AVAILABLE:
                    pil_img = Image.open(image_input).convert('RGB')
                    pil_img = pil_img.resize((224, 224), Image.Resampling.BILINEAR)
                    img_rgb = np.array(pil_img, dtype=np.uint8)
                elif CV2_AVAILABLE:
                    bgr = cv2.imread(image_input)
                    if bgr is None:
                        raise ValueError(f"OpenCV failed to decode image: {image_input}")
                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    img_rgb = cv2.resize(rgb, (224, 224)).astype(np.uint8)
                else:
                    raise RuntimeError("Either Pillow or OpenCV is required to load image files.")
            else:
                raise FileNotFoundError(f"Image file does not exist: {image_input}")
        elif isinstance(image_input, np.ndarray):
            arr = image_input
            # If float array in [0.0, 1.0], scale to [0.0, 255.0] before conversion
            if np.issubdtype(arr.dtype, np.floating) and arr.max() <= 1.0:
                arr = (arr * 255.0).clip(0, 255)

            if arr.shape == (224, 224, 3):
                img_rgb = arr.astype(np.uint8)
            elif arr.shape == (1, 224, 224, 3):
                img_rgb = arr[0].astype(np.uint8)
            else:
                # Resize if spatial dimensions differ
                if PIL_AVAILABLE:
                    pil_img = Image.fromarray(arr.astype(np.uint8)).convert('RGB')
                    pil_img = pil_img.resize((224, 224), Image.Resampling.BILINEAR)
                    img_rgb = np.array(pil_img, dtype=np.uint8)
                elif CV2_AVAILABLE:
                    img_rgb = cv2.resize(arr.astype(np.uint8), (224, 224))
                else:
                    raise ValueError(f"Unsupported numpy array shape: {image_input.shape}")
        else:
            raise TypeError(f"Unsupported image_input type: {type(image_input)}")

        # Batch dimension: (1, 224, 224, 3)
        tensor = np.expand_dims(img_rgb, axis=0)

        # Determine expected dtype from explicit parameter or model input tensor metadata
        if target_dtype is not None:
            expected_dtype = target_dtype
        elif self.input_details and len(self.input_details) > 0:
            expected_dtype = self.input_details[0]['dtype']
        else:
            expected_dtype = np.uint8 if self.is_quantized else np.float32

        # Format according to expected dtype and quantization parameters
        if expected_dtype == np.uint8:
            return tensor.clip(0, 255).astype(np.uint8)
        elif expected_dtype == np.float32:
            # Float32 MobileNet normalization: [-1.0, 1.0]
            return ((tensor.astype(np.float32) / 127.5) - 1.0)
        elif expected_dtype == np.int8:
            if self.input_details and len(self.input_details) > 0:
                quant = self.input_details[0].get('quantization')
                if quant and len(quant) == 2 and quant[0] > 0:
                    scale, zero_point = quant
                    norm = (tensor.astype(np.float32) / 127.5) - 1.0
                    return np.clip(np.round(norm / scale) + zero_point, -128, 127).astype(np.int8)
            return (tensor.astype(np.int16) - 128).astype(np.int8)
        else:
            return tensor.astype(expected_dtype)

    def predict_detailed(self, input_tensor: np.ndarray, top_k: int = 5) -> Dict[str, Any]:
        """
        Executes an inference pass and returns a complete, documented schema.
        Explicitly reports status: REAL_INFERENCE, SIMULATION, RUNTIME_UNAVAILABLE, MODEL_UNAVAILABLE, ERROR.
        Never fabricates predictions, confidences, or latencies.
        """
        model_name = os.path.basename(self.model_path) if self.model_path else "unknown"

        if self.interpreter is not None and not self.force_emulation:
            try:
                expected_dtype = self.input_details[0]['dtype']
                if input_tensor.dtype != expected_dtype:
                    input_tensor = input_tensor.astype(expected_dtype)
                t_start = time.perf_counter()
                self.interpreter.set_tensor(self.input_details[0]['index'], input_tensor)
                self.interpreter.invoke()
                raw_output = self.interpreter.get_tensor(self.output_details[0]['index'])
                t_end = time.perf_counter()
                latency_ms = (t_end - t_start) * 1000.0

                scores = np.squeeze(raw_output)

                # Compute normalized probabilities
                if self.output_details[0]['dtype'] == np.uint8:
                    scale, zero_point = self.output_details[0].get('quantization', (0.0, 0))
                    if scale > 0:
                        probs = scale * (scores.astype(np.float32) - zero_point)
                    else:
                        probs = scores.astype(np.float32) / 255.0
                    sum_p = np.sum(probs)
                    if sum_p > 0:
                        probs = probs / sum_p
                elif self.output_details[0]['dtype'] == np.int8:
                    scale, zero_point = self.output_details[0].get('quantization', (0.0, 0))
                    if scale > 0:
                        probs = scale * (scores.astype(np.float32) - zero_point)
                    else:
                        probs = (scores.astype(np.float32) + 128.0) / 255.0
                    sum_p = np.sum(probs)
                    if sum_p > 0:
                        probs = probs / sum_p
                else:
                    # Softmax for float logits
                    exp_scores = np.exp(scores - np.max(scores))
                    probs = exp_scores / np.sum(exp_scores)

                top_indices = np.argsort(probs)[-top_k:][::-1]
                predictions = []
                for idx in top_indices:
                    label_name = self.labels[idx] if idx < len(self.labels) else f"Class_{idx}"
                    predictions.append({
                        "class_id": int(idx),
                        "label": label_name,
                        "confidence": float(probs[idx])
                    })

                top_one = predictions[0] if predictions else {"class_id": -1, "label": "None", "confidence": 0.0}

                return {
                    "status": STATUS_REAL_INFERENCE,
                    "is_real_inference": True,
                    "runtime_backend": self.backend,
                    "model_name": model_name,
                    "latency_ms": round(latency_ms, 3),
                    "top_predictions": predictions,
                    "predicted_class": top_one["label"],
                    "class_id": top_one["class_id"],
                    "confidence": round(top_one["confidence"], 4),
                    "error": None
                }
            except Exception as e:
                return {
                    "status": STATUS_ERROR,
                    "is_real_inference": False,
                    "runtime_backend": self.backend,
                    "model_name": model_name,
                    "latency_ms": 0.0,
                    "top_predictions": [],
                    "predicted_class": "ERROR",
                    "class_id": -1,
                    "confidence": 0.0,
                    "error": str(e)
                }

        elif self.force_emulation:
            # Explicit simulation mode: Honest reporting with 0.0 artificial latency
            return {
                "status": STATUS_SIMULATION,
                "is_real_inference": False,
                "runtime_backend": "SIMULATION_MODE",
                "model_name": model_name,
                "latency_ms": 0.0,
                "top_predictions": [
                    {"class_id": -1, "label": "[SIMULATION] Forced emulation mode", "confidence": 0.0}
                ],
                "predicted_class": "[SIMULATION] Forced emulation mode",
                "class_id": -1,
                "confidence": 0.0,
                "error": "Execution forced into simulation mode via --emulate"
            }
        elif not os.path.exists(self.model_path):
            return {
                "status": STATUS_MODEL_UNAVAILABLE,
                "is_real_inference": False,
                "runtime_backend": "NONE",
                "model_name": model_name,
                "latency_ms": 0.0,
                "top_predictions": [
                    {"class_id": -1, "label": "[MODEL_UNAVAILABLE] Weights file missing", "confidence": 0.0}
                ],
                "predicted_class": "[MODEL_UNAVAILABLE]",
                "class_id": -1,
                "confidence": 0.0,
                "error": f"Model weights not found at {self.model_path}"
            }
        else:
            return {
                "status": STATUS_RUNTIME_UNAVAILABLE,
                "is_real_inference": False,
                "runtime_backend": "NONE",
                "model_name": model_name,
                "latency_ms": 0.0,
                "top_predictions": [
                    {"class_id": -1, "label": "[RUNTIME_UNAVAILABLE] No TFLite runtime", "confidence": 0.0}
                ],
                "predicted_class": "[RUNTIME_UNAVAILABLE]",
                "class_id": -1,
                "confidence": 0.0,
                "error": "No supported TFLite interpreter available (ai_edge_litert / tflite_runtime / tensorflow.lite)"
            }

    def predict(self, input_tensor: np.ndarray, top_k: int = 5) -> Tuple[List[Dict[str, Any]], float, bool]:
        """
        Backwards-compatible prediction API.
        Returns: (results_list, latency_ms, is_real_inference)
        """
        detailed = self.predict_detailed(input_tensor, top_k=top_k)
        return detailed["top_predictions"], detailed["latency_ms"], detailed["is_real_inference"]

    def benchmark(self, warmup_runs: int = 10, test_runs: int = 100) -> Dict[str, Any]:
        """Runs a rigorous inference latency benchmark and computes empirical statistics."""
        logger.info(f"Starting Benchmark: {warmup_runs} warmup runs, {test_runs} measured iterations...")
        synthetic_input = self.preprocess_image("benchmark_synthetic")

        # Warmup phase
        for _ in range(warmup_runs):
            self.predict(synthetic_input)

        latencies = []
        is_real = False
        for _ in range(test_runs):
            _, lat, is_real = self.predict(synthetic_input)
            latencies.append(lat)

        if not is_real or len(latencies) == 0 or max(latencies) == 0.0:
            logger.warning("[BENCHMARK NOTICE] Benchmark executed without active hardware runtime. Latency marked UNAVAILABLE.")
            return {
                "model_path": self.model_path,
                "runtime_backend": self.backend if is_real else "UNAVAILABLE",
                "is_real_inference": is_real,
                "threads": self.num_threads,
                "total_iterations": test_runs,
                "avg_latency_ms": 0.0,
                "min_latency_ms": 0.0,
                "max_latency_ms": 0.0,
                "p50_latency_ms": 0.0,
                "p95_latency_ms": 0.0,
                "p99_latency_ms": 0.0,
                "throughput_fps": 0.0,
                "status": "UNAVAILABLE"
            }

        latencies.sort()
        avg_lat = sum(latencies) / len(latencies)
        min_lat = latencies[0]
        max_lat = latencies[-1]
        p50 = latencies[int(len(latencies) * 0.50)]
        p95 = latencies[int(len(latencies) * 0.95)]
        p99 = latencies[int(len(latencies) * 0.99)]
        fps = 1000.0 / avg_lat if avg_lat > 0 else 0.0

        stats = {
            "model_path": self.model_path,
            "runtime_backend": self.backend if is_real else "EMULATED / NONE",
            "is_real_inference": is_real,
            "threads": self.num_threads,
            "total_iterations": test_runs,
            "avg_latency_ms": round(avg_lat, 2),
            "min_latency_ms": round(min_lat, 2),
            "max_latency_ms": round(max_lat, 2),
            "p50_latency_ms": round(p50, 2),
            "p95_latency_ms": round(p95, 2),
            "p99_latency_ms": round(p99, 2),
            "throughput_fps": round(fps, 2),
            "status": "MEASURED"
        }

        logger.info("==============================================================")
        logger.info(f"  BENCHMARK SUMMARY ({'REAL HARDWARE INFERENCE' if is_real else 'SIMULATED'})")
        logger.info("==============================================================")
        logger.info(f"Backend Engine   : {stats['runtime_backend']}")
        logger.info(f"CPU Threads      : {stats['threads']}")
        logger.info(f"Avg Latency      : {stats['avg_latency_ms']} ms")
        logger.info(f"P50 / P95 Latency: {stats['p50_latency_ms']} ms / {stats['p95_latency_ms']} ms")
        logger.info(f"Throughput       : {stats['throughput_fps']} FPS")
        logger.info("==============================================================")
        return stats


def main():
    parser = argparse.ArgumentParser(description="Edge ML Inference Engine (Track A: Real & Defensible)")
    parser.add_argument("--model", type=str, default=None, help="Path to TFLite model")
    parser.add_argument("--labels", type=str, default=None, help="Path to labels file")
    parser.add_argument("--threads", type=int, default=4, help="Number of CPU worker threads")
    parser.add_argument("--image", type=str, default=None, help="Path to input image file to classify")
    parser.add_argument("--camera", type=int, default=None, help="Camera device index (e.g. 0 for /dev/video0)")
    parser.add_argument("--benchmark", action="store_true", help="Run full latency benchmark")
    parser.add_argument("--runs", type=int, default=50, help="Number of benchmark iterations")
    parser.add_argument("--daemon", action="store_true", help="Run in continuous vision loop daemon mode")
    parser.add_argument("--emulate", action="store_true", help="Force simulation mode for testing")

    args = parser.parse_args()

    classifier = EdgeClassifier(
        model_path=args.model,
        labels_path=args.labels,
        num_threads=args.threads,
        force_emulation=args.emulate
    )

    if args.camera is not None and not args.image:
        logger.info(f"Attempting camera frame capture on device index {args.camera}...")
        cam_frame, msg = classifier.capture_frame(camera_id=args.camera)
        if cam_frame is not None:
            tensor = classifier.preprocess_image(cam_frame)
            detailed = classifier.predict_detailed(tensor)
            print("\n==============================================================")
            print(f"      EDGE ML CAMERA PREDICTION ({detailed['status']})")
            print("==============================================================")
            print(f"Camera Device   : /dev/video{args.camera}")
            print(f"Engine Backend  : {detailed['runtime_backend']}")
            print(f"Latency         : {detailed['latency_ms']:.2f} ms")
            print("\nTop Detections:")
            for idx, pred in enumerate(detailed['top_predictions'], 1):
                bar = "█" * int(pred['confidence'] * 25) + "░" * (25 - int(pred['confidence'] * 25))
                print(f"  #{idx} [{pred['class_id']:03d}] {pred['label']:<30} [{bar}] {pred['confidence']*100:5.1f}%")
            print("==============================================================\n")
            return
        else:
            logger.warning(f"[CAMERA FALLBACK] {msg}")
            logger.info("Falling back to synthetic evaluation frame...")
            tensor = classifier.preprocess_image("synthetic_frame")
            detailed = classifier.predict_detailed(tensor)
            print(f"Fallback Prediction: {detailed['predicted_class']} ({detailed['confidence']*100:.1f}%)")
            return

    if args.image:
        logger.info(f"Evaluating image: {args.image}")
        tensor = classifier.preprocess_image(args.image)
        detailed = classifier.predict_detailed(tensor)

        print("\n==============================================================")
        print(f"      EDGE ML PREDICTION OUTPUT ({detailed['status']})")
        print("==============================================================")
        print(f"Input Source    : {args.image}")
        print(f"Engine Backend  : {detailed['runtime_backend']}")
        print(f"Latency         : {detailed['latency_ms']:.2f} ms")
        fps = 1000.0 / detailed['latency_ms'] if detailed['latency_ms'] > 0 else 0.0
        print(f"Throughput      : {fps:.1f} FPS")
        print("\nTop Detections:")
        for idx, pred in enumerate(detailed['top_predictions'], 1):
            bar = "█" * int(pred['confidence'] * 25) + "░" * (25 - int(pred['confidence'] * 25))
            print(f"  #{idx} [{pred['class_id']:03d}] {pred['label']:<30} [{bar}] {pred['confidence']*100:5.1f}%")
        print("==============================================================\n")
        return

    if args.benchmark or not args.daemon:
        classifier.benchmark(warmup_runs=5, test_runs=args.runs)
        if not args.daemon:
            return

    if args.daemon:
        logger.info("Starting Edge ML Vision Loop Daemon...")
        frame_count = 0
        try:
            while True:
                frame_count += 1
                if args.camera is not None:
                    frame, msg = classifier.capture_frame(camera_id=args.camera)
                    tensor = classifier.preprocess_image(frame if frame is not None else "live_frame")
                else:
                    tensor = classifier.preprocess_image("live_frame")

                detailed = classifier.predict_detailed(tensor)
                logger.info(f"[Frame #{frame_count:05d}] Class: {detailed['predicted_class']:<20} | Conf: {detailed['confidence']*100:.1f}% | Lat: {detailed['latency_ms']:.1f}ms | Mode: {detailed['status']}")
                time.sleep(0.5)
        except KeyboardInterrupt:
            logger.info("Graceful shutdown requested.")


if __name__ == "__main__":
    main()
