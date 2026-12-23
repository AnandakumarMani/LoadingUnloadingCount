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


class CentroidTracker:
    def __init__(self, max_distance: float = 0.12, max_missed: int = 5) -> None:
        self.max_distance = max_distance
        self.max_missed = max_missed
        self.next_id = 1
        self.tracks: dict[str, Detection] = {}
        self.missed: dict[str, int] = {}

    def update(self, detections: list[Detection]) -> list[tuple[str, Detection]]:
        visible: list[tuple[str, Detection]] = []
        surviving: dict[str, Detection] = {}
        unused = detections[:]
        unmatched_tracks = []
        for track_id, last in self.tracks.items():
            if not unused:
                unmatched_tracks.append(track_id)
                continue
            best = min(
                unused,
                key=lambda d: (d.x - last.x) ** 2 + 2 * (d.y - last.y) ** 2,
            )
            dist = ((best.x - last.x) ** 2 + (best.y - last.y) ** 2) ** 0.5
            if dist <= self.max_distance:
                visible.append((track_id, best))
                surviving[track_id] = best
                unused.remove(best)
                self.missed[track_id] = 0
            else:
                unmatched_tracks.append(track_id)
        for track_id in unmatched_tracks:
            missed = self.missed.get(track_id, 0) + 1
            if missed <= self.max_missed:
                self.missed[track_id] = missed
                surviving[track_id] = self.tracks[track_id]
        for det in unused:
            track_id = f"T{self.next_id}"
            self.next_id += 1
            visible.append((track_id, det))
            surviving[track_id] = det
            self.missed[track_id] = 0
        self.tracks = surviving
        return visible


def observations_from_frames(frames: list[tuple[float, Image.Image]]) -> list[Observation]:
    tracker = CentroidTracker()
    observations: list[Observation] = []
    for t, image in frames:
        for track_id, det in tracker.update(detect_fixture_blobs(image)):
            observations.append(
                Observation(t=t, track_id=track_id, x=det.x, y=det.y, zone=zone_for_x(det.x))
            )
    return observations
