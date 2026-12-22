from __future__ import annotations

import base64
import logging
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from app.config import get_settings
from app.ingestion.text_adapter import extract_text_metadata, extract_urls, normalize_text_for_nlp
from app.schemas import InputFormat, NormalizedInput

logger = logging.getLogger(__name__)

_whisper_model: Any = None
_whisper_device_used: str = "unloaded"


def resolve_ffmpeg_exe() -> str | None:
    """Resolve ffmpeg from PATH or bundled imageio-ffmpeg binary."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _get_whisper_model() -> tuple[Any, str]:
    """Lazy-load faster-whisper; prefer RTX 4050 CUDA int8_float16, fall back gracefully to CPU int8."""
    global _whisper_model, _whisper_device_used
    if _whisper_model is not None:
        return _whisper_model, _whisper_device_used

    from faster_whisper import WhisperModel

    settings = get_settings()
    model_size = settings.whisper_model_size

    if settings.device == "cuda":
        try:
            _whisper_model = WhisperModel(model_size, device="cuda", compute_type="int8_float16")
            _whisper_device_used = f"cuda:{model_size}:int8_float16"
            logger.info("Loaded faster-whisper (%s).", _whisper_device_used)
            return _whisper_model, _whisper_device_used
        except Exception as exc:
            logger.warning("faster-whisper CUDA load failed (%s); falling back to CPU int8.", exc)

    _whisper_model = WhisperModel(model_size, device="cpu", compute_type="int8")
    _whisper_device_used = f"cpu:{model_size}:int8"
    logger.info("Loaded faster-whisper (%s).", _whisper_device_used)
    return _whisper_model, _whisper_device_used


def convert_to_wav_16k(input_path: Path, output_wav: Path, max_seconds: int | None = None) -> None:
    """Convert any audio/video container (.ogg/.opus/.mp3/.mp4/.m4a/.wav) into 16kHz mono WAV via ffmpeg."""
    ffmpeg = resolve_ffmpeg_exe()
    if not ffmpeg:
        raise RuntimeError("ffmpeg binary not found (install imageio-ffmpeg or add ffmpeg to PATH).")

    cmd = [ffmpeg, "-y", "-i", str(input_path)]
    if max_seconds:
        cmd.extend(["-t", str(max_seconds)])
    cmd.extend(["-vn", "-ac", "1", "-ar", "16000", "-f", "wav", str(output_wav)])

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0 or not output_wav.exists() or output_wav.stat().st_size == 0:
        raise RuntimeError(f"ffmpeg conversion failed: {proc.stderr[-300:] if proc.stderr else 'unknown error'}")


def _read_wav_float32(wav_path: Path) -> "Any":
    """Read a 16kHz mono 16-bit PCM WAV directly into float32 numpy array (bypasses PyAV version bugs)."""
    import wave

    import numpy as np

    with wave.open(str(wav_path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return audio


def transcribe_audio_file(audio_path: Path, max_seconds: int | None = None) -> dict[str, Any]:
    """Normalize audio to 16kHz WAV and transcribe via faster-whisper."""
    with tempfile.TemporaryDirectory() as tmpdir:
        wav_path = Path(tmpdir) / "normalized.wav"
        convert_to_wav_16k(audio_path, wav_path, max_seconds=max_seconds)
        audio_arr = _read_wav_float32(wav_path)
        model, device_label = _get_whisper_model()
        segments_iter, info = model.transcribe(
            audio_arr,
            beam_size=1,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400},
        )
        segments = []
        full_parts = []
        for seg in segments_iter:
            txt = seg.text.strip()
            if txt:
                full_parts.append(txt)
                segments.append({"start": round(seg.start, 2), "end": round(seg.end, 2), "text": txt})
        transcript = " ".join(full_parts).strip()
        # Retry without VAD if VAD dropped short/synthetic speech
        if not transcript:
            segments_iter2, info = model.transcribe(audio_arr, beam_size=1, vad_filter=False)
            for seg in segments_iter2:
                txt = seg.text.strip()
                if txt:
                    full_parts.append(txt)
                    segments.append({"start": round(seg.start, 2), "end": round(seg.end, 2), "text": txt})
            transcript = " ".join(full_parts).strip()

        return {
            "transcript": transcript,
            "detected_language": getattr(info, "language", "unknown"),
            "language_probability": round(float(getattr(info, "language_probability", 0.0)), 3),
            "duration_seconds": round(float(getattr(info, "duration", 0.0)), 2),
            "segment_count": len(segments),
            "whisper_model": device_label,
        }


class AudioGeminiExtraction(BaseModel):
    verbatim_transcript: str = Field(
        default="",
        description="Complete verbatim transcript of spoken words in English, Romanized Hinglish, or Hindi. Empty string if silent, music-only, pure tone, or no intelligible speech.",
    )
    english_translation: str = Field(
        default="",
        description="Plain-English translation if the speech is in Hindi, Hinglish, or another regional language; otherwise empty string.",
    )
    detected_language: str = Field(
        default="unknown",
        description="ISO language code or short name (e.g. 'en', 'hi', 'hinglish', 'none').",
    )
    vocal_tone_cues: str = Field(
        default="",
        description="Short plain-English note on speaker tone (e.g. 'Urgent panic warning', 'Calm everyday voice note', 'Automated scam call', or 'No speech detected').",
    )


def _read_wav_duration(wav_path: Path) -> float:
    """Compute WAV duration in seconds using stdlib wave."""
    try:
        with wave.open(str(wav_path), "rb") as wf:
            return wf.getnframes() / float(max(wf.getframerate(), 1))
    except Exception:
        return 0.0


def _transcribe_with_gemini_audio(wav_path: Path) -> tuple[AudioGeminiExtraction | None, str]:
    """Send inline 16kHz WAV to Gemini multimodal API for accurate English/Hinglish/Hindi transcription + tone cues."""
    settings = get_settings()
    if not settings.has_gemini_key or not wav_path.exists():
        return None, ""
    if wav_path.stat().st_size > 6_500_000:
        return None, ""
    try:
        b64 = base64.b64encode(wav_path.read_bytes()).decode("utf-8")
        from app.factcheck.gemini_client import create_structured_interaction

        prompt = (
            "Listen carefully to this WhatsApp voice note or audio clip (may be English, Hinglish, or Hindi). "
            "Transcribe ALL spoken words verbatim (return empty verbatim_transcript if it is silent, pure tone, or has no human speech). "
            "If the speech is in Hindi/Hinglish/regional language, also provide a clear English translation. "
            "Briefly describe the speaker's tone (e.g. calm everyday message, urgent panic warning, scam/robocall tone)."
        )
        parsed, model_used = create_structured_interaction(
            input_payload=[
                {"type": "audio", "mime_type": "audio/wav", "data": b64},
                {"type": "text", "text": prompt},
            ],
            schema_model=AudioGeminiExtraction,
            timeout_ms=18000,
            prefer_fast=True,
        )
        return parsed, model_used
    except Exception as exc:
        logger.warning("Gemini audio transcription skipped (%s); using local Whisper fallback.", type(exc).__name__)
        return None, ""


def ingest_audio(
    audio_path: Path,
    filename: str = "voice_note.ogg",
    use_gemini: bool = False,
) -> NormalizedInput:
    """Ingest WhatsApp voice notes (.ogg/.opus/.mp3/.wav/.m4a) via Gemini Multimodal Audio (with faster-whisper fallback)."""
    settings = get_settings()
    warnings: list[str] = []
    max_sec = settings.max_video_seconds * 2

    gem_res: AudioGeminiExtraction | None = None
    gem_model = ""
    duration_sec = 0.0

    if use_gemini and settings.has_gemini_key:
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                wav_path = Path(tmpdir) / "normalized.wav"
                convert_to_wav_16k(audio_path, wav_path, max_seconds=max_sec)
                duration_sec = round(_read_wav_duration(wav_path), 2)
                gem_res, gem_model = _transcribe_with_gemini_audio(wav_path)
        except Exception as exc:
            logger.debug("Gemini audio prep skipped (%s).", type(exc).__name__)

    if gem_res and gem_res.verbatim_transcript.strip():
        transcript = gem_res.verbatim_transcript.strip()
        detected_lang = gem_res.detected_language or "unknown"
        lang_prob = 1.0
        whisper_label = f"gemini-audio ({gem_model})"
        seg_count = 1
        vocal_tone = gem_res.vocal_tone_cues.strip()
        eng_trans = gem_res.english_translation.strip()
    else:
        result = transcribe_audio_file(audio_path, max_seconds=max_sec)
        transcript = result["transcript"]
        detected_lang = result["detected_language"]
        lang_prob = result["language_probability"]
        duration_sec = result["duration_seconds"] or duration_sec
        whisper_label = result["whisper_model"]
        seg_count = result["segment_count"]
        vocal_tone = gem_res.vocal_tone_cues.strip() if gem_res else ""
        eng_trans = gem_res.english_translation.strip() if gem_res else ""

    if not transcript:
        warnings.append("Audio contained no discernible speech to transcribe.")

    meta = extract_text_metadata(transcript)
    meta.update(
        {
            "audio_language": detected_lang,
            "audio_duration_seconds": duration_sec,
            "whisper_model": whisper_label,
        }
    )
    if vocal_tone:
        meta["vocal_tone_cues"] = vocal_tone
    if eng_trans:
        meta["audio_english_translation"] = eng_trans

    media_info: dict[str, Any] = {
        "filename": filename,
        "duration_seconds": duration_sec,
        "detected_language": detected_lang,
        "language_probability": lang_prob,
        "whisper_model": whisper_label,
        "segment_count": seg_count,
    }
    if vocal_tone:
        media_info["vocal_tone_cues"] = vocal_tone

    return NormalizedInput(
        format_type=InputFormat.AUDIO,
        raw_text=transcript,
        clean_text=normalize_text_for_nlp(transcript),
        extracted_urls=extract_urls(transcript),
        metadata_cues=meta,
        media_info=media_info,
        warnings=warnings,
    )
