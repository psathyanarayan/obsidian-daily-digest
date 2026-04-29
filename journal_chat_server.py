"""
journal_chat_server.py
----------------------
A local Flask server that powers the "How was your day?" interactive journal chat UI.
- Serves the chat UI at http://localhost:5050
- Accepts the user's free-text day summary + optional base64-encoded images
- Calls Ollama to turn raw input into a beautiful, polished journal entry section
- Saves the enriched text to a staging file that the main pipeline picks up
- Triggers a full pipeline run (--force) so the journal is regenerated immediately
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import Flask, jsonify, request, send_from_directory

# ── Resolve project root ───────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent
STAGING_DIR = PROJECT_ROOT / "output" / "chat_staging"
STAGING_DIR.mkdir(parents=True, exist_ok=True)
IMAGES_DIR = PROJECT_ROOT / "output" / "chat_images"
IMAGES_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = Flask(__name__, static_folder=str(STATIC_DIR))


# ── Helpers ────────────────────────────────────────────────────────────────────

def _load_settings():
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
    from second_brain.config import load_settings
    return load_settings(PROJECT_ROOT)


def _call_ollama(prompt: str, settings) -> str:
    import requests as req
    payload = {
        "model": settings.ollama_model_quality,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.35, "top_p": 0.9, "num_predict": 600},
    }
    try:
        resp = req.post(settings.ollama_endpoint, json=payload, timeout=60)
        resp.raise_for_status()
        return str(resp.json().get("response", "")).strip()
    except Exception as exc:
        return f"[AI unavailable: {exc}]"


def _journal_prompt(raw_text: str, date_str: str) -> str:
    return f"""You are a personal reflective journal assistant.
The user wrote a raw, unedited account of their day on {date_str}.
Your task:
1. Fix spelling/grammar naturally — keep their personal voice and emotion.
2. Expand and enrich the narrative with vivid, introspective prose (max 400 words).
3. Add a "🌟 Key Highlight" line summarising the single best moment.
4. Add a "💭 Reflection" — one sentence insight or lesson learned.
5. Add a "🎯 Tomorrow's intention" — one actionable goal for the next day.
6. Do NOT invent facts not mentioned. Keep it personal and honest.
7. Format in clean Markdown.

User's raw entry:
\"\"\"
{raw_text}
\"\"\"

Respond ONLY with the polished journal entry in Markdown, no preamble."""


def _run_pipeline_async():
    """Trigger pipeline regeneration in a background thread."""
    def _run():
        script = PROJECT_ROOT / "scripts" / "run_daily.sh"
        subprocess.run(
            ["bash", str(script), "--force"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
        )
    threading.Thread(target=_run, daemon=True).start()


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory(str(STATIC_DIR), "chat.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    raw_text = (data.get("text") or "").strip()
    images_b64: list[str] = data.get("images", [])  # list of base64 data-URLs

    if not raw_text and not images_b64:
        return jsonify({"error": "No content provided"}), 400

    settings = _load_settings()
    tz = ZoneInfo(settings.timezone)
    today = datetime.now(tz).date()
    date_str = today.isoformat()

    # Save any attached images
    saved_images: list[str] = []
    for i, img_data_url in enumerate(images_b64):
        try:
            header, b64_data = img_data_url.split(",", 1)
            ext = "jpg" if "jpeg" in header else "png"
            img_bytes = base64.b64decode(b64_data)
            img_path = IMAGES_DIR / f"{date_str}_img{i+1}.{ext}"
            img_path.write_bytes(img_bytes)
            saved_images.append(str(img_path))
        except Exception:
            pass

    # Polish with AI
    prompt = _journal_prompt(raw_text, date_str)
    polished = _call_ollama(prompt, settings)

    # Build staging file content
    img_embeds = ""
    if saved_images:
        img_embeds = "\n\n### 📸 Photos from Today\n" + "\n".join(
            f"![[{Path(p).name}]]" for p in saved_images
        )

    staging_content = f"<!-- journal_chat:{date_str} -->\n{polished}{img_embeds}\n"
    staging_file = STAGING_DIR / f"{date_str}.md"
    staging_file.write_text(staging_content, encoding="utf-8")

    # Kick off pipeline regeneration in background
    _run_pipeline_async()

    return jsonify({
        "polished": polished,
        "saved_images": saved_images,
        "date": date_str,
        "status": "Journal entry saved. Regenerating full pulse…",
    })


@app.route("/api/status", methods=["GET"])
def status():
    return jsonify({"status": "ok", "server": "Second Brain Journal Chat"})


if __name__ == "__main__":
    print("🧠 Second Brain Journal Chat running at http://localhost:5050")
    app.run(host="127.0.0.1", port=5050, debug=False)
