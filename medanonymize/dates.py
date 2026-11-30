"""
Traitement des dates : conservation, masquage ou décalage cohérent.

Trois politiques, parce qu'aucune n'est bonne dans tous les cas :

``keep``
    Les dates de soins restent intactes. Aucun biais analytique — les délais, la
    chronologie et la saisonnalité sont exacts. En contrepartie, une date d'admission
    est un quasi-identifiant : croisée avec un autre registre, elle peut suffire à
    ré-identifier un patient.

``tag``
    Les dates deviennent ``<DATE>``. Le risque disparaît, mais **c'est cette option
    qui introduit un biais** : plus de délai diagnostic-traitement, plus d'ordre des
    événements, plus de durée de séjour. Toute analyse d'évolution devient impossible.

``shift``
    Un décalage secret par patient préserve les écarts entre dates précises.
    La même politique s'applique par défaut à la date de naissance.
"""

from __future__ import annotations

import hmac
import os
import re
import secrets
import stat
import tempfile
import unicodedata
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from medanonymize.errors import MedAnonymizeError

DateMode = Literal["keep", "tag", "shift"]

#: Amplitude du décalage, en jours. Assez large pour casser le recoupement, assez
#: étroite pour préserver la plausibilité clinique (saison, âge).
SHIFT_RANGE_DAYS = 364

MONTH_NAMES = {
    "janvier": 1, "fevrier": 2, "février": 2, "mars": 3, "avril": 4, "mai": 5,
    "juin": 6, "juillet": 7, "aout": 8, "août": 8, "septembre": 9,
    "octobre": 10, "novembre": 11, "decembre": 12, "décembre": 12,
    "janv": 1, "fev": 2, "fév": 2, "fevr": 2, "févr": 2, "avr": 4, "juill": 7, "juil": 7,
    "sept": 9, "sep": 9, "oct": 10, "nov": 11, "dec": 12, "déc": 12,
}
MONTH_LABELS = {
    1: "janvier", 2: "février", 3: "mars", 4: "avril", 5: "mai", 6: "juin",
    7: "juillet", 8: "août", 9: "septembre", 10: "octobre", 11: "novembre",
    12: "décembre",
}

MONTH_PATTERN = "|".join(sorted(MONTH_NAMES, key=len, reverse=True))
NUMERIC_DATE_PATTERN = (
    r"(?:\d{4}[ \t]*[/.-][ \t]*\d{1,2}[ \t]*[/.-][ \t]*\d{1,2}|"
    r"\d{1,2}[ \t]*[/.-][ \t]*\d{1,2}[ \t]*[/.-][ \t]*\d{2,4})(?![/.]\d{2})"
)
RE_NUM_SLASH = re.compile(r"^(\d{1,2})[ \t]*([/.\-])[ \t]*(\d{1,2})[ \t]*\2[ \t]*(\d{2,4})$")
RE_NUM_ISO = re.compile(r"^(\d{4})[ \t]*([/.\-])[ \t]*(\d{1,2})[ \t]*\2[ \t]*(\d{1,2})$")
RE_LITTERALE = re.compile(
    r"^(\d{1,2})(er)?[ \t]+([A-Za-zÀ-ÿ]+)\.?[ \t]+(\d{2,4})$", re.IGNORECASE
)
_WEEKDAY = r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"
_DAY = r"(?:0?[1-9]|[12]\d|3[01])(?:er)?"
_ABBREVIATED_MONTH = "|".join(key for key in MONTH_NAMES if len(key) <= 5 and key not in (
    "mars", "avril", "mai", "juin", "août", "aout",
))
_MONTH = rf"(?:(?:{_ABBREVIATED_MONTH})\b\.|(?:{MONTH_PATTERN})\b)"
_PERIOD = r"(?:d[ée]but[ \t]+|fin[ \t]+|mi[ \t-]+)"
FULL_PROSE_DATE = rf"{_DAY}[ \t]+{_MONTH}\.?[ \t]+\d{{2,4}}\b(?![ \t]*(?:ans?|ann[ée]es?)\b)"
RE_FULL_DATE = re.compile(
    rf"\b(?:{_WEEKDAY}[ \t]+)?(?:{NUMERIC_DATE_PATTERN}\b|{FULL_PROSE_DATE})",
    re.IGNORECASE,
)
RE_PROSE_DATE = re.compile(
    rf"\b(?:{_WEEKDAY}[ \t]+)?(?:(?P<from>du[ \t]+)?(?P<first>{_DAY})[ \t]+au[ \t]+)?"
    rf"(?P<day>{_DAY})[ \t]+(?P<month>{_MONTH})(?![\w/])",
    re.IGNORECASE,
)
RE_MONTH_DATE = re.compile(
    rf"\b(?P<period>{_PERIOD})?(?P<month>{_MONTH})[ \t]+(?P<year>\d{{4}})\b",
    re.IGNORECASE,
)
RE_PARTIAL_NUMERIC_DATE = re.compile(
    r"(?<![\w+./-])(?P<day>0?[1-9]|[12]\d|3[01])[ \t]*(?P<sep>[/.])[ \t]*"
    r"(?P<month>0?[1-9]|1[0-2])(?!\w|[ \t]*[/.\-][ \t]*\d)",
)
RE_WEEKDAY = re.compile(rf"^{_WEEKDAY}[ \t]+", re.IGNORECASE)
RE_LETTER_DATE = re.compile(
    r"(?:^[ \t]*[A-ZÀ-Ÿ][A-Za-zÀ-ÿ'’ -]{1,60},[ \t]+(?i:le)[ \t]+|"
    r"\b(?i:date[ \t]+du[ \t]+courrier)[ \t]*:[ \t]*)"
    rf"((?i:(?:{_WEEKDAY}[ \t]+)?(?:{NUMERIC_DATE_PATTERN}\b|{FULL_PROSE_DATE})))",
    re.MULTILINE,
)
_KEY_BYTES = 32


