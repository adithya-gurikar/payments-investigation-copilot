import csv

from scripts.inspect_data import EXPECTED_COLUMNS, inspect_file


def write_csv(path, rows, columns=EXPECTED_COLUMNS):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def row(**overrides):
    base = {name: "x" for name in EXPECTED_COLUMNS}
    base.update(trans_date_trans_time="2019-01-01 00:00:00", amt="10.00",
                trans_num="t1", merchant="fraud_Acme", category="grocery",
                merch_lat="1.0", merch_long="2.0", is_fraud="0",
                cc_num="4000000000000000")
    base.update(overrides)
    return base


def test_counts_quirks(tmp_path):
    path = tmp_path / "sample.csv"
    write_csv(path, [
        row(),
        row(amt="0", is_fraud="1", merch_lat="1.5",
            trans_date_trans_time="2019-02-01 00:00:00"),
        row(trans_num="t2", amt="oops", city=""),
    ])

    report = inspect_file(path)

    assert report["rows"] == 3
    assert report["fraud_rows"] == 1
    assert report["non_positive_or_invalid_amounts"] == 2
    assert report["duplicate_trans_num"] == 1
    assert report["distinct_cards"] == 1
    assert report["merchants_with_several_locations"] == 1
    assert report["merchants_with_several_categories"] == 0
    assert report["rows_with_fraud_prefix"] == 3
    assert report["empty_values"] == {"city": 1}
    assert report["last_time"] == "2019-02-01 00:00:00"
    assert report["missing_columns"] == []


def test_reports_column_differences(tmp_path):
    path = tmp_path / "sample.csv"
    columns = [c for c in EXPECTED_COLUMNS if c != "dob"] + ["extra"]
    write_csv(path, [row(extra="1")], columns)

    report = inspect_file(path)

    assert report["missing_columns"] == ["dob"]
    assert report["unexpected_columns"] == ["extra"]


def test_report_holds_no_card_numbers(tmp_path):
    path = tmp_path / "sample.csv"
    write_csv(path, [row()])

    assert "4000000000000000" not in str(inspect_file(path))
