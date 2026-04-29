# Second Brain Pulse

Local-first daily intelligence pipeline, with Obsidian-first output routing.

## What this project does
- Pulls expenses from Google Sheets.
- Reads Chrome and Brave history (read-only safe copy).
- Pulls YouTube channel and daily publish metrics.
- Runs sentiment analysis on previous note text with DistilBERT.
- Generates a daily briefing using local Ollama (fast 3B default).
- Writes one markdown file per day with Mermaid charts.
- Writes to Obsidian journals if vault is configured, otherwise to repository output.

## Quick start

### Setup (one-time)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in your credentials in `.env` (Google service account, calendar ID, Sheets ID, etc.).

### Start the Journal Chat Server
```bash
bash scripts/start_journal_chat.sh
```

Open **http://localhost:5050** in your browser and type how your day went. The server will:
- Analyze your input with local Ollama
- Generate a polished journal entry
- Trigger the full pipeline to create your daily briefing

### Ollama setup 
```bash
ollama pull gemma4:e2b
ollama pull llama3.1:8b-instruct-q4_K_M
```

The pipeline uses fast mode (3B) by default. For higher quality output, use `--quality` flag when running manually.

## Obsidian integration
1. Install Obsidian and create/open your vault.
2. Set `OBSIDIAN_VAULT_PATH` in `.env`.
3. Set `OBSIDIAN_JOURNALS_SUBDIR` (default `Journals`).
4. Run pipeline. It will write `<vault>/Journals/YYYY-MM-DD.md`.
5. Optional: Keep `REPO_OUTPUT_DIR` as fallback when vault path is missing.

### Obsidian plugin automation (optional)
1. Install community plugin `Shell Commands` in Obsidian.
2. Add command: `/bin/bash /absolute/path/to/project/scripts/run_daily.sh`.
3. Configure trigger on startup or periodic trigger.
4. Daily note gets regenerated with idempotent hash checks.


## Data source notes
- Browser history files are copied before query, so running browsers do not corrupt reads.
- If a source fails, the run still completes and marks that section as degraded.

## Security
- Keep `.env` and service account credentials private.
- Grant Full Disk Access to Terminal if browser/history reads are blocked by macOS permissions.
