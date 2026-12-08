"""The FastAPI app and the filler phrases."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.voice import filler


def test_health_endpoint():
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_unknown_route_is_404():
    assert TestClient(app).get("/nope").status_code == 404


def test_filler_returns_one_of_the_phrases():
    for _ in range(50):
        assert filler.get_filler() in filler.FILLER_PHRASES


def test_filler_phrases_are_short_plain_speech():
    for p in filler.FILLER_PHRASES:
        assert 0 < len(p.split()) <= 8
        assert "*" not in p and "\n" not in p


def test_filler_threshold_is_below_a_second_and_a_half():
    # Past this the caller hears dead air; the filler exists to cover it.
    assert 0 < filler.FILLER_THRESHOLD_MS <= 1500
