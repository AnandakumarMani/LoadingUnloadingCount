"""Reference-assisted blob matching from a user-drawn box.

This is appearance matching for setup and test counts. It is not a trained or
site-validated detector, and it does not invent objects that are not visible.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

from amiugo.detect import Detection


@dataclass(frozen=True)
class ReferenceSample:
    mean: tuple[float, float, float]
    tolerance: float


def _crop(image: Image.Image, box: dict[str, float]) -> np.ndarray:
    width, height = image.size
    x0 = max(0, min(width - 1, int(box["x"] * width)))
    y0 = max(0, min(height - 1, int(box["y"] * height)))
    x1 = max(x0 + 1, min(width, int((box["x"] + box["w"]) * width)))
    y1 = max(y0 + 1, min(height, int((box["y"] + box["h"]) * height)))
    return np.asarray(image.crop((x0, y0, x1, y1)).convert("RGB"), dtype=np.float32)


def sample_reference(image: Image.Image, box: dict[str, float]) -> ReferenceSample:
    crop = _crop(image, box)
    if crop.size < 60:
        raise ValueError("Draw a larger box around the object.")
    height, width = crop.shape[:2]
    border = np.concatenate(
        [crop[0, :, :], crop[-1, :, :], crop[:, 0, :], crop[:, -1, :]],
        axis=0,
    )
    background = np.median(border, axis=0)
    pixels = crop.reshape(-1, 3)
    distance = np.sqrt(((pixels - background) ** 2).sum(axis=1))
    foreground = pixels[distance > 28.0]
    if len(foreground) < 20:
        y0, y1 = height // 4, max(height // 4 + 1, (3 * height) // 4)
        x0, x1 = width // 4, max(width // 4 + 1, (3 * width) // 4)
        foreground = crop[y0:y1, x0:x1].reshape(-1, 3)
    if len(foreground) < 20:
        raise ValueError("Draw a larger box around the object.")
    mean = tuple(float(value) for value in np.median(foreground, axis=0))
    spread = float(foreground.std())
    return ReferenceSample(mean=mean, tolerance=max(28.0, min(70.0, spread * 2.4 + 18.0)))


def detect_reference_blobs(image: Image.Image, sample: ReferenceSample) -> list[Detection]:
    arr = np.asarray(image.convert("RGB"), dtype=np.float32)
    delta = arr - np.array(sample.mean, dtype=np.float32)
    mask = np.sqrt((delta ** 2).sum(axis=2)) <= sample.tolerance
    visited = np.zeros(mask.shape, dtype=bool)
    height, width = mask.shape
    detections: list[Detection] = []
    ys, xs = np.where(mask)
    for y, x in zip(ys.tolist(), xs.tolist()):
        if visited[y, x]:
            continue
        stack = [(y, x)]
        visited[y, x] = True
        pixels: list[tuple[int, int]] = []
        while stack:
            cy, cx = stack.pop()
            pixels.append((cy, cx))
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    stack.append((ny, nx))
        if len(pixels) < 60:
            continue
        min_y = min(p[0] for p in pixels)
        max_y = max(p[0] for p in pixels)
        min_x = min(p[1] for p in pixels)
        max_x = max(p[1] for p in pixels)
        if (max_x - min_x) > width * 0.28 or (max_y - min_y) > height * 0.28:
            continue
        detections.append(
            Detection(
                x=(sum(p[1] for p in pixels) / len(pixels)) / width,
                y=(sum(p[0] for p in pixels) / len(pixels)) / height,
            )
        )
    detections.sort(key=lambda item: (item.y, item.x))
    return detections
