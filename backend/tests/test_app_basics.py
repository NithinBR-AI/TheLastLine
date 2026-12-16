"""The FastAPI app basics."""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint():
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_unknown_route_is_404():
    assert TestClient(app).get("/nope").status_code == 404


def test_vercel_config_matches_the_entrypoint_and_plan_limit():
    from tests.conftest import BACKEND

    cfg = json.loads((BACKEND / "vercel.json").read_text(encoding="utf-8"))
    assert (BACKEND / "app" / "main.py").is_file()
    assert cfg["functions"]["app/main.py"]["maxDuration"] <= 300, "Hobby plan maximum"
    assert (BACKEND / ".python-version").read_text(encoding="utf-8").strip() in {"3.12", "3.13", "3.14"}
