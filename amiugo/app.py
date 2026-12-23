from __future__ import annotations

import csv
import io
import secrets
import uuid
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from amiugo.agent import answer_camera_health, answer_question, extract_job_id
from amiugo.auth import authenticate, create_session, require_role, user_from_token
from amiugo import db
from amiugo.camera import get_camera, refresh_health, save_source
from amiugo.db import connect, row_dict, rows
from amiugo.ledger import summarize_dispatch
from amiugo.media import MediaError, analyze_fixture_clip, probe_media, sha256_file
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
    view: str = "dispatch"
    filters: dict[str, Any] | None = None


class OpenDispatchBody(BaseModel):
    job_id: str
    expected_units: int | None = None
    lane_id: str = LANE_ID


class SourceBody(BaseModel):
    stream_url: str


class FlagBody(BaseModel):
    reason: str = Field(min_length=3)


class VarianceBody(BaseModel):
    reason: str = Field(min_length=3)
    expected_revision: int


class SignOffBody(BaseModel):
    expected_revision: int


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def shift_for(occurred_utc: str, time_zone: str = "Asia/Kolkata") -> str:
    stamp = datetime.fromisoformat(str(occurred_utc).replace("Z", "+00:00"))
    hour = stamp.astimezone(ZoneInfo(time_zone)).hour
    if 6 <= hour < 14:
        return "morning"
    if 14 <= hour < 22:
        return "afternoon"
    return "night"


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
        events = rows(
            conn.execute(
                """
                SELECT e.*, c.status AS evidence_status, c.expiry_utc AS evidence_expiry
                FROM events e
                LEFT JOIN clips c ON c.clip_id = e.clip_id OR c.event_id = e.event_id
                WHERE e.job_id = ?
                ORDER BY e.occurred_utc, e.event_id
                """,
                (job_id,),
            ).fetchall()
        )
    for event in events:
        event["evidence_status"] = event.get("evidence_status") or "missing"
    return events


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
    summary["signed_off_utc"] = job.get("signed_off_utc")
    summary["signed_off_by"] = job.get("signed_off_by")
    with connect() as conn:
        run = row_dict(
            conn.execute(
                "SELECT manual_loaded, manual_unloaded FROM runs WHERE job_id = ? ORDER BY start_utc DESC",
                (job_id,),
            ).fetchone()
        )
    if run and run.get("manual_loaded") is not None:
        summary["manual_loaded"] = run["manual_loaded"]
        summary["manual_unloaded"] = run["manual_unloaded"]
        summary["manual_net"] = run["manual_loaded"] - (run["manual_unloaded"] or 0)
        summary["manual_difference"] = summary["net"] - summary["manual_net"]
    return summary


@app.on_event("startup")
def startup() -> None:
    seed_if_empty()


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
    summary = dispatch_summary(job_id, user)
    decision = summary["close_decision"]
    with connect() as conn:
        conn.execute(
            """
            UPDATE dispatches
            SET closed_utc = ?, status = ?, revision = revision + 1
            WHERE job_id = ?
            """,
            (now_utc(), decision, job_id),
        )
    audit(user["user_id"], "dispatch.close", job_id, decision)
    return dispatch_summary(job_id, user)


@app.post("/v1/dispatches/{job_id}/variance")
def document_variance(job_id: str, body: VarianceBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "supervisor"):
        raise HTTPException(status_code=403, detail="Denied scope")
    job = load_job(job_id, user)
    if job["revision"] != body.expected_revision:
        raise HTTPException(status_code=409, detail="Stale revision")
    if not job["closed_utc"]:
        raise HTTPException(status_code=422, detail="Close the dispatch before recording a variance")
    summary = dispatch_summary(job_id, user)
    if summary["close_decision"] != "difference":
        raise HTTPException(status_code=422, detail="A documented variance is only for a closed count difference")
    with connect() as conn:
        conn.execute(
            """
            UPDATE dispatches
            SET documented_variance = ?, variance_reason = ?, revision = revision + 1
            WHERE job_id = ?
            """,
            (summary["variance"], body.reason, job_id),
        )
    audit(user["user_id"], "dispatch.variance", job_id, "ok")
    return dispatch_summary(job_id, user)


@app.post("/v1/dispatches/{job_id}/sign-off")
def sign_off_dispatch(job_id: str, body: SignOffBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "supervisor"):
        raise HTTPException(status_code=403, detail="Denied scope")
    job = load_job(job_id, user)
    if job["revision"] != body.expected_revision:
        raise HTTPException(status_code=409, detail="Stale revision")
    if not job["closed_utc"]:
        raise HTTPException(status_code=422, detail="Close the dispatch before sign-off")
    summary = dispatch_summary(job_id, user)
    if summary["close_decision"] == "incomplete":
        raise HTTPException(status_code=422, detail="Pending reviews or incomplete coverage block sign-off")
    if summary["close_decision"] == "difference" and job.get("documented_variance") is None:
        raise HTTPException(status_code=422, detail="Record a documented variance before sign-off")
    with connect() as conn:
        conn.execute(
            """
            UPDATE dispatches
            SET signed_off_utc = ?, signed_off_by = ?, status = 'signed_off', revision = revision + 1
            WHERE job_id = ?
            """,
            (now_utc(), user["user_id"], job_id),
        )
    audit(user["user_id"], "dispatch.signoff", job_id, "ok")
    return dispatch_summary(job_id, user)


