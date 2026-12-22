from __future__ import annotations

import logging
import math
from typing import Any

import joblib
import numpy as np

from app.config import get_settings
from app.fe.extractor import extract_features
from app.fe.lexicons import FEATURE_DISPLAY_NAMES, FEATURE_NAMES
from app.schemas import FeatureContribution, FEResult, NormalizedInput

logger = logging.getLogger(__name__)


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


class FeatureEngineeringModel:
    """LightGBM + TreeSHAP scorer over the 28 engineered WhatsApp features + TF-IDF lexical meta-feature."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.lgbm_model: Any = None
        self.tfidf_vec: Any = None
        self.tfidf_clf: Any = None
        self.shap_explainer: Any = None
        self.feature_order: list[str] = list(FEATURE_NAMES) + ["tfidf_lexical_prob"]
        self.loaded: bool = False
        self.try_load()

    def try_load(self) -> bool:
        art = self.settings.artifacts_dir
        lgbm_path = art / "lgbm_fe_model.joblib"
        vec_path = art / "tfidf_char_vectorizer.joblib"
        clf_path = art / "tfidf_logreg_model.joblib"
        if not (lgbm_path.exists() and vec_path.exists() and clf_path.exists()):
            logger.info("FE artifacts not yet present in %s; using transparent heuristic scorer.", art)
            self.loaded = False
            return False
        try:
            self.lgbm_model = joblib.load(lgbm_path)
            self.tfidf_vec = joblib.load(vec_path)
            self.tfidf_clf = joblib.load(clf_path)
            try:
                import shap

                self.shap_explainer = shap.TreeExplainer(self.lgbm_model)
            except Exception as exc:
                logger.warning("SHAP TreeExplainer disabled (%s).", exc)
                self.shap_explainer = None
            self.loaded = True
            logger.info("Loaded LightGBM FE model + TF-IDF lexical model + SHAP explainer.")
            return True
        except Exception as exc:
            logger.warning("Failed to load FE artifacts (%s); falling back to heuristic scorer.", exc)
            self.loaded = False
            return False

    def _heuristic_predict(self, feats: dict[str, float]) -> tuple[float, list[FeatureContribution]]:
        """Interpretable fallback formula if trained LightGBM artifact is missing."""
        weights = {
            "share_now_phrase_hits": 0.95,
            "time_pressure_hits": 0.70,
            "plausible_deniability_cue": 0.55,
            "guilt_coercion_hits": 0.85,
            "unverified_authority_gap": 1.10,
            "vague_insider_source_hits": 0.90,
            "fear_panic_score": 1.15,
            "miracle_cure_score": 1.65,
            "financial_bait_score": 1.70,
            "outrage_communal_intensity": 1.05,
            "suspicious_url_score": 1.40,
            "forwarded_many_times_flag": 0.55,
            "all_caps_word_ratio": 0.85,
            "unicode_spoofed_font_count": 0.04,
            "alert_emoji_count": 0.14,
            "exclamation_burst_count": 0.18,
            "has_verified_official_domain": -1.80,
            "benign_greeting_signal": -2.60,
        }
        logit = -1.65
        contribs: list[FeatureContribution] = []
        for k, w in weights.items():
            val = float(feats.get(k, 0.0))
            delta = val * w
            logit += delta
            if abs(delta) >= 0.05:
                contribs.append(
                    FeatureContribution(
                        feature=k,
                        display_name=FEATURE_DISPLAY_NAMES.get(k, k),
                        value=round(val, 4),
                        shap_value=round(delta, 4),
                        direction="increases_risk" if delta > 0 else "decreases_risk",
                    )
                )
        contribs.sort(key=lambda c: abs(c.shap_value), reverse=True)
        return _sigmoid(logit), contribs[:8]

    def score(self, normalized: NormalizedInput) -> FEResult:
        feats, pillars, spans = extract_features(normalized)

        if not self.loaded:
            prob, contribs = self._heuristic_predict(feats)
            return FEResult(
                score_0_100=round(prob * 100.0, 1),
                probability=round(prob, 4),
                tfidf_lexical_prob=0.0,
                raw_features=feats,
                pillars=pillars,
                top_contributors=contribs,
                spans=spans,
                model_type="heuristic_fe_fallback",
            )

        clean_text = normalized.clean_text or normalized.raw_text or ""
        tfidf_x = self.tfidf_vec.transform([clean_text])
        tfidf_prob = float(self.tfidf_clf.predict_proba(tfidf_x)[0, 1])

        row_values = [float(feats[name]) for name in FEATURE_NAMES] + [tfidf_prob]
        X = np.array([row_values], dtype=np.float32)
        prob = float(self.lgbm_model.predict_proba(X)[0, 1])

        contribs: list[FeatureContribution] = []
        if self.shap_explainer is not None:
            try:
                shap_vals = self.shap_explainer.shap_values(X)
                # Handle both binary list [class0, class1] and single array shapes
                if isinstance(shap_vals, list):
                    sv = np.array(shap_vals[1][0], dtype=float)
                elif getattr(shap_vals, "ndim", 0) == 3:
                    sv = np.array(shap_vals[0, :, 1], dtype=float)
                else:
                    sv = np.array(shap_vals[0], dtype=float)

                for i, fname in enumerate(self.feature_order):
                    val = float(row_values[i])
                    s_val = float(sv[i])
                    if abs(s_val) < 0.01:
                        continue
                    contribs.append(
                        FeatureContribution(
                            feature=fname,
                            display_name=FEATURE_DISPLAY_NAMES.get(fname, fname),
                            value=round(val, 4),
                            shap_value=round(s_val, 4),
                            direction="increases_risk" if s_val > 0 else "decreases_risk",
                        )
                    )
                contribs.sort(key=lambda c: abs(c.shap_value), reverse=True)
            except Exception as exc:
                logger.warning("SHAP computation failed (%s); falling back to raw signal magnitudes.", exc)

        return FEResult(
            score_0_100=round(prob * 100.0, 1),
            probability=round(prob, 4),
            tfidf_lexical_prob=round(tfidf_prob, 4),
            raw_features=feats,
            pillars=pillars,
            top_contributors=contribs[:10],
            spans=spans,
            model_type="lightgbm_shap_28fe_plus_tfidf",
        )
