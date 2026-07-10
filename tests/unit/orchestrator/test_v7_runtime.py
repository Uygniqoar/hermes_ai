from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from hermes.core.exceptions import ConfigurationError
from hermes.orchestrator import (
    V7ArtifactAuditSnapshot,
    V7ArtifactSnapshot,
    V7ComparisonSnapshot,
    V7ExecutionConfigSnapshot,
    V7OperatorCheckSnapshot,
    V7RuntimeBootPlanSnapshot,
    V7RuntimeBootStep,
    V7ExecutionSnapshot,
    V7MonitoringConfigSnapshot,
    V7MonitoringSnapshot,
    V7ReplaySnapshot,
    V7RuntimeConfigItem,
    V7RuntimeConfigSnapshot,
    V7RuntimeBootstrapSnapshot,
)
from hermes.orchestrator import (
    V7ResearchOrchestrator,
    V7RunMode,
    V7RunRequest,
    V7TaskKind,
    V7TaskRequest,
)


def _write_symbol_csv(path: Path) -> None:
    path.write_text(
        "date,open,high,low,close,dollar_volume\n"
        "2024-01-01,10,11,9,10.5,1000\n"
        "2024-01-02,10.5,12,10,11.5,1200\n",
        encoding="utf-8",
    )


def _build_v7_fixture(root: Path) -> Path:
    data_dir = root / "data" / "raw" / "v7" / "four_coin_daily"
    filled_dir = root / "data" / "processed" / "v7" / "artifacts" / "filled"
    strict_dir = root / "data" / "processed" / "v7" / "artifacts" / "strict"
    strict_v2_dir = root / "data" / "processed" / "v7" / "artifacts" / "strict_v2"
    data_dir.mkdir(parents=True)
    filled_dir.mkdir(parents=True)
    strict_dir.mkdir(parents=True)
    strict_v2_dir.mkdir(parents=True)

    for symbol in ("BTC", "ETH", "SOL", "RNDR"):
        _write_symbol_csv(data_dir / f"{symbol}.csv")

    (filled_dir / "Hermes_V07_Combination_Comparison_FILLED.csv").write_text(
        "combo,total_trades,final_equity\n"
        "V7_FULL_E1_E2_E3,167,34665.18\n",
        encoding="utf-8",
    )
    (filled_dir / "Hermes_V07_Equity_Curve_FILLED.csv").write_text(
        "date,equity\n"
        "2024-01-01,10000\n",
        encoding="utf-8",
    )
    (strict_dir / "Hermes_V07_Combination_Comparison_STRICT.csv").write_text(
        "combo,total_trades,final_equity\n"
        "V7_FULL_E1_E2_E3,124,18758.61\n",
        encoding="utf-8",
    )
    (strict_dir / "Hermes_V07_Equity_Curve_STRICT.csv").write_text(
        "date,equity\n"
        "2024-01-01,10000\n",
        encoding="utf-8",
    )
    (strict_v2_dir / "Hermes_V07_Combination_Comparison_STRICT_V2.csv").write_text(
        "combo,total_trades,final_master_equity,final_active_trading_equity\n"
        "V7_FULL_E1_E2_E3,124,18758.61,13178.62\n",
        encoding="utf-8",
    )
    (strict_v2_dir / "Hermes_V07_Equity_Curve_STRICT_V2.csv").write_text(
        "date,master_equity,active_trading_equity\n"
        "2024-01-01,10000,10000\n",
        encoding="utf-8",
    )
    (strict_v2_dir / "Hermes_V07_Strict_V2_Account_Audit.csv").write_text(
        "date,event,extracted_profit_total\n"
        "2024-01-01,backtest_end,0\n",
        encoding="utf-8",
    )
    return root / "data" / "processed" / "v7"


def test_v7_research_orchestrator_builds_runtime_resources_and_dataset(tmp_path: Path) -> None:
    _build_v7_fixture(tmp_path)
    orchestrator = V7ResearchOrchestrator(project_root=tmp_path)

    resources = orchestrator.build_runtime_resources()
    dataset = resources.replay_source.load()

    assert tuple(dataset.keys()) == ("BTC", "ETH", "SOL", "RNDR")
    assert dataset["BTC"]["close"][-1] == 11.5
    assert resources.artifact_reader.v7_dir.name == "v7"


def test_v7_research_orchestrator_loads_mode_specific_artifacts(tmp_path: Path) -> None:
    _build_v7_fixture(tmp_path)
    orchestrator = V7ResearchOrchestrator(project_root=tmp_path)

    strict_v2 = orchestrator.load_artifacts(V7RunMode.STRICT_V2)
    baseline = orchestrator.load_artifacts(V7RunMode.BASELINE)

    assert strict_v2.baseline["V7_FULL_E1_E2_E3"]["final_master_equity"] == 18758.61
    assert strict_v2.account_audit == [
        {
            "date": "2024-01-01",
            "event": "backtest_end",
            "extracted_profit_total": "0",
        }
    ]
    assert baseline.equity_curve == [{"date": "2024-01-01", "equity": "10000"}]


