"""Synthetic training text for the local tagger.

Three sources, all fictitious:

* the dev part of the eds-pseudo templates (`benchmarks/independent/split.json`), where
  every annotated value is replaced by a random one of the same shape, as the eds-pseudo
  generator does (`scripts/generate_dataset.py`, BSD-3-Clause). Held-out templates are
  never read;
* the family 1 letter generator, with seeds that are neither its dev nor its held-out seed;
* the family 2 memo generator, with a seed other than its held-out seed.

Replacement names come from two INSEE files of aggregated counts (no individual records):
first names (`nat2022.csv`) and surnames (`noms2008nat_txt.txt`); communes come from the
commune list bundled with the package. The register of deceased persons used by the
eds-pseudo generator lists individuals and is not used here.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import random
import re
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from importlib.resources import files
from pathlib import Path

from benchmarks.hard import family2
from benchmarks.hard import generator as family1
from benchmarks.independent.score import load_split

SOURCES = {
    "nat2022.csv": {
        "url": "https://www.insee.fr/fr/statistiques/fichier/7633685/nat2022_csv.zip",
        "sha256": "35b05ad2fac500c1e303a7b337f9b834f0570e2ee90ed90a2537c0a9c473d44d",
    },
    "noms2008nat_txt.txt": {
        "url": "https://www.insee.fr/fr/statistiques/fichier/3536630/noms2008nat_txt.zip",
        "sha256": "a2e9f96883e787171abd9ce664889426484479b0bbb1db4c78965e7a49304fb4",
    },
}
FAMILY1_RESERVED = {7001, 7919}
FAMILY1_SEEDS = tuple(range(8100, 8104))
FAMILY2_SEED = 5171
LABELS = ("NOM", "DATE", "DATE_NAISSANCE", "TEL", "MAIL", "ADRESSE", "ZIP", "VILLE", "HOPITAL",
          "SECU", "IPP", "NDA", "ID_PRO", "CHAMBRE", "PROFESSION", "PLAQUE", "URL", "AGE")
MERGED = {"PRENOM": "NOM", "CODE_POSTAL": "ZIP", "FINESS": "ID_PRO"}
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
          "septembre", "octobre", "novembre", "décembre")
SHORT_MONTHS = ("janv", "févr", "mars", "avr", "mai", "juin", "juil", "août", "sept", "oct",
                "nov", "déc")
WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
STREETS = ("rue", "avenue", "boulevard", "impasse", "allée", "chemin", "place", "route",
           "passage", "quai", "square", "cours")
FACILITIES = ("Hôpital", "Clinique", "Centre hospitalier", "CHU", "CH", "Polyclinique",
              "Institut", "Hôpital privé", "Groupe hospitalier", "Centre médical")
DOMAINS = ("exemple.fr", "courriel.example", "sante.example", "mail.example", "poste.example")
_UNITS = ("zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix",
          "onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit",
          "dix-neuf")
_TENS = {20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante", 60: "soixante"}


@dataclass
class Sample:
    text: str
    entities: list[tuple[int, int, str]]
    source: str


def _checked(path: Path) -> Path:
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCES[path.name]["sha256"]:
        raise RuntimeError(f"{path.name} differs from the INSEE file this project was built with")
    return path


@cache
def name_lists(directory: Path) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """First names, surnames and communes used as replacement values."""
    births: dict[str, int] = {}
    with _checked(directory / "nat2022.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter=";"):
            if not row["preusuel"].startswith("_"):
                births[row["preusuel"]] = births.get(row["preusuel"], 0) + int(row["nombre"])
    first = tuple(sorted(name for name, count in births.items() if count >= 200 and len(name) > 2))
    surnames = []
    with _checked(directory / "noms2008nat_txt.txt").open(encoding="latin-1", newline="") as file:
        for row in csv.reader(file, delimiter="\t"):
            if row[0] != "NOM" and row[0] != "AUTRES NOMS" and sum(map(int, row[1:])) >= 100:
                surnames.append(row[0])
    communes = gzip.decompress(
        files("medanonymize").joinpath("communes.txt.gz").read_bytes()).decode().split("\n")
    return first, tuple(surnames), tuple(name for name in communes if name)


def _number_words(n: int) -> str:
    if n < 20:
        return _UNITS[n]
    if n < 70:
        tens, unit = n // 10 * 10, n % 10
        return _TENS[tens] + ("" if not unit else " et un" if unit == 1 else f"-{_UNITS[unit]}")
    if n < 80:
        return "soixante-" + _UNITS[n - 60] if n != 71 else "soixante et onze"
    if n < 100:
        return "quatre-vingt" + ("s" if n == 80 else f"-{_UNITS[n - 80]}")
    raise ValueError(n)


def _year_words(year: int) -> str:
    head = "deux mille" if year >= 2000 else "mille neuf cent"
    rest = year % 100 if year < 2000 else year - 2000
    return head + (f" {_number_words(rest)}" if rest else "")


def _cased(value: str, like: str) -> str:
    letters = [c for c in like if c.isalpha()]
    if letters and all(c.isupper() for c in letters) and len(letters) > 1:
        return value.upper()
    if letters and all(c.islower() for c in letters):
        return value.lower()
    return "-".join(part.capitalize() for part in value.split("-")) if "-" in value else " ".join(
        part.capitalize() for part in value.split(" "))


def _digits_like(rng: random.Random, original: str) -> str:
    return "".join(str(rng.randrange(10)) if c.isdigit() else c for c in original)


class Faker:
    """Replacement values, consistent for one document."""

    def __init__(self, rng: random.Random, directory: Path) -> None:
        self.rng = rng
        self.first, self.surnames, self.communes = name_lists(directory)
        self.memo: dict[tuple[str, str], str] = {}
        self.person = (rng.choice(self.first), rng.choice(self.surnames))

    def _date(self, birth: bool) -> date:
        start = date(1925, 1, 1) if birth else date(2005, 1, 1)
        return start + timedelta(days=self.rng.randrange(365 * (80 if birth else 28)))

    def name(self, original: str, given: bool) -> str:
        key = ("P" if given else "N", original.lower())
        if key not in self.memo:
            pool = self.first if given else self.surnames
            value = self.rng.choice(pool)
            if not given and self.rng.random() < 0.08:
                value += "-" + self.rng.choice(pool)
            if given and " " in original.strip() or (given and self.rng.random() < 0.05):
                value += ("-" if "-" in original else " ") + self.rng.choice(pool)
            self.memo[key] = value
        value = self.memo[key]
        bare = re.sub(r"[^\w]", "", original)
        if len(bare) <= 2 and (original.endswith(".") or bare.isupper()):
            initials = [part[0] for part in re.split(r"[- ]", value) if part][:max(1, len(bare))]
            joiner = "-" if "-" in original else "." if original.count(".") > 1 else ""
            return joiner.join(initials) + ("." if original.endswith(".") else "")
        return _cased(value, original)

    def date(self, original: str, birth: bool) -> str:
        rng, day = self.rng, self._date(birth)
        digits = sum(c.isdigit() for c in original)
        if re.fullmatch(r"[\d ]+(?: ?\. ?[\d ]+)*", original) and " " in original and digits >= 6:
            compact = iter(f"{day:%d%m%Y}"[:digits].ljust(digits, "0"))
            return "".join(next(compact) if c.isdigit() else c for c in original)
        if match := re.fullmatch(r"(\d{1,2})(\D{1,3})(\d{1,2})(\D{1,3})(\d{2,4})", original):
            year = f"{day.year}" if len(match[5]) == 4 else f"{day.year % 100:02d}"
            pad = len(match[1]) == 2 or rng.random() < 0.5
            head = f"{day.day:02d}" if pad else str(day.day)
            month = f"{day.month:02d}" if len(match[3]) == 2 or pad else str(day.month)
            return f"{head}{match[2]}{month}{match[4]}{year}"
        if re.search(r"\b(?:mille|cent)\b", original.lower()):
            value = f"{'premier' if day.day == 1 else _number_words(day.day)} " \
                    f"{MONTHS[day.month - 1]} {_year_words(day.year)}"
            if original.split()[0].lower() in WEEKDAYS:
                value = f"{WEEKDAYS[day.weekday()]} {value}"
            return _cased(value, original) if original[:1].isupper() else value
        if re.search(r"[A-Za-zÀ-ÿ]{3,}", original):
            months = SHORT_MONTHS if rng.random() < 0.2 else MONTHS
            month = months[day.month - 1]
            if re.search(r"[A-Z][a-zà-ÿ]{2,}", original):
                month = month.capitalize()
            if original.isupper():
                month = month.upper()
            has_day = bool(re.match(r"\D*\d{1,2}(?:er)?\D", original))
            has_year = bool(re.search(r"\d{4}|\d{2}\s*$", original))
            parts = ([str(day.day) if day.day > 1 else "1er"] if has_day else []) + [month] + (
                [str(day.year)] if has_year else [])
            value = " ".join(parts)
            if original.split()[0].lower() in WEEKDAYS:
                value = f"{WEEKDAYS[day.weekday()]} {value}"
            return value
        if re.fullmatch(r"\d{4}", original):
            return str(day.year)
        return _digits_like(rng, original)

    def value(self, label: str, original: str) -> str:
        rng = self.rng
        if label in ("NOM", "PRENOM"):
            return self.name(original, label == "PRENOM")
        if label in ("DATE", "DATE_NAISSANCE"):
            return self.date(original, label == "DATE_NAISSANCE")
        if label == "TEL":
            value = _digits_like(rng, original)
            lead = re.search(r"\d", value)
            if lead and original[lead.start()] == "0":
                second = lead.start() + 1
                if second < len(value) and value[second].isdigit():
                    value = value[:second] + str(rng.randint(1, 9)) + value[second + 1:]
                value = value[:lead.start()] + "0" + value[lead.start() + 1:]
            return value
        if label == "VILLE":
            city = rng.choice(self.communes)
            suffix = re.search(r"(?i)[ \t]+cedex(?:[ \t]+\d+)?$", original)
            return _cased(city, original) + (suffix[0] if suffix else "")
        if label == "MAIL":
            first, last = self.person
            local = rng.choice((f"{first}.{last}", f"{first[0]}.{last}", f"{first}{rng.randrange(99)}",
                                f"{last}.{first}", f"{first}_{last}"))
            return f"{local.lower().replace(' ', '')}@{rng.choice(DOMAINS)}"
        if label == "ADRESSE":
            street = f"{rng.choice(STREETS)} {rng.choice(('', 'de ', 'du ', 'des ', 'de la '))}" \
                     f"{rng.choice(self.surnames if rng.random() < 0.6 else self.communes).title()}"
            lead = re.match(r"\d+(?:[ ]?(?:bis|ter))?,?[ \t]*", original)
            number = _digits_like(rng, lead[0]) if lead else ""
            tail = re.search(r",[ \t]*(?:APPT|appt|Appt|STUDIO|bat|Bât|BAT)[^,]*$", original)
            return _cased(number + street, original) + (_digits_like(rng, tail[0]) if tail else "")
        if label == "HOPITAL":
            if len(original) <= 5 or rng.random() < 0.25:
                return original
            name = rng.choice(self.surnames if rng.random() < 0.5 else self.communes).title()
            if not re.match(r"(?i)h[ôo]pital|clinique|centre|ch\b|chu\b|institut|poly|groupe", original):
                return _cased(name, original)
            return _cased(f"{rng.choice(FACILITIES)} {rng.choice(('', 'de ', 'du '))}{name}", original) \
                if not original.isupper() else f"{rng.choice(FACILITIES)} {name}".upper()
        return _digits_like(rng, original)


def substitute(text: str, entities: list[dict], rng: random.Random, directory: Path,
               labels: frozenset[str] | None = None) -> Sample:
    """Replace annotated values and return the new text with its spans."""
    faker = Faker(rng, directory)
    parts: list[str] = []
    spans: list[tuple[int, int, str]] = []
    cursor = size = 0
    for item in sorted(entities, key=lambda item: item["start"]):
        if item["start"] < cursor:
            continue
        gap = text[cursor:item["start"]]
        parts.append(gap)
        size += len(gap)
        original = text[item["start"]:item["end"]]
        value = original if labels is not None and item["label"] not in labels else \
            faker.value(item["label"], original)
        label = MERGED.get(item["label"], item["label"])
        if label in LABELS and value:
            spans.append((size, size + len(value), label))
        parts.append(value)
        size += len(value)
        cursor = item["end"]
    parts.append(text[cursor:])
    return Sample("".join(parts), spans, "")


def _normalised(entities: list[dict]) -> list[dict]:
    return [{**item, "label": {"ADDRESSE": "ADRESSE"}.get(item["label"], item["label"])}
            for item in entities]


def build(directory: Path, *, per_template: int = 40, seed: int = 20261130,
          exclude: frozenset[str] = frozenset()) -> list[Sample]:
    """All training samples. `exclude` holds dev template identifiers kept for validation."""
    if FAMILY1_RESERVED & set(FAMILY1_SEEDS) or family2.SEED == FAMILY2_SEED:
        raise RuntimeError("training seeds overlap an evaluation seed")
    rng = random.Random(seed)
    samples: list[Sample] = []
    for snippet in load_split("dev"):
        if snippet.doc_id in exclude:
            continue
        for _ in range(per_template):
            sample = substitute(snippet.text, _normalised(snippet.entities), rng, directory)
            sample.source = "templates"
            samples.append(sample)
    names = frozenset({"NOM", "PRENOM"})
    reports = [report for s in FAMILY1_SEEDS for report in family1.generate(24, s)]
    memo_rng = random.Random(FAMILY2_SEED)
    reports += [family2._memo(memo_rng, i) for i in range(96)]
    for i, report in enumerate(reports):
        entities = [{"start": e["start"], "end": e["end"], "label": e["label"]}
                    for e in report.entities]
        # Half of the letters keep the generator's own names, half receive register names.
        keep_names = i % 2 == 0
        sample = substitute(report.text, entities, rng, directory,
                            labels=frozenset() if keep_names else names)
        sample.source = "family1" if i < 24 * len(FAMILY1_SEEDS) else "family2"
        samples.append(sample)
    return samples
