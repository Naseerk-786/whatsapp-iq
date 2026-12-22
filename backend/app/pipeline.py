from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections import Counter, deque
from typing import Any

import torch

from pydantic import BaseModel, Field

from app.config import get_settings
from app.factcheck.gemini_client import create_structured_interaction
from app.factcheck.offline_faiss import OfflineFAISSDebunkIndex
from app.factcheck.verifier import FactCheckVerifier
from app.fe.model import FeatureEngineeringModel
from app.ingestion.audio_adapter import resolve_ffmpeg_exe
from app.ingestion.chat_export_adapter import parse_any_chat_export
from app.ingestion.router import ingest_text_or_url, ingest_uploaded_file
from app.ingestion.text_adapter import ingest_text
from app.nlp.fusion import HybridFusionEngine
from app.nlp.gemini_forensics import run_gemini_forensics_sync
from app.nlp.muril_classifier import MuRILClassifier
from app.schemas import (
    AnalysisResponse,
    BatchChatResponse,
    ChatMessageFlag,
    FactCheckResult,
    GeminiForensicsResult,
    HealthResponse,
    NormalizedInput,
    RiskTier,
)

logger = logging.getLogger(__name__)


class _ChatSummarySchema(BaseModel):
    executive_summary: str = Field(
        description="Friendly 2-3 sentence plain-English summary of this WhatsApp group chat's safety, highlighting any top risky forwards and simple practical advice."
    )


def _summarize_chat_with_gemini_sync(
    total: int,
    high: int,
    caution: int,
    low: int,
    flagged: list[ChatMessageFlag],
) -> tuple[str, str]:
    top_snippets = "\n".join(
        f"- [{m.sender}, {m.risk_score_0_100:.0f}/100, {m.risk_tier.value}]: {m.text[:180]}"
        for m in flagged[:5]
    ) or "None — all messages appear low risk."
    prompt = (
        "You are WhatsApp IQ, a friendly assistant explaining WhatsApp group chat safety to a layperson.\n"
        f"Stats: {total} total messages scanned | {high} high-risk | {caution} caution | {low} safe/low-risk.\n"
        f"Top flagged messages:\n{top_snippets}\n\n"
        "Write a clear, warm 2-3 sentence executive summary explaining how safe this chat looks and what the user should watch out for."
    )
    parsed, model_used = create_structured_interaction(
        input_payload=prompt,
        schema_model=_ChatSummarySchema,
        timeout_ms=10000,
        prefer_fast=True,
    )
    return parsed.executive_summary.strip(), model_used


