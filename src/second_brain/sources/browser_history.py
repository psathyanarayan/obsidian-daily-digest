from __future__ import annotations

import shutil
import sqlite3
import tempfile
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from second_brain.config import Settings
from second_brain.models import SourceStatus

WINDOWS_EPOCH_OFFSET_SECONDS = 11644473600


SOCIAL_DOMAINS = {
    "instagram.com", "facebook.com", "x.com", "twitter.com",
    "linkedin.com", "reddit.com",
}

RESEARCH_DOMAINS = {
    "stackoverflow.com", "arxiv.org", "medium.com", "dev.to", "wikipedia.org",
    "github.com", "docs.python.org", "developer.mozilla.org",
}

AI_DOMAINS = {
    "chat.openai.com", "gemini.google.com", "claude.ai", "perplexity.ai",
    "copilot.microsoft.com",
}


def _webkit_micros(dt_utc: datetime) -> int:
    unix_seconds = dt_utc.timestamp()
    return int((unix_seconds + WINDOWS_EPOCH_OFFSET_SECONDS) * 1_000_000)


def _date_bounds_webkit(target_date: date, timezone_name: str) -> tuple[int, int]:
    tz = ZoneInfo(timezone_name)
    start_local = datetime.combine(target_date, time.min, tzinfo=tz)
    end_local = start_local + timedelta(days=1)
    return (
        _webkit_micros(start_local.astimezone(timezone.utc)),
        _webkit_micros(end_local.astimezone(timezone.utc)),
    )


def _copy_sqlite_bundle(db_path: Path) -> Path:
    tmp_dir = Path(tempfile.mkdtemp(prefix="sbp-history-"))
    copied_db = tmp_dir / db_path.name
    shutil.copy2(db_path, copied_db)
    for suffix in ["-wal", "-shm"]:
        side_file = Path(str(db_path) + suffix)
        if side_file.exists():
            shutil.copy2(side_file, tmp_dir / side_file.name)
    return copied_db


def _history_paths(settings: Settings) -> list[Path]:
    paths: list[Path] = []

    # Chrome
    chrome_root = Path("~/Library/Application Support/Google/Chrome").expanduser()
    for profile in settings.chrome_profiles:
        paths.append(chrome_root / profile / "History")

    # Brave
    brave_root = Path("~/Library/Application Support/BraveSoftware/Brave-Browser").expanduser()
    for profile in settings.brave_profiles:
        paths.append(brave_root / profile / "History")

    # Safari (uses a different format — WebKit History.db)
    safari_path = Path("~/Library/Safari/History.db").expanduser()
    if safari_path.exists():
        paths.append(safari_path)

    return [path for path in paths if path.exists()]


def _is_safari_db(db_path: Path) -> bool:
    return db_path.parent.name == "Safari"


def _fetch_chromium_rows(copied_db: Path, start_ts: int, end_ts: int) -> list[tuple[str, str]]:
    """Returns list of (url, title) from Chromium-style history db."""
    rows = []
    try:
        conn = sqlite3.connect(f"file:{copied_db}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only = 1")
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT urls.url, COALESCE(urls.title, '')
            FROM visits
            JOIN urls ON visits.url = urls.id
            WHERE visits.visit_time >= ? AND visits.visit_time < ?
            """,
            (start_ts, end_ts),
        )
        rows = cursor.fetchall()
    except Exception:
        pass
    finally:
        try:
            conn.close()  # type: ignore[misc]
        except Exception:
            pass
    return rows


def _fetch_safari_rows(copied_db: Path, start_ts: int, end_ts: int) -> list[tuple[str, str]]:
    """
    Safari History.db uses CFAbsoluteTime: seconds since 2001-01-01 UTC.
    """
    CF_EPOCH_OFFSET = 978307200  # seconds between 1970-01-01 and 2001-01-01
    start_cf = (start_ts / 1_000_000) - WINDOWS_EPOCH_OFFSET_SECONDS - CF_EPOCH_OFFSET
    end_cf = (end_ts / 1_000_000) - WINDOWS_EPOCH_OFFSET_SECONDS - CF_EPOCH_OFFSET

    rows = []
    try:
        conn = sqlite3.connect(f"file:{copied_db}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only = 1")
        cursor = conn.cursor()
        # Try the modern schema (macOS Ventura+)
        cursor.execute(
            """
            SELECT history_items.url, COALESCE(history_visits.title, '')
            FROM history_visits
            JOIN history_items ON history_visits.history_item = history_items.id
            WHERE history_visits.visit_time >= ? AND history_visits.visit_time < ?
            """,
            (start_cf, end_cf),
        )
        rows = cursor.fetchall()
    except Exception:
        pass
    finally:
        try:
            conn.close()  # type: ignore[misc]
        except Exception:
            pass
    return rows


def fetch_browser_history(settings: Settings, target_date: date) -> tuple[dict, SourceStatus]:
    if not settings.browser_history_enabled:
        return {}, SourceStatus("browser_history", True, "disabled by config", 0)

    db_paths = _history_paths(settings)
    if not db_paths:
        return {}, SourceStatus("browser_history", False, "history files not found", 0)

    start_ts, end_ts = _date_bounds_webkit(target_date, settings.timezone)

    domains: Counter[str] = Counter()
    page_titles: list[str] = []
    total_visits = 0
    social_visits = 0
    youtube_visits = 0
    research_visits = 0
    ai_tool_visits = 0
    safari_visits = 0

    for db_path in db_paths:
        is_safari = _is_safari_db(db_path)
        try:
            copied_db = _copy_sqlite_bundle(db_path)
        except PermissionError:
            # Safari History.db requires Full Disk Access in System Settings
            # Degrade gracefully — add a note but don't crash
            continue
        except Exception:
            continue

        try:
            if is_safari:
                raw_rows = _fetch_safari_rows(copied_db, start_ts, end_ts)
            else:
                raw_rows = _fetch_chromium_rows(copied_db, start_ts, end_ts)
        except Exception:
            raw_rows = []
        finally:
            shutil.rmtree(copied_db.parent, ignore_errors=True)

        for url, title in raw_rows:
            parsed = urlparse(url or "")
            domain = parsed.netloc.lower().replace("www.", "")
            if not domain:
                continue
            domains[domain] += 1
            total_visits += 1
            if is_safari:
                safari_visits += 1
            if title:
                page_titles.append(title)

            if "youtube.com" in domain or "youtu.be" in domain:
                youtube_visits += 1
            if any(domain.endswith(social) for social in SOCIAL_DOMAINS):
                social_visits += 1
            if any(domain.endswith(research) for research in RESEARCH_DOMAINS):
                research_visits += 1
            if any(domain.endswith(ai) for ai in AI_DOMAINS):
                ai_tool_visits += 1

    non_social_visits = max(total_visits - social_visits, 0)
    top_domains = [domain for domain, _ in domains.most_common(8)]
    # Top unique page titles (non-empty, deduplicated, max 10)
    seen: set[str] = set()
    unique_titles: list[str] = []
    for t in page_titles:
        if t and t not in seen:
            seen.add(t)
            unique_titles.append(t)
            if len(unique_titles) >= 10:
                break

    payload = {
        "total_visits": total_visits,
        "safari_visits": safari_visits,
        "social_visits": social_visits,
        "youtube_visits": youtube_visits,
        "research_visits": research_visits,
        "ai_tool_visits": ai_tool_visits,
        "non_social_visits": non_social_visits,
        "top_domains": top_domains,
        "top_page_titles": unique_titles,
    }

    return payload, SourceStatus("browser_history", True, "history synced (Safari + Chromium)", total_visits)
