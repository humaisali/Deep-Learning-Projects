"""Run the frozen Project 05 customer feedback demo on loopback."""

from argparse import ArgumentParser
import csv
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
from urllib.parse import urlsplit

import joblib
import torch

from imdb_text import UNK_ID, encode, tokenize
from prepare_amazon_sample import file_sha256
from sentiment_rnn import ReviewGRU, pad_reviews


PROJECT = Path(__file__).resolve().parent
WEB = PROJECT / "feedback_web"
ARTIFACTS = PROJECT / "Artifacts"
MAX_BODY = 2 * 1024 * 1024
MAX_ROWS = 1000
MODEL_KEYS = ("tfidf", "gru")
REVIEW_COLUMNS = {"review_text", "review", "text"}
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/example_reviews.csv": ("example_reviews.csv", "text/csv; charset=utf-8"),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class FeedbackModels:
    """Load benchmark-verified models and score raw review bodies."""

    def __init__(self):
        selection_path = ARTIFACTS / "session06_gru/selection.json"
        benchmark = ARTIFACTS / "session07_locked_benchmark"
        lock = read_json(benchmark / "benchmark_lock.json")
        metrics = read_json(benchmark / "metrics.json")
        selection_bytes = selection_path.read_bytes().replace(b"\r\n", b"\n")
        selection = json.loads(selection_bytes)
        if (hashlib.sha256(selection_bytes).hexdigest() != lock["selection_sha256_lf"]
                or file_sha256(benchmark / "benchmark_lock.json") != metrics["benchmark_lock_sha256"]):
            raise ValueError("The model selection or benchmark lock differs from the benchmark results.")

        decision = selection["decision"]
        self.cap = decision["max_tokens"]
        self.threshold = decision["negative_threshold_inclusive"]
        if (self.cap, self.threshold, decision["window"], selection["selected_recurrent_model"]) != (
            256, 0.5, "keep first tokens", "gru"
        ):
            raise ValueError("The frozen decision rule differs from the demo configuration.")

        tokenizer_path = ARTIFACTS / "session01_imdb_audit/tokenizer.json"
        vocab_path = ARTIFACTS / "session01_imdb_audit/vocabulary.json"
        for path, expected in [
            (tokenizer_path, selection["tokenizer_config_sha256"]),
            (vocab_path, selection["vocabulary_sha256"]),
        ]:
            if file_sha256(path) != expected:
                raise ValueError(f"Frozen preprocessing checksum failed for {path.name}.")
        self.vocabulary = read_json(vocab_path)

        paths = {}
        for name in MODEL_KEYS:
            entry = selection["models"][name]
            path = PROJECT / entry["path"]
            if file_sha256(path) != entry["sha256"]:
                raise ValueError(f"Frozen model checksum failed for {name}.")
            paths[name] = path

        torch.set_num_threads(2)
        self.tfidf = joblib.load(paths["tfidf"])
        if self.tfidf.classes_.tolist() != [0, 1]:
            raise ValueError("The TF–IDF class order differs from the benchmark.")
        checkpoint = torch.load(paths["gru"], map_location="cpu", weights_only=True)
        if (checkpoint["epoch"] != selection["models"]["gru"]["epoch"]
                or checkpoint["model_config"] != selection["models"]["gru"]["model_config"]
                or checkpoint["max_tokens"] != self.cap
                or checkpoint["negative_threshold"] != self.threshold):
            raise ValueError("The GRU checkpoint metadata differs from the benchmark.")
        self.gru = ReviewGRU(**checkpoint["model_config"])
        self.gru.load_state_dict(checkpoint["state_dict"])
        self.gru.eval()

    @torch.inference_mode()
    def score_reviews(self, texts):
        """Return one result per body, with None for a tokenless body."""
        results = [None] * len(texts)
        active = []
        for index, body in enumerate(texts):
            tokens = tokenize(body)
            if tokens:
                ids = torch.tensor(encode(tokens, self.vocabulary, self.cap), dtype=torch.long)
                active.append((index, ids, len(tokens)))
        if not active:
            return results

        tfidf_scores = self.tfidf.predict_proba([texts[index] for index, _, _ in active])[:, 0]
        gru_scores = []
        for start in range(0, len(active), 32):
            sequences = [ids for _, ids, _ in active[start:start + 32]]
            gru_scores.extend(torch.sigmoid(-self.gru(*pad_reviews(sequences))).tolist())

        for (index, ids, length), tfidf, gru in zip(active, tfidf_scores, gru_scores):
            results[index] = {
                "token_count": length,
                "retained_tokens": len(ids),
                "truncated": length > self.cap,
                "gru_unknown_tokens": int(ids.eq(UNK_ID).sum()),
                "models": {
                    key: {"score": float(score), "label": "negative" if score >= self.threshold else "positive"}
                    for key, score in zip(MODEL_KEYS, (tfidf, gru))
                },
            }
        return results

    def score_csv(self, data):
        """Score the CSV review column and rank flags by each frozen model."""
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        header = next(reader, [])
        columns = [index for index, value in enumerate(header) if value.strip().casefold() in REVIEW_COLUMNS]
        if len(columns) != 1:
            raise ValueError("Use one review_text column. Headers review and text also work.")
        rows = []
        for number, record in enumerate(reader, start=2):
            if number > MAX_ROWS + 1:
                raise ValueError(f"Upload a CSV with at most {MAX_ROWS:,} data rows.")
            if record and len(record) != len(header):
                raise ValueError(f"CSV row {number} has a different number of fields than the header.")
            rows.append((number, record[columns[0]].strip() if record else ""))
        reviews = [
            {"row": number, "excerpt": body[:240], "excerpt_cut": len(body) > 240, **result}
            for (number, body), result in zip(rows, self.score_reviews([body for _, body in rows]))
            if result is not None
        ]
        if not reviews:
            raise ValueError("The review column has no text to score.")
        queues = {}
        for key in MODEL_KEYS:
            flagged = [row for row in reviews if row["models"][key]["label"] == "negative"]
            flagged.sort(key=lambda row: (-row["models"][key]["score"], row["row"]))
            queues[key] = [row["row"] for row in flagged]
        return {
            "reviews": reviews, "queues": queues, "skipped": len(rows) - len(reviews),
            "disagreements": sum(
                row["models"]["tfidf"]["label"] != row["models"]["gru"]["label"] for row in reviews
            ),
        }


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload, content_type="application/json; charset=utf-8"):
        if isinstance(payload, dict):
            payload = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def valid_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, {"error": "Use the printed local address."})
        path = urlsplit(self.path).path
        if path in ASSETS:
            filename, content_type = ASSETS[path]
            return self.reply(200, (WEB / filename).read_bytes(), content_type)
        if path == "/api/info":
            return self.reply(200, {
                "window": self.server.models.cap, "negative_threshold": self.server.models.threshold,
                "max_upload_bytes": MAX_BODY, "max_csv_rows": MAX_ROWS,
            })
        return self.reply(404, {"error": "This resource is unavailable."})

    def do_POST(self):
        host = self.headers.get("Host")
        if not self.valid_host() or self.headers.get("Origin") not in {None, f"http://{host}"}:
            return self.reply(403, {"error": "Open the feedback demo at the printed local address."})
        path = urlsplit(self.path).path
        if path not in {"/api/review", "/api/batch"}:
            return self.reply(404, {"error": "This resource is unavailable."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                return self.reply(413, {"error": "Send a nonempty review or CSV up to 2 MiB."})
            self.connection.settimeout(15)
            data = self.rfile.read(length)
            if len(data) != length:
                raise ValueError("The upload ended early. Try again.")
            if path == "/api/batch":
                result = self.server.models.score_csv(data)
            else:
                payload = json.loads(data.decode("utf-8"))
                if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
                    raise ValueError("Enter a review to score.")
                result, = self.server.models.score_reviews([payload["text"]])
                if result is None:
                    raise ValueError("Enter a review with text to score.")
        except UnicodeError:
            return self.reply(400, {"error": "Use UTF-8 text or a UTF-8 CSV file."})
        except csv.Error:
            return self.reply(400, {"error": "The CSV could not be read. Check its quotes and review column."})
        except (TimeoutError, OSError):
            return self.reply(400, {"error": "The upload could not be read. Try again."})
        except ValueError as error:
            return self.reply(400, {"error": str(error)})
        return self.reply(200, result)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7861)
    args = parser.parse_args()
    csv.field_size_limit(MAX_BODY)
    models = FeedbackModels()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.models = models
        print(f"Review Desk at http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
