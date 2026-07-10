from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from hermes.backtest import v7_strict
from hermes.orchestrator.combinations import COMBINATIONS


def _build_fake_result(final_equity: float) -> SimpleNamespace:
    return SimpleNamespace(
        metrics={
            "total_trades": 1,
            "final_equity": final_equity,
        },
        trades=(),
        equity_curve=(
            SimpleNamespace(date="2024-01-01", equity=10_000.0, cash=10_000.0),
            SimpleNamespace(date="2024-01-02", equity=final_equity, cash=final_equity),
        ),
    )


def _build_fake_results() -> dict[str, SimpleNamespace]:
    return {combo: _build_fake_result(10_100.0) for combo in COMBINATIONS}


def _build_fake_projection() -> dict[str, dict[str, object]]:
    projection: dict[str, dict[str, object]] = {}
    for combo in COMBINATIONS:
        projection[combo] = {
            "metrics": {
                "total_trades": 1,
                "final_master_equity": 10_100.0,
                "final_active_trading_equity": 9_900.0,
                "master_mdd_pct": -0.01,
                "active_trading_mdd_pct": -0.02,
                "profit_vault_balance": 100.0,
                "cold_reserve_balance": 50.0,
            },
            "equity_curve": [
                {
                    "date": "2024-01-01",
                    "master_equity": 10_000.0,
                    "active_trading_equity": 10_000.0,
                    "cash": 10_000.0,
                    "profit_vault_balance": 0.0,
                    "cold_reserve_balance": 0.0,
                },
                {
                    "date": "2024-01-02",
                    "master_equity": 10_100.0,
                    "active_trading_equity": 9_900.0,
                    "cash": 10_100.0,
                    "profit_vault_balance": 100.0,
                    "cold_reserve_balance": 50.0,
                },
            ],
            "account_audit": [
                {
                    "date": "2024-01-02",
                    "event": "backtest_end",
                    "extracted_profit_total": 100.0,
                }
            ],
        }
    return projection


def test_write_v7_strict_outputs_defaults_to_main_system_exports_dir(
    monkeypatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(v7_strict, "run_v7_strict_results", lambda root, initial_equity=10_000.0: _build_fake_results())
    monkeypatch.setattr(
        v7_strict,
        "load_v7_filled_baseline",
        lambda root: {
            combo: {"total_trades": 1, "final_equity": 10_000.0}
            for combo in COMBINATIONS
        },
    )

    summary = v7_strict.write_v7_strict_outputs(project_root=tmp_path)

    expected_dir = tmp_path / "data" / "processed" / "v7" / "exports" / "strict"
    assert summary.output_dir == expected_dir
    assert summary.combination_path.parent == expected_dir
    assert summary.equity_curve_path.parent == expected_dir
    assert summary.summary_path.parent == expected_dir
    assert expected_dir.exists()


def test_write_v7_strict_v2_outputs_defaults_to_main_system_exports_dir(
    monkeypatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(v7_strict, "run_v7_strict_results", lambda root, initial_equity=10_000.0: _build_fake_results())
    monkeypatch.setattr(
        v7_strict,
        "load_v7_filled_baseline",
        lambda root: {
            combo: {"total_trades": 1, "final_equity": 10_000.0}
            for combo in COMBINATIONS
        },
    )
    monkeypatch.setattr(
        v7_strict,
        "load_v7_strict_baseline",
        lambda root: {
            combo: {"total_trades": 1, "final_equity": 10_050.0}
            for combo in COMBINATIONS
        },
    )
    monkeypatch.setattr(
        v7_strict,
        "build_v7_strict_v2_projection",
        lambda project_root=None, initial_equity=10_000.0, results=None: _build_fake_projection(),
    )

    summary = v7_strict.write_v7_strict_v2_outputs(project_root=tmp_path)

    expected_dir = tmp_path / "data" / "processed" / "v7" / "exports" / "strict_v2"
    assert summary.output_dir == expected_dir
    assert summary.combination_path.parent == expected_dir
    assert summary.equity_curve_path.parent == expected_dir
    assert summary.summary_path.parent == expected_dir
    assert summary.account_audit_path.parent == expected_dir
    assert expected_dir.exists()
