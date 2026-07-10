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
            kind=V7TaskKind.RUN_MONITORING_PREFLIGHT_CHECK,
        )
    ).payload
    payload = {
        "name": snapshot.name,
        "command": snapshot.command,
        "attempted": snapshot.attempted,
        "succeeded": snapshot.succeeded,
        "exit_code": snapshot.exit_code,
        "blockers": list(snapshot.blockers),
        "output_excerpt": snapshot.output_excerpt,
        "notes": list(snapshot.notes),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=True))
    return 0 if snapshot.succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
