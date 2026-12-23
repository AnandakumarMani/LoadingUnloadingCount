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


def _add_column(conn: sqlite3.Connection, table: str, column: str, declaration: str) -> None:
    columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {declaration}")


def _migrate(conn: sqlite3.Connection) -> None:
    _add_column(conn, "runs", "manual_loaded", "INTEGER")
    _add_column(conn, "runs", "manual_unloaded", "INTEGER")
    _add_column(conn, "dispatches", "signed_off_utc", "TEXT")
    _add_column(conn, "dispatches", "signed_off_by", "TEXT")
    _add_column(conn, "dispatches", "documented_variance", "INTEGER")
    _add_column(conn, "dispatches", "variance_reason", "TEXT")
    _add_column(conn, "events", "flagged", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "events", "flag_reason", "TEXT")
    _add_column(conn, "views", "view_name", "TEXT")
    _add_column(conn, "views", "filters_json", "TEXT")
    _add_column(conn, "users", "active", "INTEGER NOT NULL DEFAULT 1")
    _add_column(conn, "cameras", "processing_stopped", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "cameras", "stop_reason", "TEXT")
    _add_column(conn, "dispatches", "zone_version", "TEXT")
    _add_column(conn, "runs", "analysis_rev", "INTEGER NOT NULL DEFAULT 1")
    _add_column(conn, "runs", "promoted", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "runs", "gap_id", "TEXT")
    _add_column(conn, "runs", "parent_run_id", "TEXT")
    _add_column(conn, "events", "zone_version", "TEXT")
    _add_column(conn, "events", "model_digest", "TEXT")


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
                evidence_grant INTEGER NOT NULL DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1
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
                last_frame_utc TEXT,
                processing_stopped INTEGER NOT NULL DEFAULT 0,
                stop_reason TEXT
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
                isolated INTEGER NOT NULL DEFAULT 0,
                signed_off_utc TEXT,
                signed_off_by TEXT,
                documented_variance INTEGER,
                variance_reason TEXT,
                zone_version TEXT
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
                status TEXT NOT NULL,
                analysis_rev INTEGER NOT NULL DEFAULT 1,
                promoted INTEGER NOT NULL DEFAULT 0,
                gap_id TEXT,
                parent_run_id TEXT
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
                flagged INTEGER NOT NULL DEFAULT 0,
                flag_reason TEXT,
                zone_version TEXT,
                model_digest TEXT,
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
                expires_utc TEXT NOT NULL,
                view_name TEXT,
                filters_json TEXT
            );
            CREATE TABLE IF NOT EXISTS camera_sources (
                camera_id TEXT PRIMARY KEY,
                stream_url TEXT NOT NULL,
                updated_utc TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS zone_versions (
                zone_version TEXT PRIMARY KEY,
                camera_id TEXT NOT NULL,
                a_max REAL NOT NULL,
                b_min REAL NOT NULL,
                model_digest TEXT NOT NULL,
                created_utc TEXT NOT NULL,
                active INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS snapshots (
                snapshot_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                generated_utc TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS manual_tallies (
                tally_id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL,
                loaded INTEGER NOT NULL,
                unloaded INTEGER NOT NULL,
                reason TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                recorded_utc TEXT NOT NULL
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
            """
        )
        _migrate(conn)


def row_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return None if row is None else dict(row)


def rows(result: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in result]


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)
