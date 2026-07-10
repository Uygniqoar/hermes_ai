"""Reader abstractions for historical market data sources."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TypedDict


class DailyBarSeries(TypedDict):
    dates: list[str]
    open: list[float]
    high: list[float]
    low: list[float]
    close: list[float]
    dvol: list[float]


HistoricalDataset = dict[str, DailyBarSeries]


class HistoricalDataReader(Protocol):
    """Abstract reader for research/backtest-compatible historical datasets."""

    def read(self) -> HistoricalDataset:
        """Load a full historical dataset into the canonical in-memory shape."""


@dataclass(frozen=True)
class CSVDirectoryReader:
    """Read symbol CSV files from one directory into the canonical dataset shape."""

    data_dir: Path
    symbols: tuple[str, ...]
    volume_field_priority: tuple[str, ...] = ("dollar_volume", "volume")

    def read(self) -> HistoricalDataset:
        dataset: HistoricalDataset = {}
        for symbol in self.symbols:
            path = self.data_dir / f"{symbol}.csv"
            with path.open(newline="", encoding="utf-8-sig") as handle:
                rows = list(csv.DictReader(handle))
            dataset[symbol] = {
                "dates": [row["date"] for row in rows],
                "open": [float(row["open"]) for row in rows],
                "high": [float(row["high"]) for row in rows],
                "low": [float(row["low"]) for row in rows],
                "close": [float(row["close"]) for row in rows],
                "dvol": [self._resolve_volume(row) for row in rows],
            }
        return dataset

    def _resolve_volume(self, row: dict[str, str]) -> float:
        for field in self.volume_field_priority:
            value = row.get(field)
            if value not in (None, ""):
                return float(value)
        return 0.0
