"""Shared preprocessing and ONNX inference for the Food-101 demo."""
from pathlib import Path
import json

import numpy as np
import onnxruntime as ort
from PIL import Image

PROJECT = Path(__file__).resolve().parent
BUNDLE = PROJECT / "Artifacts/session07_deployment"
PREPROCESS = "RGB, bilinear shortest edge 256, center crop 224, ImageNet mean/std, NCHW FP32"


def prepare(image):
    image = image.convert("RGB")
    width, height = image.size
    size = (256, int(256 * height / width)) if width <= height else (int(256 * width / height), 256)
    image = image.resize(size, Image.Resampling.BILINEAR)
    left, top = (round((n - 224) / 2) for n in size)
    image = image.crop((left, top, left + 224, top + 224))
    values = np.asarray(image, dtype=np.float32) / 255
    values -= np.array([0.485, 0.456, 0.406], dtype=np.float32)
    values /= np.array([0.229, 0.224, 0.225], dtype=np.float32)
    return np.ascontiguousarray(values.transpose(2, 0, 1))


def load_classifier(bundle=BUNDLE):
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    session = ort.InferenceSession(str(bundle / "food101.onnx"), options, providers=["CPUExecutionProvider"])
    classes = json.loads((bundle / "classes.json").read_text(encoding="utf-8"))
    if len(classes) != 101 or session.get_outputs()[0].shape[-1] != len(classes):
        raise ValueError("Expected one output per Food-101 class")
    return session, classes


def predict(image, session, classes):
    logits = session.run(["logits"], {"image": prepare(image)[None]})[0][0]
    probs = np.exp(logits - logits.max())
    probs /= probs.sum()
    return [{"dish": classes[i].replace("_", " "), "score": float(probs[i])}
            for i in np.argsort(-probs, kind="stable")[:5]]

