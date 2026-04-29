from __future__ import annotations

from datetime import date, datetime

from second_brain.models import SourceStatus


def _fmt_money(value: float) -> str:
    return f"₹{value:,.2f}"


def _status_icon(ok: bool) -> str:
    return "✅" if ok else "⚠️"


def _status_line(status: SourceStatus) -> str:
    icon = _status_icon(status.ok)
    state = "OK" if status.ok else "DEGRADED"
    return f"| {icon} `{status.name}` | {state} | {status.records} records | {status.message} |"


def _category_table(by_category: dict[str, float]) -> str:
    if not by_category:
        return "_No expense data for today._"
    lines = ["| Category | Amount |", "| :--- | ---: |"]
    for name, amount in sorted(by_category.items(), key=lambda item: item[1], reverse=True):
        lines.append(f"| {name} | {_fmt_money(amount)} |")
    return "\n".join(lines)


def _expense_pie_chart(by_category: dict[str, float]) -> str:
    lines = []
    for name, amount in sorted(by_category.items(), key=lambda item: item[1], reverse=True):
        if amount > 0:
            lines.append(f'    "{name}" : {amount}')
    return "\n".join(lines) if lines else '    "No data" : 1'


def _calendar_section(calendar: dict) -> str:
    events = calendar.get("events", [])
    if not events:
        return "_No events found (Calendar disabled or no events today)._\n"

    lines = ["| Time | Event | Duration | Category |", "| :--- | :--- | ---: | :--- |"]
    for e in events:
        title = e.get("title", "Untitled")
        time = e.get("time", "—")
        dur = f"{e.get('duration_mins', 0)} min" if e.get("duration_mins") else "All-day"
        cat = e.get("category", "Other")
        loc = e.get("location", "")
        loc_str = f" 📍 {loc}" if loc else ""
        lines.append(f"| `{time}` | {title}{loc_str} | {dur} | {cat} |")

    total = calendar.get("total_scheduled_minutes", 0)
    lines.append(f"\n> 🕐 **{total} minutes** of structured time today")
    return "\n".join(lines)


def _calendar_pie_chart(category_minutes: dict[str, int]) -> str:
    lines = []
    for cat, mins in sorted(category_minutes.items(), key=lambda x: x[1], reverse=True):
        if mins > 0:
            lines.append(f'    "{cat}" : {mins}')
    return "\n".join(lines) if lines else '    "No Events" : 1'


def _browser_section(browser: dict) -> str:
    top_domains = browser.get("top_domains", [])
    top_titles = browser.get("top_page_titles", [])
    domain_str = " · ".join(f"`{d}`" for d in top_domains[:6]) or "_none_"
    title_lines = "\n".join(f"- {t}" for t in top_titles[:8]) or "_No page titles captured._"
    return f"""\
| Metric | Count |
| :--- | ---: |
| Total Visits | {browser.get('total_visits', 0)} |
| 🦁 Safari | {browser.get('safari_visits', 0)} |
| 📱 Social | {browser.get('social_visits', 0)} |
| 🎬 YouTube | {browser.get('youtube_visits', 0)} |
| 🔬 Research | {browser.get('research_visits', 0)} |
| 🤖 AI Tools | {browser.get('ai_tool_visits', 0)} |

**Top Sites:** {domain_str}

**Recently Read:**
{title_lines}"""


def _mood_emoji(label: str, score: float) -> str:
    if label == "POSITIVE" and score >= 0.8:
        return "🌟 Very Positive"
    if label == "POSITIVE":
        return "😊 Positive"
    if label == "NEGATIVE" and score <= 0.2:
        return "😔 Very Negative"
    if label == "NEGATIVE":
        return "😐 Slightly Negative"
    return "🙂 Neutral"


