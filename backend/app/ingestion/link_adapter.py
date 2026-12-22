from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from app.ingestion.text_adapter import extract_text_metadata, extract_urls, normalize_text_for_nlp
from app.schemas import InputFormat, NormalizedInput

logger = logging.getLogger(__name__)

URL_SHORTENERS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "rb.gy",
    "shorturl.at",
    "cutt.ly",
    "is.gd",
    "goo.gl",
    "ow.ly",
    "tiny.cc",
    "s.id",
    "wa.me",
}
SHADY_TLDS = (".xyz", ".top", ".click", ".buzz", ".tk", ".ml", ".ga", ".cf", ".gq", ".monster", ".shop", ".info", ".icu")
OFFICIAL_SUFFIXES = (".gov.in", ".nic.in", "rbi.org.in", "who.int", "un.org", "unesco.org", "pib.gov.in", "aiims.edu", "isro.gov.in", "icmr.gov.in", "imd.gov.in", "uidai.gov.in", "eci.gov.in")
IMPERSONATION_KEYWORDS = ("rbi", "sbi", "hdfc", "icici", "uidai", "aadhaar", "pan", "epfo", "pm-kisan", "pmkisan", "yojana", "free-recharge", "jio-free", "airtel-free", "lottery", "kbc", "gov-india", "modi-scheme")
LOGIN_WALLED_HOSTS = ("instagram.com", "www.instagram.com", "facebook.com", "www.facebook.com", "fb.watch", "m.facebook.com")
YOUTUBE_HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be")
RAW_IP_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


