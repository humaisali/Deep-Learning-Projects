"""Fetch the carpet and screw categories from the original pinned MVTec AD mirror."""
from concurrent.futures import ThreadPoolExecutor
from http.client import IncompleteRead
from pathlib import Path, PurePosixPath
import argparse
import json
import re

from prepare_bottle import BASE, REPO, REVISION, ROOT, fetch
from hashlib import sha256
from tempfile import NamedTemporaryFile
from time import sleep

COUNTS = {"carpet": (280, 28, 89), "screw": (320, 41, 119)}
IMAGE_PATH = re.compile(r"(carpet|screw)/(train/good|test/[a-z_]+|ground_truth/[a-z_]+)/[0-9]+(?:_mask)?\.png")


def fetch_image(url):
    for attempt in range(4):
        try:
            return fetch(url)
        except IncompleteRead:
            if attempt == 3:
                raise
            sleep(2 ** attempt)


def download(entry):
    path = entry["path"]
    if not IMAGE_PATH.fullmatch(path):
        raise ValueError(f"Unexpected image path: {path}")
    target = ROOT / path
    expected = entry["lfs"]["oid"]
    if target.is_file() and sha256(target.read_bytes()).hexdigest() == expected:
        return
    data = fetch_image(BASE + path)
    if len(data) != entry["size"] or sha256(data).hexdigest() != expected:
        raise ValueError(f"PNG checksum failed: {path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, suffix=".part", delete=False) as temp:
        temp.write(data)
    try:
        Path(temp.name).replace(target)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def prepare(category, part):
    url = f"https://huggingface.co/api/datasets/{REPO}/tree/{REVISION}/{category}?recursive=true&limit=1000"
    files = [entry for entry in json.loads(fetch(url))
             if entry["type"] == "file" and entry["path"].endswith(".png")]
    train, good, defect = COUNTS[category]
    if len(files) != train + good + 2 * defect:
        raise ValueError(f"Unexpected PNG count for {category}: {len(files)}")
    if part == "train":
        files = [e for e in files if PurePosixPath(e["path"]).parts[1] == "train"]
    elif part == "test":
        files = [e for e in files if PurePosixPath(e["path"]).parts[1] != "train"]
    print(f"{category}: verifying {len(files)} PNGs ({sum(e['size'] for e in files) / 2**20:.1f} MiB)", flush=True)
    with ThreadPoolExecutor(max_workers=12) as pool:
        for index, _ in enumerate(pool.map(download, files), 1):
            if index % 100 == 0 or index == len(files):
                print(f"{category}: {index}/{len(files)}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("category", choices=COUNTS)
    parser.add_argument("--part", choices=("train","test","all"), default="all")
    args = parser.parse_args()
    prepare(args.category, args.part)

