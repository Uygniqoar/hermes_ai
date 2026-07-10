"""Utilities for reproducing the V7 `_FILLED` baseline inside the main system."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hermes.backtest.engine import ResearchBacktestEngine
from hermes.data import (
    build_v7_four_coin_replay_source,
    load_v7_filled_baseline as load_v7_filled_baseline_from_data,
    load_v7_filled_equity_curve as load_v7_filled_equity_curve_from_data,
)
from hermes.strategies.event_adapter import EventAdapterConfig, EventStrategyAdapter

EXPECTED_V7_FILLED = {
    "V7_E1_ONLY": {"total_trades": 101, "final_equity": 24379.02},
    "V7_E1_E2": {"total_trades": 125, "final_equity": 27243.28},
    "V7_E1_E3": {"total_trades": 143, "final_equity": 31144.10},
    "V7_FULL_E1_E2_E3": {"total_trades": 167, "final_equity": 34665.18},
}


@dataclass(frozen=True)
class BaselineComparison:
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


def load_v7_four_coin_data(project_root: Path | None = None) -> dict[str, dict[str, list[float] | list[str]]]:
    return build_v7_four_coin_replay_source(project_root).load()


def load_v7_filled_baseline(project_root: Path | None = None) -> dict[str, dict[str, float | int]]:
    return load_v7_filled_baseline_from_data(project_root)


def load_v7_filled_equity_curve(project_root: Path | None = None) -> list[dict[str, Any]]:
    return load_v7_filled_equity_curve_from_data(project_root)


def build_v7_baseline_engine() -> ResearchBacktestEngine:
    adapter = EventStrategyAdapter(EventAdapterConfig.for_v7_baseline())
    return ResearchBacktestEngine(event_adapter=adapter)


def run_v7_baseline_comparison(
    project_root: Path | None = None,
    *,
    initial_equity: float = 10_000.0,
) -> tuple[dict[str, BaselineComparison], int, float]:
    baseline = load_v7_filled_baseline(project_root)
    results = build_v7_baseline_engine().run_all(
        load_v7_four_coin_data(project_root),
        initial_equity=initial_equity,
    )
    comparisons: dict[str, BaselineComparison] = {}
    for combo, result in results.items():
        comparisons[combo] = BaselineComparison(
            combo=combo,
            baseline_total_trades=int(baseline[combo]["total_trades"]),
            current_total_trades=int(result.metrics["total_trades"]),
            baseline_final_equity=float(baseline[combo]["final_equity"]),
            current_final_equity=float(result.metrics["final_equity"]),
        )
    curve = results["V7_FULL_E1_E2_E3"].equity_curve
    return comparisons, len(curve), curve[-1].equity if curve else 0.0
