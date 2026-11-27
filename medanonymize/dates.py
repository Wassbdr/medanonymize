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
    Décalage aléatoire, tiré une fois par document et appliqué à toutes ses dates
    (principe du *date shifting* HIPAA). Les intervalles sont préservés au jour près,
    les dates absolues ne correspondent plus à rien. C'est le compromis à privilégier
    pour une exploitation statistique.

La date de naissance est traitée séparément : c'est un identifiant direct, masqué par
défaut quelle que soit la politique choisie pour les dates de soins.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, timedelta
from typing import Literal

DateMode = Literal["keep", "tag", "shift"]

#: Amplitude du décalage, en jours. Assez large pour casser le recoupement, assez
#: étroite pour préserver la plausibilité clinique (saison, âge).
SHIFT_RANGE_DAYS = 364

MONTH_NAMES = {
    "janvier": 1, "fevrier": 2, "février": 2, "mars": 3, "avril": 4, "mai": 5,
    "juin": 6, "juillet": 7, "aout": 8, "août": 8, "septembre": 9,
    "octobre": 10, "novembre": 11, "decembre": 12, "décembre": 12,
    "janv": 1, "fevr": 2, "févr": 2, "avr": 4, "juil": 7, "sept": 9,
    "oct": 10, "nov": 11, "dec": 12, "déc": 12,
}
MONTH_LABELS = {
    1: "janvier", 2: "février", 3: "mars", 4: "avril", 5: "mai", 6: "juin",
    7: "juillet", 8: "août", 9: "septembre", 10: "octobre", 11: "novembre",
    12: "décembre",
}

MONTH_PATTERN = "|".join(MONTH_NAMES)
NUMERIC_DATE_PATTERN = (
    r"(?:\d{4}[ \t]*[/.-][ \t]*\d{1,2}[ \t]*[/.-][ \t]*\d{1,2}|"
    r"\d{1,2}[ \t]*[/.-][ \t]*\d{1,2}[ \t]*[/.-][ \t]*\d{2,4})"
)
RE_NUM_SLASH = re.compile(r"^(\d{1,2})[ \t]*([/.\-])[ \t]*(\d{1,2})[ \t]*\2[ \t]*(\d{2,4})$")
RE_NUM_ISO = re.compile(r"^(\d{4})[ \t]*([/.\-])[ \t]*(\d{1,2})[ \t]*\2[ \t]*(\d{1,2})$")
RE_LITTERALE = re.compile(
    r"^(\d{1,2})(er)?[ \t]+([A-Za-zÀ-ÿ]+)\.?[ \t]+(\d{2,4})$", re.IGNORECASE
)


def document_offset(seed: str, *, salt: str = "") -> int:
    """
    Tirer un décalage déterministe pour un document.

    Déterministe et non aléatoire à chaque appel : deux traitements du même document
    doivent produire les mêmes dates, sinon les résultats ne sont pas comparables.
    """
    digest = hashlib.sha256(f"{salt}::{seed}".encode()).digest()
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
    text = raw.strip()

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


def shift_date(raw: str, offset_days: int) -> str | None:
    """
    Décaler une date en conservant son format d'écriture.

    Retourne `None` si la date est incomplète (« 3 mai », « mars 2024 ») : décaler
    sans année est mal défini, et une date partielle porte peu de pouvoir
    ré-identifiant à elle seule.
    """
    parsed = parse_date(raw)
    if not parsed:
        return None
    value, fmt = parsed
    return format_date(value + timedelta(days=offset_days), fmt)
