from __future__ import annotations

import base64
import csv
import io
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from amiugo.agent import answer_analytics, answer_camera_health, answer_question, extract_job_id, wants_analytics
from amiugo.analytics import build_analytics
from amiugo.auth import authenticate, create_session, require_role, user_from_token
from amiugo import db
from amiugo.camera import get_camera, refresh_health, save_source
from amiugo.countjobs import (
    add_camera,
    camera_events,
    camera_preview_path,
    camera_snapshot_path,
    create_job,
    delete_camera,
    get_job,
    job_events as count_job_event_rows,
    job_file,
    list_cameras,
    list_jobs,
    model_status,
    request_cancel,
    save_upload,
    start_runtime,
    stop_runtime,
    update_camera,
    upload_preview_path,
)
from amiugo.countpipe import CountError
from amiugo.linegeom import LineError, line_from_dict
from amiugo.db import connect, row_dict, rows
from amiugo.ledger import summarize_dispatch
from amiugo.media import MediaError, analyze_fixture_clip, preview_frame, probe_media, sha256_file
from amiugo.reference import detect_reference_blobs, sample_reference
from amiugo.seed import CAMERA_ID, LANE_ID, SITE_ID, seed_if_empty

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"

app = FastAPI(title="AMIUGO AI", version="0.1.0")


class LoginBody(BaseModel):
    username: str
    password: str


class ReviewBody(BaseModel):
    event_id: str
    decision: str
    reason: str = Field(min_length=3)
    expected_revision: int
    idempotency_key: str
    corrected_direction: str | None = None


class AskBody(BaseModel):
    question: str
    language: str = "en"
    job_id: str | None = None


class ViewBody(BaseModel):
    job_id: str
    revision: int | None = None


class OpenDispatchBody(BaseModel):
    job_id: str
    expected_units: int | None = None
    lane_id: str = LANE_ID


class SourceBody(BaseModel):
    stream_url: str


class CountingConfigBody(BaseModel):
    object_name: str = Field(min_length=1, max_length=80)
    a_max: float = Field(gt=0.05, lt=0.9)
    b_min: float = Field(gt=0.1, lt=0.95)
    reverse_direction: bool = False
    reference: dict[str, float] | None = None


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def audit(actor: str | None, operation: str, resource: str, result: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO audit (actor, operation, resource, time_utc, result, request_id) VALUES (?, ?, ?, ?, ?, ?)",
            (actor, operation, resource, now_utc(), result, secrets.token_hex(8)),
        )


def current_user(request: Request) -> dict[str, Any]:
    token = request.cookies.get("amiugo_session") or request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    user = user_from_token(token or None)
    if not user:
        raise HTTPException(status_code=401, detail="Missing identity")
    return user


def load_job(job_id: str, user: dict[str, Any]) -> dict[str, Any]:
    with connect() as conn:
        job = row_dict(conn.execute("SELECT * FROM dispatches WHERE job_id = ?", (job_id,)).fetchone())
    if not job or job["site_id"] != user["site_id"]:
        audit(user["user_id"], "dispatch.read", job_id, "denied")
        raise HTTPException(status_code=403, detail="Denied scope")
    return job


def job_events(job_id: str) -> list[dict[str, Any]]:
    with connect() as conn:
        return rows(conn.execute("SELECT * FROM events WHERE job_id = ? ORDER BY occurred_utc, event_id", (job_id,)).fetchall())


def coverage_complete(job_id: str) -> bool:
    with connect() as conn:
        gaps = conn.execute(
            "SELECT COUNT(*) AS n FROM coverage WHERE job_id = ? AND complete = 0",
            (job_id,),
        ).fetchone()["n"]
    return gaps == 0


def dispatch_summary(job_id: str, user: dict[str, Any], revision: int | None = None) -> dict[str, Any]:
    job = load_job(job_id, user)
    if revision is not None and revision != job["revision"]:
        raise HTTPException(status_code=409, detail="Stale revision")
    summary = summarize_dispatch(job, job_events(job_id), coverage_complete(job_id))
    summary["as_of"] = now_utc()
    summary["opened_utc"] = job["opened_utc"]
    summary["closed_utc"] = job["closed_utc"]
    summary["job_status"] = job["status"]
    summary["isolated"] = bool(job["isolated"])
    return summary


