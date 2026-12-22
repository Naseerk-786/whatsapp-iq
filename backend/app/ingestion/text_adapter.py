from __future__ import annotations

import re
import unicodedata
from typing import Any

from app.schemas import InputFormat, NormalizedInput

URL_REGEX = re.compile(
    r"(?:https?://|www\.)[^\s<>\"'\)\]]+",
    re.IGNORECASE,
)

# WhatsApp formatting patterns
WA_BOLD_RE = re.compile(r"(?<!\w)\*([^\*\n]{1,200}?)\*(?!\w)")
WA_ITALIC_RE = re.compile(r"(?<!\w)_([^_\n]{1,200}?)_(?!\w)")
WA_STRIKE_RE = re.compile(r"(?<!\w)~([^~\n]{1,200}?)~(?!\w)")

FORWARDED_MANY_RE = re.compile(
    r"\b(?:forwarded\s+many\s+times|forward(?:ed)?\s+as\s+received|received\s+as\s+sent|"
    r"copied\s+as\s+received|jaisa\s+aaya\s+waisa\s+bheja)\b",
    re.IGNORECASE,
)
FORWARDED_SINGLE_RE = re.compile(r"^\s*forwarded\b", re.IGNORECASE | re.MULTILINE)


def count_unicode_spoofed_chars(text: str) -> int:
    """Count mathematical alphanumeric styled characters often used to spoof bold/italic in forwards."""
    count = 0
    for ch in text:
        cp = ord(ch)
        if 0x1D400 <= cp <= 0x1D7FF:
            count += 1
    return count


def extract_urls(text: str) -> list[str]:
    found = []
    seen = set()
    for m in URL_REGEX.findall(text):
        cleaned = m.rstrip(".,;:!?)'\"")
        if cleaned.startswith("www."):
            cleaned = "https://" + cleaned
        if cleaned not in seen:
            seen.add(cleaned)
            found.append(cleaned)
    return found


def normalize_text_for_nlp(text: str) -> str:
    """NFKC-normalize styled Unicode, collapse excessive whitespace, keep Hinglish/punctuation intact."""
    norm = unicodedata.normalize("NFKC", text)
    # Remove zero-width characters commonly used to evade keyword filters
    norm = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", norm)
    # Collapse excessive spaces/blank lines
    norm = re.sub(r"[ \t]+", " ", norm)
    norm = re.sub(r"\n{3,}", "\n\n", norm)
    return norm.strip()


def extract_text_metadata(text: str, forwarded_many_times: bool = False) -> dict[str, Any]:
    spoofed_count = count_unicode_spoofed_chars(text)
    bold_spans = len(WA_BOLD_RE.findall(text))
    italic_spans = len(WA_ITALIC_RE.findall(text))
    strike_spans = len(WA_STRIKE_RE.findall(text))
    fwd_many_detected = bool(forwarded_many_times or FORWARDED_MANY_RE.search(text))
    fwd_single_detected = bool(FORWARDED_SINGLE_RE.search(text))
    zwsp_count = len(re.findall(r"[\u200b-\u200f\ufeff]", text))
    return {
        "unicode_spoofed_font_count": spoofed_count,
        "whatsapp_bold_span_count": bold_spans,
        "whatsapp_italic_span_count": italic_spans,
        "whatsapp_strike_span_count": strike_spans,
        "forwarded_many_times": fwd_many_detected,
        "forwarded_label_detected": fwd_single_detected or fwd_many_detected,
        "zero_width_char_count": zwsp_count,
        "char_count": len(text),
        "line_count": len([ln for ln in text.splitlines() if ln.strip()]),
    }


def ingest_text(text: str, forwarded_many_times: bool = False) -> NormalizedInput:
    raw_text = text.strip()
    urls = extract_urls(raw_text)
    meta = extract_text_metadata(raw_text, forwarded_many_times=forwarded_many_times)
    clean_text = normalize_text_for_nlp(raw_text)
    return NormalizedInput(
        format_type=InputFormat.TEXT,
        raw_text=raw_text,
        clean_text=clean_text,
        extracted_urls=urls,
        metadata_cues=meta,
        media_info={"source": "direct_text"},
        warnings=[],
    )
