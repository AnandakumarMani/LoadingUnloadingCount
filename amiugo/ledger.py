"""Official totals. Dashboard, CSV and the agent all use this module."""

from __future__ import annotations

from typing import Any


def summarize_dispatch(job: dict[str, Any], events: list[dict[str, Any]], coverage_complete: bool) -> dict[str, Any]:
    loaded = 0
    unloaded = 0
    pending = 0
    for event in events:
        state = event["effective_state"]
        if state == "pending":
            pending += 1
            continue
        if state != "confirmed":
            continue
        if event["effective_direction"] == "load":
            loaded += 1
        elif event["effective_direction"] == "unload":
            unloaded += 1

    net = loaded - unloaded
    expected = job.get("expected_units")
    variance = None if expected is None else expected - net
    if not coverage_complete:
        status = "incomplete"
    elif pending:
        status = "provisional"
    elif variance not in (None, 0):
        status = "difference"
    else:
        status = "clear"

    return {
        "job_id": job["job_id"],
        "revision": job["revision"],
        "unit": job.get("unit_type") or "bag",
        "loaded": loaded,
        "unloaded": unloaded,
        "net": net,
        "expected": expected,
        "variance": variance,
        "pending": pending,
        "coverage": "complete" if coverage_complete else "partial",
        "status": status,
        "illustrative": bool(job.get("illustrative")),
        "site_id": job["site_id"],
        "lane_id": job["lane_id"],
        "camera_id": job["camera_id"],
        "signed_off": bool(job.get("signed_off_utc")),
        "documented_variance": job.get("documented_variance"),
        "variance_reason": job.get("variance_reason"),
        "close_decision": close_decision(coverage_complete, pending, variance),
    }


def close_decision(coverage_complete: bool, pending: int, variance: int | None) -> str:
    if not coverage_complete or pending:
        return "incomplete"
    if variance not in (None, 0):
        return "difference"
    return "ready_for_signoff"
