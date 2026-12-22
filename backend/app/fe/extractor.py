from __future__ import annotations

import re
import unicodedata
from typing import Any

import emoji

from app.fe.lexicons import (
    ALERT_EMOJIS,
    BENIGN_GREETING_EMOJIS,
    COMPILED_AUTHORITY,
    COMPILED_BENIGN,
    COMPILED_CURE,
    COMPILED_DENIABILITY,
    COMPILED_FEAR,
    COMPILED_GUILT,
    COMPILED_INSIDER,
    COMPILED_OUTRAGE,
    COMPILED_SCAM,
    COMPILED_SHARE_NOW,
    COMPILED_TIME_PRESSURE,
    FEATURE_NAMES,
    HINGLISH_MARKERS,
    IMPERATIVE_WORDS,
    OFFICIAL_DOMAIN_RE,
)
from app.ingestion.text_adapter import WA_BOLD_RE, count_unicode_spoofed_chars, extract_urls
from app.schemas import FEPillarScore, HighlightSpan, NormalizedInput

WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]*")
PUNCT_BURST_RE = re.compile(r"[!?]{2,}")
URL_STRIP_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


def _match_patterns(
    text: str,
    compiled_list: list[tuple[re.Pattern[str], str]],
    category: str,
    label: str,
    severity: str,
    spans: list[HighlightSpan],
    triggered: list[str],
) -> int:
    hits = 0
    for pattern, reason in compiled_list:
        for m in pattern.finditer(text):
            hits += 1
            if reason not in triggered:
                triggered.append(reason)
            spans.append(
                HighlightSpan(
                    start=m.start(),
                    end=m.end(),
                    text=m.group(0),
                    category=category,
                    label=label,
                    reason=reason,
                    severity=severity,
                )
            )
    return hits


def _dedupe_spans(spans: list[HighlightSpan]) -> list[HighlightSpan]:
    """Keep highest-severity non-overlapping highlight spans sorted by start offset."""
    sev_rank = {"high": 3, "medium": 2, "low": 1}
    ordered = sorted(spans, key=lambda s: (-sev_rank.get(s.severity, 1), -(s.end - s.start), s.start))
    kept: list[HighlightSpan] = []
    for cand in ordered:
        overlaps = any(not (cand.end <= k.start or cand.start >= k.end) for k in kept)
        if not overlaps:
            kept.append(cand)
    kept.sort(key=lambda s: s.start)
    return kept[:40]


def _extract_emoji_stats(text: str) -> tuple[int, int, int, int, float]:
    """Return (total_emojis, alert_emojis, benign_emojis, max_run, bullet_line_ratio)."""
    emoji_list = emoji.emoji_list(text)
    total = len(emoji_list)
    alert_count = 0
    benign_count = 0
    for item in emoji_list:
        em = item["emoji"]
        if em in ALERT_EMOJIS:
            alert_count += 1
        elif em in BENIGN_GREETING_EMOJIS:
            benign_count += 1

    # Max consecutive emoji run (allowing spaces between emojis)
    max_run = 0
    cur_run = 0
    prev_end = -1
    for item in emoji_list:
        start = item["match_start"]
        end = item["match_end"]
        between = text[prev_end:start] if prev_end >= 0 else ""
        if prev_end >= 0 and len(between) <= 2 and between.strip() == "":
            cur_run += 1
        else:
            cur_run = 1
        max_run = max(max_run, cur_run)
        prev_end = end

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if lines:
        bullet_lines = sum(
            1 for ln in lines if emoji.is_emoji(ln[0]) or any(ln.startswith(e) for e in ALERT_EMOJIS)
        )
        bullet_ratio = bullet_lines / len(lines)
    else:
        bullet_ratio = 0.0

    return total, alert_count, benign_count, max_run, bullet_ratio


def _quick_url_risk(urls: list[str], meta: dict[str, Any]) -> tuple[float, bool]:
    if "suspicious_url_score" in meta:
        return float(meta.get("suspicious_url_score", 0.0)), bool(meta.get("has_verified_official_url", False))
    if not urls:
        return 0.0, False
    from app.ingestion.link_adapter import analyze_url_forensics

    stats = [analyze_url_forensics(u) for u in urls[:5]]
    return max(s["url_risk_score"] for s in stats), any(s["is_official_domain"] for s in stats)


