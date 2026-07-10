from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from hermes.orchestrator import (  # noqa: E402
    V7ResearchOrchestrator,
    V7TaskKind,
    V7TaskRequest,
)


def main() -> int:
    orchestrator = V7ResearchOrchestrator(project_root=PROJECT_ROOT)
    snapshot = orchestrator.execute_task(
        V7TaskRequest(
            kind=V7TaskKind.BUILD_REPLAY_REPORT,
        )
    ).payload
    payload = {
        "symbols": list(snapshot.symbols),
        "bars_per_symbol": snapshot.bars_per_symbol,
        "start_date": snapshot.start_date,
        "end_date": snapshot.end_date,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
