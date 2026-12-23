from __future__ import annotations

from datetime import datetime, timedelta, timezone

from amiugo.auth import hash_password
from amiugo.db import connect, init_db

SITE_ID = "site-dindigul"
CAMERA_ID = "CAM-03"
LANE_ID = "BAY-01"


def _utc(base: datetime, seconds: int) -> str:
    return (base + timedelta(seconds=seconds)).isoformat()


def seed_if_empty() -> None:
    init_db()
    with connect() as conn:
        existing = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        if existing:
            source = conn.execute("SELECT camera_id FROM camera_sources WHERE camera_id = ?", (CAMERA_ID,)).fetchone()
            if not source:
                conn.execute(
                    "UPDATE cameras SET health = 'not_connected' WHERE camera_id = ? AND health = 'healthy'",
                    (CAMERA_ID,),
                )
            zone = conn.execute("SELECT zone_version FROM zone_versions WHERE camera_id = ?", (CAMERA_ID,)).fetchone()
            if not zone:
                conn.execute(
                    """
                    INSERT INTO zone_versions (zone_version, camera_id, a_max, b_min, model_digest, created_utc, active)
                    VALUES (?, ?, ?, ?, ?, ?, 1)
                    """,
                    ("Z-1", CAMERA_ID, 0.38, 0.62, "fixture-blob", datetime.now(timezone.utc).isoformat()),
                )
            return

        conn.execute(
            "INSERT INTO sites (site_id, name, time_zone) VALUES (?, ?, ?)",
            (SITE_ID, "Dindigul warehouse", "Asia/Kolkata"),
        )
        users = [
            ("u-viewer", "viewer", "viewer", "viewer", 0),
            ("u-operator", "operator", "operator", "operator", 0),
            ("u-supervisor", "supervisor", "supervisor", "supervisor", 1),
            ("u-admin", "admin", "admin", "admin", 1),
        ]
        for user_id, username, password, role, evidence in users:
            conn.execute(
                """
                INSERT INTO users (user_id, username, password_hash, role, site_id, evidence_grant)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, username, hash_password(password), role, SITE_ID, evidence),
            )
        conn.execute(
            """
            INSERT INTO cameras (camera_id, site_id, name, lane_id, health, last_frame_utc)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (CAMERA_ID, SITE_ID, "Bay 01 dock camera", LANE_ID, "not_connected", None),
        )
        conn.execute(
            """
            INSERT INTO zone_versions (zone_version, camera_id, a_max, b_min, model_digest, created_utc, active)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            ("Z-1", CAMERA_ID, 0.38, 0.62, "fixture-blob", datetime.now(timezone.utc).isoformat()),
        )

        opened = datetime(2026, 12, 23, 4, 30, tzinfo=timezone.utc)
        conn.execute(
            """
            INSERT INTO dispatches (
                job_id, site_id, lane_id, camera_id, expected_units, unit_type,
                opened_utc, closed_utc, status, revision, illustrative, isolated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0)
            """,
            ("D-104", SITE_ID, LANE_ID, CAMERA_ID, 500, "bag", opened.isoformat(), None, "open", 17),
        )
        conn.execute(
            """
            INSERT INTO runs (run_id, job_id, camera_id, source_hash, source_name, start_utc, end_utc, isolated, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            ("run-d104", "D-104", CAMERA_ID, "illustrative", "handbook-example", opened.isoformat(), None, "active"),
        )
        conn.execute(
            """
            INSERT INTO coverage (coverage_id, job_id, start_utc, end_utc, reason, complete)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            ("cov-d104", "D-104", opened.isoformat(), _utc(opened, 3600), "complete"),
        )

        event_no = 1
        for i in range(492):
            event_id = f"E-L{i+1:03d}"
            conn.execute(
                """
                INSERT INTO events (
                    event_id, job_id, run_id, camera_id, track_key, crossing_seq, direction,
                    occurred_utc, confidence, initial_state, clip_id, effective_state,
                    effective_direction, reason
                ) VALUES (?, 'D-104', 'run-d104', ?, ?, 1, 'load', ?, 0.97, 'confirmed', NULL, 'confirmed', 'load', NULL)
                """,
                (event_id, CAMERA_ID, f"load-{i+1}", _utc(opened, 10 + i * 4)),
            )
            event_no += 1
        for i in range(2):
            conn.execute(
                """
                INSERT INTO events (
                    event_id, job_id, run_id, camera_id, track_key, crossing_seq, direction,
                    occurred_utc, confidence, initial_state, clip_id, effective_state,
                    effective_direction, reason
                ) VALUES (?, 'D-104', 'run-d104', ?, ?, 1, 'unload', ?, 0.95, 'confirmed', NULL, 'confirmed', 'unload', NULL)
                """,
                (f"E-U{i+1:03d}", CAMERA_ID, f"unload-{i+1}", _utc(opened, 2200 + i * 20)),
            )
        for i, reason in enumerate(("merged_bags", "tracking_gap", "unclear_crossing"), start=1):
            conn.execute(
                """
                INSERT INTO events (
                    event_id, job_id, run_id, camera_id, track_key, crossing_seq, direction,
                    occurred_utc, confidence, initial_state, clip_id, effective_state,
                    effective_direction, reason
                ) VALUES (?, 'D-104', 'run-d104', ?, ?, 1, 'load', ?, 0.61, 'pending', ?, 'pending', 'load', ?)
                """,
                (f"E-P{i:03d}", CAMERA_ID, f"pending-{i}", _utc(opened, 2500 + i * 15), f"clip-p{i}", reason),
            )
            conn.execute(
                """
                INSERT INTO clips (clip_id, event_id, path, digest, status, expiry_utc)
                VALUES (?, ?, NULL, NULL, 'unavailable', NULL)
                """,
                (f"clip-p{i}", f"E-P{i:03d}"),
            )
