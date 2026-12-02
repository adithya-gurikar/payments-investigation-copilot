from datetime import date

import pytest

from scripts.etl.clean import RejectedRow, clean_row, scrub, strip_merchant_prefix
from scripts.etl.transform import (age_band, customer_key, haversine_km,
                                   process_chunk)
from scripts.etl.validate import first_failed_rule
from tests.etl_rows import CARD, raw_row

SALT = "test-salt"


def test_customer_key_is_stable_hex_and_depends_on_salt():
    key = customer_key(CARD, SALT)

    assert key == customer_key(CARD, SALT)
    assert key != customer_key(CARD, "other-salt")
    assert key != customer_key("4000111122223334", SALT)
    assert len(key) == 64 and CARD not in key


def test_strips_merchant_prefix_once():
    assert strip_merchant_prefix("fraud_Acme") == "Acme"
    assert strip_merchant_prefix("Acme") == "Acme"
    assert strip_merchant_prefix("fraud_fraud_Acme") == "fraud_Acme"


def test_haversine_known_distances():
    assert haversine_km(0, 0, 0, 0) == 0
    assert haversine_km(0, 0, 0, 1) == pytest.approx(111.19, abs=0.1)


@pytest.mark.parametrize("age, band", [
    (17, "under 18"), (18, "18-24"), (24, "18-24"), (25, "25-34"),
    (64, "55-64"), (65, "65+"), (99, "65+"),
])
def test_age_bands(age, band):
    assert age_band(age) == band


def test_clean_row_tidies_values():
    row = clean_row(raw_row(zip="1234", merchant="  fraud_Acme "))

    assert row.merchant_name == "Acme"
    assert row.zip_code == "01234"
    assert str(row.amount) == "12.50"
    assert row.is_fraud is False


@pytest.mark.parametrize("overrides, rule", [
    ({"amt": ""}, "missing_amt"),
    ({"amt": "abc"}, "invalid_amt"),
    ({"amt": "NaN"}, "invalid_amt"),
    ({"trans_date_trans_time": "yesterday"}, "invalid_date_or_number"),
    ({"city_pop": "12.5"}, "invalid_date_or_number"),
    ({"lat": "north"}, "invalid_lat"),
    ({"is_fraud": "2"}, "invalid_is_fraud"),
    ({"trans_num": " "}, "missing_trans_num"),
])
def test_unparseable_rows_are_rejected(overrides, rule):
    with pytest.raises(RejectedRow) as caught:
        clean_row(raw_row(**overrides))

    assert caught.value.rule == rule


@pytest.mark.parametrize("overrides, rule", [
    ({"amt": "0"}, "amount_not_positive"),
    ({"amt": "-5"}, "amount_not_positive"),
    ({"amt": "99999999999"}, "amount_too_large"),
    ({"trans_date_trans_time": "2018-12-31 23:59:59"}, "timestamp_out_of_range"),
    ({"trans_date_trans_time": "2021-01-01 00:00:00"}, "timestamp_out_of_range"),
    ({"lat": "91"}, "invalid_home_coordinates"),
    ({"merch_long": "181"}, "invalid_merchant_coordinates"),
    ({"city_pop": "-1"}, "invalid_city_population"),
    ({"dob": "2030-01-01"}, "invalid_date_of_birth"),
])
def test_rule_violations_are_named(overrides, rule):
    assert first_failed_rule(clean_row(raw_row(**overrides))) == rule


def test_good_row_passes_every_rule():
    assert first_failed_rule(clean_row(raw_row())) is None


def test_scrub_removes_personal_fields():
    scrubbed = scrub(raw_row())

    assert not {"cc_num", "first", "last", "street", "dob", "lat", "long", ""} & scrubbed.keys()
    assert scrubbed["trans_num"] == "etl-test-1"


def test_process_chunk_splits_good_and_bad_rows():
    result = process_chunk([
        raw_row(trans_num="a"),
        raw_row(trans_num="b", amt="0"),
        raw_row(trans_num="a"),
        raw_row(trans_num="c", amt="oops"),
    ], SALT)

    assert [r.trans_num for r in result.loadable] == ["a"]
    assert [rule for _, rule in result.rejected] == [
        "amount_not_positive", "duplicate_trans_num", "invalid_amt"]


def test_transformed_row_values():
    row = process_chunk([raw_row()], SALT).loadable[0]

    assert row.date_key == 20190305
    assert row.full_date == date(2019, 3, 5)
    assert row.age_band == "25-34"
    assert row.merchant_name == "Acme, Smith and Sons"
    assert row.distance_km == pytest.approx(
        haversine_km(33.0, -97.0, 33.5, -97.5))


def test_no_personal_data_in_any_output():
    result = process_chunk([
        raw_row(trans_num="a"), raw_row(trans_num="b", amt="0")], SALT)

    text = repr(result)
    for secret in (CARD, "Alice", "Example", "1 Test Street", "1990-06-15"):
        assert secret not in text
