from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import logging
import re
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from pydantic import BaseModel, Field

from app.config import get_settings
from app.ingestion.text_adapter import extract_text_metadata, extract_urls, normalize_text_for_nlp
from app.schemas import InputFormat, NormalizedInput

logger = logging.getLogger(__name__)

_ocr_engine: Any = None
_ocr_load_error: str | None = None

FWD_OCR_RE = re.compile(
    r"\b(?:forwarded\s+many\s+times|forward(?:ed)?\s+as\s+received|forwarded)\b",
    re.IGNORECASE,
)


class ScreenshotVisionExtraction(BaseModel):
    exact_text: str = Field(
        default="",
        description="Complete verbatim text visible in the WhatsApp message, poster, or screenshot (English/Hinglish/Hindi). Preserve line breaks, ALL-CAPS, and URLs.",
    )
    is_whatsapp_screenshot: bool = Field(
        default=False,
        description="True if this image looks like a WhatsApp Web, WhatsApp Desktop, or mobile WhatsApp chat screenshot.",
    )
    has_forwarded_many_times_badge: bool = Field(
        default=False,
        description="True if a 'Forwarded many times' label or double-arrow viral forward indicator is visible.",
    )
    has_forwarded_badge: bool = Field(
        default=False,
        description="True if a 'Forwarded' label or forward arrow is visible.",
    )
    visual_context_summary: str = Field(
        default="",
        description="Optional 1-sentence description if the image is a viral poster, edited graphic, or meme with visual claims beyond text.",
    )


def get_ocr_engine() -> Any:
    """Lazy-load RapidOCR on CPU (ONNX Runtime, 0 GB GPU VRAM)."""
    global _ocr_engine, _ocr_load_error
    if _ocr_engine is not None:
        return _ocr_engine
    if _ocr_load_error is not None:
        raise RuntimeError(_ocr_load_error)
    try:
        from rapidocr_onnxruntime import RapidOCR

        _ocr_engine = RapidOCR()
        logger.info("RapidOCR loaded on CPU (ONNX).")
        return _ocr_engine
    except Exception as exc:
        _ocr_load_error = f"RapidOCR failed to initialize: {exc}"
        logger.warning(_ocr_load_error)
        raise RuntimeError(_ocr_load_error) from exc


def ocr_image_array(img_bgr: np.ndarray) -> tuple[str, float, list[dict[str, Any]]]:
    """Run RapidOCR on a BGR numpy image and return (joined_text, avg_confidence, lines)."""
    engine = get_ocr_engine()
    result, _elapsed = engine(img_bgr)
    if not result:
        return "", 0.0, []
    lines: list[dict[str, Any]] = []
    texts: list[str] = []
    confs: list[float] = []
    for item in result:
        if len(item) >= 3:
            txt = str(item[1]).strip()
            score = float(item[2])
            if txt and score >= 0.35:
                texts.append(txt)
                confs.append(score)
                lines.append({"text": txt, "confidence": round(score, 3)})
    avg_conf = float(sum(confs) / len(confs)) if confs else 0.0
    return "\n".join(texts), avg_conf, lines


