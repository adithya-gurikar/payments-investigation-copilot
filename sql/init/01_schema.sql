-- Star schema and support tables. Agent-facing roles never read these directly;
-- see 02_views.sql.

CREATE SCHEMA warehouse;

CREATE TABLE warehouse.load_batch (
    load_batch_id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_file      text        NOT NULL,
    started_at       timestamptz NOT NULL DEFAULT now(),
    finished_at      timestamptz,
    rows_read        integer CHECK (rows_read >= 0),
    rows_loaded      integer CHECK (rows_loaded >= 0),
    rows_quarantined integer CHECK (rows_quarantined >= 0)
);

-- No names, street addresses, dates of birth, home coordinates or card numbers.
CREATE TABLE warehouse.dim_customer (
    -- Salted SHA-256 of the card number, as hex. The check rejects raw numbers.
    customer_key    text PRIMARY KEY CHECK (customer_key ~ '^[0-9a-f]{64}$'),
    gender          text,
    age_band        text,
    city            text,
    state           text,
    zip             text,
    city_population integer CHECK (city_population >= 0),
    job_category    text
);

-- No coordinates: merchant location is expected to vary by transaction, so only
-- fact_transaction.distance_km is kept. Verify with scripts/inspect_data.py.
CREATE TABLE warehouse.dim_merchant (
    merchant_key  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    merchant_name text NOT NULL,
    category      text NOT NULL,
    UNIQUE (merchant_name, category)
);

CREATE TABLE warehouse.dim_date (
    date_key    integer PRIMARY KEY,                -- YYYYMMDD
    full_date   date     NOT NULL UNIQUE,
    day_of_week smallint NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),  -- ISO, 1 = Monday
    month       smallint NOT NULL CHECK (month BETWEEN 1 AND 12),
    quarter     smallint NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    year        smallint NOT NULL,
    is_weekend  boolean  NOT NULL
);

CREATE TABLE warehouse.fact_transaction (
    transaction_key  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_trans_num text    NOT NULL UNIQUE,       -- upsert key for idempotent loads
    date_key         integer NOT NULL REFERENCES warehouse.dim_date,
    time_of_day      time    NOT NULL,
    customer_key     text    NOT NULL REFERENCES warehouse.dim_customer,
    merchant_key     bigint  NOT NULL REFERENCES warehouse.dim_merchant,
    amount           numeric(12, 2) NOT NULL CHECK (amount > 0),
    is_fraud         boolean NOT NULL,              -- label: hidden from the agent
    fraud_score      double precision CHECK (fraud_score BETWEEN 0 AND 1),
    distance_km      double precision NOT NULL CHECK (distance_km >= 0),
    load_batch_id    bigint  NOT NULL REFERENCES warehouse.load_batch
);

-- Customer history and velocity lookups
CREATE INDEX ON warehouse.fact_transaction (customer_key, date_key, time_of_day);
CREATE INDEX ON warehouse.fact_transaction (merchant_key);
CREATE INDEX ON warehouse.fact_transaction (date_key);

CREATE TABLE warehouse.quarantine_transaction (
    quarantine_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- The ETL must strip these fields before inserting a rejected row.
    raw_row       jsonb NOT NULL
        CHECK (NOT raw_row ?| ARRAY['cc_num', 'first', 'last', 'street', 'dob']),
    failed_rule   text        NOT NULL,
    load_batch_id bigint      NOT NULL REFERENCES warehouse.load_batch,
    loaded_at     timestamptz NOT NULL DEFAULT now()
);

-- Re-running a load must not quarantine the same row twice.
CREATE UNIQUE INDEX ON warehouse.quarantine_transaction (md5(raw_row::text), failed_rule);

-- One row per event. An approval decision is a new row, never an update.
CREATE TABLE warehouse.audit_log (
    event_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_time      timestamptz NOT NULL DEFAULT now(),
    actor           text        NOT NULL,
    tool_name       text        NOT NULL,
    arguments       jsonb       NOT NULL DEFAULT '{}',  -- masked by the writer
    result_summary  text,
    approval_status text        NOT NULL DEFAULT 'not_required'
        CHECK (approval_status IN ('not_required', 'pending', 'approved', 'rejected'))
);

-- Blocks changes even by the table owner. A superuser can still disable triggers.
CREATE FUNCTION warehouse.reject_audit_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only';
END;
$$;

CREATE TRIGGER audit_log_append_only
    BEFORE UPDATE OR DELETE OR TRUNCATE ON warehouse.audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION warehouse.reject_audit_change();
