"""OpenVINO bag detector for the packaged YOLOv8s INT8 model.

The weights are downloaded separately and checked against published SHA-256
digests before they are loaded. This module does not claim a site accuracy.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from amiugo import db

MODEL_DIR = db.DATA_DIR / "models" / "bag_v8s_int8"
LOCK_FILES = {
    "model.xml": "3e05555359c0b0691393901f30d1f96fcf6a70cd19ba047347e9d418086685fe",
    "model.bin": "3f2c2d1edc18f550f9797b5853c750c4c7dc23939af5a8ef94dcfb669ccab4a6",
    "selftest.jpg": "105d2815fbee86fb71ef3fc248bdf8c1a2ab3e604e1a7fd00ad816c84fc9f42e",
    "model.json": "05a5dff8f4ef324b163fe03ee5e06ac10901e7fafd5aa3c52acf1dcfcb481c70",
    "checksums.sha256": "53afc29f86d5f3c0cfb84bc46117b2d5c99d5d7baf84dbce57a5708aa1482ae1",
}


class ModelError(RuntimeError):
    pass


@dataclass(frozen=True)
class Box:
    x1: float
    y1: float
    x2: float
    y2: float
    score: float

    @property
    def cx(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def cy(self) -> float:
        return (self.y1 + self.y2) / 2


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def model_dir() -> Path:
    return db.DATA_DIR / "models" / "bag_v8s_int8"


def model_ready(directory: Path | None = None) -> bool:
    directory = directory or model_dir()
    try:
        verify_model_dir(directory)
    except ModelError:
        return False
    return True


def verify_model_dir(directory: Path) -> dict[str, Any]:
    for name, expected in LOCK_FILES.items():
        path = directory / name
        if not path.is_file():
            raise ModelError(f"Model file missing: {name}")
        if sha256_file(path) != expected:
            raise ModelError(f"Model checksum mismatch: {name}")
    try:
        meta = json.loads((directory / "model.json").read_text())
        if not meta.get("name") or not meta.get("version") or not meta.get("imgsz"):
            raise ModelError("model.json is incomplete")
        return meta
    except (OSError, ValueError, TypeError) as exc:
        raise ModelError("model.json is invalid") from exc


def letterbox(frame: np.ndarray, size: int) -> tuple[np.ndarray, float, tuple[int, int]]:
    import cv2

    height, width = frame.shape[:2]
    scale = min(size / height, size / width)
    new_h, new_w = round(height * scale), round(width * scale)
    top, left = (size - new_h) // 2, (size - new_w) // 2
    canvas = np.full((size, size, 3), 114, np.uint8)
    canvas[top : top + new_h, left : left + new_w] = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    return canvas, scale, (left, top)


def decode_boxes(
    output: np.ndarray,
    scale: float,
    pad: tuple[int, int],
    shape: tuple[int, int],
    conf: float,
    iou: float,
    max_det: int,
) -> list[Box]:
    import cv2

    pred = output[0].T
    scores = pred[:, 4:].max(axis=1)
    keep = scores >= conf
    pred, scores = pred[keep], scores[keep]
    if len(pred) == 0:
        return []
    cx = (pred[:, 0] - pad[0]) / scale
    cy = (pred[:, 1] - pad[1]) / scale
    width = pred[:, 2] / scale
    height = pred[:, 3] / scale
    xywh = np.stack([cx - width / 2, cy - height / 2, width, height], axis=1)
    indexes = cv2.dnn.NMSBoxes(xywh.tolist(), scores.tolist(), conf, iou)
    if len(indexes) == 0:
        return []
    chosen = np.asarray(indexes, dtype=np.int64).reshape(-1)[:max_det]
    boxes: list[Box] = []
    frame_h, frame_w = shape
    for index in chosen:
        x, y, w, h = xywh[index]
        boxes.append(
            Box(
                x1=float(np.clip(x, 0, frame_w)),
                y1=float(np.clip(y, 0, frame_h)),
                x2=float(np.clip(x + w, 0, frame_w)),
                y2=float(np.clip(y + h, 0, frame_h)),
                score=float(scores[index]),
            )
        )
    return boxes


class BagDetector:
    def __init__(self, directory: Path | None = None, conf: float = 0.35, iou: float = 0.5, max_det: int = 50) -> None:
        import openvino as ov

        directory = directory or model_dir()
        self.meta = verify_model_dir(directory)
        self.conf = conf
        self.iou = iou
        self.max_det = max_det
        self.version = f"{self.meta['name']}:{self.meta['version']}"
        core = ov.Core()
        model = core.read_model(directory / "model.xml")
        pipeline = ov.preprocess.PrePostProcessor(model)
        pipeline.input().tensor().set_element_type(ov.Type.u8).set_layout(ov.Layout("NHWC")).set_color_format(
            ov.preprocess.ColorFormat.BGR
        )
        pipeline.input().model().set_layout(ov.Layout("NCHW"))
        pipeline.input().preprocess().convert_color(ov.preprocess.ColorFormat.RGB).convert_element_type(ov.Type.f32).scale(
            255.0
        )
        self._compiled = core.compile_model(
            pipeline.build(),
            "CPU",
            {"INFERENCE_NUM_THREADS": 2, "PERFORMANCE_HINT": "LATENCY"},
        )
        self._request = self._compiled.create_infer_request()

    def detect(self, frame_bgr: np.ndarray) -> list[Box]:
        canvas, scale, pad = letterbox(frame_bgr, int(self.meta["imgsz"]))
        output = self._request.infer({0: canvas[None]})[0]
        return decode_boxes(output, scale, pad, frame_bgr.shape[:2], self.conf, self.iou, self.max_det)


_DETECTOR: BagDetector | None = None


def get_detector() -> BagDetector | None:
    global _DETECTOR
    if _DETECTOR is not None:
        return _DETECTOR
    if not model_ready():
        return None
    try:
        _DETECTOR = BagDetector()
    except Exception:
        return None
    return _DETECTOR
