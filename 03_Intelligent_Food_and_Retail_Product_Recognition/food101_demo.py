"""Run with python food101_demo.py, then open the printed address."""
from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
import json

from PIL import Image, UnidentifiedImageError
from food101_inference import load_classifier, predict


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, mime, data):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != "/":
            return self.send_error(404)
        self.reply(200, "text/html; charset=utf-8", self.server.page)

    def do_POST(self):
        if self.path != "/predict":
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 12 * 1024**2:
                return self.send_error(413, "Choose a photo under 12 MiB.")
            with Image.open(BytesIO(self.rfile.read(length))) as image:
                if image.width * image.height > 32_000_000:
                    return self.send_error(413, "Choose a photo under 32 megapixels.")
                results = predict(image, *self.server.classifier)
        except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
            return self.send_error(400, "Choose a readable JPEG, PNG or WebP image.")
        self.reply(200, "application/json", json.dumps(results).encode())


def main():
    parser = ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=7860, type=int)
    args = parser.parse_args()
    with ThreadingHTTPServer((args.host, args.port), Handler) as server:
        server.page = Path(__file__).with_name("food101_demo.html").read_bytes()
        server.classifier = load_classifier()
        print(f"Food recognition demo at http://{args.host}:{server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()

