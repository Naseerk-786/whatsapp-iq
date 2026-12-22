"""Comprehensive end-to-end verification tests for Part 1 Backend.

Covers:
  - Feature Engineering (28 features, 6 pillars, inline spans, SHAP contributors, Unicode spoof detection)
  - Universal ingestion adapters (TEXT, URL forensics, Android & iOS .txt/.zip, IMAGE via RapidOCR,
    AUDIO via ffmpeg+faster-whisper, VIDEO via ffmpeg+pHash OCR+whisper, PDF via PyMuPDF)
  - Model behavior (UNESCO hoax -> flagged, calm AIIMS cure -> caught, Good Morning -> LOW_RISK,
    genuine RBI/PIB .gov.in alert -> LOW_RISK)
  - FastAPI endpoints via TestClient
  - Live Gemini Stage 2 fact-checking integration (using key from backend/.env)
"""
from __future__ import annotations

import io
import math
import struct
import subprocess
import sys
import wave
import zipfile
from pathlib import Path

import fitz  # PyMuPDF
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings  # noqa: E402
from app.fe.extractor import extract_features  # noqa: E402
from app.fe.lexicons import FEATURE_NAMES  # noqa: E402
from app.ingestion.audio_adapter import resolve_ffmpeg_exe  # noqa: E402
from app.ingestion.chat_export_adapter import parse_whatsapp_chat  # noqa: E402
from app.ingestion.image_adapter import ingest_image  # noqa: E402
from app.ingestion.link_adapter import analyze_url_forensics  # noqa: E402
from app.ingestion.pdf_adapter import ingest_pdf  # noqa: E402
from app.ingestion.text_adapter import ingest_text  # noqa: E402
from app.ingestion.video_adapter import ingest_video  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas import InputFormat, RiskTier  # noqa: E402


def _make_text_image(path: Path, lines: list[str], size: tuple[int, int] = (900, 380)) -> Path:
    img = Image.new("RGB", size, color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 30)
    except Exception:
        font = ImageFont.load_default()
    y = 40
    for ln in lines:
        draw.text((40, y), ln, fill=(10, 10, 10), font=font)
        y += 52
    img.save(str(path))
    return path


def _make_wav_file(path: Path, duration_sec: float = 2.0, freq: float = 440.0, sample_rate: int = 16000) -> Path:
    n_samples = int(duration_sec * sample_rate)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_samples):
            val = int(16000 * math.sin(2.0 * math.pi * freq * i / sample_rate))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return path


def _make_text_video(path: Path, image_path: Path, duration_sec: int = 4) -> Path:
    ffmpeg = resolve_ffmpeg_exe()
    assert ffmpeg, "ffmpeg binary must be available via imageio-ffmpeg or PATH"
    cmd = [
        ffmpeg,
        "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-f", "lavfi",
        "-i", f"anullsrc=channel_layout=mono:sample_rate=16000",
        "-t", str(duration_sec),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-shortest",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, f"ffmpeg failed: {proc.stderr[-300:]}"
    return path


def _make_pdf_file(path: Path, text: str) -> Path:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=12)
    doc.save(str(path))
    doc.close()
    return path


# ---------------------------------------------------------------------------
# 1. Feature Engineering Unit Tests
# ---------------------------------------------------------------------------
def test_fe_28_features_unicode_spoof_and_spans():
    msg = (
        "🚨 𝐔𝐑𝐆𝐄𝐍𝐓!! *BREAKING NEWS* UNESCO declared India national anthem best in the world!! "
        "Share in 10 groups right now! Forwarded as received. http://pm-free-recharge.xyz"
    )
    norm = ingest_text(msg, forwarded_many_times=True)
    assert norm.metadata_cues["unicode_spoofed_font_count"] == 6
    feats, pillars, spans = extract_features(norm)
    assert len(feats) == 28
    assert list(feats.keys()) == FEATURE_NAMES
    assert len(pillars) == 6
    assert feats["unicode_spoofed_font_count"] == 6.0
    assert feats["share_now_phrase_hits"] >= 1.0
    assert feats["indian_authority_hits"] >= 1.0
    assert feats["unverified_authority_gap"] == 1.0
    assert feats["suspicious_url_score"] >= 0.25
    assert feats["forwarded_many_times_flag"] == 1.0
    assert len(spans) >= 3


def test_url_forensics_shady_vs_official():
    bad = analyze_url_forensics("http://sbi-kyc-verify.top/update")
    assert bad["url_risk_score"] >= 0.5
    assert bad["has_impersonation_cue"] is True
    assert bad["is_shady_tld"] is True

    good = analyze_url_forensics("https://cybercrime.gov.in/report")
    assert good["url_risk_score"] == 0.0
    assert good["is_official_domain"] is True


