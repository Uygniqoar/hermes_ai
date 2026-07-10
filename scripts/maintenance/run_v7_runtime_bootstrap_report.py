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
            kind=V7TaskKind.BUILD_RUNTIME_BOOTSTRAP_REPORT,
        )
    ).payload
    payload = {
        "replay": {
            "symbols": list(snapshot.replay.symbols),
            "bars_per_symbol": snapshot.replay.bars_per_symbol,
            "start_date": snapshot.replay.start_date,
            "end_date": snapshot.replay.end_date,
        },
        "execution": {
            "cli_command": snapshot.execution.cli_command,
            "dependencies": snapshot.execution.dependencies,
            "configuration": snapshot.execution.configuration,
            "integration_points": list(snapshot.execution.integration_points),
        },
        "monitoring": {
            "entry_command": snapshot.monitoring.entry_command,
            "dependencies": snapshot.monitoring.dependencies,
            "configuration": snapshot.monitoring.configuration,
            "commands": list(snapshot.monitoring.commands),
        },
        "readiness": snapshot.readiness,
        "notes": list(snapshot.notes),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
