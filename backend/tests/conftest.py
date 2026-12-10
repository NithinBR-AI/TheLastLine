"""Shared fixtures.

Default runs are offline and deterministic. Tests marked `live` call the real
model and run only with RUN_LIVE=1 (and MANTLE_API_KEY set).
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Iterable

import pytest

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
PROMPT_FILE = BACKEND / "app" / "characters" / "prompts" / "passenger.md"
SCENARIO_DIR = ROOT / "story" / "test-transcripts"


def pytest_collection_modifyitems(config, items):
    if os.environ.get("RUN_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="live test: set RUN_LIVE=1 to run against the real model")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def switchboard_sends(monkeypatch):
    """Tests never call Twilio. Switchboard updates are recorded here as (call_sid, content) instead."""
    from app.voice import call_messages

    sent: list[tuple[str, str]] = []

    def recording_sender(account_sid, api_key_sid, api_key_secret):
        return lambda call_sid, content: sent.append((call_sid, content))

    monkeypatch.setattr(call_messages, "twilio_sender", recording_sender)
    return sent


@pytest.fixture(scope="session")
def prompt_file_text() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def prompt_text(prompt_file_text: str) -> str:
    m = re.search(r"<!-- PROMPT START -->(.*?)<!-- PROMPT END -->", prompt_file_text, re.DOTALL)
    assert m, "prompt markers missing"
    return m.group(1).strip()


@pytest.fixture(scope="session")
def bench() -> ModuleType:
    """The P0 benchmark script, imported by path (scripts/ is not a package)."""
    spec = importlib.util.spec_from_file_location("bench_models", BACKEND / "scripts" / "bench_models.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


@pytest.fixture()
def fake_client(monkeypatch):
    """Replace the LLM client with a scriptable stub. Returns a controller."""
    from app.engine import llm

    def chunk(content=None, finish=None, choices=True):
        if not choices:
            return SimpleNamespace(choices=[])
        return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=content), finish_reason=finish)])

    class Controller:
        def __init__(self) -> None:
            self.chunks: Iterable = []
            self.raise_on_create: Exception | None = None
            self.raise_mid_stream: Exception | None = None
            self.calls: list[dict] = []
            self.chunk = chunk

        def create(self, **kwargs):
            self.calls.append(kwargs)
            if self.raise_on_create:
                raise self.raise_on_create

            def gen():
                for c in self.chunks:
                    yield c
                if self.raise_mid_stream:
                    raise self.raise_mid_stream

            return gen()

    ctl = Controller()
    stub = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=ctl.create)))
    monkeypatch.setattr(llm, "_client", stub)
    return ctl
