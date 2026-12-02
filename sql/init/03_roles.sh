#!/usr/bin/env bash
# Least-privilege login roles. Passwords come from the environment (.env).
set -euo pipefail

: "${PIA_ETL_PASSWORD:?}" "${PIA_MCP_PASSWORD:?}"
: "${PIA_AUDIT_PASSWORD:?}" "${PIA_EVAL_PASSWORD:?}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv etl_password PIA_ETL_PASSWORD
\getenv mcp_password PIA_MCP_PASSWORD
\getenv audit_password PIA_AUDIT_PASSWORD
\getenv eval_password PIA_EVAL_PASSWORD
\getenv db POSTGRES_DB

CREATE ROLE pia_etl   LOGIN PASSWORD :'etl_password';
CREATE ROLE pia_mcp   LOGIN PASSWORD :'mcp_password' CONNECTION LIMIT 10;
CREATE ROLE pia_audit LOGIN PASSWORD :'audit_password';
CREATE ROLE pia_eval  LOGIN PASSWORD :'eval_password';

-- Remove what every role gets by default (connect, temporary tables).
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
REVOKE ALL ON DATABASE postgres, template1 FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db" TO pia_etl, pia_mcp, pia_audit, pia_eval;

-- Large objects are writable by any role unless these are revoked.
REVOKE EXECUTE ON FUNCTION
    lo_creat(integer),
    lo_create(oid),
    lo_from_bytea(oid, bytea),
    lo_put(oid, bigint, bytea),
    lowrite(integer, bytea),
    lo_truncate(integer, integer),
    lo_truncate64(integer, bigint),
    lo_unlink(oid)
FROM PUBLIC;

-- ETL: load and upsert, never delete, no audit log.
GRANT USAGE ON SCHEMA warehouse TO pia_etl;
GRANT SELECT, INSERT, UPDATE ON
    warehouse.load_batch,
    warehouse.dim_customer,
    warehouse.dim_merchant,
    warehouse.dim_date,
    warehouse.fact_transaction
TO pia_etl;
GRANT SELECT, INSERT ON warehouse.quarantine_transaction TO pia_etl;

-- MCP servers: SELECT on the masked views and nothing else.
GRANT USAGE ON SCHEMA agent TO pia_mcp;
GRANT SELECT ON
    agent.transactions,
    agent.customers,
    agent.merchants,
    agent.dates
TO pia_mcp;
-- Defaults only: a session can change the first three, so privileges above are
-- the real protection. temp_file_limit cannot be raised by the role.
ALTER ROLE pia_mcp SET default_transaction_read_only = on;
ALTER ROLE pia_mcp SET statement_timeout = '5s';
ALTER ROLE pia_mcp SET idle_in_transaction_session_timeout = '10s';
ALTER ROLE pia_mcp SET temp_file_limit = '256MB';
ALTER ROLE pia_mcp SET search_path = agent;

-- Audit writer: append only. It cannot set event_id or event_time.
GRANT USAGE ON SCHEMA warehouse TO pia_audit;
GRANT INSERT (actor, tool_name, arguments, result_summary, approval_status)
    ON warehouse.audit_log TO pia_audit;

-- Evaluation and model training: reads labels for ground truth. Never give
-- these credentials to the agent or the MCP servers.
GRANT USAGE ON SCHEMA warehouse TO pia_eval;
GRANT SELECT ON
    warehouse.dim_customer,
    warehouse.dim_merchant,
    warehouse.dim_date,
    warehouse.fact_transaction
TO pia_eval;
ALTER ROLE pia_eval SET default_transaction_read_only = on;
SQL
