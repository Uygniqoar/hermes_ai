from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from hermes.orchestrator import (  # noqa: E402
    V7ResearchOrchestrator,
    V7RunMode,
    V7TaskKind,
    V7TaskRequest,
)


def main() -> int:
    orchestrator = V7ResearchOrchestrator(project_root=PROJECT_ROOT)
    payload = orchestrator.execute_task(
        V7TaskRequest(
            kind=V7TaskKind.BUILD_REGRESSION_REPORT,
            mode=V7RunMode.BASELINE,
        )
    ).payload
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
