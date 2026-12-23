"""Dispatch analytics derived from the same ledger as the dashboard and agent."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any

from amiugo.ledger import summarize_dispatch

BUCKET_S = 300
MOTION_RULE = (
    "A detection is only an observation. A confirmed load or unload requires a stable "
    "zone crossing. Turnbacks and incomplete crossings do not change the official count. "
    "Returned bags are deducted from loaded bags to produce the net."
)


def _parse_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _pending_reasons(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts = Counter(
        (event.get("reason") or "unspecified")
        for event in events
        if event["effective_state"] == "pending"
    )
    return [{"reason": reason, "count": count} for reason, count in sorted(counts.items())]


def _timeline(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    stamped: list[tuple[datetime, dict[str, Any]]] = []
    for event in events:
        if event["effective_state"] != "confirmed":
            continue
        occurred = _parse_utc(event.get("occurred_utc"))
        if occurred is None:
            continue
        stamped.append((occurred, event))
    if not stamped:
        return []
    stamped.sort(key=lambda item: item[0])
    origin = stamped[0][0]
    buckets: dict[int, dict[str, Any]] = {}
    for occurred, event in stamped:
        index = int((occurred - origin).total_seconds() // BUCKET_S)
        bucket = buckets.setdefault(
            index,
            {
                "start_utc": origin.isoformat(),
                "offset_s": index * BUCKET_S,
                "loaded": 0,
                "returned": 0,
            },
        )
        if event["effective_direction"] == "load":
            bucket["loaded"] += 1
        elif event["effective_direction"] == "unload":
            bucket["returned"] += 1
    return [buckets[index] for index in sorted(buckets)]


def build_analytics(
    job: dict[str, Any],
    events: list[dict[str, Any]],
    coverage_complete: bool,
    motion: dict[str, Any] | None = None,
) -> dict[str, Any]:
    summary = summarize_dispatch(job, events, coverage_complete)
    rejected = sum(1 for event in events if event["effective_state"] == "rejected")
    motion_payload: dict[str, Any]
    if motion:
        motion_payload = {
            "available": True,
            "observation_count": motion["observation_count"],
            "track_count": motion["track_count"],
            "turnbacks": motion["turnbacks"],
            "detector": motion["detector"],
            "note": motion.get("note"),
        }
    else:
        motion_payload = {
            "available": False,
            "observation_count": None,
            "track_count": None,
            "turnbacks": None,
            "detector": None,
            "note": (
                "This dispatch has no stored motion trace. Totals still come from confirmed ledger events."
            ),
        }
    return {
        "job_id": summary["job_id"],
        "revision": summary["revision"],
        "summary": summary,
        "deductions": {
            "loaded": summary["loaded"],
            "returned_deducted": summary["unloaded"],
            "net": summary["net"],
            "pending_held_out": summary["pending"],
            "rejected": rejected,
            "turnbacks_not_counted": motion_payload["turnbacks"],
        },
        "pending_reasons": _pending_reasons(events),
        "timeline": _timeline(events),
        "motion": motion_payload,
        "rule": MOTION_RULE,
    }
