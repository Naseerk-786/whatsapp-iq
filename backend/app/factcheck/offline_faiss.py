from __future__ import annotations

import json
import logging
from typing import Any

import numpy as np

from app.config import get_settings
from app.schemas import FactCheckEvidence

logger = logging.getLogger(__name__)


class OfflineFAISSDebunkIndex:
    """Local multilingual FAISS vector store of verified Indian debunked claims (works 100% offline)."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.index: Any = None
        self.records: list[dict[str, str]] = []
        self.encoder: Any = None
        self.loaded: bool = False
        self.try_load()

    def try_load(self) -> bool:
        faiss_dir = self.settings.faiss_dir
        idx_path = faiss_dir / "index.faiss"
        meta_path = faiss_dir / "metadata.json"
        if not (idx_path.exists() and meta_path.exists()):
            logger.info("Offline FAISS debunk index not found at %s.", faiss_dir)
            self.loaded = False
            return False
        try:
            import faiss

            self.index = faiss.read_index(str(idx_path))
            self.records = json.loads(meta_path.read_text(encoding="utf-8"))
            self.loaded = True
            logger.info("Loaded offline FAISS debunk index (%d records).", len(self.records))
            return True
        except Exception as exc:
            logger.warning("Failed to load FAISS debunk index (%s).", exc)
            self.loaded = False
            return False

    def _get_encoder(self) -> Any:
        if self.encoder is None:
            from sentence_transformers import SentenceTransformer

            # Keep encoder on CPU to save RTX 4050 VRAM for MuRIL + Whisper (~40ms per query)
            self.encoder = SentenceTransformer(
                "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                device="cpu",
            )
        return self.encoder

    def search(self, query: str, top_k: int = 3, threshold: float | None = None) -> list[FactCheckEvidence]:
        if not self.loaded or self.index is None or not query.strip():
            return []
        min_sim = threshold if threshold is not None else self.settings.faiss_match_threshold
        try:
            enc = self._get_encoder()
            emb = enc.encode([query.strip()], normalize_embeddings=True)
            emb = np.asarray(emb, dtype=np.float32)
            scores, indices = self.index.search(emb, min(top_k, len(self.records)))
        except Exception as exc:
            logger.warning("Offline FAISS search error: %s", exc)
            return []

        hits: list[FactCheckEvidence] = []
        for score, idx in zip(scores[0].tolist(), indices[0].tolist()):
            if idx < 0 or idx >= len(self.records):
                continue
            if score < min_sim:
                continue
            rec = self.records[idx]
            verdict_raw = str(rec.get("verdict", "FALSE")).upper()
            verdict = "DEBUNKED" if verdict_raw in ("FALSE", "FAKE", "DEBUNKED") else verdict_raw
            hits.append(
                FactCheckEvidence(
                    source="offline_faiss",
                    publisher=str(rec.get("publisher", "Indian Fact-Check Archive")),
                    title=str(rec.get("title") or rec.get("claim", ""))[:200],
                    verdict=verdict,
                    url=str(rec.get("url", "")),
                    similarity_score=round(float(score), 3),
                    published_date=str(rec.get("date", "")),
                    snippet=str(rec.get("claim", ""))[:240],
                )
            )
        return hits
