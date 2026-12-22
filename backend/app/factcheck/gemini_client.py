"""Resilient Gemini Interactions API client with smart latest-model cascade.

Tries the newest Gemini 4 model (`gemini-4-hydrogen`, thinking_level='low') first and
instantly fails over on transient 503/429/timeout errors to `gemini-3.5-flash-lite`
and `gemini-3.1-flash-lite` — returning the exact model name that served the request.
Enforces strict per-call wall-clock budgets and cools down slow/timing-out models so
screenshot uploads never hang or spin indefinitely.
"""
from __future__ import annotations

import logging
import time
from typing import Any, TypeVar

from pydantic import BaseModel

from app.config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Per-model cooldown when a model returns 503/429/timeout so subsequent sub-calls don't stall on it
_model_cooldown_until: dict[str, float] = {}
BUSY_COOLDOWN_SECONDS = 25.0
TIMEOUT_COOLDOWN_SECONDS = 90.0


def _candidate_models(prefer_fast: bool = False) -> list[tuple[str, dict[str, Any] | None]]:
    settings = get_settings()
    primary = settings.gemini_primary_model.strip()
    fast = settings.gemini_fast_model.strip()
    backup = settings.gemini_backup_model.strip()

    order = (fast, backup, primary) if prefer_fast else (primary, fast, backup)
    raw: list[tuple[str, dict[str, Any] | None]] = []
    seen: set[str] = set()
    for m in order:
        if not m or m in seen:
            continue
        seen.add(m)
        cfg = {"thinking_level": "low"} if m.startswith("gemini-4-") else None
        raw.append((m, cfg))
    return raw


def _is_timeout_error(exc: Exception) -> bool:
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    return (
        isinstance(exc, TimeoutError)
        or "timeout" in name
        or any(k in msg for k in ("timeout", "timed out", "readtimeout", "connecttimeout", "deadline"))
    )


def _is_busy_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        k in msg
        for k in ("503", "service_unavailable", "unavailable", "high demand", "429", "too_many_requests", "quota", "overloaded")
    )


def create_structured_interaction(
    input_payload: Any,
    schema_model: type[T],
    timeout_ms: int = 8000,
    prefer_fast: bool = False,
    total_budget_s: float = 10.5,
) -> tuple[T, str]:
    """Execute a structured-JSON Gemini interaction with instant cascade failover and hard wall-clock budget.

    Returns (validated_pydantic_instance, model_used).
    """
    settings = get_settings()
    if not settings.has_gemini_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    from google import genai

    candidates = _candidate_models(prefer_fast=prefer_fast)
    now = time.time()
    healthy = [pair for pair in candidates if _model_cooldown_until.get(pair[0], 0.0) <= now]
    cooled = [pair for pair in candidates if _model_cooldown_until.get(pair[0], 0.0) > now]

    # Prefer healthy models first; if all models are in cooldown, still cascade fast models within budget
    if healthy:
        ordered = healthy + cooled
    else:
        ordered = _candidate_models(prefer_fast=True)

    deadline = time.monotonic() + max(2.5, float(total_budget_s))
    last_err: Exception | None = None
    tried_healthy = False

    for model_name, gen_cfg in ordered:
        remaining_s = deadline - time.monotonic()
        if remaining_s < 1.8:
            logger.info("Gemini call budget exhausted (%.1fs left); aborting further failover.", remaining_s)
            break

        in_cooldown = _model_cooldown_until.get(model_name, 0.0) > time.time()
        # Don't waste remaining budget retrying a known-slow/cooled model if we already tried a healthy one
        if in_cooldown and tried_healthy and remaining_s < 4.5:
            continue

        cap_ms = 5500 if (in_cooldown and not healthy) else int(timeout_ms)
        attempt_timeout_ms = max(2000, min(cap_ms, int(remaining_s * 1000)))
        if not in_cooldown:
            tried_healthy = True

        try:
            # attempts=1 prevents the SDK from stalling ~2 minutes retrying 503/429s —
            # our cascade immediately fails over to the next Gemini model in <1s!
            client = genai.Client(
                api_key=settings.gemini_api_key,
                http_options={
                    "timeout": attempt_timeout_ms,
                    "retry_options": {"attempts": 1},
                },
            )
            kwargs: dict[str, Any] = {
                "model": model_name,
                "input": input_payload,
                "response_format": {
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema_model.model_json_schema(),
                },
                "store": False,
            }
            if gen_cfg:
                kwargs["generation_config"] = gen_cfg

            interaction = client.interactions.create(**kwargs)
            raw_text = interaction.output_text or ""
            parsed = schema_model.model_validate_json(raw_text)
            # Clear any cooldown on success
            _model_cooldown_until.pop(model_name, None)
            return parsed, model_name
        except Exception as exc:
            last_err = exc
            if _is_timeout_error(exc):
                _model_cooldown_until[model_name] = time.time() + TIMEOUT_COOLDOWN_SECONDS
                logger.info(
                    "Gemini model %s timed out after %dms; cooling down %.0fs and failing over.",
                    model_name,
                    attempt_timeout_ms,
                    TIMEOUT_COOLDOWN_SECONDS,
                )
            elif _is_busy_error(exc):
                _model_cooldown_until[model_name] = time.time() + BUSY_COOLDOWN_SECONDS
                logger.info("Gemini model %s busy/limited; cooling down %.0fs and failing over.", model_name, BUSY_COOLDOWN_SECONDS)
            else:
                logger.warning("Gemini model %s error (%s): %s", model_name, type(exc).__name__, str(exc)[:140])

    raise RuntimeError(f"All Gemini models failed or exceeded budget: {last_err}")
