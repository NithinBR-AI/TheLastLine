"""Spike S0 diagnostics routes: off by default, safe when on."""
from __future__ import annotations

import importlib
import json

import pytest
from fastapi.testclient import TestClient

import app.main as main_module


@pytest.fixture()
def client_with(monkeypatch):
    def make(flag: str | None):
        if flag is None:
            monkeypatch.delenv("ENABLE_DIAGNOSTICS", raising=False)
        else:
            monkeypatch.setenv("ENABLE_DIAGNOSTICS", flag)
        return TestClient(importlib.reload(main_module).app)

    yield make
    monkeypatch.delenv("ENABLE_DIAGNOSTICS", raising=False)
    importlib.reload(main_module)


@pytest.mark.parametrize("flag", [None, "false", "", "1", "yes"])
def test_diagnostics_are_off_unless_exactly_true(client_with, flag):
    c = client_with(flag)
    assert c.get("/diag/request").status_code == 404
    assert c.get("/health").status_code == 200


def test_diagnostics_flag_is_case_insensitive(client_with):
    assert client_with("TRUE").get("/diag/request").status_code == 200


def test_request_info_reports_url_query_and_probe_header(client_with):
    r = client_with("true").get("/diag/request?a=1", headers={"x-probe-header": "v"})
    body = r.json()
    assert body["url"].endswith("/diag/request?a=1")
    assert body["query"] == {"a": "1"}
    assert body["headers"]["x-probe-header"] == "v"
    assert body["instance"]


def test_sensitive_headers_are_never_returned(client_with):
    r = client_with("true").get(
        "/diag/request",
        headers={"cookie": "s=1", "authorization": "Bearer x", "x-forwarded-for": "1.2.3.4", "x-custom": "z"},
    )
    body = r.json()
    for h in ("cookie", "authorization", "x-forwarded-for"):
        assert h not in body["headers"]
        assert h not in body["header_names"]
    assert "x-custom" in body["header_names"]
    assert "x-custom" not in body["headers"], "unknown headers are reported by name only"


def test_websocket_hello_then_ping_and_echo(client_with):
    c = client_with("true")
    with c.websocket_connect("/diag/ws?character=elias", headers={"x-probe-header": "p"}) as ws:
        hello = json.loads(ws.receive_text())
        assert hello["type"] == "hello"
        assert hello["query"] == {"character": "elias"}
        assert hello["headers"]["x-probe-header"] == "p"
        assert hello["url"].startswith("ws://") and hello["url"].endswith("/diag/ws?character=elias")

        ws.send_text(json.dumps({"type": "ping", "n": 7}))
        pong = json.loads(ws.receive_text())
        assert pong["type"] == "pong" and pong["n"] == 7 and pong["instance"] == hello["instance"]
        assert pong["server_elapsed_s"] >= 0

        ws.send_text("plain text")
        assert ws.receive_text() == "plain text"

        ws.send_text(json.dumps({"type": "other"}))
        assert json.loads(ws.receive_text()) == {"type": "other"}


def test_websocket_closes_on_oversized_message(client_with):
    from starlette.websockets import WebSocketDisconnect

    c = client_with("true")
    with c.websocket_connect("/diag/ws") as ws:
        ws.receive_text()
        ws.send_text("x" * 5000)
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 1009


def test_websocket_route_absent_when_disabled(client_with):
    from starlette.websockets import WebSocketDisconnect

    c = client_with(None)
    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect("/diag/ws") as ws:
            ws.receive_text()


def test_vercel_config_matches_the_entrypoint_and_plan_limit():
    from tests.conftest import BACKEND

    cfg = json.loads((BACKEND / "vercel.json").read_text(encoding="utf-8"))
    assert (BACKEND / "app" / "main.py").is_file()
    assert cfg["functions"]["app/main.py"]["maxDuration"] <= 300, "Hobby plan maximum"
    assert (BACKEND / ".python-version").read_text(encoding="utf-8").strip() in {"3.12", "3.13", "3.14"}
