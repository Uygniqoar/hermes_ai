"""Profit isolation engine migrated from V6/V7 research logic."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

V7_PROFIT_ISOLATION_TRACE_SOURCE = "量化/分工交付文件/v7/hermes_v06_profit_isolation.py"
V7_PROFIT_ISOLATION_TRACE_RUNNER = "量化/分工交付文件/v7/hermes_v07_strategy.py"
V7_PROFIT_ISOLATION_RESULT_CHAIN_STATUS = "defined_in_strategy_not_used_by_run_v7_full_backtest"
STRICT_STRATEGY_STAGE = "stage2_result_chain_candidate"
STRICT_STRATEGY_PROFIT_ALLOWED_ACTIONS = (
    "preserve_v7_seven_account_model",
    "preserve_v7_strategy_factory_shape",
    "prepare_strict_result_chain_integration",
    "add_strict_profit_isolation_audit_outputs",
)
STRICT_STRATEGY_PROFIT_FORBIDDEN_ACTIONS = (
    "change_v7_baseline_compat_results",
    "bind_profit_isolation_to_run_v7_full_backtest_without_new_baseline",
    "replace_strict_v1_liquidity_gate_baseline_without_phase2_acceptance",
    "expand_to_live_execution_path",
)


class ProfitIsolationMode(str, Enum):
    V7_BASELINE_COMPAT = "v7_baseline_compat"
    STRICT_STRATEGY = "strict_strategy"


@dataclass(frozen=True)
class ProfitIsolationConfig:
    mode: ProfitIsolationMode = ProfitIsolationMode.V7_BASELINE_COMPAT
    trend_core_ratio: float = 0.70
    risk_buffer_ratio: float = 0.10
    profit_vault_ratio: float = 0.05
    cold_reserve_ratio: float = 0.05
    option_bucket_ratio: float = 0.05
    cash_ratio: float = 0.05
    bind_to_v7_runner_results: bool = False
    allow_live_capital_path: bool = False
    trace_source: str = V7_PROFIT_ISOLATION_TRACE_SOURCE
    trace_runner: str = V7_PROFIT_ISOLATION_TRACE_RUNNER
    trace_result_chain_status: str = V7_PROFIT_ISOLATION_RESULT_CHAIN_STATUS
    strict_strategy_stage: str = STRICT_STRATEGY_STAGE
    strict_strategy_allowed_actions: tuple[str, ...] = STRICT_STRATEGY_PROFIT_ALLOWED_ACTIONS
    strict_strategy_forbidden_actions: tuple[str, ...] = STRICT_STRATEGY_PROFIT_FORBIDDEN_ACTIONS

    @classmethod
    def for_v7_baseline(cls) -> "ProfitIsolationConfig":
        return cls(mode=ProfitIsolationMode.V7_BASELINE_COMPAT)

    @classmethod
    def for_strict_strategy(cls) -> "ProfitIsolationConfig":
        return cls(mode=ProfitIsolationMode.STRICT_STRATEGY)


@dataclass
class ExtractionRules:
    tp2_extract: float = 0.30
    tp3_extract: float = 0.50
    moonbag_extract: float = 0.60
    backtest_end_extract: float = 0.30
    core_gt5_extract: float = 0.30
    core_gt10_extract: float = 0.50
    core_gt20_extract: float = 0.70
    portfolio_newhigh5_extract: float = 0.30
    portfolio_newhigh10_extract: float = 0.50
    monthly_gt8_lock_cold: float = 0.40
    dd_stop_vault_refill_pct: float = 0.10
    capital_preservation_dd_pct: float = 0.15


class ProfitIsolationEngine:
    def __init__(self, alloc: dict[str, float], rules: ExtractionRules | None = None):
        self.acc = dict(alloc)
        self.rules = rules or ExtractionRules()
        self.initial_core = self.acc.get("trend_core", 0.0)
        self.extracted_total = 0.0
        self.master_curve: list[float] = [self.master_equity()]
        self.active_curve: list[float] = [self.active_trading_equity()]
        self.core_peak = self.acc.get("trend_core", 0.0)
        self.master_peak = self.master_equity()

    def active_trading_equity(self) -> float:
        return self.acc.get("trend_core", 0.0)

    def master_equity(self) -> float:
        return sum(self.acc.values())

    def apply_trade_pnl(self, pnl: float) -> None:
        self.acc["trend_core"] = self.acc.get("trend_core", 0.0) + pnl
        self._mark()

    def extract_on_exit(self, realized_profit: float, kind: str) -> float:
        if realized_profit <= 0:
            self._mark()
            return 0.0
        ratio = {
            "TP2": self.rules.tp2_extract,
            "TP3": self.rules.tp3_extract,
            "moonbag": self.rules.moonbag_extract,
            "backtest_end": self.rules.backtest_end_extract,
        }.get(kind, 0.0)
        amount = realized_profit * ratio
        amount = min(amount, self.acc.get("trend_core", 0.0))
        self.acc["trend_core"] -= amount
        self.acc["profit_vault"] = self.acc.get("profit_vault", 0.0) + amount
        self.extracted_total += amount
        self._mark()
        return amount

    def account_level_extract(self) -> float:
        core = self.acc.get("trend_core", 0.0)
        gain = core - self.initial_core
        if gain <= 0:
            return 0.0
        ratio = core / self.initial_core - 1.0
        if ratio > 0.20:
            extract_ratio = self.rules.core_gt20_extract
        elif ratio > 0.10:
            extract_ratio = self.rules.core_gt10_extract
        elif ratio > 0.05:
            extract_ratio = self.rules.core_gt5_extract
        else:
            return 0.0
        amount = gain * extract_ratio
        amount = min(amount, self.acc.get("trend_core", 0.0))
        self.acc["trend_core"] -= amount
        self.acc["profit_vault"] = self.acc.get("profit_vault", 0.0) + amount
        self.extracted_total += amount
        self.initial_core = self.acc["trend_core"]
        self._mark()
        return amount

    def month_end_lock(self, monthly_profit_pct: float) -> None:
        if monthly_profit_pct > 0.08:
            move = self.acc.get("profit_vault", 0.0) * self.rules.monthly_gt8_lock_cold
            self.acc["profit_vault"] -= move
            self.acc["cold_reserve"] = self.acc.get("cold_reserve", 0.0) + move
            self._mark()

    def _mark(self) -> None:
        self.master_curve.append(self.master_equity())
        self.active_curve.append(self.active_trading_equity())
        self.core_peak = max(self.core_peak, self.acc.get("trend_core", 0.0))
        self.master_peak = max(self.master_peak, self.master_equity())

    @staticmethod
    def _mdd_pct(curve: list[float]) -> float:
        peak = curve[0]
        max_drawdown = 0.0
        for value in curve:
            peak = max(peak, value)
            if peak > 0:
                max_drawdown = min(max_drawdown, value / peak - 1.0)
        return max_drawdown

    def summary(self) -> dict[str, float]:
        return {
            "master_equity": self.master_equity(),
            "active_trading_equity": self.active_trading_equity(),
            "profit_vault_balance": self.acc.get("profit_vault", 0.0),
            "cold_reserve_balance": self.acc.get("cold_reserve", 0.0),
            "extracted_profit_total": self.extracted_total,
            "master_mdd_pct": self._mdd_pct(self.master_curve),
            "active_trading_mdd_pct": self._mdd_pct(self.active_curve),
            "profit_protected_from_drawdown": self.acc.get("profit_vault", 0.0)
            + self.acc.get("cold_reserve", 0.0),
        }


def build_profit_isolation_engine(
    initial_capital: float,
    cfg: ProfitIsolationConfig | None = None,
) -> ProfitIsolationEngine:
    cfg = cfg or ProfitIsolationConfig.for_v7_baseline()
    alloc = {
        "trend_core": initial_capital * cfg.trend_core_ratio,
        "risk_buffer": initial_capital * cfg.risk_buffer_ratio,
        "profit_vault": initial_capital * cfg.profit_vault_ratio,
        "cold_reserve": initial_capital * cfg.cold_reserve_ratio,
        "option_bucket": initial_capital * cfg.option_bucket_ratio,
        "cash": initial_capital * cfg.cash_ratio,
    }
    return ProfitIsolationEngine(alloc, ExtractionRules())
