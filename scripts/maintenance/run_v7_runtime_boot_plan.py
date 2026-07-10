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
            kind=V7TaskKind.BUILD_RUNTIME_BOOT_PLAN,
        )
    ).payload
    payload = {
        "readiness": snapshot.readiness,
        "execution_dry_run": {
            "name": snapshot.execution_dry_run.name,
            "command": snapshot.execution_dry_run.command,
            "ready": snapshot.execution_dry_run.ready,
            "blockers": list(snapshot.execution_dry_run.blockers),
            "notes": list(snapshot.execution_dry_run.notes),
        },
        "execution_live_boot": {
            "name": snapshot.execution_live_boot.name,
            "command": snapshot.execution_live_boot.command,
            "ready": snapshot.execution_live_boot.ready,
            "blockers": list(snapshot.execution_live_boot.blockers),
            "notes": list(snapshot.execution_live_boot.notes),
        },
        "monitoring_boot": {
            "name": snapshot.monitoring_boot.name,
            "command": snapshot.monitoring_boot.command,
            "ready": snapshot.monitoring_boot.ready,
            "blockers": list(snapshot.monitoring_boot.blockers),
            "notes": list(snapshot.monitoring_boot.notes),
        },
        "notes": list(snapshot.notes),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
