from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from amiugo.db import connect, row_dict

ROLE_RANK = {"viewer": 1, "operator": 2, "supervisor": 3, "admin": 4}


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$", 1)
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
    return hmac.compare_digest(digest, check)


def create_session(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat()
    with connect() as conn:
        conn.execute(
            "INSERT INTO sessions (token, user_id, expires_utc) VALUES (?, ?, ?)",
            (token, user_id, expires),
        )
    return token


def user_from_token(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    with connect() as conn:
        row = conn.execute(
            """
            SELECT u.* FROM sessions s
            JOIN users u ON u.user_id = s.user_id
            WHERE s.token = ? AND s.expires_utc > ? AND COALESCE(u.active, 1) = 1
            """,
            (token, datetime.now(timezone.utc).isoformat()),
        ).fetchone()
    return row_dict(row)


def authenticate(username: str, password: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    user = row_dict(row)
    if not user or not verify_password(password, user["password_hash"]):
        return None
    if not user.get("active", 1):
        return None
    return user


def require_role(user: dict[str, Any], minimum: str) -> bool:
    return ROLE_RANK.get(user["role"], 0) >= ROLE_RANK[minimum]


def revoke_sessions(user_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
