from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dateutil import parser as date_parser


def parse_target_date(value: str | None, timezone_name: str) -> date:
    if value:
        return date_parser.parse(value).date()
    return datetime.now(ZoneInfo(timezone_name)).date()


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def stable_hash(payload: Any) -> str:
    normalized = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def parse_frontmatter(markdown_text: str) -> dict[str, str]:
    lines = markdown_text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        return {}

    parsed: dict[str, str] = {}
    for line in lines[1:]:
        stripped = line.strip()
        if stripped == "---":
            break
        if ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        parsed[key.strip()] = value.strip()
    return parsed


def read_existing_hash(output_file: Path) -> str | None:
    if not output_file.exists():
        return None
    content = output_file.read_text(encoding="utf-8")
    return parse_frontmatter(content).get("run_hash")


def read_previous_note_text(
    output_dir: Path,
    target_date: date,
    explicit_file: Path | None = None,
) -> str:
    if explicit_file and explicit_file.exists():
        return explicit_file.read_text(encoding="utf-8")

    previous_file = output_dir / f"{(target_date - timedelta(days=1)).isoformat()}.md"
    if previous_file.exists():
        return previous_file.read_text(encoding="utf-8")
    return ""


def safe_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    if isinstance(value, (float, int)):
        return float(value)
    cleaned = str(value).replace(",", "").strip()
    for token in ["INR", "Rs", "$", "EUR"]:
        cleaned = cleaned.replace(token, "")
    try:
        return float(cleaned)
    except ValueError:
        return default
