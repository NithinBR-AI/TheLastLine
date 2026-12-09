"""The FastAPI app basics."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint():
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_unknown_route_is_404():
    assert TestClient(app).get("/nope").status_code == 404
