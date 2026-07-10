"""V7-specific historical data source helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from hermes.data.reader import CSVDirectoryReader, HistoricalDataset
from hermes.data.replay import ReaderReplaySource

V7_DEFAULT_SYMBOLS = ("BTC", "ETH", "SOL", "RNDR")
V7_RAW_DATA_SUBDIR = Path("data/raw/v7/four_coin_daily")
V7_PROCESSED_SUBDIR = Path("data/processed/v7")


def _workspace_root(project_root: Path | None = None) -> Path:
    return project_root or Path.cwd()


def find_v7_data_dir(project_root: Path | None = None) -> Path:
    return _workspace_root(project_root) / V7_RAW_DATA_SUBDIR


def find_v7_dir(project_root: Path | None = None) -> Path:
    """Return the V7 processed-resource root inside the main system."""

    return _workspace_root(project_root) / V7_PROCESSED_SUBDIR


@dataclass(frozen=True)
class V7FourCoinCSVReader:
    """Reader for the current V7 four-coin daily research dataset."""

    project_root: Path | None = None

    def read(self) -> HistoricalDataset:
        data_dir = find_v7_data_dir(self.project_root)
        return CSVDirectoryReader(
            data_dir=data_dir,
            symbols=V7_DEFAULT_SYMBOLS,
        ).read()


def build_v7_four_coin_replay_source(project_root: Path | None = None) -> ReaderReplaySource:
    return ReaderReplaySource(reader=V7FourCoinCSVReader(project_root=project_root))
