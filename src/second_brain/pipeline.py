from __future__ import annotations

from datetime import date
from pathlib import Path

from second_brain.ai.ollama_client import generate_briefing
from second_brain.ai.sentiment import SentimentAnalyzer
from second_brain.config import Settings
from second_brain.models import RunResult
from second_brain.renderer import render_daily_markdown
from second_brain.sources.browser_history import fetch_browser_history
from second_brain.sources.google_calendar import fetch_google_calendar
from second_brain.sources.google_sheets import fetch_google_expenses
from second_brain.sources.youtube_data import fetch_youtube_stats
from second_brain.utils import ensure_dir, read_existing_hash, read_previous_note_text, stable_hash


def _load_chat_entry(target_date: date) -> str:
    """Load any staged journal chat entry written by the chat server today."""
    staging_dir = Path(__file__).resolve().parents[2] / "output" / "chat_staging"
    staging_file = staging_dir / f"{target_date.isoformat()}.md"
    if staging_file.exists():
        return staging_file.read_text(encoding="utf-8")
    return ""


def run_pipeline(
    settings: Settings,
    target_date: date,
    *,
    force: bool = False,
    quality_mode: bool = False,
) -> RunResult:
    statuses = []

    expenses, expense_status = fetch_google_expenses(settings, target_date)
    statuses.append(expense_status)

    browser, browser_status = fetch_browser_history(settings, target_date)
    statuses.append(browser_status)

    youtube, youtube_status = fetch_youtube_stats(settings, target_date)
    statuses.append(youtube_status)

    calendar, calendar_status = fetch_google_calendar(settings, target_date)
    statuses.append(calendar_status)

    # Load any chat-submitted journal entry for today
    chat_entry = _load_chat_entry(target_date)

    output_dir = settings.resolve_output_dir()
    ensure_dir(output_dir)

    previous_text = read_previous_note_text(
        output_dir=output_dir,
        target_date=target_date,
        explicit_file=settings.previous_note_file,
    )
    sentiment = SentimentAnalyzer(settings).analyze(previous_text)
    # Analyze sentiment based on TODAY's activity data
    sentiment_analyzer = SentimentAnalyzer(settings)
    activity_context = {
        "calendar": calendar,
        "expenses": expenses,
        "browser": browser,
        "chat_entry": chat_entry,
    }
    sentiment = sentiment_analyzer.analyze_today_activity(activity_context)

    metrics = {
        "expenses": expenses,
        "browser": browser,
        "youtube": youtube,
        "calendar": calendar,
        "chat_entry": chat_entry,
    }

    context = {
        "date": target_date.isoformat(),
        "expenses": expenses,
        "browser": browser,
        "youtube": youtube,
        "calendar": calendar,
        "chat_entry": chat_entry,
        "sentiment": sentiment,
        "source_health": [status.__dict__ for status in statuses],
    }

    run_hash_payload = {
        "date": target_date.isoformat(),
        "metrics": metrics,
        "sentiment": sentiment,
        "quality_mode": quality_mode,
    }
    run_hash = stable_hash(run_hash_payload)

    output_file = output_dir / f"{target_date.isoformat()}.md"
    existing_hash = read_existing_hash(output_file)

    degraded_sources = [status.name for status in statuses if not status.ok]

    if existing_hash == run_hash and not force:
        return RunResult(
            output_file=output_file,
            written=False,
            run_hash=run_hash,
            degraded_sources=degraded_sources,
        )

    briefing = generate_briefing(context=context, settings=settings, quality_mode=quality_mode)

    markdown = render_daily_markdown(
        target_date=target_date,
        run_hash=run_hash,
        source_statuses=statuses,
        briefing_text=briefing["text"],
        briefing_model=briefing["model"],
        sentiment=sentiment,
        metrics=metrics,
    )
    output_file.write_text(markdown, encoding="utf-8")

    return RunResult(
        output_file=output_file,
        written=True,
        run_hash=run_hash,
        degraded_sources=degraded_sources,
    )
