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


def _serialize_items(items) -> list[dict[str, object]]:
    return [
        {
            "key": item.key,
            "env_name": item.env_name,
            "required": item.required,
            "configured": item.configured,
            "default_value": item.default_value,
        }
        for item in items
    ]


def main() -> int:
    orchestrator = V7ResearchOrchestrator(project_root=PROJECT_ROOT)
    snapshot = orchestrator.execute_task(
        V7TaskRequest(
            kind=V7TaskKind.BUILD_RUNTIME_CONFIG_REPORT,
        )
    ).payload
    payload = {
        "execution": {
            "command": snapshot.execution.command,
            "env_items": _serialize_items(snapshot.execution.env_items),
            "cli_defaults": snapshot.execution.cli_defaults,
            "notes": list(snapshot.execution.notes),
        },
        "monitoring": {
            "entry_command": snapshot.monitoring.entry_command,
            "env_items": _serialize_items(snapshot.monitoring.env_items),
            "runtime_defaults": snapshot.monitoring.runtime_defaults,
            "notes": list(snapshot.monitoring.notes),
        },
        "readiness": snapshot.readiness,
        "notes": list(snapshot.notes),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