@app.get("/v1/dispatches/{job_id}")
def get_dispatch(job_id: str, request: Request, revision: int | None = None) -> dict[str, Any]:
    user = current_user(request)
    return dispatch_summary(job_id, user, revision)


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
    date: str | None = None,
    reason: str | None = None,
    camera_id: str | None = None,
    shift: str | None = None,
    flagged: bool | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    user = current_user(request)
    load_job(job_id, user)
    events = job_events(job_id)
    if direction:
        events = [e for e in events if e["effective_direction"] == direction]
    if state:
        events = [e for e in events if e["effective_state"] == state]
    if date:
        events = [e for e in events if str(e["occurred_utc"]).startswith(date)]
    if reason:
        events = [e for e in events if (e.get("reason") or "crossing") == reason]
    if camera_id:
        events = [e for e in events if e["camera_id"] == camera_id]
    if shift:
        events = [e for e in events if shift_for(e["occurred_utc"]) == shift]
    if flagged is True:
        events = [e for e in events if e.get("flagged")]
    if flagged is False:
        events = [e for e in events if not e.get("flagged")]
    start = 0
    if cursor:
        ids = [e["event_id"] for e in events]
        if cursor in ids:
            start = ids.index(cursor) + 1
    page = events[start : start + 100]
    next_cursor = page[-1]["event_id"] if start + 100 < len(events) else None
    return {
        "items": page,
        "next_cursor": next_cursor,
        "total": len(events),
        "filters": {
            "job_id": job_id,
            "direction": direction,
            "state": state,
            "date": date,
            "reason": reason,
            "camera_id": camera_id,
            "shift": shift,
            "flagged": flagged,
        },
    }


@app.get("/v1/events/{event_id}")
def get_event(event_id: str, request: Request) -> dict[str, Any]:
    user = current_user(request)
    with connect() as conn:
        event = row_dict(conn.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone())
    if not event:
        raise HTTPException(status_code=403, detail="Denied scope")
    load_job(event["job_id"], user)
    events = job_events(event["job_id"])
    current = next(item for item in events if item["event_id"] == event_id)
    index = events.index(current)
    with connect() as conn:
        reviews = rows(
            conn.execute(
                "SELECT decision, corrected_direction, reason, actor_id, decided_utc, prior_revision FROM reviews WHERE event_id = ? ORDER BY decided_utc",
                (event_id,),
            ).fetchall()
        )
    clip = None
    if current.get("clip_id"):
        with connect() as conn:
            clip = row_dict(conn.execute("SELECT clip_id, status, expiry_utc FROM clips WHERE clip_id = ?", (current["clip_id"],)).fetchone())
        if clip and clip.get("expiry_utc") and clip["expiry_utc"] <= now_utc():
            clip["status"] = "expired"
    audit(user["user_id"], "event.read", event_id, "ok")
    return {
        "event": current,
        "previous": events[index - 1] if index else None,
        "next": events[index + 1] if index + 1 < len(events) else None,
        "reviews": reviews,
        "clip": clip,
        "evidence_access": bool(user["evidence_grant"]),
        "filters_kept": True,
    }


@app.post("/v1/events/{event_id}/flag")
def flag_event(event_id: str, body: FlagBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "operator"):
        raise HTTPException(status_code=403, detail="Denied scope")
    with connect() as conn:
        event = row_dict(conn.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone())
    if not event:
        raise HTTPException(status_code=403, detail="Denied scope")
    load_job(event["job_id"], user)
    with connect() as conn:
        conn.execute(
            "UPDATE events SET flagged = 1, flag_reason = ? WHERE event_id = ?",
            (body.reason, event_id),
        )
    audit(user["user_id"], "event.flag", event_id, "ok")
    return get_event(event_id, request)


@app.get("/v1/dispatches/{job_id}/coverage")
def dispatch_coverage(job_id: str, request: Request) -> dict[str, Any]:
    user = current_user(request)
    load_job(job_id, user)
    with connect() as conn:
        items = rows(
            conn.execute(
                "SELECT coverage_id, start_utc, end_utc, reason, complete FROM coverage WHERE job_id = ? ORDER BY start_utc",
                (job_id,),
            ).fetchall()
        )
    return {"job_id": job_id, "items": items, "complete": coverage_complete(job_id)}