# ---------------------------------------------------------------------------
# 2. Universal Multimodal Ingestion Tests (All 7 Formats)
# ---------------------------------------------------------------------------
def test_chat_export_android_and_ios_parsing():
    android = (
        "12/05/2025, 9:42 pm - Messages and calls are end-to-end encrypted.\n"
        "12/05/2025, 9:43\u202fpm - Rahul: Good morning everyone!\n"
        "12/05/2025, 9:44 pm - Uncle: <Media omitted>\n"
        "12/05/2025, 9:45 pm - Uncle: URGENT! Forwarded many times\n"
        "UNESCO declared something huge! Share in 5 groups!!\n"
    )
    msgs_a, _ = parse_whatsapp_chat(android, anonymize_senders=True)
    assert len(msgs_a) == 2
    assert msgs_a[0].sender == "User_1"
    assert msgs_a[1].sender == "User_2"
    assert "Share in 5 groups" in msgs_a[1].text
    assert msgs_a[1].is_forwarded_hint is True

    ios = (
        "[12/05/25, 9:43:10 PM] Priya: Hey chai at 5 pm?\n"
        "[12/05/25, 9:44:22 PM] Vikram: Share to all! Free laptop yojana!\n"
    )
    msgs_i, _ = parse_whatsapp_chat(ios, anonymize_senders=True)
    assert len(msgs_i) == 2
    assert msgs_i[0].sender == "User_1"
    assert "Free laptop yojana" in msgs_i[1].text


def test_image_ocr_adapter(tmp_path: Path):
    img_path = _make_text_image(
        tmp_path / "forward.png",
        [
            "Forwarded many times",
            "URGENT!! UNESCO declared Indian National",
            "Anthem best in the world!! Share to 10 groups",
        ],
    )
    norm = ingest_image(img_path, filename="forward.png")
    assert norm.format_type == InputFormat.IMAGE
    low = norm.clean_text.lower()
    assert "unesco" in low or "urgent" in low or "forwarded" in low
    assert norm.metadata_cues.get("ocr_line_count", 0) >= 1


def test_audio_adapter_ffmpeg_and_whisper(tmp_path: Path):
    wav_path = _make_wav_file(tmp_path / "vn.wav", duration_sec=2.0)
    from app.ingestion.audio_adapter import ingest_audio

    norm = ingest_audio(wav_path, filename="vn.wav")
    assert norm.format_type == InputFormat.AUDIO
    assert norm.metadata_cues.get("audio_duration_seconds", 0.0) >= 1.5
    assert "whisper_model" in norm.metadata_cues


def test_video_adapter_keyframe_ocr_and_audio(tmp_path: Path):
    frame_img = _make_text_image(
        tmp_path / "frame.png",
        [
            "BREAKING NEWS ALERT",
            "RBI BAN ON RS 500 NOTES TOMORROW",
            "SHARE TO ALL GROUPS NOW",
        ],
    )
    vid_path = _make_text_video(tmp_path / "clip.mp4", frame_img, duration_sec=4)
    norm = ingest_video(vid_path, filename="clip.mp4")
    assert norm.format_type == InputFormat.VIDEO
    assert norm.metadata_cues.get("unique_keyframes_ocrd", 0) >= 1
    low = norm.clean_text.lower()
    assert "rbi" in low or "breaking" in low or "share" in low


def test_pdf_circular_adapter(tmp_path: Path):
    pdf_path = _make_pdf_file(
        tmp_path / "fake_rbi.pdf",
        "OFFICIAL CIRCULAR\nReserve Bank of India immediate effect notice.\n"
        "All Rs 500 star series notes will be banned tomorrow. Share with all citizens.",
    )
    norm = ingest_pdf(pdf_path, filename="fake_rbi.pdf")
    assert norm.format_type == InputFormat.PDF
    assert "reserve bank of india" in norm.clean_text.lower()
    assert norm.metadata_cues["circular_spoof_cue"] is True


# ---------------------------------------------------------------------------
# 3. FastAPI Endpoint & Model Behavior Tests
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as tc:
        yield tc


def test_health_presets_and_metrics(client: TestClient):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    data = h.json()
    assert data["status"] == "ok"
    assert data["ffmpeg_available"] is True
    assert data["models"]["fe_lightgbm_shap"] is True
    assert data["models"]["muril_finetuned"] is True
    assert data["models"]["offline_faiss"] is True
    assert data["faiss_index_count"] >= 30

    p = client.get("/api/v1/presets")
    assert p.status_code == 200
    assert len(p.json()) == 5

    m = client.get("/api/v1/model-metrics")
    assert m.status_code == 200
    rpt = m.json()
    assert "ablation_gold_whatsapp_60" in rpt
    assert rpt["benign_good_morning_false_positive_rate"] <= 0.15