class MisinfoPipeline:
    """Singleton orchestrator combining Ingestion -> FE (LightGBM+SHAP) -> NLP (MuRIL) -> Fusion -> Live Fact-Check."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.fe_model = FeatureEngineeringModel()
        self.nlp_model = MuRILClassifier()
        self.fusion = HybridFusionEngine()
        self.faiss_index = OfflineFAISSDebunkIndex()
        self.verifier = FactCheckVerifier(self.faiss_index)
        self.history: deque[AnalysisResponse] = deque(maxlen=25)

    def get_history(self, limit: int = 20) -> list[AnalysisResponse]:
        items = list(self.history)
        return items[: max(1, min(limit, 25))]

    def get_history_item(self, request_id: str) -> AnalysisResponse | None:
        for item in self.history:
            if item.request_id == request_id:
                return item
        return None

    def clear_history(self) -> int:
        count = len(self.history)
        self.history.clear()
        return count

    def reload_artifacts(self) -> dict[str, bool]:
        """Hot-reload trained models & FAISS index without restarting FastAPI."""
        return {
            "fe_loaded": self.fe_model.try_load(),
            "muril_loaded": self.nlp_model.try_load(),
            "fusion_loaded": self.fusion.try_load(),
            "faiss_loaded": self.faiss_index.try_load(),
        }

    async def analyze_normalized(
        self,
        normalized: NormalizedInput,
        run_factcheck: bool = True,
    ) -> AnalysisResponse:
        t0 = time.perf_counter()
        req_id = str(uuid.uuid4())[:8]

        # Stage 1A: Feature Engineering (28 Indian signals + TF-IDF + SHAP)
        fe_result = self.fe_model.score(normalized)

        # Stage 1B: Deep Indian NLP (Fine-tuned HingMBERT FP16 on CUDA or CPU)
        nlp_result = self.nlp_model.score(normalized)

        # Stage 1C (Gemini Deep Forensics) + Stage 2 (Live Indian Fact-Check) run CONCURRENTLY with hard caps!
        benign_hint = float(fe_result.raw_features.get("benign_greeting_signal", 0.0)) >= 0.55
        if run_factcheck and normalized.clean_text:
            fc_task = asyncio.wait_for(
                self.verifier.verify(
                    normalized.clean_text,
                    run_online=self.settings.enable_live_factcheck,
                    benign_hint=benign_hint,
                ),
                timeout=14.0,
            )
            gem_task = asyncio.wait_for(
                asyncio.to_thread(run_gemini_forensics_sync, normalized, fe_result, nlp_result),
                timeout=11.5,
            )
            fc_res, gem_res = await asyncio.gather(fc_task, gem_task, return_exceptions=True)
            if isinstance(fc_res, FactCheckResult):
                fc_result = fc_res
            elif isinstance(fc_res, asyncio.TimeoutError):
                logger.warning("Stage 2 Fact-Check hit 14s safety cap; returning Stage 1 + offline verdict.")
                fc_result = FactCheckResult(
                    ran=True,
                    status="timeout",
                    online_verdict="UNVERIFIED",
                    summary="Online fact-check took too long; showing local Writing & Language analysis.",
                )
            else:
                fc_result = FactCheckResult(ran=False, status="error", online_verdict="UNVERIFIED")

            if isinstance(gem_res, GeminiForensicsResult):
                gemini_result = gem_res
            else:
                if isinstance(gem_res, asyncio.TimeoutError):
                    logger.warning("Stage 1C Gemini Forensics hit 11.5s safety cap; falling back to local score.")
                gemini_result = GeminiForensicsResult(available=False)
        else:
            fc_result = FactCheckResult(
                ran=False,
                status="skipped_disabled" if not run_factcheck else "skipped_empty",
                online_verdict="NOT_APPLICABLE",
            )
            gemini_result = GeminiForensicsResult(available=False)

        # Final Calibrated Fusion Verdict & Flagging
        fusion_result = self.fusion.fuse(fe_result, nlp_result, fc_result, gemini_result)

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        response = AnalysisResponse(
            request_id=req_id,
            latency_ms=elapsed_ms,
            input_summary=normalized,
            fe=fe_result,
            nlp=nlp_result,
            gemini_forensics=gemini_result,
            fusion=fusion_result,
            factcheck=fc_result,
        )
        self.history.appendleft(response)
        return response

    async def analyze_text_or_url(
        self,
        text: str,
        run_factcheck: bool = True,
        forwarded_many_times: bool = False,
    ) -> AnalysisResponse:
        normalized = await ingest_text_or_url(text, forwarded_many_times=forwarded_many_times)
        return await self.analyze_normalized(normalized, run_factcheck=run_factcheck)

    async def analyze_upload(
        self,
        filename: str,
        file_bytes: bytes,
        content_type: str = "",
        run_factcheck: bool = True,
        anonymize_senders: bool = True,
    ) -> AnalysisResponse:
        normalized = await ingest_uploaded_file(
            filename=filename,
            file_bytes=file_bytes,
            content_type=content_type,
            anonymize_senders=anonymize_senders,
            use_gemini_vision=run_factcheck and self.settings.has_gemini_key,
        )
        return await self.analyze_normalized(normalized, run_factcheck=run_factcheck)

    async def analyze_batch_chat(
        self,
        filename: str,
        file_bytes: bytes,
        anonymize_senders: bool = True,
        max_messages: int = 200,
    ) -> BatchChatResponse:
        t0 = time.perf_counter()
        req_id = str(uuid.uuid4())[:8]

        messages, resolved_name, warnings = parse_any_chat_export(
            filename, file_bytes, anonymize_senders=anonymize_senders
        )
        if len(messages) > max_messages:
            warnings.append(f"Chat has {len(messages)} messages; scored the most recent {max_messages}.")
            messages = messages[-max_messages:]

        # Batch Stage 1A + Stage 1B (fast local RTX 4050 inference)
        norms = [ingest_text(m.text, forwarded_many_times=m.is_forwarded_hint) for m in messages]
        fe_results = [self.fe_model.score(n) for n in norms]
        nlp_results = self.nlp_model.score_batch([n.clean_text for n in norms])

        scored: list[ChatMessageFlag] = []
        reason_counter: Counter[str] = Counter()
        caution_cnt = 0
        high_cnt = 0
        low_cnt = 0

        for msg, fe_r, nlp_r in zip(messages, fe_results, nlp_results):
            fused = self.fusion.fuse(fe_r, nlp_r, None)
            if fused.risk_tier == RiskTier.LOW_RISK:
                low_cnt += 1
            elif fused.risk_tier == RiskTier.CAUTION:
                caution_cnt += 1
            else:
                high_cnt += 1

            if fused.risk_tier != RiskTier.LOW_RISK:
                for r in fused.flag_reasons:
                    reason_counter[r] += 1

            scored.append(
                ChatMessageFlag(
                    index=msg.index,
                    timestamp=msg.timestamp,
                    sender=msg.sender,
                    text=msg.text,
                    risk_score_0_100=fused.final_score_0_100,
                    risk_tier=fused.risk_tier,
                    flag_reasons=fused.flag_reasons,
                    fe_score_0_100=fe_r.score_0_100,
                    nlp_score_0_100=nlp_r.score_0_100,
                    spans=fe_r.spans,
                )
            )

        flagged = [m for m in scored if m.risk_tier != RiskTier.LOW_RISK]
        flagged.sort(key=lambda m: m.risk_score_0_100, reverse=True)
        top_triggers = [{"reason": r, "count": c} for r, c in reason_counter.most_common(6)]

        gemini_chat_summary = ""
        gemini_model_used = ""
        if self.settings.has_gemini_key and scored:
            try:
                gemini_chat_summary, gemini_model_used = await asyncio.to_thread(
                    _summarize_chat_with_gemini_sync,
                    len(messages),
                    high_cnt,
                    caution_cnt,
                    low_cnt,
                    flagged,
                )
            except Exception as exc:
                logger.debug("Gemini chat summary skipped (%s).", type(exc).__name__)

        return BatchChatResponse(
            request_id=req_id,
            filename=resolved_name,
            total_messages_parsed=len(messages),
            flagged_count=len(flagged),
            caution_count=caution_cnt,
            high_risk_count=high_cnt,
            low_risk_count=low_cnt,
            anonymized=anonymize_senders,
            top_triggers=top_triggers,
            flagged_messages=flagged,
            all_messages=scored,
            gemini_chat_summary=gemini_chat_summary,
            gemini_model_used=gemini_model_used,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 1),
            warnings=warnings,
        )

    def health(self) -> HealthResponse:
        cuda_ok = torch.cuda.is_available()
        gpu_name = None
        vram_alloc = None
        vram_total = None
        if cuda_ok:
            gpu_name = torch.cuda.get_device_name(0)
            vram_alloc = round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1)
            vram_total = round(torch.cuda.get_device_properties(0).total_memory / (1024 * 1024), 1)

        return HealthResponse(
            status="ok",
            app_name=self.settings.app_name,
            version=self.settings.app_version,
            device=self.settings.device,
            cuda_available=cuda_ok,
            gpu_name=gpu_name,
            vram_allocated_mb=vram_alloc,
            vram_total_mb=vram_total,
            models={
                "fe_lightgbm_shap": self.fe_model.loaded,
                "muril_finetuned": self.nlp_model.loaded,
                "hybrid_fusion_meta": self.fusion.loaded,
                "offline_faiss": self.faiss_index.loaded,
                "gemini_primary_model": self.settings.gemini_primary_model,
                "gemini_fast_model": self.settings.gemini_fast_model,
                "live_ifcn_crawler": self.settings.enable_web_crawler,
            },
            gemini_configured=self.settings.has_gemini_key,
            google_factcheck_configured=self.settings.has_google_factcheck_key,
            faiss_index_count=len(self.faiss_index.records),
            ffmpeg_available=resolve_ffmpeg_exe() is not None,
        )


_pipeline_instance: MisinfoPipeline | None = None


def get_pipeline() -> MisinfoPipeline:
    global _pipeline_instance
    if _pipeline_instance is None:
        _pipeline_instance = MisinfoPipeline()
    return _pipeline_instance
