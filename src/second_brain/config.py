from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Settings:
    project_root: Path
    timezone: str
    weekly_budget: float

    obsidian_vault_path: Path | None
    obsidian_journals_subdir: str
    repo_output_dir: Path

    ollama_endpoint: str
    ollama_model_fast: str
    ollama_model_quality: str
    ollama_timeout_seconds: int

    sentiment_enabled: bool
    sentiment_model: str

    google_sheets_enabled: bool
    google_service_account_file: Path
    google_spreadsheet_id: str
    google_worksheet_name: str

    browser_history_enabled: bool
    chrome_profiles: list[str]
    brave_profiles: list[str]

    youtube_enabled: bool
    youtube_api_key: str
    youtube_channel_id: str

    google_calendar_enabled: bool
    google_calendar_id: str

    previous_note_file: Path | None

    def resolve_output_dir(self) -> Path:
        if self.obsidian_vault_path and self.obsidian_vault_path.exists():
            return self.obsidian_vault_path / self.obsidian_journals_subdir
        return self.repo_output_dir


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: str) -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _maybe_path(value: str) -> Path | None:
    value = value.strip()
    if not value:
        return None
    return Path(value).expanduser()


def load_settings(project_root: Path) -> Settings:
    load_dotenv(project_root / ".env")

    obsidian_vault_path = _maybe_path(os.getenv("OBSIDIAN_VAULT_PATH", ""))
    repo_output_dir = (project_root / os.getenv("REPO_OUTPUT_DIR", "output/Journals")).resolve()

    service_account_raw = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "config/google-service-account.json")
    google_service_account_file = (project_root / service_account_raw).resolve()

    previous_note_file = _maybe_path(os.getenv("PREVIOUS_NOTE_FILE", ""))

    return Settings(
        project_root=project_root,
        timezone=os.getenv("TIMEZONE", "Asia/Kolkata"),
        weekly_budget=float(os.getenv("WEEKLY_BUDGET", "0")),
        obsidian_vault_path=obsidian_vault_path,
        obsidian_journals_subdir=os.getenv("OBSIDIAN_JOURNALS_SUBDIR", "Journals"),
        repo_output_dir=repo_output_dir,
        ollama_endpoint=os.getenv("OLLAMA_ENDPOINT", "http://localhost:11434/api/generate"),
        ollama_model_fast=os.getenv("OLLAMA_MODEL_FAST", "qwen2.5:3b-instruct"),
        ollama_model_quality=os.getenv("OLLAMA_MODEL_QUALITY", "llama3.1:8b-instruct-q4_K_M"),
        ollama_timeout_seconds=int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "45")),
        sentiment_enabled=_env_bool("SENTIMENT_ENABLED", True),
        sentiment_model=os.getenv(
            "SENTIMENT_MODEL",
            "distilbert-base-uncased-finetuned-sst-2-english",
        ),
        google_sheets_enabled=_env_bool("GOOGLE_SHEETS_ENABLED", True),
        google_service_account_file=google_service_account_file,
        google_spreadsheet_id=os.getenv("GOOGLE_SPREADSHEET_ID", "").strip(),
        google_worksheet_name=os.getenv("GOOGLE_WORKSHEET_NAME", "Expenses").strip(),
        browser_history_enabled=_env_bool("BROWSER_HISTORY_ENABLED", True),
        chrome_profiles=_env_list("CHROME_PROFILES", "Default"),
        brave_profiles=_env_list("BRAVE_PROFILES", "Default"),
        youtube_enabled=_env_bool("YOUTUBE_ENABLED", True),
        youtube_api_key=os.getenv("YOUTUBE_API_KEY", "").strip(),
        youtube_channel_id=os.getenv("YOUTUBE_CHANNEL_ID", "").strip(),
        google_calendar_enabled=_env_bool("GOOGLE_CALENDAR_ENABLED", False),
        google_calendar_id=os.getenv("GOOGLE_CALENDAR_ID", "").strip(),
        previous_note_file=previous_note_file,
    )
