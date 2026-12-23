from pathlib import Path

from tests.conftest import login

CLIP = Path(__file__).resolve().parent.parent / "fixtures" / "synthetic-bay.mp4"
REFERENCE = {"x": 60 / 640, "y": 68 / 360, "w": 40 / 640, "h": 24 / 360}


def test_invalid_login_returns_credentials_error(client):
    response = client.post("/v1/login", json={"username": "supervisor", "password": "wrong"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"


def test_viewer_cannot_preview_or_save_setup(client):
    login(client, "viewer")
    preview = client.post("/v1/setup/preview", files={"file": ("bay.mp4", CLIP.read_bytes(), "video/mp4")})
    saved = client.post(
        "/v1/setup/config",
        json={"object_name": "sack", "a_max": 0.38, "b_min": 0.62, "reference": REFERENCE},
    )
    assert preview.status_code == 403
    assert saved.status_code == 403


def test_setup_preview_and_isolated_test_do_not_change_live_totals(client):
    login(client, "operator")
    before = client.get("/v1/dispatches/D-104").json()
    preview = client.post("/v1/setup/preview", files={"file": ("bay.mp4", CLIP.read_bytes(), "video/mp4")})
    assert preview.status_code == 200
    assert preview.json()["frame"].startswith("data:image/jpeg;base64,")

    tested = client.post(
        "/v1/setup/test",
        data={
            "object_name": "sack",
            "a_max": "0.38",
            "b_min": "0.62",
            "reverse_direction": "false",
            "reference_json": '{"x": 0.09375, "y": 0.1888888889, "w": 0.0625, "h": 0.0666666667}',
        },
        files={"file": ("bay.mp4", CLIP.read_bytes(), "video/mp4")},
    )
    assert tested.status_code == 200
    body = tested.json()
    assert body["isolated"] is True
    assert body["loaded"] == 5
    assert body["unloaded"] == 1
    assert body["detector"] == "reference-match"
    after = client.get("/v1/dispatches/D-104").json()
    assert after["loaded"] == before["loaded"] == 492
    assert after["revision"] == before["revision"] == 17


def test_loose_reference_box_still_counts_visible_sacks(client):
    login(client, "operator")
    tested = client.post(
        "/v1/setup/test",
        data={
            "object_name": "sack",
            "a_max": "0.38",
            "b_min": "0.62",
            "reverse_direction": "false",
            "reference_json": '{"x": 0.075, "y": 0.15, "w": 0.10, "h": 0.144}',
        },
        files={"file": ("bay.mp4", CLIP.read_bytes(), "video/mp4")},
    )
    assert tested.status_code == 200
    body = tested.json()
    assert body["loaded"] == 5
    assert body["unloaded"] == 1
    assert body["observation_count"] > 0
    assert body["warning"] is None


def test_saved_setup_survives_reload_and_reverse_swaps_test_direction(client):
    login(client, "operator")
    saved = client.post(
        "/v1/setup/config",
        json={
            "object_name": "cement bag",
            "a_max": 0.36,
            "b_min": 0.64,
            "reverse_direction": True,
            "reference": REFERENCE,
        },
    )
    assert saved.status_code == 200
    loaded = client.get("/v1/setup/config").json()
    assert loaded["saved"] is True
    assert loaded["object_name"] == "cement bag"
    assert loaded["reverse_direction"] is True

    tested = client.post(
        "/v1/setup/test",
        data={
            "object_name": "cement bag",
            "a_max": "0.36",
            "b_min": "0.64",
            "reverse_direction": "true",
        },
        files={"file": ("bay.mp4", CLIP.read_bytes(), "video/mp4")},
    )
    assert tested.status_code == 200
    assert tested.json()["loaded"] == 1
    assert tested.json()["unloaded"] == 5
