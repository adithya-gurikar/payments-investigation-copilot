"""Export: save a CSV copy of the rows that are loaded into the warehouse.

The copy holds exactly what the database receives: no names, street addresses,
birth dates, home coordinates or card numbers. It is written beside the load,
batch by batch, to a temporary file that replaces the real one only when the
whole file finished, so a crashed run never leaves a half-written CSV behind.
"""

import csv
from pathlib import Path

from scripts.etl import settings
from scripts.etl.transform import WarehouseRow

COLUMNS = (
    "trans_num", "date_key", "full_date", "time_of_day", "customer_key",
    "gender", "age_band", "city", "state", "zip", "city_population",
    "job_category", "merchant_name", "category", "amount", "is_fraud",
    "distance_km",
)


def export_path(source: Path, sample: bool) -> Path:
    """data/cleaned/fraudTrain_cleaned.csv, or ..._cleaned_sample.csv for a
    dry run or a --limit run, which must never overwrite a full export."""
    suffix = "_cleaned_sample" if sample else "_cleaned"
    return settings.EXPORT_DIR / f"{source.stem}{suffix}.csv"


def _as_record(row: WarehouseRow) -> tuple:
    return (
        row.trans_num, row.date_key, row.full_date.isoformat(),
        row.time_of_day.isoformat(), row.customer_key, row.gender,
        row.age_band, row.city, row.state, row.zip_code, row.city_population,
        row.job_category, row.merchant_name, row.category, row.amount,
        int(row.is_fraud), row.distance_km,
    )


class CsvExport:
    """Use as a context manager: `with CsvExport(path) as export:`."""

    def __init__(self, path: Path):
        self.path = path
        self._partial = path.with_name(path.name + ".partial")
        self._handle = None
        self._writer = None

    def __enter__(self) -> "CsvExport":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = self._partial.open("w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._handle)
        self._writer.writerow(COLUMNS)
        return self

    def write(self, rows: list[WarehouseRow]) -> None:
        self._writer.writerows(_as_record(row) for row in rows)

    def __exit__(self, exc_type, exc, traceback) -> None:
        self._handle.close()
        if exc_type is None:
            self._partial.replace(self.path)
        else:
            self._partial.unlink(missing_ok=True)
