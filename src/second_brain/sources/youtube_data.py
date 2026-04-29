from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import requests

from second_brain.config import Settings
from second_brain.models import SourceStatus


YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


def fetch_youtube_stats(settings: Settings, target_date: date) -> tuple[dict, SourceStatus]:
    if not settings.youtube_enabled:
        return {}, SourceStatus("youtube", True, "disabled by config", 0)

    if not settings.youtube_api_key or not settings.youtube_channel_id:
        return {}, SourceStatus("youtube", False, "missing api key or channel id", 0)

    try:
        channels_resp = requests.get(
            f"{YOUTUBE_API_BASE}/channels",
            params={
                "part": "statistics",
                "id": settings.youtube_channel_id,
                "key": settings.youtube_api_key,
            },
            timeout=20,
        )
        channels_resp.raise_for_status()
        channels_json = channels_resp.json()

        stats = channels_json.get("items", [{}])[0].get("statistics", {})
        subscribers = int(stats.get("subscriberCount", 0))
        views = int(stats.get("viewCount", 0))

        start = datetime.combine(target_date, datetime.min.time(), tzinfo=timezone.utc)
        end = start + timedelta(days=1)

        search_resp = requests.get(
            f"{YOUTUBE_API_BASE}/search",
            params={
                "part": "id",
                "channelId": settings.youtube_channel_id,
                "type": "video",
                "publishedAfter": start.isoformat().replace("+00:00", "Z"),
                "publishedBefore": end.isoformat().replace("+00:00", "Z"),
                "maxResults": 25,
                "key": settings.youtube_api_key,
            },
            timeout=20,
        )
        search_resp.raise_for_status()
        search_json = search_resp.json()
        videos_today = len(search_json.get("items", []))

        payload = {
            "subscribers": subscribers,
            "views": views,
            "videos_today": videos_today,
        }
        return payload, SourceStatus("youtube", True, "youtube synced", videos_today)
    except Exception as exc:  # pragma: no cover
        return {}, SourceStatus("youtube", False, f"query failed: {exc}", 0)
