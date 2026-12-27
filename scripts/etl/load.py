"""Load: write cleaned rows to PostgreSQL as the limited pia_etl role.

Nothing here commits. The caller commits after each chunk, so a chunk is
loaded completely or not at all. Every insert is an upsert, so running the
ETL again never creates duplicates.
"""

import os
from dataclasses import dataclass, field

import psycopg
from psycopg.types.json import Jsonb

from scripts.etl.transform import WarehouseRow

UPSERT_DATE = """
INSERT INTO warehouse.dim_date
    (date_key, full_date, day_of_week, month, quarter, year, is_weekend)
VALUES (%(date_key)s, %(full_date)s, %(day_of_week)s, %(month)s, %(quarter)s,
        %(year)s, %(is_weekend)s)
ON CONFLICT DO NOTHING"""

# The first load of a customer wins; later rows do not change it.
UPSERT_CUSTOMER = """
INSERT INTO warehouse.dim_customer
    (customer_key, gender, age_band, city, state, zip, city_population,
     job_category)
VALUES (%(customer_key)s, %(gender)s, %(age_band)s, %(city)s, %(state)s,
        %(zip_code)s, %(city_population)s, %(job_category)s)
ON CONFLICT DO NOTHING"""

UPSERT_MERCHANT = """
INSERT INTO warehouse.dim_merchant (merchant_name, category)
VALUES (%(merchant_name)s, %(category)s)
ON CONFLICT DO NOTHING"""

# fraud_score is left out of the update so a re-run never erases model scores.
UPSERT_FACT = """
INSERT INTO warehouse.fact_transaction
    (source_trans_num, date_key, time_of_day, customer_key, merchant_key,
     amount, is_fraud, distance_km, load_batch_id)
VALUES (%(trans_num)s, %(date_key)s, %(time_of_day)s, %(customer_key)s,
        %(merchant_key)s, %(amount)s, %(is_fraud)s, %(distance_km)s,
        %(load_batch_id)s)
ON CONFLICT (source_trans_num) DO UPDATE SET
    date_key = EXCLUDED.date_key,
    time_of_day = EXCLUDED.time_of_day,
    customer_key = EXCLUDED.customer_key,
    merchant_key = EXCLUDED.merchant_key,
    amount = EXCLUDED.amount,
    is_fraud = EXCLUDED.is_fraud,
    distance_km = EXCLUDED.distance_km,
    load_batch_id = EXCLUDED.load_batch_id"""

INSERT_QUARANTINE = """
INSERT INTO warehouse.quarantine_transaction (raw_row, failed_rule, load_batch_id)
VALUES (%s, %s, %s)
ON CONFLICT DO NOTHING"""


@dataclass
class MerchantKeys:
    """Remembers merchant_key values so each merchant is looked up only once."""
    known: dict[tuple[str, str], int] = field(default_factory=dict)


def connect() -> psycopg.Connection:
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        port=os.environ.get("POSTGRES_PORT", "5433"),
        dbname=os.environ["POSTGRES_DB"],
        user="pia_etl",
        password=os.environ["PIA_ETL_PASSWORD"],
        connect_timeout=10,
    )


def start_batch(conn: psycopg.Connection, source_file: str) -> int:
    return conn.execute(
        "INSERT INTO warehouse.load_batch (source_file) VALUES (%s) "
        "RETURNING load_batch_id", [source_file]).fetchone()[0]


def finish_batch(conn: psycopg.Connection, batch_id: int,
                 read: int, loaded: int, quarantined: int) -> None:
    conn.execute(
        "UPDATE warehouse.load_batch SET finished_at = now(), rows_read = %s, "
        "rows_loaded = %s, rows_quarantined = %s WHERE load_batch_id = %s",
        [read, loaded, quarantined, batch_id])


def _date_params(row: WarehouseRow) -> dict:
    day = row.full_date
    return {
        "date_key": row.date_key,
        "full_date": day,
        "day_of_week": day.isoweekday(),
        "month": day.month,
        "quarter": (day.month - 1) // 3 + 1,
        "year": day.year,
        "is_weekend": day.isoweekday() >= 6,
    }


def _resolve_merchant_keys(cur, rows: list[WarehouseRow],
                           cache: MerchantKeys) -> None:
    missing = {(r.merchant_name, r.category) for r in rows} - cache.known.keys()
    if not missing:
        return
    cur.executemany(UPSERT_MERCHANT, [
        {"merchant_name": name, "category": category}
        for name, category in sorted(missing)])
    cur.execute(
        "SELECT merchant_name, category, merchant_key "
        "FROM warehouse.dim_merchant WHERE merchant_name = ANY(%s)",
        [sorted({name for name, _ in missing})])
    for name, category, key in cur.fetchall():
        cache.known[(name, category)] = key


def load_chunk(conn: psycopg.Connection, batch_id: int,
               rows: list[WarehouseRow],
               rejected: list[tuple[dict, str]],
               merchants: MerchantKeys) -> None:
    """Upsert dimensions, then facts, then quarantined rows. Does not commit."""
    with conn.cursor() as cur:
        if rows:
            dates = {r.date_key: _date_params(r) for r in rows}
            cur.executemany(UPSERT_DATE, list(dates.values()))

            customers = {r.customer_key: r for r in rows}
            cur.executemany(UPSERT_CUSTOMER, [
                {"customer_key": key, "gender": r.gender, "age_band": r.age_band,
                 "city": r.city, "state": r.state, "zip_code": r.zip_code,
                 "city_population": r.city_population,
                 "job_category": r.job_category}
                for key, r in customers.items()])

            _resolve_merchant_keys(cur, rows, merchants)
            cur.executemany(UPSERT_FACT, [
                {"trans_num": r.trans_num, "date_key": r.date_key,
                 "time_of_day": r.time_of_day, "customer_key": r.customer_key,
                 "merchant_key": merchants.known[(r.merchant_name, r.category)],
                 "amount": r.amount, "is_fraud": r.is_fraud,
                 "distance_km": r.distance_km, "load_batch_id": batch_id}
                for r in rows])

        if rejected:
            cur.executemany(INSERT_QUARANTINE, [
                (Jsonb(raw), rule, batch_id) for raw, rule in rejected])


def reconcile(conn: psycopg.Connection, batch_id: int) -> list[str]:
    """Compare a finished batch's counts. Returns problems; empty means OK.

    Orphan keys are impossible: foreign keys make the database refuse them.
    """
    read, loaded, quarantined = conn.execute(
        "SELECT rows_read, rows_loaded, rows_quarantined "
        "FROM warehouse.load_batch WHERE load_batch_id = %s",
        [batch_id]).fetchone()
    in_database = conn.execute(
        "SELECT count(*) FROM warehouse.fact_transaction WHERE load_batch_id = %s",
        [batch_id]).fetchone()[0]

    problems = []
    if read != loaded + quarantined:
        problems.append(
            f"rows read ({read}) != loaded ({loaded}) + quarantined ({quarantined})")
    if in_database != loaded:
        problems.append(
            f"{loaded} rows loaded but {in_database} carry this batch id "
            "(a transaction id may repeat across chunks)")
    return problems