def _read_key(path: Path) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError
        key = stream.read(_KEY_BYTES + 1)
        if len(key) != _KEY_BYTES:
            raise ValueError
        if os.name == "posix":
            os.fchmod(stream.fileno(), 0o600)
    return key


def load_local_key() -> bytes:
    configured = os.environ.get("MEDANONYMIZE_KEY_FILE")
    try:
        path = (Path(configured).expanduser() if configured
                else Path.home() / ".config" / "medanonymize" / "key")
        try:
            return _read_key(path)
        except FileNotFoundError:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".date-key-", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                if os.name == "posix":
                    os.fchmod(stream.fileno(), 0o600)
                stream.write(secrets.token_bytes(_KEY_BYTES))
            try:
                os.link(temporary, path)
            except FileExistsError:
                pass
            return _read_key(path)
        finally:
            Path(temporary).unlink()
    except (OSError, RuntimeError, ValueError):
        raise MedAnonymizeError("Impossible de charger la clé locale de pseudonymisation.") from None


def patient_offset(patient_key: str) -> int:
    """Calculer un décalage non nul à partir de la clé locale."""
    digest = hmac.digest(load_local_key(), b"date-shift\0" + patient_key.encode(), "sha256")
    magnitude = int.from_bytes(digest[:4], "big") % SHIFT_RANGE_DAYS
    sign = -1 if digest[4] % 2 else 1
    return sign * (magnitude + 1)


def _expand_year(raw: str) -> int:
    """
    Compléter une année à deux chiffres.

    Le pivot est l'année courante et non une constante : un compte rendu ne contient
    pas de date future, donc `12/04/58` désigne 1958, pas 2058.
    """
    year = int(raw)
    if year >= 100:
        return year
    candidate = 2000 + year
    return candidate if candidate <= date.today().year else 1900 + year


def parse_date(raw: str) -> tuple[date, str] | None:
    """
    Analyser une date française. Retourne `(date, format)` ou `None`.

    Le format est conservé pour réécrire la date décalée à l'identique.
    """
    text = RE_WEEKDAY.sub("", unicodedata.normalize("NFC", raw.strip()))

    match = RE_NUM_SLASH.match(text)
    if match:
        day, sep, month, year = match.group(1), match.group(2), match.group(3), match.group(4)
        try:
            parsed = date(_expand_year(year), int(month), int(day))
        except ValueError:
            return None
        pad = len(day) == 2
        return parsed, f"num:{sep}:{int(pad)}:{len(year)}"

    match = RE_NUM_ISO.match(text)
    if match:
        year, sep, month, day = match.group(1), match.group(2), match.group(3), match.group(4)
        try:
            parsed = date(int(year), int(month), int(day))
        except ValueError:
            return None
        return parsed, f"iso:{sep}"

    match = RE_LITTERALE.match(text)
    if match:
        day, ordinal, month_name, year = match.groups()
        month = MONTH_NAMES.get(month_name.lower())
        if not month:
            return None
        try:
            parsed = date(_expand_year(year), month, int(day))
        except ValueError:
            return None
        return parsed, f"txt:{int(bool(ordinal))}:{len(year)}"

    return None