def test_v7_research_orchestrator_compare_routes_by_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    from hermes.orchestrator import v7_runtime

    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        v7_runtime,
        "run_v7_baseline_comparison",
        lambda root, *, initial_equity: ({"baseline": "ok"}, 11, 123.45),
    )
    monkeypatch.setattr(
        v7_runtime,
        "run_v7_strict_v2_comparison",
        lambda root, *, initial_equity: ({"strict_v2": "ok"}, 22, 234.56, 210.12),
    )

    baseline = orchestrator.compare(V7RunRequest(mode=V7RunMode.BASELINE))
    strict_v2 = orchestrator.compare(V7RunRequest(mode=V7RunMode.STRICT_V2, initial_equity=20_000.0))

    assert baseline.mode is V7RunMode.BASELINE
    assert baseline.comparisons == {"baseline": "ok"}
    assert baseline.last_equity == 123.45
    assert strict_v2.mode is V7RunMode.STRICT_V2
    assert strict_v2.equity_curve_rows == 22
    assert strict_v2.last_master_equity == 234.56
    assert strict_v2.last_active_trading_equity == 210.12


def test_v7_research_orchestrator_export_routes_and_guards_baseline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from hermes.orchestrator import v7_runtime

    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))
    captured: dict[str, object] = {}

    def _fake_write(root: Path | None, *, output_dir: Path | None, initial_equity: float) -> str:
        captured["root"] = root
        captured["output_dir"] = output_dir
        captured["initial_equity"] = initial_equity
        return "strict-export"

    monkeypatch.setattr(v7_runtime, "write_v7_strict_outputs", _fake_write)

    exported = orchestrator.export(
        V7RunRequest(
            mode=V7RunMode.STRICT,
            output_dir=Path("E:/out"),
            initial_equity=12_345.0,
        )
    )

    assert exported == "strict-export"
    assert captured == {
        "root": Path("E:/project"),
        "output_dir": Path("E:/out"),
        "initial_equity": 12_345.0,
    }

    with pytest.raises(ConfigurationError):
        orchestrator.export(V7RunRequest(mode=V7RunMode.BASELINE))


def test_v7_research_orchestrator_builds_baseline_regression_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "compare",
        lambda request: V7ComparisonSnapshot(
            mode=V7RunMode.BASELINE,
            comparisons={
                "V7_E1_ONLY": SimpleNamespace(
                    current_total_trades=101,
                    current_final_equity=24379.02,
                    trade_delta=0,
                    final_equity_delta=0.0,
                )
            },
            equity_curve_rows=1,
            last_equity=24379.02,
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "load_artifacts",
        lambda mode, project_root=None: V7ArtifactSnapshot(
            mode=V7RunMode.BASELINE,
            baseline={"V7_E1_ONLY": {"total_trades": 101, "final_equity": 24379.02}},
            equity_curve=[{"date": "2024-01-01", "equity": "24379.02"}],
        ),
    )

    payload = orchestrator.build_regression_report(V7RunRequest(mode=V7RunMode.BASELINE))

    assert payload["mode"] == "v7_baseline_compat"
    assert payload["passed"] is True
    assert payload["combos"]["V7_E1_ONLY"]["expected_total_trades"] == 101
    assert payload["equity_curve"]["expected_last_equity"] == 24379.02


def test_v7_research_orchestrator_builds_strict_v2_export_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "export",
        lambda request: SimpleNamespace(
            mode="strict_strategy_v2",
            output_dir=Path("E:/out"),
            combination_path=Path("E:/out/combo.csv"),
            equity_curve_path=Path("E:/out/curve.csv"),
            summary_path=Path("E:/out/summary.json"),
            account_audit_path=Path("E:/out/audit.csv"),
            trade_paths=(Path("E:/out/trade1.csv"), Path("E:/out/trade2.csv")),
            combo_summary={"V7_E1_ONLY": {"strict_v2_total_trades": 73}},
            full_equity_curve_rows=3179,
            full_last_master_equity=18758.61,
            full_last_active_trading_equity=13178.62,
        ),
    )

    payload = orchestrator.build_export_report(V7RunRequest(mode=V7RunMode.STRICT_V2))

    assert payload["mode"] == "strict_strategy_v2"
    assert payload["files"]["account_audit"] == str(Path("E:/out/audit.csv"))
    assert payload["equity_curve"]["last_master_equity"] == 18758.61
    assert payload["equity_curve"]["last_active_trading_equity"] == 13178.62


