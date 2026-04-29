from dataclasses import dataclass
from pathlib import Path


@dataclass
class SourceStatus:
    name: str
    ok: bool
    message: str
    records: int = 0


@dataclass
class RunResult:
    output_file: Path
    written: bool
    run_hash: str
    degraded_sources: list[str]
