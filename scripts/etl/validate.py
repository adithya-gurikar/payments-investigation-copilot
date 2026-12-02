"""Validate: business rules a parsed row must pass.

Each rule has a name that is stored in quarantine_transaction.failed_rule.
"""

from decimal import Decimal

from scripts.etl import settings
from scripts.etl.clean import CleanRow, age_on

# numeric(12, 2) in the schema holds less than 10 billion.
MAX_AMOUNT = Decimal(10) ** 10


def _valid_coordinates(lat: float, lon: float) -> bool:
    return -90 <= lat <= 90 and -180 <= lon <= 180


RULES = (
    ("amount_not_positive", lambda r: r.amount > 0),
    ("amount_too_large", lambda r: r.amount < MAX_AMOUNT),
    ("timestamp_out_of_range",
     lambda r: settings.VALID_FROM <= r.timestamp <= settings.VALID_UNTIL),
    ("invalid_home_coordinates", lambda r: _valid_coordinates(r.home_lat, r.home_lon)),
    ("invalid_merchant_coordinates",
     lambda r: _valid_coordinates(r.merch_lat, r.merch_lon)),
    ("invalid_city_population", lambda r: r.city_population >= 0),
    ("invalid_date_of_birth",
     lambda r: 0 <= age_on(r.dob, settings.AGE_REFERENCE_DATE) <= 120),
)


def first_failed_rule(row: CleanRow) -> str | None:
    """Name of the first rule the row breaks, or None if it passes all."""
    for name, passes in RULES:
        if not passes(row):
            return name
    return None