def test_model_flags_hoaxes_and_protects_benign(client: TestClient):
    # 1. Classic UNESCO hoax (offline Stage 1 + FAISS)
    r_hoax = client.post(
        "/api/v1/analyze/text",
        json={
            "text": "🇮🇳 PROUD MOMENT!! UNESCO declared Indian National Anthem best in world! Share in 10 groups!!",
            "run_factcheck": False,
            "forwarded_many_times": True,
        },
    )
    assert r_hoax.status_code == 200
    d_hoax = r_hoax.json()
    assert d_hoax["fusion"]["risk_tier"] in (RiskTier.HIGH_RISK.value, RiskTier.DEBUNKED_ONLINE.value)
    assert len(d_hoax["fe"]["top_contributors"]) >= 1

    # 2. Calm polite fake AIIMS cancer cure (zero caps, zero emojis!)
    r_calm = client.post(
        "/api/v1/analyze/text",
        json={
            "text": (
                "A gentle note from a retired senior doctor at AIIMS Delhi. Drinking warm water mixed "
                "with baking soda and lemon juice every morning cures stage 3 cancer in 45 days. "
                "Please pass this quietly to anyone who needs it."
            ),
            "run_factcheck": False,
        },
    )
    assert r_calm.status_code == 200
    d_calm = r_calm.json()
    assert d_calm["fusion"]["risk_tier"] in (RiskTier.CAUTION.value, RiskTier.HIGH_RISK.value, RiskTier.DEBUNKED_ONLINE.value)

    # 3. High-emoji ALL-CAPS Good Morning forward MUST stay LOW_RISK!
    r_gm = client.post(
        "/api/v1/analyze/text",
        json={
            "text": "🌅🙏 GOOD MORNING!! Wishing you a blessed day full of happiness and peace! SHARE WITH ALL LOVED ONES!! ✨🌺☕",
            "run_factcheck": False,
        },
    )
    assert r_gm.status_code == 200
    d_gm = r_gm.json()
    assert d_gm["fusion"]["risk_tier"] == RiskTier.LOW_RISK.value

    # 4. Official RBI/cybercrime.gov.in notice MUST stay LOW_RISK!
    r_off = client.post(
        "/api/v1/analyze/text",
        json={
            "text": "RBI Reminder: Never share OTP, CVV, or UPI PIN. Report cyber fraud at https://cybercrime.gov.in or dial 1930.",
            "run_factcheck": False,
        },
    )
    assert r_off.status_code == 200
    assert r_off.json()["fusion"]["risk_tier"] == RiskTier.LOW_RISK.value


def test_upload_and_batch_chat_endpoints(client: TestClient, tmp_path: Path):
    # Batch chat ZIP upload
    chat_txt = (
        "12/05/2025, 9:00 pm - Mom: Good morning everyone! Have a blessed day!\n"
        "12/05/2025, 9:10 pm - Ravi: Reaching metro in 10 mins\n"
        "12/05/2025, 9:15 pm - Unknown: 🚨 URGENT SBI KYC BLOCKED TONIGHT! Update PAN immediately: http://sbi-kyc-help.top Share in 5 groups!\n"
    )
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("_chat.txt", chat_txt)
    zbuf.seek(0)
    rb = client.post(
        "/api/v1/analyze/batch-chat",
        files={"file": ("family_group.zip", zbuf.getvalue(), "application/zip")},
        data={"anonymize_senders": "true"},
    )
    assert rb.status_code == 200
    bd = rb.json()
    assert bd["total_messages_parsed"] == 3
    assert bd["flagged_count"] >= 1
    assert bd["flagged_messages"][0]["sender"].startswith("User_")

    # Single upload PDF
    pdf_path = _make_pdf_file(
        tmp_path / "circular.pdf",
        "OFFICIAL CIRCULAR\nRBI immediate effect: Rs 500 notes banned tomorrow morning. Share to all groups.",
    )
    ru = client.post(
        "/api/v1/analyze/upload",
        files={"file": ("circular.pdf", pdf_path.read_bytes(), "application/pdf")},
        data={"run_factcheck": "false"},
    )
    assert ru.status_code == 200
    assert ru.json()["input_summary"]["format_type"] == "PDF"


