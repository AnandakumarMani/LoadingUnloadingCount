"""Recorded-video and frame counting with a drawn line."""

from __future__ import annotations

import csv
import json
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from amiugo.boxtrack import BoxTracker, CountEvent, LineCounter, TrackedBox
from amiugo.detect import detect_fixture_boxes
from amiugo.linegeom import CountLine, PixelLine
from amiugo.yolo import BagDetector, Box, get_detector


class CountError(ValueError):
    pass


def fixture_boxes(frame_bgr: np.ndarray) -> list[Box]:
    image = Image.fromarray(frame_bgr[:, :, ::-1])
    return [Box(x1, y1, x2, y2, 0.9) for x1, y1, x2, y2 in detect_fixture_boxes(image)]


def choose_detector(sample_frames: list[np.ndarray]) -> tuple[str, Callable[[np.ndarray], list[Box]]]:
    detector = get_detector()
    if detector is not None:
        yolo_hits = sum(len(detector.detect(frame)) for frame in sample_frames)
        if yolo_hits:
            return detector.version, detector.detect
    fixture_hits = sum(len(fixture_boxes(frame)) for frame in sample_frames)
    if fixture_hits:
        return "fixture-blob", fixture_boxes
    if detector is not None:
        return detector.version, detector.detect
    return "fixture-blob", fixture_boxes


def open_video(path: Path):
    import cv2

    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise CountError("The video could not be opened.")
    return capture


def video_info(path: Path) -> dict[str, Any]:
    capture = open_video(path)
    try:
        width = int(capture.get(3) or 0)
        height = int(capture.get(4) or 0)
        fps = float(capture.get(5) or 0) or 10.0
        frames = int(capture.get(7) or 0)
    finally:
        capture.release()
    if width < 16 or height < 16:
        raise CountError("The video frame size is not usable.")
    duration = frames / fps if frames and fps else 0.0
    return {"width": width, "height": height, "fps": fps, "frames": frames, "duration_s": duration}


def read_preview(path: Path) -> np.ndarray:
    capture = open_video(path)
    try:
        ok, frame = capture.read()
    finally:
        capture.release()
    if not ok or frame is None:
        raise CountError("A preview frame could not be read.")
    return frame


