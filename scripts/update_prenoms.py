"""Build the bundled first-name list from the INSEE first-name file (nat2022.csv).

Source: https://www.insee.fr/fr/statistiques/7633685 (aggregated counts of births per
first name and year, no individual records). A name is kept from 1000 births since 1900.
"""

from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
from pathlib import Path

SOURCE_SHA256 = "35b05ad2fac500c1e303a7b337f9b834f0570e2ee90ed90a2537c0a9c473d44d"
MIN_BIRTHS = 1000


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.csv.read_bytes()).hexdigest() != SOURCE_SHA256:
        parser.error("download the unmodified nat2022.csv from the INSEE page above")
    births: collections.Counter[str] = collections.Counter()
    with args.csv.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter=";"):
            if not row["preusuel"].startswith("_"):
                births[row["preusuel"]] += int(row["nombre"])
    names = sorted(name for name, count in births.items() if count >= MIN_BIRTHS and len(name) >= 3)
    dest = Path(__file__).resolve().parents[1] / "medanonymize" / "prenoms.txt.gz"
    dest.write_bytes(gzip.compress(("\n".join(names) + "\n").encode(), mtime=0))
    print(f"{len(names)} names in {dest.name}")


if __name__ == "__main__":
    main()
