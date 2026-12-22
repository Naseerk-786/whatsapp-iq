from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import PROJECT_ROOT, get_settings
from app.pipeline import get_pipeline
from app.presets import DEMO_PRESETS
from app.schemas import (
    AnalysisResponse,
    BatchChatResponse,
    HealthResponse,
    PresetItem,
    TextAnalyzeRequest,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    import threading

    # Warm up Stage 1 models once at startup (whisper stays lazy-loaded to conserve VRAM)
    pipe = get_pipeline()
    logger.info(
        "Pipeline ready | cuda=%s | fe=%s | hingmbert=%s | faiss=%d",
        pipe.health().cuda_available,
        pipe.fe_model.loaded,
        pipe.nlp_model.loaded,
        len(pipe.faiss_index.records),
    )
    # Pre-warm offline FAISS sentence encoder in background so the very first user click is instant!
    if pipe.faiss_index.loaded:
        threading.Thread(target=pipe.faiss_index._get_encoder, daemon=True).start()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "India-specific WhatsApp-forward misinformation risk scorer combining "
        "universal multimodal ingestion, 28 engineered Indian features (LightGBM + SHAP), "
        "fine-tuned MuRIL NLP, hybrid fusion, offline FAISS debunk cache, and live Gemini/IFCN fact-checking."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


@app.get("/", tags=["meta"])
async def root() -> Any:
    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/v1/health",
    }


@app.get("/api/v1/health", response_model=HealthResponse, tags=["meta"])
async def health() -> HealthResponse:
    return get_pipeline().health()


@app.get("/api/v1/presets", response_model=list[PresetItem], tags=["meta"])
async def get_presets() -> list[PresetItem]:
    return DEMO_PRESETS


@app.get("/api/v1/history", response_model=list[AnalysisResponse], tags=["meta"])
async def get_history(limit: int = 20) -> list[AnalysisResponse]:
    return get_pipeline().get_history(limit=limit)


@app.delete("/api/v1/history", tags=["meta"])
async def clear_history() -> dict[str, int]:
    cleared = get_pipeline().clear_history()
    return {"cleared": cleared}


@app.get("/api/v1/history/{request_id}", response_model=AnalysisResponse, tags=["meta"])
async def get_history_item(request_id: str) -> AnalysisResponse:
    item = get_pipeline().get_history_item(request_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Analysis item not found in recent history.")
    return item


@app.get("/api/v1/model-metrics", tags=["meta"])
async def get_model_metrics() -> dict[str, Any]:
    report_path = settings.artifacts_dir / "evaluation_report.json"
    if not report_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Evaluation report not found. Run backend/scripts/train_local_pipeline.py first.",
        )
    return json.loads(report_path.read_text(encoding="utf-8"))


@app.post("/api/v1/analyze/text", response_model=AnalysisResponse, tags=["analyze"])
async def analyze_text(payload: TextAnalyzeRequest) -> AnalysisResponse:
    try:
        return await get_pipeline().analyze_text_or_url(
            text=payload.text,
            run_factcheck=payload.run_factcheck,
            forwarded_many_times=payload.forwarded_many_times,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error analyzing text")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc


@app.post("/api/v1/analyze/upload", response_model=AnalysisResponse, tags=["analyze"])
async def analyze_upload(
    file: UploadFile = File(...),
    run_factcheck: bool = Form(True),
    anonymize_senders: bool = Form(True),
) -> AnalysisResponse:
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(file_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_bytes // (1024*1024)} MB limit.")
    try:
        return await get_pipeline().analyze_upload(
            filename=file.filename or "upload.bin",
            file_bytes=file_bytes,
            content_type=file.content_type or "",
            run_factcheck=run_factcheck,
            anonymize_senders=anonymize_senders,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error analyzing uploaded file %s", file.filename)
        raise HTTPException(status_code=500, detail=f"File analysis failed: {exc}") from exc


@app.post("/api/v1/analyze/batch-chat", response_model=BatchChatResponse, tags=["analyze"])
async def analyze_batch_chat(
    file: UploadFile = File(...),
    anonymize_senders: bool = Form(True),
    max_messages: int = Form(200),
) -> BatchChatResponse:
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded chat export is empty.")
    if len(file_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Chat export exceeds size limit.")
    try:
        return await get_pipeline().analyze_batch_chat(
            filename=file.filename or "chat.txt",
            file_bytes=file_bytes,
            anonymize_senders=anonymize_senders,
            max_messages=max(1, min(max_messages, 500)),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error analyzing chat export %s", file.filename)
        raise HTTPException(status_code=500, detail=f"Batch chat analysis failed: {exc}") from exc


@app.post("/api/v1/admin/reload", tags=["meta"])
async def reload_models() -> dict[str, bool]:
    return get_pipeline().reload_artifacts()


# Serve built React frontend (Part 2) on the same origin when frontend/dist exists
if FRONTEND_DIST.exists() and (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str) -> Any:
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        index_file = FRONTEND_DIST / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail="Frontend build not found")
