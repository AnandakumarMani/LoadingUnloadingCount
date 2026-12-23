from amiugo.ledger import summarize_dispatch


def test_d104_handbook_totals():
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
    events = (
        [{"effective_state": "confirmed", "effective_direction": "load"}] * 492
        + [{"effective_state": "confirmed", "effective_direction": "unload"}] * 2
        + [{"effective_state": "pending", "effective_direction": "load"}] * 3
    )
    summary = summarize_dispatch(job, events, True)
    assert summary["loaded"] == 492
    assert summary["unloaded"] == 2
    assert summary["net"] == 490
    assert summary["variance"] == 10
    assert summary["pending"] == 3
    assert summary["status"] == "provisional"
