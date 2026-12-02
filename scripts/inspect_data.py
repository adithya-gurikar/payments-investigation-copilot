"""Report the actual columns, counts and quirks of the downloaded CSVs.

Prints aggregates only, never customer values, so the output is safe to share.
"""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

EXPECTED_COLUMNS = (
    "trans_date_trans_time", "cc_num", "merchant", "category", "amt", "first",
    "last", "gender", "street", "city", "state", "zip", "lat", "long",
    "city_pop", "job", "dob", "trans_num", "unix_time", "merch_lat",
    "merch_long", "is_fraud",
)


def inspect_file(path: Path) -> dict:
    """Read one CSV row by row and return summary statistics."""
    rows = fraud = bad_amounts = duplicate_ids = prefixed = 0
    first_time = last_time = None
    empty = Counter()
    trans_ids, cards = set(), set()
    categories: dict[str, set] = {}
    coordinates: dict[str, tuple] = {}
    moving_merchants = set()

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        columns = list(reader.fieldnames or [])
        for row in reader:
            rows += 1
            empty.update(name for name, value in row.items() if value in ("", None))

            if row.get("is_fraud") == "1":
                fraud += 1
            if "amt" in row:
                try:
                    bad_amounts += not float(row["amt"]) > 0
                except (TypeError, ValueError):
                    bad_amounts += 1

            timestamp = row.get("trans_date_trans_time")
            if timestamp:
                first_time = min(first_time or timestamp, timestamp)
                last_time = max(last_time or timestamp, timestamp)

            trans_id = row.get("trans_num")
            if trans_id:
                duplicate_ids += trans_id in trans_ids
                trans_ids.add(trans_id)
            if row.get("cc_num"):
                cards.add(row["cc_num"])

            merchant = row.get("merchant")
            if merchant:
                prefixed += merchant.startswith("fraud_")
                categories.setdefault(merchant, set()).add(row.get("category"))
                place = (row.get("merch_lat"), row.get("merch_long"))
                if coordinates.setdefault(merchant, place) != place:
                    moving_merchants.add(merchant)

    return {
        "columns": columns,
        "missing_columns": [c for c in EXPECTED_COLUMNS if c not in columns],
        "unexpected_columns": [c for c in columns if c not in EXPECTED_COLUMNS],
        "rows": rows,
        "fraud_rows": fraud,
        "first_time": first_time,
        "last_time": last_time,
        "empty_values": dict(empty),
        "non_positive_or_invalid_amounts": bad_amounts,
        "duplicate_trans_num": duplicate_ids,
        "distinct_cards": len(cards),
        "distinct_merchants": len(categories),
        "merchants_with_several_categories": sum(
            len(found) > 1 for found in categories.values()),
        "merchants_with_several_locations": len(moving_merchants),
        "rows_with_fraud_prefix": prefixed,
        "trans_ids": trans_ids,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="*", type=Path,
                        help="CSV files (default: every CSV in data/)")
    args = parser.parse_args()

    files = args.files or sorted(DATA_DIR.glob("*.csv"))
    if not files:
        print(f"No CSV files in {DATA_DIR}. Run: make download", file=sys.stderr)
        return 1

    seen_ids: set = set()
    for path in files:
        report = inspect_file(path)
        ids = report.pop("trans_ids")
        report["trans_num_also_in_earlier_files"] = len(ids & seen_ids)
        seen_ids |= ids

        print(f"\n== {path.name} ==")
        for key, value in report.items():
            print(f"{key}: {value}")
        if report["rows"]:
            print(f"fraud_rate_pct: {100 * report['fraud_rows'] / report['rows']:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