def render_daily_markdown(
    *,
    target_date: date,
    run_hash: str,
    source_statuses: list[SourceStatus],
    briefing_text: str,
    briefing_model: str,
    sentiment: dict[str, str | float],
    metrics: dict,
) -> str:
    generated_at = datetime.utcnow().isoformat(timespec="seconds") + "Z"

    expenses = metrics.get("expenses", {})
    browser = metrics.get("browser", {})
    youtube = metrics.get("youtube", {})
    calendar = metrics.get("calendar", {})
    chat_entry = (metrics.get("chat_entry") or "").strip()

    # Remove the staging comment header from chat entry if present
    if chat_entry.startswith("<!-- journal_chat:"):
        chat_entry = "\n".join(chat_entry.splitlines()[1:]).strip()

    day_name = target_date.strftime("%A")
    formatted_date = target_date.strftime("%B %d, %Y")

    # Source health table
    source_health_rows = "\n".join(_status_line(s) for s in source_statuses)
    source_health_block = f"""| Status | Source | Records | Message |
| :---: | :--- | ---: | :--- |
{source_health_rows}"""

    # Calendar
    calendar_table = _calendar_section(calendar)
    calendar_pie = _calendar_pie_chart(calendar.get("category_minutes", {}))

    # Expenses
    expense_table = _category_table(expenses.get("by_category", {}))
    expense_pie = _expense_pie_chart(expenses.get("by_category", {}))
    weekly_pie_spent = expenses.get("total_spent", 0.0)
    weekly_pie_remain = max(expenses.get("remaining_weekly_budget", 0.0), 0.0)

    # Browser
    browser_block = _browser_section(browser)

    # Mood
    mood_display = _mood_emoji(
        str(sentiment.get("label", "NEUTRAL")),
        float(sentiment.get("score", 0.5)),
    )
    mood_score_pct = int(float(sentiment.get("score", 0.5)) * 100)

    # Personal journal section
    personal_section = ""
    if chat_entry:
        personal_section = f"""
## ✍️ Personal Journal Entry

{chat_entry}

---
"""

    return f"""\
---
type: second-brain-pulse
run_date: {target_date.isoformat()}
generated_at: {generated_at}
run_hash: {run_hash}
model: {briefing_model}
tags: [journal, daily-pulse, {target_date.strftime("%Y-%m")}]
---

# 📓 {day_name}, {formatted_date}

> *Generated automatically by Second Brain Pulse • {generated_at}*

---

## 🤖 AI Morning Briefing

{briefing_text}

---
{personal_section}
## 📅 Calendar — Today's Schedule

{calendar_table}

```mermaid
pie title Time by Category (minutes)
{calendar_pie}
```

---

## 💸 Expense Snapshot

| | Amount |
| :--- | ---: |
| **Today's Spend** | {_fmt_money(expenses.get('total_spent', 0.0))} |
| **Weekly Spend** | {_fmt_money(expenses.get('weekly_spent', 0.0))} |
| **Weekly Remaining** | {_fmt_money(expenses.get('remaining_weekly_budget', 0.0))} |

{expense_table}

```mermaid
pie title Spending by Category
{expense_pie}
```

```mermaid
pie title Weekly Budget Usage
    "Spent" : {weekly_pie_spent}
    "Remaining" : {weekly_pie_remain}
```

---

## 🌐 Browser Activity

{browser_block}

```mermaid
pie title Browser Activity Split
    "Research / Deep Work" : {browser.get('research_visits', 0) + browser.get('non_social_visits', 0)}
    "Social" : {browser.get('social_visits', 0)}
    "YouTube" : {browser.get('youtube_visits', 0)}
    "AI Tools" : {browser.get('ai_tool_visits', 0)}
```

---

## 📺 YouTube Channel

| Metric | Value |
| :--- | ---: |
| Subscribers | {youtube.get('subscribers', 0):,} |
| Total Views | {youtube.get('views', 0):,} |
| Videos Published Today | {youtube.get('videos_today', 0)} |

---

## 🎭 Mood Tracker

**Yesterday's Mood:** {mood_display}
**Positivity Score:** {mood_score_pct}%

```mermaid
xychart-beta
    title "Mood Positivity"
    x-axis ["Yesterday"]
    y-axis 0 --> 100
    bar [{mood_score_pct}]
```

---

## 🔧 Source Health

{source_health_block}

---

## 📝 Notes
- This note is auto-generated by **Second Brain Pulse**.
- Sources marked ⚠️ DEGRADED are unavailable but do not block the run.
- Run hash `{run_hash}` — re-run with `--force` to regenerate.
"""
