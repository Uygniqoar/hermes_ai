"""Replay abstractions for historical datasets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from hermes.data.reader import HistoricalDataReader, HistoricalDataset


class ReplaySource(Protocol):
    """Abstract replay source that exposes a historical dataset for one run."""

    def load(self) -> HistoricalDataset:
        """Return a dataset ready for backtest/replay consumption."""


@dataclass(frozen=True)
class ReaderReplaySource:
    """Minimal replay wrapper around a historical reader."""

    reader: HistoricalDataReader

    def load(self) -> HistoricalDataset:
        return self.reader.read()
