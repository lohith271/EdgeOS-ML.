#!/usr/bin/env python3
"""Run the repository's MobileNetV2 classifier with a real interpreter."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import statistics
import time


def emit(kind, data):
    print(f"EDGEOS_{kind} {json.dumps(data, sort_keys=True, allow_nan=False)}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("samples", "benchmark"))
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--service-log")
    args = parser.parse_args()
    if args.runs < 1 or args.warmup < 0 or args.threads < 1:
        parser.error("runs and threads must be positive, and warmup must be non-negative")
    if args.service_log:
        with open(args.service_log, "w", encoding="utf-8") as log:
            os.dup2(log.fileno(), 1)
            os.dup2(log.fileno(), 2)

    from inference import EdgeClassifier, STATUS_REAL_INFERENCE

    root = Path(__file__).resolve().parent
    model = root / "models/mobilenet.tflite"
    labels = root / "models/labels.txt"
    names = (root / "samples.txt").read_text().splitlines()
    images = [root / "test_images" / name for name in names]
    if len(images) != 6:
        raise RuntimeError(f"Expected six demo images, found {len(images)}")
    started = time.perf_counter()
    classifier = EdgeClassifier(str(model), str(labels), num_threads=args.threads)
    load_ms = (time.perf_counter() - started) * 1000
    if classifier.init_status != STATUS_REAL_INFERENCE or classifier.backend != "tflite_runtime":
        raise RuntimeError(f"ARM64 TensorFlow Lite initialization failed: {classifier.init_status}")

    emit("MODEL", {
        "backend": classifier.backend, "load_ms": load_ms, "threads": args.threads,
        "sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
        "input": str(classifier.input_details[0]["dtype"].__name__),
        "output": str(classifier.output_details[0]["dtype"].__name__),
        "uid": os.getuid(),
    })

    def predict(tensor):
        result = classifier.predict_detailed(tensor, top_k=3)
        if result["status"] != STATUS_REAL_INFERENCE or not result["top_predictions"]:
            raise RuntimeError(f"Real inference failed: {result}")
        return result

    if args.mode == "samples":
        for image in images:
            result = predict(classifier.preprocess_image(str(image)))
            emit("PREDICTION", {"image": image.name, **result})
        print("EDGEOS_SAMPLE_BATCH_OK", flush=True)
        return

    tensors = [classifier.preprocess_image(str(image)) for image in images]
    for i in range(args.warmup):
        predict(tensors[i % len(tensors)])
    durations = [predict(tensors[i % len(tensors)])["latency_ms"] for i in range(args.runs)]
    emit("BENCHMARK", {
        "model_load_ms": load_ms,
        "mean_ms": statistics.mean(durations),
        "median_ms": statistics.median(durations),
        "p95_ms": sorted(durations)[math.ceil(0.95 * len(durations)) - 1],
        "inference_fps": len(durations) * 1000 / sum(durations),
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "warmup": args.warmup, "runs": args.runs, "threads": args.threads,
        "latencies_ms": durations,
    })


if __name__ == "__main__":
    main()
