"""Builders for made-up raw rows shaped like the Sparkov CSV."""

CARD = "4000111122223333"


def raw_row(**overrides) -> dict:
    row = {
        "": "0",
        "trans_date_trans_time": "2019-03-05 13:45:10",
        "cc_num": CARD,
        "merchant": "fraud_Acme, Smith and Sons",
        "category": "grocery_pos",
        "amt": "12.5",
        "first": "Alice",
        "last": "Example",
        "gender": "F",
        "street": "1 Test Street",
        "city": "Testville",
        "state": "TX",
        "zip": "1234",
        "lat": "33.0",
        "long": "-97.0",
        "city_pop": "5000",
        "job": "Engineer",
        "dob": "1990-06-15",
        "trans_num": "etl-test-1",
        "unix_time": "1551793510",
        "merch_lat": "33.5",
        "merch_long": "-97.5",
        "is_fraud": "0",
    }
    row.update(overrides)
    return row
