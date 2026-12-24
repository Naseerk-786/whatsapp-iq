from __future__ import annotations

import json
import logging
from typing import Any

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from app.config import get_settings
from app.schemas import NLPResult, NormalizedInput

logger = logging.getLogger(__name__)


class MuRILClassifier:
    """Fine-tuned Indian/Hinglish transformer classifier (HingMBERT locally, or MuRIL from Colab Pro)."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.tokenizer: Any = None
        self.model: Any = None
        self.device: str = self.settings.device
        self.model_name: str = "HingMBERT (l3cube-pune/hing-mbert, finetuned)"
        self.loaded: bool = False
        self.max_length: int = 160
        self.try_load()

    def try_load(self) -> bool:
        muril_dir = self.settings.muril_dir
        repo_id = self.settings.muril_model_repo.strip()
        has_local = muril_dir.exists() and (muril_dir / "config.json").exists()

        if not has_local and not repo_id:
            logger.info("Fine-tuned transformer directory not found at %s; NLP scorer awaiting training.", muril_dir)
            self.loaded = False
            return False

        source = str(muril_dir) if has_local else repo_id
        try:
            if has_local:
                meta_path = muril_dir / "model_meta.json"
                if meta_path.exists():
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    self.model_name = str(meta.get("display_name") or meta.get("base_model") or self.model_name)
                use_st = (muril_dir / "model.safetensors").exists()
                self.tokenizer = AutoTokenizer.from_pretrained(source)
                model = AutoModelForSequenceClassification.from_pretrained(source, use_safetensors=use_st)
            else:
                logger.info("Loading fine-tuned transformer from Hugging Face Hub: %s", repo_id)
                self.tokenizer = AutoTokenizer.from_pretrained(source)
                model = AutoModelForSequenceClassification.from_pretrained(source)
            if self.device == "cuda" and torch.cuda.is_available():
                model = model.to("cuda", dtype=torch.float16)
            else:
                self.device = "cpu"
                model = model.to("cpu")
            model.eval()
            self.model = model
            self.loaded = True
            logger.info("Loaded %s on %s (FP16=%s).", self.model_name, self.device, self.device == "cuda")
            return True
        except Exception as exc:
            logger.warning("Failed to load transformer checkpoint (%s).", exc)
            self.loaded = False
            return False

    def score(self, normalized: NormalizedInput) -> NLPResult:
        if not self.loaded or self.model is None or self.tokenizer is None:
            return NLPResult(
                score_0_100=50.0,
                probability=0.5,
                model_name=self.model_name,
                device=self.device,
                confidence=0.0,
                available=False,
            )

        text = (normalized.clean_text or normalized.raw_text or "").strip()
        if not text:
            return NLPResult(
                score_0_100=0.0,
                probability=0.0,
                model_name=self.model_name,
                device=self.device,
                confidence=1.0,
                available=True,
            )

        inputs = self.tokenizer(
            text,
            truncation=True,
            max_length=self.max_length,
            padding=True,
            return_tensors="pt",
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        with torch.no_grad():
            logits = self.model(**inputs).logits
            probs = torch.softmax(logits.float(), dim=-1)[0]
            misinfo_prob = float(probs[1].item())
            confidence = float(max(probs[0].item(), probs[1].item()))

        return NLPResult(
            score_0_100=round(misinfo_prob * 100.0, 1),
            probability=round(misinfo_prob, 4),
            model_name=self.model_name,
            device=self.device,
            confidence=round(confidence, 4),
            available=True,
        )

    def score_batch(self, texts: list[str], batch_size: int = 16) -> list[NLPResult]:
        """Fast batched inference for WhatsApp .txt chat exports."""
        if not texts:
            return []
        if not self.loaded or self.model is None or self.tokenizer is None:
            return [
                NLPResult(
                    score_0_100=50.0,
                    probability=0.5,
                    model_name=self.model_name,
                    device=self.device,
                    confidence=0.0,
                    available=False,
                )
                for _ in texts
            ]

        results: list[NLPResult] = []
        for i in range(0, len(texts), batch_size):
            chunk = [t.strip() or " " for t in texts[i : i + batch_size]]
            enc = self.tokenizer(
                chunk,
                truncation=True,
                max_length=self.max_length,
                padding=True,
                return_tensors="pt",
            )
            enc = {k: v.to(self.device) for k, v in enc.items()}
            with torch.no_grad():
                logits = self.model(**enc).logits
                probs = torch.softmax(logits.float(), dim=-1)
            for row in probs.tolist():
                p_fake = float(row[1])
                conf = float(max(row[0], row[1]))
                results.append(
                    NLPResult(
                        score_0_100=round(p_fake * 100.0, 1),
                        probability=round(p_fake, 4),
                        model_name=self.model_name,
                        device=self.device,
                        confidence=round(conf, 4),
                        available=True,
                    )
                )
        return results