def test_v7_research_orchestrator_builds_replay_report(tmp_path: Path) -> None:
    _build_v7_fixture(tmp_path)
    orchestrator = V7ResearchOrchestrator(project_root=tmp_path)

    replay = orchestrator.build_replay_report()

    assert isinstance(replay, V7ReplaySnapshot)
    assert replay.symbols == ("BTC", "ETH", "SOL", "RNDR")
    assert replay.bars_per_symbol == {"BTC": 2, "ETH": 2, "SOL": 2, "RNDR": 2}
    assert replay.start_date == "2024-01-01"
    assert replay.end_date == "2024-01-02"


def test_v7_research_orchestrator_builds_strict_v2_artifact_audit_report(tmp_path: Path) -> None:
    _build_v7_fixture(tmp_path)
    orchestrator = V7ResearchOrchestrator(project_root=tmp_path)

    audit = orchestrator.build_artifact_audit_report(V7RunMode.STRICT_V2)

    assert isinstance(audit, V7ArtifactAuditSnapshot)
    assert audit.mode is V7RunMode.STRICT_V2
    assert audit.rows == [
        {
            "date": "2024-01-01",
            "event": "backtest_end",
            "extracted_profit_total": "0",
        }
    ]
    assert audit.audit_summary.values["rows"] == 1
    assert audit.audit_summary.values["last_event"] == "backtest_end"


def test_v7_research_orchestrator_builds_execution_report(monkeypatch: pytest.MonkeyPatch) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(orchestrator, "_workspace_root", lambda project_root=None: Path("E:/project"))
    monkeypatch.setattr(
        orchestrator,
        "_dependency_available",
        lambda module_name: module_name == "nautilus_trader",
    )

    execution = orchestrator.build_execution_report()

    assert isinstance(execution, V7ExecutionSnapshot)
    assert execution.cli_command == "hermes trade-live --dry"
    assert execution.dependencies["nautilus_trader"] is True
    assert execution.configuration == {
        "binance_testnet_api_key": False,
        "binance_testnet_api_secret": False,
    }
    assert execution.integration_points == (
        "risk_guard_bridge",
        "startup_reconcile",
        "oneshot_submit",
    )
    assert execution.module_files["bridge"] == str(Path("E:/project/src/hermes/execution/exec_bridge.py"))


def test_v7_research_orchestrator_builds_monitoring_report(monkeypatch: pytest.MonkeyPatch) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(orchestrator, "_workspace_root", lambda project_root=None: Path("E:/project"))
    monkeypatch.setattr(
        orchestrator,
        "_dependency_available",
        lambda module_name: module_name == "pydantic_settings",
    )

    monitoring = orchestrator.build_monitoring_report()

    assert isinstance(monitoring, V7MonitoringSnapshot)
    assert monitoring.entry_command == "python -m hermes.monitoring"
    assert monitoring.dependencies == {
        "telegram": False,
        "pydantic_settings": True,
    }
    assert monitoring.configuration == {
        "telegram_bot_token": False,
        "telegram_chat_id": False,
    }
    assert monitoring.commands == ("status", "price", "ping")
    assert monitoring.module_files["alerter"] == str(Path("E:/project/src/hermes/monitoring/alerter.py"))


