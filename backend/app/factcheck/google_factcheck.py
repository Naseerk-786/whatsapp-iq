from __future__ import annotations

import logging

import httpx

from app.config import get_settings
from app.schemas import FactCheckEvidence

logger = logging.getLogger(__name__)

FACTCHECK_ENDPOINT = "https://factchecktools.googleapis.com/v1alpha1/claims:search"


async def search_google_factcheck_api(query: str, max_results: int = 5) -> list[FactCheckEvidence]:
    """Query the official Google Fact Check Tools API (ClaimReview from BOOM, Alt News, Factly, PIB, etc.)."""
    settings = get_settings()
    if not settings.has_google_factcheck_key or not query.strip():
        return []

    params = {
        "key": settings.google_factcheck_api_key,
        "query": query[:200],
        "pageSize": max_results,
    }
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(FACTCHECK_ENDPOINT, params=params)
            if resp.status_code != 200:
                logger.warning("Google Fact Check API returned HTTP %s", resp.status_code)
                return []
            data = resp.json()
    except Exception as exc:
        logger.warning("Google Fact Check API error: %s", exc)
        return []

    evidence: list[FactCheckEvidence] = []
    for claim in data.get("claims", []) or []:
        claim_text = str(claim.get("text", "")).strip()
        for rev in claim.get("claimReview", []) or []:
            pub = rev.get("publisher", {}) or {}
            pub_name = str(pub.get("name") or pub.get("site") or "Fact Checker")
            rating = str(rev.get("textualRating") or "Reviewed").strip()
            evidence.append(
                FactCheckEvidence(
                    source="google_factcheck_api",
                    publisher=pub_name,
                    title=str(rev.get("title") or claim_text)[:200],
                    verdict=rating,
                    url=str(rev.get("url") or ""),
                    published_date=str(rev.get("reviewDate") or "")[:10],
                    snippet=claim_text[:240],
                )
            )
    return evidence[:max_results]
