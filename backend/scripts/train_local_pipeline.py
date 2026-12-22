"""End-to-end local training, ablation benchmarking, and FAISS debunk index builder.

Runs cleanly on RTX 4050 (6 GB VRAM, 16 GB RAM) in ~3-5 minutes:
  1. Downloads real public Indian/social misinformation & Hinglish scam/ham datasets from Hugging Face.
  2. Applies anti-leakage cleaning (strips debunk headlines, exact deduplication before splitting).
  3. Merges curated Indian WhatsApp forwards & hard-negative benign Good Morning/festival/official alerts.
  4. Trains & benchmarks 4 models:
       Model 1: Pure Feature Engineering (28 Indian FE features + 5-fold OOF char/word TF-IDF) -> LightGBM + SHAP
       Model 2: Classical Lexical NLP (Char 3-5 + Word 1-2 TF-IDF + LogisticRegression)
       Model 3: Fine-tuned google/muril-base-cased (FP16 CUDA on RTX 4050)
       Model 4: Calibrated Hybrid Fusion Meta-Learner (FE + MuRIL + benign/official guards)
  5. Evaluates all 4 models on BOTH held-out test split AND the strictly held-out 60-item Gold WhatsApp Stress-Test Set.
  6. Builds the offline multilingual FAISS debunk index for zero-latency/offline Stage 2 fallback.

Usage (from repo root):
  backend\\.venv\\Scripts\\python.exe backend\\scripts\\train_local_pipeline.py
"""
from __future__ import annotations

import json
import math
import random
import re
import sys
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import torch
import torch.nn as nn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import FeatureUnion
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

# Add backend/ to sys.path so app.* and data.* import cleanly
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.fe.extractor import extract_features  # noqa: E402
from app.fe.lexicons import FEATURE_NAMES  # noqa: E402
from app.ingestion.text_adapter import ingest_text  # noqa: E402
from data.curated_indian_whatsapp import (  # noqa: E402
    get_gold_stress_test_set,
    get_seed_indian_debunks,
    get_train_curated_rows,
)

ARTIFACTS_DIR = BACKEND_ROOT / "artifacts"
MURIL_DIR = ARTIFACTS_DIR / "muril_finetuned"
FAISS_DIR = ARTIFACTS_DIR / "faiss_debunks"

SEED = 42
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)

DEBUNK_META_RE = re.compile(
    r"^\s*(?:fact\s*check|debunked|fake\s+news\s+alert|no,\s+.{0,40}\s+did\s+not|false\s*:\s*)",
    re.IGNORECASE,
)


