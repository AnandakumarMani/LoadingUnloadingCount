from tests.conftest import login


def test_camera_health_hides_stream_url(client):
    login(client, "viewer")
    health = client.get("/v1/cameras/CAM-03/health").json()
    assert health["health"] == "not_connected"
    assert health["source_configured"] is False
    assert "stream_url" not in health
    assert "rtsp://" not in str(health)


def test_viewer_cannot_open_or_configure_camera(client):
    login(client, "viewer")
    opened = client.post("/v1/dispatches", json={"job_id": "D-105", "expected_units": 100})
    source = client.post("/v1/cameras/CAM-03/source", json={"stream_url": "rtsp://recorder.local/ch3"})
    assert opened.status_code == 403
    assert source.status_code == 403


def test_open_dispatch_requires_healthy_camera_and_free_lane(client, monkeypatch):
    login(client, "operator")
    blocked = client.post("/v1/dispatches", json={"job_id": "D-105", "expected_units": 100})
    assert blocked.status_code == 422

    closed = client.post("/v1/dispatches/D-104/close")
    assert closed.status_code == 200
    still_blocked = client.post("/v1/dispatches", json={"job_id": "D-105", "expected_units": 100})
    assert still_blocked.status_code == 422

    monkeypatch.setattr("amiugo.camera.probe_stream", lambda url: True)
    login(client, "admin")
    saved = client.post("/v1/cameras/CAM-03/source", json={"stream_url": "rtsp://user:secret@recorder.local/ch3"})
    assert saved.status_code == 200
    assert saved.json()["health"] == "healthy"
    assert "secret" not in str(saved.json())

    login(client, "operator")
    opened = client.post("/v1/dispatches", json={"job_id": "D-105", "expected_units": 100})
    assert opened.status_code == 200
    assert opened.json()["job_id"] == "D-105"
    assert opened.json()["loaded"] == 0
    overlap = client.post("/v1/dispatches", json={"job_id": "D-106", "expected_units": 80})
    assert overlap.status_code == 409


def test_agent_reports_missing_camera_channel(client):
    login(client, "viewer")
    result = client.post("/v1/agent/ask", json={"question": "Is the camera online?", "language": "en"}).json()
    assert "cannot verify" in result["answer"]
    assert result["health"] == "not_connected"
