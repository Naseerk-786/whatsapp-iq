from __future__ import annotations

import asyncio
import logging
import re
from urllib.parse import quote, quote_plus

import feedparser
import httpx

from app.schemas import FactCheckEvidence

logger = logging.getLogger(__name__)

# Free, fast live Indian IFCN fact-check search RSS feeds
IFCN_FEEDS: list[tuple[str, str]] = [
    ("Vishvas News", "https://www.vishvasnews.com/english/feed/?s={query}"),
    ("Fact Crescendo", "https://english.factcrescendo.com/feed/?s={query}"),
    ("Alt News", "https://www.altnews.in/feed/?s={query}"),
    ("Factly", "https://factly.in/feed/?s={query}"),
]

# Google News India RSS — indexes BOOM Live, PIB Fact Check, India Today, Quint WebQoof, Alt News, Factly, etc.
GNEWS_RSS_TEMPLATE = "https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"

# Google News Global RSS — indexes Reuters, AP Fact Check, AFP, Snopes, PolitiFact, Full Fact, BBC, WHO, NASA, etc.
GNEWS_GLOBAL_RSS_TEMPLATE = "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"

WIKIPEDIA_API_URL = "https://en.wikipedia.org/w/api.php"

TRUSTED_FC_PUBLISHERS: tuple[str, ...] = (
    "boom", "alt news", "factly", "vishvas", "pib", "fact crescendo", "quint",
    "webqoof", "india today", "newschecker", "afp", "reuters", "sm hoax",
    "logically", "times of india", "hindu", "indian express", "ndtv",
    "snopes", "politifact", "full fact", "ap news", "associated press", "bbc",
    "usa today", "lead stories", "science feedback", "health feedback",
    "who", "nasa", "cdc",
)

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were", "has", "have",
    "had", "will", "not", "all", "into", "been", "about", "after", "before", "their", "they",
    "whatsapp", "message", "viral", "claim", "fact", "check", "news", "share", "forward",
    "declared", "officially", "right", "now", "groups", "every", "please",
}


def _extract_keywords(query: str, max_words: int = 6) -> str:
    tokens = [t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", query)]
    seen: set[str] = set()
    filtered: list[str] = []
    for t in tokens:
        if t not in STOPWORDS and t not in seen:
            seen.add(t)
            filtered.append(t)
    return " ".join(filtered[:max_words])


def _infer_verdict_from_title(title: str) -> str:
    low = title.lower()
    if any(
        w in low
        for w in (
            "fake", "false", "no,", "no ", "hoax", "did not", "does not",
            "not true", "debunk", "scam", "phishing", "fabricated", "baseless", "morphed",
        )
    ):
        return "DEBUNKED"
    if any(w in low for w in ("misleading", "out of context", "half-truth", "partly false")):
        return "MISLEADING"
    if any(w in low for w in ("confirmed true", "officially announced", "it is true")):
        return "VERIFIED_TRUE"
    return "REVIEWED"


def _strip_html(raw: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw or "")).strip()


