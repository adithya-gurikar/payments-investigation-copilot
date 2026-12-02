"""ETL, audit and evaluation roles, and the schema's own safeguards."""

import pytest
from psycopg.errors import (CheckViolation, InsufficientPrivilege,
                            RaiseException)

from tests.seed import TRANS_NUM, seed_transaction

INSERT_AUDIT = (
    "INSERT INTO warehouse.audit_log (actor, tool_name) VALUES ('test', 'test')")
CHANGES_TO_AUDIT_LOG = [
    "UPDATE warehouse.audit_log SET actor = 'x'",
    "DELETE FROM warehouse.audit_log",
    "TRUNCATE warehouse.audit_log",
]


def test_audit_writer_can_append(connect):
    assert connect("pia_audit").execute(INSERT_AUDIT).rowcount == 1


@pytest.mark.parametrize("statement", CHANGES_TO_AUDIT_LOG + [
    "SELECT * FROM warehouse.audit_log",
    "INSERT INTO warehouse.audit_log (event_time, actor, tool_name) "
    "VALUES ('2000-01-01', 'x', 'x')",
    "SELECT * FROM warehouse.fact_transaction",
])
def test_audit_writer_can_only_append(connect, statement):
    with pytest.raises(InsufficientPrivilege):
        connect("pia_audit").execute(statement)


@pytest.mark.parametrize("statement", CHANGES_TO_AUDIT_LOG)
def test_owner_cannot_change_audit_log(connect, statement):
    with pytest.raises(RaiseException, match="append-only"):
        connect("admin").execute(statement)


def test_etl_can_load_and_upsert(connect):
    connection = connect("pia_etl")
    seed_transaction(connection)
    updated = connection.execute(
        "INSERT INTO warehouse.fact_transaction (source_trans_num, date_key, "
        "time_of_day, customer_key, merchant_key, amount, is_fraud, "
        "distance_km, load_batch_id) "
        "SELECT source_trans_num, date_key, time_of_day, customer_key, "
        "merchant_key, 99, is_fraud, distance_km, load_batch_id "
        "FROM warehouse.fact_transaction WHERE source_trans_num = %s "
        "ON CONFLICT (source_trans_num) DO UPDATE SET amount = excluded.amount",
        [TRANS_NUM])
    count = connection.execute(
        "SELECT count(*) FROM warehouse.fact_transaction "
        "WHERE source_trans_num = %s", [TRANS_NUM]).fetchone()[0]

    assert updated.rowcount == 1
    assert count == 1


@pytest.mark.parametrize("statement", [
    "DELETE FROM warehouse.fact_transaction",
    "DROP TABLE warehouse.fact_transaction",
    "SELECT * FROM warehouse.audit_log",
    INSERT_AUDIT,
])
def test_etl_limits(connect, statement):
    with pytest.raises(InsufficientPrivilege):
        connect("pia_etl").execute(statement)


def test_eval_can_read_labels(connect):
    connect("pia_eval").execute(
        "SELECT is_fraud FROM warehouse.fact_transaction LIMIT 1")


@pytest.mark.parametrize("statement", [
    "DELETE FROM warehouse.fact_transaction",
    "UPDATE warehouse.fact_transaction SET is_fraud = false",
    INSERT_AUDIT,
])
def test_eval_cannot_write(connect, statement):
    connection = connect("pia_eval", autocommit=True)
    connection.execute("SET default_transaction_read_only = off")

    with pytest.raises(InsufficientPrivilege):
        connection.execute(statement)


def test_raw_card_number_rejected_as_customer_key(connect):
    with pytest.raises(CheckViolation):
        connect("pia_etl").execute(
            "INSERT INTO warehouse.dim_customer (customer_key) "
            "VALUES ('4000000000000000')")


@pytest.mark.parametrize("field", ["cc_num", "first", "last", "street", "dob"])
def test_quarantine_rejects_personal_fields(connect, field):
    connection = connect("pia_etl")
    batch = connection.execute(
        "INSERT INTO warehouse.load_batch (source_file) VALUES ('test') "
        "RETURNING load_batch_id").fetchone()[0]

    with pytest.raises(CheckViolation):
        connection.execute(
            "INSERT INTO warehouse.quarantine_transaction "
            "(raw_row, failed_rule, load_batch_id) "
            "VALUES (jsonb_build_object(%s::text, 'x'), 'test', %s)",
            [field, batch])
