from __future__ import annotations

import base64
import logging
import subprocess
import tempfile
from pathlib import Path

import cv2
import imagehash
import numpy as np
from PIL import Image
from pydantic import BaseModel, Field

from app.config import get_settings
from app.ingestion.audio_adapter import (
    _read_wav_duration,
    _transcribe_with_gemini_audio,
    convert_to_wav_16k,
    resolve_ffmpeg_exe,
    transcribe_audio_file,
)
from app.ingestion.image_adapter import ocr_image_array
from app.ingestion.text_adapter import extract_text_metadata, extract_urls, normalize_text_for_nlp
from app.schemas import InputFormat, NormalizedInput

logger = logging.getLogger(__name__)


class VideoGeminiExtraction(BaseModel):
    onscreen_text: str = Field(
        default="",
        description="Readable on-screen captions, breaking news banners, WhatsApp stickers, or chyrons seen in the video frames.",
    )
    visual_scene_summary: str = Field(
        default="",
        description="1-2 plain-English sentences describing what the video frames show and any signs of recycled/edited news footage or sensational overlays.",
    )


def _extract_keyframes(video_path: Path, out_dir: Path, interval_sec: float, max_sec: int) -> list[Path]:
    """Use ffmpeg to sample 1 frame every `interval_sec` seconds (capped at `max_sec`)."""
    ffmpeg = resolve_ffmpeg_exe()
    if not ffmpeg:
        raise RuntimeError("ffmpeg binary not found (install imageio-ffmpeg or add ffmpeg to PATH).")

    fps = 1.0 / max(interval_sec, 0.5)
    pattern = str(out_dir / "frame_%03d.jpg")
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-t",
        str(max_sec),
        "-vf",
        f"fps={fps:.4f}",
        "-q:v",
        "3",
        pattern,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        logger.warning("ffmpeg frame extraction warning: %s", proc.stderr[-200:] if proc.stderr else "")
    return sorted(out_dir.glob("frame_*.jpg"))


def _dedupe_keyframes(frame_paths: list[Path], max_hamming: int = 6) -> list[Path]:
    """Skip nearly identical frames using perceptual hashing (pHash)."""
    kept: list[Path] = []
    hashes: list[imagehash.ImageHash] = []
    for fp in frame_paths:
        try:
            with Image.open(fp) as im:
                h = imagehash.phash(im)
            if any(abs(h - prev) <= max_hamming for prev in hashes):
                continue
            hashes.append(h)
            kept.append(fp)
        except Exception:
            continue
    return kept