def sample_frames(path: Path, limit: int = 8) -> list[np.ndarray]:
    capture = open_video(path)
    frames: list[np.ndarray] = []
    try:
        total = int(capture.get(7) or 0)
        step = max(1, total // limit) if total else 1
        index = 0
        while len(frames) < limit:
            ok, frame = capture.read()
            if not ok:
                break
            if index % step == 0:
                frames.append(frame)
            index += 1
    finally:
        capture.release()
    if not frames:
        raise CountError("No frames could be decoded from the recording.")
    return frames


def draw_overlay(frame: np.ndarray, line: PixelLine, tracks: list[TrackedBox], count: int, flash: set[int]) -> np.ndarray:
    import cv2

    out = frame.copy()
    for track in tracks:
        color = (0, 210, 255) if track.track_id in flash else (60, 200, 60)
        cv2.rectangle(out, (int(track.x1), int(track.y1)), (int(track.x2), int(track.y2)), color, 2)
        cv2.putText(
            out,
            f"#{track.track_id} {track.score:.2f}",
            (int(track.x1), max(14, int(track.y1) - 4)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            color,
            1,
            cv2.LINE_AA,
        )
    a = (int(line.a[0]), int(line.a[1]))
    b = (int(line.b[0]), int(line.b[1]))
    cv2.line(out, a, b, (40, 40, 230), 3)
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = (dx * dx + dy * dy) ** 0.5 or 1.0
    arrow = 36
    if line.direction != "negative":
        cv2.arrowedLine(out, (int(mx), int(my)), (int(mx - dy / length * arrow), int(my + dx / length * arrow)), (40, 40, 230), 2)
    if line.direction != "positive":
        cv2.arrowedLine(out, (int(mx), int(my)), (int(mx + dy / length * arrow), int(my - dx / length * arrow)), (40, 40, 230), 2)
    label = f"Bags: {count}"
    cv2.rectangle(out, (8, 8), (150, 36), (0, 0, 0), -1)
    cv2.putText(out, label, (14, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2, cv2.LINE_AA)
    return out


class _Writer:
    def __init__(self, path: Path, width: int, height: int, fps: float) -> None:
        self.path = path
        self.size = (width - width % 2, height - height % 2)
        command = [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{self.size[0]}x{self.size[1]}",
            "-r",
            f"{fps:.3f}",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "26",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(path),
        ]
        self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        if self.proc.stdin is None:
            raise CountError("The annotated video writer could not start.")

    def write(self, frame: np.ndarray) -> None:
        width, height = self.size
        assert self.proc.stdin is not None
        self.proc.stdin.write(np.ascontiguousarray(frame[:height, :width]).tobytes())

    def close(self) -> None:
        if self.proc.stdin:
            self.proc.stdin.close()
        code = self.proc.wait(timeout=120)
        if code != 0 or not self.path.is_file():
            raise CountError("The annotated video could not be written.")

    def abort(self) -> None:
        if self.proc.stdin:
            self.proc.stdin.close()
        self.proc.kill()
        self.path.unlink(missing_ok=True)


def save_snapshot(frame: np.ndarray, event: CountEvent, folder: Path) -> str:
    import cv2

    folder.mkdir(parents=True, exist_ok=True)
    height, width = frame.shape[:2]
    x1, y1, x2, y2 = event.box
    pad = 12
    crop = frame[
        max(0, int(y1) - pad) : min(height, int(y2) + pad),
        max(0, int(x1) - pad) : min(width, int(x2) + pad),
    ]
    if crop.size == 0:
        crop = frame
    name = f"event_{event.seq:05d}.jpg"
    cv2.imwrite(str(folder / name), crop)
    return name


def write_reports(folder: Path, rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    with (folder / "events.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["seq", "track_id", "frame_index", "t_s", "direction", "confidence", "late", "snapshot"],
        )
        writer.writeheader()
        writer.writerows(rows)
    (folder / "report.json").write_text(json.dumps({"summary": summary, "events": rows}, indent=2))


def count_video(
    path: Path,
    line: CountLine,
    out_dir: Path,
    *,
    annotate: bool = True,
    progress: Callable[[float, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    info = video_info(path)
    detector_name, detect = choose_detector(sample_frames(path))
    pixel_line = line.pixels(info["width"], info["height"])
    tracker = BoxTracker()
    counter = LineCounter(pixel_line)
    out_dir.mkdir(parents=True, exist_ok=True)
    snapshots = out_dir / "snapshots"
    snapshots.mkdir(exist_ok=True)
    rows: list[dict[str, Any]] = []
    flash: dict[int, int] = {}
    writer = _Writer(out_dir / "annotated.mp4", info["width"], info["height"], info["fps"]) if annotate else None
    capture = open_video(path)
    started = time.monotonic()
    frame_index = 0
    last_t = 0.0
    last_frame: np.ndarray | None = None

    def record(events: list[CountEvent], frame: np.ndarray) -> None:
        for event in events:
            snapshot = save_snapshot(frame, event, snapshots)
            rows.append(
                {
                    "seq": event.seq,
                    "track_id": event.track_id,
                    "frame_index": event.frame_index,
                    "t_s": round(event.t_s, 3),
                    "direction": "positive" if event.direction > 0 else "negative",
                    "confidence": round(event.confidence, 3),
                    "late": event.late,
                    "snapshot": f"snapshots/{snapshot}",
                }
            )
            flash[event.track_id] = 8

    try:
        while True:
            if cancelled and cancelled():
                raise CountError("cancelled")
            ok, frame = capture.read()
            if not ok:
                break
            t_s = frame_index / info["fps"]
            boxes = detect(frame)
            tracks, removed = tracker.update(boxes)
            record(counter.update(tracks, removed, frame_index, t_s), frame)
            if writer:
                writer.write(draw_overlay(frame, pixel_line, tracks, counter.count, set(flash)))
            flash = {key: value - 1 for key, value in flash.items() if value > 1}
            last_t, last_frame = t_s, frame
            frame_index += 1
            if progress and frame_index % 5 == 0:
                total = info["frames"] or frame_index
                progress(min(0.99, frame_index / max(1, total)), counter.count)
        if last_frame is not None:
            record(counter.finish(frame_index, last_t), last_frame)
        if writer:
            writer.close()
    except Exception:
        if writer:
            writer.abort()
        raise
    finally:
        capture.release()

    elapsed = time.monotonic() - started
    summary = {
        "count": counter.count,
        "late_events": sum(1 for row in rows if row["late"]),
        "line": line.to_dict(),
        "detector": detector_name,
        "video": info,
        "frames_processed": frame_index,
        "processing_s": round(elapsed, 2),
        "tracks_confirmed": tracker.confirmed_total,
        "outputs": {
            "annotated_video": "annotated.mp4" if annotate else None,
            "events_csv": "events.csv",
            "report_json": "report.json",
        },
    }
    write_reports(out_dir, rows, summary)
    if progress:
        progress(1.0, counter.count)
    summary["events"] = rows
    return summary


def grab_stream_frame(url: str) -> np.ndarray:
    import cv2

    capture = cv2.VideoCapture(url)
    try:
        if not capture.isOpened():
            raise CountError("The camera stream could not be opened.")
        ok, frame = capture.read()
    finally:
        capture.release()
    if not ok or frame is None:
        raise CountError("The camera stream opened but returned no frame.")
    return frame
