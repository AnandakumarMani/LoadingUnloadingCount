from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "amiugo.db"
EVIDENCE_DIR = DATA_DIR / "evidence"
UPLOAD_DIR = DATA_DIR / "uploads"


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sites (
                site_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                time_zone TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                site_id TEXT NOT NULL,
                evidence_grant INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_utc TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS cameras (
                camera_id TEXT PRIMARY KEY,
                site_id TEXT NOT NULL,
                name TEXT NOT NULL,
                lane_id TEXT NOT NULL,
                health TEXT NOT NULL,
                last_frame_utc TEXT
            );
            CREATE TABLE IF NOT EXISTS dispatches (
                job_id TEXT PRIMARY KEY,
                site_id TEXT NOT NULL,
                lane_id TEXT NOT NULL,
                camera_id TEXT NOT NULL,
                expected_units INTEGER,
                unit_type TEXT NOT NULL,
                opened_utc TEXT NOT NULL,
                closed_utc TEXT,
                status TEXT NOT NULL,
                revision INTEGER NOT NULL,
                illustrative INTEGER NOT NULL DEFAULT 0,
                isolated INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                camera_id TEXT NOT NULL,
                source_hash TEXT,
                source_name TEXT,
                start_utc TEXT,
                end_utc TEXT,
                isolated INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                camera_id TEXT NOT NULL,
                track_key TEXT NOT NULL,
                crossing_seq INTEGER NOT NULL,
                direction TEXT NOT NULL,
                occurred_utc TEXT NOT NULL,
                confidence REAL,
                initial_state TEXT NOT NULL,
                clip_id TEXT,
                effective_state TEXT NOT NULL,
                effective_direction TEXT NOT NULL,
                reason TEXT,
                UNIQUE (run_id, camera_id, track_key, crossing_seq)
            );
            CREATE TABLE IF NOT EXISTS reviews (
                decision_id TEXT PRIMARY KEY,
                event_id TEXT NOT NULL,
                prior_revision INTEGER NOT NULL,
                decision TEXT NOT NULL,
                corrected_direction TEXT,
                reason TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                decided_utc TEXT NOT NULL,
                idempotency_key TEXT UNIQUE NOT NULL
            );
            CREATE TABLE IF NOT EXISTS coverage (
                coverage_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                start_utc TEXT NOT NULL,
                end_utc TEXT NOT NULL,
                reason TEXT NOT NULL,
                complete INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS clips (
                clip_id TEXT PRIMARY KEY,
                event_id TEXT,
                path TEXT,
                digest TEXT,
                status TEXT NOT NULL,
                expiry_utc TEXT
            );
            CREATE TABLE IF NOT EXISTS views (
                view_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                job_id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                expires_utc TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS camera_sources (
                camera_id TEXT PRIMARY KEY,
                stream_url TEXT NOT NULL,
                updated_utc TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor TEXT,
                operation TEXT NOT NULL,
                resource TEXT,
                time_utc TEXT NOT NULL,
                result TEXT NOT NULL,
                request_id TEXT
            );
            CREATE TABLE IF NOT EXISTS counting_configs (
                camera_id TEXT PRIMARY KEY,
                object_name TEXT NOT NULL,
                a_max REAL NOT NULL,
                b_min REAL NOT NULL,
                reverse_direction INTEGER NOT NULL DEFAULT 0,
                reference_json TEXT,
                updated_utc TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS count_uploads (
                upload_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                path TEXT NOT NULL,
                width INTEGER NOT NULL,
                height INTEGER NOT NULL,
                fps REAL NOT NULL,
                frames INTEGER NOT NULL,
                duration_s REAL NOT NULL,
                created_utc TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS count_jobs (
                job_id TEXT PRIMARY KEY,
                upload_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                line_json TEXT NOT NULL,
                annotate INTEGER NOT NULL,
                status TEXT NOT NULL,
                progress REAL NOT NULL DEFAULT 0,
                count INTEGER NOT NULL DEFAULT 0,
                detector TEXT,
                error TEXT,
                summary_json TEXT,
                cancel_requested INTEGER NOT NULL DEFAULT 0,
                created_utc TEXT NOT NULL,
                started_utc TEXT,
                finished_utc TEXT
            );
            CREATE TABLE IF NOT EXISTS live_cameras (
                camera_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                line_json TEXT,
                enabled INTEGER NOT NULL DEFAULT 1,
                state TEXT NOT NULL,
                status TEXT NOT NULL,
                count_total INTEGER NOT NULL DEFAULT 0,
                detector TEXT,
                updated_utc TEXT
            );
            CREATE TABLE IF NOT EXISTS live_events (
                event_id TEXT PRIMARY KEY,
                camera_id TEXT NOT NULL,
                seq INTEGER NOT NULL,
                track_id INTEGER NOT NULL,
                t_s REAL NOT NULL,
                direction TEXT NOT NULL,
                confidence REAL NOT NULL,
                snapshot TEXT,
                occurred_utc TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS motion_reports (
                job_id TEXT PRIMARY KEY,
                observation_count INTEGER NOT NULL,
                track_count INTEGER NOT NULL,
                turnbacks INTEGER NOT NULL DEFAULT 0,
                detector TEXT NOT NULL,
                note TEXT
            );
            """
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(counting_configs)")}
        if "reverse_direction" not in columns:
            conn.execute(
                "ALTER TABLE counting_configs ADD COLUMN reverse_direction INTEGER NOT NULL DEFAULT 0"
            )


def row_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return None if row is None else dict(row)


def rows(result: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in result]


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)
