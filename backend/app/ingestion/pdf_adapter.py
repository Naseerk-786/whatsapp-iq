from __future__ import annotations

import base64
import logging
import re
from pathlib import Path

import cv2
import fitz  # PyMuPDF
import numpy as np
from pydantic import BaseModel, Field

from app.config import get_settings
from app.ingestion.image_adapter import ocr_image_array
from app.ingestion.text_adapter import extract_text_metadata, extract_urls, normalize_text_for_nlp
from app.schemas import InputFormat, NormalizedInput

logger = logging.getLogger(__name__)


class PdfGeminiExtraction(BaseModel):
    extracted_text: str = Field(
        default="",
        description="Complete verbatim text visible on page 1 of the PDF document or circular.",
    )
    visual_authenticity_notes: str = Field(
        default="",
        description="1-2 plain-English sentences noting visual letterhead, stamp, formatting, or fake-circular warning signs.",
    )

CIRCULAR_RE = re.compile(
    r"\b(?:official\s+circular|notification|government\s+of\s+india|ministry\s+of|immediate\s+effect|"
    r"reserve\s+bank\s+of\s+india|public\s+notice|press\s+release|office\s+order|memo\s+no)\b",
    re.IGNORECASE,
)


def ingest_pdf(
    pdf_path: Path,
    filename: str = "document.pdf",
    use_gemini: bool = False,
) -> NormalizedInput:
    """Ingest PDF documents (e.g. fake RBI / Ministry circulars) via PyMuPDF + RapidOCR + optional Gemini Vision."""
    settings = get_settings()
    warnings: list[str] = []
    ocr_used = False
    gemini_pdf_vision = False
    pdf_visual_notes = ""
    extracted_pages: list[str] = []

    with fitz.open(str(pdf_path)) as doc:
        total_pages = len(doc)
        pages_to_read = min(total_pages, settings.max_pdf_pages)
        for i in range(pages_to_read):
            txt = doc[i].get_text("text").strip()
            if txt:
                extracted_pages.append(txt)

        combined = "\n\n".join(extracted_pages).strip()

        # Scanned PDF fallback: render pages at 150 DPI and run RapidOCR
        if len(combined) < 40:
            ocr_used = True
            ocr_pages: list[str] = []
            for i in range(min(pages_to_read, 5)):
                try:
                    pix = doc[i].get_pixmap(dpi=150)
                    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                    if pix.n == 4:
                        img_bgr = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
                    elif pix.n == 1:
                        img_bgr = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
                    else:
                        img_bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
                    txt, _conf, _ = ocr_image_array(img_bgr)
                    if txt.strip():
                        ocr_pages.append(txt.strip())
                except Exception as exc:
                    warnings.append(f"PDF OCR failed on page {i + 1}: {exc}")
            combined = "\n\n".join(ocr_pages).strip()

        # Gemini Vision letterhead/stamp forensics & high-accuracy OCR for scanned/circular PDFs
        if (
            use_gemini
            and settings.has_gemini_key
            and total_pages >= 1
            and (ocr_used or len(combined) < 160 or CIRCULAR_RE.search(combined))
        ):
            try:
                pix = doc[0].get_pixmap(dpi=150)
                b64 = base64.b64encode(pix.tobytes("png")).decode("utf-8")
                from app.factcheck.gemini_client import create_structured_interaction

                prompt = (
                    "Inspect page 1 of this PDF sent on WhatsApp (it may be a fake government/RBI/bank circular). "
                    "Extract the visible text verbatim and write a brief plain-English visual authenticity check "
                    "noting whether the letterhead, formatting, seal/signature, or wording look suspicious or authentic."
                )
                parsed, _model_used = create_structured_interaction(
                    input_payload=[
                        {"type": "image", "mime_type": "image/png", "data": b64},
                        {"type": "text", "text": prompt},
                    ],
                    schema_model=PdfGeminiExtraction,
                    timeout_ms=16000,
                    prefer_fast=True,
                )
                gemini_pdf_vision = True
                if len(combined) < 120 and len(parsed.extracted_text.strip()) > len(combined):
                    combined = parsed.extracted_text.strip()
                pdf_visual_notes = parsed.visual_authenticity_notes.strip()
            except Exception as exc:
                logger.warning("Gemini PDF vision check skipped (%s).", type(exc).__name__)

    if total_pages > settings.max_pdf_pages:
        warnings.append(f"PDF has {total_pages} pages; analyzed first {settings.max_pdf_pages} pages.")
    if not combined:
        warnings.append("No readable text extracted from PDF.")

    urls = extract_urls(combined)
    meta = extract_text_metadata(combined)
    is_circular_like = bool(CIRCULAR_RE.search(combined))
    has_official_domain = any(d in combined.lower() for d in (".gov.in", ".nic.in", "rbi.org.in"))
    meta.update(
        {
            "pdf_total_pages": total_pages,
            "pdf_ocr_fallback_used": ocr_used,
            "circular_spoof_cue": bool(is_circular_like and not has_official_domain),
            "gemini_pdf_vision": gemini_pdf_vision,
        }
    )
    if pdf_visual_notes:
        meta["pdf_visual_forensics"] = pdf_visual_notes

    return NormalizedInput(
        format_type=InputFormat.PDF,
        raw_text=combined,
        clean_text=normalize_text_for_nlp(combined),
        extracted_urls=urls,
        metadata_cues=meta,
        media_info={
            "filename": filename,
            "total_pages": total_pages,
            "pages_analyzed": pages_to_read,
            "ocr_fallback_used": ocr_used,
            "gemini_pdf_vision": gemini_pdf_vision,
        },
        warnings=warnings,
    )
