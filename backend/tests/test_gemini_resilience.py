"""Unit tests verifying Gemini client timeout cooldown & budget enforcement."""
from __future__ import annotations

import time
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.factcheck import gemini_client


class _DummyOut(BaseModel):
    ok: bool


def test_timeout_triggers_cooldown_and_fast_failover(monkeypatch: pytest.MonkeyPatch):
    gemini_client._model_cooldown_until.clear()

    fake_settings = SimpleNamespace(
        has_gemini_key=True,
        gemini_api_key="test-key",
        gemini_primary_model="gemini-4-hydrogen",
        gemini_fast_model="gemini-3.5-flash-lite",
        gemini_backup_model="gemini-3.1-flash-lite",
    )
    monkeypatch.setattr(gemini_client, "get_settings", lambda: fake_settings)

    calls: list[str] = []

    class _FakeInteractions:
        def create(self, **kwargs):
            model = kwargs["model"]
            calls.append(model)
            if model == "gemini-4-hydrogen":
                raise TimeoutError("Request timed out.")
            return SimpleNamespace(output_text='{"ok": true}')

    class _FakeClient:
        def __init__(self, **_kwargs):
            self.interactions = _FakeInteractions()

    import google.genai as genai

    monkeypatch.setattr(genai, "Client", _FakeClient)

    # First call hits gemini-4-hydrogen -> times out -> cools it down -> succeeds on 3.5-flash-lite
    parsed, used = gemini_client.create_structured_interaction(
        "hello", _DummyOut, timeout_ms=5000, prefer_fast=False, total_budget_s=8.0
    )
    assert parsed.ok is True
    assert used == "gemini-3.5-flash-lite"
    assert calls == ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]
    assert gemini_client._model_cooldown_until.get("gemini-4-hydrogen", 0.0) > time.time()

    # Second call immediately skips cooled-down gemini-4-hydrogen and hits 3.5-flash-lite first!
    calls.clear()
    parsed2, used2 = gemini_client.create_structured_interaction(
        "hello again", _DummyOut, timeout_ms=5000, prefer_fast=False, total_budget_s=8.0
    )
    assert parsed2.ok is True
    assert used2 == "gemini-3.5-flash-lite"
    assert calls == ["gemini-3.5-flash-lite"]

    gemini_client._model_cooldown_until.clear()


def test_prefer_fast_orders_flash_models_before_primary(monkeypatch: pytest.MonkeyPatch):
    fake_settings = SimpleNamespace(
        has_gemini_key=True,
        gemini_api_key="test-key",
        gemini_primary_model="gemini-4-hydrogen",
        gemini_fast_model="gemini-3.5-flash-lite",
        gemini_backup_model="gemini-3.1-flash-lite",
    )
    monkeypatch.setattr(gemini_client, "get_settings", lambda: fake_settings)

    fast_order = [m for m, _ in gemini_client._candidate_models(prefer_fast=True)]
    assert fast_order == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-4-hydrogen"]

