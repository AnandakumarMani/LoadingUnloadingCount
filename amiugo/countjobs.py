"""Video counting jobs, history, and live camera loops."""

from __future__ import annotations

import json
import secrets
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import numpy as np

from amiugo import db
from amiugo.boxtrack import BoxTracker, LineCounter
from amiugo.countpipe import (
    CountError,
    choose_detector,
    count_video,
    draw_overlay,
    fixture_boxes,
    grab_stream_frame,
    read_preview,
    sample_frames,
    video_info,
)
from amiugo.db import connect, row_dict, rows
from amiugo.linegeom import CountLine, LineError, line_from_dict
from amiugo.yolo import get_detector, model_ready

MAX_UPLOAD_BYTES = 200 * 1024 * 1024
MAX_CAMERAS = 8
MAX_QUEUED = 8

_stop = threading.Event()
_threads: list[threading.Thread] = []
_camera_stop: dict[str, threading.Event] = {}
_lock = threading.Lock()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def count_root() -> Path:
    root = db.DATA_DIR / "count"
    root.mkdir(parents=True, exist_ok=True)
    (root / "uploads").mkdir(exist_ok=True)
    (root / "jobs").mkdir(exist_ok=True)
    (root / "cameras").mkdir(exist_ok=True)
    return root


def mask_url(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.password:
        return url
    host = parsed.hostname or ""
    netloc = f"{parsed.username}:***@{host}"
    if parsed.port:
        netloc += f":{parsed.port}"
    return urlunparse(parsed._replace(netloc=netloc))


def is_recording_url(url: str) -> bool:
    path = urlparse(url).path.lower()
    return path.endswith((".mp4", ".avi", ".mov", ".mkv"))


def check_stream_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"rtsp", "rtsps", "http", "https"} or not parsed.hostname:
        raise CountError("Camera URL must be rtsp, rtsps, http, or https and include a host.")
    return url


def save_upload(data: bytes, filename: str) -> dict[str, Any]:
    if not data:
        raise CountError("The upload is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise CountError("The video exceeds the 200 MB upload limit.")
    suffix = Path(filename or "video.mp4").suffix.lower()
    if suffix not in {".mp4", ".avi", ".mov"}:
        raise CountError("Only MP4, AVI or MOV videos are accepted.")
    upload_id = secrets.token_hex(8)
    folder = count_root() / "uploads"
    path = folder / f"{upload_id}{suffix}"
    path.write_bytes(data)
    try:
        info = video_info(path)
        preview = read_preview(path)
    except CountError:
        path.unlink(missing_ok=True)
        raise
    import cv2

    preview_path = folder / f"{upload_id}.jpg"
    cv2.imwrite(str(preview_path), preview)
    safe_name = Path(filename or "video.mp4").name[:200]
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO count_uploads (upload_id, filename, path, width, height, fps, frames, duration_s, created_utc)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                upload_id,
                safe_name,
                str(path),
                info["width"],
                info["height"],
                info["fps"],
                info["frames"],
                info["duration_s"],
                now_utc(),
            ),
        )
    return {
        "upload_id": upload_id,
        "filename": safe_name,
        "video": info,
        "preview_url": f"/v1/count/uploads/{upload_id}/preview.jpg",
    }


def upload_preview_path(upload_id: str) -> Path:
    with connect() as conn:
        row = row_dict(conn.execute("SELECT * FROM count_uploads WHERE upload_id = ?", (upload_id,)).fetchone())
    if not row:
        raise CountError("Upload not found.")
    path = count_root() / "uploads" / f"{upload_id}.jpg"
    if not path.is_file():
        raise CountError("Preview not available.")
    return path


