"""Serve the Session 08 inspection demo on loopback with the locked benchmark models."""
from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from time import perf_counter
from urllib.parse import parse_qs, urlsplit
import json

from matplotlib import colormaps
import numpy as np
from PIL import Image, ImageOps
import torch

from benchmark_tools import SIDE, load_conv, score
from patch_detector import ResNet18Patches

PROJECT = Path(__file__).resolve().parent
WEB = PROJECT / "inspection_web"
BENCHMARK = PROJECT / "Artifacts/session07_locked_benchmark"
MAX_UPLOAD = 12 * 1024**2
MAX_PIXELS = 24_000_000
METHODS = ("conv", "patch")


def decode(data):
    with Image.open(BytesIO(data)) as source:
        if source.format not in {"PNG", "JPEG", "WEBP"}:
            raise ValueError("Choose a PNG, JPEG, or WebP image.")
        if source.width * source.height > MAX_PIXELS:
            raise ValueError("Choose an image of 24 megapixels or less.")
        return ImageOps.exif_transpose(source).convert("RGB")


def png_url(array):
    buffer = BytesIO()
    Image.fromarray(array).save(buffer, format="PNG")
    return "data:image/png;base64," + b64encode(buffer.getvalue()).decode("ascii")


class InspectionLab:
    def __init__(self):
        protocol_path = BENCHMARK / "locked_protocol.json"
        protocol_bytes = protocol_path.read_bytes()
        results = json.loads((BENCHMARK / "metrics.json").read_text(encoding="utf-8"))
        if sha256(protocol_bytes).hexdigest() != results["protocol_sha256"]:
            raise ValueError("The benchmark protocol checksum does not match its saved metrics.")
        self.protocol = json.loads(protocol_bytes)
        if (self.protocol["input_side"] != SIDE
                or self.protocol["patch_weights"] != ResNet18Patches.weights.name
                or self.protocol["review_if"] != "score > threshold"):
            raise ValueError("The locked protocol differs from the demo scoring configuration.")

        torch.set_num_threads(4)
        self.extractor = ResNet18Patches()
        self.models = {}
        for category, artifacts in self.protocol["detectors"].items():
            paths = {}
            for method in METHODS:
                entry = artifacts[method]
                path = PROJECT / entry["path"]
                if sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
                    raise ValueError(f"Checkpoint checksum failed for {category} {method}.")
                paths[method] = path
            bank = torch.load(paths["patch"], weights_only=True, map_location="cpu")
            self.models[category] = {"conv": load_conv(paths["conv"]), "patch": bank["bank"]}
        self.samples = json.loads((WEB / "samples.json").read_text(encoding="utf-8"))

    @torch.inference_mode()
    def evaluate(self, image, category):
        pixels = np.array(image.convert("RGB").resize((SIDE, SIDE), Image.Resampling.BILINEAR))
        tensor = torch.from_numpy(pixels).permute(2, 0, 1).contiguous().float().div_(255)[None]
        findings = {}
        for method, model in self.models[category].items():
            start = perf_counter()
            values, maps = score(method, model, tensor, self.extractor)
            elapsed = (perf_counter() - start) * 1000
            value = values.item()
            threshold = self.protocol["thresholds"][category][method]
            findings[method] = dict(score=value, threshold=threshold, map=maps[0].numpy(),
                                    decision="Review" if value > threshold else "Pass", elapsed_ms=elapsed)
        reconstruction = self.models[category]["conv"](tensor)[0].permute(1, 2, 0)
        return pixels, findings, reconstruction.mul(255).round().byte().numpy()

    def inspect(self, image, category):
        pixels, findings, reconstruction = self.evaluate(image, category)
        for finding in findings.values():
            # Fixed scale per category and detector. It affects rendering only.
            finding["scale_max"] = 2 * finding["threshold"]
            intensity = np.clip(finding.pop("map") / finding["scale_max"], 0, 1)
            heatmap = colormaps["inferno"](intensity, bytes=True)[..., :3]
            alpha = (0.82 * intensity)[..., None]
            overlay = np.rint((1 - alpha) * pixels + alpha * heatmap).astype(np.uint8)
            finding.update(heatmap=png_url(heatmap), overlay=png_url(overlay))
        return dict(category=category, original=png_url(pixels), results=findings,
                    reconstruction=png_url(reconstruction))


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, content_type="application/json; charset=utf-8"):
        if isinstance(data, dict):
            data = json.dumps(data, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def valid_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, {"error": "Use the printed local address."})
        path = urlsplit(self.path).path
        assets = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/style.css": ("style.css", "text/css; charset=utf-8"),
                  "/app.js": ("app.js", "text/javascript; charset=utf-8")}
        if path in assets:
            name, content_type = assets[path]
            return self.reply(200, (WEB / name).read_bytes(), content_type)
        if path == "/api/samples":
            return self.reply(200, {"samples": self.server.lab.samples})
        if path.startswith("/samples/"):
            sample = self.server.samples_by_id.get(path.removeprefix("/samples/"))
            if sample:
                return self.reply(200, (WEB / "samples" / (sample["id"] + ".png")).read_bytes(), "image/png")
        return self.reply(404, {"error": "This resource is unavailable."})

    def do_POST(self):
        if not self.valid_host():
            return self.reply(403, {"error": "Use the printed local address."})
        if self.headers.get("Origin") not in {None, f"http://{self.headers.get('Host')}"}:
            return self.reply(403, {"error": "Open the inspection demo before uploading."})
        url = urlsplit(self.path)
        if url.path != "/api/inspect":
            return self.reply(404, {"error": "This resource is unavailable."})
        category = parse_qs(url.query).get("category", [""])[0]
        if category not in self.server.lab.models:
            return self.reply(400, {"error": "Select bottle, carpet, or screw."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.reply(400, {"error": "The image length is invalid."})
        if not 0 < length <= MAX_UPLOAD:
            return self.reply(413, {"error": "Choose a nonempty image up to 12 MiB."})
        self.connection.settimeout(15)
        try:
            encoded = self.rfile.read(length)
            if len(encoded) != length:
                raise ValueError("The upload ended early. Try selecting the image again.")
            image = decode(encoded)
        except ValueError as error:
            return self.reply(400, {"error": str(error)})
        except (OSError, Image.DecompressionBombError):
            return self.reply(400, {"error": "Choose a readable PNG, JPEG, or WebP image."})
        return self.reply(200, self.server.lab.inspect(image, category))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()
    lab = InspectionLab()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.lab = lab
        server.samples_by_id = {sample["id"]: sample for sample in lab.samples}
        print(f"Inspection Lab at http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()