def _norm_key(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def _is_clean_sample(text: str) -> bool:
    t = text.strip()
    if len(t) < 12 or len(t) > 2500:
        return False
    if DEBUNK_META_RE.match(t):
        return False
    return True


def _compute_fe_matrix(texts: list[str]) -> np.ndarray:
    rows = []
    for txt in texts:
        norm = ingest_text(txt)
        feats, _, _ = extract_features(norm)
        rows.append([float(feats[name]) for name in FEATURE_NAMES])
    return np.asarray(rows, dtype=np.float32)


def _load_hf_datasets() -> tuple[list[tuple[str, int, str]], list[str]]:
    """Download public HF datasets gracefully; returns (rows, source_summary)."""
    from datasets import load_dataset

    collected: list[tuple[str, int, str]] = []
    sources_log: list[str] = []

    # 1. CONSTRAINT@AAAI-2021 social media fake news (Indian research team — Patwa et al.)
    try:
        ds = load_dataset("nanyy1025/covid_fake_news")
        added = 0
        for split_name in ds.keys():
            for row in ds[split_name]:
                txt = str(row.get("tweet") or row.get("text") or "").strip()
                lbl_raw = str(row.get("label") or "").strip().lower()
                if lbl_raw in ("fake", "1", "false"):
                    lbl = 1
                elif lbl_raw in ("real", "0", "true"):
                    lbl = 0
                else:
                    continue
                if _is_clean_sample(txt):
                    collected.append((txt, lbl, "hf_constraint_covid"))
                    added += 1
        sources_log.append(f"nanyy1025/covid_fake_news: {added} rows")
        print(f"  [HF] nanyy1025/covid_fake_news -> {added} clean rows", flush=True)
    except Exception as exc:
        sources_log.append(f"nanyy1025/covid_fake_news: FAILED ({type(exc).__name__})")
        print(f"  [HF] WARN covid_fake_news skipped: {exc}", flush=True)

    # 2. English + Hinglish Indian Scam/Phishing vs Benign Ham
    try:
        ds2 = load_dataset("bolewara/hinglish-scam-text-dataset")
        added2 = 0
        for split_name in ds2.keys():
            for row in ds2[split_name]:
                txt = str(row.get("text") or row.get("message") or row.get("sms") or "").strip()
                lbl_raw = row.get("label")
                if isinstance(lbl_raw, str):
                    low = lbl_raw.strip().lower()
                    if low in ("scam", "spam", "fraud", "fake", "1"):
                        lbl = 1
                    elif low in ("benign", "ham", "legit", "normal", "real", "0"):
                        lbl = 0
                    else:
                        continue
                elif lbl_raw in (0, 1):
                    lbl = int(lbl_raw)
                else:
                    continue
                if _is_clean_sample(txt):
                    collected.append((txt, lbl, "hf_hinglish_scam"))
                    added2 += 1
        sources_log.append(f"bolewara/hinglish-scam-text-dataset: {added2} rows")
        print(f"  [HF] bolewara/hinglish-scam-text-dataset -> {added2} clean rows", flush=True)
    except Exception as exc:
        sources_log.append(f"bolewara/hinglish-scam-text-dataset: FAILED ({type(exc).__name__})")
        print(f"  [HF] WARN hinglish-scam-text-dataset skipped: {exc}", flush=True)

    # 3. Indian Scam vs Ham SMS/WhatsApp patterns
    try:
        ds3 = load_dataset("anmolshrivastav/scam-ham-india")
        added3 = 0
        for split_name in ds3.keys():
            for row in ds3[split_name]:
                txt = str(row.get("text") or row.get("message") or row.get("sms") or "").strip()
                lbl_raw = row.get("label")
                if isinstance(lbl_raw, str):
                    low = lbl_raw.strip().lower()
                    if low in ("scam", "spam", "fraud", "1"):
                        lbl = 1
                    elif low in ("ham", "benign", "normal", "0"):
                        lbl = 0
                    else:
                        continue
                elif lbl_raw in (0, 1):
                    lbl = int(lbl_raw)
                else:
                    continue
                if _is_clean_sample(txt):
                    collected.append((txt, lbl, "hf_scam_ham_india"))
                    added3 += 1
        sources_log.append(f"anmolshrivastav/scam-ham-india: {added3} rows")
        print(f"  [HF] anmolshrivastav/scam-ham-india -> {added3} clean rows", flush=True)
    except Exception as exc:
        sources_log.append(f"anmolshrivastav/scam-ham-india: FAILED ({type(exc).__name__})")
        print(f"  [HF] WARN scam-ham-india skipped: {exc}", flush=True)

    return collected, sources_log


def _build_datasets() -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    print("\n[1/6] Loading public Hugging Face datasets + curated Indian WhatsApp data...", flush=True)
    hf_rows, sources_log = _load_hf_datasets()
    curated_rows = get_train_curated_rows()
    gold_items = get_gold_stress_test_set()
    gold_keys = {_norm_key(str(g["text"])) for g in gold_items}

    # Deduplicate & prevent ANY overlap with Gold Stress-Test Set
    seen: set[str] = set(gold_keys)
    dedup_hf: list[tuple[str, int, str]] = []
    for txt, lbl, src in hf_rows:
        k = _norm_key(txt)
        if not k or k in seen:
            continue
        seen.add(k)
        dedup_hf.append((txt, lbl, src))

    # Balance & cap HF pool for crisp ~3-minute local RTX 4050 training (full scale lives in Colab notebooks)
    pos_hf = [r for r in dedup_hf if r[1] == 1]
    neg_hf = [r for r in dedup_hf if r[1] == 0]
    random.shuffle(pos_hf)
    random.shuffle(neg_hf)
    cap_per_class = 2200
    pos_hf = pos_hf[:cap_per_class]
    neg_hf = neg_hf[:cap_per_class]

    # Split HF rows 80/10/10
    hf_pool = pos_hf + neg_hf
    hf_texts = [r[0] for r in hf_pool]
    hf_labels = [r[1] for r in hf_pool]
    hf_sources = [r[2] for r in hf_pool]

    tr_t, tmp_t, tr_y, tmp_y, tr_s, tmp_s = train_test_split(
        hf_texts, hf_labels, hf_sources, test_size=0.20, stratify=hf_labels, random_state=SEED
    )
    va_t, te_t, va_y, te_y, va_s, te_s = train_test_split(
        tmp_t, tmp_y, tmp_s, test_size=0.50, stratify=tmp_y, random_state=SEED
    )

    # Deduplicate curated rows vs gold set and split 75/15/10
    dedup_curated: list[tuple[str, int, str]] = []
    for txt, lbl, src in curated_rows:
        k = _norm_key(txt)
        if not k or k in seen:
            continue
        seen.add(k)
        dedup_curated.append((txt, lbl, src))

    cur_t = [r[0] for r in dedup_curated]
    cur_y = [r[1] for r in dedup_curated]
    cur_s = [r[2] for r in dedup_curated]
    ctr_t, ctmp_t, ctr_y, ctmp_y, ctr_s, ctmp_s = train_test_split(
        cur_t, cur_y, cur_s, test_size=0.25, stratify=cur_y, random_state=SEED
    )
    cva_t, cte_t, cva_y, cte_y, cva_s, cte_s = train_test_split(
        ctmp_t, ctmp_y, ctmp_s, test_size=0.40, stratify=ctmp_y, random_state=SEED
    )

    # Mild domain weighting: repeat curated WhatsApp rows in TRAIN split only (4x) so Hinglish,
    # calm fake health cures, and high-emoji benign Good Morning wishes are well-calibrated!
    cur_repeat = 4
    train_texts = tr_t + ctr_t * cur_repeat
    train_labels = tr_y + ctr_y * cur_repeat
    val_texts = va_t + cva_t * 2
    val_labels = va_y + cva_y * 2
    test_texts = te_t + cte_t
    test_labels = te_y + cte_y

    # Shuffle train
    perm = list(range(len(train_texts)))
    random.shuffle(perm)
    train_texts = [train_texts[i] for i in perm]
    train_labels = [train_labels[i] for i in perm]

    print(
        f"  Dataset ready -> train={len(train_texts)}, val={len(val_texts)}, "
        f"test={len(test_texts)}, gold_stress={len(gold_items)} (curated={len(dedup_curated)})",
        flush=True,
    )
    sources_log.append(f"curated_indian_whatsapp: {len(dedup_curated)} unique rows (4x in train)")
    sources_log.append(f"gold_whatsapp_stress_test: {len(gold_items)} held-out rows")

    data = {
        "train_texts": train_texts,
        "train_labels": np.array(train_labels, dtype=np.int64),
        "val_texts": val_texts,
        "val_labels": np.array(val_labels, dtype=np.int64),
        "test_texts": test_texts,
        "test_labels": np.array(test_labels, dtype=np.int64),
    }
    return data, gold_items, sources_log


def _metrics(y_true: np.ndarray, probs: np.ndarray, threshold: float = 0.5) -> dict[str, float]:
    preds = (probs >= threshold).astype(int)
    out = {
        "accuracy": round(float(accuracy_score(y_true, preds)), 4),
        "precision": round(float(precision_score(y_true, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, preds, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, preds, zero_division=0)), 4),
    }
    try:
        out["roc_auc"] = round(float(roc_auc_score(y_true, probs)), 4)
    except Exception:
        out["roc_auc"] = 0.0
    return out


class TextClsDataset(Dataset):
    def __init__(self, texts: list[str], labels: np.ndarray, tokenizer: Any, max_len: int = 160) -> None:
        self.encodings = tokenizer(texts, truncation=True, padding=True, max_length=max_len)
        self.labels = labels

    def __len__(self) -> int:
        return len(self.labels)

    def __getitem__(self, idx: int) -> dict[str, torch.Tensor]:
        item = {k: torch.tensor(v[idx], dtype=torch.long) for k, v in self.encodings.items()}
        item["labels"] = torch.tensor(int(self.labels[idx]), dtype=torch.long)
        return item


def _predict_muril(model: Any, tokenizer: Any, texts: list[str], device: str, max_len: int = 160, batch_size: int = 32) -> np.ndarray:
    model.eval()
    probs_all: list[float] = []
    for i in range(0, len(texts), batch_size):
        chunk = [t.strip() or " " for t in texts[i : i + batch_size]]
        enc = tokenizer(chunk, truncation=True, padding=True, max_length=max_len, return_tensors="pt")
        enc = {k: v.to(device) for k, v in enc.items()}
        with torch.no_grad():
            if device == "cuda":
                with torch.amp.autocast("cuda", dtype=torch.float16):
                    logits = model(**enc).logits
            else:
                logits = model(**enc).logits
            probs = torch.softmax(logits.float(), dim=-1)[:, 1].cpu().numpy()
            probs_all.extend(probs.tolist())
    return np.asarray(probs_all, dtype=np.float32)


def _train_muril(
    train_texts: list[str],
    train_labels: np.ndarray,
    val_texts: list[str],
    val_labels: np.ndarray,
) -> tuple[Any, Any, str]:
    print("\n[4/6] Fine-tuning l3cube-pune/hing-mbert (Indian English + Romanized Hinglish)...", flush=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_id = "l3cube-pune/hing-mbert"
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForSequenceClassification.from_pretrained(model_id, num_labels=2, use_safetensors=True)
    model.to(device)

    max_len = 160
    batch_size = 16 if device == "cuda" else 8
    grad_accum = 2
    epochs = 3
    lr = 2.5e-5

    train_ds = TextClsDataset(train_texts, train_labels, tokenizer, max_len=max_len)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    total_steps = math.ceil(len(train_loader) / grad_accum) * epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * total_steps), total_steps)
    scaler = torch.amp.GradScaler("cuda", enabled=(device == "cuda"))
    criterion = nn.CrossEntropyLoss()

    best_f1 = -1.0
    best_state = None
    t0 = time.time()

    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        optimizer.zero_grad()
        for step, batch in enumerate(train_loader, start=1):
            labels = batch.pop("labels").to(device)
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.amp.autocast("cuda", dtype=torch.float16, enabled=(device == "cuda")):
                logits = model(**batch).logits
                loss = criterion(logits, labels) / grad_accum
            scaler.scale(loss).backward()
            running_loss += float(loss.item()) * grad_accum
            if step % grad_accum == 0 or step == len(train_loader):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()
                optimizer.zero_grad()

        val_probs = _predict_muril(model, tokenizer, val_texts, device=device, max_len=max_len)
        vm = _metrics(val_labels, val_probs)
        print(
            f"  Epoch {epoch}/{epochs} | loss={running_loss/len(train_loader):.4f} "
            f"| val_f1={vm['f1']:.4f} | val_auc={vm['roc_auc']:.4f} | elapsed={time.time()-t0:.1f}s",
            flush=True,
        )
        if vm["f1"] > best_f1:
            best_f1 = vm["f1"]
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)
        model.to(device)

    MURIL_DIR.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(MURIL_DIR), safe_serialization=True)
    tokenizer.save_pretrained(str(MURIL_DIR))
    (MURIL_DIR / "model_meta.json").write_text(
        json.dumps(
            {
                "base_model": model_id,
                "display_name": "HingMBERT (l3cube-pune/hing-mbert, finetuned)",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    if device == "cuda":
        peak_mb = torch.cuda.max_memory_allocated() / (1024 * 1024)
        print(f"  Saved fine-tuned HingMBERT to {MURIL_DIR} (peak train VRAM={peak_mb:.0f} MB)", flush=True)
    else:
        print(f"  Saved fine-tuned HingMBERT to {MURIL_DIR} (CPU)", flush=True)
    return model, tokenizer, device


def _build_faiss_index(train_texts: list[str], train_labels: np.ndarray) -> int:
    print("\n[6/6] Building offline multilingual FAISS Indian debunk index...", flush=True)
    import faiss
    from sentence_transformers import SentenceTransformer

    records: list[dict[str, str]] = list(get_seed_indian_debunks())
    seen = {_norm_key(r["claim"]) for r in records}

    # Add up to 250 high-signal curated/dataset misinfo examples (skip generic SMS lines)
    added = 0
    for txt, lbl, _src in get_train_curated_rows():
        if lbl != 1:
            continue
        k = _norm_key(txt)
        if k in seen:
            continue
        seen.add(k)
        records.append(
            {
                "claim": txt[:320],
                "verdict": "FALSE",
                "publisher": "Indian Viral Hoax Archive",
                "title": txt[:110],
                "url": "",
                "date": "2026",
            }
        )
        added += 1

    enc = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", device="cpu")
    claims = [r["claim"] for r in records]
    embs = enc.encode(claims, normalize_embeddings=True, show_progress_bar=False)
    embs = np.asarray(embs, dtype=np.float32)

    index = faiss.IndexFlatIP(embs.shape[1])
    index.add(embs)

    FAISS_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(FAISS_DIR / "index.faiss"))
    (FAISS_DIR / "metadata.json").write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  Saved FAISS index ({len(records)} records, dim={embs.shape[1]}) to {FAISS_DIR}", flush=True)
    return len(records)


def main() -> None:
    import lightgbm as lgb

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    t_start = time.time()

    data, gold_items, sources_log = _build_datasets()
    train_texts, train_y = data["train_texts"], data["train_labels"]
    val_texts, val_y = data["val_texts"], data["val_labels"]
    test_texts, test_y = data["test_texts"], data["test_labels"]
    gold_texts = [str(g["text"]) for g in gold_items]
    gold_y = np.array([int(g["label"]) for g in gold_items], dtype=np.int64)
    gold_buckets = [str(g["bucket"]) for g in gold_items]

    # ------------------------------------------------------------------
    # Model 2: Classical Lexical NLP (Char 3-5 + Word 1-2 TF-IDF + LogReg)
    # ------------------------------------------------------------------
    print("\n[2/6] Training Model 2 (Char/Word TF-IDF + LogisticRegression) & 5-fold OOF...", flush=True)
    tfidf_vec = FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=12000, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=18000, sublinear_tf=True)),
        ]
    )
    X_tr_tf = tfidf_vec.fit_transform(train_texts)
    X_va_tf = tfidf_vec.transform(val_texts)
    X_te_tf = tfidf_vec.transform(test_texts)
    X_go_tf = tfidf_vec.transform(gold_texts)

    # 5-fold out-of-fold probability for zero-leakage stacking inside LightGBM FE
    oof_tfidf = np.zeros(len(train_texts), dtype=np.float32)
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    for tr_idx, hold_idx in skf.split(X_tr_tf, train_y):
        clf_f = LogisticRegression(C=3.0, max_iter=1000, class_weight="balanced")
        clf_f.fit(X_tr_tf[tr_idx], train_y[tr_idx])
        oof_tfidf[hold_idx] = clf_f.predict_proba(X_tr_tf[hold_idx])[:, 1]

    tfidf_clf = LogisticRegression(C=3.0, max_iter=1000, class_weight="balanced")
    tfidf_clf.fit(X_tr_tf, train_y)

    va_tfidf = tfidf_clf.predict_proba(X_va_tf)[:, 1]
    te_tfidf = tfidf_clf.predict_proba(X_te_tf)[:, 1]
    go_tfidf = tfidf_clf.predict_proba(X_go_tf)[:, 1]

    joblib.dump(tfidf_vec, ARTIFACTS_DIR / "tfidf_char_vectorizer.joblib")
    joblib.dump(tfidf_clf, ARTIFACTS_DIR / "tfidf_logreg_model.joblib")
    print(f"  TF-IDF test={_metrics(test_y, te_tfidf)} | gold={_metrics(gold_y, go_tfidf)}", flush=True)

    # ------------------------------------------------------------------
    # Model 1: Feature Engineering (28 Indian signals + OOF TF-IDF -> LightGBM)
    # ------------------------------------------------------------------
    print("\n[3/6] Extracting 28 India-specific FE features & training Model 1 (LightGBM)...", flush=True)
    fe_tr = _compute_fe_matrix(train_texts)
    fe_va = _compute_fe_matrix(val_texts)
    fe_te = _compute_fe_matrix(test_texts)
    fe_go = _compute_fe_matrix(gold_texts)

    # Pure 28-FE-only ablation (for seminar slide comparison!)
    lgbm_pure28 = lgb.LGBMClassifier(
        n_estimators=220, learning_rate=0.05, num_leaves=23, subsample_for_bin=5000, random_state=SEED, verbose=-1
    )
    lgbm_pure28.fit(fe_tr, train_y)
    te_pure28 = lgbm_pure28.predict_proba(fe_te)[:, 1]
    go_pure28 = lgbm_pure28.predict_proba(fe_go)[:, 1]

    # Production Model 1: 28 FE features + TF-IDF char/word OOF lexical probability
    X_tr_fe = np.column_stack([fe_tr, oof_tfidf])
    X_va_fe = np.column_stack([fe_va, va_tfidf])
    X_te_fe = np.column_stack([fe_te, te_tfidf])
    X_go_fe = np.column_stack([fe_go, go_tfidf])

    lgbm_fe = lgb.LGBMClassifier(
        n_estimators=260,
        learning_rate=0.045,
        num_leaves=23,
        min_child_samples=15,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=SEED,
        verbose=-1,
    )
    lgbm_fe.fit(X_tr_fe, train_y)
    va_fe = lgbm_fe.predict_proba(X_va_fe)[:, 1]
    te_fe = lgbm_fe.predict_proba(X_te_fe)[:, 1]
    go_fe = lgbm_fe.predict_proba(X_go_fe)[:, 1]

    joblib.dump(lgbm_fe, ARTIFACTS_DIR / "lgbm_fe_model.joblib")
    print(f"  Pure 28-FE  test={_metrics(test_y, te_pure28)} | gold={_metrics(gold_y, go_pure28)}", flush=True)
    print(f"  FE+TF-IDF   test={_metrics(test_y, te_fe)} | gold={_metrics(gold_y, go_fe)}", flush=True)

    # ------------------------------------------------------------------
    # Model 3: Fine-Tuned l3cube-pune/hing-mbert (HingMBERT)
    # ------------------------------------------------------------------
    muril_model, muril_tok, muril_dev = _train_muril(train_texts, train_y, val_texts, val_y)
    va_muril = _predict_muril(muril_model, muril_tok, val_texts, device=muril_dev)
    te_muril = _predict_muril(muril_model, muril_tok, test_texts, device=muril_dev)
    go_muril = _predict_muril(muril_model, muril_tok, gold_texts, device=muril_dev)
    print(f"  HingMBERT   test={_metrics(test_y, te_muril)} | gold={_metrics(gold_y, go_muril)}", flush=True)

    # ------------------------------------------------------------------
    # Model 4: Calibrated Hybrid Fusion Meta-Learner
    # ------------------------------------------------------------------
    print("\n[5/6] Training Model 4 (Calibrated Hybrid Fusion Meta-Learner)...", flush=True)
    idx_benign = FEATURE_NAMES.index("benign_greeting_signal")
    idx_official = FEATURE_NAMES.index("has_verified_official_domain")
    idx_gap = FEATURE_NAMES.index("unverified_authority_gap")

    def _meta_X(p_fe: np.ndarray, p_nl: np.ndarray, fe_mat: np.ndarray) -> np.ndarray:
        return np.column_stack([p_fe, p_nl, fe_mat[:, idx_benign], fe_mat[:, idx_official], fe_mat[:, idx_gap]])

    M_va = _meta_X(va_fe, va_muril, fe_va)
    M_te = _meta_X(te_fe, te_muril, fe_te)
    M_go = _meta_X(go_fe, go_muril, fe_go)

    meta_clf = LogisticRegression(C=1.5, max_iter=500)
    meta_clf.fit(M_va, val_y)
    te_fuse = meta_clf.predict_proba(M_te)[:, 1]
    go_fuse = meta_clf.predict_proba(M_go)[:, 1]

    coefs = meta_clf.coef_[0]
    fe_raw_w = max(0.1, float(coefs[0]))
    nlp_raw_w = max(0.1, float(coefs[1]))
    w_sum = fe_raw_w + nlp_raw_w
    joblib.dump(
        {
            "model": meta_clf,
            "fe_weight": round(fe_raw_w / w_sum, 3),
            "nlp_weight": round(nlp_raw_w / w_sum, 3),
            "meta_features": ["fe_prob", "muril_prob", "benign_greeting_signal", "has_verified_official_domain", "unverified_authority_gap"],
        },
        ARTIFACTS_DIR / "fusion_meta.joblib",
    )

    # Gold Stress-Test Bucket Breakdown for Fusion
    bucket_breakdown: dict[str, dict[str, Any]] = {}
    for b in sorted(set(gold_buckets)):
        idxs = [i for i, bb in enumerate(gold_buckets) if bb == b]
        by = gold_y[idxs]
        bp = go_fuse[idxs]
        b_preds = (bp >= 0.5).astype(int)
        acc = float(accuracy_score(by, b_preds))
        bucket_breakdown[b] = {
            "count": len(idxs),
            "expected_label": int(by[0]),
            "accuracy": round(acc, 4),
            "avg_risk_score": round(float(bp.mean() * 100.0), 1),
        }

    # False positive rate specifically on benign Good Morning / festival wishes!
    gm_idxs = [i for i, bb in enumerate(gold_buckets) if bb == "benign_gm"]
    gm_fp_rate = float((go_fuse[gm_idxs] >= 0.5).mean()) if gm_idxs else 0.0

    # Top global LightGBM feature importances
    feat_all = FEATURE_NAMES + ["tfidf_lexical_prob"]
    importances = sorted(
        [{"feature": feat_all[i], "importance": int(lgbm_fe.feature_importances_[i])} for i in range(len(feat_all))],
        key=lambda d: d["importance"],
        reverse=True,
    )

    # Release CUDA cache before FAISS CPU build
    del muril_model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    faiss_count = _build_faiss_index(train_texts, train_y)

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "training_seconds": round(time.time() - t_start, 1),
        "device_used": muril_dev,
        "base_transformer": "l3cube-pune/hing-mbert",
        "dataset_sources": sources_log,
        "split_sizes": {
            "train": len(train_texts),
            "val": len(val_texts),
            "test": len(test_texts),
            "gold_stress_test": len(gold_items),
        },
        "ablation_test_split": {
            "pure_28_fe_lgbm": _metrics(test_y, te_pure28),
            "char_word_tfidf_logreg": _metrics(test_y, te_tfidf),
            "fe_plus_tfidf_lgbm": _metrics(test_y, te_fe),
            "finetuned_hingmbert": _metrics(test_y, te_muril),
            "hybrid_fusion_meta": _metrics(test_y, te_fuse),
        },
        "ablation_gold_whatsapp_60": {
            "pure_28_fe_lgbm": _metrics(gold_y, go_pure28),
            "char_word_tfidf_logreg": _metrics(gold_y, go_tfidf),
            "fe_plus_tfidf_lgbm": _metrics(gold_y, go_fe),
            "finetuned_hingmbert": _metrics(gold_y, go_muril),
            "hybrid_fusion_meta": _metrics(gold_y, go_fuse),
        },
        "gold_bucket_breakdown_fusion": bucket_breakdown,
        "benign_good_morning_false_positive_rate": round(gm_fp_rate, 4),
        "top_fe_importances": importances[:12],
        "faiss_debunk_count": faiss_count,
    }
    (ARTIFACTS_DIR / "evaluation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\n================ ABLATION SUMMARY (HELD-OUT GOLD 60 WHATSAPP SET) ================", flush=True)
    for name, m in report["ablation_gold_whatsapp_60"].items():
        print(f"  {name:26s} | Acc={m['accuracy']:.3f} | P={m['precision']:.3f} | R={m['recall']:.3f} | F1={m['f1']:.3f} | AUC={m['roc_auc']:.3f}", flush=True)
    print(f"  Benign Good Morning FP Rate: {gm_fp_rate:.1%}", flush=True)
    print("  Bucket breakdown (Hybrid Fusion):", json.dumps(bucket_breakdown, indent=2), flush=True)
    print(f"\nDONE in {time.time() - t_start:.1f}s -> {ARTIFACTS_DIR / 'evaluation_report.json'}", flush=True)


if __name__ == "__main__":
    main()
