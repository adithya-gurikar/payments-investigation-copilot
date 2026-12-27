"""Clean: turn one raw CSV row into typed, tidy values.

A row that cannot be parsed raises RejectedRow carrying the name of the rule it
broke. The caller sends it to quarantine.
"""

import math
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from scripts.etl import settings


class RejectedRow(Exception):
    def __init__(self, rule: str):
        super().__init__(rule)
        self.rule = rule


@dataclass(frozen=True)
class CleanRow:
    trans_num: str
    timestamp: datetime
    # repr=False keeps these out of tracebacks and logs.
    card_number: str = field(repr=False)
    dob: date = field(repr=False)
    merchant_name: str
    category: str
    amount: Decimal
    gender: str
    city: str
    state: str
    zip_code: str
    home_lat: float = field(repr=False)
    home_lon: float = field(repr=False)
    city_population: int
    job: str
    merch_lat: float
    merch_lon: float
    is_fraud: bool


def _text(raw: dict, name: str) -> str:
    value = (raw.get(name) or "").strip()
    if not value:
        raise RejectedRow(f"missing_{name}")
    return value


def _number(raw: dict, name: str) -> float:
    try:
        value = float(_text(raw, name))
    except ValueError:
        raise RejectedRow(f"invalid_{name}") from None
    if not math.isfinite(value):
        raise RejectedRow(f"invalid_{name}")
    return value


def age_on(dob: date, day: date) -> int:
    """Whole years between a date of birth and `day`."""
    return day.year - dob.year - ((day.month, day.day) < (dob.month, dob.day))


def strip_merchant_prefix(name: str) -> str:
    prefix = settings.MERCHANT_PREFIX
    return name[len(prefix):] if name.startswith(prefix) else name


def clean_row(raw: dict) -> CleanRow:
    try:
        timestamp = datetime.strptime(
            _text(raw, "trans_date_trans_time"), settings.TIMESTAMP_FORMAT)
        dob = datetime.strptime(_text(raw, "dob"), settings.DATE_FORMAT).date()
        amount = Decimal(_text(raw, "amt"))
        city_population = int(_text(raw, "city_pop"))
    except RejectedRow:
        raise
    except ValueError:
        raise RejectedRow("invalid_date_or_number") from None
    except InvalidOperation:
        raise RejectedRow("invalid_amt") from None
    if not amount.is_finite():
        raise RejectedRow("invalid_amt")

    is_fraud = _text(raw, "is_fraud")
    if is_fraud not in ("0", "1"):
        raise RejectedRow("invalid_is_fraud")

    return CleanRow(
        trans_num=_text(raw, "trans_num"),
        timestamp=timestamp,
        card_number=_text(raw, "cc_num"),
        dob=dob,
        merchant_name=strip_merchant_prefix(_text(raw, "merchant")),
        category=_text(raw, "category"),
        amount=amount.quantize(Decimal("0.01")),
        gender=_text(raw, "gender"),
        city=_text(raw, "city"),
        state=_text(raw, "state"),
        # Leading zeros are lost when ZIPs are stored as numbers.
        zip_code=_text(raw, "zip").zfill(5),
        home_lat=_number(raw, "lat"),
        home_lon=_number(raw, "long"),
        city_population=city_population,
        job=_text(raw, "job"),
        merch_lat=_number(raw, "merch_lat"),
        merch_lon=_number(raw, "merch_long"),
        is_fraud=is_fraud == "1",
    )


def scrub(raw: dict) -> dict:
    """Copy of a raw row without personal fields, safe to store in quarantine."""
    return {
        key: value for key, value in raw.items()
        if key and key not in settings.PERSONAL_FIELDS
    }