def test_v7_research_orchestrator_builds_runtime_config_report(monkeypatch: pytest.MonkeyPatch) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))
    env_values = {
        "BINANCE_TESTNET_API_KEY": "abc",
        "BINANCE_TESTNET_API_SECRET": "",
        "HERMES_SKIP_INJECT": "1",
        "HERMES_TELEGRAM_BOT_TOKEN": "bot",
        "HERMES_TELEGRAM_CHAT_ID": "",
    }

    monkeypatch.setattr(
        orchestrator,
        "_env_configured",
        lambda env_name, project_root=None: bool(env_values.get(env_name, "")),
    )

    config = orchestrator.build_runtime_config_report()

    assert isinstance(config, V7RuntimeConfigSnapshot)
    assert config.execution == V7ExecutionConfigSnapshot(
        command="hermes trade-live --dry",
        env_items=(
            V7RuntimeConfigItem(
                key="binance_testnet_api_key",
                env_name="BINANCE_TESTNET_API_KEY",
                required=True,
                configured=True,
                default_value=None,
            ),
            V7RuntimeConfigItem(
                key="binance_testnet_api_secret",
                env_name="BINANCE_TESTNET_API_SECRET",
                required=True,
                configured=False,
                default_value=None,
            ),
            V7RuntimeConfigItem(
                key="skip_inject",
                env_name="HERMES_SKIP_INJECT",
                required=False,
                configured=True,
                default_value="0",
            ),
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
    assert config.monitoring == V7MonitoringConfigSnapshot(
        entry_command="python -m hermes.monitoring",
        env_items=(
            V7RuntimeConfigItem(
                key="telegram_bot_token",
                env_name="HERMES_TELEGRAM_BOT_TOKEN",
                required=True,
                configured=True,
                default_value=None,
            ),
            V7RuntimeConfigItem(
                key="telegram_chat_id",
                env_name="HERMES_TELEGRAM_CHAT_ID",
                required=True,
                configured=False,
                default_value=None,
            ),
            V7RuntimeConfigItem(
                key="poll_interval_s",
                env_name="HERMES_TELEGRAM_POLL_INTERVAL_S",
                required=False,
                configured=False,
                default_value="30",
            ),
            V7RuntimeConfigItem(
                key="clock_drift_warn_ms",
                env_name="HERMES_TELEGRAM_CLOCK_DRIFT_WARN_MS",
                required=False,
                configured=False,
                default_value="1000",
            ),
            V7RuntimeConfigItem(
                key="price_move_warn_pct",
                env_name="HERMES_TELEGRAM_PRICE_MOVE_WARN_PCT",
                required=False,
                configured=False,
                default_value="5.0",
            ),
            V7RuntimeConfigItem(
                key="symbol",
                env_name="HERMES_TELEGRAM_SYMBOL",
                required=False,
                configured=False,
                default_value="SOLUSDT",
            ),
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
    assert config.readiness == {
        "execution_config_ready": False,
        "monitoring_config_ready": False,
        "runtime_config_ready": False,
    }


def test_v7_research_orchestrator_runtime_config_report_reads_dotenv(tmp_path: Path) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=tmp_path)
    (tmp_path / ".env").write_text(
        "\n".join(
            [
                "BINANCE_TESTNET_API_KEY=test-key",
                "BINANCE_TESTNET_API_SECRET=test-secret",
                "HERMES_TELEGRAM_BOT_TOKEN=test-bot-token",
                "HERMES_TELEGRAM_CHAT_ID=test-chat-id",
            ]
        ),
        encoding="utf-8",
    )

    config = orchestrator.build_runtime_config_report()

    assert config.readiness == {
        "execution_config_ready": True,
        "monitoring_config_ready": True,
        "runtime_config_ready": True,
    }
    assert config.execution.env_items[0].configured is True
    assert config.execution.env_items[1].configured is True
    assert config.monitoring.env_items[0].configured is True
    assert config.monitoring.env_items[1].configured is True


def test_v7_research_orchestrator_builds_runtime_bootstrap_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_replay_report",
        lambda project_root=None: V7ReplaySnapshot(
            symbols=("BTC", "ETH"),
            bars_per_symbol={"BTC": 2, "ETH": 2},
            start_date="2024-01-01",
            end_date="2024-01-02",
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "build_execution_report",
        lambda project_root=None: V7ExecutionSnapshot(
            cli_command="hermes trade-live --dry",
            module_files={"bridge": "E:/project/src/hermes/execution/exec_bridge.py"},
            dependencies={"nautilus_trader": True},
            configuration={
                "binance_testnet_api_key": True,
                "binance_testnet_api_secret": True,
            },
            integration_points=("risk_guard_bridge",),
            notes=("execution snapshot",),
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "build_monitoring_report",
        lambda project_root=None: V7MonitoringSnapshot(
            entry_command="python -m hermes.monitoring",
            module_files={"alerter": "E:/project/src/hermes/monitoring/alerter.py"},
            dependencies={"telegram": True, "pydantic_settings": True},
            configuration={
                "telegram_bot_token": True,
                "telegram_chat_id": True,
            },
            commands=("status", "price", "ping"),
            notes=("monitoring snapshot",),
        ),
    )

    bootstrap = orchestrator.build_runtime_bootstrap_report()

    assert isinstance(bootstrap, V7RuntimeBootstrapSnapshot)
    assert bootstrap.readiness == {
        "dataset_ready": True,
        "execution_ready": True,
        "monitoring_ready": True,
        "bootstrap_ready": True,
    }
    assert bootstrap.replay.symbols == ("BTC", "ETH")
    assert bootstrap.execution.cli_command == "hermes trade-live --dry"
    assert bootstrap.monitoring.entry_command == "python -m hermes.monitoring"


def test_v7_research_orchestrator_builds_runtime_boot_plan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_runtime_bootstrap_report",
        lambda project_root=None: V7RuntimeBootstrapSnapshot(
            replay=V7ReplaySnapshot(
                symbols=("BTC", "ETH"),
                bars_per_symbol={"BTC": 2, "ETH": 2},
                start_date="2024-01-01",
                end_date="2024-01-02",
            ),
            execution=V7ExecutionSnapshot(
                cli_command="hermes trade-live --dry",
                module_files={"bridge": "E:/project/src/hermes/execution/exec_bridge.py"},
                dependencies={"nautilus_trader": True},
                configuration={
                    "binance_testnet_api_key": False,
                    "binance_testnet_api_secret": True,
                },
                integration_points=("risk_guard_bridge",),
                notes=("execution snapshot",),
            ),
            monitoring=V7MonitoringSnapshot(
                entry_command="python -m hermes.monitoring",
                module_files={"alerter": "E:/project/src/hermes/monitoring/alerter.py"},
                dependencies={"telegram": False, "pydantic_settings": True},
                configuration={
                    "telegram_bot_token": False,
                    "telegram_chat_id": True,
                },
                commands=("status", "price", "ping"),
                notes=("monitoring snapshot",),
            ),
            readiness={
                "dataset_ready": True,
                "execution_ready": False,
                "monitoring_ready": False,
                "bootstrap_ready": False,
            },
            notes=("preflight only",),
        ),
    )

    plan = orchestrator.build_runtime_boot_plan()

    assert isinstance(plan, V7RuntimeBootPlanSnapshot)
    assert plan.execution_dry_run == V7RuntimeBootStep(
        name="execution_dry_run",
        command="hermes trade-live --dry",
        ready=True,
        blockers=(),
        notes=(
            "Dry-run validates NT wiring without connecting to Binance or submitting an order.",
            "API credentials are not required for the dry-run stage.",
        ),
    )
    assert plan.execution_live_boot.ready is False
    assert plan.execution_live_boot.blockers == (
        "missing environment variable: BINANCE_TESTNET_API_KEY",
    )
    assert plan.monitoring_boot.ready is False
    assert plan.monitoring_boot.blockers == (
        "missing dependency: telegram",
        "missing environment variable: HERMES_TELEGRAM_BOT_TOKEN",
    )
    assert plan.readiness["bootstrap_ready"] is False


def test_v7_research_orchestrator_build_artifact_audit_report_rejects_non_v2() -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    with pytest.raises(ConfigurationError):
        orchestrator.build_artifact_audit_report(V7RunMode.STRICT)


def test_v7_research_orchestrator_execute_task_routes_dataset_and_compare(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "load_dataset",
        lambda project_root=None: {"BTC": {"dates": ["2024-01-01"]}},
    )
    monkeypatch.setattr(
        orchestrator,
        "compare",
        lambda request: V7ComparisonSnapshot(
            mode=request.mode,
            comparisons={"V7_E1_ONLY": "ok"},
            equity_curve_rows=11,
            last_equity=123.45,
        ),
    )

    dataset_result = orchestrator.execute_task(V7TaskRequest(kind=V7TaskKind.LOAD_DATASET))
    compare_result = orchestrator.execute_task(
        V7TaskRequest(kind=V7TaskKind.COMPARE, mode=V7RunMode.BASELINE, initial_equity=20_000.0)
    )

    assert dataset_result.kind is V7TaskKind.LOAD_DATASET
    assert dataset_result.mode is None
    assert dataset_result.payload == {"BTC": {"dates": ["2024-01-01"]}}
    assert compare_result.kind is V7TaskKind.COMPARE
    assert compare_result.mode is V7RunMode.BASELINE
    assert compare_result.payload.equity_curve_rows == 11
    assert compare_result.payload.last_equity == 123.45


def test_v7_research_orchestrator_execute_task_routes_reports_and_requires_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_regression_report",
        lambda request: {"mode": request.mode.value, "passed": True},
    )
    monkeypatch.setattr(
        orchestrator,
        "build_export_report",
        lambda request: {"mode": request.mode.value, "output_dir": "E:/out"},
    )

    regression_result = orchestrator.execute_task(
        V7TaskRequest(kind=V7TaskKind.BUILD_REGRESSION_REPORT, mode=V7RunMode.STRICT)
    )
    export_result = orchestrator.execute_task(
        V7TaskRequest(kind=V7TaskKind.BUILD_EXPORT_REPORT, mode=V7RunMode.STRICT_V2)
    )

    assert regression_result.kind is V7TaskKind.BUILD_REGRESSION_REPORT
    assert regression_result.payload["passed"] is True
    assert export_result.kind is V7TaskKind.BUILD_EXPORT_REPORT
    assert export_result.payload["mode"] == "strict_strategy_v2"

    with pytest.raises(ConfigurationError):
        orchestrator.execute_task(V7TaskRequest(kind=V7TaskKind.LOAD_ARTIFACTS))


def test_v7_research_orchestrator_execute_task_routes_replay_and_audit_reports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_replay_report",
        lambda project_root=None: V7ReplaySnapshot(
            symbols=("BTC",),
            bars_per_symbol={"BTC": 2},
            start_date="2024-01-01",
            end_date="2024-01-02",
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "build_artifact_audit_report",
        lambda mode, project_root=None: V7ArtifactAuditSnapshot(
            mode=mode,
            rows=[{"event": "backtest_end"}],
            audit_summary=SimpleNamespace(values={"rows": 1}),
        ),
    )

    replay_result = orchestrator.execute_task(V7TaskRequest(kind=V7TaskKind.BUILD_REPLAY_REPORT))
    audit_result = orchestrator.execute_task(
        V7TaskRequest(kind=V7TaskKind.BUILD_ARTIFACT_AUDIT_REPORT, mode=V7RunMode.STRICT_V2)
    )

    assert replay_result.kind is V7TaskKind.BUILD_REPLAY_REPORT
    assert replay_result.payload.symbols == ("BTC",)
    assert audit_result.kind is V7TaskKind.BUILD_ARTIFACT_AUDIT_REPORT
    assert audit_result.mode is V7RunMode.STRICT_V2
    assert audit_result.payload.audit_summary.values["rows"] == 1


def test_v7_research_orchestrator_execute_task_routes_execution_and_monitoring_reports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_execution_report",
        lambda project_root=None: V7ExecutionSnapshot(
            cli_command="hermes trade-live --dry",
            module_files={"bridge": "E:/project/src/hermes/execution/exec_bridge.py"},
            dependencies={"nautilus_trader": False},
            configuration={
                "binance_testnet_api_key": False,
                "binance_testnet_api_secret": False,
            },
            integration_points=("risk_guard_bridge",),
            notes=("snapshot only",),
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "build_monitoring_report",
        lambda project_root=None: V7MonitoringSnapshot(
            entry_command="python -m hermes.monitoring",
            module_files={"alerter": "E:/project/src/hermes/monitoring/alerter.py"},
            dependencies={"telegram": False},
            configuration={
                "telegram_bot_token": False,
                "telegram_chat_id": False,
            },
            commands=("status",),
            notes=("snapshot only",),
        ),
    )

    execution_result = orchestrator.execute_task(V7TaskRequest(kind=V7TaskKind.BUILD_EXECUTION_REPORT))
    monitoring_result = orchestrator.execute_task(V7TaskRequest(kind=V7TaskKind.BUILD_MONITORING_REPORT))

    assert execution_result.kind is V7TaskKind.BUILD_EXECUTION_REPORT
    assert execution_result.mode is None
    assert execution_result.payload.integration_points == ("risk_guard_bridge",)
    assert monitoring_result.kind is V7TaskKind.BUILD_MONITORING_REPORT
    assert monitoring_result.mode is None
    assert monitoring_result.payload.commands == ("status",)


def test_v7_research_orchestrator_execute_task_routes_runtime_bootstrap_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_runtime_bootstrap_report",
        lambda project_root=None: V7RuntimeBootstrapSnapshot(
            replay=V7ReplaySnapshot(
                symbols=("BTC",),
                bars_per_symbol={"BTC": 2},
                start_date="2024-01-01",
                end_date="2024-01-02",
            ),
            execution=V7ExecutionSnapshot(
                cli_command="hermes trade-live --dry",
                module_files={"bridge": "E:/project/src/hermes/execution/exec_bridge.py"},
                dependencies={"nautilus_trader": False},
                configuration={
                    "binance_testnet_api_key": False,
                    "binance_testnet_api_secret": False,
                },
                integration_points=("risk_guard_bridge",),
                notes=("execution snapshot",),
            ),
            monitoring=V7MonitoringSnapshot(
                entry_command="python -m hermes.monitoring",
                module_files={"alerter": "E:/project/src/hermes/monitoring/alerter.py"},
                dependencies={"telegram": False, "pydantic_settings": True},
                configuration={
                    "telegram_bot_token": False,
                    "telegram_chat_id": False,
                },
                commands=("status",),
                notes=("monitoring snapshot",),
            ),
            readiness={
                "dataset_ready": True,
                "execution_ready": False,
                "monitoring_ready": False,
                "bootstrap_ready": False,
            },
            notes=("preflight only",),
        ),
    )

    bootstrap_result = orchestrator.execute_task(
        V7TaskRequest(kind=V7TaskKind.BUILD_RUNTIME_BOOTSTRAP_REPORT)
    )

    assert bootstrap_result.kind is V7TaskKind.BUILD_RUNTIME_BOOTSTRAP_REPORT
    assert bootstrap_result.mode is None
    assert bootstrap_result.payload.readiness["bootstrap_ready"] is False


def test_v7_research_orchestrator_execute_task_routes_runtime_config_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_runtime_config_report",
        lambda project_root=None: V7RuntimeConfigSnapshot(
            execution=V7ExecutionConfigSnapshot(
                command="hermes trade-live --dry",
                env_items=(),
                cli_defaults={"symbol": "ETHUSDT"},
                notes=("execution config",),
            ),
            monitoring=V7MonitoringConfigSnapshot(
                entry_command="python -m hermes.monitoring",
                env_items=(),
                runtime_defaults={"symbol": "SOLUSDT"},
                notes=("monitoring config",),
            ),
            readiness={
                "execution_config_ready": True,
                "monitoring_config_ready": True,
                "runtime_config_ready": True,
            },
            notes=("runtime config",),
        ),
    )

    config_result = orchestrator.execute_task(
        V7TaskRequest(kind=V7TaskKind.BUILD_RUNTIME_CONFIG_REPORT)
    )

    assert config_result.kind is V7TaskKind.BUILD_RUNTIME_CONFIG_REPORT
    assert config_result.mode is None
    assert config_result.payload.readiness["runtime_config_ready"] is True
    assert config_result.payload.monitoring.runtime_defaults["symbol"] == "SOLUSDT"


