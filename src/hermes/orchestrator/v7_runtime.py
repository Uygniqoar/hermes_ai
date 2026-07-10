"""First-pass V7 orchestration skeleton for research runtime assembly."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from importlib.util import find_spec
import os
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from hermes.backtest.audit import build_audit_summary
from hermes.backtest.v7_baseline import EXPECTED_V7_FILLED, run_v7_baseline_comparison
from hermes.backtest.v7_strict import (
    EXPECTED_V7_STRICT,
    EXPECTED_V7_STRICT_V2,
    StrictExportSummary,
    StrictV2ExportSummary,
    run_v7_strict_comparison,
    run_v7_strict_v2_comparison,
    write_v7_strict_outputs,
    write_v7_strict_v2_outputs,
)
from hermes.core.exceptions import ConfigurationError
from hermes.data import (
    ReplaySource,
    V7ArtifactReader,
    build_v7_four_coin_replay_source,
    load_v7_filled_baseline,
    load_v7_filled_equity_curve,
    load_v7_strict_baseline,
    load_v7_strict_equity_curve,
    load_v7_strict_v2_account_audit,
    load_v7_strict_v2_baseline,
    load_v7_strict_v2_equity_curve,
)


class V7RunMode(str, Enum):
    """Current research modes that the orchestrator can route."""

    BASELINE = "v7_baseline_compat"
    STRICT = "strict_strategy"
    STRICT_V2 = "strict_strategy_v2"


class V7TaskKind(str, Enum):
    """Third-pass application task kinds for the V7 research chain."""

    LOAD_DATASET = "load_dataset"
    LOAD_ARTIFACTS = "load_artifacts"
    COMPARE = "compare"
    BUILD_REPLAY_REPORT = "build_replay_report"
    BUILD_ARTIFACT_AUDIT_REPORT = "build_artifact_audit_report"
    BUILD_EXECUTION_REPORT = "build_execution_report"
    BUILD_MONITORING_REPORT = "build_monitoring_report"
    BUILD_RUNTIME_CONFIG_REPORT = "build_runtime_config_report"
    BUILD_RUNTIME_BOOT_PLAN = "build_runtime_boot_plan"
    BUILD_RUNTIME_BOOTSTRAP_REPORT = "build_runtime_bootstrap_report"
    RUN_EXECUTION_DRY_RUN_CHECK = "run_execution_dry_run_check"
    RUN_MONITORING_PREFLIGHT_CHECK = "run_monitoring_preflight_check"
    BUILD_REGRESSION_REPORT = "build_regression_report"
    EXPORT = "export"
    BUILD_EXPORT_REPORT = "build_export_report"


@dataclass(frozen=True)
class V7RunRequest:
    """First-pass runtime request for compare/export orchestration."""

    mode: V7RunMode
    project_root: Path | None = None
    initial_equity: float = 10_000.0
    output_dir: Path | None = None


@dataclass(frozen=True)
class V7TaskRequest:
    """Third-pass generic task request for the V7 research orchestrator."""

    kind: V7TaskKind
    mode: V7RunMode | None = None
    project_root: Path | None = None
    initial_equity: float = 10_000.0
    output_dir: Path | None = None

    def require_mode(self) -> V7RunMode:
        if self.mode is None:
            raise ConfigurationError(f"V7 task {self.kind.value} requires an explicit run mode")
        return self.mode

    def as_run_request(self) -> V7RunRequest:
        return V7RunRequest(
            mode=self.require_mode(),
            project_root=self.project_root,
            initial_equity=self.initial_equity,
            output_dir=self.output_dir,
        )


@dataclass(frozen=True)
class V7RuntimeResources:
    """Shared runtime resources that later replay/audit paths can reuse."""

    replay_source: ReplaySource
    artifact_reader: V7ArtifactReader


@dataclass(frozen=True)
class V7ArtifactSnapshot:
    """Loaded result artifacts for one result chain."""

    mode: V7RunMode
    baseline: dict[str, dict[str, Any]]
    equity_curve: list[dict[str, Any]]
    account_audit: list[dict[str, Any]] | None = None


@dataclass(frozen=True)
class V7ComparisonSnapshot:
    """Normalized compare result for the current result chain."""

    mode: V7RunMode
    comparisons: dict[str, Any]
    equity_curve_rows: int
    last_equity: float | None = None
    last_master_equity: float | None = None
    last_active_trading_equity: float | None = None


@dataclass(frozen=True)
class V7ReplaySnapshot:
    """Normalized replay-facing summary for the current historical dataset."""

    symbols: tuple[str, ...]
    bars_per_symbol: dict[str, int]
    start_date: str | None
    end_date: str | None


@dataclass(frozen=True)
class V7ArtifactAuditSnapshot:
    """Normalized audit-facing summary for artifact-backed audit outputs."""

    mode: V7RunMode
    rows: list[dict[str, Any]]
    audit_summary: Any


@dataclass(frozen=True)
class V7ExecutionSnapshot:
    """Execution-layer wiring summary exposed through the orchestrator task model."""

    cli_command: str
    module_files: dict[str, str]
    dependencies: dict[str, bool]
    configuration: dict[str, bool]
    integration_points: tuple[str, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class V7MonitoringSnapshot:
    """Monitoring-layer wiring summary exposed through the orchestrator task model."""

    entry_command: str
    module_files: dict[str, str]
    dependencies: dict[str, bool]
    configuration: dict[str, bool]
    commands: tuple[str, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class V7RuntimeBootstrapSnapshot:
    """Aggregated runtime bootstrap readiness across data/execution/monitoring."""

    replay: V7ReplaySnapshot
    execution: V7ExecutionSnapshot
    monitoring: V7MonitoringSnapshot
    readiness: dict[str, bool]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class V7RuntimeConfigItem:
    """Normalized configuration item used by execution/monitoring runtime config views."""

    key: str
    env_name: str
    required: bool
    configured: bool
    default_value: str | None = None


@dataclass(frozen=True)
class V7ExecutionConfigSnapshot:
    """Execution-side configuration view consolidated for operator inspection."""

    command: str
    env_items: tuple[V7RuntimeConfigItem, ...]
    cli_defaults: dict[str, str]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class V7MonitoringConfigSnapshot:
    """Monitoring-side configuration view consolidated for operator inspection."""

    entry_command: str
    env_items: tuple[V7RuntimeConfigItem, ...]
    runtime_defaults: dict[str, str]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class V7RuntimeConfigSnapshot:
    """Unified runtime configuration report spanning execution and monitoring."""

    execution: V7ExecutionConfigSnapshot
    monitoring: V7MonitoringConfigSnapshot
    readiness: dict[str, bool]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class V7RuntimeBootStep:
    """Actionable boot step distilled from the current runtime snapshots."""

    name: str
    command: str
    ready: bool
    blockers: tuple[str, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class V7OperatorCheckSnapshot:
    """Result of executing a safe operator-facing runtime entry check."""

    name: str
    command: str
    attempted: bool
    succeeded: bool
    exit_code: int | None
    blockers: tuple[str, ...]
    output_excerpt: str | None
    notes: tuple[str, ...]


@dataclass(frozen=True)
class V7RuntimeBootPlanSnapshot:
    """Operator-facing boot plan built from execution/monitoring/bootstrap state."""

    readiness: dict[str, bool]
    execution_dry_run: V7RuntimeBootStep
    execution_live_boot: V7RuntimeBootStep
    monitoring_boot: V7RuntimeBootStep
    notes: tuple[str, ...]


@dataclass(frozen=True)
class V7TaskResult:
    """Third-pass generic task result for the V7 research orchestrator."""

    kind: V7TaskKind
    mode: V7RunMode | None
    payload: Any


class V7ResearchOrchestrator:
    """First-pass application-layer orchestrator for the current V7 research chain."""

    def __init__(self, project_root: Path | None = None) -> None:
        self.project_root = project_root

    def build_runtime_resources(self, project_root: Path | None = None) -> V7RuntimeResources:
        root = self._resolve_project_root(project_root)
        return V7RuntimeResources(
            replay_source=build_v7_four_coin_replay_source(root),
            artifact_reader=V7ArtifactReader(root),
        )

    def load_dataset(self, project_root: Path | None = None) -> dict[str, dict[str, list[float] | list[str]]]:
        return self.build_runtime_resources(project_root).replay_source.load()

    def execute_task(self, task: V7TaskRequest) -> V7TaskResult:
        if task.kind is V7TaskKind.LOAD_DATASET:
            return V7TaskResult(
                kind=task.kind,
                mode=None,
                payload=self.load_dataset(task.project_root),
            )
        if task.kind is V7TaskKind.LOAD_ARTIFACTS:
            mode = task.require_mode()
            return V7TaskResult(
                kind=task.kind,
                mode=mode,
                payload=self.load_artifacts(mode, project_root=task.project_root),
            )
        if task.kind is V7TaskKind.COMPARE:
            request = task.as_run_request()
            return V7TaskResult(
                kind=task.kind,
                mode=request.mode,
                payload=self.compare(request),
            )
        if task.kind is V7TaskKind.BUILD_REPLAY_REPORT:
            return V7TaskResult(
                kind=task.kind,
                mode=None,
                payload=self.build_replay_report(task.project_root),
            )
        if task.kind is V7TaskKind.BUILD_ARTIFACT_AUDIT_REPORT:
            mode = task.require_mode()
            return V7TaskResult(
                kind=task.kind,
                mode=mode,
                payload=self.build_artifact_audit_report(mode, project_root=task.project_root),
            )
        if task.kind is V7TaskKind.BUILD_EXECUTION_REPORT:
            return V7TaskResult(
                kind=task.kind,
                mode=None,
                payload=self.build_execution_report(task.project_root),
            )
        if task.kind is V7TaskKind.BUILD_MONITORING_REPORT:
            return V7TaskResult(
                kind=task.kind,
                mode=None,
                payload=self.build_monitoring_report(task.project_root),
            )
        if task.kind is V7TaskKind.BUILD_RUNTIME_CONFIG_REPORT:
            return V7TaskResult(
                kind=task.kind,
                mode=None,
                payload=self.build_runtime_config_report(task.project_root),
            )
        if task.kind is V7TaskKind.BUILD_RUNTIME_BOOT_PLAN:
            return V7TaskResult(
                kind=task.kind,
                mode=None,
                payload=self.build_runtime_boot_plan(task.project_root),
            )
        if task.kind is V7TaskKind.BUILD_RUNTIME_BOOTSTRAP_REPORT:
            return V7TaskResult(
                kind=task.kind,
                mode=None,
                payload=self.build_runtime_bootstrap_report(task.project_root),
            )
        if task.kind is V7TaskKind.RUN_EXECUTION_DRY_RUN_CHECK:
            return V7TaskResult(
                kind=task.kind,
                mode=None,
                payload=self.run_execution_dry_run_check(task.project_root),
            )
        if task.kind is V7TaskKind.RUN_MONITORING_PREFLIGHT_CHECK:
            return V7TaskResult(
                kind=task.kind,
                mode=None,
                payload=self.run_monitoring_preflight_check(task.project_root),
            )
        if task.kind is V7TaskKind.BUILD_REGRESSION_REPORT:
            request = task.as_run_request()
            return V7TaskResult(
                kind=task.kind,
                mode=request.mode,
                payload=self.build_regression_report(request),
            )
        if task.kind is V7TaskKind.EXPORT:
            request = task.as_run_request()
            return V7TaskResult(
                kind=task.kind,
                mode=request.mode,
                payload=self.export(request),
            )
        request = task.as_run_request()
        return V7TaskResult(
            kind=task.kind,
            mode=request.mode,
            payload=self.build_export_report(request),
        )

    def load_artifacts(
        self,
        mode: V7RunMode,
        *,
        project_root: Path | None = None,
    ) -> V7ArtifactSnapshot:
        root = self._resolve_project_root(project_root)
        if mode is V7RunMode.BASELINE:
            return V7ArtifactSnapshot(
                mode=mode,
                baseline=load_v7_filled_baseline(root),
                equity_curve=load_v7_filled_equity_curve(root),
            )
        if mode is V7RunMode.STRICT:
            return V7ArtifactSnapshot(
                mode=mode,
                baseline=load_v7_strict_baseline(root),
                equity_curve=load_v7_strict_equity_curve(root),
            )
        return V7ArtifactSnapshot(
            mode=mode,
            baseline=load_v7_strict_v2_baseline(root),
            equity_curve=load_v7_strict_v2_equity_curve(root),
            account_audit=load_v7_strict_v2_account_audit(root),
        )

    def build_replay_report(self, project_root: Path | None = None) -> V7ReplaySnapshot:
        dataset = self.load_dataset(project_root)
        symbols = tuple(dataset.keys())
        bars_per_symbol = {symbol: len(series["dates"]) for symbol, series in dataset.items()}
        first_symbol = symbols[0] if symbols else None
        start_date = dataset[first_symbol]["dates"][0] if first_symbol and dataset[first_symbol]["dates"] else None
        end_date = dataset[first_symbol]["dates"][-1] if first_symbol and dataset[first_symbol]["dates"] else None
        return V7ReplaySnapshot(
            symbols=symbols,
            bars_per_symbol=bars_per_symbol,
            start_date=start_date,
            end_date=end_date,
        )

    def build_artifact_audit_report(
        self,
        mode: V7RunMode,
        *,
        project_root: Path | None = None,
    ) -> V7ArtifactAuditSnapshot:
        if mode is not V7RunMode.STRICT_V2:
            raise ConfigurationError(
                "V7ResearchOrchestrator.build_artifact_audit_report currently supports STRICT_V2 only"
            )
        artifacts = self.load_artifacts(mode, project_root=project_root)
        rows = artifacts.account_audit or []
        summary = build_audit_summary(
            {
                "mode": mode.value,
                "rows": len(rows),
                "last_event": rows[-1]["event"] if rows else "",
                "last_extracted_profit_total": float(rows[-1]["extracted_profit_total"]) if rows else 0.0,
            }
        )
        return V7ArtifactAuditSnapshot(
            mode=mode,
            rows=rows,
            audit_summary=summary,
        )

    def build_execution_report(self, project_root: Path | None = None) -> V7ExecutionSnapshot:
        root = self._workspace_root(project_root)
        execution_config = self.build_runtime_config_report(project_root).execution
        return V7ExecutionSnapshot(
            cli_command="hermes trade-live --dry",
            module_files={
                "bridge": str(root / "src" / "hermes" / "execution" / "exec_bridge.py"),
                "reconciler": str(root / "src" / "hermes" / "execution" / "exec_reconciler.py"),
                "oneshot_strategy": str(root / "src" / "hermes" / "execution" / "oneshot_strategy.py"),
            },
            dependencies={
                "nautilus_trader": self._dependency_available("nautilus_trader"),
            },
            configuration={
                item.key: item.configured
                for item in execution_config.env_items
                if item.required
            },
            integration_points=(
                "risk_guard_bridge",
                "startup_reconcile",
                "oneshot_submit",
            ),
            notes=(
                "Execution wiring is orchestrator-visible but does not start live trading yet.",
                "Use the reported CLI command for dry-run validation before any real NT boot.",
            ),
        )

    def build_monitoring_report(self, project_root: Path | None = None) -> V7MonitoringSnapshot:
        root = self._workspace_root(project_root)
        monitoring_config = self.build_runtime_config_report(project_root).monitoring
        return V7MonitoringSnapshot(
            entry_command="python -m hermes.monitoring",
            module_files={
                "main": str(root / "src" / "hermes" / "monitoring" / "__main__.py"),
                "config": str(root / "src" / "hermes" / "monitoring" / "config.py"),
                "reader": str(root / "src" / "hermes" / "monitoring" / "rest_reader.py"),
                "alerter": str(root / "src" / "hermes" / "monitoring" / "alerter.py"),
            },
            dependencies={
                "telegram": self._dependency_available("telegram"),
                "pydantic_settings": self._dependency_available("pydantic_settings"),
            },
            configuration={
                item.key: item.configured
                for item in monitoring_config.env_items
                if item.required
            },
            commands=("status", "price", "ping"),
            notes=(
                "Monitoring wiring currently exposes the read-only Binance REST monitor path.",
                "Telegram bot startup remains an explicit operator action outside orchestrator execution.",
            ),
        )

    def build_runtime_config_report(
        self,
        project_root: Path | None = None,
    ) -> V7RuntimeConfigSnapshot:
        execution = V7ExecutionConfigSnapshot(
            command="hermes trade-live --dry",
            env_items=self._build_config_items(
                (
                    ("binance_testnet_api_key", "BINANCE_TESTNET_API_KEY", True, None),
                    ("binance_testnet_api_secret", "BINANCE_TESTNET_API_SECRET", True, None),
                    ("skip_inject", "HERMES_SKIP_INJECT", False, "0"),
                ),
                project_root,
            ),
            cli_defaults={
                "symbol": "ETHUSDT",
                "side": "BUY",
                "dry": "false",
            },
            notes=(
                "Execution config currently mixes required env credentials with CLI-supplied order parameters.",
                "Live boot still requires explicit --price and --qty values at launch time.",
            ),
        )
        monitoring = V7MonitoringConfigSnapshot(
            entry_command="python -m hermes.monitoring",
            env_items=self._build_config_items(
                (
                    ("telegram_bot_token", "HERMES_TELEGRAM_BOT_TOKEN", True, None),
                    ("telegram_chat_id", "HERMES_TELEGRAM_CHAT_ID", True, None),
                    ("poll_interval_s", "HERMES_TELEGRAM_POLL_INTERVAL_S", False, "30"),
                    ("clock_drift_warn_ms", "HERMES_TELEGRAM_CLOCK_DRIFT_WARN_MS", False, "1000"),
                    ("price_move_warn_pct", "HERMES_TELEGRAM_PRICE_MOVE_WARN_PCT", False, "5.0"),
                    ("symbol", "HERMES_TELEGRAM_SYMBOL", False, "SOLUSDT"),
                ),
                project_root,
            ),
            runtime_defaults={
                "poll_interval_s": "30",
                "clock_drift_warn_ms": "1000",
                "price_move_warn_pct": "5.0",
                "symbol": "SOLUSDT",
            },
            notes=(
                "Monitoring config is env-backed through TelegramConfig and has operator-safe defaults.",
                "Only bot token and chat id are mandatory for the read-only Telegram bot path.",
            ),
        )
        readiness = {
            "execution_config_ready": all(item.configured for item in execution.env_items if item.required),
            "monitoring_config_ready": all(item.configured for item in monitoring.env_items if item.required),
        }
        readiness["runtime_config_ready"] = all(readiness.values())
        return V7RuntimeConfigSnapshot(
            execution=execution,
            monitoring=monitoring,
            readiness=readiness,
            notes=(
                "This report consolidates runtime configuration sources before process startup.",
                "Use it together with runtime boot plan to separate missing config from missing dependencies.",
            ),
        )

    def build_runtime_bootstrap_report(
        self,
        project_root: Path | None = None,
    ) -> V7RuntimeBootstrapSnapshot:
        replay = self.build_replay_report(project_root)
        execution = self.build_execution_report(project_root)
        monitoring = self.build_monitoring_report(project_root)

        readiness = {
            "dataset_ready": bool(replay.symbols),
            "execution_ready": execution.dependencies.get("nautilus_trader", False)
            and all(execution.configuration.values()),
            "monitoring_ready": monitoring.dependencies.get("telegram", False)
            and monitoring.dependencies.get("pydantic_settings", False)
            and all(monitoring.configuration.values()),
        }
        readiness["bootstrap_ready"] = all(readiness.values())

        return V7RuntimeBootstrapSnapshot(
            replay=replay,
            execution=execution,
            monitoring=monitoring,
            readiness=readiness,
            notes=(
                "This bootstrap snapshot is a preflight summary only; it does not start live services.",
                "Use bootstrap_ready to decide whether the workspace is ready for dry-run or operator-led boot steps.",
                "Readiness checks local dependencies and required environment variables only; it does not validate network reachability.",
            ),
        )

    def build_runtime_boot_plan(
        self,
        project_root: Path | None = None,
    ) -> V7RuntimeBootPlanSnapshot:
        bootstrap = self.build_runtime_bootstrap_report(project_root)

        execution_dependency_blockers = self._missing_dependency_blockers(bootstrap.execution.dependencies)
        execution_config_blockers = self._missing_configuration_blockers(
            bootstrap.execution.configuration,
            {
                "binance_testnet_api_key": "BINANCE_TESTNET_API_KEY",
                "binance_testnet_api_secret": "BINANCE_TESTNET_API_SECRET",
            },
        )
        monitoring_dependency_blockers = self._missing_dependency_blockers(bootstrap.monitoring.dependencies)
        monitoring_config_blockers = self._missing_configuration_blockers(
            bootstrap.monitoring.configuration,
            {
                "telegram_bot_token": "HERMES_TELEGRAM_BOT_TOKEN",
                "telegram_chat_id": "HERMES_TELEGRAM_CHAT_ID",
            },
        )

        execution_dry_run = V7RuntimeBootStep(
            name="execution_dry_run",
            command=bootstrap.execution.cli_command,
            ready=bootstrap.execution.dependencies.get("nautilus_trader", False),
            blockers=execution_dependency_blockers,
            notes=(
                "Dry-run validates NT wiring without connecting to Binance or submitting an order.",
                "API credentials are not required for the dry-run stage.",
            ),
        )
        execution_live_boot = V7RuntimeBootStep(
            name="execution_live_boot",
            command="hermes trade-live --symbol SOLUSDT --side BUY --price <required> --qty <required>",
            ready=bootstrap.readiness["execution_ready"],
            blockers=execution_dependency_blockers + execution_config_blockers,
            notes=(
                "Live boot remains an operator-led action after dry-run is green.",
                "A real order price and quantity must be supplied explicitly at launch time.",
            ),
        )
        monitoring_boot = V7RuntimeBootStep(
            name="monitoring_boot",
            command=bootstrap.monitoring.entry_command,
            ready=bootstrap.readiness["monitoring_ready"],
            blockers=monitoring_dependency_blockers + monitoring_config_blockers,
            notes=(
                "Monitoring boot starts the read-only Telegram bot path.",
                "This step does not place orders and can be launched independently from execution.",
            ),
        )

        notes = [
            "This boot plan turns runtime snapshots into operator-facing startup steps.",
            "Recommended order: execution dry-run -> execution live boot -> monitoring boot.",
        ]
        if not bootstrap.readiness["dataset_ready"]:
            notes.append("Dataset is not ready; research replay/bootstrap checks are still blocked.")
        if not bootstrap.readiness["bootstrap_ready"]:
            notes.append(
                "Overall bootstrap_ready remains false until dataset, execution, and monitoring are all ready."
            )

        return V7RuntimeBootPlanSnapshot(
            readiness=bootstrap.readiness,
            execution_dry_run=execution_dry_run,
            execution_live_boot=execution_live_boot,
            monitoring_boot=monitoring_boot,
            notes=tuple(notes),
        )

    def run_execution_dry_run_check(
        self,
        project_root: Path | None = None,
    ) -> V7OperatorCheckSnapshot:
        boot_plan = self.build_runtime_boot_plan(project_root)
        if not boot_plan.execution_dry_run.ready:
            return V7OperatorCheckSnapshot(
                name="execution_dry_run",
                command=boot_plan.execution_dry_run.command,
                attempted=False,
                succeeded=False,
                exit_code=None,
                blockers=boot_plan.execution_dry_run.blockers,
                output_excerpt=None,
                notes=(
                    "Execution dry-run was not attempted because required dependencies are still missing.",
                    "Resolve the blockers and rerun this safe entry check before any live boot step.",
                ),
            )

        exit_code, output_excerpt = self._run_execution_dry_cli()
        return V7OperatorCheckSnapshot(
            name="execution_dry_run",
            command=boot_plan.execution_dry_run.command,
            attempted=True,
            succeeded=exit_code == 0,
            exit_code=exit_code,
            blockers=(),
            output_excerpt=output_excerpt,
            notes=(
                "This check executes the real dry-run entry without constructing a live trading session.",
                "A non-zero exit code means the operator entry itself still needs fixing before live boot.",
            ),
        )

    def run_monitoring_preflight_check(
        self,
        project_root: Path | None = None,
    ) -> V7OperatorCheckSnapshot:
        config_report = self.build_runtime_config_report(project_root)
        blockers = []
        if not self._dependency_available("pydantic_settings"):
            blockers.append("missing dependency: pydantic_settings")
        blockers.extend(
            f"missing environment variable: {item.env_name}"
            for item in config_report.monitoring.env_items
            if item.required and not item.configured
        )
        if blockers:
            return V7OperatorCheckSnapshot(
                name="monitoring_preflight",
                command="python -m hermes.monitoring",
                attempted=False,
                succeeded=False,
                exit_code=None,
                blockers=tuple(blockers),
                output_excerpt=None,
                notes=(
                    "Monitoring preflight was not attempted because config prerequisites are not complete.",
                    "This safe check validates config loading only; it does not start the Telegram polling loop.",
                ),
            )

        try:
            details = self._load_monitoring_config_details()
        except Exception as exc:  # pragma: no cover - defensive branch for runtime environments
            return V7OperatorCheckSnapshot(
                name="monitoring_preflight",
                command="python -m hermes.monitoring",
                attempted=True,
                succeeded=False,
                exit_code=1,
                blockers=(f"config validation failed: {exc}",),
                output_excerpt=None,
                notes=(
                    "Monitoring config import reached runtime validation and failed.",
                    "Fix the validation error before starting the Telegram bot.",
                ),
            )

        output_excerpt = (
            f"symbol={details['symbol']} "
            f"poll_interval_s={details['poll_interval_s']} "
            f"clock_drift_warn_ms={details['clock_drift_warn_ms']}"
        )
        return V7OperatorCheckSnapshot(
            name="monitoring_preflight",
            command="python -m hermes.monitoring",
            attempted=True,
            succeeded=True,
            exit_code=0,
            blockers=(),
            output_excerpt=output_excerpt,
            notes=(
                "Monitoring preflight validated TelegramConfig loading and effective defaults.",
                "This check is safe and does not import or start the Telegram bot application loop.",
            ),
        )

    def compare(self, request: V7RunRequest) -> V7ComparisonSnapshot:
        root = self._resolve_project_root(request.project_root)
        if request.mode is V7RunMode.BASELINE:
            comparisons, rows, last_equity = run_v7_baseline_comparison(
                root,
                initial_equity=request.initial_equity,
            )
            return V7ComparisonSnapshot(
                mode=request.mode,
                comparisons=comparisons,
                equity_curve_rows=rows,
                last_equity=last_equity,
            )
        if request.mode is V7RunMode.STRICT:
            comparisons, rows, last_equity = run_v7_strict_comparison(
                root,
                initial_equity=request.initial_equity,
            )
            return V7ComparisonSnapshot(
                mode=request.mode,
                comparisons=comparisons,
                equity_curve_rows=rows,
                last_equity=last_equity,
            )
        comparisons, rows, last_master_equity, last_active_trading_equity = run_v7_strict_v2_comparison(
            root,
            initial_equity=request.initial_equity,
        )
        return V7ComparisonSnapshot(
            mode=request.mode,
            comparisons=comparisons,
            equity_curve_rows=rows,
            last_master_equity=last_master_equity,
            last_active_trading_equity=last_active_trading_equity,
        )

    def export(self, request: V7RunRequest) -> StrictExportSummary | StrictV2ExportSummary:
        root = self._resolve_project_root(request.project_root)
        if request.mode is V7RunMode.BASELINE:
            raise ConfigurationError(
                "V7ResearchOrchestrator.export does not support baseline mode yet; "
                "baseline currently exposes compare/artifact loading only"
            )
        if request.mode is V7RunMode.STRICT:
            return write_v7_strict_outputs(
                root,
                output_dir=request.output_dir,
                initial_equity=request.initial_equity,
            )
        return write_v7_strict_v2_outputs(
            root,
            output_dir=request.output_dir,
            initial_equity=request.initial_equity,
        )

    def build_regression_report(self, request: V7RunRequest) -> dict[str, Any]:
        comparison = self.compare(request)
        artifacts = self.load_artifacts(request.mode, project_root=request.project_root)

        if request.mode is V7RunMode.BASELINE:
            payload = {
                "mode": request.mode.value,
                "combos": {
                    combo: {
                        "expected_total_trades": EXPECTED_V7_FILLED[combo]["total_trades"],
                        "current_total_trades": item.current_total_trades,
                        "expected_final_equity": EXPECTED_V7_FILLED[combo]["final_equity"],
                        "current_final_equity": item.current_final_equity,
                        "trade_delta": item.trade_delta,
                        "final_equity_delta": item.final_equity_delta,
                    }
                    for combo, item in comparison.comparisons.items()
                },
                "equity_curve": {
                    "expected_rows": len(artifacts.equity_curve),
                    "current_rows": comparison.equity_curve_rows,
                    "expected_last_equity": float(artifacts.equity_curve[-1]["equity"]),
                    "current_last_equity": comparison.last_equity,
                },
            }
            payload["passed"] = all(
                combo["trade_delta"] == 0 and combo["final_equity_delta"] == 0.0
                for combo in payload["combos"].values()
            ) and (
                payload["equity_curve"]["expected_rows"] == payload["equity_curve"]["current_rows"]
                and payload["equity_curve"]["expected_last_equity"] == payload["equity_curve"]["current_last_equity"]
            )
            return payload

        if request.mode is V7RunMode.STRICT:
            payload = {
                "mode": request.mode.value,
                "baseline_files_match_expected_v1": {
                    combo: {
                        "expected_total_trades": EXPECTED_V7_STRICT[combo]["total_trades"],
                        "baseline_total_trades": int(artifacts.baseline[combo]["total_trades"]),
                        "expected_final_equity": EXPECTED_V7_STRICT[combo]["final_equity"],
                        "baseline_final_equity": float(artifacts.baseline[combo]["final_equity"]),
                        "trade_delta": int(artifacts.baseline[combo]["total_trades"])
                        - int(EXPECTED_V7_STRICT[combo]["total_trades"]),
                        "final_equity_delta": round(
                            float(artifacts.baseline[combo]["final_equity"])
                            - float(EXPECTED_V7_STRICT[combo]["final_equity"]),
                            2,
                        ),
                    }
                    for combo in comparison.comparisons
                },
                "current_vs_strict_baseline": {
                    combo: {
                        "baseline_total_trades": item.baseline_total_trades,
                        "current_total_trades": item.current_total_trades,
                        "baseline_final_equity": item.baseline_final_equity,
                        "current_final_equity": item.current_final_equity,
                        "trade_delta": item.trade_delta,
                        "final_equity_delta": item.final_equity_delta,
                    }
                    for combo, item in comparison.comparisons.items()
                },
                "equity_curve": {
                    "baseline_rows": len(artifacts.equity_curve),
                    "current_rows": comparison.equity_curve_rows,
                    "baseline_last_equity": float(artifacts.equity_curve[-1]["equity"]),
                    "current_last_equity": comparison.last_equity,
                },
            }
            baseline_files_match = all(
                combo["trade_delta"] == 0 and combo["final_equity_delta"] == 0.0
                for combo in payload["baseline_files_match_expected_v1"].values()
            )
            current_matches_baseline = all(
                combo["trade_delta"] == 0 and combo["final_equity_delta"] == 0.0
                for combo in payload["current_vs_strict_baseline"].values()
            ) and (
                payload["equity_curve"]["baseline_rows"] == payload["equity_curve"]["current_rows"]
                and payload["equity_curve"]["baseline_last_equity"] == payload["equity_curve"]["current_last_equity"]
            )
            payload["passed"] = baseline_files_match and current_matches_baseline
            return payload

        payload = {
            "mode": request.mode.value,
            "baseline_files_match_expected_v2": {
                combo: {
                    "expected_total_trades": EXPECTED_V7_STRICT_V2[combo]["total_trades"],
                    "baseline_total_trades": int(artifacts.baseline[combo]["total_trades"]),
                    "expected_final_master_equity": EXPECTED_V7_STRICT_V2[combo]["final_master_equity"],
                    "baseline_final_master_equity": float(artifacts.baseline[combo]["final_master_equity"]),
                    "expected_final_active_trading_equity": EXPECTED_V7_STRICT_V2[combo][
                        "final_active_trading_equity"
                    ],
                    "baseline_final_active_trading_equity": float(
                        artifacts.baseline[combo]["final_active_trading_equity"]
                    ),
                    "trade_delta": int(artifacts.baseline[combo]["total_trades"])
                    - int(EXPECTED_V7_STRICT_V2[combo]["total_trades"]),
                    "final_master_equity_delta": round(
                        float(artifacts.baseline[combo]["final_master_equity"])
                        - float(EXPECTED_V7_STRICT_V2[combo]["final_master_equity"]),
                        2,
                    ),
                    "final_active_trading_equity_delta": round(
                        float(artifacts.baseline[combo]["final_active_trading_equity"])
                        - float(EXPECTED_V7_STRICT_V2[combo]["final_active_trading_equity"]),
                        2,
                    ),
                }
                for combo in comparison.comparisons
            },
            "current_vs_strict_v2_baseline": {
                combo: {
                    "baseline_total_trades": item.baseline_total_trades,
                    "current_total_trades": item.current_total_trades,
                    "baseline_final_master_equity": item.baseline_final_master_equity,
                    "current_final_master_equity": item.current_final_master_equity,
                    "baseline_final_active_trading_equity": item.baseline_final_active_trading_equity,
                    "current_final_active_trading_equity": item.current_final_active_trading_equity,
                    "trade_delta": item.trade_delta,
                    "final_master_equity_delta": item.final_master_equity_delta,
                    "final_active_trading_equity_delta": item.final_active_trading_equity_delta,
                }
                for combo, item in comparison.comparisons.items()
            },
            "equity_curve": {
                "baseline_rows": len(artifacts.equity_curve),
                "current_rows": comparison.equity_curve_rows,
                "baseline_last_master_equity": float(artifacts.equity_curve[-1]["master_equity"]),
                "current_last_master_equity": comparison.last_master_equity,
                "baseline_last_active_trading_equity": float(artifacts.equity_curve[-1]["active_trading_equity"]),
                "current_last_active_trading_equity": comparison.last_active_trading_equity,
            },
            "account_audit": {
                "rows": len(artifacts.account_audit or []),
                "last_event": (artifacts.account_audit or [])[-1]["event"] if artifacts.account_audit else "",
                "last_extracted_profit_total": (
                    float((artifacts.account_audit or [])[-1]["extracted_profit_total"])
                    if artifacts.account_audit
                    else 0.0
                ),
            },
        }
        baseline_files_match = all(
            combo["trade_delta"] == 0
            and combo["final_master_equity_delta"] == 0.0
            and combo["final_active_trading_equity_delta"] == 0.0
            for combo in payload["baseline_files_match_expected_v2"].values()
        )
        current_matches_baseline = all(
            combo["trade_delta"] == 0
            and combo["final_master_equity_delta"] == 0.0
            and combo["final_active_trading_equity_delta"] == 0.0
            for combo in payload["current_vs_strict_v2_baseline"].values()
        ) and (
            payload["equity_curve"]["baseline_rows"] == payload["equity_curve"]["current_rows"]
            and payload["equity_curve"]["baseline_last_master_equity"]
            == payload["equity_curve"]["current_last_master_equity"]
            and payload["equity_curve"]["baseline_last_active_trading_equity"]
            == payload["equity_curve"]["current_last_active_trading_equity"]
        )
        payload["passed"] = baseline_files_match and current_matches_baseline
        return payload

    def build_export_report(self, request: V7RunRequest) -> dict[str, Any]:
        export = self.export(request)
        if request.mode is V7RunMode.STRICT:
            return {
                "mode": export.mode,
                "output_dir": str(export.output_dir),
                "files": {
                    "combination": str(export.combination_path),
                    "equity_curve": str(export.equity_curve_path),
                    "summary": str(export.summary_path),
                    "trades": [str(path) for path in export.trade_paths],
                },
                "combos": export.combo_summary,
                "equity_curve": {
                    "rows": export.full_equity_curve_rows,
                    "last_equity": export.full_last_equity,
                },
            }
        return {
            "mode": export.mode,
            "output_dir": str(export.output_dir),
            "files": {
                "combination": str(export.combination_path),
                "equity_curve": str(export.equity_curve_path),
                "summary": str(export.summary_path),
                "account_audit": str(export.account_audit_path),
                "trades": [str(path) for path in export.trade_paths],
            },
            "combos": export.combo_summary,
            "equity_curve": {
                "rows": export.full_equity_curve_rows,
                "last_master_equity": export.full_last_master_equity,
                "last_active_trading_equity": export.full_last_active_trading_equity,
            },
        }

    def _resolve_project_root(self, project_root: Path | None = None) -> Path | None:
        return project_root if project_root is not None else self.project_root

    def _workspace_root(self, project_root: Path | None = None) -> Path:
        root = self._resolve_project_root(project_root)
        if root is not None:
            return root
        return Path(__file__).resolve().parents[3]

    def _dependency_available(self, module_name: str) -> bool:
        return find_spec(module_name) is not None

    def _env_configured(
        self,
        env_name: str,
        project_root: Path | None = None,
    ) -> bool:
        value = os.getenv(env_name)
        if not value:
            dotenv_path = self._workspace_root(project_root) / ".env"
            if dotenv_path.exists():
                value = dotenv_values(dotenv_path).get(env_name)
        return bool(value and value.strip())

    def _build_config_items(
        self,
        specs: tuple[tuple[str, str, bool, str | None], ...],
        project_root: Path | None = None,
    ) -> tuple[V7RuntimeConfigItem, ...]:
        return tuple(
            V7RuntimeConfigItem(
                key=key,
                env_name=env_name,
                required=required,
                configured=self._env_configured(env_name, project_root),
                default_value=default_value,
            )
            for key, env_name, required, default_value in specs
        )

    def _missing_dependency_blockers(self, dependencies: dict[str, bool]) -> tuple[str, ...]:
        return tuple(f"missing dependency: {name}" for name, ready in dependencies.items() if not ready)

    def _missing_configuration_blockers(
        self,
        configuration: dict[str, bool],
        env_names: dict[str, str],
    ) -> tuple[str, ...]:
        return tuple(
            f"missing environment variable: {env_names.get(name, name.upper())}"
            for name, ready in configuration.items()
            if not ready
        )

    def _run_execution_dry_cli(self) -> tuple[int, str]:
        from click.testing import CliRunner

        from hermes.cli import main

        result = CliRunner().invoke(main, ["trade-live", "--dry"])
        return result.exit_code, result.output.strip()

    def _load_monitoring_config_details(self) -> dict[str, str]:
        from hermes.monitoring.config import TelegramConfig

        config = TelegramConfig()  # type: ignore[call-arg]
        return {
            "symbol": config.symbol,
            "poll_interval_s": str(config.poll_interval_s),
            "clock_drift_warn_ms": str(config.clock_drift_warn_ms),
            "price_move_warn_pct": str(config.price_move_warn_pct),
        }
