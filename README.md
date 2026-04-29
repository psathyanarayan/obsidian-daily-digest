# Second Brain Pulse

Local-first daily intelligence pipeline for macOS M1 (8GB friendly), with Obsidian-first output routing.

## What this project does
- Pulls expenses from Google Sheets.
- Reads Chrome and Brave history (read-only safe copy).
- Pulls YouTube channel and daily publish metrics.
- Runs sentiment analysis on previous note text with DistilBERT.
- Generates a daily briefing using local Ollama (fast 3B default).
- Writes one markdown file per day with Mermaid charts.
- Writes to Obsidian journals if vault is configured, otherwise to repository output.

## Quick start
1. Create a virtual environment.
2. Install dependencies.
3. Copy `.env.example` to `.env` and fill credentials.
4. Run the CLI.

### Commands
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m second_brain.cli --date 2026-04-25
```

### Ollama (M1 8GB optimized)
```bash
ollama pull qwen2.5:3b-instruct
ollama pull llama3.1:8b-instruct-q4_K_M
```

Use fast mode by default (3B). Use quality mode only when needed:
```bash
python -m second_brain.cli --quality
```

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

## LaunchAgent scheduler
Use the installer script:
```bash
bash scripts/install_launch_agent.sh
```

This installs `com.secondbrain.pulse` in `~/Library/LaunchAgents`.
Use a custom interval in seconds if needed:
```bash
bash scripts/install_launch_agent.sh 1800
```

## Data source notes
- Browser history files are copied before query, so running browsers do not corrupt reads.
- If a source fails, the run still completes and marks that section as degraded.

## Security
- Keep `.env` and service account credentials private.
- Grant Full Disk Access to Terminal if browser/history reads are blocked by macOS permissions.
