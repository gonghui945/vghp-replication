"""Restore the 300 historical source snapshots and verify their input hashes."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "91ec17573d3e0f42cc7d4a6d2883b941901c26e5"
BASE_URL = f"https://raw.githubusercontent.com/smartbugs/smartbugs-wild/{UPSTREAM}/contracts/"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def fetch(filename, local_sources):
    if local_sources is not None:
        return (local_sources / filename).read_bytes()
    for attempt in range(3):
        try:
            with urlopen(BASE_URL + filename, timeout=30) as response:
                return response.read()
        except URLError:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def reconstruct(item, local_sources):
    original = fetch(item["upstream"], local_sources)
    if sha256(original) != item["upstream_sha256"]:
        raise ValueError(f"Upstream source differs for {item['id']}")
    if item["text_normalization"]:
        text = original.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        lines = text.splitlines(keepends=True)
        for offset, new_lines in reversed(item["insertions"]):
            lines[offset:offset] = new_lines
        restored = "".join(lines).encode("utf-8")
    else:
        restored = original
    if sha256(restored) != item["input_sha256"]:
        raise ValueError(f"Reconstructed source differs for {item['id']}")
    return restored


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, help="Local contracts directory from the pinned upstream revision")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "data/processed/input_overlays.json").read_text())
    if manifest["upstream_commit"] != UPSTREAM:
        raise ValueError("Unexpected upstream revision")
    items = manifest["inputs"]
    with ThreadPoolExecutor(max_workers=12) as pool:
        restored = list(pool.map(lambda item: reconstruct(item, args.sources), items))
    # Verify the entire input set before writing either copy.
    for item, contents in zip(items, restored):
        for relative_path in item["paths"]:
            path = ROOT / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
    print(f"Restored and verified {len(items)} benchmark inputs.")


if __name__ == "__main__":
    main()

