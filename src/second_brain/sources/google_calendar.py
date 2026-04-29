from __future__ import annotations

from datetime import date, datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from second_brain.config import Settings
from second_brain.models import SourceStatus


def fetch_google_calendar(settings: Settings, target_date: date) -> tuple[dict, SourceStatus]:
    """
    Fetches Google Calendar events for target_date using the service account.
    Returns a summary of events: count, titles, total duration minutes, and
    a categorised breakdown (meetings, focus, personal, etc.).
    """
    if not settings.google_calendar_enabled:
        return {}, SourceStatus("google_calendar", True, "disabled by config", 0)

    if not settings.google_service_account_file.exists():
        return {}, SourceStatus("google_calendar", False, "missing service account file", 0)

    if not settings.google_calendar_id:
        return {}, SourceStatus("google_calendar", False, "GOOGLE_CALENDAR_ID not set", 0)

    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build

        creds = service_account.Credentials.from_service_account_file(
            str(settings.google_service_account_file),
            scopes=["https://www.googleapis.com/auth/calendar.readonly"],
        )
        service = build("calendar", "v3", credentials=creds, cache_discovery=False)
    except Exception as exc:
        return {}, SourceStatus("google_calendar", False, f"auth failed: {exc}", 0)

    try:
        tz = ZoneInfo(settings.timezone)
        day_start = datetime.combine(target_date, datetime.min.time(), tzinfo=tz)
        day_end = day_start + timedelta(days=1)

        result = service.events().list(
            calendarId=settings.google_calendar_id,
            timeMin=day_start.isoformat(),
            timeMax=day_end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
            maxResults=50,
        ).execute()
        items = result.get("items", [])
    except Exception as exc:
        return {}, SourceStatus("google_calendar", False, f"API call failed: {exc}", 0)

    events = []
    total_minutes = 0
    category_minutes: dict[str, int] = {}

    for item in items:
        summary = item.get("summary", "Untitled")
        start_raw = item.get("start", {})
        end_raw = item.get("end", {})

        # Handle all-day events vs timed events
        if "dateTime" in start_raw:
            try:
                start_dt = datetime.fromisoformat(start_raw["dateTime"])
                end_dt = datetime.fromisoformat(end_raw["dateTime"])
                duration_mins = max(0, int((end_dt - start_dt).total_seconds() / 60))
            except Exception:
                duration_mins = 0
            time_str = start_dt.strftime("%H:%M")
        else:
            duration_mins = 0
            time_str = "All-day"

        # Use LLM to categorize the event
        cat = categorize_event_with_llm(
            event_title=summary,
            description=item.get("description", ""),
            settings=settings,
        )

        total_minutes += duration_mins
        category_minutes[cat] = category_minutes.get(cat, 0) + duration_mins

        events.append({
            "title": summary,
            "time": time_str,
            "duration_mins": duration_mins,
            "category": cat,
            "description": item.get("description", ""),
            "location": item.get("location", ""),
        })

    payload = {
        "event_count": len(events),
        "total_scheduled_minutes": total_minutes,
        "events": events,
        "category_minutes": category_minutes,
    }

    return payload, SourceStatus("google_calendar", True, f"Fetched {len(events)} events", len(events))


def categorize_event_with_llm(event_title: str, description: str = "", settings: Settings = None) -> str:
    """
    Use local Ollama to intelligently categorize calendar event.
    Falls back to keyword matching if LLM fails.
    """
    from second_brain.ai.ollama_client import call_ollama

    prompt = f"""Categorize this calendar event into ONE of these categories:
Meetings, Health, Personal, Deep Work, Social, Other

Event Title: {event_title}
Description: {description}

Respond with ONLY the category name, nothing else."""

    try:
        response = call_ollama(
            prompt=prompt,
            model="gemma4:e2b",
            settings=settings,
        )
        category = response.strip().title()
        valid_cats = {"Meetings", "Health", "Personal", "Deep Work", "Social", "Other"}
        return category if category in valid_cats else "Other"
    except Exception:
        # Fallback to keyword matching if LLM fails
        return _categorize_by_keywords(event_title)


def _categorize_by_keywords(title: str) -> str:
    """Fallback: Simple keyword-based categorization."""
    title_lower = title.lower()
    if any(k in title_lower for k in ["meet", "call", "sync", "standup", "interview", "review", "1:1"]):
        return "Meetings"
    elif any(k in title_lower for k in ["gym", "workout", "run", "yoga", "walk", "exercise"]):
        return "Health"
    elif any(k in title_lower for k in ["lunch", "dinner", "breakfast", "coffee", "eat", "food"]):
        return "Personal"
    elif any(k in title_lower for k in ["focus", "deep work", "coding", "dev", "build", "write"]):
        return "Deep Work"
    elif any(k in title_lower for k in ["birthday", "party", "event", "celebrate"]):
        return "Social"
    else:
        return "Other"
