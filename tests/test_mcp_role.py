"""The MCP role is the real protection: it can read masked views and no more.

Write attempts first switch read-only mode off, so that privileges alone are
what refuses them.
"""

import psycopg
import pytest
from psycopg.errors import InsufficientPrivilege

from tests.seed import CUSTOMER_KEY, TRANS_NUM, seed_transaction

VIEWS = ["transactions", "customers", "merchants", "dates"]
BASE_TABLES = [
    "load_batch", "dim_customer", "dim_merchant", "dim_date",
    "fact_transaction", "quarantine_transaction", "audit_log",
]
FORBIDDEN_COLUMNS = {
    "is_fraud", "cc_num", "first", "last", "street", "dob", "city",
    "city_population", "zip", "lat", "long",
}
WRITES = [
    "INSERT INTO agent.merchants (merchant_name, category) VALUES ('x', 'x')",
    "UPDATE agent.merchants SET category = 'x'",
    "UPDATE agent.customers SET state = 'x'",
    "DELETE FROM agent.customers",
    "TRUNCATE warehouse.dim_date",
    "DELETE FROM warehouse.fact_transaction",
    "TRUNCATE warehouse.audit_log",
    "INSERT INTO warehouse.audit_log (actor, tool_name) VALUES ('x', 'x')",
    "DROP TABLE warehouse.fact_transaction",
    "DROP VIEW agent.transactions",
    "ALTER VIEW agent.merchants RENAME TO x",
    "CREATE TABLE agent.x (i int)",
    "CREATE TABLE public.x (i int)",
    "CREATE TABLE warehouse.x (i int)",
    "CREATE SCHEMA x",
    "CREATE TEMPORARY TABLE x (i int)",
    "CREATE ROLE x",
    "SET ROLE pia_admin",
    "SET ROLE pia_etl",
    "SELECT lo_create(0)",
    "SELECT lo_from_bytea(0, 'x')",
    "COPY agent.merchants TO PROGRAM 'true'",
]


@pytest.mark.parametrize("view", VIEWS)
def test_can_read_views(connect, view):
    connect("pia_mcp").execute(f"SELECT * FROM agent.{view} LIMIT 1")


@pytest.mark.parametrize("table", BASE_TABLES)
def test_cannot_read_base_tables(connect, table):
    with pytest.raises(InsufficientPrivilege):
        connect("pia_mcp").execute(f"SELECT * FROM warehouse.{table}")


def test_views_hide_label_and_personal_columns(connect):
    columns = connect("admin").execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'agent'").fetchall()
    names = {name for (name,) in columns}

    assert names, "no agent views found"
    assert not names & FORBIDDEN_COLUMNS


def test_views_return_masked_rows(connect):
    connection = connect("admin")
    seed_transaction(connection)
    connection.execute("SET LOCAL ROLE pia_mcp")

    zip3 = connection.execute(
        "SELECT zip3 FROM agent.customers WHERE customer_key = %s",
        [CUSTOMER_KEY]).fetchone()[0]
    when = connection.execute(
        "SELECT transaction_time::text FROM agent.transactions "
        "WHERE source_trans_num = %s", [TRANS_NUM]).fetchone()[0]

    assert zip3 == "750"
    assert when == "1900-01-01 13:30:00"


@pytest.mark.parametrize("statement", WRITES)
def test_cannot_write_or_escalate(connect, statement):
    connection = connect("pia_mcp", autocommit=True)
    connection.execute("SET default_transaction_read_only = off")

    with pytest.raises(InsufficientPrivilege):
        connection.execute(statement)


@pytest.mark.parametrize("attack", [
    "COMMIT; SET default_transaction_read_only = off; "
    "DELETE FROM warehouse.fact_transaction",
    "SELECT 1; COMMIT; SET SESSION CHARACTERISTICS AS TRANSACTION READ WRITE; "
    "COMMIT; DROP TABLE warehouse.fact_transaction",
    "COMMIT; BEGIN READ WRITE; "
    "UPDATE agent.merchants SET category = 'x'; COMMIT",
])
def test_commit_then_write_bypass_fails(connect, attack):
    connection = connect("pia_mcp", autocommit=True)

    # Without parameters, psycopg sends all statements in one query.
    with pytest.raises(InsufficientPrivilege):
        connection.execute(attack)

    connect("admin").execute("SELECT 1 FROM warehouse.fact_transaction LIMIT 1")


def test_holds_no_privilege_beyond_select(connect):
    extra = connect("admin").execute(
        """
        SELECT n.nspname, c.relname, p.privilege
        FROM pg_class AS c
        JOIN pg_namespace AS n ON n.oid = c.relnamespace
        CROSS JOIN unnest(ARRAY['INSERT', 'UPDATE', 'DELETE', 'TRUNCATE',
                                'REFERENCES', 'TRIGGER']) AS p(privilege)
        WHERE c.relkind IN ('r', 'v', 'm', 'p', 'f')
          AND n.nspname NOT IN ('pg_catalog', 'information_schema')
          AND has_table_privilege('pia_mcp', c.oid, p.privilege)
        """).fetchall()

    assert extra == []


def test_safe_session_defaults(connect):
    connection = connect("pia_mcp")
    settings = {
        name: connection.execute(f"SHOW {name}").fetchone()[0]
        for name in ("default_transaction_read_only", "statement_timeout")
    }

    assert settings == {
        "default_transaction_read_only": "on",
        "statement_timeout": "5s",
    }


@pytest.mark.parametrize("database", ["postgres", "template1"])
def test_cannot_connect_to_other_databases(connect, database):
    with pytest.raises(psycopg.OperationalError, match="permission denied"):
        connect("pia_mcp", dbname=database)
