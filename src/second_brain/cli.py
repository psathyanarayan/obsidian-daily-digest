from __future__ import annotations

import argparse
from pathlib import Path

from second_brain.config import load_settings
from second_brain.pipeline import run_pipeline
from second_brain.utils import parse_target_date


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate Second Brain Pulse daily note")
    parser.add_argument("--date", help="Target date (YYYY-MM-DD). Defaults to today in configured timezone")
    parser.add_argument("--force", action="store_true", help="Force overwrite even when hash is unchanged")
    parser.add_argument("--quality", action="store_true", help="Use quality model instead of fast model")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[2]
    settings = load_settings(project_root)
    target_date = parse_target_date(args.date, settings.timezone)

    result = run_pipeline(
        settings=settings,
        target_date=target_date,
        force=args.force,
        quality_mode=args.quality,
    )

    status = "written" if result.written else "unchanged"
    print(f"Second Brain Pulse: {status}")
    print(f"Output: {result.output_file}")
    print(f"Run hash: {result.run_hash}")
    if result.degraded_sources:
        print("Degraded sources: " + ", ".join(result.degraded_sources))


if __name__ == "__main__":
    main()
