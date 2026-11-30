"""Database fixtures. Needs the database running (`make up`) and a .env file."""

import os
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

PASSWORD_VARIABLES = {
    "pia_etl": "PIA_ETL_PASSWORD",
    "pia_mcp": "PIA_MCP_PASSWORD",
    "pia_audit": "PIA_AUDIT_PASSWORD",
    "pia_eval": "PIA_EVAL_PASSWORD",
}


@pytest.fixture
def connect():
    """Open a real login connection as a role ("admin" for the owner).

    Anything not committed is rolled back when the test ends.
    """
    connections = []

    def _connect(role="admin", **options):
        if role == "admin":
            user = os.environ["POSTGRES_USER"]
            password = os.environ["POSTGRES_PASSWORD"]
        else:
            user, password = role, os.environ[PASSWORD_VARIABLES[role]]
        options.setdefault("dbname", os.environ["POSTGRES_DB"])
        connection = psycopg.connect(
            host="127.0.0.1",
            port=os.environ.get("POSTGRES_PORT", "5433"),
            user=user,
            password=password,
            connect_timeout=5,
            **options,
        )
        connections.append(connection)
        return connection

    yield _connect

    for connection in connections:
        if not connection.closed:
            connection.rollback()
            connection.close()
