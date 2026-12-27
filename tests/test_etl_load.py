"""Loading tests. Everything is rolled back.

The real dataset may be loaded, so every query is limited to the rows made here.
"""

from scripts.etl.load import (MerchantKeys, load_chunk, reconcile,
                              finish_batch, start_batch)
from scripts.etl.transform import customer_key, process_chunk
from tests.etl_rows import CARD, raw_row

SALT = "test-salt"


# Which rows of each table belong to these tests.
OWN_ROWS = {
    "fact_transaction": "source_trans_num IN ('etl-1', 'etl-2', 'etl-3')",
    "dim_customer": f"customer_key = '{customer_key(CARD, SALT)}'",
    "dim_merchant": "merchant_name IN ('Acme, Smith and Sons', 'Other Shop')",
    "dim_date": "date_key = 20190305",
    "quarantine_transaction": "raw_row->>'trans_num' = 'etl-3'",
}


def count(connection, table):
    return connection.execute(
        f"SELECT count(*) FROM warehouse.{table} WHERE {OWN_ROWS[table]}"
    ).fetchone()[0]


def run_load(connection, raw_rows):
    result = process_chunk(raw_rows, SALT)
    batch = start_batch(connection, "test.csv")
    load_chunk(connection, batch, result.loadable, result.rejected, MerchantKeys())
    finish_batch(connection, batch, len(raw_rows), len(result.loadable),
                 len(result.rejected))
    return batch


RAW = [
    raw_row(trans_num="etl-1"),
    raw_row(trans_num="etl-2", amt="40", merchant="fraud_Other Shop"),
    raw_row(trans_num="etl-3", amt="-1"),
]


def test_load_fills_every_table(connect):
    connection = connect("pia_etl")

    batch = run_load(connection, RAW)

    assert count(connection, "fact_transaction") == 2
    assert count(connection, "dim_customer") == 1
    assert count(connection, "dim_merchant") == 2
    assert count(connection, "dim_date") == 1
    assert count(connection, "quarantine_transaction") == 1
    assert reconcile(connection, batch) == []


def test_loading_twice_creates_no_duplicates(connect):
    connection = connect("pia_etl")

    run_load(connection, RAW)
    batch = run_load(connection, RAW)

    assert count(connection, "fact_transaction") == 2
    assert count(connection, "dim_customer") == 1
    assert count(connection, "dim_merchant") == 2
    assert count(connection, "quarantine_transaction") == 1
    assert reconcile(connection, batch) == []


def test_reload_keeps_model_scores(connect):
    connection = connect("pia_etl")
    run_load(connection, RAW)
    connection.execute(
        "UPDATE warehouse.fact_transaction SET fraud_score = 0.9 "
        "WHERE source_trans_num = 'etl-1'")

    run_load(connection, RAW)

    score = connection.execute(
        "SELECT fraud_score FROM warehouse.fact_transaction "
        "WHERE source_trans_num = 'etl-1'").fetchone()[0]
    assert score == 0.9


def test_stored_rows_hold_no_personal_data(connect):
    connection = connect("pia_etl")
    run_load(connection, RAW)

    quarantined = connection.execute(
        "SELECT raw_row::text FROM warehouse.quarantine_transaction "
        f"WHERE {OWN_ROWS['quarantine_transaction']}").fetchone()[0]
    customers = connection.execute(
        "SELECT dim_customer::text FROM warehouse.dim_customer "
        f"WHERE {OWN_ROWS['dim_customer']}").fetchone()[0]

    for text in (quarantined, customers):
        for secret in ("4000111122223333", "Alice", "Example", "1 Test Street",
                       "1990-06-15"):
            assert secret not in text


def test_reconcile_reports_mismatch(connect):
    connection = connect("pia_etl")
    batch = run_load(connection, RAW)
    finish_batch(connection, batch, 99, 2, 1)

    assert any("rows read" in problem for problem in reconcile(connection, batch))