def test_v7_research_orchestrator_run_execution_dry_run_check_blocks_when_not_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_runtime_boot_plan",
        lambda project_root=None: V7RuntimeBootPlanSnapshot(
            readiness={
                "dataset_ready": True,
                "execution_ready": False,
                "monitoring_ready": False,
                "bootstrap_ready": False,
            },
            execution_dry_run=V7RuntimeBootStep(
                name="execution_dry_run",
                command="hermes trade-live --dry",
                ready=False,
                blockers=("missing dependency: nautilus_trader",),
                notes=("dry-run",),
            ),
            execution_live_boot=V7RuntimeBootStep(
                name="execution_live_boot",
                command="live",
                ready=False,
                blockers=(),
                notes=("live",),
            ),
            monitoring_boot=V7RuntimeBootStep(
                name="monitoring_boot",
                command="monitoring",
                ready=False,
                blockers=(),
                notes=("monitoring",),
            ),
            notes=("boot plan",),
        ),
    )

    result = orchestrator.run_execution_dry_run_check()

    assert result == V7OperatorCheckSnapshot(
        name="execution_dry_run",
        command="hermes trade-live --dry",
        attempted=False,
        succeeded=False,
        exit_code=None,
        blockers=("missing dependency: nautilus_trader",),
        output_excerpt=None,
        notes=(
            "Execution dry-run was not attempted because required dependencies are still missing.",
            "Resolve the blockers and rerun this safe entry check before any live boot step.",
        ),
    )