def saved_counting_config() -> dict[str, Any]:
    with connect() as conn:
        row = row_dict(conn.execute("SELECT * FROM counting_configs WHERE camera_id = ?", (CAMERA_ID,)).fetchone())
    if not row:
        return {
            "camera_id": CAMERA_ID,
            "object_name": "sack",
            "a_max": 0.38,
            "b_min": 0.62,
            "reverse_direction": False,
            "reference": None,
            "saved": False,
        }
    return {
        "camera_id": CAMERA_ID,
        "object_name": row["object_name"],
        "a_max": row["a_max"],
        "b_min": row["b_min"],
        "reverse_direction": bool(row["reverse_direction"]),
        "reference": json.loads(row["reference_json"]) if row["reference_json"] else None,
        "saved": True,
    }


def detector_for_config(path: Path, reference: dict[str, float] | None):
    if not reference:
        return None, "fixture-blob"
    sample = sample_reference(preview_frame(path), reference)
    return (lambda image, sample=sample: detect_reference_blobs(image, sample)), "reference-match"


def apply_direction(events: list[dict[str, Any]], reverse: bool) -> list[dict[str, Any]]:
    if not reverse:
        return events
    swapped = []
    for event in events:
        item = dict(event)
        item["direction"] = "unload" if event["direction"] == "load" else "load"
        swapped.append(item)
    return swapped


