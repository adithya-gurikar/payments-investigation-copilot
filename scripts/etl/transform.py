"""Transform: derive warehouse values and protect personal data.

process_chunk is the main entry point: raw rows in, rows ready to load plus
rows to quarantine out.
"""

import hashlib
import hmac
import math
from dataclasses import dataclass
from datetime import date, time

from scripts.etl import settings
from scripts.etl.clean import (CleanRow, RejectedRow, age_on, clean_row,
                               scrub)
from scripts.etl.validate import first_failed_rule

EARTH_RADIUS_KM = 6371.0088
AGE_BANDS = ((18, "under 18"), (25, "18-24"), (35, "25-34"), (45, "35-44"),
             (55, "45-54"), (65, "55-64"))


@dataclass(frozen=True)
class WarehouseRow:
    """One transaction, split into the pieces the star schema stores."""
    trans_num: str
    full_date: date
    time_of_day: time
    customer_key: str
    gender: str
    age_band: str
    city: str
    state: str
    zip_code: str
    city_population: int
    job_category: str
    merchant_name: str
    category: str
    amount: object  # Decimal
    is_fraud: bool
    distance_km: float

    @property
    def date_key(self) -> int:
        return self.full_date.year * 10000 + self.full_date.month * 100 + self.full_date.day


@dataclass
class ChunkResult:
    loadable: list[WarehouseRow]
    rejected: list[tuple[dict, str]]  # (scrubbed raw row, failed rule)


def customer_key(card_number: str, salt: str) -> str:
    """Keyed SHA-256 of the card number: stable per card, not reversible."""
    return hmac.new(salt.encode(), card_number.encode(), hashlib.sha256).hexdigest()


def age_band(age: int) -> str:
    for limit, label in AGE_BANDS:
        if age < limit:
            return label
    return "65+"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points, in kilometres."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((phi2 - phi1) / 2) ** 2
         + math.cos(phi1) * math.cos(phi2)
         * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def transform(row: CleanRow, salt: str) -> WarehouseRow:
    return WarehouseRow(
        trans_num=row.trans_num,
        full_date=row.timestamp.date(),
        time_of_day=row.timestamp.time(),
        customer_key=customer_key(row.card_number, salt),
        gender=row.gender,
        age_band=age_band(age_on(row.dob, settings.AGE_REFERENCE_DATE)),
        city=row.city,
        state=row.state,
        zip_code=row.zip_code,
        city_population=row.city_population,
        job_category=row.job,  # job title as given; not grouped into categories
        merchant_name=row.merchant_name,
        category=row.category,
        amount=row.amount,
        is_fraud=row.is_fraud,
        distance_km=haversine_km(row.home_lat, row.home_lon,
                                 row.merch_lat, row.merch_lon),
    )


def process_chunk(raw_rows: list[dict], salt: str) -> ChunkResult:
    """Clean, validate and transform rows; collect failures for quarantine.

    A transaction id seen earlier in the same chunk is rejected as a duplicate,
    because one upsert statement cannot touch the same row twice.
    """
    result = ChunkResult(loadable=[], rejected=[])
    seen: set[str] = set()
    for raw in raw_rows:
        try:
            row = clean_row(raw)
            rule = first_failed_rule(row)
            if rule is None and row.trans_num in seen:
                rule = "duplicate_trans_num"
        except RejectedRow as rejection:
            row, rule = None, rejection.rule
        if rule:
            result.rejected.append((scrub(raw), rule))
            continue
        seen.add(row.trans_num)
        result.loadable.append(transform(row, salt))
    return result
