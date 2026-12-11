"""Parse and validate measured guest results."""
import base64
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
IMAGE_NAMES = set((ROOT / "board/qemu-edge-ml/samples.txt").read_text().splitlines())


def records(console, name):
    return [json.loads(item) for item in re.findall(rf"^EDGEOS_{name} ({{.*}})\s*$", console, re.M)]


def exactly_one(console, name):
    items = records(console, name)
    if len(items) != 1:
        raise ValueError(f"Expected exactly one {name} record, received {len(items)}")
    return items[0]


def model_record(console):
    model = exactly_one(console, "MODEL")
    digest = hashlib.sha256((ROOT / "models/mobilenet.tflite").read_bytes()).hexdigest()
    if model["backend"] != "tflite_runtime" or model["sha256"] != digest:
        raise ValueError("Guest interpreter or model digest differs from the experiment")
    if model["input"] != "uint8" or model["output"] != "uint8":
        raise ValueError("Guest tensor dtypes differ from the MobileNetV2 model")
    return model


def sample_results(console):
    model = model_record(console)
    predictions = records(console, "PREDICTION")
    if len(predictions) != 6 or {result["image"] for result in predictions} != IMAGE_NAMES:
        raise ValueError("The real inference batch must classify all six JPEGs")
    for result in predictions:
        if not result["is_real_inference"] or result["status"] != "REAL_INFERENCE":
            raise ValueError(f"Inference failed for {result['image']}")
        if not (0 <= result["confidence"] <= 1 and result["latency_ms"] > 0):
            raise ValueError(f"Invalid prediction telemetry for {result['image']}")
    return model, predictions


def benchmark_results(console):
    model_record(console)
    result = exactly_one(console, "BENCHMARK")
    latencies = result["latencies_ms"]
    if len(latencies) != result["runs"] or not all(latency > 0 for latency in latencies):
        raise ValueError("Benchmark latency samples are missing or invalid")
    if any(result[key] <= 0 for key in ("model_load_ms", "peak_rss_kib", "inference_fps")):
        raise ValueError("Missing benchmark timing or process peak RSS")
    if not math.isclose(result["inference_fps"], len(latencies) * 1000 / sum(latencies)):
        raise ValueError("Reported FPS does not match the timing samples")
    if result["p95_ms"] != sorted(latencies)[math.ceil(0.95 * len(latencies)) - 1]:
        raise ValueError("Reported p95 does not match the nearest-rank samples")
    return result


def dtb_from_console(console, artifact):
    match = re.search(r"^EDGEOS_DTB_BEGIN\r?\n([A-Za-z0-9+/=\r\n]+)^EDGEOS_DTB_END", console, re.M)
    if not match:
        raise ValueError("Guest device tree was absent")
    tree = gzip.decompress(base64.b64decode(match.group(1)))
    magic, size = struct.unpack_from(">II", tree)
    if magic != 0xd00dfeed or size > len(tree):
        raise ValueError("Encoded guest device tree header is invalid")
    artifact.write_bytes(tree[:size])


def parse_system(console):
    return {
        key: int(value) for key, value in re.findall(r"^EDGEOS_SYSTEM (\w+) (\d+)\r?$", console, re.M)
    }