def test_v7_research_orchestrator_run_execution_dry_run_check_executes_when_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_runtime_boot_plan",
        lambda project_root=None: V7RuntimeBootPlanSnapshot(
            readiness={
                "dataset_ready": True,
                "execution_ready": True,
                "monitoring_ready": False,
                "bootstrap_ready": False,
            },
            execution_dry_run=V7RuntimeBootStep(
                name="execution_dry_run",
                command="hermes trade-live --dry",
                ready=True,
                blockers=(),
                notes=("dry-run",),
            ),
            execution_live_boot=V7RuntimeBootStep(
                name="execution_live_boot",
                command="live",
                ready=True,
                blockers=(),
                notes=("live",),
            ),
            monitoring_boot=V7RuntimeBootStep(
                name="monitoring_boot",
                command="monitoring",
                ready=False,
                blockers=(),
                notes=("monitoring",),
            ),
            notes=("boot plan",),
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "_run_execution_dry_cli",
        lambda: (0, "dry-run: config validated"),
    )

    result = orchestrator.run_execution_dry_run_check()

    assert result.attempted is True
    assert result.succeeded is True
    assert result.exit_code == 0
    assert result.output_excerpt == "dry-run: config validated"


def test_v7_research_orchestrator_run_monitoring_preflight_check_blocks_when_not_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_runtime_config_report",
        lambda project_root=None: V7RuntimeConfigSnapshot(
            execution=V7ExecutionConfigSnapshot(
                command="hermes trade-live --dry",
                env_items=(),
                cli_defaults={},
                notes=("execution config",),
            ),
            monitoring=V7MonitoringConfigSnapshot(
                entry_command="python -m hermes.monitoring",
                env_items=(
                    V7RuntimeConfigItem(
                        key="telegram_bot_token",
                        env_name="HERMES_TELEGRAM_BOT_TOKEN",
                        required=True,
                        configured=False,
                        default_value=None,
                    ),
                ),
                runtime_defaults={},
                notes=("monitoring config",),
            ),
            readiness={
                "execution_config_ready": False,
                "monitoring_config_ready": False,
                "runtime_config_ready": False,
            },
            notes=("runtime config",),
        ),
    )
    monkeypatch.setattr(orchestrator, "_dependency_available", lambda module_name: module_name != "pydantic_settings")

    result = orchestrator.run_monitoring_preflight_check()

    assert result == V7OperatorCheckSnapshot(
        name="monitoring_preflight",
        command="python -m hermes.monitoring",
        attempted=False,
        succeeded=False,
        exit_code=None,
        blockers=(
            "missing dependency: pydantic_settings",
            "missing environment variable: HERMES_TELEGRAM_BOT_TOKEN",
        ),
        output_excerpt=None,
        notes=(
            "Monitoring preflight was not attempted because config prerequisites are not complete.",
            "This safe check validates config loading only; it does not start the Telegram polling loop.",
        ),
    )


