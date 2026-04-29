from __future__ import annotations

from second_brain.config import Settings


class SentimentAnalyzer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._pipeline = None

    def analyze_today_activity(self, context: dict) -> dict[str, str | float]:
        """
        Analyze sentiment based on TODAY's activity data (calendar, expenses, browser)
        instead of text from previous note.
        """
        if not context:
            return {"label": "NEUTRAL", "score": 0.5}

        # Build activity summary for sentiment analysis
        activity_text = self._build_activity_text(context)
        return self.analyze(activity_text)

    def _build_activity_text(self, context: dict) -> str:
        """Build a text representation of today's activities for sentiment analysis."""
        parts = []

        # Calendar analysis
        calendar = context.get("calendar", {})
        events = calendar.get("events", [])
        if events:
            focused_time = sum(1 for e in events if e.get("category") in ["Deep Work", "Health"])
            meeting_time = sum(1 for e in events if e.get("category") == "Meetings")
            personal_time = sum(1 for e in events if e.get("category") in ["Personal", "Social"])
            parts.append(f"Today I had {len(events)} events: {focused_time} focused sessions, {meeting_time} meetings, {personal_time} personal activities.")

        # Expenses analysis
        expenses = context.get("expenses", {})
        total = expenses.get("total_spent", 0.0)
        budget = expenses.get("daily_budget", 0.0)
        if total > 0:
            if budget > 0 and total > budget:
                parts.append(f"Spent {total:.2f}, which exceeded my daily budget of {budget:.2f}.")
            else:
                parts.append(f"Spent {total:.2f} on {len(expenses.get('by_category', {}))} categories today.")

        # Browser activity analysis
        browser = context.get("browser", {})
        visits = browser.get("total_visits", 0)
        social = browser.get("social_visits", 0)
        research = browser.get("research_visits", 0)
        if visits > 0:
            distraction_ratio = social / visits if visits > 0 else 0
            productivity = research / visits if visits > 0 else 0
            distractions = "high" if distraction_ratio > 0.3 else "moderate" if distraction_ratio > 0.1 else "low"
            parts.append(f"Made {visits} browser visits with {distractions} social media usage and {int(productivity*100)}% research focus.")

        # Chat entry (personal reflection)
        chat = context.get("chat_entry", "")
        if chat:
            parts.append(f"Personal reflection: {chat[:100]}")

        return " ".join(parts)

    def _load_pipeline(self):
        if self._pipeline is not None:
            return self._pipeline
        if not self.settings.sentiment_enabled:
            return None

        try:
            from transformers import pipeline

            self._pipeline = pipeline(
                "sentiment-analysis",
                model=self.settings.sentiment_model,
            )
            return self._pipeline
        except Exception:
            return None

    def analyze(self, text: str) -> dict[str, str | float]:
        cleaned = (text or "").strip()
        if not cleaned:
            return {"label": "NEUTRAL", "score": 0.5}

        model_pipeline = self._load_pipeline()
        if model_pipeline is None:
            return {"label": "NEUTRAL", "score": 0.5}

        try:
            result = model_pipeline(cleaned[:512])[0]
            label = str(result.get("label", "NEUTRAL")).upper()
            score = float(result.get("score", 0.5))
            normalized = score if label == "POSITIVE" else (1.0 - score)
            normalized_label = "POSITIVE" if normalized >= 0.6 else "NEGATIVE" if normalized <= 0.4 else "NEUTRAL"
            return {"label": normalized_label, "score": round(normalized, 3)}
        except Exception:
            return {"label": "NEUTRAL", "score": 0.5}