def create_job(upload_id: str, line: CountLine, annotate: bool) -> dict[str, Any]:
    with connect() as conn:
        upload = row_dict(conn.execute("SELECT * FROM count_uploads WHERE upload_id = ?", (upload_id,)).fetchone())
        queued = conn.execute("SELECT COUNT(*) AS n FROM count_jobs WHERE status IN ('queued', 'running')").fetchone()["n"]
        if not upload:
            raise CountError("Upload not found.")
        if queued >= MAX_QUEUED:
            raise CountError("Too many counting jobs are already queued.")
        job_id = secrets.token_hex(8)
        conn.execute(
            """
            INSERT INTO count_jobs (
                job_id, upload_id, filename, line_json, annotate, status, progress, count,
                cancel_requested, created_utc
            ) VALUES (?, ?, ?, ?, ?, 'queued', 0, 0, 0, ?)
            """,
            (job_id, upload_id, upload["filename"], json.dumps(line.to_dict()), 1 if annotate else 0, now_utc()),
        )
    return get_job(job_id)


def job_view(row: dict[str, Any]) -> dict[str, Any]:
    files = None
    if row["status"] == "succeeded":
        base = f"/v1/count/jobs/{row['job_id']}/files"
        files = {
            "report_json": f"{base}/report.json",
            "events_csv": f"{base}/events.csv",
            "annotated_video": f"{base}/annotated.mp4" if row["annotate"] else None,
        }
    summary = json.loads(row["summary_json"]) if row["summary_json"] else None
    return {
        "job_id": row["job_id"],
        "upload_id": row["upload_id"],
        "filename": row["filename"],
        "status": row["status"],
        "progress": row["progress"],
        "count": row["count"],
        "line": json.loads(row["line_json"]),
        "detector": row["detector"],
        "error": row["error"],
        "summary": summary,
        "files": files,
        "created_utc": row["created_utc"],
        "started_utc": row["started_utc"],
        "finished_utc": row["finished_utc"],
    }


def get_job(job_id: str) -> dict[str, Any]:
    with connect() as conn:
        row = row_dict(conn.execute("SELECT * FROM count_jobs WHERE job_id = ?", (job_id,)).fetchone())
    if not row:
        raise CountError("Job not found.")
    return job_view(row)


def list_jobs(limit: int = 30) -> list[dict[str, Any]]:
    with connect() as conn:
        found = rows(conn.execute("SELECT * FROM count_jobs ORDER BY created_utc DESC LIMIT ?", (limit,)).fetchall())
    return [job_view(row) for row in found]


def request_cancel(job_id: str) -> dict[str, Any]:
    with connect() as conn:
        row = row_dict(conn.execute("SELECT * FROM count_jobs WHERE job_id = ?", (job_id,)).fetchone())
        if not row:
            raise CountError("Job not found.")
        if row["status"] == "queued":
            conn.execute(
                "UPDATE count_jobs SET status = 'cancelled', finished_utc = ?, cancel_requested = 1 WHERE job_id = ?",
                (now_utc(), job_id),
            )
        elif row["status"] == "running":
            conn.execute("UPDATE count_jobs SET cancel_requested = 1 WHERE job_id = ?", (job_id,))
        else:
            raise CountError("Only a queued or running job can be cancelled.")
    return get_job(job_id)


def job_file(job_id: str, name: str) -> Path:
    allowed = name in {"annotated.mp4", "events.csv", "report.json"} or (
        name.startswith("snapshots/event_") and name.endswith(".jpg") and "/" not in name[10:]
    )
    if not allowed or ".." in name:
        raise CountError("No such output.")
    job = get_job(job_id)
    if job["status"] != "succeeded":
        raise CountError("The job has not finished successfully.")
    path = count_root() / "jobs" / job_id / name
    if not path.is_file():
        raise CountError("Output not found.")
    return path


def job_events(job_id: str) -> list[dict[str, Any]]:
    report = job_file(job_id, "report.json")
    payload = json.loads(report.read_text())
    events = payload.get("events", [])
    for event in events:
        event["snapshot_url"] = f"/v1/count/jobs/{job_id}/files/{event['snapshot']}"
    return events


