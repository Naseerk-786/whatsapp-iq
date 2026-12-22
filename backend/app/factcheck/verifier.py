from __future__ import annotations

import asyncio
import logging
import time

from app.config import get_settings
from app.factcheck.claim_extractor import extract_claim_sync
from app.factcheck.gemini_grounding import (
    assess_global_authenticity_with_gemini_sync,
    synthesize_verdict_with_gemini_sync,
)
from app.factcheck.google_factcheck import search_google_factcheck_api
from app.factcheck.offline_faiss import OfflineFAISSDebunkIndex
from app.factcheck.web_crawler import crawl_indian_ifcn_sites
from app.schemas import FactCheckEvidence, FactCheckResult

logger = logging.getLogger(__name__)


def _dedupe_evidence(items: list[FactCheckEvidence]) -> list[FactCheckEvidence]:
    seen: set[str] = set()
    kept: list[FactCheckEvidence] = []
    for ev in items:
        key = (ev.url.lower().rstrip("/") if ev.url else "") or f"{ev.publisher.lower()}:{ev.title.lower()[:60]}"
        if key in seen:
            continue
        seen.add(key)
        kept.append(ev)
    return kept


class FactCheckVerifier:
    """Orchestrates:
       1. Gemini 3.5 Flash-Lite claim distillation (strips emojis/Hinglish forward spam)
       2. Concurrent live Indian IFCN RSS crawl + Google News India RSS + Google Fact Check API + Offline FAISS
       3. Gemini 3.5 Flash-Lite grounded evidence verification & synthesis (zero hallucinated URLs!)
    """

    def __init__(self, faiss_index: OfflineFAISSDebunkIndex) -> None:
        self.settings = get_settings()
        self.faiss = faiss_index

    async def verify(self, text: str, run_online: bool = True, benign_hint: bool = False) -> FactCheckResult:
        if not text or len(text.strip()) < 10:
            return FactCheckResult(ran=False, status="skipped_benign", online_verdict="NOT_APPLICABLE")

        t_start = time.monotonic()

        # 1. Distill English/Hinglish message into checkable claim (hard 7s cap -> deterministic fallback)
        try:
            claim_info = await asyncio.wait_for(asyncio.to_thread(extract_claim_sync, text), timeout=7.0)
        except asyncio.TimeoutError:
            from app.factcheck.claim_extractor import _deterministic_fallback

            logger.warning("Claim extraction timed out at 7s; using deterministic fallback.")
            claim_info = _deterministic_fallback(text)

        if claim_info.is_benign_chatter and not claim_info.has_verifiable_claim:
            return FactCheckResult(
                ran=True,
                status="skipped_benign",
                distilled_claim="",
                claim_category=claim_info.claim_category,
                is_benign_chatter=True,
                online_verdict="NOT_APPLICABLE",
                summary="Message appears to be everyday chatter or a greeting with no checkable viral claim.",
                sources_used=["gemini_claim_triage" if self.settings.has_gemini_key else "local_triage"],
            )

        query_claim = claim_info.core_claim_english or text.strip()[:220]
        search_queries = list(claim_info.search_queries or [query_claim[:110]])
        primary_query = search_queries[0]

        # 2. Always check local offline FAISS debunk index first (<50 ms)
        faiss_hits = await asyncio.to_thread(self.faiss.search, query_claim, 3)

        if not run_online or not self.settings.enable_live_factcheck:
            online_verdict = "DEBUNKED" if faiss_hits else "UNVERIFIED"
            summary = (
                f"Matched {len(faiss_hits)} previously debunked Indian claim(s) in the offline archive."
                if faiss_hits
                else "Live fact-check disabled; no close match found in offline debunk archive."
            )
            return FactCheckResult(
                ran=True,
                status="offline_only",
                distilled_claim=query_claim,
                claim_category=claim_info.claim_category,
                is_benign_chatter=False,
                online_verdict=online_verdict,
                summary=summary,
                evidence=faiss_hits,
                search_queries=search_queries,
                sources_used=["offline_faiss"] if self.faiss.loaded else [],
            )

        # 3. Run live free retrieval sources concurrently
        warnings: list[str] = []
        gfc_task = search_google_factcheck_api(primary_query) if self.settings.has_google_factcheck_key else asyncio.sleep(0, result=[])
        crawl_task = crawl_indian_ifcn_sites(primary_query) if self.settings.enable_web_crawler else asyncio.sleep(0, result=[])

        try:
            gfc_res, crawl_res = await asyncio.wait_for(
                asyncio.gather(gfc_task, crawl_task, return_exceptions=True),
                timeout=self.settings.factcheck_timeout_seconds,
            )
        except asyncio.TimeoutError:
            warnings.append("Live fact-check crawl timed out; falling back to offline archive.")
            gfc_res, crawl_res = [], []

        sources_used: list[str] = []
        all_evidence: list[FactCheckEvidence] = []

        if isinstance(gfc_res, list) and gfc_res:
            sources_used.append("google_factcheck_api")
            all_evidence.extend(gfc_res)

        if isinstance(crawl_res, list) and crawl_res:
            if any(e.source == "ifcn_crawler" for e in crawl_res):
                sources_used.append("ifcn_crawler")
            if any(e.source == "google_news_rss" for e in crawl_res):
                sources_used.append("google_news_rss")
            if any(e.source == "global_factcheck_rss" for e in crawl_res):
                sources_used.append("global_factcheck_rss")
            if any(e.source == "wikipedia_global" for e in crawl_res):
                sources_used.append("wikipedia_global")
            all_evidence.extend(crawl_res)

        if faiss_hits:
            sources_used.append("offline_faiss")
            all_evidence.extend(faiss_hits)

        deduped = _dedupe_evidence(all_evidence)

        # 4. Synthesize verdict strictly over retrieved real evidence using Gemini (if within budget)
        final_verdict = "UNVERIFIED"
        summary = ""
        matched_evidence = deduped

        if deduped and self.settings.has_gemini_key and (time.monotonic() - t_start) < 10.0:
            try:
                syn_verdict, syn_summary, filtered_ev = await asyncio.wait_for(
                    asyncio.to_thread(synthesize_verdict_with_gemini_sync, query_claim, deduped),
                    timeout=7.5,
                )
                if syn_verdict != "UNVERIFIED":
                    final_verdict = syn_verdict
                    summary = syn_summary
                    matched_evidence = filtered_ev
                    sources_used.append("gemini_evidence_verifier")
                elif syn_summary:
                    summary = syn_summary
                    matched_evidence = filtered_ev
            except asyncio.TimeoutError:
                logger.warning("Gemini evidence synthesis hit 7.5s cap; falling back to retrieved evidence.")

        # 4B. Run Gemini Global Authenticity & Consensus Check when no live match resolved the claim (if within budget)
        if (
            self.settings.has_gemini_key
            and (time.monotonic() - t_start) < 9.5
            and (not deduped or (final_verdict == "UNVERIFIED" and not matched_evidence))
        ):
            try:
                glob_verdict, glob_summary, glob_ev = await asyncio.wait_for(
                    asyncio.to_thread(
                        assess_global_authenticity_with_gemini_sync, query_claim, claim_info.claim_category
                    ),
                    timeout=7.5,
                )
                sources_used.append("gemini_global_authenticity")
                if glob_verdict != "UNVERIFIED":
                    final_verdict = glob_verdict
                    summary = glob_summary
                    matched_evidence = glob_ev
                elif glob_summary and not summary:
                    summary = glob_summary
            except asyncio.TimeoutError:
                logger.warning("Gemini global authenticity hit 7.5s cap; continuing with Stage 1 score.")

        # Deterministic backup rating if Gemini didn't override
        if final_verdict == "UNVERIFIED" and matched_evidence:
            if any(
                ev.source in ("google_factcheck_api", "ifcn_crawler", "google_news_rss", "global_factcheck_rss")
                and any(k in ev.verdict.upper() for k in ("FALSE", "FAKE", "DEBUNK"))
                for ev in matched_evidence
            ):
                final_verdict = "DEBUNKED"
            elif any(ev.source == "offline_faiss" and (ev.similarity_score or 0.0) >= 0.78 for ev in faiss_hits):
                final_verdict = "DEBUNKED"
                matched_evidence = faiss_hits
            elif any("MISLEADING" in ev.verdict.upper() for ev in matched_evidence):
                final_verdict = "MISLEADING"

        if not summary:
            if final_verdict == "DEBUNKED" and matched_evidence:
                summary = f"Matched fact-check verdict from {matched_evidence[0].publisher}: {matched_evidence[0].title}"
            elif matched_evidence:
                summary = f"Retrieved {len(matched_evidence)} related source(s). Review linked evidence before sharing."
            else:
                summary = "No matching online debunk found yet; rely on the pre-fact-check FE + MuRIL risk score."

        return FactCheckResult(
            ran=True,
            status="completed",
            distilled_claim=query_claim,
            claim_category=claim_info.claim_category,
            is_benign_chatter=False,
            online_verdict=final_verdict,
            summary=summary,
            evidence=matched_evidence[:8],
            search_queries=search_queries[:5],
            sources_used=sources_used,
            warnings=warnings,
        )
