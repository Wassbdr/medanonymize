"""Build the bundled commune names from the 2025 INSEE COG CSV."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
from pathlib import Path

SOURCE_SHA256 = "3f8d2913fb0bdee1f72f54706854dc0cd626ed4089bd5761ec9292db0cb12e7e"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.csv.read_bytes()).hexdigest() != SOURCE_SHA256:
        parser.error("download the unmodified INSEE 2025 commune CSV linked in docs/architecture.md")
    with args.csv.open(encoding="utf-8-sig", newline="") as file:
        names = {
            row[column]
            for row in csv.DictReader(file) if row["TYPECOM"] in {"COM", "COMA", "COMD"}
            for column in ("LIBELLE", "NCCENR") if row[column]
        }
    dest = Path(__file__).resolve().parents[1] / "medanonymize" / "communes.txt.gz"
    dest.write_bytes(gzip.compress(("\n".join(sorted(names)) + "\n").encode(), mtime=0))
    print(f"{len(names)} names in {dest.name}")


if __name__ == "__main__":
    main()
