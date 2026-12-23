from tests.conftest import login


def test_d104_summary_matches_handbook(client):
    login(client, "supervisor")
    summary = client.get("/v1/dispatches/D-104").json()
    assert summary["loaded"] == 492
    assert summary["unloaded"] == 2
    assert summary["net"] == 490
    assert summary["expected"] == 500
    assert summary["variance"] == 10
    assert summary["pending"] == 3
    assert summary["revision"] == 17


def test_agent_english_and_tamil_share_totals(client):
    login(client, "viewer")
    english = client.post(
        "/v1/agent/ask",
        json={"question": "How many bags are missing on D-104?", "language": "en"},
    ).json()
    tamil = client.post(
        "/v1/agent/ask",
        json={"question": "D-104 இல் எத்தனை மூட்டைகள் குறைவு?", "language": "ta"},
    ).json()
    assert english["summary"]["net"] == tamil["summary"]["net"] == 490
    assert english["summary"]["revision"] == tamil["summary"]["revision"] == 17
    assert "10" in english["answer"]
    assert "10" in tamil["answer"]


def test_viewer_cannot_review_or_export(client):
    login(client, "viewer")
    review = client.post(
        "/v1/reviews",
        json={
            "event_id": "E-P001",
            "decision": "confirm",
            "reason": "looks valid",
            "expected_revision": 17,
            "idempotency_key": "viewer-1",
        },
    )
    export = client.get("/v1/dispatches/D-104/export.csv")
    clip = client.get("/v1/clips/clip-p1")
    assert review.status_code == 403
    assert export.status_code == 403
    assert clip.status_code == 403


def test_supervisor_review_updates_revision(client):
    login(client, "supervisor")
    response = client.post(
        "/v1/reviews",
        json={
            "event_id": "E-P001",
            "decision": "confirm",
            "reason": "visible sack completed the crossing",
            "expected_revision": 17,
            "idempotency_key": "sup-1",
        },
    )
    assert response.status_code == 200
    summary = response.json()
    assert summary["revision"] == 18
    assert summary["pending"] == 2
    assert summary["loaded"] == 493


def test_agent_explains_motion_deductions_in_english_and_tamil(client):
    login(client, "viewer")
    english = client.post(
        "/v1/agent/ask",
        json={"question": "Show the motion deductions for D-104", "language": "en"},
    ).json()
    tamil = client.post(
        "/v1/agent/ask",
        json={"question": "D-104 இயக்கக் கழிவுகளைக் காட்டு", "language": "ta"},
    ).json()
    assert english["view"] == tamil["view"] == "analytics"
    assert english["analytics"]["deductions"]["returned_deducted"] == 2
    assert english["analytics"]["deductions"]["net"] == tamil["analytics"]["deductions"]["net"] == 490
    assert english["analytics"]["deductions"]["pending_held_out"] == 3
    assert "2 returned bags deducted" in english["answer"]
    assert "கழிக்கப்பட்டன" in tamil["answer"]
    reasons = {item["reason"]: item["count"] for item in english["analytics"]["pending_reasons"]}
    assert reasons == {"merged_bags": 1, "tracking_gap": 1, "unclear_crossing": 1}
    assert english["analytics"]["motion"]["available"] is False


def test_analytics_endpoint_matches_handbook_ledger(client):
    login(client, "supervisor")
    analytics = client.get("/v1/dispatches/D-104/analytics").json()
    assert analytics["summary"]["loaded"] == 492
    assert analytics["deductions"]["returned_deducted"] == 2
    assert analytics["deductions"]["net"] == 490
    assert sum(bucket["loaded"] for bucket in analytics["timeline"]) == 492
    assert sum(bucket["returned"] for bucket in analytics["timeline"]) == 2


def test_unknown_dispatch_is_denied_without_existence_leak(client):
    login(client, "viewer")
    response = client.get("/v1/dispatches/D-999")
    assert response.status_code == 403