def letter_date(text: str) -> date | None:
    for match in RE_LETTER_DATE.finditer(text):
        parsed = parse_date(match[1])
        if parsed:
            return parsed[0]
    return None


def format_date(value: date, fmt: str) -> str:
    """Réécrire une date dans le format d'origine."""
    kind, *rest = fmt.split(":")

    if kind == "num":
        sep, pad, year_len = rest[0], rest[1] == "1", int(rest[2])
        day = f"{value.day:02d}" if pad else str(value.day)
        month = f"{value.month:02d}" if pad else str(value.month)
        year = f"{value.year % 100:02d}" if year_len <= 2 else str(value.year)
        return f"{day}{sep}{month}{sep}{year}"

    if kind == "iso":
        sep = rest[0]
        return f"{value.year}{sep}{value.month:02d}{sep}{value.day:02d}"

    ordinal, year_len = rest[0] == "1", int(rest[1])
    day = "1er" if (ordinal and value.day == 1) else str(value.day)
    year = f"{value.year % 100:02d}" if year_len <= 2 else str(value.year)
    return f"{day} {MONTH_LABELS[value.month]} {year}"


def _nearest_date(day: int, month: int, anchor: date) -> date | None:
    candidates = []
    for year in (anchor.year, anchor.year - 1, anchor.year + 1):
        try:
            candidates.append(date(year, month, day))
        except ValueError:
            continue
    return min(candidates, key=lambda value: abs(value - anchor), default=None)


def _shift_partial(raw: str, delta: timedelta, anchor: date | None) -> str | None:
    month_date = RE_MONTH_DATE.fullmatch(raw)
    if month_date:
        month = MONTH_NAMES[month_date["month"].casefold().rstrip(".")]
        year = int(month_date["year"])
        start, end = 1, monthrange(year, month)[1]
        period = (month_date["period"] or "").strip(" -\t").casefold()
        if period in ("début", "debut"):
            end = 10
        elif period == "mi":
            start, end = 11, 20
        elif period == "fin":
            start = 21
        lo, hi = (date(year, month, day) + delta for day in (start, end))
        first_month, last_month = (f"{value.month:02d}/{value.year:04d}" for value in (lo, hi))
        if first_month == last_month == f"{month:02d}/{year:04d}":
            return None
        return first_month if first_month == last_month else f"{first_month} à {last_month}"

    if anchor is None:
        return None
    raw = RE_WEEKDAY.sub("", raw)
    numeric = RE_PARTIAL_NUMERIC_DATE.fullmatch(raw)
    prose = RE_PROSE_DATE.fullmatch(raw)
    if numeric:
        value = _nearest_date(int(numeric["day"]), int(numeric["month"]), anchor)
        if value:
            value += delta
            sep = numeric["sep"]
            return f"{value.day:02d}{sep}{value.month:02d}"
    elif prose:
        month = MONTH_NAMES[prose["month"].casefold().rstrip(".")]
        value = _nearest_date(int(prose["day"].lower().removesuffix("er")), month, anchor)
        if value:
            shifted = value + delta
            if not prose["first"]:
                return f"{shifted.day} {MONTH_LABELS[shifted.month]}"
            first_day = int(prose["first"].lower().removesuffix("er"))
            first = date(value.year, month, first_day)
            if first <= value:
                first += delta
                month_prefix = f" {MONTH_LABELS[first.month]}" if first.month != shifted.month else ""
                return (
                    f"{prose['from'] or ''}{first.day}{month_prefix} au "
                    f"{shifted.day} {MONTH_LABELS[shifted.month]}"
                )
    return None


def shift_date(raw: str, offset_days: int, *, anchor: date | None = None) -> str | None:
    """Décaler une date, ou retourner None quand un décalage sûr est impossible."""
    delta = timedelta(days=offset_days)
    parsed = parse_date(raw)
    try:
        if parsed:
            value, fmt = parsed
            return format_date(value + delta, fmt)
        return _shift_partial(unicodedata.normalize("NFC", raw.strip()), delta, anchor)
    except (ValueError, OverflowError):
        return None
