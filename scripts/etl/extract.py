"""Extract: read a CSV file in small batches so memory use stays low."""

import csv
from collections.abc import Iterator
from itertools import islice
from pathlib import Path


def read_rows(path: Path, limit: int | None = None) -> Iterator[dict]:
    """Yield each CSV row as a dict, optionally stopping after `limit` rows."""
    with path.open(newline="", encoding="utf-8") as handle:
        rows = csv.DictReader(handle)
        yield from (islice(rows, limit) if limit is not None else rows)


def in_chunks(rows: Iterator[dict], size: int) -> Iterator[list[dict]]:
    """Group rows into lists of at most `size`."""
    while chunk := list(islice(rows, size)):
        yield chunk