def analyze_url_forensics(url: str) -> dict[str, Any]:
    """Deterministic URL risk inspection for WhatsApp links."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    is_https = parsed.scheme.lower() == "https"
    is_shortener = host in URL_SHORTENERS
    is_official = any(host == s.lstrip(".") or host.endswith(s) for s in OFFICIAL_SUFFIXES)
    is_shady_tld = any(host.endswith(tld) for tld in SHADY_TLDS)
    is_raw_ip = bool(RAW_IP_RE.match(host))
    has_impersonation = bool(not is_official and any(kw in host or kw in parsed.path.lower() for kw in IMPERSONATION_KEYWORDS))
    has_excess_hyphens = host.count("-") >= 3
    has_many_subdomains = host.count(".") >= 4

    risk = 0.0
    reasons: list[str] = []
    if is_shortener:
        risk += 0.25
        reasons.append(f"URL shortener ({host})")
    if is_shady_tld:
        risk += 0.30
        reasons.append(f"High-risk TLD ({host})")
    if is_raw_ip:
        risk += 0.40
        reasons.append("Raw IP address URL")
    if has_impersonation:
        risk += 0.40
        reasons.append("Possible Indian brand/government lookalike domain")
    if not is_https:
        risk += 0.10
        reasons.append("Non-HTTPS insecure link")
    if has_excess_hyphens or has_many_subdomains:
        risk += 0.15
        reasons.append("Suspicious domain structure")
    if is_official:
        risk = 0.0
        reasons = ["Verified official domain"]

    return {
        "url": url,
        "host": host,
        "is_https": is_https,
        "is_shortener": is_shortener,
        "is_official_domain": is_official,
        "is_shady_tld": is_shady_tld,
        "is_raw_ip": is_raw_ip,
        "has_impersonation_cue": has_impersonation,
        "url_risk_score": round(min(risk, 1.0), 3),
        "reasons": reasons,
    }


async def _expand_short_url(url: str, max_hops: int = 3) -> str:
    """Safely follow redirects for URL shorteners without downloading bodies."""
    try:
        async with httpx.AsyncClient(follow_redirects=True, max_redirects=max_hops, timeout=5.0) as client:
            resp = await client.head(url, headers={"User-Agent": "Mozilla/5.0 WhatsAppMisinfoScorer/1.0"})
            return str(resp.url)
    except Exception:
        return url


def _extract_youtube_info(url: str) -> tuple[str, dict[str, Any]]:
    """Fetch title, uploader, description & basic info from YouTube without downloading video."""
    import yt_dlp

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": False,
        "socket_timeout": 8,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
    title = info.get("title") or ""
    uploader = info.get("uploader") or ""
    desc = (info.get("description") or "")[:1500]
    text = "\n".join(p for p in [title, f"Channel: {uploader}" if uploader else "", desc] if p).strip()
    return text, {
        "title": title,
        "uploader": uploader,
        "duration_seconds": info.get("duration"),
        "view_count": info.get("view_count"),
        "extractor": "yt-dlp",
    }


async def _fetch_article_text(url: str) -> tuple[str, dict[str, Any], list[str]]:
    warnings: list[str] = []
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()

    if host in LOGIN_WALLED_HOSTS:
        warnings.append(
            f"{host} blocks automated scraping behind login walls. Please download the reel/video "
            "or upload a screenshot to analyze it directly."
        )
        return url, {"host": host, "blocked_reason": "login_walled"}, warnings

    if host in YOUTUBE_HOSTS:
        try:
            yt_text, yt_meta = _extract_youtube_info(url)
            return yt_text, yt_meta, warnings
        except Exception as exc:
            warnings.append(f"Could not extract YouTube metadata: {exc}")

    # Standard web article extraction via httpx + trafilatura
    try:
        async with httpx.AsyncClient(follow_redirects=True, max_redirects=4, timeout=8.0) as client:
            resp = await client.get(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            )
            final_url = str(resp.url)
            html = resp.text[:400_000]
    except Exception as exc:
        warnings.append(f"Could not fetch URL content ({exc}); scoring URL forensics only.")
        return url, {"fetch_error": str(exc)}, warnings

    extracted = ""
    title = ""
    try:
        import trafilatura

        extracted = trafilatura.extract(html, include_comments=False, include_tables=False) or ""
        meta = trafilatura.extract_metadata(html)
        if meta and getattr(meta, "title", None):
            title = meta.title
    except Exception as exc:
        logger.warning("trafilatura error: %s", exc)

    if not extracted:
        try:
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(html, "lxml")
            title = title or (soup.title.string.strip() if soup.title and soup.title.string else "")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            extracted = " ".join(soup.get_text(" ").split())[:4000]
        except Exception:
            pass

    combined = "\n\n".join(p for p in [title, extracted[:4000]] if p).strip()
    if not combined:
        warnings.append("Page returned minimal readable text; scoring URL forensics only.")
        combined = final_url

    return combined, {"title": title, "final_url": final_url, "extractor": "httpx+trafilatura"}, warnings


async def ingest_link(url: str, original_text: str = "", forwarded_many_times: bool = False) -> NormalizedInput:
    """Ingest a URL (standalone or paired with WhatsApp caption text)."""
    clean_url = url.strip()
    if clean_url.startswith("www."):
        clean_url = "https://" + clean_url

    initial_forensics = analyze_url_forensics(clean_url)
    resolved_url = clean_url
    if initial_forensics["is_shortener"]:
        resolved_url = await _expand_short_url(clean_url)
    final_forensics = analyze_url_forensics(resolved_url) if resolved_url != clean_url else initial_forensics

    fetched_text, fetch_meta, warnings = await _fetch_article_text(resolved_url)
    if original_text.strip() and original_text.strip() != url.strip():
        raw_text = f"{original_text.strip()}\n\n[Linked Page Content]\n{fetched_text}".strip()
    else:
        raw_text = fetched_text

    urls = extract_urls(raw_text)
    for u in (clean_url, resolved_url):
        if u not in urls:
            urls.insert(0, u)

    meta = extract_text_metadata(raw_text, forwarded_many_times=forwarded_many_times)
    meta["url_forensics"] = final_forensics
    meta["suspicious_url_score"] = max(initial_forensics["url_risk_score"], final_forensics["url_risk_score"])
    meta["has_verified_official_url"] = final_forensics["is_official_domain"]

    return NormalizedInput(
        format_type=InputFormat.URL,
        raw_text=raw_text,
        clean_text=normalize_text_for_nlp(raw_text),
        extracted_urls=urls,
        metadata_cues=meta,
        media_info={"url_forensics": final_forensics, "fetch": fetch_meta},
        warnings=warnings,
    )
