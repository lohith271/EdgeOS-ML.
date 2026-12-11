#!/usr/bin/env python3
"""Install the same pinned ARM64 Python packages for both guests."""
import argparse
import hashlib
from pathlib import Path
import tempfile
import urllib.request
import zipfile


def install(cache, destination):
    lock = Path(__file__).resolve().parents[1] / "package/edgeos-ml-wheels/wheels.txt"
    cache.mkdir(parents=True, exist_ok=True)
    destination.mkdir(parents=True, exist_ok=True)
    for line in lock.read_text().splitlines():
        digest, url = line.split()
        wheel = cache / url.rsplit("/", 1)[1]
        if not wheel.exists():
            with urllib.request.urlopen(url, timeout=90) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Unexpected download checksum for {wheel.name}")
            with tempfile.NamedTemporaryFile(dir=cache, delete=False) as download:
                download.write(data)
            Path(download.name).replace(wheel)
        if hashlib.sha256(wheel.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected cached checksum for {wheel}")
        with zipfile.ZipFile(wheel) as archive:
            archive.extractall(destination)
        print(f"Verified {wheel.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    install(args.cache, args.destination)
