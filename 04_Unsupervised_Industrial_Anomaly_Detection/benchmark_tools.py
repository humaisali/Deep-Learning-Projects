"""Data, fitting, and scoring routines for the locked MVTec AD benchmark."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import random

import numpy as np
from PIL import Image
import torch
from torch.nn import functional as F

from conv_autoencoder import ConvAutoencoder
from patch_detector import patch_distance_maps

ROOT = Path("Dataset")
SIDE = 128


def read_image(path, size=SIDE):
    with Image.open(path) as photo:
        rgb = photo.convert("RGB")
    digest = sha256(f"{rgb.width}x{rgb.height}:RGB:".encode() + rgb.tobytes()).hexdigest()
    pixels = np.array(rgb.resize((size, size), Image.Resampling.BILINEAR))
    tensor = torch.from_numpy(pixels).permute(2, 0, 1).contiguous().float().div_(255)
    return tensor, digest, rgb.size


def split_good(category, seed, count):
    paths = sorted((ROOT / category / "train/good").glob("*.png"))
    if len(paths) != count:
        raise ValueError(f"{category}: expected {count} training photos, found {len(paths)}")
    groups = defaultdict(list)
    for path in paths:
        image, digest, _ = read_image(path)
        groups[digest].append((path.relative_to(ROOT / category).as_posix(), digest, image))
    keys = sorted(groups)
    random.Random(seed).shuffle(keys)
    fit_limit = round(.70 * count)
    val_limit = fit_limit + round(.15 * count)
    records = []
    for key in keys:
        index = len(records)
        split = "fit" if index < fit_limit else "validation" if index < val_limit else "calibration"
        records.extend((*entry, split) for entry in groups[key])
    records.sort(key=lambda record: record[0])
    rows = [dict(path=path, rgb_sha256=digest, split=split) for path, digest, _, split in records]
    batches = {split: torch.stack([x for _, _, x, assigned in records if assigned == split])
               for split in ("fit", "validation", "calibration")}
    return rows, batches


def load_conv(path):
    state = torch.load(path, weights_only=True, map_location="cpu")
    model = ConvAutoencoder(torch.zeros(3, SIDE, SIDE), state["code_channels"])
    model.load_state_dict(state["state_dict"])
    return model.eval()


def train_conv(fit, validation, seed, batch_size, epochs, lr):
    torch.manual_seed(seed)
    model = ConvAutoencoder(fit.mean(0))
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    shuffle = torch.Generator().manual_seed(seed)

    @torch.inference_mode()
    def mse(images):
        model.eval()
        return sum((model(x) - x).square().sum().item() for x in images.split(batch_size)) / images.numel()

    history = [dict(epoch=0, fit_mse=mse(fit), validation_mse=mse(validation))]
    best = dict(epoch=0, validation_mse=history[0]["validation_mse"], state_dict=deepcopy(model.state_dict()))
    for epoch in range(1, epochs + 1):
        model.train()
        for idx in torch.randperm(len(fit), generator=shuffle).split(batch_size):
            batch = fit[idx]
            optimizer.zero_grad(set_to_none=True)
            F.mse_loss(model(batch), batch).backward()
            optimizer.step()
        val_loss = mse(validation)
        history.append(dict(epoch=epoch, fit_mse=mse(fit), validation_mse=val_loss))
        if val_loss < best["validation_mse"]:
            best = dict(epoch=epoch, validation_mse=val_loss, state_dict=deepcopy(model.state_dict()))
    model.load_state_dict(best["state_dict"])
    return model.eval(), dict(best, code_channels=4, side=SIDE, history=history)


@torch.inference_mode()
def make_bank(extractor, images, seed, budget, batch_size):
    vectors = torch.cat([extractor(x).flatten(0, 2) for x in images.split(batch_size)])
    indices = torch.randperm(len(vectors), generator=torch.Generator().manual_seed(seed))[:budget]
    return vectors[indices], indices


def upper_mean(maps):
    pixels = maps.flatten(1)
    k = (pixels.shape[1] + 99) // 100
    return pixels.topk(k, dim=1).values.mean(1)


@torch.inference_mode()
def score(method, detector, images, extractor=None):
    if method == "patch":
        native = patch_distance_maps(extractor(images), detector)
        maps = F.interpolate(native[:, None], size=(SIDE, SIDE), mode="bilinear", align_corners=False)[:, 0]
        return upper_mean(native), maps
    if method == "dense":
        if images.shape[-2:] != (64, 64):
            raise ValueError("Dense inputs must be resized directly from the source to 64 × 64")
        reference = detector["mean_image"]
        code = F.linear((images-reference).flatten(1), detector["encoder.weight"], detector["encoder.bias"]).tanh()
        correction = F.linear(code, detector["decoder.weight"], detector["decoder.bias"]).reshape_as(images)
        predictions = (reference + correction).clamp(0, 1)
    else:
        predictions = detector(images)
    native = (images - predictions).abs().mean(1)
    maps = F.interpolate(native[:, None], size=(SIDE, SIDE), mode="bilinear", align_corners=False)[:, 0]
    return upper_mean(native), maps


def read_mask(path, image_size):
    with Image.open(path) as image:
        if image.size != image_size:
            raise ValueError(f"Image and mask dimensions differ: {path}")
        mask = np.array(image.convert("L"))
    values = set(np.unique(mask).tolist())
    if not values <= {0, 1, 255} or mask.max() == 0:
        raise ValueError(f"Expected a nonempty binary defect mask: {path}")
    # Mark a cell positive if any source pixel in its pooling bin is positive.
    mask = torch.from_numpy(mask != 0)[None, None].float()
    return F.adaptive_max_pool2d(mask, (SIDE, SIDE))[0, 0].numpy().astype(bool)