def test_live_gemini_factcheck_integration(client: TestClient):
    settings = get_settings()
    assert settings.has_gemini_key, "GEMINI_API_KEY must be configured in backend/.env"
    r = client.post(
        "/api/v1/analyze/text",
        json={
            "text": "🇮🇳 PROUD MOMENT!! UNESCO has officially declared the Indian National Anthem Jana Gana Mana as the BEST national anthem in the world! Forward to 10 groups!",
            "run_factcheck": True,
            "forwarded_many_times": True,
        },
    )
    assert r.status_code == 200
    data = r.json()
    fc = data["factcheck"]
    assert fc["ran"] is True
    assert fc["status"] == "completed"
    assert fc["online_verdict"] in ("DEBUNKED", "MISLEADING")
    assert len(fc["evidence"]) >= 1
    assert data["fusion"]["risk_tier"] == RiskTier.DEBUNKED_ONLINE.value

    # Verify prominent Gemini Deep Forensics stage ran cleanly
    gem = data.get("gemini_forensics") or {}
    assert gem.get("available") is True
    assert gem.get("model_used") in ("gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
    assert gem.get("risk_score_0_100", 0) >= 60.0
    assert len(gem.get("verdict_headline", "")) >= 5
    assert len(gem.get("polite_reply_english", "") or gem.get("polite_reply_hinglish", "")) >= 15

    # Verify history ring buffer stores the analysis and serves it by request_id
    req_id = data["request_id"]
    rh = client.get("/api/v1/history")
    assert rh.status_code == 200
    assert any(item["request_id"] == req_id for item in rh.json())
    ri = client.get(f"/api/v1/history/{req_id}")
    assert ri.status_code == 200
    assert ri.json()["request_id"] == req_id


def test_json_and_csv_chat_exports_and_batch_endpoint(client: TestClient):
    import json
    from app.ingestion.chat_export_adapter import parse_any_chat_export

    json_payload = json.dumps(
        {
            "messages": [
                {"timestamp": "10:00", "sender": "Asha", "text": "Good morning everyone! Have a great day!"},
                {
                    "timestamp": "10:05",
                    "sender": "Unknown",
                    "text": "URGENT SBI KYC BLOCKED! Click http://sbi-kyc-help.top right now! Share in 5 groups!",
                },
            ]
        }
    ).encode("utf-8")
    jmsgs, jname, _ = parse_any_chat_export("group.json", json_payload, anonymize_senders=True)
    assert len(jmsgs) == 2
    assert jname == "group.json"
    assert jmsgs[0].sender == "User_1"

    rj = client.post(
        "/api/v1/analyze/batch-chat",
        files={"file": ("group.json", json_payload, "application/json")},
        data={"anonymize_senders": "true"},
    )
    assert rj.status_code == 200
    jd = rj.json()
    assert jd["total_messages_parsed"] == 2
    assert jd["flagged_count"] >= 1

    csv_payload = (
        "timestamp,sender,message\n"
        "10:00,Priya,See you at college at 2pm\n"
        "10:02,ForwardBot,BREAKING: Free iPhone giveaway from government! Share in 10 groups http://free-iphone.xyz\n"
    ).encode("utf-8")
    cmsgs, cname, _ = parse_any_chat_export("group.csv", csv_payload, anonymize_senders=True)
    assert len(cmsgs) == 2
    assert cname == "group.csv"
    rc = client.post(
        "/api/v1/analyze/batch-chat",
        files={"file": ("group.csv", csv_payload, "text/csv")},
        data={"anonymize_senders": "true"},
    )
    assert rc.status_code == 200
    assert rc.json()["flagged_count"] >= 1


def test_global_claim_factcheck_and_authenticity(client: TestClient):
    settings = get_settings()
    assert settings.has_gemini_key
    r = client.post(
        "/api/v1/analyze/text",
        json={
            "text": (
                "BREAKING: NASA officially confirmed 3 days of total darkness on Earth next month "
                "due to a massive solar storm! Share with everyone immediately!"
            ),
            "run_factcheck": True,
            "forwarded_many_times": True,
        },
    )
    assert r.status_code == 200
    data = r.json()
    fc = data["factcheck"]
    assert fc["ran"] is True
    assert fc["online_verdict"] in ("DEBUNKED", "MISLEADING")
    assert any(
        s in fc["sources_used"]
        for s in ("global_factcheck_rss", "gemini_global_authenticity", "gemini_evidence_verifier", "google_news_rss", "offline_faiss")
    )
    assert data["fusion"]["risk_tier"] in (RiskTier.HIGH_RISK.value, RiskTier.DEBUNKED_ONLINE.value)
