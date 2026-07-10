"""Artifact readers for V7 baseline/strict result files."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from hermes.data.v7_sources import find_v7_dir

FieldParser = Callable[[str], Any]
FILLED_ARTIFACT_SUBDIR = "filled"
STRICT_ARTIFACT_SUBDIR = "strict"
STRICT_V2_ARTIFACT_SUBDIR = "strict_v2"


@dataclass(frozen=True)
class V7ArtifactReader:
    """Reader for current V7 result and audit artifacts under the main-system resources."""

    project_root: Path | None = None

    @property
    def v7_dir(self) -> Path:
        return find_v7_dir(self.project_root)

    @property
    def artifacts_dir(self) -> Path:
        return self.v7_dir / "artifacts"

    def load_csv_rows(self, filename: str, *, subdir: str) -> list[dict[str, Any]]:
        path = self.artifacts_dir / subdir / filename
        with path.open(newline="", encoding="utf-8-sig") as handle:
            return list(csv.DictReader(handle))

    def load_combo_baseline(
        self,
        filename: str,
        *,
        subdir: str,
        field_parsers: dict[str, FieldParser],
    ) -> dict[str, dict[str, Any]]:
        baseline: dict[str, dict[str, Any]] = {}
        for row in self.load_csv_rows(filename, subdir=subdir):
            baseline[row["combo"]] = {
                field: parser(row[field])
                for field, parser in field_parsers.items()
            }
        return baseline


def load_v7_filled_baseline(project_root: Path | None = None) -> dict[str, dict[str, float | int]]:
    return V7ArtifactReader(project_root).load_combo_baseline(
        "Hermes_V07_Combination_Comparison_FILLED.csv",
        subdir=FILLED_ARTIFACT_SUBDIR,
        field_parsers={
            "total_trades": int,
            "final_equity": float,
        },
    )


def load_v7_filled_equity_curve(project_root: Path | None = None) -> list[dict[str, Any]]:
    return V7ArtifactReader(project_root).load_csv_rows(
        "Hermes_V07_Equity_Curve_FILLED.csv",
        subdir=FILLED_ARTIFACT_SUBDIR,
    )


def load_v7_strict_baseline(project_root: Path | None = None) -> dict[str, dict[str, float | int]]:
    return V7ArtifactReader(project_root).load_combo_baseline(
        "Hermes_V07_Combination_Comparison_STRICT.csv",
        subdir=STRICT_ARTIFACT_SUBDIR,
        field_parsers={
            "total_trades": int,
            "final_equity": float,
        },
    )


def load_v7_strict_equity_curve(project_root: Path | None = None) -> list[dict[str, Any]]:
    return V7ArtifactReader(project_root).load_csv_rows(
        "Hermes_V07_Equity_Curve_STRICT.csv",
        subdir=STRICT_ARTIFACT_SUBDIR,
    )


def load_v7_strict_v2_baseline(project_root: Path | None = None) -> dict[str, dict[str, float | int]]:
    return V7ArtifactReader(project_root).load_combo_baseline(
        "Hermes_V07_Combination_Comparison_STRICT_V2.csv",
        subdir=STRICT_V2_ARTIFACT_SUBDIR,
        field_parsers={
            "total_trades": int,
            "final_master_equity": float,
            "final_active_trading_equity": float,
        },
    )


def load_v7_strict_v2_equity_curve(project_root: Path | None = None) -> list[dict[str, Any]]:
    return V7ArtifactReader(project_root).load_csv_rows(
        "Hermes_V07_Equity_Curve_STRICT_V2.csv",
        subdir=STRICT_V2_ARTIFACT_SUBDIR,
    )


def load_v7_strict_v2_account_audit(project_root: Path | None = None) -> list[dict[str, Any]]:
    return V7ArtifactReader(project_root).load_csv_rows(
        "Hermes_V07_Strict_V2_Account_Audit.csv",
        subdir=STRICT_V2_ARTIFACT_SUBDIR,
    )
