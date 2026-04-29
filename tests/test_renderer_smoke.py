from datetime import date

from second_brain.models import SourceStatus
from second_brain.renderer import render_daily_markdown


def test_render_daily_markdown_has_sections():
    text = render_daily_markdown(
        target_date=date(2026, 4, 25),
        run_hash="abc123",
        source_statuses=[SourceStatus("test", True, "ok", 1)],
        briefing_text="Briefing",
        briefing_model="test-model",
        sentiment={"label": "POSITIVE", "score": 0.8},
        metrics={
            "expenses": {"total_spent": 10.0, "weekly_spent": 20.0, "remaining_weekly_budget": 80.0, "by_category": {"Food": 10.0}},
            "browser": {"total_visits": 5, "social_visits": 1, "youtube_visits": 1, "research_visits": 1, "non_social_visits": 4, "top_domains": ["example.com"]},
            "youtube": {"subscribers": 10, "views": 100, "videos_today": 1},
        },
    )

    assert "Morning Briefing" in text
    assert "```mermaid" in text
    assert "run_hash: abc123" in text
