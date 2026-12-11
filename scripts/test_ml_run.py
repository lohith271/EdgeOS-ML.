#!/usr/bin/env python3
"""
Interactive Edge ML Evaluation Suite - EdgeOS-ML (Track A)
Target Architecture: Raspberry Pi 4 Model B (Broadcom BCM2711 / 4x Cortex-A72 @ 1.5 GHz)
Runtime Engine     : TensorFlow Lite / LiteRT Engine
"""

import sys
import os
import time
import argparse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
APP_DIR = os.path.join(PROJECT_ROOT, "app")
MODELS_DIR = os.path.join(PROJECT_ROOT, "models")
TEST_IMAGES_DIR = os.path.join(PROJECT_ROOT, "test_images")

sys.path.insert(0, APP_DIR)
from inference import EdgeClassifier

SAMPLE_INPUTS = {
    "1": ("Samoyed Dog", os.path.join(TEST_IMAGES_DIR, "dog.jpg")),
    "2": ("Domestic Cat", os.path.join(TEST_IMAGES_DIR, "cat.jpg")),
    "3": ("Sports Car", os.path.join(TEST_IMAGES_DIR, "sports_car.jpg")),
    "4": ("Coffee Mug", os.path.join(TEST_IMAGES_DIR, "coffee_mug.jpg")),
    "5": ("Commercial Airliner", os.path.join(TEST_IMAGES_DIR, "airliner.jpg")),
    "6": ("Traffic Signal", os.path.join(TEST_IMAGES_DIR, "traffic_light.jpg")),
}


def render_confidence_bar(confidence: float, width: int = 24) -> str:
    filled = int(round(confidence * width))
    empty = width - filled
    return "█" * filled + "░" * empty


def evaluate_image(classifier: EdgeClassifier, image_path: str, label_hint: str = ""):
    rel_path = os.path.relpath(image_path, PROJECT_ROOT) if image_path.startswith(PROJECT_ROOT) else image_path
    name = label_hint or os.path.basename(image_path)

    print("\n" + "=" * 70)
    print(f"  EVALUATING INPUT : {name}")
    print(f"  File Location    : {rel_path}")
    print("=" * 70)

    if not os.path.exists(image_path):
        print(f"[-] ERROR: File not found at {image_path}")
        return

    # Step 1: Preprocessing
    print("\n[STEP 1] Preprocessing Input Image...")
    t0 = time.perf_counter()
    tensor = classifier.preprocess_image(image_path)
    prep_time = (time.perf_counter() - t0) * 1000.0
    print(f"         Tensor Shape : {tensor.shape} ({tensor.dtype})")
    print(f"         Prep Latency : {prep_time:.2f} ms")

    # Step 2: Inference Pass
    print("\n[STEP 2] Inference Execution...")
    print(f"         Engine Backend: {classifier.backend or 'EMULATED'}")
    results, latency_ms, is_real = classifier.predict(tensor)
    fps = 1000.0 / latency_ms if latency_ms > 0 else 0.0

    # Step 3: Performance Telemetry
    print("\n[STEP 3] Performance Telemetry:")
    print(f"         Execution Mode    : {'REAL HARDWARE RUNTIME' if is_real else 'SIMULATED / FALLBACK'}")
    print(f"         Inference Latency : {latency_ms:.2f} ms")
    print(f"         Throughput        : {fps:.1f} FPS")

    # Step 4: Classification Results
    print("\n[STEP 4] Top 5 Model Detections (Softmax Probabilities):")
    print("  " + "-" * 66)
    for rank, pred in enumerate(results, 1):
        bar = render_confidence_bar(pred['confidence'], width=22)
        print(f"  #{rank} [{pred['class_id']:03d}] {pred['label']:<26} [{bar}] {pred['confidence']*100:5.1f}%")
    print("  " + "-" * 66)
    print(f"[✓] STATUS: Inference Completed Successfully!\n")


def run_batch_evaluation(classifier: EdgeClassifier):
    print("\n" + "#" * 74)
    print("       RUNNING AUTOMATED BATCH EVALUATION OVER ALL TEST SAMPLES       ")
    print("#" * 74)

    summary = []
    for key in sorted(SAMPLE_INPUTS.keys()):
        title, path = SAMPLE_INPUTS[key]
        if os.path.exists(path):
            tensor = classifier.preprocess_image(path)
            results, lat, is_real = classifier.predict(tensor)
            top = results[0]
            summary.append({
                "input": title,
                "detected": top['label'],
                "conf": top['confidence'] * 100.0,
                "latency": lat,
                "fps": 1000.0 / lat if lat > 0 else 0.0,
                "is_real": is_real
            })

    print("\n" + "=" * 80)
    print(f"{'Input Target':<22} | {'Top Detection':<26} | {'Conf':<6} | {'Latency':<8} | {'Mode'}")
    print("=" * 80)
    for s in summary:
        mode_str = "REAL" if s['is_real'] else "SIM"
        print(f"{s['input']:<22} | {s['detected'][:26]:<26} | {s['conf']:5.1f}% | {s['latency']:5.2f} ms | {mode_str}")
    print("=" * 80 + "\n")


def main():
    parser = argparse.ArgumentParser(description="EdgeOS-ML Interactive Inference Demonstrator")
    parser.add_argument("image", nargs="?", default=None, help="Optional image file path to evaluate directly")
    parser.add_argument("--batch", action="store_true", help="Run batch evaluation over all sample inputs")
    parser.add_argument("--threads", type=int, default=4, help="Number of worker threads")
    parser.add_argument("--emulate", action="store_true", help="Force emulation mode")
    args = parser.parse_args()

    model_path = os.path.join(MODELS_DIR, "mobilenet.tflite")
    labels_path = os.path.join(MODELS_DIR, "labels.txt")

    classifier = EdgeClassifier(
        model_path=model_path,
        labels_path=labels_path,
        num_threads=args.threads,
        force_emulation=args.emulate
    )

    if args.image:
        evaluate_image(classifier, args.image)
        return

    if args.batch:
        run_batch_evaluation(classifier)
        return

    # Default: Run batch evaluation if run without arguments
    run_batch_evaluation(classifier)


if __name__ == "__main__":
    main()
