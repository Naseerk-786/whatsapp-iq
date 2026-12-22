from __future__ import annotations

import asyncio
import re
import tempfile
from pathlib import Path

from app.ingestion.audio_adapter import ingest_audio
from app.ingestion.chat_export_adapter import ingest_chat_export
from app.ingestion.image_adapter import ingest_image
from app.ingestion.link_adapter import ingest_link
from app.ingestion.pdf_adapter import ingest_pdf
from app.ingestion.text_adapter import extract_urls, ingest_text
from app.ingestion.video_adapter import ingest_video
from app.schemas import NormalizedInput

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}
AUDIO_EXTS = {".ogg", ".opus", ".mp3", ".wav", ".m4a", ".aac", ".flac"}
VIDEO_EXTS = {".mp4", ".webm", ".mov", ".mkv", ".avi", ".3gp"}
CHAT_EXTS = {".txt", ".zip", ".json", ".csv"}
PDF_EXTS = {".pdf"}

ONLY_URL_RE = re.compile(r"^\s*(?:https?://|www\.)\S+\s*$", re.IGNORECASE)


async def ingest_text_or_url(text: str, forwarded_many_times: bool = False) -> NormalizedInput:
    """Auto-route pasted text or standalone URL."""
    stripped = text.strip()
    if ONLY_URL_RE.match(stripped):
        return await ingest_link(stripped, original_text="", forwarded_many_times=forwarded_many_times)

    # Check if text contains a URL — ingest text and enrich with URL forensics
    normalized = ingest_text(stripped, forwarded_many_times=forwarded_many_times)
    urls = extract_urls(stripped)
    if urls:
        from app.ingestion.link_adapter import analyze_url_forensics

        forensics_list = [analyze_url_forensics(u) for u in urls[:5]]
        max_url_risk = max(f["url_risk_score"] for f in forensics_list)
        has_official = any(f["is_official_domain"] for f in forensics_list)
        normalized.metadata_cues["url_forensics_list"] = forensics_list
        normalized.metadata_cues["suspicious_url_score"] = max_url_risk
        normalized.metadata_cues["has_verified_official_url"] = has_official
    return normalized


def _ingest_temp_file_sync(
    safe_name: str,
    ext: str,
    ctype: str,
    file_bytes: bytes,
    use_gemini_vision: bool,
) -> NormalizedInput:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir) / safe_name
        tmp_path.write_bytes(file_bytes)

        if ext in IMAGE_EXTS or ctype.startswith("image/"):
            return ingest_image(tmp_path, filename=safe_name, use_gemini_vision=use_gemini_vision)
        if ext in AUDIO_EXTS or ctype.startswith("audio/"):
            return ingest_audio(tmp_path, filename=safe_name, use_gemini=use_gemini_vision)
        if ext in VIDEO_EXTS or ctype.startswith("video/"):
            return ingest_video(tmp_path, filename=safe_name, use_gemini=use_gemini_vision)
        if ext in PDF_EXTS or ctype == "application/pdf":
            return ingest_pdf(tmp_path, filename=safe_name, use_gemini=use_gemini_vision)

    raise ValueError(
        f"Unsupported file format '{ext or ctype or 'unknown'}'. Supported: "
        ".txt, .zip, .json, .csv (WhatsApp exports), images (.png/.jpg/.webp), audio (.ogg/.opus/.mp3/.wav/.m4a), "
        "video (.mp4/.webm/.mov), and PDF (.pdf)."
    )


async def ingest_uploaded_file(
    filename: str,
    file_bytes: bytes,
    content_type: str = "",
    anonymize_senders: bool = True,
    use_gemini_vision: bool = False,
) -> NormalizedInput:
    """Auto-detect file format by extension/MIME/magic bytes and dispatch off the async event loop."""
    safe_name = Path(filename or "upload.bin").name
    ext = Path(safe_name).suffix.lower()
    ctype = (content_type or "").lower()

    # Magic-byte overrides for misnamed files
    if not ext and file_bytes.startswith(b"%PDF"):
        ext = ".pdf"
    elif not ext and file_bytes.startswith(b"\x89PNG"):
        ext = ".png"
    elif not ext and file_bytes.startswith(b"\xff\xd8\xff"):
        ext = ".jpg"
    elif not ext and file_bytes.startswith(b"OggS"):
        ext = ".ogg"
    elif not ext and file_bytes.startswith(b"PK\x03\x04"):
        ext = ".zip"

    if (
        ext in CHAT_EXTS
        or (ctype.startswith("text/plain") and ext not in PDF_EXTS)
        or ctype in ("application/json", "text/csv")
    ):
        return await asyncio.to_thread(
            ingest_chat_export, safe_name, file_bytes, anonymize_senders=anonymize_senders
        )

    return await asyncio.to_thread(
        _ingest_temp_file_sync,
        safe_name,
        ext,
        ctype,
        file_bytes,
        use_gemini_vision,
    )
