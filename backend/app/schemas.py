from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class RiskTier(str, Enum):
    LOW_RISK = "LOW_RISK"
    CAUTION = "CAUTION"
    HIGH_RISK = "HIGH_RISK"
    DEBUNKED_ONLINE = "DEBUNKED_ONLINE"


class InputFormat(str, Enum):
    TEXT = "TEXT"
    URL = "URL"
    CHAT_EXPORT = "CHAT_EXPORT"
    IMAGE = "IMAGE"
    AUDIO = "AUDIO"
    VIDEO = "VIDEO"
    PDF = "PDF"


class HighlightSpan(BaseModel):
    start: int
    end: int
    text: str
    category: str
    label: str
    reason: str
    severity: str = "medium"  # low | medium | high


class FeatureContribution(BaseModel):
    feature: str
    display_name: str
    value: float
    shap_value: float
    direction: str  # increases_risk | decreases_risk | neutral


class FEPillarScore(BaseModel):
    pillar: str
    score_0_100: float
    triggered_signals: list[str] = Field(default_factory=list)


class FEResult(BaseModel):
    score_0_100: float
    probability: float
    tfidf_lexical_prob: float = 0.0
    raw_features: dict[str, float] = Field(default_factory=dict)
    pillars: list[FEPillarScore] = Field(default_factory=list)
    top_contributors: list[FeatureContribution] = Field(default_factory=list)
    spans: list[HighlightSpan] = Field(default_factory=list)
    model_type: str = "lightgbm_shap"


class NLPResult(BaseModel):
    score_0_100: float
    probability: float
    model_name: str
    device: str
    confidence: float
    available: bool = True


class FusionResult(BaseModel):
    final_score_0_100: float
    risk_tier: RiskTier
    flag_reasons: list[str] = Field(default_factory=list)
    explanation: str
    fe_weight: float
    nlp_weight: float
    benign_guard_applied: bool = False
    online_override_applied: bool = False


class GeminiManipulationTactic(BaseModel):
    name: str
    severity: str = "medium"
    evidence_quote: str = ""
    why_it_works: str = ""


class GeminiForensicsResult(BaseModel):
    available: bool = False
    model_used: str = ""
    risk_score_0_100: float = 0.0
    verdict_headline: str = ""
    forensic_summary: str = ""
    manipulation_tactics: list[GeminiManipulationTactic] = Field(default_factory=list)
    hinglish_translation: str = ""
    sub_claims: list[str] = Field(default_factory=list)
    is_sarcasm_or_satire: bool = False
    fe_nlp_agreement_note: str = ""
    polite_reply_english: str = ""
    polite_reply_hinglish: str = ""


class FactCheckEvidence(BaseModel):
    source: str  # gemini_search | google_factcheck_api | ifcn_crawler | offline_faiss
    publisher: str
    title: str
    verdict: str
    url: str = ""
    similarity_score: float | None = None
    published_date: str = ""
    snippet: str = ""


class FactCheckResult(BaseModel):
    ran: bool = False
    status: str = "skipped"  # completed | skipped_benign | skipped_disabled | offline_only | error
    distilled_claim: str = ""
    claim_category: str = "general"
    is_benign_chatter: bool = False
    online_verdict: str = "UNVERIFIED"  # DEBUNKED | MISLEADING | VERIFIED_TRUE | UNVERIFIED | NOT_APPLICABLE
    summary: str = ""
    evidence: list[FactCheckEvidence] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    sources_used: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class NormalizedInput(BaseModel):
    format_type: InputFormat
    raw_text: str
    clean_text: str
    extracted_urls: list[str] = Field(default_factory=list)
    metadata_cues: dict[str, Any] = Field(default_factory=dict)
    media_info: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class TextAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=25000)
    run_factcheck: bool = True
    forwarded_many_times: bool = False


class AnalysisResponse(BaseModel):
    request_id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    latency_ms: float
    input_summary: NormalizedInput
    fe: FEResult
    nlp: NLPResult
    gemini_forensics: GeminiForensicsResult = Field(default_factory=GeminiForensicsResult)
    fusion: FusionResult
    factcheck: FactCheckResult


class ChatMessageItem(BaseModel):
    index: int
    timestamp: str
    sender: str
    text: str
    is_forwarded_hint: bool = False


class ChatMessageFlag(BaseModel):
    index: int
    timestamp: str
    sender: str
    text: str
    risk_score_0_100: float
    risk_tier: RiskTier
    flag_reasons: list[str] = Field(default_factory=list)
    fe_score_0_100: float
    nlp_score_0_100: float
    spans: list[HighlightSpan] = Field(default_factory=list)


class BatchChatResponse(BaseModel):
    request_id: str
    filename: str
    total_messages_parsed: int
    flagged_count: int
    caution_count: int
    high_risk_count: int
    low_risk_count: int
    anonymized: bool
    top_triggers: list[dict[str, Any]] = Field(default_factory=list)
    flagged_messages: list[ChatMessageFlag] = Field(default_factory=list)
    all_messages: list[ChatMessageFlag] = Field(default_factory=list)
    gemini_chat_summary: str = ""
    gemini_model_used: str = ""
    latency_ms: float
    warnings: list[str] = Field(default_factory=list)


class PresetItem(BaseModel):
    id: str
    title: str
    bucket: str
    expected_tier: str
    forwarded_many_times: bool
    text: str
    note: str


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    device: str
    cuda_available: bool
    gpu_name: str | None = None
    vram_allocated_mb: float | None = None
    vram_total_mb: float | None = None
    models: dict[str, Any] = Field(default_factory=dict)
    gemini_configured: bool
    google_factcheck_configured: bool
    faiss_index_count: int
    ffmpeg_available: bool
