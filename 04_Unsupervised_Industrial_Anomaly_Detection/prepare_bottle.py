"""Fetch the original MVTec AD bottle PNGs from a pinned public mirror."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from time import sleep
from urllib.request import urlopen
import json

ROOT = Path(__file__).resolve().parent / "Dataset"
REVISION = "c75b39616f84db43677bcc8228caaafaf5096d7f"
REPO = "foersben/mvtec-ad"
TREE = f"https://huggingface.co/api/datasets/{REPO}/tree/{REVISION}/bottle?recursive=true&limit=1000"
BASE = f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/"
PNG = re.compile(r"bottle/(?:train/good|test/(?:good|broken_small|broken_large|contamination)|ground_truth/(?:broken_small|broken_large|contamination))/[0-9]{3}(?:_mask)?\.png")


def fetch(url):
    for attempt in range(4):
        try:
            with urlopen(url, timeout=60) as response:
                return response.read()
        except OSError:
            if attempt == 3:
                raise
            sleep(2 ** attempt)


def download(entry):
    rel = entry["path"]
    if not PNG.fullmatch(rel):
        raise ValueError(f"Unexpected image path {rel}")
    dest = ROOT / rel
    digest = entry["lfs"]["oid"]
    if dest.is_file() and sha256(dest.read_bytes()).hexdigest() == digest:
        return
    data = fetch(BASE + rel)
    if len(data) != entry["size"] or sha256(data).hexdigest() != digest:
        raise ValueError(f"File integrity check failed for {rel}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, delete=False, suffix=".part") as tmp:
        tmp.write(data)
    Path(tmp.name).replace(dest)


if __name__ == "__main__":
    tree = json.loads(fetch(TREE))
    files = [entry for entry in tree if entry["type"] == "file" and entry["path"].endswith(".png")]
    if len(files) != 355 or len({entry["path"] for entry in files}) != 355:
        raise ValueError("Expected 292 distinct photographs and 63 distinct masks")
    print(f"Verifying {len(files)} PNGs ({sum(e['size'] for e in files) / 2**20:.1f} MiB)", flush=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for index, _ in enumerate(pool.map(download, files), 1):
            if index % 50 == 0 or index == len(files):
                print(f"{index}/{len(files)} verified", flush=True)

