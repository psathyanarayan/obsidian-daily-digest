#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# start_journal_chat.sh — Starts the local Second Brain Journal Chat server
# Open http://localhost:5050 after running this script
# ──────────────────────────────────────────────────────────────────────────────
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_DIR"

if [[ -f ".venv/bin/activate" ]]; then
  source ".venv/bin/activate"
fi

export PYTHONPATH="$PROJECT_DIR/src:${PYTHONPATH:-}"

echo ""
echo "  🧠 Second Brain Journal Chat"
echo "  ────────────────────────────"
echo "  Open: http://localhost:5050"
echo "  Press Ctrl+C to stop"
echo ""

# Open in browser after 1s delay
(sleep 1 && open "http://localhost:5050") &

python "$PROJECT_DIR/journal_chat_server.py"