def _extract_with_gemini_vision(img_bgr: np.ndarray) -> ScreenshotVisionExtraction | None:
    """Use Gemini Vision (JPEG <= 1280px, tight timeout) to accurately read WhatsApp screenshots & posters."""
    settings = get_settings()
    if not settings.has_gemini_key:
        return None
    try:
        # Downscale large screenshots to max 1280px & compress as JPEG (~8-10x smaller than PNG)
        h, w = img_bgr.shape[:2]
        send_img = img_bgr
        if max(h, w) > 1280:
            scale = 1280.0 / max(h, w)
            send_img = cv2.resize(img_bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

        ok, enc = cv2.imencode(".jpg", send_img, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
        if not ok:
            return None
        b64 = base64.b64encode(enc.tobytes()).decode("utf-8")

        from app.factcheck.gemini_client import create_structured_interaction

        prompt = (
            "You are reading a screenshot taken from WhatsApp Web, WhatsApp Desktop, or a forwarded viral poster/meme in India. "
            "Extract ALL readable message/poster text verbatim (ignore browser chrome, side chat list snippets, or timestamps unless part of the main message). "
            "Keep exact ALL-CAPS, emojis, Hinglish words, and URLs. Also report whether a 'Forwarded' or 'Forwarded many times' cue is visible."
        )
        parsed, _model_used = create_structured_interaction(
            input_payload=[
                {"type": "image", "mime_type": "image/jpeg", "data": b64},
                {"type": "text", "text": prompt},
            ],
            schema_model=ScreenshotVisionExtraction,
            timeout_ms=6500,
            prefer_fast=True,
            total_budget_s=8.0,
        )
        return parsed
    except Exception as exc:
        logger.warning("Gemini Vision screenshot extraction skipped (%s).", type(exc).__name__)
        return None


def _compute_visual_heuristics(img_bgr: np.ndarray) -> dict[str, Any]:
    """Compute lightweight OpenCV visual signals typical of WhatsApp screenshots & panic posters."""
    h, w = img_bgr.shape[:2]
    aspect_ratio = round(h / max(w, 1), 2)
    is_screenshot_like = bool(aspect_ratio >= 1.55)

    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    red1 = cv2.inRange(hsv, np.array([0, 120, 100]), np.array([10, 255, 255]))
    red2 = cv2.inRange(hsv, np.array([170, 120, 100]), np.array([180, 255, 255]))
    red_ratio = float(np.count_nonzero(red1 | red2)) / float(max(h * w, 1))
    yellow = cv2.inRange(hsv, np.array([20, 130, 150]), np.array([35, 255, 255]))
    yellow_ratio = float(np.count_nonzero(yellow)) / float(max(h * w, 1))

    return {
        "width": int(w),
        "height": int(h),
        "aspect_ratio": aspect_ratio,
        "is_screenshot_like": is_screenshot_like,
        "red_banner_ratio": round(red_ratio, 4),
        "yellow_banner_ratio": round(yellow_ratio, 4),
        "sensational_banner_hint": bool(red_ratio >= 0.12 or yellow_ratio >= 0.12),
    }


def ingest_image(
    image_path: Path,
    filename: str = "image.png",
    use_gemini_vision: bool = False,
) -> NormalizedInput:
    """Ingest a WhatsApp screenshot/poster via RapidOCR + optional Gemini 3.5 Vision enhancement."""
    warnings: list[str] = []
    raw_bytes = np.fromfile(str(image_path), dtype=np.uint8)
    img_bgr = cv2.imdecode(raw_bytes, cv2.IMREAD_COLOR)
    if img_bgr is None:
        raise ValueError(f"Could not decode image file: {filename}")

    visual = _compute_visual_heuristics(img_bgr)

    # 1 + 2. Run Local RapidOCR and optional Gemini Vision CONCURRENTLY with a strict 8.5s wall-clock cap
    ocr_img = img_bgr
    h, w = img_bgr.shape[:2]
    if max(h, w) < 600:
        ocr_img = cv2.resize(img_bgr, (int(w * 2.0), int(h * 2.0)), interpolation=cv2.INTER_CUBIC)

    rapid_text = ""
    avg_conf = 0.0
    line_count = 0
    vision_res: ScreenshotVisionExtraction | None = None

    if use_gemini_vision:
        executor = ThreadPoolExecutor(max_workers=2)
        try:
            rapid_fut = executor.submit(ocr_image_array, ocr_img)
            vision_fut = executor.submit(_extract_with_gemini_vision, img_bgr)

            try:
                rapid_text, avg_conf, lines = rapid_fut.result(timeout=8.0)
                line_count = len(lines)
            except Exception as exc:
                warnings.append(f"Local RapidOCR unavailable: {exc}")

            try:
                vision_res = vision_fut.result(timeout=8.5)
            except FuturesTimeoutError:
                logger.warning("Gemini Vision exceeded 8.5s wait cap; continuing with local RapidOCR.")
                vision_res = None
            except Exception as exc:
                logger.warning("Gemini Vision error (%s); continuing with local RapidOCR.", type(exc).__name__)
                vision_res = None
        finally:
            # Never block returning to the user if a slow network thread is still winding down
            executor.shutdown(wait=False, cancel_futures=True)
    else:
        try:
            rapid_text, avg_conf, lines = ocr_image_array(ocr_img)
            line_count = len(lines)
        except Exception as exc:
            warnings.append(f"Local RapidOCR unavailable: {exc}")

    ocr_engine_used = "rapidocr-onnxruntime"
    extracted_text = rapid_text

    if vision_res is not None:
        if vision_res.exact_text.strip():
            extracted_text = vision_res.exact_text.strip()
            ocr_engine_used = "gemini-3.5-vision + rapidocr"
        elif vision_res.visual_context_summary.strip() and not extracted_text.strip():
            extracted_text = vision_res.visual_context_summary.strip()
            ocr_engine_used = "gemini-3.5-vision"
        if vision_res.visual_context_summary.strip() and 0 < len(extracted_text.strip()) < 35:
            extracted_text = f"{extracted_text.strip()}\n[Visual Context: {vision_res.visual_context_summary.strip()}]"

    if not extracted_text.strip():
        warnings.append(
            "No readable text was detected in this image. Visual posters without text or blurry screenshots "
            "may require manual context."
        )

    fwd_many = bool(
        re.search(r"forwarded\s+many\s+times", extracted_text, re.IGNORECASE)
        or (vision_res and vision_res.has_forwarded_many_times_badge)
    )
    fwd_any = bool(
        FWD_OCR_RE.search(extracted_text)
        or (vision_res and (vision_res.has_forwarded_badge or vision_res.has_forwarded_many_times_badge))
    )
    meta = extract_text_metadata(extracted_text, forwarded_many_times=fwd_many)
    meta.update(
        {
            "ocr_forwarded_detected": fwd_any,
            "ocr_avg_confidence": round(avg_conf, 3),
            "ocr_line_count": line_count,
            "sensational_banner_hint": visual["sensational_banner_hint"],
            "is_screenshot_like": visual["is_screenshot_like"]
            or bool(vision_res and vision_res.is_whatsapp_screenshot),
            "gemini_vision_used": bool(vision_res is not None),
        }
    )
    if vision_res and vision_res.visual_context_summary:
        meta["visual_context_summary"] = vision_res.visual_context_summary

    clean_text = normalize_text_for_nlp(extracted_text) if extracted_text.strip() else ""
    return NormalizedInput(
        format_type=InputFormat.IMAGE,
        raw_text=extracted_text.strip(),
        clean_text=clean_text,
        extracted_urls=extract_urls(extracted_text),
        metadata_cues=meta,
        media_info={
            "filename": filename,
            "ocr_engine": ocr_engine_used,
            "visual": visual,
        },
        warnings=warnings,
    )
