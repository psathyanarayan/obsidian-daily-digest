from __future__ import annotations

import textwrap
import requests

from second_brain.config import Settings


def call_ollama(prompt: str, model: str, settings: Settings) -> str:
    """
    Make a simple synchronous call to Ollama and return the response text.
    Used for lightweight tasks like event categorization and brief generation.
    """
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.3,
            "top_p": 0.9,
            "num_predict": 200,
        },
    }

    try:
        response = requests.post(
            settings.ollama_endpoint,
            json=payload,
            timeout=settings.ollama_timeout_seconds,
        )
        response.raise_for_status()
        body = response.json()
        return str(body.get("response", "")).strip()
    except Exception as e:
        raise RuntimeError(f"Ollama call failed: {e}")


def _fallback_briefing(context: dict) -> str:
    expenses = context.get("expenses", {})
    browser = context.get("browser", {})
    youtube = context.get("youtube", {})
    calendar = context.get("calendar", {})
    sentiment = context.get("sentiment", {})
    chat = context.get("chat_entry", "")

    lines = [
        f"📅 {calendar.get('event_count', 0)} calendar events scheduled today.",
        f"💸 Spent {expenses.get('total_spent', 0.0):.2f} today across {len(expenses.get('by_category', {}))} categories.",
        f"🌐 {browser.get('total_visits', 0)} browser visits — {browser.get('social_visits', 0)} social, {browser.get('research_visits', 0)} research.",
        f"🤖 {browser.get('ai_tool_visits', 0)} AI tool sessions.",
        f"📺 YouTube: {youtube.get('videos_today', 0)} videos published.",
        f"🎭 Today's mood (based on activity): {sentiment.get('label', 'NEUTRAL')} ({sentiment.get('score', 0.5):.0%}).",
    ]
    if chat:
        lines.append("✍️ Personal journal entry recorded.")

    return "\n".join(lines)


def _build_prompt(context: dict) -> str:
    expenses = context.get("expenses", {})
    browser = context.get("browser", {})
    calendar = context.get("calendar", {})
    youtube = context.get("youtube", {})
    sentiment = context.get("sentiment", {})
    chat_entry = context.get("chat_entry", "")
    date_str = context.get("date", "today")

    events = calendar.get("events", [])
    event_lines = "\n".join(
        f"  - {e.get('time','?')} | {e.get('title','Untitled')} ({e.get('duration_mins',0)}min) [{e.get('category','Other')}]"
        for e in events[:10]
    ) if events else "  (no events found)"

    by_cat = expenses.get("by_category", {})
    expense_lines = "\n".join(f"  - {cat}: {amt:.2f}" for cat, amt in by_cat.items()) or "  (no expenses)"

    top_domains = ", ".join(browser.get("top_domains", [])[:6]) or "none"
    top_titles = browser.get("top_page_titles", [])[:5]
    title_lines = "\n".join(f"  - {t}" for t in top_titles) or "  (none)"

    personal_section = ""
    if chat_entry:
        personal_section = (
            "Personal Journal Entry (user's own words, already AI-polished):\n" + chat_entry[:1200] + "\n"
        )

    calendar_by_cat = calendar.get("category_minutes", {})
    total_cal_mins = sum(calendar_by_cat.values()) if calendar_by_cat else 0

    browser_visits = browser.get("total_visits", 0)
    social_pct = int((browser.get("social_visits", 0) / browser_visits * 100)) if browser_visits > 0 else 0
    research_pct = int((browser.get("research_visits", 0) / browser_visits * 100)) if browser_visits > 0 else 0
    work_pct = int((browser.get("ai_tool_visits", 0) / browser_visits * 100)) if browser_visits > 0 else 0

    category_breakdown = ""
    if calendar_by_cat:
        category_breakdown = "Calendar time breakdown: " + ", ".join(
            f"{cat} ({mins}min)" for cat, mins in sorted(calendar_by_cat.items(), key=lambda x: x[1], reverse=True)
        )

    return textwrap.dedent(f"""
        You are a wise, warm, and insightful personal journal AI. Your job is to create
        a beautiful, meaningful "Daily Briefing" narrative for {date_str} — like a thoughtful
        therapist and life coach combined.

        Use ONLY the data below. Do NOT invent events. Keep tone personal, warm, and motivating.
        Output must be in clean Markdown, ~250-300 words, structured as:

        **🌟 Day at a Glance** — 2-sentence vivid summary of the day's character.
        **💡 Key Insight** — One deep observation about patterns, habits, or progress.
        **⚡ Energy & Focus** — How was focus today? Based on browser & calendar data.
        **💰 Resources & Spending** — Comment on spending patterns in context of goals.
        **🎯 Tomorrow's Intention** — One concrete, specific action for tomorrow.

        ---
        DATE: {date_str}

        CALENDAR: {len(events)} events | Total scheduled minutes: {total_cal_mins}
        {category_breakdown}

        Event details:
{event_lines}

        EXPENSES (today):
        Total spent: {expenses.get('total_spent', 0.0):.2f}
        Daily budget: {expenses.get('daily_budget', 0.0):.2f}
        Weekly total: {expenses.get('weekly_spent', 0.0):.2f}
        By category:
{expense_lines}

        BROWSER ACTIVITY:
        Total visits: {browser_visits}
        Breakdown: {social_pct}% social, {research_pct}% research, {work_pct}% AI tools
        Top sites: {top_domains}
        Recently visited:
{title_lines}

        YOUTUBE: {youtube.get('subscribers', 0)} subscribers, {youtube.get('views', 0)} views, {youtube.get('videos_today', 0)} videos today

        TODAY'S MOOD & ENERGY: {sentiment.get('label', 'NEUTRAL')} ({sentiment.get('score', 0.5):.0%} positivity based on today's activities)
{personal_section}
        ---
        Write the briefing now:
    """).strip()


def generate_briefing(
    context: dict,
    settings: Settings,
    quality_mode: bool = False,
) -> dict[str, str]:
    model = settings.ollama_model_quality if quality_mode else settings.ollama_model_fast

    payload = {
        "model": model,
        "prompt": _build_prompt(context),
        "stream": False,
        "options": {
            "temperature": 0.30,
            "top_p": 0.92,
            "repeat_penalty": 1.1,
            "num_predict": 380,
            "seed": 42,
        },
    }

    try:
        response = requests.post(
            settings.ollama_endpoint,
            json=payload,
            timeout=settings.ollama_timeout_seconds,
        )
        response.raise_for_status()
        body = response.json()
        text = str(body.get("response", "")).strip()
        if not text:
            raise ValueError("empty response")
        return {"text": text, "model": model}
    except Exception:
        return {"text": _fallback_briefing(context), "model": f"fallback:{model}"}
