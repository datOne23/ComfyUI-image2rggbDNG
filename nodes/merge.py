import json

import numpy as np
import torch

from ..rggb_types import RGGB_MOSAIC


PATTERNS = {
    "RGGB": [[0, 1], [1, 2]],
    "GRBG": [[1, 0], [2, 1]],
    "GBRG": [[1, 2], [0, 1]],
    "BGGR": [[2, 1], [1, 0]],
}


def _to_numpy_batch(img):
    if isinstance(img, torch.Tensor):
        arr = img.detach().cpu().numpy()
    else:
        arr = np.asarray(img)
    if arr.ndim == 3:
        arr = arr[None, ...]
    if arr.ndim != 4 or arr.shape[-1] != 3:
        raise RuntimeError(f"Expected IMAGE tensor [B,H,W,3], got shape {arr.shape}")
    return arr.astype(np.float32, copy=False)


def _ensure_same_shape(images):
    base = images[0].shape[1:3]
    for i, img in enumerate(images[1:], start=1):
        if img.shape[1:3] != base:
            raise RuntimeError(f"Input image {i} size {img.shape[1:3]} does not match baseline {base}")
    return base


def _laplacian(gray):
    g = gray.astype(np.float32)
    padded = np.pad(g, ((1, 1), (1, 1)), mode="edge")
    center = padded[1:-1, 1:-1]
    lap = (
        padded[:-2, 1:-1]
        + padded[2:, 1:-1]
        + padded[1:-1, :-2]
        + padded[1:-1, 2:]
        - 4.0 * center
    )
    return np.abs(lap)


def _mertens_lite(stack):
    gray = np.mean(stack, axis=3)
    contrast = np.empty_like(gray)
    for i in range(gray.shape[0]):
        contrast[i] = _laplacian(gray[i])
    saturation = np.std(stack, axis=3)
    sigma = 0.2
    well = np.ones(gray.shape, dtype=np.float32)
    for c in range(3):
        well *= np.exp(-((stack[..., c] - 0.5) ** 2) / (2.0 * sigma * sigma))
    # Epsilon prevents zero-collapse on flat/uniform regions (e.g. solid test images).
    eps = 1e-12
    weights = (contrast + eps) * (saturation + eps) * (well + eps)
    weights_sum = np.sum(weights, axis=0, keepdims=True)
    weights_sum = np.where(weights_sum <= 1e-30, 1.0, weights_sum)
    weights = weights / weights_sum
    fused = np.sum(weights[..., None] * stack, axis=0)
    return np.clip(fused, 0.0, 1.0).astype(np.float32)


def _weighted_avg(stack):
    fused = np.mean(stack, axis=0)
    return np.clip(fused, 0.0, 1.0).astype(np.float32)


def _demosaic_preview(mosaic, pattern):
    pat = PATTERNS[pattern]
    h, w = mosaic.shape
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[0::2, 0::2, pat[0][0]] = mosaic[0::2, 0::2]
    rgb[0::2, 1::2, pat[0][1]] = mosaic[0::2, 1::2]
    rgb[1::2, 0::2, pat[1][0]] = mosaic[1::2, 0::2]
    rgb[1::2, 1::2, pat[1][1]] = mosaic[1::2, 1::2]

    for c in range(3):
        channel = rgb[..., c]
        mask = channel > 0
        if not np.any(mask):
            continue
        padded = np.pad(channel, ((1, 1), (1, 1)), mode="edge")
        m_padded = np.pad(mask.astype(np.float32), ((1, 1), (1, 1)), mode="constant")
        accum = np.zeros_like(channel)
        count = np.zeros_like(channel)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                sy = 1 + dy
                sx = 1 + dx
                accum += padded[sy : sy + h, sx : sx + w]
                count += m_padded[sy : sy + h, sx : sx + w]
        filled = np.where(count > 0, accum / count, 0.0)
        rgb[..., c] = np.where(mask, channel, filled)
    return np.clip(rgb, 0.0, 1.0).astype(np.float32)


class RGGBMergeToMosaic:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "baseline": ("IMAGE", {}),
                "under_1": ("IMAGE", {}),
                "over_1": ("IMAGE", {}),
                "pattern": (["RGGB", "GRBG", "GBRG", "BGGR"], {"default": "RGGB"}),
                "bit_depth": (["8", "10", "12", "16"], {"default": "16"}),
                "fusion_method": (["mertens_lite", "weighted_avg"], {"default": "mertens_lite"}),
            },
            "optional": {
                "under_2": ("IMAGE", {}),
                "over_2": ("IMAGE", {}),
                "linear_hint": ("BOOLEAN", {"default": False}),
            },
        }

    RETURN_TYPES = ("RGGB_MOSAIC", "IMAGE")
    RETURN_NAMES = ("mosaic", "preview")
    FUNCTION = "execute"
    CATEGORY = "image/rggb"

    def execute(
        self,
        baseline,
        under_1,
        over_1,
        pattern,
        bit_depth,
        fusion_method,
        under_2=None,
        over_2=None,
        linear_hint=False,
        **kwargs,
    ):
        bit_depth = int(bit_depth)
        if bit_depth not in (8, 10, 12, 16):
            raise RuntimeError(f"Unsupported bit_depth: {bit_depth}")
        if pattern not in PATTERNS:
            raise RuntimeError(f"Unsupported pattern: {pattern}")

        inputs = [baseline, under_1, over_1]
        for opt in (under_2, over_2):
            if opt is not None:
                inputs.append(opt)

        arrays = [_to_numpy_batch(img) for img in inputs]
        h, w = _ensure_same_shape(arrays)

        frames = [arr[0] for arr in arrays]
        stack = np.stack(frames, axis=0).astype(np.float32)
        stack = np.clip(stack, 0.0, 1.0)

        if linear_hint:
            stack = np.power(stack, 2.2, dtype=np.float32)

        if fusion_method == "mertens_lite":
            fused = _mertens_lite(stack)
        elif fusion_method == "weighted_avg":
            fused = _weighted_avg(stack)
        else:
            raise RuntimeError(f"Unsupported fusion_method: {fusion_method}")

        fused = np.clip(fused, 0.0, 1.0)
        maxval = (2 ** bit_depth) - 1
        white_level = maxval - 1 if maxval > 0 else 0
        black_level = 0

        scaled = np.rint(fused * white_level).astype(np.int64)
        scaled = np.clip(scaled, 0, white_level)

        pat = PATTERNS[pattern]
        if bit_depth <= 8:
            out_dtype = np.uint8
        else:
            out_dtype = np.uint16
        mosaic = np.zeros((h, w), dtype=out_dtype)
        mosaic[0::2, 0::2] = scaled[0::2, 0::2, pat[0][0]].astype(out_dtype)
        mosaic[0::2, 1::2] = scaled[0::2, 1::2, pat[0][1]].astype(out_dtype)
        mosaic[1::2, 0::2] = scaled[1::2, 0::2, pat[1][0]].astype(out_dtype)
        mosaic[1::2, 1::2] = scaled[1::2, 1::2, pat[1][1]].astype(out_dtype)

        payload = RGGB_MOSAIC(
            mosaic=mosaic,
            pattern=pattern,
            bit_depth=bit_depth,
            black_level=black_level,
            white_level=int(white_level),
            width=w,
            height=h,
        )

        preview_rgb = _demosaic_preview(mosaic.astype(np.float32) / float(max(white_level, 1)), pattern)
        preview = torch.from_numpy(preview_rgb[None, ...].astype(np.float32))
        return (payload, preview)
