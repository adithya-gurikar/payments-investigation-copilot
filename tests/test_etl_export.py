import csv
from pathlib import Path

import pytest

from scripts.etl import settings
from scripts.etl.export import COLUMNS, CsvExport, export_path
from scripts.etl.transform import process_chunk
from tests.etl_rows import CARD, raw_row

SALT = "test-salt"


def loadable_rows():
    return process_chunk([
        raw_row(trans_num="a"),
        raw_row(trans_num="b", merchant="fraud_Other, Inc", is_fraud="1"),
    ], SALT).loadable


def test_writes_header_and_rows(tmp_path):
    target = tmp_path / "out" / "x.csv"

    with CsvExport(target) as export:
        export.write(loadable_rows())

    rows = list(csv.DictReader(target.open()))
    assert tuple(rows[0].keys()) == COLUMNS
    assert [r["trans_num"] for r in rows] == ["a", "b"]
    assert rows[0]["amount"] == "12.50"
    assert rows[0]["date_key"] == "20190305"
    assert rows[1]["merchant_name"] == "Other, Inc"
    assert [r["is_fraud"] for r in rows] == ["0", "1"]


def test_export_holds_no_personal_data(tmp_path):
    target = tmp_path / "x.csv"

    with CsvExport(target) as export:
        export.write(loadable_rows())

    text = target.read_text()
    for secret in (CARD, "Alice", "Example", "1 Test Street", "1990-06-15"):
        assert secret not in text


def test_failed_run_leaves_no_file(tmp_path):
    target = tmp_path / "x.csv"

    with pytest.raises(RuntimeError):
        with CsvExport(target) as export:
            export.write(loadable_rows())
            raise RuntimeError("crash")

    assert list(tmp_path.iterdir()) == []


def test_new_run_replaces_old_file(tmp_path):
    target = tmp_path / "x.csv"
    for count in (2, 1):
        with CsvExport(target) as export:
            export.write(loadable_rows()[:count])

    assert len(list(csv.DictReader(target.open()))) == 1


def test_sample_runs_use_a_different_name():
    source = Path("data/fraudTrain.csv")

    assert export_path(source, sample=False).name == "fraudTrain_cleaned.csv"
    assert export_path(source, sample=True).name == "fraudTrain_cleaned_sample.csv"
    assert export_path(source, False).parent == settings.EXPORT_DIR
