from amiugo.analytics import build_analytics


def test_returns_are_deducted_and_pending_stays_out():
    job = {
        "job_id": "D-104",
        "revision": 17,
        "unit_type": "bag",
        "expected_units": 500,
        "site_id": "site-dindigul",
        "lane_id": "BAY-01",
        "camera_id": "CAM-03",
        "illustrative": 1,
    }
    events = [
        {"effective_state": "confirmed", "effective_direction": "load", "occurred_utc": "2026-12-23T04:30:10+00:00"},
        {"effective_state": "confirmed", "effective_direction": "unload", "occurred_utc": "2026-12-23T04:40:00+00:00"},
        {"effective_state": "pending", "effective_direction": "load", "reason": "tracking_gap", "occurred_utc": "2026-12-23T04:45:00+00:00"},
        {"effective_state": "rejected", "effective_direction": "load", "reason": "not_a_bag", "occurred_utc": "2026-12-23T04:46:00+00:00"},
    ]
    motion = {
        "observation_count": 40,
        "track_count": 3,
        "turnbacks": 1,
        "detector": "fixture-blob",
        "note": "development clip",
    }
    analytics = build_analytics(job, events, True, motion)
    assert analytics["deductions"] == {
        "loaded": 1,
        "returned_deducted": 1,
        "net": 0,
        "pending_held_out": 1,
        "rejected": 1,
        "turnbacks_not_counted": 1,
    }
    assert analytics["pending_reasons"] == [{"reason": "tracking_gap", "count": 1}]
    assert analytics["motion"]["available"] is True
    assert analytics["timeline"][0]["loaded"] == 1
    assert analytics["timeline"][-1]["returned"] == 1
