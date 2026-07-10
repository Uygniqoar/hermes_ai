"""Utilities for exporting STRICT_STRATEGY V7 results inside the main system."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hermes.backtest.engine import ResearchBacktestEngine
from hermes.backtest.v7_baseline import load_v7_four_coin_data
from hermes.data import (
    load_v7_filled_baseline,
    load_v7_strict_baseline as load_v7_strict_baseline_from_data,
    load_v7_strict_equity_curve as load_v7_strict_equity_curve_from_data,
    load_v7_strict_v2_account_audit as load_v7_strict_v2_account_audit_from_data,
    load_v7_strict_v2_baseline as load_v7_strict_v2_baseline_from_data,
    load_v7_strict_v2_equity_curve as load_v7_strict_v2_equity_curve_from_data,
)
from hermes.domain.backtest import BacktestResult, EquityPoint
from hermes.orchestrator.combinations import COMBINATIONS
from hermes.risk.profit_isolation import (
    ProfitIsolationConfig,
    build_profit_isolation_engine,
)
from hermes.strategies.event_adapter import EventAdapterConfig, EventStrategyAdapter

STRICT_COMBINATION_FILENAME = "Hermes_V07_Combination_Comparison_STRICT.csv"
STRICT_EQUITY_CURVE_FILENAME = "Hermes_V07_Equity_Curve_STRICT.csv"
STRICT_SUMMARY_FILENAME = "Hermes_V07_Strict_Strategy_Summary.json"

STRICT_V2_COMBINATION_FILENAME = "Hermes_V07_Combination_Comparison_STRICT_V2.csv"
STRICT_V2_EQUITY_CURVE_FILENAME = "Hermes_V07_Equity_Curve_STRICT_V2.csv"
STRICT_V2_SUMMARY_FILENAME = "Hermes_V07_Strict_Strategy_V2_Summary.json"
STRICT_V2_ACCOUNT_AUDIT_FILENAME = "Hermes_V07_Strict_V2_Account_Audit.csv"
V7_EXPORTS_SUBDIR = Path("data/processed/v7/exports")
STRICT_EXPORT_SUBDIR = "strict"
STRICT_V2_EXPORT_SUBDIR = "strict_v2"

EXPECTED_V7_STRICT = {
    "V7_E1_ONLY": {"total_trades": 73, "final_equity": 14848.69},
    "V7_E1_E2": {"total_trades": 90, "final_equity": 15565.13},
    "V7_E1_E3": {"total_trades": 107, "final_equity": 17970.51},
    "V7_FULL_E1_E2_E3": {"total_trades": 124, "final_equity": 18758.61},
}
EXPECTED_V7_STRICT_V2 = {
    "V7_E1_ONLY": {
        "total_trades": 73,
        "final_master_equity": 14848.69,
        "final_active_trading_equity": 10403.10,
    },
    "V7_E1_E2": {
        "total_trades": 90,
        "final_master_equity": 15565.13,
        "final_active_trading_equity": 10741.34,
    },
    "V7_E1_E3": {
        "total_trades": 107,
        "final_master_equity": 17970.51,
        "final_active_trading_equity": 12632.35,
    },
    "V7_FULL_E1_E2_E3": {
        "total_trades": 124,
        "final_master_equity": 18758.61,
        "final_active_trading_equity": 13178.62,
    },
}


@dataclass(frozen=True)
class StrictComparison:
    combo: str
    baseline_total_trades: int
    current_total_trades: int
    baseline_final_equity: float
    current_final_equity: float

    @property
    def trade_delta(self) -> int:
        return self.current_total_trades - self.baseline_total_trades

    @property
    def final_equity_delta(self) -> float:
        return round(self.current_final_equity - self.baseline_final_equity, 2)


@dataclass(frozen=True)
class StrictV2Comparison:
    combo: str
    baseline_total_trades: int
    current_total_trades: int
    baseline_final_master_equity: float
    current_final_master_equity: float
    baseline_final_active_trading_equity: float
    current_final_active_trading_equity: float

    @property
    def trade_delta(self) -> int:
        return self.current_total_trades - self.baseline_total_trades

    @property
    def final_master_equity_delta(self) -> float:
        return round(self.current_final_master_equity - self.baseline_final_master_equity, 2)

    @property
    def final_active_trading_equity_delta(self) -> float:
        return round(
            self.current_final_active_trading_equity - self.baseline_final_active_trading_equity,
            2,
        )


@dataclass(frozen=True)
class StrictExportSummary:
    mode: str
    output_dir: Path
    combination_path: Path
    equity_curve_path: Path
    summary_path: Path
    trade_paths: tuple[Path, ...]
    combo_summary: dict[str, dict[str, float | int]]
    full_equity_curve_rows: int
    full_last_equity: float


@dataclass(frozen=True)
class StrictV2ExportSummary:
    mode: str
    output_dir: Path
    combination_path: Path
    equity_curve_path: Path
    summary_path: Path
    account_audit_path: Path
    trade_paths: tuple[Path, ...]
    combo_summary: dict[str, dict[str, Any]]
    full_equity_curve_rows: int
    full_last_master_equity: float
    full_last_active_trading_equity: float


def build_v7_strict_engine() -> ResearchBacktestEngine:
    adapter = EventStrategyAdapter(EventAdapterConfig.for_strict_strategy())
    return ResearchBacktestEngine(event_adapter=adapter)


def run_v7_strict_results(
    project_root: Path | None = None,
    *,
    initial_equity: float = 10_000.0,
) -> dict[str, BacktestResult]:
    return build_v7_strict_engine().run_all(
        load_v7_four_coin_data(project_root),
        initial_equity=initial_equity,
    )


def load_v7_strict_baseline(project_root: Path | None = None) -> dict[str, dict[str, float | int]]:
    return load_v7_strict_baseline_from_data(project_root)


def load_v7_strict_equity_curve(project_root: Path | None = None) -> list[dict[str, Any]]:
    return load_v7_strict_equity_curve_from_data(project_root)


def load_v7_strict_v2_baseline(project_root: Path | None = None) -> dict[str, dict[str, float | int]]:
    return load_v7_strict_v2_baseline_from_data(project_root)


def load_v7_strict_v2_equity_curve(project_root: Path | None = None) -> list[dict[str, Any]]:
    return load_v7_strict_v2_equity_curve_from_data(project_root)


def load_v7_strict_v2_account_audit(project_root: Path | None = None) -> list[dict[str, Any]]:
    return load_v7_strict_v2_account_audit_from_data(project_root)


def run_v7_strict_comparison(
    project_root: Path | None = None,
    *,
    initial_equity: float = 10_000.0,
) -> tuple[dict[str, StrictComparison], int, float]:
    baseline = load_v7_strict_baseline(project_root)
    results = run_v7_strict_results(project_root, initial_equity=initial_equity)
    comparisons: dict[str, StrictComparison] = {}
    for combo, result in results.items():
        comparisons[combo] = StrictComparison(
            combo=combo,
            baseline_total_trades=int(baseline[combo]["total_trades"]),
            current_total_trades=int(result.metrics["total_trades"]),
            baseline_final_equity=float(baseline[combo]["final_equity"]),
            current_final_equity=float(result.metrics["final_equity"]),
        )
    curve = results["V7_FULL_E1_E2_E3"].equity_curve
    return comparisons, len(curve), curve[-1].equity if curve else 0.0


def run_v7_strict_v2_comparison(
    project_root: Path | None = None,
    *,
    initial_equity: float = 10_000.0,
) -> tuple[dict[str, StrictV2Comparison], int, float, float]:
    baseline = load_v7_strict_v2_baseline(project_root)
    projections = build_v7_strict_v2_projection(project_root, initial_equity=initial_equity)
    comparisons: dict[str, StrictV2Comparison] = {}
    for combo, projection in projections.items():
        metrics = projection["metrics"]
        comparisons[combo] = StrictV2Comparison(
            combo=combo,
            baseline_total_trades=int(baseline[combo]["total_trades"]),
            current_total_trades=int(metrics["total_trades"]),
            baseline_final_master_equity=float(baseline[combo]["final_master_equity"]),
            current_final_master_equity=float(metrics["final_master_equity"]),
            baseline_final_active_trading_equity=float(baseline[combo]["final_active_trading_equity"]),
            current_final_active_trading_equity=float(metrics["final_active_trading_equity"]),
        )
    curve = projections["V7_FULL_E1_E2_E3"]["equity_curve"]
    last_master = float(curve[-1]["master_equity"]) if curve else 0.0
    last_active = float(curve[-1]["active_trading_equity"]) if curve else 0.0
    return comparisons, len(curve), last_master, last_active


def write_v7_strict_outputs(
    project_root: Path | None = None,
    *,
    output_dir: Path | None = None,
    initial_equity: float = 10_000.0,
) -> StrictExportSummary:
    root = project_root or Path.cwd()
    destination = output_dir or _default_v7_export_dir(root, STRICT_EXPORT_SUBDIR)
    destination.mkdir(parents=True, exist_ok=True)

    results = run_v7_strict_results(root, initial_equity=initial_equity)
    baseline = load_v7_filled_baseline(root)
    trade_paths = _write_trade_exports(destination, results)
    combination_path = destination / STRICT_COMBINATION_FILENAME
    equity_curve_path = destination / STRICT_EQUITY_CURVE_FILENAME
    summary_path = destination / STRICT_SUMMARY_FILENAME

    _write_combination_export(combination_path, results)
    _write_equity_curve_export(
        equity_curve_path,
        results["V7_FULL_E1_E2_E3"].equity_curve,
    )

    combo_summary: dict[str, dict[str, float | int]] = {}
    for combo in COMBINATIONS:
        result = results[combo]
        combo_summary[combo] = {
            "strict_total_trades": int(result.metrics["total_trades"]),
            "strict_final_equity": float(result.metrics["final_equity"]),
            "filled_total_trades": int(baseline[combo]["total_trades"]),
            "filled_final_equity": float(baseline[combo]["final_equity"]),
            "trade_delta_vs_filled": int(result.metrics["total_trades"]) - int(baseline[combo]["total_trades"]),
            "final_equity_delta_vs_filled": round(
                float(result.metrics["final_equity"]) - float(baseline[combo]["final_equity"]),
                2,
            ),
        }

    full_curve = results["V7_FULL_E1_E2_E3"].equity_curve
    payload = {
        "mode": "strict_strategy",
        "output_dir": str(destination),
        "files": {
            "combination": str(combination_path),
            "equity_curve": str(equity_curve_path),
            "summary": str(summary_path),
            "trades": [str(path) for path in trade_paths],
        },
        "combos": combo_summary,
        "equity_curve": {
            "rows": len(full_curve),
            "last_equity": full_curve[-1].equity if full_curve else 0.0,
        },
    }
    summary_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return StrictExportSummary(
        mode="strict_strategy",
        output_dir=destination,
        combination_path=combination_path,
        equity_curve_path=equity_curve_path,
        summary_path=summary_path,
        trade_paths=trade_paths,
        combo_summary=combo_summary,
        full_equity_curve_rows=len(full_curve),
        full_last_equity=full_curve[-1].equity if full_curve else 0.0,
    )


def write_v7_strict_v2_outputs(
    project_root: Path | None = None,
    *,
    output_dir: Path | None = None,
    initial_equity: float = 10_000.0,
) -> StrictV2ExportSummary:
    root = project_root or Path.cwd()
    destination = output_dir or _default_v7_export_dir(root, STRICT_V2_EXPORT_SUBDIR)
    destination.mkdir(parents=True, exist_ok=True)

    results = run_v7_strict_results(root, initial_equity=initial_equity)
    baseline = load_v7_filled_baseline(root)
    projections = build_v7_strict_v2_projection(
        project_root=root,
        initial_equity=initial_equity,
        results=results,
    )
    trade_paths = _write_trade_exports(destination, results, suffix="STRICT_V2")
    combination_path = destination / STRICT_V2_COMBINATION_FILENAME
    equity_curve_path = destination / STRICT_V2_EQUITY_CURVE_FILENAME
    summary_path = destination / STRICT_V2_SUMMARY_FILENAME
    account_audit_path = destination / STRICT_V2_ACCOUNT_AUDIT_FILENAME

    _write_csv(combination_path, [projections[combo]["metrics"] for combo in COMBINATIONS])
    _write_csv(equity_curve_path, projections["V7_FULL_E1_E2_E3"]["equity_curve"])
    _write_csv(account_audit_path, projections["V7_FULL_E1_E2_E3"]["account_audit"])

    combo_summary: dict[str, dict[str, Any]] = {}
    strict_v1_baseline = load_v7_strict_baseline(root)
    for combo in COMBINATIONS:
        projection = projections[combo]
        metrics = projection["metrics"]
        combo_summary[combo] = {
            "strict_v2_total_trades": int(metrics["total_trades"]),
            "strict_v2_final_master_equity": float(metrics["final_master_equity"]),
            "strict_v2_final_active_trading_equity": float(metrics["final_active_trading_equity"]),
            "strict_v2_master_mdd_pct": float(metrics["master_mdd_pct"]),
            "strict_v2_active_trading_mdd_pct": float(metrics["active_trading_mdd_pct"]),
            "strict_v2_profit_vault_balance": float(metrics["profit_vault_balance"]),
            "strict_v2_cold_reserve_balance": float(metrics["cold_reserve_balance"]),
            "strict_v1_total_trades": int(strict_v1_baseline[combo]["total_trades"]),
            "strict_v1_final_equity": float(strict_v1_baseline[combo]["final_equity"]),
            "filled_total_trades": int(baseline[combo]["total_trades"]),
            "filled_final_equity": float(baseline[combo]["final_equity"]),
            "trade_delta_vs_strict_v1": int(metrics["total_trades"]) - int(strict_v1_baseline[combo]["total_trades"]),
            "final_master_equity_delta_vs_strict_v1": round(
                float(metrics["final_master_equity"]) - float(strict_v1_baseline[combo]["final_equity"]),
                2,
            ),
            "final_active_trading_equity_delta_vs_strict_v1": round(
                float(metrics["final_active_trading_equity"]) - float(strict_v1_baseline[combo]["final_equity"]),
                2,
            ),
            "trade_delta_vs_filled": int(metrics["total_trades"]) - int(baseline[combo]["total_trades"]),
            "final_master_equity_delta_vs_filled": round(
                float(metrics["final_master_equity"]) - float(baseline[combo]["final_equity"]),
                2,
            ),
            "final_active_trading_equity_delta_vs_filled": round(
                float(metrics["final_active_trading_equity"]) - float(baseline[combo]["final_equity"]),
                2,
            ),
        }

    full_curve = projections["V7_FULL_E1_E2_E3"]["equity_curve"]
    payload = {
        "mode": "strict_strategy_v2",
        "result_chain_version": "strict_v2",
        "profit_isolation_enabled": True,
        "output_dir": str(destination),
        "strict_v1_reference": {
            "combination": STRICT_COMBINATION_FILENAME,
            "equity_curve": STRICT_EQUITY_CURVE_FILENAME,
            "summary": STRICT_SUMMARY_FILENAME,
            "expected_baseline": EXPECTED_V7_STRICT,
        },
        "files": {
            "combination": str(combination_path),
            "equity_curve": str(equity_curve_path),
            "summary": str(summary_path),
            "account_audit": str(account_audit_path),
            "trades": [str(path) for path in trade_paths],
        },
        "strict_v2_summary": combo_summary,
        "differences_vs_strict_v1": {
            combo: {
                "trade_delta": summary["trade_delta_vs_strict_v1"],
                "final_master_equity_delta": summary["final_master_equity_delta_vs_strict_v1"],
                "final_active_trading_equity_delta": summary["final_active_trading_equity_delta_vs_strict_v1"],
            }
            for combo, summary in combo_summary.items()
        },
        "differences_vs_filled": {
            combo: {
                "trade_delta": summary["trade_delta_vs_filled"],
                "final_master_equity_delta": summary["final_master_equity_delta_vs_filled"],
                "final_active_trading_equity_delta": summary["final_active_trading_equity_delta_vs_filled"],
            }
            for combo, summary in combo_summary.items()
        },
        "equity_curve": {
            "rows": len(full_curve),
            "last_master_equity": float(full_curve[-1]["master_equity"]) if full_curve else 0.0,
            "last_active_trading_equity": float(full_curve[-1]["active_trading_equity"]) if full_curve else 0.0,
        },
    }
    summary_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return StrictV2ExportSummary(
        mode="strict_strategy_v2",
        output_dir=destination,
        combination_path=combination_path,
        equity_curve_path=equity_curve_path,
        summary_path=summary_path,
        account_audit_path=account_audit_path,
        trade_paths=trade_paths,
        combo_summary=combo_summary,
        full_equity_curve_rows=len(full_curve),
        full_last_master_equity=float(full_curve[-1]["master_equity"]) if full_curve else 0.0,
        full_last_active_trading_equity=float(full_curve[-1]["active_trading_equity"]) if full_curve else 0.0,
    )


def build_v7_strict_v2_projection(
    project_root: Path | None = None,
    *,
    initial_equity: float = 10_000.0,
    results: dict[str, BacktestResult] | None = None,
) -> dict[str, dict[str, Any]]:
    strict_results = results or run_v7_strict_results(project_root, initial_equity=initial_equity)
    cfg = ProfitIsolationConfig.for_strict_strategy()
    return {
        combo: _build_strict_v2_projection_for_result(
            strict_results[combo],
            initial_equity=initial_equity,
            cfg=cfg,
        )
        for combo in COMBINATIONS
    }


def _write_trade_exports(
    output_dir: Path,
    results: dict[str, BacktestResult],
    *,
    suffix: str = "STRICT",
) -> tuple[Path, ...]:
    paths: list[Path] = []
    for combo in COMBINATIONS:
        result = results[combo]
        path = output_dir / f"{combo.replace('V7_', 'Hermes_V07_')}_Trades_{suffix}.csv"
        rows = [
            {
                "event_id": trade.event_id,
                "coin": trade.coin,
                "trigger_type": trade.trigger_type,
                "entry_date": trade.entry_date,
                "exit_date": trade.exit_date,
                "entry_price": trade.entry_price,
                "exit_price": trade.exit_price,
                "qty": trade.qty,
                "notional": trade.notional,
                "pnl": trade.pnl,
                "fee": trade.fee,
                "hold_days": trade.hold_days,
                "exit_reason": trade.exit_reason,
            }
            for trade in result.trades
        ]
        _write_csv(path, rows)
        paths.append(path)
    return tuple(paths)


def _write_combination_export(path: Path, results: dict[str, BacktestResult]) -> None:
    rows = [results[combo].metrics for combo in COMBINATIONS]
    _write_csv(path, rows)


def _write_equity_curve_export(path: Path, curve: tuple[EquityPoint, ...]) -> None:
    rows = [
        {
            "date": point.date,
            "equity": point.equity,
            "cash": point.cash,
        }
        for point in curve
    ]
    _write_csv(path, rows)


def _build_strict_v2_projection_for_result(
    result: BacktestResult,
    *,
    initial_equity: float,
    cfg: ProfitIsolationConfig,
) -> dict[str, Any]:
    engine = build_profit_isolation_engine(initial_equity, cfg)
    first_date = result.equity_curve[0].date if result.equity_curve else ""
    snapshots = [_build_profit_snapshot(engine, first_date, "init", "", "", 0.0, 0.0, 0.0)]
    account_audit: list[dict[str, Any]] = []

    for trade in sorted(result.trades, key=lambda item: (item.exit_date, item.event_id)):
        engine.apply_trade_pnl(float(trade.pnl))
        extracted_on_exit = engine.extract_on_exit(
            max(float(trade.pnl), 0.0),
            _normalize_profit_isolation_exit_reason(trade.exit_reason),
        )
        extracted_at_account_level = engine.account_level_extract()
        snapshot = _build_profit_snapshot(
            engine,
            trade.exit_date,
            trade.exit_reason,
            trade.event_id,
            trade.coin,
            float(trade.pnl),
            extracted_on_exit,
            extracted_at_account_level,
        )
        snapshots.append(snapshot)
        account_audit.append(snapshot)

    equity_curve_rows = _project_strict_v2_equity_curve(result.equity_curve, snapshots)
    final_row = equity_curve_rows[-1] if equity_curve_rows else {
        "master_equity": round(initial_equity, 2),
        "active_trading_equity": round(initial_equity, 2),
        "profit_vault_balance": 0.0,
        "cold_reserve_balance": 0.0,
    }
    metrics = {
        **result.metrics,
        "final_equity": round(float(final_row["master_equity"]), 2),
        "final_master_equity": round(float(final_row["master_equity"]), 2),
        "final_active_trading_equity": round(float(final_row["active_trading_equity"]), 2),
        "master_mdd_pct": round(_curve_mdd([float(row["master_equity"]) for row in equity_curve_rows]), 4),
        "active_trading_mdd_pct": round(_curve_mdd([float(row["active_trading_equity"]) for row in equity_curve_rows]), 4),
        "profit_vault_balance": round(float(final_row["profit_vault_balance"]), 2),
        "cold_reserve_balance": round(float(final_row["cold_reserve_balance"]), 2),
        "extracted_profit_total": round(float(snapshots[-1]["extracted_profit_total"]), 2),
        "profit_protected_from_drawdown": round(
            float(final_row["profit_vault_balance"]) + float(final_row["cold_reserve_balance"]),
            2,
        ),
        "result_chain_version": "strict_v2",
        "profit_isolation_enabled": True,
        "profit_isolation_trace_source": cfg.trace_source,
        "profit_isolation_trace_runner": cfg.trace_runner,
    }
    return {
        "metrics": metrics,
        "equity_curve": equity_curve_rows,
        "account_audit": account_audit,
    }


def _build_profit_snapshot(
    engine: Any,
    date: str,
    event: str,
    event_id: str,
    coin: str,
    pnl: float,
    extracted_on_exit: float,
    extracted_at_account_level: float,
) -> dict[str, Any]:
    summary = engine.summary()
    snapshot_master_equity = float(summary["master_equity"])
    active_trading_equity = float(summary["active_trading_equity"])
    profit_vault_balance = float(summary["profit_vault_balance"])
    cold_reserve_balance = float(summary["cold_reserve_balance"])
    return {
        "date": date,
        "event": event,
        "event_id": event_id,
        "coin": coin,
        "pnl": round(pnl, 2),
        "master_equity": round(snapshot_master_equity, 2),
        "active_trading_equity": round(active_trading_equity, 2),
        "trend_core_balance": round(engine.acc.get("trend_core", 0.0), 2),
        "profit_vault_balance": round(profit_vault_balance, 2),
        "cold_reserve_balance": round(cold_reserve_balance, 2),
        "extracted_profit_total": round(float(summary["extracted_profit_total"]), 2),
        "extracted_on_exit": round(extracted_on_exit, 2),
        "extracted_at_account_level": round(extracted_at_account_level, 2),
        "profit_protected_from_drawdown": round(float(summary["profit_protected_from_drawdown"]), 2),
        "_active_ratio": active_trading_equity / snapshot_master_equity if snapshot_master_equity > 0 else 0.0,
        "_profit_vault_ratio": profit_vault_balance / snapshot_master_equity if snapshot_master_equity > 0 else 0.0,
        "_cold_reserve_ratio": cold_reserve_balance / snapshot_master_equity if snapshot_master_equity > 0 else 0.0,
    }


def _project_strict_v2_equity_curve(
    curve: tuple[EquityPoint, ...],
    snapshots: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if not curve:
        return []
    projected_rows: list[dict[str, Any]] = []
    snapshot_index = 0
    current_snapshot = snapshots[0]
    for point in curve:
        while snapshot_index + 1 < len(snapshots) and snapshots[snapshot_index + 1]["date"] <= point.date:
            snapshot_index += 1
            current_snapshot = snapshots[snapshot_index]
        master_equity = round(float(point.equity), 2)
        active_trading_equity = round(master_equity * float(current_snapshot["_active_ratio"]), 2)
        profit_vault_balance = round(master_equity * float(current_snapshot["_profit_vault_ratio"]), 2)
        cold_reserve_balance = round(master_equity * float(current_snapshot["_cold_reserve_ratio"]), 2)
        projected_rows.append(
            {
                "date": point.date,
                "equity": master_equity,
                "master_equity": master_equity,
                "active_trading_equity": active_trading_equity,
                "cash": round(float(point.cash), 2),
                "profit_vault_balance": profit_vault_balance,
                "cold_reserve_balance": cold_reserve_balance,
            }
        )
    return projected_rows


def _normalize_profit_isolation_exit_reason(exit_reason: str) -> str:
    if exit_reason in {"TP2", "TP3", "moonbag", "backtest_end"}:
        return exit_reason
    return "none"


def _curve_mdd(values: list[float]) -> float:
    if not values:
        return 0.0
    peak = values[0]
    max_drawdown = 0.0
    for value in values:
        peak = max(peak, value)
        if peak > 0:
            max_drawdown = min(max_drawdown, value / peak - 1.0)
    return max_drawdown


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    sanitized_rows = [{key: value for key, value in row.items() if not key.startswith("_")} for row in rows]
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(sanitized_rows[0].keys()))
        writer.writeheader()
        writer.writerows(sanitized_rows)


def _default_v7_export_dir(project_root: Path, mode_subdir: str) -> Path:
    return project_root / V7_EXPORTS_SUBDIR / mode_subdir