def extract_features(
    normalized: NormalizedInput,
) -> tuple[dict[str, float], list[FEPillarScore], list[HighlightSpan]]:
    """Compute all 28 India-specific WhatsApp features, 6 pillar scores, and inline highlight spans."""
    raw = normalized.raw_text or ""
    # Use NFKC text for regex/lexical matching so Unicode spoofed fonts like 𝐔𝐑𝐆𝐄𝐍𝐓 still match!
    # Keep raw length alignment for highlighting by checking spoofed count on raw first.
    spoofed_chars = int(
        normalized.metadata_cues.get("unicode_spoofed_font_count", count_unicode_spoofed_chars(raw))
    )
    match_text = unicodedata.normalize("NFKC", raw)
    # Remove zero-width evasion chars only if present; preserve positions otherwise
    text_no_urls = URL_STRIP_RE.sub(" ", match_text)

    spans: list[HighlightSpan] = []

    # ---- Pillar 1: Typography & Shouting ----
    words = WORD_RE.findall(text_no_urls)
    word_count = max(len(words), 1)
    eligible_words = [w for w in words if len(w) >= 2]
    all_caps_words = [w for w in eligible_words if w.isupper() and w.isalpha()]
    all_caps_word_ratio = len(all_caps_words) / max(len(eligible_words), 1)

    alpha_chars = [c for c in text_no_urls if c.isalpha() and c.isascii()]
    all_caps_char_ratio = sum(1 for c in alpha_chars if c.isupper()) / max(len(alpha_chars), 1)

    bold_matches = list(WA_BOLD_RE.finditer(match_text))
    bold_span_count = int(normalized.metadata_cues.get("whatsapp_bold_span_count", len(bold_matches)))
    for m in bold_matches[:5]:
        spans.append(
            HighlightSpan(
                start=m.start(),
                end=m.end(),
                text=m.group(0),
                category="typography",
                label="Sensational Bold",
                reason="WhatsApp *bold* emphasis formatting",
                severity="low",
            )
        )

    burst_matches = list(PUNCT_BURST_RE.finditer(match_text))
    excl_burst_count = len(burst_matches)
    for m in burst_matches[:6]:
        spans.append(
            HighlightSpan(
                start=m.start(),
                end=m.end(),
                text=m.group(0),
                category="typography",
                label="Punctuation Burst",
                reason="Repeated exclamation/question marks heighten alarm",
                severity="low",
            )
        )

    non_empty_lines = [ln for ln in match_text.splitlines() if ln.strip()]
    avg_words_per_line = word_count / max(len(non_empty_lines), 1)
    line_break_burstiness = 0.0
    if len(non_empty_lines) >= 3:
        line_break_burstiness = min(1.0, (len(non_empty_lines) / max(avg_words_per_line, 1.0)) * 0.45)

    typo_signals: list[str] = []
    if all_caps_word_ratio >= 0.25:
        typo_signals.append(f"High ALL-CAPS ratio ({all_caps_word_ratio:.0%})")
    if spoofed_chars >= 4:
        typo_signals.append(f"Unicode spoofed bold text ({spoofed_chars} chars)")
    if bold_span_count >= 2:
        typo_signals.append(f"{bold_span_count} WhatsApp *bold* emphasis blocks")
    if excl_burst_count >= 1:
        typo_signals.append(f"{excl_burst_count} punctuation bursts (!!! / ?!)")
    if normalized.metadata_cues.get("sensational_banner_hint"):
        typo_signals.append("Red/yellow sensational poster banner detected")

    # ---- Pillar 2: Emoji & Visual Spam ----
    total_emojis, alert_emojis, benign_emojis, max_emoji_run, emoji_bullet_ratio = _extract_emoji_stats(raw)
    emoji_density = min(2.0, total_emojis / word_count)

    emoji_signals: list[str] = []
    if alert_emojis >= 2:
        emoji_signals.append(f"{alert_emojis} alert/panic emojis")
    if max_emoji_run >= 3:
        emoji_signals.append(f"Repeated emoji streak ({max_emoji_run}x)")
    if emoji_bullet_ratio >= 0.35:
        emoji_signals.append("Emoji-bullet list formatting")

    # ---- Pillar 3: Urgency & Chain-Forward Coercion ----
    urgency_signals: list[str] = []
    share_hits = _match_patterns(match_text, COMPILED_SHARE_NOW, "urgency", "Share-Now Coercion", "high", spans, urgency_signals)
    time_hits = _match_patterns(match_text, COMPILED_TIME_PRESSURE, "urgency", "Time Pressure", "high", spans, urgency_signals)
    deniability_hits = _match_patterns(match_text, COMPILED_DENIABILITY, "source", "Unverified Relay", "medium", spans, urgency_signals)
    guilt_hits = _match_patterns(match_text, COMPILED_GUILT, "urgency", "Guilt Coercion", "high", spans, urgency_signals)

    lower_words = [w.lower() for w in words]
    imperative_hits = sum(1 for w in lower_words if w in IMPERATIVE_WORDS)
    imperative_density = min(1.0, imperative_hits / word_count)

    # ---- Pillar 4: Unverifiable Authority Spoofing ----
    auth_signals: list[str] = []
    authority_hits = _match_patterns(match_text, COMPILED_AUTHORITY, "authority", "Authority Claim", "medium", spans, auth_signals)
    insider_hits = _match_patterns(match_text, COMPILED_INSIDER, "authority", "Vague Insider Source", "high", spans, auth_signals)

    urls = normalized.extracted_urls or extract_urls(match_text)
    suspicious_url_score, url_is_official = _quick_url_risk(urls, normalized.metadata_cues)
    has_official_domain = 1.0 if (url_is_official or bool(OFFICIAL_DOMAIN_RE.search(match_text))) else 0.0
    unverified_authority_gap = 1.0 if ((authority_hits > 0 or insider_hits > 0) and has_official_domain == 0.0) else 0.0
    if unverified_authority_gap:
        auth_signals.append("Authority/insider cited with no official .gov.in/.org.in link")
    if has_official_domain:
        auth_signals.append("Contains verifiable official domain (.gov.in/.nic.in/.org.in)")

    # ---- Pillar 5: Emotional & Scam Intensity ----
    emotion_signals: list[str] = []
    fear_hits = _match_patterns(match_text, COMPILED_FEAR, "emotion", "Fear / Panic", "high", spans, emotion_signals)
    cure_hits = _match_patterns(match_text, COMPILED_CURE, "health", "Miracle Cure Claim", "high", spans, emotion_signals)
    scam_hits = _match_patterns(match_text, COMPILED_SCAM, "scam", "Financial / KYC Bait", "high", spans, emotion_signals)
    outrage_hits = _match_patterns(match_text, COMPILED_OUTRAGE, "emotion", "Outrage Rhetoric", "high", spans, emotion_signals)

    fear_score = min(1.0, fear_hits / 2.5)
    cure_score = min(1.0, cure_hits / 1.5)
    scam_score = min(1.0, scam_hits / 2.0)
    outrage_score = min(1.0, outrage_hits / 2.0)
    sentiment_extremity = min(
        1.0,
        (fear_hits + cure_hits + scam_hits + outrage_hits + guilt_hits) * 0.22
        + all_caps_word_ratio * 0.45
        + min(excl_burst_count, 4) * 0.12
        + min(alert_emojis, 5) * 0.08,
    )

    # ---- Pillar 6: Source, Script & Benign Forensics ----
    source_signals: list[str] = []
    fwd_many_flag = 1.0 if (normalized.metadata_cues.get("forwarded_many_times") or deniability_hits > 0) else 0.0
    if fwd_many_flag:
        source_signals.append("Forwarded-many-times / relay cue detected")
    if suspicious_url_score >= 0.25:
        source_signals.append(f"Suspicious link forensics score ({suspicious_url_score:.2f})")
    if normalized.metadata_cues.get("circular_spoof_cue"):
        source_signals.append("Circular/official-notice style PDF missing .gov.in domain")
        suspicious_url_score = max(suspicious_url_score, 0.35)

    hinglish_hits = sum(1 for w in lower_words if w in HINGLISH_MARKERS)
    hinglish_ratio = min(1.0, hinglish_hits / word_count)

    # Benign greeting / everyday calibration signal
    benign_regex_hits = sum(1 for pat in COMPILED_BENIGN if pat.search(match_text))
    risk_substance = fear_hits + cure_hits + scam_hits + outrage_hits + authority_hits + insider_hits + (1 if suspicious_url_score >= 0.25 else 0)
    benign_signal = 0.0
    if benign_regex_hits > 0 and risk_substance == 0:
        benign_signal = min(1.0, 0.65 + 0.2 * (benign_regex_hits - 1) + (0.15 if benign_emojis >= 1 else 0.0))
        source_signals.append("Matches benign Indian greeting / everyday message pattern")
    elif benign_emojis >= 2 and risk_substance == 0 and share_hits == 0 and time_hits == 0:
        benign_signal = 0.55

    # Assemble exact 28-feature dict
    features: dict[str, float] = {
        "all_caps_word_ratio": round(float(all_caps_word_ratio), 4),
        "all_caps_char_ratio": round(float(all_caps_char_ratio), 4),
        "whatsapp_bold_span_count": float(min(bold_span_count, 20)),
        "unicode_spoofed_font_count": float(min(spoofed_chars, 200)),
        "exclamation_burst_count": float(min(excl_burst_count, 20)),
        "line_break_burstiness": round(float(line_break_burstiness), 4),
        "emoji_density": round(float(emoji_density), 4),
        "alert_emoji_count": float(min(alert_emojis, 30)),
        "max_consecutive_emoji_run": float(min(max_emoji_run, 20)),
        "emoji_bullet_line_ratio": round(float(emoji_bullet_ratio), 4),
        "share_now_phrase_hits": float(min(share_hits, 10)),
        "time_pressure_hits": float(min(time_hits, 10)),
        "plausible_deniability_cue": float(1.0 if deniability_hits > 0 else 0.0),
        "guilt_coercion_hits": float(min(guilt_hits, 10)),
        "imperative_verb_density": round(float(imperative_density), 4),
        "indian_authority_hits": float(min(authority_hits, 10)),
        "vague_insider_source_hits": float(min(insider_hits, 10)),
        "has_verified_official_domain": float(has_official_domain),
        "unverified_authority_gap": float(unverified_authority_gap),
        "fear_panic_score": round(float(fear_score), 4),
        "miracle_cure_score": round(float(cure_score), 4),
        "financial_bait_score": round(float(scam_score), 4),
        "outrage_communal_intensity": round(float(outrage_score), 4),
        "sentiment_extremity": round(float(sentiment_extremity), 4),
        "forwarded_many_times_flag": float(fwd_many_flag),
        "suspicious_url_score": round(float(suspicious_url_score), 4),
        "hinglish_codemix_ratio": round(float(hinglish_ratio), 4),
        "benign_greeting_signal": round(float(benign_signal), 4),
    }

    # Ensure key order matches FEATURE_NAMES
    features = {k: features[k] for k in FEATURE_NAMES}

    # Compute 0-100 interpretable pillar scores for FE visualization
    typo_score = min(
        100.0,
        all_caps_word_ratio * 110.0
        + min(spoofed_chars, 20) * 2.5
        + min(bold_span_count, 5) * 9.0
        + min(excl_burst_count, 4) * 14.0
        + line_break_burstiness * 22.0,
    )
    if benign_signal >= 0.55 and risk_substance == 0:
        typo_score *= 0.35

    emoji_score = min(
        100.0,
        min(emoji_density, 0.8) * 55.0
        + min(alert_emojis, 6) * 12.0
        + min(max_emoji_run, 6) * 6.0
        + emoji_bullet_ratio * 30.0,
    )
    if benign_signal >= 0.55 and risk_substance == 0:
        emoji_score *= 0.25

    urgency_score = min(
        100.0,
        min(share_hits, 3) * 34.0
        + min(time_hits, 3) * 25.0
        + min(guilt_hits, 2) * 28.0
        + (16.0 if deniability_hits > 0 else 0.0)
        + imperative_density * 45.0,
    )
    if benign_signal >= 0.55 and risk_substance == 0:
        urgency_score *= 0.35

    authority_score = min(
        100.0,
        (min(authority_hits, 3) * 28.0 + min(insider_hits, 2) * 36.0 + (22.0 if unverified_authority_gap else 0.0))
        * (0.25 if has_official_domain else 1.0),
    )

    emotion_score = min(
        100.0,
        fear_score * 55.0 + cure_score * 65.0 + scam_score * 65.0 + outrage_score * 50.0 + sentiment_extremity * 25.0,
    )

    source_score = min(
        100.0,
        (32.0 if fwd_many_flag else 0.0)
        + suspicious_url_score * 75.0
        + (25.0 if normalized.metadata_cues.get("circular_spoof_cue") else 0.0)
        - (40.0 if has_official_domain else 0.0)
        - (35.0 if benign_signal >= 0.55 else 0.0),
    )
    source_score = max(0.0, source_score)

    pillars = [
        FEPillarScore(pillar="Typography & Shouting", score_0_100=round(typo_score, 1), triggered_signals=typo_signals),
        FEPillarScore(pillar="Emoji & Visual Spam", score_0_100=round(emoji_score, 1), triggered_signals=emoji_signals),
        FEPillarScore(pillar="Urgency & Chain Coercion", score_0_100=round(urgency_score, 1), triggered_signals=urgency_signals),
        FEPillarScore(pillar="Authority Spoofing", score_0_100=round(authority_score, 1), triggered_signals=auth_signals),
        FEPillarScore(pillar="Emotional & Scam Intensity", score_0_100=round(emotion_score, 1), triggered_signals=emotion_signals),
        FEPillarScore(pillar="Source & Script Forensics", score_0_100=round(source_score, 1), triggered_signals=source_signals),
    ]

    # Clamp highlight span bounds safely for raw_text if NFKC shortened Unicode chars
    safe_spans = []
    for sp in _dedupe_spans(spans):
        if sp.start < len(match_text) and sp.end <= len(match_text):
            safe_spans.append(sp)

    return features, pillars, safe_spans
