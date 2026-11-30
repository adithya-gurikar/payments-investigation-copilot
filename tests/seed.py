"""One synthetic transaction. Callers roll it back."""

CUSTOMER_KEY = "a" * 64
TRANS_NUM = "test-transaction"


def seed_transaction(connection):
    batch = connection.execute(
        "INSERT INTO warehouse.load_batch (source_file) VALUES ('test') "
        "RETURNING load_batch_id").fetchone()[0]
    connection.execute(
        "INSERT INTO warehouse.dim_customer (customer_key, city, state, zip) "
        "VALUES (%s, 'Testville', 'TX', '75001')", [CUSTOMER_KEY])
    merchant = connection.execute(
        "INSERT INTO warehouse.dim_merchant (merchant_name, category) "
        "VALUES ('Test Merchant', 'test') RETURNING merchant_key").fetchone()[0]
    # A date outside the dataset, so it cannot collide with loaded rows.
    connection.execute(
        "INSERT INTO warehouse.dim_date VALUES "
        "(19000101, '1900-01-01', 1, 1, 1, 1900, false)")
    connection.execute(
        "INSERT INTO warehouse.fact_transaction (source_trans_num, date_key, "
        "time_of_day, customer_key, merchant_key, amount, is_fraud, "
        "distance_km, load_batch_id) "
        "VALUES (%s, 19000101, '13:30', %s, %s, 12.50, true, 4.2, %s)",
        [TRANS_NUM, CUSTOMER_KEY, merchant, batch])
