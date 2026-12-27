"""Constants and configuration shared by the ETL steps."""

import os
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
DEFAULT_FILES = (DATA_DIR / "fraudTrain.csv", DATA_DIR / "fraudTest.csv")
# CSV copies of the loaded rows. A subfolder, so `make inspect` skips them.
EXPORT_DIR = DATA_DIR / "cleaned"

CHUNK_SIZE = 10_000

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
DATE_FORMAT = "%Y-%m-%d"

# Transactions outside this window are rejected (the dataset covers 2019-2020).
VALID_FROM = datetime(2019, 1, 1)
VALID_UNTIL = datetime(2020, 12, 31, 23, 59, 59)

# One customer row holds one age band, so age is measured on a fixed date.
AGE_REFERENCE_DATE = date(2020, 1, 1)

# Sparkov prefixes every merchant name with this word, which would hint the label.
MERCHANT_PREFIX = "fraud_"

# Never stored in the warehouse, and removed from rows before quarantining.
PERSONAL_FIELDS = frozenset(
    {"cc_num", "first", "last", "street", "dob", "lat", "long"})


def load_env() -> None:
    load_dotenv(ROOT / ".env")


def card_hash_salt() -> str:
    """The secret used to turn card numbers into customer keys."""
    salt = os.environ.get("CARD_HASH_SALT", "")
    if not salt or salt == "change-me":
        raise SystemExit("Set CARD_HASH_SALT in .env to a long random value.")
    return salt
