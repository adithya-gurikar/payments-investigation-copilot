"""Download the Sparkov dataset from Kaggle into data/.

Needs a Kaggle API token: set KAGGLE_API_TOKEN in .env, or use the token file
the Kaggle CLI reads from ~/.kaggle/.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATASET = "kartik2112/fraud-detection"
EXPECTED_FILES = ("fraudTrain.csv", "fraudTest.csv")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="download again")
    args = parser.parse_args()

    if not args.force and all((DATA_DIR / name).exists() for name in EXPECTED_FILES):
        print(f"Data already in {DATA_DIR}. Use --force to download again.")
        return 0

    load_dotenv(ROOT / ".env")
    # An empty value would hide a token stored in ~/.kaggle/.
    if not os.environ.get("KAGGLE_API_TOKEN"):
        os.environ.pop("KAGGLE_API_TOKEN", None)

    DATA_DIR.mkdir(exist_ok=True)
    kaggle = Path(sys.executable).parent / "kaggle"
    command = [str(kaggle), "datasets", "download", DATASET,
               "-p", str(DATA_DIR), "--unzip"]
    if args.force:
        command.append("--force")
    status = subprocess.run(command).returncode
    if status != 0:
        print("Download failed. Check your Kaggle API token.", file=sys.stderr)
        return status

    missing = [name for name in EXPECTED_FILES if not (DATA_DIR / name).exists()]
    if missing:
        print(f"Downloaded, but expected files are missing: {missing}. "
              f"Check the contents of {DATA_DIR}.", file=sys.stderr)
        return 1
    print("Done. Next: make inspect")
    return 0


if __name__ == "__main__":
    sys.exit(main())
