from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_ROOT.parent


def _detect_default_device() -> str:
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "WhatsApp IQ — India Misinformation Risk Scorer"
    app_version: str = "1.0.0"

    # API Keys (never log or expose these values)
    gemini_api_key: str = Field(default="")
    google_factcheck_api_key: str = Field(default="")

    # Current Gemini model cascade (tries latest Gemini 4 first, auto-fails over to 3.5/3.1 Flash-Lite)
    gemini_primary_model: str = Field(default="gemini-4-hydrogen")
    gemini_fast_model: str = Field(default="gemini-3.5-flash-lite")
    gemini_backup_model: str = Field(default="gemini-3.1-flash-lite")
    gemini_search_model: str = Field(default="gemini-4-hydrogen")

    # Paths
    artifacts_dir: Path = Field(default=BACKEND_ROOT / "artifacts")

    # Hardware / Model settings
    device: str = Field(default_factory=_detect_default_device)
    whisper_model_size: str = Field(default="small")
    max_video_seconds: int = Field(default=90)
    video_frame_interval_seconds: float = Field(default=3.0)
    max_pdf_pages: int = Field(default=10)
    max_upload_bytes: int = Field(default=50 * 1024 * 1024)  # 50 MB

    # Scoring & Thresholds
    low_max_score: int = Field(default=34)
    caution_max_score: int = Field(default=64)
    faiss_match_threshold: float = Field(default=0.72)

    # Optional Hugging Face model repo ID for cloud deployment when local weights are not bundled
    muril_model_repo: str = Field(default="")

    # Feature flags
    enable_live_factcheck: bool = Field(default=True)
    enable_web_crawler: bool = Field(default=True)
    enable_gemini_search_tool: bool = Field(default=False)  # Requires paid Gemini tier for google_search tool
    factcheck_timeout_seconds: float = Field(default=6.0)

    # CORS (supports JSON array or comma-separated string in CORS_ORIGINS env var)
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["*"])

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, v: object) -> list[str]:
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                return ["*"]
            if stripped.startswith("["):
                import json

                parsed = json.loads(stripped)
                return [str(x).strip() for x in parsed if str(x).strip()]
            return [part.strip() for part in stripped.split(",") if part.strip()]
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        return ["*"]

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def has_google_factcheck_key(self) -> bool:
        return bool(self.google_factcheck_api_key and self.google_factcheck_api_key.strip())

    @property
    def muril_dir(self) -> Path:
        return self.artifacts_dir / "muril_finetuned"

    @property
    def faiss_dir(self) -> Path:
        return self.artifacts_dir / "faiss_debunks"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