def test_v7_research_orchestrator_run_monitoring_preflight_check_executes_when_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_runtime_config_report",
        lambda project_root=None: V7RuntimeConfigSnapshot(
            execution=V7ExecutionConfigSnapshot(
                command="hermes trade-live --dry",
                env_items=(),
                cli_defaults={},
                notes=("execution config",),
            ),
            monitoring=V7MonitoringConfigSnapshot(
                entry_command="python -m hermes.monitoring",
                env_items=(
                    V7RuntimeConfigItem(
                        key="telegram_bot_token",
                        env_name="HERMES_TELEGRAM_BOT_TOKEN",
                        required=True,
                        configured=True,
                        default_value=None,
                    ),
                    V7RuntimeConfigItem(
                        key="telegram_chat_id",
                        env_name="HERMES_TELEGRAM_CHAT_ID",
                        required=True,
                        configured=True,
                        default_value=None,
                    ),
                ),
                runtime_defaults={"symbol": "SOLUSDT"},
                notes=("monitoring config",),
            ),
            readiness={
                "execution_config_ready": True,
                "monitoring_config_ready": True,
                "runtime_config_ready": True,
            },
            notes=("runtime config",),
        ),
    )
    monkeypatch.setattr(orchestrator, "_dependency_available", lambda module_name: True)
    monkeypatch.setattr(
        orchestrator,
        "_load_monitoring_config_details",
        lambda: {
            "symbol": "SOLUSDT",
            "poll_interval_s": "30",
            "clock_drift_warn_ms": "1000",
            "price_move_warn_pct": "5.0",
        },
    )

    result = orchestrator.run_monitoring_preflight_check()

    assert result.attempted is True
    assert result.succeeded is True
    assert result.exit_code == 0
    assert "symbol=SOLUSDT" in (result.output_excerpt or "")


