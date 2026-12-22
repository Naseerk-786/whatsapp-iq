from __future__ import annotations

import logging
from typing import Any

import joblib
import numpy as np

from app.config import get_settings
from app.schemas import FactCheckResult, FEResult, FusionResult, GeminiForensicsResult, NLPResult, RiskTier

logger = logging.getLogger(__name__)


class HybridFusionEngine:
    """Combines Feature Engineering (LightGBM+SHAP) + Deep NLP (MuRIL) + Stage 2 Fact-Check verdict."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.meta_model: Any = None
        self.fe_weight: float = 0.45
        self.nlp_weight: float = 0.55
        self.loaded: bool = False
        self.try_load()

    def try_load(self) -> bool:
        path = self.settings.artifacts_dir / "fusion_meta.joblib"
        if not path.exists():
            logger.info("Fusion meta-learner not found at %s; using calibrated weighted fusion.", path)
            self.loaded = False
            return False
        try:
            bundle = joblib.load(path)
            if isinstance(bundle, dict):
                self.meta_model = bundle.get("model")
                self.fe_weight = float(bundle.get("fe_weight", 0.45))
                self.nlp_weight = float(bundle.get("nlp_weight", 0.55))
            else:
                self.meta_model = bundle
            self.loaded = self.meta_model is not None
            logger.info("Loaded hybrid fusion meta-learner (fe_w=%.2f, nlp_w=%.2f).", self.fe_weight, self.nlp_weight)
            return self.loaded
        except Exception as exc:
            logger.warning("Failed to load fusion meta-learner (%s).", exc)
            self.loaded = False
            return False

    def fuse(
        self,
        fe: FEResult,
        nlp: NLPResult,
        factcheck: FactCheckResult | None = None,
        gemini_forensics: GeminiForensicsResult | None = None,
    ) -> FusionResult:
        benign_signal = float(fe.raw_features.get("benign_greeting_signal", 0.0))
        has_official = float(fe.raw_features.get("has_verified_official_domain", 0.0))
        unverified_gap = float(fe.raw_features.get("unverified_authority_gap", 0.0))
        scam_score = float(fe.raw_features.get("financial_bait_score", 0.0))
        cure_score = float(fe.raw_features.get("miracle_cure_score", 0.0))
        fear_score = float(fe.raw_features.get("fear_panic_score", 0.0))
        share_hits = float(fe.raw_features.get("share_now_phrase_hits", 0.0))
        suspicious_url = float(fe.raw_features.get("suspicious_url_score", 0.0))

        # 1. Stage 1 Fusion Probability (FE + MuRIL)
        if not nlp.available:
            fused_prob = fe.probability
            fe_w, nlp_w = 1.0, 0.0
        elif self.loaded and self.meta_model is not None:
            meta_x = np.array(
                [[fe.probability, nlp.probability, benign_signal, has_official, unverified_gap]],
                dtype=np.float32,
            )
            fused_prob = float(self.meta_model.predict_proba(meta_x)[0, 1])
            fe_w, nlp_w = self.fe_weight, self.nlp_weight
        else:
            fused_prob = self.fe_weight * fe.probability + self.nlp_weight * nlp.probability
            fe_w, nlp_w = self.fe_weight, self.nlp_weight

        # Safety catch for calm, polite semantic hoaxes (where FE may miss zero caps/emojis, HingMBERT/Gemini nails it!)
        if nlp.available and nlp.probability >= 0.78 and benign_signal < 0.4 and has_official < 0.5:
            fused_prob = max(fused_prob, 0.68 * nlp.probability + 0.32 * max(fe.probability, 0.45))

        # Calibrated Gemini Deep Forensic cross-check (prominently boosts subtle zero-day hoaxes & tempers clear satire/benign chatter)
        if gemini_forensics and gemini_forensics.available:
            gem_prob = max(0.0, min(1.0, gemini_forensics.risk_score_0_100 / 100.0))
            if gem_prob >= 0.75 and benign_signal < 0.4 and has_official < 0.5:
                fused_prob = max(fused_prob, 0.55 * fused_prob + 0.45 * gem_prob)
            elif gemini_forensics.is_sarcasm_or_satire and gem_prob <= 0.35 and scam_score == 0.0 and suspicious_url < 0.25:
                fused_prob = min(fused_prob, 0.42)
            elif gem_prob <= 0.15 and fe.probability < 0.50 and (not nlp.available or nlp.probability < 0.55):
                fused_prob = min(fused_prob, 0.25)

        score = fused_prob * 100.0
        benign_guard_applied = False
        online_override_applied = False

        # 2. Benign "Good Morning", Verified Official Alert, & Gemini-Confirmed Benign Screenshot/Chat Guard
        risk_substance = scam_score + cure_score + fear_score + unverified_gap + (1.0 if suspicious_url >= 0.25 else 0.0)
        gemini_confirms_benign = bool(
            gemini_forensics
            and gemini_forensics.available
            and gemini_forensics.risk_score_0_100 <= 18.0
            and factcheck
            and factcheck.ran
            and factcheck.is_benign_chatter
            and risk_substance == 0.0
            and share_hits == 0.0
        )
        if benign_signal >= 0.55 and risk_substance == 0.0 and (not nlp.available or nlp.probability < 0.55):
            score = min(score, 22.0)
            benign_guard_applied = True
        elif gemini_confirms_benign:
            score = min(score, max(5.0, gemini_forensics.risk_score_0_100))  # type: ignore[union-attr]
            benign_guard_applied = True
        elif has_official >= 1.0 and suspicious_url < 0.15 and scam_score == 0.0 and cure_score == 0.0 and share_hits == 0.0:
            if not nlp.available or nlp.probability < 0.60:
                score = min(score, 26.0)
                benign_guard_applied = True

        # 3. Determine initial Stage 1 tier
        if score <= self.settings.low_max_score:
            tier = RiskTier.LOW_RISK
        elif score <= self.settings.caution_max_score:
            tier = RiskTier.CAUTION
        else:
            tier = RiskTier.HIGH_RISK

        # 4. Build concise, human-readable flag reasons
        reasons: list[str] = []
        if share_hits >= 1 or fe.raw_features.get("time_pressure_hits", 0) >= 1 or fe.raw_features.get("guilt_coercion_hits", 0) >= 1:
            reasons.append("Urgency & chain-forward coercion detected")
        if unverified_gap >= 1:
            reasons.append("Authority cited without verifiable official link")
        if fe.raw_features.get("vague_insider_source_hits", 0) >= 1:
            reasons.append("Vague insider / leaked-circular attribution")
        if cure_score >= 0.3:
            reasons.append("Unverified miracle health-cure language")
        if scam_score >= 0.3:
            reasons.append("Financial / KYC / freebie scam lure")
        if fear_score >= 0.35:
            reasons.append("High-fear / panic framing")
        if suspicious_url >= 0.25:
            reasons.append("Suspicious or shortened link forensics")
        if fe.raw_features.get("forwarded_many_times_flag", 0) >= 1 and not benign_guard_applied:
            reasons.append("High-virality forward / relay marker")
        nlp_short = (
            "HingMBERT" if "hing" in nlp.model_name.lower()
            else ("MuRIL" if "muril" in nlp.model_name.lower() else "Transformer NLP")
        )
        if nlp.available and nlp.probability >= 0.70 and not benign_guard_applied:
            reasons.append(f"High semantic misinformation confidence ({nlp_short} {nlp.score_0_100:.0f}%)")
        if fe.probability >= 0.70 and not benign_guard_applied and "Urgency & chain-forward coercion detected" not in reasons:
            reasons.append(f"Strong engineered viral-risk fingerprint (FE {fe.score_0_100:.0f}%)")

        # 5. Stage 2 Live Fact-Check / Offline FAISS Debunk Override
        if factcheck and factcheck.ran:
            verdict = factcheck.online_verdict.upper()
            has_strong_evidence = len(factcheck.evidence) > 0
            if verdict in ("DEBUNKED", "FALSE", "FAKE") and has_strong_evidence:
                tier = RiskTier.DEBUNKED_ONLINE
                score = max(score, 88.0)
                online_override_applied = True
                top_pub = factcheck.evidence[0].publisher
                reasons.insert(0, f"Debunked by fact-checker ({top_pub})")
            elif verdict == "MISLEADING" and has_strong_evidence:
                score = max(score, 70.0)
                if tier != RiskTier.DEBUNKED_ONLINE:
                    tier = RiskTier.HIGH_RISK
                online_override_applied = True
                top_pub = factcheck.evidence[0].publisher
                reasons.insert(0, f"Rated misleading by fact-checker ({top_pub})")
            elif verdict == "VERIFIED_TRUE" and has_strong_evidence and scam_score == 0.0 and suspicious_url < 0.25 and share_hits == 0:
                score = min(score, 28.0)
                tier = RiskTier.LOW_RISK
                reasons = [f"Supported by verified online sources ({factcheck.evidence[0].publisher})"]

        if benign_guard_applied and tier == RiskTier.LOW_RISK:
            if has_official >= 1.0:
                reasons = ["Includes verified official domain (.gov.in/.nic.in/.org.in) with no scam cues"]
            else:
                reasons = ["Matches benign Indian greeting / everyday message pattern"]

        if not reasons:
            if tier == RiskTier.LOW_RISK:
                reasons = ["No strong viral manipulation or misinformation cues found"]
            else:
                reasons = ["Multiple subtle linguistic signals warrant verification before forwarding"]

        score = round(max(0.0, min(100.0, score)), 1)

        # Build crisp 1-2 sentence explanation
        if tier == RiskTier.DEBUNKED_ONLINE:
            explanation = (
                f"FLAGGED — DEBUNKED ONLINE (Risk {score:.0f}/100). "
                f"Matching fact-checks contradict this claim. Do not forward this message."
            )
        elif tier == RiskTier.HIGH_RISK:
            explanation = (
                f"FLAGGED — High pre-fact-check misinformation risk ({score:.0f}/100). "
                f"FE scored {fe.score_0_100:.0f}/100 and {nlp_short} NLP scored {nlp.score_0_100:.0f}/100. "
                f"Verify with an official source before sharing."
            )
        elif tier == RiskTier.CAUTION:
            explanation = (
                f"CAUTION — Moderate viral manipulation cues ({score:.0f}/100). "
                f"Some forward-style or claim signals are present; pause and cross-check before forwarding."
            )
        else:
            explanation = (
                f"LOW RISK ({score:.0f}/100). "
                f"No significant misinformation fingerprint or verified debunk detected."
            )

        return FusionResult(
            final_score_0_100=score,
            risk_tier=tier,
            flag_reasons=reasons[:6],
            explanation=explanation,
            fe_weight=round(fe_w, 2),
            nlp_weight=round(nlp_w, 2),
            benign_guard_applied=benign_guard_applied,
            online_override_applied=online_override_applied,
        )