def _claim_job() -> dict[str, Any] | None:
    with connect() as conn:
        row = row_dict(
            conn.execute("SELECT * FROM count_jobs WHERE status = 'queued' ORDER BY created_utc LIMIT 1").fetchone()
        )
        if not row:
            return None
        conn.execute(
            "UPDATE count_jobs SET status = 'running', started_utc = ? WHERE job_id = ? AND status = 'queued'",
            (now_utc(), row["job_id"]),
        )
        claimed = row_dict(conn.execute("SELECT * FROM count_jobs WHERE job_id = ?", (row["job_id"],)).fetchone())
    if not claimed or claimed["status"] != "running":
        return None
    return claimed


def _cancelled(job_id: str) -> bool:
    with connect() as conn:
        row = conn.execute("SELECT cancel_requested FROM count_jobs WHERE job_id = ?", (job_id,)).fetchone()
    return bool(row and row["cancel_requested"])


def _run_job(row: dict[str, Any]) -> None:
    job_id = row["job_id"]
    with connect() as conn:
        upload = row_dict(conn.execute("SELECT * FROM count_uploads WHERE upload_id = ?", (row["upload_id"],)).fetchone())
    if not upload:
        _finish(job_id, "failed", error="Upload is missing.")
        return
    out_dir = count_root() / "jobs" / job_id

    def progress(fraction: float, count: int) -> None:
        with connect() as conn:
            conn.execute(
                "UPDATE count_jobs SET progress = ?, count = ? WHERE job_id = ?",
                (fraction, count, job_id),
            )

    try:
        summary = count_video(
            Path(upload["path"]),
            line_from_dict(json.loads(row["line_json"])),
            out_dir,
            annotate=bool(row["annotate"]),
            progress=progress,
            cancelled=lambda: _cancelled(job_id) or _stop.is_set(),
        )
    except CountError as exc:
        if str(exc) == "cancelled" or _cancelled(job_id):
            _finish(job_id, "cancelled")
        else:
            _finish(job_id, "failed", error=str(exc))
        return
    except Exception as exc:
        _finish(job_id, "failed", error=type(exc).__name__)
        return
    events = summary.pop("events", [])
    summary["event_count"] = len(events)
    _finish(job_id, "succeeded", count=int(summary["count"]), detector=str(summary["detector"]), summary=summary)


def _finish(
    job_id: str,
    status: str,
    *,
    count: int | None = None,
    detector: str | None = None,
    error: str | None = None,
    summary: dict[str, Any] | None = None,
) -> None:
    with connect() as conn:
        conn.execute(
            """
            UPDATE count_jobs
            SET status = ?, finished_utc = ?, progress = CASE WHEN ? = 'succeeded' THEN 1 ELSE progress END,
                count = COALESCE(?, count), detector = COALESCE(?, detector), error = ?, summary_json = ?
            WHERE job_id = ?
            """,
            (status, now_utc(), status, count, detector, error, json.dumps(summary) if summary else None, job_id),
        )


def _job_loop() -> None:
    while not _stop.is_set():
        row = _claim_job()
        if row is None:
            _stop.wait(0.4)
            continue
        _run_job(row)


def camera_view(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "camera_id": row["camera_id"],
        "name": row["name"],
        "url": mask_url(row["url"]),
        "line": json.loads(row["line_json"]) if row["line_json"] else None,
        "enabled": bool(row["enabled"]),
        "state": row["state"],
        "status": row["status"],
        "count_total": row["count_total"],
        "detector": row["detector"],
        "updated_utc": row["updated_utc"],
        "preview_url": f"/v1/count/cameras/{row['camera_id']}/preview.jpg",
        "live_url": f"/v1/count/cameras/{row['camera_id']}/live.mjpeg",
    }


def list_cameras() -> list[dict[str, Any]]:
    with connect() as conn:
        found = rows(conn.execute("SELECT * FROM live_cameras ORDER BY name").fetchall())
    return [camera_view(row) for row in found]