async def _fetch_ifcn_feed(
    client: httpx.AsyncClient,
    publisher: str,
    url_template: str,
    keywords: str,
) -> list[FactCheckEvidence]:
    url = url_template.format(query=quote_plus(keywords))
    try:
        resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0 WhatsAppMisinfoScorer/1.0"})
        if resp.status_code != 200 or not resp.text.strip():
            return []
        parsed = feedparser.parse(resp.text)
        kw_set = set(keywords.lower().split())
        hits: list[FactCheckEvidence] = []
        for entry in (parsed.entries or [])[:5]:
            title = str(entry.get("title") or "").strip()
            link = str(entry.get("link") or "").strip()
            summary = _strip_html(str(entry.get("summary") or ""))[:240]
            pub_date = str(entry.get("published") or "")[:16]
            haystack = f"{title} {summary}".lower()
            overlap = sum(1 for kw in kw_set if kw in haystack)
            if kw_set and overlap >= max(2, len(kw_set) // 2):
                hits.append(
                    FactCheckEvidence(
                        source="ifcn_crawler",
                        publisher=publisher,
                        title=title[:220],
                        verdict=_infer_verdict_from_title(title),
                        url=link,
                        published_date=pub_date,
                        snippet=summary,
                        similarity_score=round(overlap / max(len(kw_set), 1), 3),
                    )
                )
        return hits[:2]
    except Exception as exc:
        logger.debug("IFCN feed %s skipped (%s).", publisher, type(exc).__name__)
        return []


async def _fetch_google_news_factchecks(
    client: httpx.AsyncClient,
    keywords: str,
    max_results: int = 5,
    url_template: str = GNEWS_RSS_TEMPLATE,
    source_tag: str = "google_news_rss",
) -> list[FactCheckEvidence]:
    """Query Google News RSS (India or Global) specifically targeting fact-check articles."""
    g_query = f"{keywords} fact check"
    url = url_template.format(query=quote_plus(g_query))
    try:
        resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0 WhatsAppIQ/2.0"})
        if resp.status_code != 200 or not resp.text.strip():
            return []
        parsed = feedparser.parse(resp.text)
        kw_set = set(keywords.lower().split())
        hits: list[FactCheckEvidence] = []
        for entry in (parsed.entries or [])[:12]:
            raw_title = str(entry.get("title") or "").strip()
            # Google News format: "Headline - Publisher"
            source_obj = entry.get("source")
            publisher = str(source_obj.get("title") if isinstance(source_obj, dict) else "").strip()
            if not publisher and " - " in raw_title:
                raw_title, publisher = raw_title.rsplit(" - ", 1)
            publisher = publisher or "News Source"
            link = str(entry.get("link") or "").strip()
            summary = _strip_html(str(entry.get("summary") or ""))[:220]
            pub_date = str(entry.get("published") or "")[:16]

            haystack = f"{raw_title} {publisher}".lower()
            overlap = sum(1 for kw in kw_set if kw in haystack)
            is_trusted = any(p in publisher.lower() for p in TRUSTED_FC_PUBLISHERS)
            min_needed = 2 if len(kw_set) >= 3 else 1
            if overlap >= min_needed and (is_trusted or "fact check" in raw_title.lower() or "fake" in raw_title.lower()):
                hits.append(
                    FactCheckEvidence(
                        source=source_tag,
                        publisher=publisher,
                        title=raw_title[:220],
                        verdict=_infer_verdict_from_title(raw_title),
                        url=link,
                        published_date=pub_date,
                        snippet=summary,
                        similarity_score=round(overlap / max(len(kw_set), 1), 3),
                    )
                )
        # Prioritize trusted IFCN / global fact-checkers and highest overlap
        hits.sort(
            key=lambda h: (
                1 if any(p in h.publisher.lower() for p in TRUSTED_FC_PUBLISHERS) else 0,
                h.similarity_score or 0.0,
            ),
            reverse=True,
        )
        return hits[:max_results]
    except Exception as exc:
        logger.debug("Google News RSS (%s) skipped (%s).", source_tag, type(exc).__name__)
        return []


async def _fetch_wikipedia_reference(
    client: httpx.AsyncClient,
    keywords: str,
) -> list[FactCheckEvidence]:
    """Query Wikipedia OpenSearch API for encyclopedic global context on scientific/historical claims."""
    try:
        resp = await client.get(
            WIKIPEDIA_API_URL,
            params={
                "action": "query",
                "list": "search",
                "srsearch": keywords,
                "srlimit": 2,
                "utf8": 1,
                "format": "json",
            },
            headers={"User-Agent": "WhatsAppIQ/2.0 (http://127.0.0.1:8000; educational-misinfo-verifier)"},
            timeout=4.0,
        )
        if resp.status_code != 200:
            return []
        data = resp.json()
        results = data.get("query", {}).get("search", []) or []
        kw_set = set(keywords.lower().split())
        min_needed = 2 if len(kw_set) >= 3 else 1
        hits: list[FactCheckEvidence] = []
        for item in results[:2]:
            title = str(item.get("title") or "").strip()
            snippet = _strip_html(str(item.get("snippet") or ""))[:240]
            if not title:
                continue
            haystack = f"{title} {snippet}".lower()
            overlap = sum(1 for kw in kw_set if kw in haystack)
            if overlap >= min_needed:
                wiki_url = f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
                hits.append(
                    FactCheckEvidence(
                        source="wikipedia_global",
                        publisher="Wikipedia Global Reference",
                        title=title[:220],
                        verdict="REFERENCE",
                        url=wiki_url,
                        published_date="",
                        snippet=snippet,
                        similarity_score=round(overlap / max(len(kw_set), 1), 3),
                    )
                )
        return hits
    except Exception as exc:
        logger.debug("Wikipedia reference lookup skipped (%s).", type(exc).__name__)
        return []


async def crawl_indian_ifcn_sites(query: str) -> list[FactCheckEvidence]:
    """Asynchronously crawl Indian IFCN feeds, India & Global Google News RSS, and Wikipedia reference."""
    keywords = _extract_keywords(query, max_words=6)
    if len(keywords.split()) < 2:
        return []
    try:
        async with httpx.AsyncClient(timeout=4.0, follow_redirects=True) as client:
            tasks = [_fetch_ifcn_feed(client, pub, tmpl, keywords) for pub, tmpl in IFCN_FEEDS]
            tasks.append(
                _fetch_google_news_factchecks(
                    client,
                    keywords,
                    max_results=5,
                    url_template=GNEWS_RSS_TEMPLATE,
                    source_tag="google_news_rss",
                )
            )
            tasks.append(
                _fetch_google_news_factchecks(
                    client,
                    keywords,
                    max_results=5,
                    url_template=GNEWS_GLOBAL_RSS_TEMPLATE,
                    source_tag="global_factcheck_rss",
                )
            )
            tasks.append(_fetch_wikipedia_reference(client, keywords))
            results = await asyncio.gather(*tasks, return_exceptions=True)
    except Exception:
        return []

    evidence: list[FactCheckEvidence] = []
    for res in results:
        if isinstance(res, list):
            evidence.extend(res)
    return evidence[:12]
