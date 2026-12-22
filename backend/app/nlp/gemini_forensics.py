"""Prominent Gemini Deep Forensic Intelligence stage.

Works alongside the 28-feature LightGBM/SHAP engine and fine-tuned HingMBERT NLP
to deliver:
  - Manipulation-tactic decomposition (India-specific psychological triggers)
  - English translation of Romanized Hinglish forwards
  - Plain-language FE vs. NLP agreement analysis (explains why both signals fired)
  - One-click respectful English & Hinglish family-group reply generator
"""
from __future__ import annotations

import logging
from typing import Literal

from pydantic import BaseModel, Field

from app.config import get_settings
from app.factcheck.gemini_client import create_structured_interaction
from app.schemas import (
    FEResult,
    GeminiForensicsResult,
    GeminiManipulationTactic,
    NLPResult,
    NormalizedInput,
)

logger = logging.getLogger(__name__)


class _RawTactic(BaseModel):
    name: str = Field(description="Short tactic title, e.g. 'False Prestige Appeal' or 'Urgency Coercion'.")
    severity: Literal["low", "medium", "high"] = "medium"
    evidence_quote: str = Field(default="", description="Exact short phrase from the message demonstrating this tactic.")
    why_it_works: str = Field(description="1 short sentence explaining how this tactic manipulates WhatsApp readers.")


class _GeminiForensicSchema(BaseModel):
    risk_score_0_100: float = Field(ge=0, le=100, description="Independent misinformation/scam risk score from 0 (completely benign) to 100 (blatant hoax/scam).")
    verdict_headline: str = Field(description="Crisp 6-12 word headline summarizing the forensic finding.")
    forensic_summary: str = Field(description="Clear 2-3 sentence deep forensic explanation combining surface manipulation cues and claim credibility.")
    manipulation_tactics: list[_RawTactic] = Field(default_factory=list, description="0 to 4 specific psychological/linguistic manipulation tactics found (empty for benign greetings/everyday chat).")
    hinglish_translation: str = Field(default="", description="If the message contains Romanized Hinglish or Hindi, provide a clean English translation; otherwise empty string.")
    sub_claims: list[str] = Field(default_factory=list, description="Up to 3 atomic checkable claims contained in the message (empty for greetings/jokes/personal chat).")
    is_sarcasm_or_satire: bool = Field(default=False, description="True if the message is clearly humorous satire or sarcasm rather than genuine misinformation.")
    fe_nlp_agreement_note: str = Field(description="1 clear sentence explaining how the surface Feature Engineering score and deep HingMBERT semantic score align or complement each other on this message.")
    polite_reply_english: str = Field(default="", description="If risk_score_0_100 >= 45, write a polite, respectful 2-sentence WhatsApp reply someone can copy-paste to a family group to gently warn them without sounding rude. Empty string if low risk.")
    polite_reply_hinglish: str = Field(default="", description="If risk_score_0_100 >= 45, write a warm, respectful 2-sentence Romanized Hinglish family-group reply without emojis (e.g. 'Namaste sabhi ko, kripya is message ko forward karne se pehle verify kar lein.'). Empty string if low risk.")


def run_gemini_forensics_sync(
    normalized: NormalizedInput,
    fe: FEResult,
    nlp: NLPResult,
) -> GeminiForensicsResult:
    """Run prominent Gemini Deep Forensic Intelligence over the message + Stage 1 FE/NLP context."""
    settings = get_settings()
    text = (normalized.clean_text or normalized.raw_text or "").strip()
    if not settings.has_gemini_key or len(text) < 8:
        return GeminiForensicsResult(available=False)

    top_fe = ", ".join(
        f"{c.display_name} ({c.shap_value:+.2f})" for c in fe.top_contributors[:5]
    ) or "None"
    triggered_pillars = ", ".join(
        f"{p.pillar}={p.score_0_100:.0f}" for p in fe.pillars if p.score_0_100 >= 15
    ) or "All low"

    multimodal_notes: list[str] = []
    meta = normalized.metadata_cues or {}
    if meta.get("visual_context_summary"):
        multimodal_notes.append(f"Screenshot visual context: {meta['visual_context_summary']}")
    if meta.get("vocal_tone_cues"):
        multimodal_notes.append(f"Voice note / audio tone: {meta['vocal_tone_cues']}")
    if meta.get("visual_scene_summary"):
        multimodal_notes.append(f"Video scene summary: {meta['visual_scene_summary']}")
    if meta.get("pdf_visual_forensics"):
        multimodal_notes.append(f"PDF visual letterhead/stamp check: {meta['pdf_visual_forensics']}")
    multimodal_block = ("\nMULTIMODAL CUES:\n" + "\n".join(f"- {n}" for n in multimodal_notes) + "\n") if multimodal_notes else ""

    prompt = (
        "You are WhatsApp IQ's friendly senior misinformation analyst explaining results to an everyday layperson, working alongside two local ML models:\n"
        f"- Stage 1A Feature Engineering (28 Indian WhatsApp signals + LightGBM/SHAP): {fe.score_0_100:.1f}/100 | Active pillars: {triggered_pillars} | Top SHAP drivers: {top_fe}\n"
        f"- Stage 1B Deep Indian Transformer NLP ({nlp.model_name}): {nlp.score_0_100:.1f}/100\n"
        f"- Input Format: {normalized.format_type.value}\n{multimodal_block}\n"
        "Analyze the WhatsApp message below carefully. Be calibrated, fair, and write verdict_headline & forensic_summary in SIMPLE, EVERYDAY ENGLISH (avoid dense ML jargon):\n"
        "- Everyday Indian chats, Good Morning/festival wishes (even with ALL-CAPS/emojis), jokes, and verified .gov.in/.org.in advisories MUST receive a low risk score (0-25) and empty polite replies.\n"
        "- Calm, polite medical/financial hoaxes (even with zero caps/emojis), global science myths, and viral chain hoaxes/scams MUST receive an appropriately high risk score and clear manipulation breakdown + respectful family-group reply suggestions (English + Hinglish).\n\n"
        f"WHATSAPP MESSAGE:\n{text[:2500]}"
    )

    try:
        parsed, model_used = create_structured_interaction(
            input_payload=prompt,
            schema_model=_GeminiForensicSchema,
            timeout_ms=7000,
            prefer_fast=True,  # Fast Flash-Lite first (2-3s), auto-failover to 3.1 Flash-Lite / Gemini 4 Hydrogen
            total_budget_s=10.0,
        )
        tactics = [
            GeminiManipulationTactic(
                name=t.name,
                severity=t.severity,
                evidence_quote=t.evidence_quote,
                why_it_works=t.why_it_works,
            )
            for t in parsed.manipulation_tactics[:4]
        ]
        return GeminiForensicsResult(
            available=True,
            model_used=model_used,
            risk_score_0_100=round(float(parsed.risk_score_0_100), 1),
            verdict_headline=parsed.verdict_headline.strip(),
            forensic_summary=parsed.forensic_summary.strip(),
            manipulation_tactics=tactics,
            hinglish_translation=parsed.hinglish_translation.strip(),
            sub_claims=[c.strip() for c in parsed.sub_claims[:3] if c.strip()],
            is_sarcasm_or_satire=bool(parsed.is_sarcasm_or_satire),
            fe_nlp_agreement_note=parsed.fe_nlp_agreement_note.strip(),
            polite_reply_english=parsed.polite_reply_english.strip(),
            polite_reply_hinglish=parsed.polite_reply_hinglish.strip(),
        )
    except Exception as exc:
        logger.warning("Gemini forensics skipped (%s).", type(exc).__name__)
        return GeminiForensicsResult(available=False)