def get_camera(camera_id: str) -> dict[str, Any]:
    with connect() as conn:
        row = row_dict(conn.execute("SELECT * FROM live_cameras WHERE camera_id = ?", (camera_id,)).fetchone())
    if not row:
        raise CountError("Camera not found.")
    return camera_view(row)


def add_camera(name: str, url: str, line: CountLine | None, enabled: bool) -> dict[str, Any]:
    check_stream_url(url)
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM live_cameras").fetchone()["n"]
        if total >= MAX_CAMERAS:
            raise CountError("The camera limit has been reached.")
        camera_id = secrets.token_hex(8)
        conn.execute(
            """
            INSERT INTO live_cameras (camera_id, name, url, line_json, enabled, state, status, count_total, updated_utc)
            VALUES (?, ?, ?, ?, ?, 'starting', 'Waiting for the first frame.', ?, ?)
            """,
            (camera_id, name.strip(), url, json.dumps(line.to_dict()) if line else None, 1 if enabled else 0, 0, now_utc()),
        )
    _sync_cameras()
    return get_camera(camera_id)


def update_camera(camera_id: str, **fields: Any) -> dict[str, Any]:
    current = get_camera(camera_id)
    with connect() as conn:
        row = row_dict(conn.execute("SELECT * FROM live_cameras WHERE camera_id = ?", (camera_id,)).fetchone())
    if not row:
        raise CountError("Camera not found.")
    name = fields.get("name", row["name"])
    url = fields.get("url", row["url"])
    if url:
        check_stream_url(url)
    line_json = row["line_json"]
    if "line" in fields:
        line_json = json.dumps(fields["line"].to_dict()) if fields["line"] else None
        with connect() as conn:
            conn.execute("DELETE FROM live_events WHERE camera_id = ?", (camera_id,))
            conn.execute("UPDATE live_cameras SET count_total = 0 WHERE camera_id = ?", (camera_id,))
    enabled = row["enabled"] if fields.get("enabled") is None else (1 if fields["enabled"] else 0)
    with connect() as conn:
        conn.execute(
            "UPDATE live_cameras SET name = ?, url = ?, line_json = ?, enabled = ? WHERE camera_id = ?",
            (name, url, line_json, enabled, camera_id),
        )
    _restart_camera(camera_id)
    return get_camera(camera_id) if current else get_camera(camera_id)


def delete_camera(camera_id: str) -> None:
    get_camera(camera_id)
    _stop_camera(camera_id)
    with connect() as conn:
        conn.execute("DELETE FROM live_events WHERE camera_id = ?", (camera_id,))
        conn.execute("DELETE FROM live_cameras WHERE camera_id = ?", (camera_id,))
    folder = count_root() / "cameras" / camera_id
    if folder.exists():
        for path in folder.rglob("*"):
            if path.is_file():
                path.unlink()


def camera_preview_path(camera_id: str) -> Path:
    get_camera(camera_id)
    path = count_root() / "cameras" / camera_id / "preview.jpg"
    if not path.is_file():
        raise CountError("No frame has been received from this camera yet.")
    return path


def camera_events(camera_id: str, limit: int = 100) -> list[dict[str, Any]]:
    get_camera(camera_id)
    with connect() as conn:
        found = rows(
            conn.execute(
                "SELECT * FROM live_events WHERE camera_id = ? ORDER BY occurred_utc DESC LIMIT ?",
                (camera_id, limit),
            ).fetchall()
        )
    for event in found:
        event["snapshot_url"] = (
            f"/v1/count/cameras/{camera_id}/snapshots/{event['snapshot']}" if event["snapshot"] else None
        )
    return found


def camera_snapshot_path(camera_id: str, name: str) -> Path:
    if "/" in name or ".." in name or not name.endswith(".jpg"):
        raise CountError("Snapshot not found.")
    path = count_root() / "cameras" / camera_id / "snapshots" / name
    if not path.is_file():
        raise CountError("Snapshot not found.")
    return path


