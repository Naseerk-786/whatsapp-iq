"""Offscreen Qt UI tests for the PySide6 Sidekick-style WhatsApp IQ OS overlay."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DOCK_DIR = REPO_ROOT / "desktop_dock"
if str(DOCK_DIR) not in sys.path:
    sys.path.insert(0, str(DOCK_DIR))

import whatsapp_iq_dock as dock  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def test_pill_and_drawer_toggle(qapp):
    pill = dock.FloatingPill()
    drawer = dock.SidekickDrawer()

    assert pill._open_btn.text() == "WhatsApp IQ"
    assert pill._snap_btn.text() == "Snap"
    assert pill._paste_btn.text() == "Paste"
    assert drawer.isVisible() is False

    drawer.show_smooth()
    assert drawer.isVisible() is True

    drawer.hide()
    assert drawer.isVisible() is False
    pill.close()
    drawer.close()


def test_drawer_renders_full_analysis_payload(qapp):
    drawer = dock.SidekickDrawer()
    sample_payload = {
        "request_id": "abc12345",
        "latency_ms": 4200.0,
        "input_summary": {"format_type": "IMAGE", "raw_text": "URGENT SBI KYC BLOCKED"},
        "fe": {"score_0_100": 95.0},
        "nlp": {"score_0_100": 99.1, "available": True},
        "gemini_forensics": {
            "available": True,
            "model_used": "gemini-3.5-flash-lite",
            "risk_score_0_100": 98.0,
            "verdict_headline": "Banking phishing scam threatening account blockage",
            "forensic_summary": "Fake urgency combined with suspicious lookalike link.",
            "fe_nlp_agreement_note": "Both FE and HingMBERT strongly agree.",
            "hinglish_translation": "Warning! Your SBI account will be blocked tonight.",
            "manipulation_tactics": [{"name": "Urgency Coercion", "severity": "high"}],
            "polite_reply_hinglish": "Namaste sabhi ko, kripya is link par click na karein.",
            "polite_reply_english": "Hi everyone, please do not click this phishing link.",
        },
        "fusion": {
            "final_score_0_100": 99.2,
            "risk_tier": "DEBUNKED_ONLINE",
            "explanation": "FLAGGED — DEBUNKED ONLINE.",
            "flag_reasons": ["Phishing link", "Urgency coercion"],
        },
        "factcheck": {
            "online_verdict": "DEBUNKED",
            "evidence": [
                {
                    "publisher": "PIB Fact Check",
                    "verdict": "DEBUNKED",
                    "title": "SBI never sends KYC update links on WhatsApp",
                    "url": "https://factcheck.pib.gov.in/",
                }
            ],
        },
    }

    dot = drawer.render_analysis(sample_payload)
    assert dot == "#ef4444"
    assert "99 / 100" in drawer.score_lbl.text()
    assert drawer._eng_labels["fe"].text() == "95"
    assert drawer._eng_labels["nlp"].text() == "99"
    assert drawer._eng_labels["gemini"].text() == "98"
    assert drawer.gemini_model_chip.text() == "gemini-3.5-flash-lite"
    assert "Banking phishing scam" in drawer.headline_lbl.text()
    assert drawer.translation_lbl.isHidden() is False
    assert drawer._reply_card.isHidden() is False
    assert drawer.proof_btn.isHidden() is False
    drawer.close()


def test_drawer_renders_batch_chat_with_gemini_summary(qapp):
    drawer = dock.SidekickDrawer()
    payload = {
        "filename": "family.json",
        "total_messages_parsed": 10,
        "flagged_count": 2,
        "high_risk_count": 1,
        "caution_count": 1,
        "low_risk_count": 8,
        "gemini_chat_summary": "Most messages are harmless, but 1 banking phishing link was caught.",
        "gemini_model_used": "gemini-3.5-flash-lite",
        "flagged_messages": [
            {"sender": "User_2", "risk_score_0_100": 95.0, "text": "URGENT KYC BLOCKED"},
        ],
    }
    dot = drawer.render_batch_chat(payload)
    assert dot == "#f43f5e"
    assert drawer.gemini_model_chip.text() == "gemini-3.5-flash-lite"
    assert "phishing link" in drawer.summary_lbl.text()
    assert "CHAT SCAN COMPLETE" in drawer.tier_banner.text()
    drawer.close()


def test_drawer_reset_clears_last_result_and_preview(qapp):
    from PySide6.QtGui import QImage

    drawer = dock.SidekickDrawer()
    img = QImage(100, 60, QImage.Format.Format_RGB32)
    drawer.set_preview_image(img)
    drawer.render_analysis(
        {
            "request_id": "z99",
            "latency_ms": 1200.0,
            "input_summary": {"format_type": "IMAGE", "raw_text": "FAKE NEWS"},
            "fe": {"score_0_100": 90.0},
            "nlp": {"score_0_100": 95.0, "available": True},
            "gemini_forensics": {"available": True, "model_used": "gemini-3.5-flash-lite", "risk_score_0_100": 92.0, "verdict_headline": "Hoax"},
            "fusion": {"final_score_0_100": 94.0, "risk_tier": "HIGH_RISK", "explanation": "High risk", "flag_reasons": []},
            "factcheck": {"online_verdict": "UNVERIFIED", "evidence": []},
        }
    )
    assert drawer._preview_lbl.isHidden() is False
    assert "94 / 100" in drawer.score_lbl.text()

    drawer.reset_state()
    assert drawer._reset_btn.text() == "↻"
    assert drawer._preview_lbl.isHidden() is True
    assert drawer.score_lbl.text() == "-- / 100"
    assert drawer.latency_lbl.text() == "Standby"
    assert drawer._eng_labels["fe"].text() == "—"
    assert drawer._reply_card.isHidden() is True
    assert drawer._fc_card.isHidden() is True
    drawer.close()


def test_sidekick_config_save_load_and_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cfg_file = tmp_path / "config.json"
    monkeypatch.delenv("WHATSAPP_IQ_API_URL", raising=False)
    monkeypatch.delenv("WHATSAPP_IQ_DASHBOARD_URL", raising=False)

    saved = dock.save_sidekick_config(
        "https://demo-whatsapp-iq.hf.space/",
        "https://whatsapp-iq.vercel.app/",
        user_cfg_path=cfg_file,
    )
    assert saved["api_url"] == "https://demo-whatsapp-iq.hf.space"
    assert saved["dashboard_url"] == "https://whatsapp-iq.vercel.app"
    assert dock.is_remote_url(saved["api_url"]) is True
    assert dock.is_remote_url("http://127.0.0.1:8000") is False

    loaded = dock.load_sidekick_config(user_cfg_path=cfg_file)
    assert loaded["api_url"] == "https://demo-whatsapp-iq.hf.space"
    assert loaded["dashboard_url"] == "https://whatsapp-iq.vercel.app"

    monkeypatch.setenv("WHATSAPP_IQ_API_URL", "https://override.example.com/")
    overridden = dock.load_sidekick_config(user_cfg_path=cfg_file)
    assert overridden["api_url"] == "https://override.example.com"
    assert overridden["dashboard_url"] == "https://whatsapp-iq.vercel.app"

    # Restore default module globals
    dock.API_BASE = dock.DEFAULT_LOCAL_API
    dock.DASHBOARD_URL = dock.DEFAULT_LOCAL_API