def test_v7_research_orchestrator_execute_task_routes_runtime_boot_plan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "build_runtime_boot_plan",
        lambda project_root=None: V7RuntimeBootPlanSnapshot(
            readiness={
                "dataset_ready": True,
                "execution_ready": False,
                "monitoring_ready": False,
                "bootstrap_ready": False,
            },
            execution_dry_run=V7RuntimeBootStep(
                name="execution_dry_run",
                command="hermes trade-live --dry",
                ready=True,
                blockers=(),
                notes=("dry-run",),
            ),
            execution_live_boot=V7RuntimeBootStep(
                name="execution_live_boot",
                command="hermes trade-live --symbol SOLUSDT --side BUY --price <required> --qty <required>",
                ready=False,
                blockers=("missing environment variable: BINANCE_TESTNET_API_KEY",),
                notes=("live",),
            ),
            monitoring_boot=V7RuntimeBootStep(
                name="monitoring_boot",
                command="python -m hermes.monitoring",
                ready=False,
                blockers=("missing dependency: telegram",),
                notes=("monitoring",),
            ),
            notes=("boot plan",),
        ),
    )

    boot_plan_result = orchestrator.execute_task(
        V7TaskRequest(kind=V7TaskKind.BUILD_RUNTIME_BOOT_PLAN)
    )

    assert boot_plan_result.kind is V7TaskKind.BUILD_RUNTIME_BOOT_PLAN
    assert boot_plan_result.mode is None
    assert boot_plan_result.payload.execution_dry_run.ready is True
    assert boot_plan_result.payload.monitoring_boot.command == "python -m hermes.monitoring"


def test_v7_research_orchestrator_execute_task_routes_operator_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orchestrator = V7ResearchOrchestrator(project_root=Path("E:/project"))

    monkeypatch.setattr(
        orchestrator,
        "run_execution_dry_run_check",
        lambda project_root=None: V7OperatorCheckSnapshot(
            name="execution_dry_run",
            command="hermes trade-live --dry",
            attempted=True,
            succeeded=True,
            exit_code=0,
            blockers=(),
            output_excerpt="dry-run ok",
            notes=("execution check",),
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "run_monitoring_preflight_check",
        lambda project_root=None: V7OperatorCheckSnapshot(
            name="monitoring_preflight",
            command="python -m hermes.monitoring",
            attempted=True,
            succeeded=True,
            exit_code=0,
            blockers=(),
            output_excerpt="symbol=SOLUSDT",
            notes=("monitoring check",),
        ),
    )

    execution_result = orchestrator.execute_task(
        V7TaskRequest(kind=V7TaskKind.RUN_EXECUTION_DRY_RUN_CHECK)
    )
    monitoring_result = orchestrator.execute_task(
        V7TaskRequest(kind=V7TaskKind.RUN_MONITORING_PREFLIGHT_CHECK)
    )

    assert execution_result.kind is V7TaskKind.RUN_EXECUTION_DRY_RUN_CHECK
    assert execution_result.payload.succeeded is True
    assert monitoring_result.kind is V7TaskKind.RUN_MONITORING_PREFLIGHT_CHECK
    assert monitoring_result.payload.output_excerpt == "symbol=SOLUSDT"
