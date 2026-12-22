from __future__ import annotations

import logging
import re
from typing import Literal

from pydantic import BaseModel, Field

from app.config import get_settings
from app.fe.lexicons import COMPILED_BENIGN

logger = logging.getLogger(__name__)


class ClaimExtraction(BaseModel):
    has_verifiable_claim: bool = Field(description="True if the message makes a factual, news, health, financial, or policy claim that can be fact-checked.")
    is_benign_chatter: bool = Field(description="True if it is purely a greeting, festival wish, joke, personal chat, or harmless reminder with no checkable viral claim.")
    core_claim_english: str = Field(default="", description="Clean 1-sentence English translation/distillation of the main checkable claim without emojis or forward-spam text.")
    search_queries: list[str] = Field(default_factory=list, description="Up to 2 concise Google search queries suitable for checking BOOM Live, Alt News, Factly, or PIB Fact Check.")
    claim_category: Literal[
        "health", "financial_scam", "government_policy", "national_pride_hoax", "tech_privacy", "communal_social", "news_event", "benign_greeting", "general"
    ] = "general"


_STRIP_BOILERPLATE_RE = re.compile(
    r"(?:forwarded\s+many\s+times|forward(?:ed)?\s+as\s+received|share\s+(?:in|to|with)\s+\d+\s+groups?|"
    r"forward\s+to\s+all|sabko\s+bhejo|turant\s+share\s+karo|if\s+you\s+are\s+(?:a\s+)?true\s+indian|"
    r"ignore\s+mat\s+karna|https?://\S+)",
    re.IGNORECASE,
)


def _deterministic_fallback(text: str) -> ClaimExtraction:
    cleaned = _STRIP_BOILERPLATE_RE.sub(" ", text)
    # Remove non-ASCII emojis roughly
    cleaned = re.sub(r"[^\x20-\x7E\n]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    is_benign = any(p.search(cleaned) for p in COMPILED_BENIGN) and len(cleaned) < 220
    # Split into sentences and take the most substantive one
    sents = [s.strip() for s in re.split(r"[.!?\n]+", cleaned) if len(s.strip()) >= 18]
    core = sents[0][:180] if sents else cleaned[:180]
    if not core or is_benign:
        return ClaimExtraction(
            has_verifiable_claim=False,
            is_benign_chatter=True,
            core_claim_english="",
            search_queries=[],
            claim_category="benign_greeting" if is_benign else "general",
        )
    return ClaimExtraction(
        has_verifiable_claim=True,
        is_benign_chatter=False,
        core_claim_english=core,
        search_queries=[core[:110], f"{core[:80]} fact check India"],
        claim_category="general",
    )


def extract_claim_sync(text: str) -> ClaimExtraction:
    """Use Gemini (fast model + structured JSON output) to distill English/Hinglish WhatsApp forwards into a clean claim."""
    settings = get_settings()
    snippet = text.strip()[:2500]
    if not snippet or len(snippet) < 12:
        return ClaimExtraction(
            has_verifiable_claim=False,
            is_benign_chatter=True,
            claim_category="benign_greeting",
        )

    if not settings.has_gemini_key:
        return _deterministic_fallback(snippet)

    prompt = (
        "You are an Indian misinformation triage analyst. Read this WhatsApp message "
        "(which may be in English or Romanized Hinglish, with emojis, ALL-CAPS, or chain-forward instructions). "
        "Strip greetings, emojis, and 'share to X groups' spam. Decide whether it contains a checkable factual claim "
        "or is purely benign chatter (like Good Morning, Diwali wishes, jokes, personal plans, college notices). "
        "If it has a checkable claim, write the core claim in concise neutral English and up to 2 short fact-check search queries.\n\n"
        f"MESSAGE:\n{snippet}"
    )

    try:
        from app.factcheck.gemini_client import create_structured_interaction

        parsed, _model_used = create_structured_interaction(
            input_payload=prompt,
            schema_model=ClaimExtraction,
            timeout_ms=5500,
            prefer_fast=True,
            total_budget_s=6.5,
        )
        if parsed.has_verifiable_claim and parsed.core_claim_english and not parsed.search_queries:
            parsed.search_queries = [f"{parsed.core_claim_english} fact check India"]
        return parsed
    except Exception as exc:
        logger.warning("Gemini claim extraction failed (%s); using deterministic fallback.", type(exc).__name__)
        return _deterministic_fallback(snippet)
