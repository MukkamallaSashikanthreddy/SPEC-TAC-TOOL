"""Environment-backed application settings."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")


def _path_env(name: str, default: Path) -> Path:
    value = os.getenv(name)
    path = Path(value).expanduser() if value else default
    return path if path.is_absolute() else (ROOT_DIR / path).resolve()


class Settings:
    app_name = "SPEC-TAC TOOL"
    environment = os.getenv("APP_ENV", "development")
    database_path = _path_env("DATABASE_PATH", ROOT_DIR / "artifacts" / "spec_tac_tool.sqlite3")
    upload_dir = _path_env("UPLOAD_DIR", ROOT_DIR / "data" / "uploads")
    max_upload_mb = int(os.getenv("MAX_UPLOAD_MB", "25"))
    default_alpha = float(os.getenv("DEFAULT_ALPHA", "0.05"))
    llm_provider = os.getenv("LLM_PROVIDER", "none").strip().lower()
    llm_model = os.getenv("LLM_MODEL", "")
    llm_temperature = float(os.getenv("LLM_TEMPERATURE", "0"))
    llm_timeout_seconds = int(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")
    groq_api_key = os.getenv("GROQ_API_KEY", "")
    openrouter_api_key = os.getenv("OPENROUTER_API_KEY", "")
    openrouter_api_base = os.getenv("OPENROUTER_API_BASE", "https://openrouter.ai/api/v1")
    ollama_api_base = os.getenv("OLLAMA_API_BASE", "http://localhost:11434")
    prompt_version = "plan-v1"


settings = Settings()
settings.database_path.parent.mkdir(parents=True, exist_ok=True)
settings.upload_dir.mkdir(parents=True, exist_ok=True)