def _write_preview(path: Path, frame: Any) -> None:
    import cv2

    tmp = path.with_suffix(".tmp.jpg")
    cv2.imwrite(str(tmp), frame)
    tmp.replace(path)


def _set_camera(camera_id: str, **fields: Any) -> None:
    assignments = ", ".join(f"{key} = ?" for key in fields)
    values = list(fields.values()) + [camera_id]
    with connect() as conn:
        conn.execute(f"UPDATE live_cameras SET {assignments} WHERE camera_id = ?", values)


def _camera_loop(camera_id: str, stop: threading.Event) -> None:
    import cv2

    folder = count_root() / "cameras" / camera_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "snapshots").mkdir(exist_ok=True)
    tracker = BoxTracker()
    counter: LineCounter | None = None
    line_key = None
    base_count = 0
    detector_name = None
    detect = None
    probe_frames: list = []
    frame_index = 0
    while not stop.is_set() and not _stop.is_set():
        with connect() as conn:
            row = row_dict(conn.execute("SELECT * FROM live_cameras WHERE camera_id = ?", (camera_id,)).fetchone())
        if not row or not row["enabled"]:
            break
        capture = cv2.VideoCapture(row["url"])
        if not capture.isOpened():
            reason = "The camera stream could not be opened."
            if urlparse(row["url"]).scheme in {"rtsp", "rtsps"}:
                reason = "The camera stream could not be opened. RTSP support depends on the video libraries on this computer."
            _set_camera(camera_id, state="offline", status=reason, updated_utc=now_utc())
            stop.wait(2.0)
            continue
        _set_camera(camera_id, state="live", status="Receiving frames.", updated_utc=now_utc())
        try:
            while not stop.is_set() and not _stop.is_set():
                ok, frame = capture.read()
                if not ok or frame is None:
                    break
                if detect is None:
                    probe_frames.append(frame)
                    _write_preview(folder / "preview.jpg", frame)
                    _set_camera(camera_id, updated_utc=now_utc(), state="live", status="Receiving frames.")
                    if len(probe_frames) < 8:
                        continue
                    detector_name, detect = choose_detector(probe_frames)
                    probe_frames.clear()
                    _set_camera(camera_id, detector=detector_name)
                with connect() as conn:
                    latest = row_dict(conn.execute("SELECT line_json, enabled FROM live_cameras WHERE camera_id = ?", (camera_id,)).fetchone())
                if not latest or not latest["enabled"]:
                    break
                row["line_json"] = latest["line_json"]
                line = line_from_dict(json.loads(row["line_json"])) if row["line_json"] else None
                key = row["line_json"]
                if key != line_key:
                    base_count = 0
                    line_key = key
                    counter = LineCounter(line.pixels(frame.shape[1], frame.shape[0])) if line else None
                    tracker = BoxTracker()
                    with connect() as conn:
                        conn.execute("DELETE FROM live_events WHERE camera_id = ?", (camera_id,))
                live_count = base_count + (counter.count if counter else 0)
                boxes = detect(frame) if detect else []
                tracks, removed = tracker.update(boxes)
                events = []
                if counter is not None:
                    events = counter.update(tracks, removed, frame_index, frame_index / 10)
                if counter is None:
                    overlay = frame.copy()
                    for track in tracks:
                        cv2.rectangle(
                            overlay,
                            (int(track.x1), int(track.y1)),
                            (int(track.x2), int(track.y2)),
                            (60, 200, 60),
                            2,
                        )
                else:
                    overlay = draw_overlay(frame, counter.line, tracks, live_count, {event.track_id for event in events})
                _write_preview(folder / "preview.jpg", overlay)
                for event in events:
                    name = f"{int(time.time())}_{event.seq}.jpg"
                    x1, y1, x2, y2 = event.box
                    crop = frame[max(0, int(y1)) : int(y2), max(0, int(x1)) : int(x2)]
                    cv2.imwrite(str(folder / "snapshots" / name), crop if crop.size else frame)
                    with connect() as conn:
                        conn.execute(
                            """
                            INSERT INTO live_events (
                                event_id, camera_id, seq, track_id, t_s, direction, confidence, snapshot, occurred_utc
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                secrets.token_hex(8),
                                camera_id,
                                event.seq,
                                event.track_id,
                                event.t_s,
                                "positive" if event.direction > 0 else "negative",
                                event.confidence,
                                name,
                                now_utc(),
                            ),
                        )
                        conn.execute(
                            "UPDATE live_cameras SET count_total = ?, updated_utc = ?, state = 'live' WHERE camera_id = ?",
                            (live_count, now_utc(), camera_id),
                        )
                if not events:
                    _set_camera(camera_id, updated_utc=now_utc(), count_total=live_count)
                frame_index += 1
                stop.wait(0.05)
        finally:
            capture.release()
        if stop.is_set() or _stop.is_set():
            break
        if is_recording_url(row["url"]) and row.get("line_json"):
            _set_camera(camera_id, state="ended", status="The recording ended.", updated_utc=now_utc())
            break
        _set_camera(camera_id, state="offline", status="The stream ended. Reconnecting.", updated_utc=now_utc())
        stop.wait(1.0)


def _stop_camera(camera_id: str) -> None:
    with _lock:
        event = _camera_stop.pop(camera_id, None)
    if event:
        event.set()


def _restart_camera(camera_id: str) -> None:
    _stop_camera(camera_id)
    _sync_cameras()


def _sync_cameras() -> None:
    if _stop.is_set():
        return
    with connect() as conn:
        enabled = rows(conn.execute("SELECT camera_id FROM live_cameras WHERE enabled = 1").fetchall())
    wanted = {row["camera_id"] for row in enabled}
    with _lock:
        running = set(_camera_stop)
    for camera_id in running - wanted:
        _stop_camera(camera_id)
    for camera_id in wanted - running:
        event = threading.Event()
        with _lock:
            _camera_stop[camera_id] = event
        thread = threading.Thread(target=_camera_loop, args=(camera_id, event), name=f"camera-{camera_id}", daemon=True)
        thread.start()
        _threads.append(thread)


def _camera_watch() -> None:
    while not _stop.is_set():
        try:
            _sync_cameras()
        except Exception:
            pass
        _stop.wait(2.0)


def start_runtime() -> None:
    if any(thread.is_alive() for thread in _threads):
        return
    _threads.clear()
    _stop.clear()
    with connect() as conn:
        conn.execute(
            "UPDATE count_jobs SET status = 'queued', started_utc = NULL WHERE status = 'running'"
        )
    job_thread = threading.Thread(target=_job_loop, name="count-jobs", daemon=True)
    camera_thread = threading.Thread(target=_camera_watch, name="count-cameras", daemon=True)
    job_thread.start()
    camera_thread.start()
    _threads.extend([job_thread, camera_thread])


def stop_runtime() -> None:
    _stop.set()
    with _lock:
        ids = list(_camera_stop)
    for camera_id in ids:
        _stop_camera(camera_id)
    for thread in list(_threads):
        thread.join(timeout=2)
    _threads.clear()


def model_status() -> dict[str, Any]:
    ready = model_ready()
    detector = get_detector() if ready else None
    return {
        "ready": bool(detector),
        "detector": detector.version if detector else None,
        "note": (
            "Bag detector weights are loaded and checksum-verified."
            if detector
            else "Bag detector weights are not loaded. Counting can still use the synthetic fixture detector when those sacks are visible."
        ),
    }


def probe_camera_frame(url: str) -> np.ndarray:
    check_stream_url(url)
    return grab_stream_frame(url)
