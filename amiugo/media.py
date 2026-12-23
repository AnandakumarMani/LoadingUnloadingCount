from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image

from amiugo.crossing import CrossingEngine, run_observations
from amiugo.detect import detect_fixture_blobs, observations_from_frames
from amiugo import db


class MediaError(ValueError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe_media(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    if suffix not in {".mp4", ".avi", ".mov"}:
        raise MediaError("Only MP4, AVI or MOV exports are accepted.")
    try:
        raw = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration,format_name:stream=codec_type,codec_name,width,height,avg_frame_rate",
                "-of",
                "json",
                str(path),
            ],
            text=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise MediaError("The file could not be read as video.") from exc
    info = json.loads(raw)
    streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    if not streams:
        raise MediaError("No video stream was found.")
    duration = float(info.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise MediaError("The recording has no usable duration.")
    video = streams[0]
    return {
        "duration": duration,
        "codec": video.get("codec_name"),
        "width": video.get("width"),
        "height": video.get("height"),
        "format": info.get("format", {}).get("format_name"),
    }


def extract_frames(path: Path, fps: float = 10.0) -> list[tuple[float, Image.Image]]:
    frame_dir = db.UPLOAD_DIR / f"frames-{path.stem}"
    frame_dir.mkdir(parents=True, exist_ok=True)
    pattern = frame_dir / "frame-%04d.jpg"
    subprocess.check_call(
        ["ffmpeg", "-y", "-i", str(path), "-vf", f"fps={fps}", str(pattern)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    frames: list[tuple[float, Image.Image]] = []
    for index, frame_path in enumerate(sorted(frame_dir.glob("frame-*.jpg"))):
        frames.append((index / fps, Image.open(frame_path).convert("RGB")))
    if not frames:
        raise MediaError("No frames could be decoded from the recording.")
    return frames


def preview_frame(path: Path, at_s: float = 0.4) -> Image.Image:
    frame_path = db.UPLOAD_DIR / f"preview-{path.stem}.jpg"
    try:
        subprocess.check_call(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{max(0.0, at_s):.3f}",
                "-i",
                str(path),
                "-frames:v",
                "1",
                str(frame_path),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise MediaError("A preview frame could not be decoded from the recording.") from exc
    if not frame_path.exists():
        raise MediaError("A preview frame could not be decoded from the recording.")
    return Image.open(frame_path).convert("RGB")


def analyze_fixture_clip(
    path: Path,
    detector=None,
    a_max: float = 0.38,
    b_min: float = 0.62,
) -> dict[str, Any]:
    probe = probe_media(path)
    frames = extract_frames(path)
    observations = observations_from_frames(
        frames,
        detector=detector or detect_fixture_blobs,
        a_max=a_max,
        b_min=b_min,
    )
    engine = CrossingEngine(a_max=a_max, b_min=b_min)
    events = run_observations(observations, engine)
    return {
        "probe": probe,
        "source_hash": sha256_file(path),
        "observation_count": len(observations),
        "track_count": len({obs.track_id for obs in observations}),
        "turnbacks": engine.turnbacks,
        "events": [
            {
                "track_id": event.track_id,
                "crossing_seq": event.crossing_seq,
                "direction": event.direction,
                "occurred_t": event.occurred_t,
                "state": event.state,
                "reason": event.reason,
            }
            for event in events
        ],
    }
