from __future__ import annotations

import logging
from typing import Literal

from pydantic import BaseModel, Field

from app.config import get_settings
from app.schemas import FactCheckEvidence

logger = logging.getLogger(__name__)


class EvidenceSynthesis(BaseModel):
    verdict: Literal["DEBUNKED", "MISLEADING", "VERIFIED_TRUE", "UNVERIFIED"] = Field(
        description="Overall verdict strictly supported by the retrieved evidence list."
    )
    summary: str = Field(
        description="Crisp 1-2 sentence neutral factual summary referencing the matching publisher(s)."
    )
    matched_indices: list[int] = Field(
        default_factory=list,
        description="0-based indices of retrieved evidence items that directly fact-check this exact claim.",
    )


class GlobalAuthenticityAssessment(BaseModel):
    verdict: Literal["DEBUNKED", "MISLEADING", "VERIFIED_TRUE", "UNVERIFIED"] = Field(
        description="Global authenticity verdict based on established scientific, medical, institutional, or historical consensus."
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence in this consensus assessment from 0.0 to 1.0.",
    )
    authenticity_headline: str = Field(
        description="Short, clear plain-English headline summarizing the global authenticity finding."
    )
    summary: str = Field(
        description="1-2 plain-English sentences understandable to any layperson explaining why this claim is false, misleading, accurate, or unverified."
    )
    reference_authority: str = Field(
        description="Relevant global or national consensus body, e.g. 'WHO / Global Medical Consensus', 'NASA / Scientific Consensus', 'RBI / Banking Security Rules', or 'Global Fact-Check Consensus'."
    )


def synthesize_verdict_with_gemini_sync(
    claim: str,
    evidence: list[FactCheckEvidence],
) -> tuple[str, str, list[FactCheckEvidence]]:
    """Use Gemini (fast direct Interactions API, no paid search tool) to judge retrieved Global & Indian fact-checks."""
    settings = get_settings()
    if not settings.has_gemini_key or not evidence:
        return "UNVERIFIED", "", evidence

    numbered_lines = []
    for i, ev in enumerate(evidence[:12]):
        numbered_lines.append(
            f"[{i}] Publisher: {ev.publisher} | Title: {ev.title} | InitialRating: {ev.verdict} | "
            f"Snippet: {ev.snippet[:160]}"
        )
    evidence_block = "\n".join(numbered_lines)

    prompt = (
        "You are an objective Global & Indian fact-checking verifier. Compare the USER CLAIM strictly against "
        "the RETRIEVED FACT-CHECK AND REFERENCE ITEMS below (covering Indian IFCN fact-checkers, Global fact-check news, "
        "offline debunk archives, and Wikipedia references). Select only the indices that directly address the same "
        "core claim (reject unrelated keyword hits). Return:\n"
        "- DEBUNKED if matching fact-checks or authoritative references show the claim is false, fake, or a hoax.\n"
        "- MISLEADING if matching fact-checks say it is out of context or misleading.\n"
        "- VERIFIED_TRUE if credible sources confirm the claim is accurate.\n"
        "- UNVERIFIED if none of the retrieved items clearly match or confirm the claim.\n\n"
        f"USER CLAIM: {claim}\n\n"
        f"RETRIEVED FACT-CHECK & REFERENCE ITEMS:\n{evidence_block}"
    )

    try:
        from app.factcheck.gemini_client import create_structured_interaction

        parsed, _model_used = create_structured_interaction(
            input_payload=prompt,
            schema_model=EvidenceSynthesis,
            timeout_ms=6500,
            prefer_fast=True,
            total_budget_s=7.5,
        )
        filtered = [evidence[i] for i in parsed.matched_indices if 0 <= i < len(evidence)]
        if filtered:
            return parsed.verdict, parsed.summary, filtered
        # If model found no match, keep verdict UNVERIFIED and don't show bogus hits
        return "UNVERIFIED", parsed.summary, []
    except Exception as exc:
        logger.warning("Gemini evidence synthesis failed (%s: %s).", type(exc).__name__, str(exc)[:160])
        return "UNVERIFIED", "", evidence


def assess_global_authenticity_with_gemini_sync(
    claim: str,
    claim_category: str = "general",
) -> tuple[str, str, list[FactCheckEvidence]]:
    """Fallback global authenticity check via Gemini consensus knowledge (never fabricates URLs)."""
    settings = get_settings()
    if not settings.has_gemini_key or not claim.strip():
        return "UNVERIFIED", "", []

    prompt = (
        "You are WhatsApp IQ's Global Authenticity & Consensus Verifier helping everyday laypersons.\n"
        "No exact live RSS debunk matched this claim, so evaluate its global authenticity against well-established "
        "global facts, scientific/medical consensus (WHO, NASA, peer-reviewed science), official institutional rules "
        "(RBI, banks, governments never ask for OTP/KYC over WhatsApp links), and widely documented global/Indian viral hoaxes.\n\n"
        "STRICT RULES:\n"
        "- Return DEBUNKED, MISLEADING, or VERIFIED_TRUE ONLY when you have strong confidence (>= 0.80) based on established consensus or well-known hoax/phishing patterns.\n"
        "- For breaking news, local unverified rumors, personal stories, or ambiguous claims without clear established consensus, return UNVERIFIED.\n"
        "- NEVER invent, guess, or include any URL.\n"
        "- Write summary in clear, friendly, plain English.\n\n"
        f"CATEGORY: {claim_category}\n"
        f"USER CLAIM: {claim}"
    )

    try:
        from app.factcheck.gemini_client import create_structured_interaction

        parsed, _model_used = create_structured_interaction(
            input_payload=prompt,
            schema_model=GlobalAuthenticityAssessment,
            timeout_ms=6500,
            prefer_fast=True,
            total_budget_s=7.5,
        )
        if parsed.verdict != "UNVERIFIED" and float(parsed.confidence) >= 0.80:
            ev = FactCheckEvidence(
                source="gemini_global_authenticity",
                publisher=f"{parsed.reference_authority.strip() or 'Global Fact-Check Consensus'} (Gemini Global Check)",
                title=parsed.authenticity_headline.strip()[:220],
                verdict=parsed.verdict,
                url="",
                similarity_score=round(float(parsed.confidence), 2),
                snippet=parsed.summary.strip()[:240],
            )
            return parsed.verdict, parsed.summary.strip(), [ev]
        return "UNVERIFIED", parsed.summary.strip(), []
    except Exception as exc:
        logger.warning("Gemini global authenticity check failed (%s: %s).", type(exc).__name__, str(exc)[:160])
        return "UNVERIFIED", "", []
