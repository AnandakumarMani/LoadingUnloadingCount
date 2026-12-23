from tests.conftest import login


def test_event_filters_and_detail(client):
    login(client, "supervisor")
    pending = client.get("/v1/events", params={"job_id": "D-104", "state": "pending"}).json()
    loads = client.get("/v1/events", params={"job_id": "D-104", "direction": "load", "state": "confirmed"}).json()
    assert pending["total"] == 3
    assert loads["total"] == 492
    assert pending["filters"]["state"] == "pending"
    detail = client.get("/v1/events/E-P001").json()
    assert detail["event"]["evidence_status"] == "unavailable"
    assert detail["event"]["initial_state"] == "pending"
    assert detail["evidence_access"] is True


def test_coverage_and_audit_permissions(client):
    login(client, "viewer")
    coverage = client.get("/v1/dispatches/D-104/coverage")
    audit = client.get("/v1/audit")
    assert coverage.status_code == 200
    assert coverage.json()["complete"] is True
    assert audit.status_code == 403

    login(client, "supervisor")
    audit = client.get("/v1/audit")
    assert audit.status_code == 200
    assert audit.json()["items"]


def test_supervisor_can_correct_direction(client):
    login(client, "supervisor")
    response = client.post(
        "/v1/reviews",
        json={
            "event_id": "E-P002",
            "decision": "correct",
            "corrected_direction": "unload",
            "reason": "the sack returned to the warehouse",
            "expected_revision": 17,
            "idempotency_key": "correct-1",
        },
    )
    assert response.status_code == 200
    summary = response.json()
    assert summary["unloaded"] == 3
    assert summary["pending"] == 2
    detail = client.get("/v1/events/E-P002").json()
    assert detail["event"]["effective_direction"] == "unload"
    assert detail["reviews"][0]["decision"] == "correct"
