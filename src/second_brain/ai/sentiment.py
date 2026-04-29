from __future__ import annotations

from second_brain.config import Settings


class SentimentAnalyzer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._pipeline = None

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
