from __future__ import annotations

from pathlib import Path

from hermes.data import CSVDirectoryReader, ReaderReplaySource, V7ArtifactReader, V7FourCoinCSVReader


def _write_symbol_csv(path: Path, *, use_dollar_volume: bool) -> None:
    if use_dollar_volume:
        path.write_text(
            "date,open,high,low,close,dollar_volume\n"
            "2024-01-01,10,11,9,10.5,1000\n"
            "2024-01-02,10.5,12,10,11.5,1200\n",
            encoding="utf-8",
        )
    else:
        path.write_text(
            "date,open,high,low,close,volume\n"
            "2024-01-01,10,11,9,10.5,100\n"
            "2024-01-02,10.5,12,10,11.5,120\n",
            encoding="utf-8",
        )


def test_csv_directory_reader_reads_canonical_shape() -> None:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write_symbol_csv(root / "BTC.csv", use_dollar_volume=True)
        _write_symbol_csv(root / "ETH.csv", use_dollar_volume=False)

        dataset = CSVDirectoryReader(
            data_dir=root,
            symbols=("BTC", "ETH"),
        ).read()

        assert tuple(dataset.keys()) == ("BTC", "ETH")
        assert dataset["BTC"]["dates"] == ["2024-01-01", "2024-01-02"]
        assert dataset["BTC"]["open"] == [10.0, 10.5]
        assert dataset["BTC"]["dvol"] == [1000.0, 1200.0]
        assert dataset["ETH"]["dvol"] == [100.0, 120.0]


def test_v7_four_coin_reader_and_replay_source_load_dataset() -> None:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        data_dir = root / "data" / "raw" / "v7" / "four_coin_daily"
        data_dir.mkdir(parents=True)

        for symbol in ("BTC", "ETH", "SOL", "RNDR"):
            _write_symbol_csv(data_dir / f"{symbol}.csv", use_dollar_volume=True)

        reader = V7FourCoinCSVReader(project_root=root)
        replay = ReaderReplaySource(reader=reader)
        dataset = replay.load()

        assert tuple(dataset.keys()) == ("BTC", "ETH", "SOL", "RNDR")
        assert dataset["SOL"]["close"][-1] == 11.5
        assert dataset["RNDR"]["dvol"][0] == 1000.0


def test_v7_artifact_reader_loads_rows_and_combo_baseline() -> None:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        filled_dir = root / "data" / "processed" / "v7" / "artifacts" / "filled"
        strict_v2_dir = root / "data" / "processed" / "v7" / "artifacts" / "strict_v2"
        filled_dir.mkdir(parents=True)
        strict_v2_dir.mkdir(parents=True)
        (filled_dir / "Hermes_V07_Combination_Comparison_FILLED.csv").write_text(
            "combo,total_trades,final_equity\n"
            "V7_FULL_E1_E2_E3,167,34665.18\n",
            encoding="utf-8",
        )
        (strict_v2_dir / "Hermes_V07_Strict_V2_Account_Audit.csv").write_text(
            "date,event,master_equity\n"
            "2024-01-01,init,10000\n",
            encoding="utf-8",
        )

        reader = V7ArtifactReader(project_root=root)
        baseline = reader.load_combo_baseline(
            "Hermes_V07_Combination_Comparison_FILLED.csv",
            subdir="filled",
            field_parsers={"total_trades": int, "final_equity": float},
        )
        rows = reader.load_csv_rows("Hermes_V07_Strict_V2_Account_Audit.csv", subdir="strict_v2")

        assert baseline["V7_FULL_E1_E2_E3"]["total_trades"] == 167
        assert baseline["V7_FULL_E1_E2_E3"]["final_equity"] == 34665.18
        assert rows == [{"date": "2024-01-01", "event": "init", "master_equity": "10000"}]
