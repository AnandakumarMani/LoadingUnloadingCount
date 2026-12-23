from tests.conftest import login


def test_event_pagination_and_reason_filter(client):
    login(client, "supervisor")
    first = client.get("/v1/events", params={"job_id": "D-104", "direction": "load", "state": "confirmed"}).json()
    assert first["total"] == 492
    assert len(first["items"]) == 100
    assert first["next_cursor"] == "E-L100"
    second = client.get(
        "/v1/events",
        params={"job_id": "D-104", "direction": "load", "state": "confirmed", "cursor": first["next_cursor"]},
    ).json()
    assert second["items"][0]["event_id"] == "E-L101"
    pending = client.get("/v1/events", params={"job_id": "D-104", "reason": "merged_bags"}).json()
    assert pending["total"] == 1
    assert pending["items"][0]["event_id"] == "E-P001"
    morning = client.get("/v1/events", params={"job_id": "D-104", "shift": "morning", "state": "pending"}).json()
    assert morning["total"] == 3


def test_operator_can_flag_but_not_correct(client):
    login(client, "operator")
    flagged = client.post("/v1/events/E-L001/flag", json={"reason": "possible double count"})
    review = client.post(
        "/v1/reviews",
        json={
            "event_id": "E-P001",
            "decision": "confirm",
            "reason": "looks valid",
            "expected_revision": 17,
            "idempotency_key": "op-1",
        },
    )
    assert flagged.status_code == 200
    assert flagged.json()["event"]["flagged"] == 1
    assert review.status_code == 403
    login(client, "supervisor")
    listed = client.get("/v1/events", params={"job_id": "D-104", "flagged": True}).json()
    assert listed["total"] == 1
    assert listed["items"][0]["event_id"] == "E-L001"


def test_close_holds_reconciliation_while_pending(client):
    login(client, "operator")
    closed = client.post("/v1/dispatches/D-104/close")
    assert closed.status_code == 200
    summary = closed.json()
    assert summary["loaded"] == 492
    assert summary["net"] == 490
    assert summary["pending"] == 3
    assert summary["close_decision"] == "incomplete"
    assert summary["job_status"] == "incomplete"
    login(client, "supervisor")
    signoff = client.post("/v1/dispatches/D-104/sign-off", json={"expected_revision": summary["revision"]})
    variance = client.post(
        "/v1/dispatches/D-104/variance",
        json={"reason": "manual tally still short", "expected_revision": summary["revision"]},
    )
    assert signoff.status_code == 422
    assert variance.status_code == 422


def test_unresolved_review_keeps_pending_and_agent_opens_report(client):
    login(client, "supervisor")
    asked = client.post(
        "/v1/agent/ask",
        json={"question": "Open the loading report for dispatch D-104", "language": "en"},
    ).json()
    unresolved = client.post(
        "/v1/reviews",
        json={
            "event_id": "E-P003",
            "decision": "unresolved",
            "reason": "the sack stayed hidden at the gate",
            "expected_revision": 17,
            "idempotency_key": "unresolved-1",
        },
    )
    assert unresolved.status_code == 200
    assert unresolved.json()["pending"] == 3
    assert unresolved.json()["revision"] == 18
    view = client.get(f"/v1/views/{asked['open_report']['view_id']}")
    assert view.status_code == 200
    assert view.json()["job_id"] == "D-104"
    assert view.json()["net"] == 490
    assert view.json()["stale"] is True


def test_admin_can_expire_clip_without_losing_event(client):
    login(client, "admin")
    expired = client.post("/v1/clips/clip-p1/expire")
    clip = client.get("/v1/clips/clip-p1")
    detail = client.get("/v1/events/E-P001")
    assert expired.status_code == 200
    assert clip.json()["status"] == "expired"
    assert detail.json()["event"]["event_id"] == "E-P001"
    assert detail.json()["clip"]["status"] == "expired"
