"""Orchestrator-layer exports."""

__all__ = [
    "V7ArtifactSnapshot",
    "V7ArtifactAuditSnapshot",
    "V7ComparisonSnapshot",
    "V7ExecutionSnapshot",
    "V7ExecutionConfigSnapshot",
    "V7MonitoringSnapshot",
    "V7MonitoringConfigSnapshot",
    "V7OperatorCheckSnapshot",
    "V7RuntimeConfigItem",
    "V7RuntimeConfigSnapshot",
    "V7RuntimeBootPlanSnapshot",
    "V7RuntimeBootStep",
    "V7ReplaySnapshot",
    "V7ResearchOrchestrator",
    "V7RuntimeBootstrapSnapshot",
    "V7RunMode",
    "V7RunRequest",
    "V7RuntimeResources",
    "V7TaskKind",
    "V7TaskRequest",
    "V7TaskResult",
]


def __getattr__(name: str):
    if name in __all__:
        from hermes.orchestrator import v7_runtime

        return getattr(v7_runtime, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
