import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from amiugo import db
from amiugo.app import app
from amiugo.seed import seed_if_empty


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "amiugo.db")
    monkeypatch.setattr(db, "EVIDENCE_DIR", tmp_path / "evidence")
    monkeypatch.setattr(db, "UPLOAD_DIR", tmp_path / "uploads")
    seed_if_empty()
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, username: str) -> None:
    response = client.post("/v1/login", json={"username": username, "password": username})
    assert response.status_code == 200
