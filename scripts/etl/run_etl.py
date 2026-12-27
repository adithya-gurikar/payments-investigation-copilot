"""Run the ETL: python -m scripts.etl.run_etl [options]

Reads the CSV files in data/, cleans them and loads the warehouse. Re-running
is safe. Use --dry-run to check the cleaning without touching the database.
A CSV copy of the loaded rows is saved in data/cleaned/ unless --no-csv is given.
"""

import argparse
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path

from scripts.etl import settings
from scripts.etl.export import CsvExport, export_path
from scripts.etl.extract import in_chunks, read_rows
from scripts.etl.load import (MerchantKeys, connect, finish_batch, load_chunk,
                              reconcile, start_batch)
from scripts.etl.transform import process_chunk


def run_file(path: Path, salt: str, chunk_size: int, limit: int | None,
             dry_run: bool, save_csv: bool = True) -> bool:
    """Process one file. Returns False if the final count check found problems."""
    read = loaded = 0
    reasons: Counter = Counter()
    conn = batch_id = None
    merchants = MerchantKeys()

    if not dry_run:
        conn = connect()
        batch_id = start_batch(conn, path.name)
        conn.commit()  # the batch row exists even if a later chunk fails

    sample = dry_run or limit is not None
    export = CsvExport(export_path(path, sample)) if save_csv else nullcontext()

    try:
        with export as csv_copy:  # None when CSV copies are switched off
            for number, raw_rows in enumerate(
                    in_chunks(read_rows(path, limit), chunk_size), start=1):
                result = process_chunk(raw_rows, salt)
                read += len(raw_rows)
                loaded += len(result.loadable)
                reasons.update(rule for _, rule in result.rejected)

                if not dry_run:
                    load_chunk(conn, batch_id, result.loadable, result.rejected,
                               merchants)
                    conn.commit()
                if csv_copy:  # after the commit: the copy holds committed rows
                    csv_copy.write(result.loadable)
                if number % 10 == 0:
                    print(f"  {path.name}: {read:,} rows processed")
        if save_csv:
            print(f"  CSV copy: {export_path(path, sample)}")

        quarantined = sum(reasons.values())
        print(f"{path.name}: read {read:,}, loaded {loaded:,}, "
              f"quarantined {quarantined:,}" + (" (dry run)" if dry_run else ""))
        for rule, count in reasons.most_common():
            print(f"    {rule}: {count:,}")

        if dry_run:
            return True
        finish_batch(conn, batch_id, read, loaded, quarantined)
        conn.commit()
        problems = reconcile(conn, batch_id)
        for problem in problems:
            print(f"  CHECK FAILED: {problem}", file=sys.stderr)
        return not problems
    finally:
        if conn:
            conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="*", type=Path,
                        help="CSV files (default: train, then test)")
    parser.add_argument("--dry-run", action="store_true",
                        help="clean and validate only; do not use the database")
    parser.add_argument("--limit", type=int, metavar="N",
                        help="only the first N rows of each file")
    parser.add_argument("--chunk-size", type=int, default=settings.CHUNK_SIZE)
    parser.add_argument("--no-csv", action="store_true",
                        help="do not save CSV copies in data/cleaned/")
    args = parser.parse_args()

    settings.load_env()
    salt = settings.card_hash_salt()
    files = args.files or list(settings.DEFAULT_FILES)
    missing = [str(path) for path in files if not path.exists()]
    if missing:
        print(f"Missing files: {missing}. Run: make download", file=sys.stderr)
        return 1

    results = [run_file(path, salt, args.chunk_size, args.limit, args.dry_run,
                        save_csv=not args.no_csv)
               for path in files]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