def _analyze_keyframes_with_gemini(frame_paths: list[Path]) -> tuple[VideoGeminiExtraction | None, str]:
    """Send up to 3 evenly spaced deduplicated video keyframes to Gemini Vision."""
    settings = get_settings()
    if not settings.has_gemini_key or not frame_paths:
        return None, ""

    n = len(frame_paths)
    if n <= 3:
        picked = frame_paths
    else:
        idxs = sorted({0, n // 2, n - 1})
        picked = [frame_paths[i] for i in idxs]

    payload: list[dict] = []
    for fp in picked:
        try:
            buf = np.fromfile(str(fp), dtype=np.uint8)
            img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
            if img is None:
                continue
            h, w = img.shape[:2]
            if max(h, w) > 1024:
                scale = 1024.0 / max(h, w)
                img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
            ok, enc = cv2.imencode(".png", img)
            if ok:
                payload.append(
                    {
                        "type": "image",
                        "mime_type": "image/png",
                        "data": base64.b64encode(enc.tobytes()).decode("utf-8"),
                    }
                )
        except Exception:
            continue

    if not payload:
        return None, ""

    payload.append(
        {
            "type": "text",
            "text": (
                "Inspect these keyframes from a forwarded WhatsApp video. Extract any important on-screen captions, "
                "news tickers/chyrons, or banner text verbatim, and provide a short plain-English visual summary "
                "highlighting any sensational editing or visual context cues."
            ),
        }
    )
    try:
        from app.factcheck.gemini_client import create_structured_interaction

        parsed, model_used = create_structured_interaction(
            input_payload=payload,
            schema_model=VideoGeminiExtraction,
            timeout_ms=18000,
            prefer_fast=True,
        )
        return parsed, model_used
    except Exception as exc:
        logger.warning("Gemini video keyframe vision skipped (%s).", type(exc).__name__)
        return None, ""


def ingest_video(
    video_path: Path,
    filename: str = "video.mp4",
    use_gemini: bool = False,
) -> NormalizedInput:
    """Ingest short WhatsApp videos (.mp4/.webm/.mov): audio transcript (Gemini/Whisper) + keyframe OCR & Gemini Vision."""
    settings = get_settings()
    warnings: list[str] = []
    transcript = ""
    audio_meta: dict = {}

    # 1. Extract & transcribe audio track (prefer Gemini Audio when enabled, fall back to Whisper)
    try:
        gem_audio = None
        gem_audio_model = ""
        wav_dur = 0.0
        if use_gemini and settings.has_gemini_key:
            try:
                with tempfile.TemporaryDirectory() as atmp:
                    wav_path = Path(atmp) / "video_audio.wav"
                    convert_to_wav_16k(video_path, wav_path, max_seconds=settings.max_video_seconds)
                    wav_dur = round(_read_wav_duration(wav_path), 2)
                    gem_audio, gem_audio_model = _transcribe_with_gemini_audio(wav_path)
            except Exception as exc:
                logger.debug("Video Gemini audio skipped (%s).", type(exc).__name__)

        if gem_audio and gem_audio.verbatim_transcript.strip():
            transcript = gem_audio.verbatim_transcript.strip()
            audio_meta = {
                "detected_language": gem_audio.detected_language,
                "duration_seconds": wav_dur,
                "whisper_model": f"gemini-audio ({gem_audio_model})",
                "vocal_tone_cues": gem_audio.vocal_tone_cues,
            }
        else:
            audio_res = transcribe_audio_file(video_path, max_seconds=settings.max_video_seconds)
            transcript = audio_res.get("transcript", "").strip()
            audio_meta = {
                "detected_language": audio_res.get("detected_language"),
                "duration_seconds": audio_res.get("duration_seconds"),
                "whisper_model": audio_res.get("whisper_model"),
            }
    except Exception as exc:
        logger.info("Video audio track skipped/absent (%s); continuing with keyframe OCR.", exc)
        warnings.append("No usable audio track detected; analyzed on-screen video text via OCR.")

    # 2. Sample & OCR perceptually unique keyframes + optional Gemini Vision
    ocr_lines_unique: list[str] = []
    seen_lines: set[str] = set()
    total_frames = 0
    deduped_frames = 0
    vid_vision: VideoGeminiExtraction | None = None
    vid_vision_model = ""

    with tempfile.TemporaryDirectory() as tmpdir:
        raw_frames = _extract_keyframes(
            video_path,
            Path(tmpdir),
            interval_sec=settings.video_frame_interval_seconds,
            max_sec=settings.max_video_seconds,
        )
        total_frames = len(raw_frames)
        unique_frames = _dedupe_keyframes(raw_frames, max_hamming=6)
        deduped_frames = len(unique_frames)
        for fp in unique_frames[:16]:  # cap OCR at 16 unique frames for fast local response
            try:
                buf = np.fromfile(str(fp), dtype=np.uint8)
                img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
                if img is None:
                    continue
                txt, _conf, _ = ocr_image_array(img)
                for ln in txt.splitlines():
                    cleaned = ln.strip()
                    key = cleaned.lower()
                    if cleaned and len(cleaned) >= 3 and key not in seen_lines:
                        seen_lines.add(key)
                        ocr_lines_unique.append(cleaned)
            except Exception as exc:
                warnings.append(f"Keyframe OCR partial error: {exc}")

        if use_gemini and settings.has_gemini_key and unique_frames:
            vid_vision, vid_vision_model = _analyze_keyframes_with_gemini(unique_frames)
            if vid_vision and vid_vision.onscreen_text.strip():
                for ln in vid_vision.onscreen_text.splitlines():
                    cleaned = ln.strip()
                    key = cleaned.lower()
                    if cleaned and len(cleaned) >= 3 and key not in seen_lines:
                        seen_lines.add(key)
                        ocr_lines_unique.append(cleaned)

    ocr_text = "\n".join(ocr_lines_unique).strip()
    scene_summary = vid_vision.visual_scene_summary.strip() if vid_vision else ""

    parts = []
    if transcript:
        parts.append(f"[Audio Transcript]\n{transcript}")
    if ocr_text:
        parts.append(f"[On-Screen Video Text]\n{ocr_text}")
    if scene_summary:
        parts.append(f"[Visual Scene Context]\n{scene_summary}")
    combined = "\n\n".join(parts).strip()

    if not combined:
        warnings.append("Neither spoken audio nor on-screen text could be extracted from this video.")

    nlp_base = f"{transcript}\n{ocr_text}".strip()
    if len(nlp_base) < 20 and scene_summary:
        nlp_base = f"{nlp_base}\n{scene_summary}".strip()

    meta = extract_text_metadata(combined)
    meta.update(
        {
            "has_audio_transcript": bool(transcript),
            "has_onscreen_ocr": bool(ocr_text),
            "total_sampled_frames": total_frames,
            "unique_keyframes_ocrd": deduped_frames,
            "capped_seconds": settings.max_video_seconds,
            "gemini_video_vision": bool(vid_vision is not None),
        }
    )
    if scene_summary:
        meta["visual_scene_summary"] = scene_summary
    if audio_meta.get("vocal_tone_cues"):
        meta["vocal_tone_cues"] = audio_meta["vocal_tone_cues"]

    return NormalizedInput(
        format_type=InputFormat.VIDEO,
        raw_text=combined,
        clean_text=normalize_text_for_nlp(nlp_base),
        extracted_urls=extract_urls(combined),
        metadata_cues=meta,
        media_info={
            "filename": filename,
            "audio": audio_meta,
            "total_sampled_frames": total_frames,
            "unique_keyframes_ocrd": deduped_frames,
            "ocr_line_count": len(ocr_lines_unique),
            "gemini_video_vision": bool(vid_vision is not None),
            "gemini_video_model": vid_vision_model,
        },
        warnings=warnings,
    )
