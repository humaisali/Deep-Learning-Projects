"""Freeze the Session 07 All Beauty sample before running model inference."""

from collections import Counter
import csv
from dataclasses import dataclass
import gzip
import hashlib
import io
import json
from pathlib import Path
import random

from imdb_text import tokenize


AMAZON_URL = "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/review_categories/All_Beauty.jsonl.gz"
AMAZON_PATH = Path("Dataset/All_Beauty.jsonl.gz")
AMAZON_MIRROR = "https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/resolve/2b6d039ed471f2ba5fd2acb718bf33b0a7e5598e/raw/review_categories/All_Beauty.jsonl?download=true"
AMAZON_MIRROR_PATH = Path("Dataset/All_Beauty.jsonl")
AMAZON_MIRROR_SHA256 = "36ca7c48440a8247b2dca0174d095238422b506a8a80c114dca722b7715f1c94"
SELECTION_PATH = Path("Artifacts/session06_gru/selection.json")
OUTPUT = Path("Artifacts/session07_locked_benchmark")
SAMPLE_PATH = OUTPUT / "amazon_sample_manifest.csv"
LOCK_PATH = OUTPUT / "benchmark_lock.json"


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def selection_sha256():
    """Ignore Git checkout line-ending conversion for the JSON record."""
    return hashlib.sha256(SELECTION_PATH.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def token_fingerprint(tokens):
    return hashlib.sha256(" ".join(tokens).encode("utf-8")).hexdigest()


def source_rows(path):
    """Yield one-based physical JSONL row numbers and review records."""
    open_text = gzip.open if path.suffix == ".gz" else open
    with open_text(path, "rt", encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            yield number, json.loads(line)


@dataclass
class ReviewGroup:
    source_row: int
    rating: int
    label: str
    length: int
    rows: int = 1
    conflicting: bool = False


def freeze_sample():
    recipe = json.loads(SELECTION_PATH.read_text(encoding="utf-8"))
    amazon = recipe["amazon"]
    imdb_manifest = Path(recipe["imdb"]["manifest"])
    if file_sha256(imdb_manifest) != recipe["split_manifest_sha256"]:
        raise ValueError("The IMDb manifest differs from the Session 06 selection.")
    with imdb_manifest.open(newline="", encoding="utf-8") as stream:
        imdb_fingerprints = {row["text_group"] for row in csv.DictReader(stream)}
    existing = json.loads(LOCK_PATH.read_text(encoding="utf-8")) if LOCK_PATH.exists() else None
    source_path = AMAZON_PATH if AMAZON_PATH.is_file() else AMAZON_MIRROR_PATH
    if existing:
        source_path = Path(existing["amazon_source"]["path"])
    if not source_path.is_file():
        raise FileNotFoundError(f"Place the Amazon source at {source_path}. See README.md.")
    source_sha = file_sha256(source_path)
    if existing and existing["amazon_source"]["sha256"] != source_sha:
        raise ValueError("The Amazon source differs from the existing benchmark lock.")
    if source_path == AMAZON_MIRROR_PATH and source_sha != AMAZON_MIRROR_SHA256:
        raise ValueError("The author-hosted Amazon file failed its published checksum.")
    source_url = AMAZON_URL if source_path == AMAZON_PATH else AMAZON_MIRROR

    label_by_rating = {
        **dict.fromkeys(amazon["negative_ratings"], recipe["decision"]["negative_label"]),
        **dict.fromkeys(amazon["positive_ratings"], recipe["decision"]["positive_label"]),
    }
    audit = Counter({key: 0 for key in (
        "source_rows", "excluded_three_star", "excluded_other_rating", "excluded_missing_text",
        "excluded_empty_normalized", "excluded_imdb_overlap", "excluded_conflicting_label_rows",
        "excluded_duplicate_same_label_rows", "eligible_unique_rows",
    )})
    groups = {}
    for number, row in source_rows(source_path):
        audit["source_rows"] += 1
        rating = row.get(amazon["label_field"])
        if rating in amazon["exclude_ratings"]:
            audit["excluded_three_star"] += 1
            continue
        if rating not in label_by_rating:
            audit["excluded_other_rating"] += 1
            continue
        body = row.get(amazon["text_field"])
        if not isinstance(body, str):
            audit["excluded_missing_text"] += 1
            continue
        tokens = tokenize(body)
        if not tokens:
            audit["excluded_empty_normalized"] += 1
            continue
        fingerprint = token_fingerprint(tokens)
        if fingerprint in imdb_fingerprints:
            audit["excluded_imdb_overlap"] += 1
            continue
        label = label_by_rating[rating]
        if fingerprint in groups:
            group = groups[fingerprint]
            group.rows += 1
            group.conflicting |= group.label != label
        else:
            groups[fingerprint] = ReviewGroup(number, int(rating), label, len(tokens))

    eligible = []
    for fingerprint, group in groups.items():
        if group.conflicting:
            audit["excluded_conflicting_label_rows"] += group.rows
        else:
            audit["excluded_duplicate_same_label_rows"] += group.rows - 1
            eligible.append((group.source_row, group.rating, group.label, group.length, fingerprint))
    eligible.sort()
    audit["eligible_unique_rows"] = len(eligible)
    if sum(count for name, count in audit.items() if name != "source_rows") != audit["source_rows"]:
        raise ValueError("The exclusion audit does not account for all source rows.")
    if not eligible:
        raise ValueError("The Amazon source has no eligible reviews.")
    sample = random.Random(amazon["sample_seed"]).sample(eligible, min(len(eligible), amazon["sample_limit"]))
    sample_file = io.StringIO(newline="")
    writer = csv.writer(sample_file, lineterminator="\n")
    writer.writerow(["review_id", "source_row", "rating", "label", "full_token_count", "text_group"])
    for row in sample:
        writer.writerow([f'{amazon["category"]}:{row[0]}', *row])
    sample_bytes = sample_file.getvalue().encode("utf-8")
    lock = {
        "selection_path": SELECTION_PATH.as_posix(),
        "selection_sha256_lf": selection_sha256(),
        "imdb_manifest_sha256": recipe["split_manifest_sha256"],
        "amazon_source": {"url": source_url, "path": source_path.as_posix(), "sha256": source_sha},
        "amazon_sample": {
            "manifest": SAMPLE_PATH.as_posix(),
            "sha256": hashlib.sha256(sample_bytes).hexdigest(),
            "size": len(sample),
            "seed": amazon["sample_seed"],
            "label_counts": dict(sorted(Counter(row[2] for row in sample).items())),
            "audit": dict(audit),
        },
    }
    lock_bytes = (json.dumps(lock, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    files = [(SAMPLE_PATH, sample_bytes), (LOCK_PATH, lock_bytes)]
    for path, data in files:
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"{path} differs from the regenerated sample or lock.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for path, data in files:
        if not path.exists():
            path.write_bytes(data)
    print(f"Frozen {len(sample):,} reviews from {audit['source_rows']:,} source rows.")
    print(lock["amazon_sample"]["label_counts"])
    print(f"Verified {LOCK_PATH} and {SAMPLE_PATH}.")


if __name__ == "__main__":
    freeze_sample()