@app.get("/v1/audit")
def list_audit(request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "supervisor"):
        raise HTTPException(status_code=403, detail="Denied scope")
    with connect() as conn:
        items = rows(
            conn.execute(
                "SELECT actor, operation, resource, time_utc, result FROM audit ORDER BY id DESC LIMIT 50"
            ).fetchall()
        )
    return {"items": items}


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
    status = clip["status"]
    if clip.get("expiry_utc") and clip["expiry_utc"] <= now_utc():
        status = "expired"
    if status in {"unavailable", "expired", "missing"}:
        audit(user["user_id"], "clip.read", clip_id, status)
        return {"clip_id": clip_id, "status": "unavailable" if status == "missing" else status, "event_id": clip["event_id"]}
    audit(user["user_id"], "clip.read", clip_id, status)
    return {"clip_id": clip_id, "status": status, "event_id": clip["event_id"]}


@app.post("/v1/clips/{clip_id}/expire")
def expire_clip(clip_id: str, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Denied scope")
    with connect() as conn:
        clip = row_dict(conn.execute("SELECT * FROM clips WHERE clip_id = ?", (clip_id,)).fetchone())
        event = None
        if clip and clip["event_id"]:
            event = row_dict(conn.execute("SELECT * FROM events WHERE event_id = ?", (clip["event_id"],)).fetchone())
    if not clip or not event:
        raise HTTPException(status_code=403, detail="Denied scope")
    load_job(event["job_id"], user)
    with connect() as conn:
        conn.execute(
            "UPDATE clips SET status = 'expired', path = NULL, expiry_utc = ? WHERE clip_id = ?",
            (now_utc(), clip_id),
        )
    audit(user["user_id"], "clip.expire", clip_id, "ok")
    return {"clip_id": clip_id, "status": "expired", "event_id": clip["event_id"]}


@app.post("/v1/reviews")
def review_event(body: ReviewBody, request: Request) -> dict[str, Any]:
    user = current_user(request)
    if not require_role(user, "supervisor"):
        raise HTTPException(status_code=403, detail="Denied scope")
    if body.decision not in {"confirm", "reject", "correct", "unresolved"}:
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
        elif body.decision == "unresolved":
            new_state = "pending"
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
        if job.get("signed_off_utc"):
            conn.execute(
                """
                UPDATE dispatches
                SET signed_off_utc = NULL, signed_off_by = NULL, closed_utc = NULL, status = 'open'
                WHERE job_id = ?
                """,
                (job["job_id"],),
            )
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
            """
            INSERT INTO views (view_id, user_id, job_id, revision, expires_utc, view_name, filters_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                view_id,
                user["user_id"],
                body.job_id,
                summary["revision"],
                expires,
                body.view,
                json.dumps(body.filters or {}),
            ),
        )
    return {
        "view_id": view_id,
        "job_id": body.job_id,
        "revision": summary["revision"],
        "expires_utc": expires,
        "view": body.view,
        "filters": body.filters or {},
    }


@app.get("/v1/views/{view_id}")
def redeem_view(view_id: str, request: Request) -> dict[str, Any]:
    user = current_user(request)
    with connect() as conn:
        view = row_dict(conn.execute("SELECT * FROM views WHERE view_id = ?", (view_id,)).fetchone())
    if not view or view["user_id"] != user["user_id"] or view["expires_utc"] <= now_utc():
        raise HTTPException(status_code=403, detail="Denied scope")
    summary = dispatch_summary(view["job_id"], user)
    filters = json.loads(view["filters_json"] or "{}") if view.get("filters_json") else {}
    return {
        **summary,
        "view_id": view_id,
        "view": view.get("view_name") or "dispatch",
        "filters": filters,
        "stale": summary["revision"] != view["revision"],
        "requested_revision": view["revision"],
    }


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
    except HTTPException as exc:
        if exc.status_code == 403:
            return answer_question(body.question, body.language, None, False)
        raise
    result = answer_question(body.question, body.language, summary, True)
    view = create_view(
        ViewBody(
            job_id=job_id,
            revision=summary["revision"],
            view="dispatch",
            filters={"job_id": job_id, "direction": None, "state": None},
        ),
        request,
    )
    result["open_report"] = view
    return result


@app.post("/v1/recordings/import")
async def import_recording(
    request: Request,
    file: UploadFile = File(...),
    start_time: str = Form(...),
    time_zone: str = Form("Asia/Kolkata"),
    dispatch_ref: str = Form("REPLAY"),
    manual_loaded: int | None = Form(None),
    manual_unloaded: int | None = Form(None),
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

    analysis = analyze_fixture_clip(dest)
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
            INSERT INTO runs (
                run_id, job_id, camera_id, source_hash, source_name, start_utc, end_utc,
                isolated, status, manual_loaded, manual_unloaded
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, 'complete', ?, ?)
            """,
            (run_id, job_id, CAMERA_ID, digest, file.filename, start_time, start_time, manual_loaded, manual_unloaded),
        )
        conn.execute(
            """
            INSERT INTO coverage (coverage_id, job_id, start_utc, end_utc, reason, complete)
            VALUES (?, ?, ?, ?, 'replay', 1)
            """,
            (f"cov-{digest[:8]}", job_id, start_time, start_time),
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
        "detector": "fixture-blob",
        "note": "Replay is isolated from live dispatch totals. The fixture detector is not a site-validated bag model.",
        "summary": dispatch_summary(job_id, user),
        "dispatch_ref": dispatch_ref,
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