def motion_report(job_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        return row_dict(conn.execute("SELECT * FROM motion_reports WHERE job_id = ?", (job_id,)).fetchone())


def dispatch_analytics(job_id: str, user: dict[str, Any]) -> dict[str, Any]:
    job = load_job(job_id, user)
    analytics = build_analytics(job, job_events(job_id), coverage_complete(job_id), motion_report(job_id))
    analytics["summary"]["as_of"] = now_utc()
    analytics["summary"]["opened_utc"] = job["opened_utc"]
    analytics["summary"]["closed_utc"] = job["closed_utc"]
    analytics["summary"]["job_status"] = job["status"]
    analytics["summary"]["isolated"] = bool(job["isolated"])
    return analytics


@app.on_event("startup")
def startup() -> None:
    seed_if_empty()
    start_runtime()


@app.on_event("shutdown")
def shutdown() -> None:
    stop_runtime()


@app.get("/health/ready")
def health() -> dict[str, str]:
    return {"status": "ready", "product": "AMIUGO AI"}


@app.post("/v1/login")
def login(body: LoginBody) -> JSONResponse:
    user = authenticate(body.username, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_session(user["user_id"])
    response = JSONResponse(
        {
            "username": user["username"],
            "role": user["role"],
            "site_id": user["site_id"],
            "evidence_grant": bool(user["evidence_grant"]),
        }
    )
    response.set_cookie("amiugo_session", token, httponly=True, samesite="lax")
    audit(user["user_id"], "login", user["username"], "ok")
    return response


@app.post("/v1/logout")
def logout(request: Request) -> JSONResponse:
    token = request.cookies.get("amiugo_session")
    if token:
        with connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    response = JSONResponse({"ok": True})
    response.delete_cookie("amiugo_session")
    return response


@app.get("/v1/me")
def me(request: Request) -> dict[str, Any]:
    user = current_user(request)
    return {
        "username": user["username"],
        "role": user["role"],
        "site_id": user["site_id"],
        "evidence_grant": bool(user["evidence_grant"]),
    }


@app.get("/v1/dispatches")
def list_dispatches(request: Request) -> dict[str, Any]:
    user = current_user(request)
    with connect() as conn:
        jobs = rows(
            conn.execute(
                "SELECT * FROM dispatches WHERE site_id = ? ORDER BY opened_utc DESC",
                (user["site_id"],),
            ).fetchall()
        )
    return {
        "items": [summarize_dispatch(job, job_events(job["job_id"]), coverage_complete(job["job_id"])) for job in jobs]
    }


@app.post("/v1/dispatches")
def open_dispatch(body: OpenDispatchBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "operator"):
        raise HTTPException(status_code=403, detail="Denied scope")
    job_id = body.job_id.strip().upper()
    if not job_id:
        raise HTTPException(status_code=422, detail="Invalid filters")
    health = refresh_health(CAMERA_ID, user["site_id"])
    if not health or health["health"] != "healthy":
        raise HTTPException(status_code=422, detail="Camera is not healthy enough to open a dispatch")
    with connect() as conn:
        existing = conn.execute("SELECT job_id FROM dispatches WHERE job_id = ?", (job_id,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="Dispatch already exists")
        overlap = conn.execute(
            """
            SELECT job_id FROM dispatches
            WHERE lane_id = ? AND site_id = ? AND closed_utc IS NULL AND isolated = 0
            """,
            (body.lane_id, user["site_id"]),
        ).fetchone()
        if overlap:
            raise HTTPException(status_code=409, detail="This lane already has an open dispatch")
        opened = now_utc()
        conn.execute(
            """
            INSERT INTO dispatches (
                job_id, site_id, lane_id, camera_id, expected_units, unit_type,
                opened_utc, closed_utc, status, revision, illustrative, isolated
            ) VALUES (?, ?, ?, ?, ?, 'bag', ?, NULL, 'open', 1, 0, 0)
            """,
            (job_id, user["site_id"], body.lane_id, CAMERA_ID, body.expected_units, opened),
        )
        conn.execute(
            """
            INSERT INTO coverage (coverage_id, job_id, start_utc, end_utc, reason, complete)
            VALUES (?, ?, ?, ?, 'open', 1)
            """,
            (f"cov-{job_id}", job_id, opened, opened),
        )
    audit(user["user_id"], "dispatch.open", job_id, "ok")
    return dispatch_summary(job_id, user)


@app.post("/v1/dispatches/{job_id}/close")
def close_dispatch(job_id: str, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "operator"):
        raise HTTPException(status_code=403, detail="Denied scope")
    job = load_job(job_id, user)
    if job["isolated"]:
        raise HTTPException(status_code=422, detail="Replay jobs are already isolated")
    if job["closed_utc"]:
        return dispatch_summary(job_id, user)
    with connect() as conn:
        conn.execute(
            "UPDATE dispatches SET closed_utc = ?, status = 'closed', revision = revision + 1 WHERE job_id = ?",
            (now_utc(), job_id),
        )
    audit(user["user_id"], "dispatch.close", job_id, "ok")
    return dispatch_summary(job_id, user)


@app.get("/v1/dispatches/{job_id}")
def get_dispatch(job_id: str, request: Request, revision: int | None = None) -> dict[str, Any]:
    user = current_user(request)
    return dispatch_summary(job_id, user, revision)


@app.get("/v1/dispatches/{job_id}/analytics")
def get_analytics(job_id: str, request: Request) -> dict[str, Any]:
    user = current_user(request)
    analytics = dispatch_analytics(job_id, user)
    audit(user["user_id"], "analytics.read", job_id, "ok")
    return analytics


@app.get("/v1/cameras/{camera_id}/health")
def camera_health(camera_id: str, request: Request) -> dict[str, Any]:
    user = current_user(request)
    camera = get_camera(camera_id, user["site_id"])
    if not camera:
        audit(user["user_id"], "camera.health", camera_id, "denied")
        raise HTTPException(status_code=403, detail="Denied scope")
    health = refresh_health(camera_id, user["site_id"])
    assert health is not None
    return health


@app.post("/v1/cameras/{camera_id}/source")
def set_camera_source(camera_id: str, body: SourceBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Denied scope")
    try:
        health = save_source(camera_id, user["site_id"], body.stream_url)
    except KeyError as exc:
        raise HTTPException(status_code=403, detail="Denied scope") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    audit(user["user_id"], "camera.source", camera_id, health["health"])
    return health


@app.get("/v1/events")
def list_events(
    request: Request,
    job_id: str,
    direction: str | None = None,
    state: str | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    user = current_user(request)
    load_job(job_id, user)
    events = job_events(job_id)
    if direction:
        events = [e for e in events if e["effective_direction"] == direction]
    if state:
        events = [e for e in events if e["effective_state"] == state]
    start = 0
    if cursor:
        ids = [e["event_id"] for e in events]
        if cursor in ids:
            start = ids.index(cursor) + 1
    page = events[start : start + 100]
    next_cursor = page[-1]["event_id"] if start + 100 < len(events) else None
    return {"items": page, "next_cursor": next_cursor, "total": len(events)}


@app.get("/v1/clips/{clip_id}")
def get_clip(clip_id: str, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not user["evidence_grant"]:
        audit(user["user_id"], "clip.read", clip_id, "denied")
        raise HTTPException(status_code=403, detail="Denied scope")
    with connect() as conn:
        clip = row_dict(conn.execute("SELECT * FROM clips WHERE clip_id = ?", (clip_id,)).fetchone())
        event = None
        if clip and clip["event_id"]:
            event = row_dict(conn.execute("SELECT * FROM events WHERE event_id = ?", (clip["event_id"],)).fetchone())
    if not clip or not event:
        raise HTTPException(status_code=403, detail="Denied scope")
    load_job(event["job_id"], user)
    audit(user["user_id"], "clip.read", clip_id, clip["status"])
    return {"clip_id": clip_id, "status": clip["status"], "event_id": clip["event_id"]}


@app.post("/v1/reviews")
def review_event(body: ReviewBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "supervisor"):
        raise HTTPException(status_code=403, detail="Denied scope")
    if body.decision not in {"confirm", "reject", "correct"}:
        raise HTTPException(status_code=422, detail="Invalid filters")
    with connect() as conn:
        existing = row_dict(
            conn.execute("SELECT * FROM reviews WHERE idempotency_key = ?", (body.idempotency_key,)).fetchone()
        )
        if existing:
            event = row_dict(conn.execute("SELECT * FROM events WHERE event_id = ?", (existing["event_id"],)).fetchone())
            return dispatch_summary(event["job_id"], user)
        event = row_dict(conn.execute("SELECT * FROM events WHERE event_id = ?", (body.event_id,)).fetchone())
        if not event:
            raise HTTPException(status_code=403, detail="Denied scope")
        job = load_job(event["job_id"], user)
        if job["revision"] != body.expected_revision:
            raise HTTPException(status_code=409, detail="Stale revision")
        new_state = event["effective_state"]
        new_direction = event["effective_direction"]
        if body.decision == "confirm":
            new_state = "confirmed"
        elif body.decision == "reject":
            new_state = "rejected"
        elif body.decision == "correct":
            if body.corrected_direction not in {"load", "unload"}:
                raise HTTPException(status_code=422, detail="Invalid filters")
            new_state = "confirmed"
            new_direction = body.corrected_direction
        conn.execute(
            """
            UPDATE events SET effective_state = ?, effective_direction = ? WHERE event_id = ?
            """,
            (new_state, new_direction, body.event_id),
        )
        conn.execute(
            """
            INSERT INTO reviews (
                decision_id, event_id, prior_revision, decision, corrected_direction,
                reason, actor_id, decided_utc, idempotency_key
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                body.event_id,
                job["revision"],
                body.decision,
                body.corrected_direction,
                body.reason,
                user["user_id"],
                now_utc(),
                body.idempotency_key,
            ),
        )
        conn.execute("UPDATE dispatches SET revision = revision + 1 WHERE job_id = ?", (job["job_id"],))
    audit(user["user_id"], "review.write", body.event_id, body.decision)
    return dispatch_summary(job["job_id"], user)


@app.post("/v1/views")
def create_view(body: ViewBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    summary = dispatch_summary(body.job_id, user, body.revision)
    view_id = secrets.token_urlsafe(16)
    expires = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    with connect() as conn:
        conn.execute(
            "INSERT INTO views (view_id, user_id, job_id, revision, expires_utc) VALUES (?, ?, ?, ?, ?)",
            (view_id, user["user_id"], body.job_id, summary["revision"], expires),
        )
    return {"view_id": view_id, "job_id": body.job_id, "revision": summary["revision"], "expires_utc": expires}


@app.get("/v1/views/{view_id}")
def redeem_view(view_id: str, request: Request) -> dict[str, Any]:
    user = current_user(request)
    with connect() as conn:
        view = row_dict(conn.execute("SELECT * FROM views WHERE view_id = ?", (view_id,)).fetchone())
    if not view or view["user_id"] != user["user_id"] or view["expires_utc"] <= now_utc():
        raise HTTPException(status_code=403, detail="Denied scope")
    return dispatch_summary(view["job_id"], user)


@app.get("/v1/dispatches/{job_id}/export.csv")
def export_csv(job_id: str, request: Request) -> StreamingResponse:
    user = current_user(request)
    if not require_role(user, "supervisor"):
        raise HTTPException(status_code=403, detail="Denied scope")
    summary = dispatch_summary(job_id, user)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["job_id", "revision", "event_id", "direction", "state", "occurred_utc", "reason"])
    for event in job_events(job_id):
        writer.writerow(
            [
                job_id,
                summary["revision"],
                event["event_id"],
                event["effective_direction"],
                event["effective_state"],
                event["occurred_utc"],
                event["reason"] or "",
            ]
        )
    audit(user["user_id"], "export.csv", job_id, "ok")
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{job_id}.csv"'},
    )


@app.post("/v1/agent/ask")
def ask_agent(body: AskBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    question = body.question.lower()
    if "camera" in question or "கேமரா" in body.question:
        camera = get_camera(CAMERA_ID, user["site_id"])
        if not camera:
            return answer_question(body.question, body.language, None, False)
        health = refresh_health(CAMERA_ID, user["site_id"])
        return answer_camera_health(body.language, health or camera)
    job_id = (body.job_id or extract_job_id(body.question) or "").upper() or None
    if not job_id:
        return answer_question(body.question, body.language, None, True)
    try:
        summary = dispatch_summary(job_id, user)
        analytics = dispatch_analytics(job_id, user)
    except HTTPException as exc:
        if exc.status_code == 403:
            return answer_question(body.question, body.language, None, False)
        raise
    if wants_analytics(body.question):
        result = answer_analytics(body.language, analytics, True)
    else:
        result = answer_question(body.question, body.language, summary, True)
    view = create_view(ViewBody(job_id=job_id, revision=summary["revision"]), request)
    result["open_report"] = view
    return result


@app.post("/v1/recordings/import")
async def import_recording(
    request: Request,
    file: UploadFile = File(...),
    start_time: str = Form(...),
    time_zone: str = Form("Asia/Kolkata"),
    dispatch_ref: str = Form("REPLAY"),
) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "operator"):
        raise HTTPException(status_code=403, detail="Denied scope")
    if not start_time or not time_zone:
        raise HTTPException(status_code=422, detail="Start time and site time zone are required")
    suffix = Path(file.filename or "clip.mp4").suffix.lower() or ".mp4"
    dest = db.UPLOAD_DIR / f"{uuid.uuid4()}{suffix}"
    dest.write_bytes(await file.read())
    try:
        probe = probe_media(dest)
        digest = sha256_file(dest)
    except MediaError as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    with connect() as conn:
        existing = row_dict(conn.execute("SELECT * FROM runs WHERE source_hash = ?", (digest,)).fetchone())
    if existing:
        return {
            "duplicate": True,
            "run_id": existing["run_id"],
            "job_id": existing["job_id"],
            "summary": dispatch_summary(existing["job_id"], user),
        }

    config = saved_counting_config()
    detector, detector_name = detector_for_config(dest, config["reference"] if config["saved"] else None)
    analysis = analyze_fixture_clip(dest, detector=detector, a_max=config["a_max"], b_min=config["b_min"])
    analysis["events"] = apply_direction(analysis["events"], config["reverse_direction"])
    job_id = f"R-{digest[:8].upper()}"
    run_id = f"run-{digest[:8]}"
    opened = datetime.now(timezone.utc).isoformat()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO dispatches (
                job_id, site_id, lane_id, camera_id, expected_units, unit_type,
                opened_utc, closed_utc, status, revision, illustrative, isolated
            ) VALUES (?, ?, ?, ?, NULL, 'bag', ?, ?, 'replay', 1, 0, 1)
            """,
            (job_id, SITE_ID, LANE_ID, CAMERA_ID, opened, opened),
        )
        conn.execute(
            """
            INSERT INTO runs (run_id, job_id, camera_id, source_hash, source_name, start_utc, end_utc, isolated, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, 'complete')
            """,
            (run_id, job_id, CAMERA_ID, digest, file.filename, start_time, start_time),
        )
        conn.execute(
            """
            INSERT INTO coverage (coverage_id, job_id, start_utc, end_utc, reason, complete)
            VALUES (?, ?, ?, ?, 'replay', 1)
            """,
            (f"cov-{digest[:8]}", job_id, start_time, start_time),
        )
        conn.execute(
            """
            INSERT INTO motion_reports (
                job_id, observation_count, track_count, turnbacks, detector, note
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                analysis["observation_count"],
                analysis["track_count"],
                analysis["turnbacks"],
                detector_name,
                "Replay is isolated from live dispatch totals. The selected detector is not a site-validated bag model.",
            ),
        )
        for index, event in enumerate(analysis["events"], start=1):
            conn.execute(
                """
                INSERT INTO events (
                    event_id, job_id, run_id, camera_id, track_key, crossing_seq, direction,
                    occurred_utc, confidence, initial_state, clip_id, effective_state,
                    effective_direction, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0.8, ?, NULL, ?, ?, ?)
                """,
                (
                    f"{job_id}-E{index:03d}",
                    job_id,
                    run_id,
                    CAMERA_ID,
                    event["track_id"] or f"trk-{index}",
                    event["crossing_seq"],
                    event["direction"],
                    opened,
                    event["state"],
                    event["state"],
                    event["direction"],
                    event["reason"],
                ),
            )
    audit(user["user_id"], "recording.import", job_id, "ok")
    return {
        "duplicate": False,
        "run_id": run_id,
        "job_id": job_id,
        "probe": probe,
        "detector": detector_name,
        "note": "Replay is isolated from live dispatch totals. The selected detector is not a site-validated bag model.",
        "summary": dispatch_summary(job_id, user),
        "analytics": dispatch_analytics(job_id, user),
        "dispatch_ref": dispatch_ref,
    }


def _saved_upload(file_bytes: bytes, filename: str) -> Path:
    suffix = Path(filename or "clip.mp4").suffix.lower() or ".mp4"
    dest = db.UPLOAD_DIR / f"{uuid.uuid4()}{suffix}"
    dest.write_bytes(file_bytes)
    return dest


def _frame_data_url(image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=80)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def _validate_reference(reference: dict[str, float] | None) -> dict[str, float] | None:
    if not reference:
        return None
    try:
        box = {key: float(reference[key]) for key in ("x", "y", "w", "h")}
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Draw a box around the object before saving.") from exc
    if box["w"] <= 0.01 or box["h"] <= 0.01:
        raise HTTPException(status_code=422, detail="Draw a larger box around the object.")
    return box


@app.get("/v1/setup/config")
def get_counting_config(request: Request) -> dict[str, Any]:
    current_user(request)
    return saved_counting_config()


@app.post("/v1/setup/config")
def save_counting_config(body: CountingConfigBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "operator"):
        raise HTTPException(status_code=403, detail="Denied scope")
    if body.b_min <= body.a_max + 0.05:
        raise HTTPException(status_code=422, detail="The counting gate needs a warehouse side and a truck side.")
    reference = _validate_reference(body.reference)
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO counting_configs (
                camera_id, object_name, a_max, b_min, reverse_direction, reference_json, updated_utc
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(camera_id) DO UPDATE SET
                object_name = excluded.object_name,
                a_max = excluded.a_max,
                b_min = excluded.b_min,
                reverse_direction = excluded.reverse_direction,
                reference_json = excluded.reference_json,
                updated_utc = excluded.updated_utc
            """,
            (
                CAMERA_ID,
                body.object_name.strip(),
                body.a_max,
                body.b_min,
                1 if body.reverse_direction else 0,
                json.dumps(reference) if reference else None,
                now_utc(),
            ),
        )
    audit(user["user_id"], "setup.config", CAMERA_ID, "ok")
    return get_counting_config(request)


@app.post("/v1/setup/preview")
async def preview_recording(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "operator"):
        raise HTTPException(status_code=403, detail="Denied scope")
    dest = _saved_upload(await file.read(), file.filename or "clip.mp4")
    try:
        probe = probe_media(dest)
        frame = preview_frame(dest)
    except MediaError as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "preview_id": dest.name,
        "probe": probe,
        "frame": _frame_data_url(frame),
        "note": "Pause on a clear frame, draw the object, then set the counting gate.",
    }


@app.post("/v1/setup/test")
async def test_counting(
    request: Request,
    file: UploadFile = File(...),
    object_name: str = Form("sack"),
    a_max: float = Form(0.38),
    b_min: float = Form(0.62),
    reverse_direction: bool = Form(False),
    reference_json: str = Form(""),
) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "operator"):
        raise HTTPException(status_code=403, detail="Denied scope")
    if b_min <= a_max + 0.05:
        raise HTTPException(status_code=422, detail="The counting gate needs a warehouse side and a truck side.")
    dest = _saved_upload(await file.read(), file.filename or "clip.mp4")
    try:
        detector = None
        detector_name = "fixture-blob"
        if reference_json:
            box = _validate_reference(json.loads(reference_json))
            detector, detector_name = detector_for_config(dest, box)
        analysis = analyze_fixture_clip(dest, detector=detector, a_max=a_max, b_min=b_min)
        analysis["events"] = apply_direction(analysis["events"], reverse_direction)
    except (MediaError, ValueError, json.JSONDecodeError, HTTPException) as exc:
        dest.unlink(missing_ok=True)
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    confirmed = [event for event in analysis["events"] if event["state"] == "confirmed"]
    loaded = sum(1 for event in confirmed if event["direction"] == "load")
    unloaded = sum(1 for event in confirmed if event["direction"] == "unload")
    pending = sum(1 for event in analysis["events"] if event["state"] == "pending")
    audit(user["user_id"], "setup.test", object_name, "ok")
    return {
        "isolated": True,
        "object_name": object_name,
        "detector": detector_name,
        "note": "Test counts stay isolated from production totals. Reference matching is not a site-validated model.",
        "loaded": loaded,
        "unloaded": unloaded,
        "net": loaded - unloaded,
        "reverse_direction": reverse_direction,
        "pending": pending,
        "turnbacks": analysis["turnbacks"],
        "observation_count": analysis["observation_count"],
        "track_count": analysis["track_count"],
        "events": analysis["events"],
        "warning": (
            "No matching objects were found. Draw a box that covers the object, then test again."
            if analysis["observation_count"] == 0
            else None
        ),
    }


class CountLineBody(BaseModel):
    ax: float = Field(ge=0, le=1)
    ay: float = Field(ge=0, le=1)
    bx: float = Field(ge=0, le=1)
    by: float = Field(ge=0, le=1)
    direction: str = Field("positive", pattern="^(positive|negative|both)$")


class CountJobBody(BaseModel):
    upload_id: str
    line: CountLineBody
    annotate: bool = True


class LiveCameraBody(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=8, max_length=500)
    line: CountLineBody | None = None
    enabled: bool = True


class LiveCameraPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    url: str | None = Field(None, min_length=8, max_length=500)
    line: CountLineBody | None = None
    enabled: bool | None = None


def _count_error(exc: Exception) -> HTTPException:
    message = str(exc)
    status = 404 if "not found" in message.lower() or "not available" in message.lower() or "no frame" in message.lower() else 422
    return HTTPException(status_code=status, detail=message)


def _require_count_write(request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "operator"):
        raise HTTPException(status_code=403, detail="Denied scope")
    return user


@app.get("/v1/count/model")
def count_model(request: Request) -> dict[str, Any]:
    current_user(request)
    return model_status()


@app.post("/v1/count/uploads")
async def count_upload(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    user = _require_count_write(request)
    try:
        saved = save_upload(await file.read(), file.filename or "video.mp4")
    except CountError as exc:
        raise _count_error(exc) from exc
    audit(user["user_id"], "count.upload", saved["upload_id"], "ok")
    return saved


@app.get("/v1/count/uploads/{upload_id}/preview.jpg")
def count_upload_preview(upload_id: str, request: Request) -> FileResponse:
    current_user(request)
    try:
        path = upload_preview_path(upload_id)
    except CountError as exc:
        raise _count_error(exc) from exc
    return FileResponse(path, media_type="image/jpeg")


@app.post("/v1/count/jobs")
def count_submit(body: CountJobBody, request: Request) -> dict[str, Any]:
    user = _require_count_write(request)
    try:
        job = create_job(body.upload_id, line_from_dict(body.line.model_dump()), body.annotate)
    except (CountError, LineError) as exc:
        raise _count_error(exc) from exc
    audit(user["user_id"], "count.job", job["job_id"], "ok")
    return job


@app.get("/v1/count/jobs")
def count_jobs(request: Request) -> list[dict[str, Any]]:
    current_user(request)
    return list_jobs()


@app.get("/v1/count/jobs/{job_id}")
def count_job(job_id: str, request: Request) -> dict[str, Any]:
    current_user(request)
    try:
        return get_job(job_id)
    except CountError as exc:
        raise _count_error(exc) from exc


@app.post("/v1/count/jobs/{job_id}/cancel")
def count_cancel(job_id: str, request: Request) -> dict[str, Any]:
    user = _require_count_write(request)
    try:
        job = request_cancel(job_id)
    except CountError as exc:
        raise _count_error(exc) from exc
    audit(user["user_id"], "count.cancel", job_id, "ok")
    return job


@app.get("/v1/count/jobs/{job_id}/events")
def count_job_events(job_id: str, request: Request) -> list[dict[str, Any]]:
    current_user(request)
    try:
        return count_job_event_rows(job_id)
    except CountError as exc:
        raise _count_error(exc) from exc


@app.get("/v1/count/jobs/{job_id}/files/{name:path}")
def count_job_file(job_id: str, name: str, request: Request) -> FileResponse:
    current_user(request)
    try:
        path = job_file(job_id, name)
    except CountError as exc:
        raise _count_error(exc) from exc
    media = {".mp4": "video/mp4", ".csv": "text/csv", ".json": "application/json", ".jpg": "image/jpeg"}
    return FileResponse(path, media_type=media.get(path.suffix, "application/octet-stream"))


@app.get("/v1/count/cameras")
def count_cameras(request: Request) -> list[dict[str, Any]]:
    current_user(request)
    return list_cameras()


@app.post("/v1/count/cameras")
def count_add_camera(body: LiveCameraBody, request: Request) -> dict[str, Any]:
    user = _require_count_write(request)
    try:
        line = line_from_dict(body.line.model_dump()) if body.line else None
        camera = add_camera(body.name, body.url, line, body.enabled)
    except (CountError, LineError) as exc:
        raise _count_error(exc) from exc
    audit(user["user_id"], "count.camera.add", camera["camera_id"], "ok")
    return camera


@app.patch("/v1/count/cameras/{camera_id}")
def count_patch_camera(camera_id: str, body: LiveCameraPatch, request: Request) -> dict[str, Any]:
    user = _require_count_write(request)
    fields: dict[str, Any] = {}
    if body.name is not None:
        fields["name"] = body.name
    if body.url is not None:
        fields["url"] = body.url
    if body.line is not None:
        fields["line"] = line_from_dict(body.line.model_dump())
    if body.enabled is not None:
        fields["enabled"] = body.enabled
    try:
        camera = update_camera(camera_id, **fields)
    except (CountError, LineError) as exc:
        raise _count_error(exc) from exc
    audit(user["user_id"], "count.camera.update", camera_id, "ok")
    return camera


@app.delete("/v1/count/cameras/{camera_id}")
def count_delete_camera(camera_id: str, request: Request) -> dict[str, str]:
    user = _require_count_write(request)
    try:
        delete_camera(camera_id)
    except CountError as exc:
        raise _count_error(exc) from exc
    audit(user["user_id"], "count.camera.delete", camera_id, "ok")
    return {"ok": "deleted"}


@app.get("/v1/count/cameras/{camera_id}/preview.jpg")
def count_camera_preview(camera_id: str, request: Request) -> FileResponse:
    current_user(request)
    try:
        path = camera_preview_path(camera_id)
    except CountError as exc:
        raise _count_error(exc) from exc
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/v1/count/cameras/{camera_id}/live.mjpeg")
async def count_camera_live(camera_id: str, request: Request) -> StreamingResponse:
    current_user(request)

    async def frames():
        import asyncio

        last = 0.0
        for _ in range(300):
            if await request.is_disconnected():
                break
            try:
                path = camera_preview_path(camera_id)
                mtime = path.stat().st_mtime
                if mtime != last:
                    last = mtime
                    data = path.read_bytes()
                    yield (
                        b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                        + str(len(data)).encode()
                        + b"\r\n\r\n"
                        + data
                        + b"\r\n"
                    )
            except CountError:
                pass
            await asyncio.sleep(0.2)

    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.get("/v1/count/cameras/{camera_id}/events")
def count_camera_events(camera_id: str, request: Request) -> list[dict[str, Any]]:
    current_user(request)
    try:
        return camera_events(camera_id)
    except CountError as exc:
        raise _count_error(exc) from exc


@app.get("/v1/count/cameras/{camera_id}/snapshots/{name}")
def count_camera_snapshot(camera_id: str, name: str, request: Request) -> FileResponse:
    current_user(request)
    try:
        path = camera_snapshot_path(camera_id, name)
    except CountError as exc:
        raise _count_error(exc) from exc
    return FileResponse(path, media_type="image/jpeg")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
