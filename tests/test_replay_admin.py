from pathlib import Path

from tests.conftest import login

CLIP = Path(__file__).resolve().parent.parent / "fixtures" / "synthetic-bay.mp4"


def _import(client, reanalyze=False):
    with CLIP.open("rb") as handle:
        return client.post(
            "/v1/recordings/import",
            data={
                "start_time": "2026-12-23T10:00:00+05:30",
                "time_zone": "Asia/Kolkata",
                "reanalyze": "true" if reanalyze else "false",
            },
            files={"file": ("synthetic-bay.mp4", handle, "video/mp4")},
        )


def test_duplicate_import_and_isolated_reanalysis(client):
    login(client, "operator")
    first = _import(client)
    duplicate = _import(client)
    live_before = client.get("/v1/dispatches/D-104").json()
    reanalysis = _import(client, reanalyze=True)
    live_after = client.get("/v1/dispatches/D-104").json()
    assert first.status_code == 200
    assert first.json()["summary"]["loaded"] == 5
    assert first.json()["summary"]["unloaded"] == 1
    assert duplicate.json()["duplicate"] is True
    assert reanalysis.json()["reanalysis"] is True
    assert reanalysis.json()["job_id"] != first.json()["job_id"]
    assert live_before["net"] == live_after["net"] == 490
    assert live_after["revision"] == 17


def test_supervisor_can_promote_replay_and_snapshot(client):
    login(client, "operator")
    imported = _import(client).json()
    login(client, "viewer")
    denied = client.post(
        f"/v1/runs/{imported['run_id']}/promote",
        json={"expected_revision": 1, "reason": "viewer cannot promote"},
    )
    assert denied.status_code == 403
    login(client, "supervisor")
    promoted = client.post(
        f"/v1/runs/{imported['run_id']}/promote",
        json={"expected_revision": imported["summary"]["revision"], "reason": "reviewed isolated replay"},
    )
    snapshot = client.post(f"/v1/dispatches/{imported['job_id']}/snapshots")
    assert promoted.status_code == 200
    assert promoted.json()["promoted"] is True
    assert snapshot.status_code == 200
    assert snapshot.json()["net"] == promoted.json()["net"]
    fetched = client.get(f"/v1/snapshots/{snapshot.json()['snapshot_id']}")
    assert fetched.json()["revision"] == promoted.json()["revision"]


def test_manual_tally_does_not_change_camera_totals(client):
    login(client, "supervisor")
    before = client.get("/v1/dispatches/D-104").json()
    recorded = client.post(
        "/v1/dispatches/D-104/manual-tally",
        json={"loaded": 500, "unloaded": 0, "reason": "shift paper tally"},
    )
    assert recorded.status_code == 200
    summary = recorded.json()
    assert summary["loaded"] == before["loaded"] == 492
    assert summary["net"] == 490
    assert summary["manual_tally"]["loaded"] == 500
    assert summary["manual_tally"]["camera_confirmed"] is False


def test_admin_stop_revoke_and_zone_guard(client):
    login(client, "viewer")
    assert client.post("/v1/cameras/CAM-03/stop", json={"reason": "lens dirty"}).status_code == 403
    login(client, "admin")
    zones = client.post(
        "/v1/cameras/CAM-03/zones",
        json={"a_max": 0.35, "b_min": 0.65, "reason": "recalibrate"},
    )
    assert zones.status_code == 422
    stopped = client.post("/v1/cameras/CAM-03/stop", json={"reason": "camera moved"})
    assert stopped.status_code == 200
    assert stopped.json()["health"] == "stopped"
    login(client, "supervisor")
    coverage = client.get("/v1/dispatches/D-104/coverage").json()
    assert coverage["complete"] is False
    login(client, "admin")
    revoked = client.post("/v1/users/viewer/revoke-sessions")
    assert revoked.status_code == 200
    login(client, "viewer")
    client.post("/v1/logout")
    login(client, "admin")
    client.post("/v1/users/viewer", json={"active": False})
    denied = client.post("/v1/login", json={"username": "viewer", "password": "viewer"})
    assert denied.status_code == 401
