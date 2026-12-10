"""Central configuration, read from environment variables (see .env.example)."""

from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv(path: Path) -> None:
    """Tiny .env loader so we do not need python-dotenv. Existing env vars win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(PROJECT_ROOT / ".env")


def _path(env: str, default: Path) -> Path:
    """Relative paths in .env are resolved against the project root, not the current directory."""
    value = os.getenv(env)
    if not value:
        return default
    p = Path(value)
    return p if p.is_absolute() else PROJECT_ROOT / p


@dataclass
class Settings:
    # Which extractor to use: "rules" (no model), "ollama" (local LLM) or "hf" (Hugging Face transformers)
    llm_backend: str = field(default_factory=lambda: os.getenv("LLM_BACKEND", "rules").lower())
    ollama_url: str = field(default_factory=lambda: os.getenv("OLLAMA_URL", "http://localhost:11434"))
    ollama_model: str = field(default_factory=lambda: os.getenv("OLLAMA_MODEL", "qwen3:4b"))
    hf_model: str = field(default_factory=lambda: os.getenv("HF_MODEL", "Qwen/Qwen2.5-1.5B-Instruct"))
    llm_timeout_s: float = field(default_factory=lambda: float(os.getenv("LLM_TIMEOUT_S", "60")))
    data_dir: Path = field(default_factory=lambda: _path("PCA_DATA_DIR", PROJECT_ROOT / "data"))
    tickets_file: Path = field(default_factory=lambda: _path("PCA_TICKETS_FILE", PROJECT_ROOT / "runtime" / "tickets.json"))
    # Fixed "today" makes relative dates ("last Tuesday") reproducible in tests and demos.
    today_override: str | None = field(default_factory=lambda: os.getenv("PCA_TODAY") or None)
    # A complaint can only be filed for a visit within this many days.
    max_complaint_age_days: int = field(default_factory=lambda: int(os.getenv("PCA_MAX_AGE_DAYS", "90")))

    def today(self) -> dt.date:
        if self.today_override:
            return dt.date.fromisoformat(self.today_override)
        return dt.date.today()


def get_settings() -> Settings:
    return Settings()
