"""Fixture detector and centroid tracker.

This detector is only valid for the synthetic AMIUGO fixture clip, where sacks
are drawn as beige rectangles. It is not a site-validated bag model.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

from amiugo.crossing import Observation, zone_for_x


@dataclass
class Detection:
    x: float
    y: float


def detect_fixture_blobs(image: Image.Image) -> list[Detection]:
    arr = np.asarray(image.convert("RGB"), dtype=np.int16)
    beige = (
        (arr[:, :, 0] > 170)
        & (arr[:, :, 1] > 140)
        & (arr[:, :, 2] > 40)
        & (arr[:, :, 2] < 140)
        & (arr[:, :, 0] > arr[:, :, 2] + 40)
    )
    visited = np.zeros(beige.shape, dtype=bool)
    height, width = beige.shape
    detections: list[Detection] = []
    ys, xs = np.where(beige)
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
                if 0 <= ny < height and 0 <= nx < width and beige[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    stack.append((ny, nx))
        if len(pixels) < 80:
            continue
        min_y = min(p[0] for p in pixels)
        max_y = max(p[0] for p in pixels)
        min_x = min(p[1] for p in pixels)
        max_x = max(p[1] for p in pixels)
        if (max_x - min_x) > 80 or (max_y - min_y) > 50:
            continue
        mean_y = sum(p[0] for p in pixels) / len(pixels)
        mean_x = sum(p[1] for p in pixels) / len(pixels)
        detections.append(Detection(x=mean_x / width, y=mean_y / height))
    detections.sort(key=lambda d: (d.y, d.x))
    return detections


def detect_fixture_boxes(image: Image.Image) -> list[tuple[float, float, float, float]]:
    """Pixel boxes for the synthetic fixture sacks. Not a site bag model."""
    arr = np.asarray(image.convert("RGB"), dtype=np.int16)
    beige = (
        (arr[:, :, 0] > 170)
        & (arr[:, :, 1] > 140)
        & (arr[:, :, 2] > 40)
        & (arr[:, :, 2] < 140)
        & (arr[:, :, 0] > arr[:, :, 2] + 40)
    )
    visited = np.zeros(beige.shape, dtype=bool)
    height, width = beige.shape
    boxes: list[tuple[float, float, float, float]] = []
    ys, xs = np.where(beige)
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
                if 0 <= ny < height and 0 <= nx < width and beige[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    stack.append((ny, nx))
        if len(pixels) < 80:
            continue
        min_y = min(p[0] for p in pixels)
        max_y = max(p[0] for p in pixels)
        min_x = min(p[1] for p in pixels)
        max_x = max(p[1] for p in pixels)
        if (max_x - min_x) > 80 or (max_y - min_y) > 50:
            continue
        boxes.append((float(min_x), float(min_y), float(max_x), float(max_y)))
    boxes.sort(key=lambda box: (box[1], box[0]))
    return boxes


class CentroidTracker:
    def __init__(self, max_distance: float = 0.12, max_missed: int = 8) -> None:
        self.max_distance = max_distance
        self.max_missed = max_missed
        self.next_id = 1
        self.tracks: dict[str, Detection] = {}
        self.previous: dict[str, Detection] = {}
        self.missed: dict[str, int] = {}

    def _predict(self, track_id: str) -> Detection:
        last = self.tracks[track_id]
        previous = self.previous.get(track_id)
        if previous is None:
            return last
        return Detection(x=last.x + (last.x - previous.x), y=last.y + (last.y - previous.y))

    def _limit(self, track_id: str) -> float:
        last = self.tracks[track_id]
        previous = self.previous.get(track_id)
        if previous is None:
            return max(self.max_distance, 0.22)
        speed = ((last.x - previous.x) ** 2 + (last.y - previous.y) ** 2) ** 0.5
        return min(0.40, max(self.max_distance, speed * 1.8 + 0.05))

    def update(self, detections: list[Detection]) -> list[tuple[str, Detection]]:
        visible: list[tuple[str, Detection]] = []
        surviving: dict[str, Detection] = {}
        unused = detections[:]
        candidates: list[tuple[float, str, Detection]] = []
        for track_id in self.tracks:
            predicted = self._predict(track_id)
            limit = self._limit(track_id)
            for det in unused:
                dist = ((det.x - predicted.x) ** 2 + 2 * (det.y - predicted.y) ** 2) ** 0.5
                if dist <= limit:
                    candidates.append((dist, track_id, det))
        candidates.sort(key=lambda item: item[0])
        claimed_tracks: set[str] = set()
        claimed_dets: set[int] = set()
        for _, track_id, det in candidates:
            det_id = id(det)
            if track_id in claimed_tracks or det_id in claimed_dets:
                continue
            claimed_tracks.add(track_id)
            claimed_dets.add(det_id)
            visible.append((track_id, det))
            surviving[track_id] = det
            self.previous[track_id] = self.tracks[track_id]
            self.missed[track_id] = 0
            unused = [item for item in unused if item is not det]
        for track_id, last in self.tracks.items():
            if track_id in claimed_tracks:
                continue
            missed = self.missed.get(track_id, 0) + 1
            if missed <= self.max_missed:
                self.missed[track_id] = missed
                surviving[track_id] = last
        for det in unused:
            track_id = f"T{self.next_id}"
            self.next_id += 1
            visible.append((track_id, det))
            surviving[track_id] = det
            self.missed[track_id] = 0
        self.tracks = surviving
        self.previous = {track_id: det for track_id, det in self.previous.items() if track_id in surviving}
        return visible


def observations_from_frames(
    frames: list[tuple[float, Image.Image]],
    detector=detect_fixture_blobs,
    a_max: float = 0.38,
    b_min: float = 0.62,
) -> list[Observation]:
    tracker = CentroidTracker()
    observations: list[Observation] = []
    for t, image in frames:
        for track_id, det in tracker.update(detector(image)):
            observations.append(
                Observation(t=t, track_id=track_id, x=det.x, y=det.y, zone=zone_for_x(det.x, a_max, b_min))
            )
    return observations
