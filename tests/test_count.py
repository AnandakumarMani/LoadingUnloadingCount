import time
from pathlib import Path

import cv2
import numpy as np

from amiugo.linegeom import CountLine, PixelLine
from amiugo.yolo import BagDetector
from tests.conftest import login

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "synthetic-bay.mp4"
MODEL = Path(__file__).resolve().parent.parent / "data" / "models" / "bag_v8s_int8"


def test_line_counts_only_the_chosen_direction():
    line = PixelLine((0, 0), (0, 10), "positive")
    # A downward line points its positive arrow to the left, so moving right is negative.
    assert line.crossing((-1, 5), (1, 5)) == -1
    assert line.counts(-1) is False
    assert line.crossing((1, 5), (-1, 5)) == 1
    assert line.counts(1)
    both = PixelLine((0, 0), (0, 10), "both")
    assert both.counts(-1)


def test_yolo_selftest_finds_the_published_bags():
    if not (MODEL / "model.xml").is_file():
        return
    detector = BagDetector(MODEL)
    image = cv2.imread(str(MODEL / "selftest.jpg"))
    boxes = detector.detect(image)
    assert len(boxes) >= 2
    assert boxes[0].score >= 0.5


def _wait(client, job_id: str) -> dict:
    for _ in range(80):
        job = client.get(f"/v1/count/jobs/{job_id}").json()
        if job["status"] in {"succeeded", "failed", "cancelled"}:
            return job
        time.sleep(0.25)
    raise AssertionError("counting job did not finish")


def test_video_job_counts_fixture_crossings_without_changing_dispatch(client):
    login(client, "operator")
    before = client.get("/v1/dispatches/D-104").json()
    with FIXTURE.open("rb") as handle:
        uploaded = client.post("/v1/count/uploads", files={"file": ("bay.mp4", handle, "video/mp4")})
    assert uploaded.status_code == 200
    upload_id = uploaded.json()["upload_id"]
    preview = client.get(f"/v1/count/uploads/{upload_id}/preview.jpg")
    assert preview.status_code == 200
    created = client.post(
        "/v1/count/jobs",
        json={
            "upload_id": upload_id,
            "line": {"ax": 0.5, "ay": 0.05, "bx": 0.5, "by": 0.95, "direction": "both"},
            "annotate": True,
        },
    )
    assert created.status_code == 200
    job = _wait(client, created.json()["job_id"])
    assert job["status"] == "succeeded", job
    assert job["count"] == 6
    assert job["detector"] == "fixture-blob"
    events = client.get(f"/v1/count/jobs/{job['job_id']}/events").json()
    assert len(events) == 6
    csv_file = client.get(job["files"]["events_csv"])
    assert csv_file.status_code == 200
    assert "track_id" in csv_file.text
    video = client.get(job["files"]["annotated_video"])
    assert video.status_code == 200
    assert len(video.content) > 1000
    after = client.get("/v1/dispatches/D-104").json()
    assert after["loaded"] == before["loaded"] == 492
    assert after["revision"] == before["revision"] == 17


def test_viewer_cannot_start_a_count_job(client):
    login(client, "viewer")
    response = client.post(
        "/v1/count/jobs",
        json={"upload_id": "missing", "line": {"ax": 0.2, "ay": 0.2, "bx": 0.8, "by": 0.2, "direction": "positive"}},
    )
    assert response.status_code == 403


def test_camera_password_is_masked(client):
    login(client, "operator")
    created = client.post(
        "/v1/count/cameras",
        json={"name": "Bay cam", "url": "rtsp://user:secret@camera.local/stream", "enabled": False},
    )
    assert created.status_code == 200
    body = created.json()
    assert "secret" not in body["url"]
    assert "***" in body["url"]
    listed = client.get("/v1/count/cameras").json()
    assert listed[0]["url"] == body["url"]


def test_short_line_is_rejected(client):
    login(client, "operator")
    with FIXTURE.open("rb") as handle:
        upload_id = client.post("/v1/count/uploads", files={"file": ("bay.mp4", handle, "video/mp4")}).json()["upload_id"]
    response = client.post(
        "/v1/count/jobs",
        json={"upload_id": upload_id, "line": {"ax": 0.5, "ay": 0.5, "bx": 0.505, "by": 0.5, "direction": "positive"}},
    )
    assert response.status_code == 422


def test_yolo_counts_bags_that_cross_the_line(tmp_path):
    if not (MODEL / "selftest.jpg").is_file():
        return
    source = cv2.imread(str(MODEL / "selftest.jpg"))
    height, width = source.shape[:2]
    path = tmp_path / "slide.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (width, height))
    for index in range(40):
        shift = int(-180 + index * 12)
        canvas = np.full_like(source, 30)
        x0 = max(0, shift)
        sx0 = max(0, -shift)
        span = min(width - x0, width - sx0)
        canvas[:, x0 : x0 + span] = source[:, sx0 : sx0 + span]
        writer.write(canvas)
    writer.release()
    from amiugo.countpipe import count_video

    summary = count_video(path, CountLine(0.5, 0.05, 0.5, 0.95, "both"), tmp_path / "out", annotate=False)
    assert summary["detector"].startswith("bag-yolov8s-int8")
    assert summary["count"] == 2
