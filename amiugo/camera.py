"""Camera health. Stream URLs stay in local storage and never leave this module's public responses."""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from amiugo.db import connect, row_dict, rows


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def redact_url(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.hostname or "recorder"
    port = f":{parsed.port}" if parsed.port else ""
    return f"{parsed.scheme}://{host}{port}/…"


def probe_stream(url: str) -> bool:
    try:
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-rtsp_transport",
                "tcp",
                "-timeout",
                "3000000",
                "-show_entries",
                "stream=codec_type",
                "-of",
                "csv=p=0",
                url,
            ],
            stderr=subprocess.STDOUT,
            timeout=6,
        )
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        return False


def get_camera(camera_id: str, site_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        camera = row_dict(
            conn.execute(
                "SELECT * FROM cameras WHERE camera_id = ? AND site_id = ?",
                (camera_id, site_id),
            ).fetchone()
        )
        source = row_dict(
            conn.execute("SELECT camera_id FROM camera_sources WHERE camera_id = ?", (camera_id,)).fetchone()
        )
    if not camera:
        return None
    camera["source_configured"] = bool(source)
    return camera


def refresh_health(camera_id: str, site_id: str) -> dict[str, Any] | None:
    camera = get_camera(camera_id, site_id)
    if not camera:
        return None
    with connect() as conn:
        source = row_dict(
            conn.execute("SELECT stream_url FROM camera_sources WHERE camera_id = ?", (camera_id,)).fetchone()
        )
    if not source:
        health = "not_connected"
        last_frame = camera.get("last_frame_utc")
    elif probe_stream(source["stream_url"]):
        health = "healthy"
        last_frame = now_utc()
    else:
        health = "offline"
        last_frame = camera.get("last_frame_utc")
        _open_gap_for_active_job(camera_id, site_id)
    with connect() as conn:
        conn.execute(
            "UPDATE cameras SET health = ?, last_frame_utc = ? WHERE camera_id = ?",
            (health, last_frame, camera_id),
        )
        gaps = rows(
            conn.execute(
                """
                SELECT c.start_utc, c.end_utc, c.reason
                FROM coverage c
                JOIN dispatches d ON d.job_id = c.job_id
                WHERE d.camera_id = ? AND d.site_id = ? AND c.complete = 0
                ORDER BY c.start_utc
                """,
                (camera_id, site_id),
            ).fetchall()
        )
    with connect() as conn:
        zone = row_dict(
            conn.execute(
                "SELECT zone_version, a_max, b_min, model_digest FROM zone_versions WHERE camera_id = ? AND active = 1",
                (camera_id,),
            ).fetchone()
        )
    stopped = bool(camera.get("processing_stopped"))
    if stopped:
        health = "stopped"
    return {
        "camera_id": camera_id,
        "name": camera["name"],
        "lane_id": camera["lane_id"],
        "health": health,
        "last_frame_utc": last_frame,
        "source_configured": bool(source),
        "missing_intervals": gaps,
        "processing_stopped": stopped,
        "stop_reason": camera.get("stop_reason"),
        "zone_version": None if not zone else zone["zone_version"],
        "zones": None if not zone else {"a_max": zone["a_max"], "b_min": zone["b_min"], "model_digest": zone["model_digest"]},
    }


def save_source(camera_id: str, site_id: str, stream_url: str) -> dict[str, Any]:
    camera = get_camera(camera_id, site_id)
    if not camera:
        raise KeyError(camera_id)
    parsed = urlparse(stream_url)
    if parsed.scheme != "rtsp" or not parsed.hostname:
        raise ValueError("Only an rtsp:// recorder channel URL is accepted.")
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO camera_sources (camera_id, stream_url, updated_utc)
            VALUES (?, ?, ?)
            ON CONFLICT(camera_id) DO UPDATE SET stream_url = excluded.stream_url, updated_utc = excluded.updated_utc
            """,
            (camera_id, stream_url, now_utc()),
        )
    health = refresh_health(camera_id, site_id)
    assert health is not None
    health["display_url"] = redact_url(stream_url)
    return health


def _open_gap_for_active_job(camera_id: str, site_id: str) -> None:
    with connect() as conn:
        job = row_dict(
            conn.execute(
                """
                SELECT job_id FROM dispatches
                WHERE camera_id = ? AND site_id = ? AND closed_utc IS NULL AND isolated = 0
                """,
                (camera_id, site_id),
            ).fetchone()
        )
        if not job:
            return
        existing = conn.execute(
            "SELECT coverage_id FROM coverage WHERE job_id = ? AND complete = 0 AND reason = 'stream_loss'",
            (job["job_id"],),
        ).fetchone()
        if existing:
            return
        stamp = now_utc()
        conn.execute(
            """
            INSERT INTO coverage (coverage_id, job_id, start_utc, end_utc, reason, complete)
            VALUES (?, ?, ?, ?, 'stream_loss', 0)
            """,
            (f"gap-{job['job_id']}-{stamp}", job["job_id"], stamp, stamp),
        )
