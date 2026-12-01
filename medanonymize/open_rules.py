"""Patterns for free-form text: names found by a first-name list, form digits, bare identifiers.

These rules do not rely on the layout of a letter. The first names come from the INSEE
first-name file (aggregated counts, see `scripts/update_prenoms.py`).
"""

from __future__ import annotations

import gzip
import re
import unicodedata
from functools import cache
from importlib.resources import files

from medanonymize.dates import MONTH_PATTERN

_TOKEN = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*\.?")
_GAP = re.compile(r"[ \t]{1,2}")

# First names that are also common words, places or months: never enough on their own.
AMBIGUOUS = frozenset("""
    AIME AIMEE ALPHA AMBRE ANGE AVRIL BLANCHE CERISE CLAIRE CLEMENT CONSTANT DAY DESIRE DOUCE
    FELICITE FLEUR FRANCE GRACE JADE JAN JUIN JUSTE LOURDES LUNE LYS MAI MAN MARINE MAX MAY
    MODESTE NANCY NOEL OLIVE PARFAIT PARIS PERLE PRUDENCE PRUNE REINE ROSE SAINT SOLEIL VAL
    VICTOIRE VIOLETTE
""".split())
_SPECIES = frozenset({"coli", "aureus", "pylori", "difficile", "aeruginosa", "pneumoniae",
                      "influenzae", "faecalis", "albicans", "epidermidis"})


def _fold(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word.upper())
                   if not unicodedata.combining(c))


@cache
def first_names() -> frozenset[str]:
    raw = files("medanonymize").joinpath("prenoms.txt.gz").read_bytes()
    return frozenset(_fold(name) for name in gzip.decompress(raw).decode().split())


def _given(word: str) -> bool:
    names = first_names()
    parts = [part for part in re.split(r"[-'’]", _fold(word.rstrip("."))) if part]
    return bool(parts) and all(part in names for part in parts) and not all(
        part in AMBIGUOUS for part in parts)


def given_name_runs(text: str, stop: set[str], is_protected) -> list[tuple[int, int]]:
    """Runs of adjacent capitalised words on one line that contain a known first name.

    `Azila Marie`, `MOREL Bertha`, `CAVALIER S MARION`: every word is capitalised, none is a
    section or clinical word, at least one is a first name and another is not an initial.
    """
    spans = []
    run: list[re.Match[str]] = []

    def flush() -> None:
        words = [m for m in run if len(m[0].rstrip(".")) > 1]
        if len(words) >= 2 and any(_given(m[0]) for m in words):
            spans.append((run[0].start(), run[-1].end() - run[-1][0].endswith(".")
                          * (len(run[-1][0].rstrip(".")) > 1)))
        run.clear()

    for token in _TOKEN.finditer(text):
        word = token[0]
        bare = word.rstrip(".")
        namey = (bare[0].isupper() and (bare.isupper() or bare[1:].replace("-", "a").replace(
            "'", "a").replace("’", "a").islower() or "-" in bare)
            and bare.lower() not in stop and _fold(bare).lower() not in stop
            and not is_protected(token.start(), token.end()))
        if run and namey:
            gap = text[run[-1].end():token.start()]
            joined = bool(_GAP.fullmatch(gap)) or (
                gap == ", " and run[-1][0].isupper() and len(run[-1][0]) > 2 and _given(word))
            namey_break = not joined or (run[-1][0].endswith(".") and len(run[-1][0]) > 2)
        else:
            namey_break = True
        if run and namey_break:
            flush()
        if namey:
            run.append(token)
    flush()
    return spans


RE_INITIAL_NAME = re.compile(
    r"(?<![\w.])[A-ZÀ-Ÿ](?:[.-]?[A-ZÀ-Ÿ]|-[A-ZÀ-Ÿ][a-zà-ÿ]+)?\.?[ \t]"
    r"[A-ZÀ-Ÿ][A-Za-zÀ-ÿ]{2,24}(?:[-'’][A-ZÀ-Ÿ][A-Za-zÀ-ÿ]+)*(?![\w'’])"
)
_NEAR_PHONE = re.compile(r"[ \t]+\(?\+?\d{2}\)?[ .]\d{2}[ .]\d{2}")
_INITIAL_DOT = re.compile(r"^[^ \t]*\.[ \t]")


def initial_name_lists(text: str, stop: set[str], is_protected) -> list[tuple[int, int]]:
    """`R. Martin, E. Durand`: initial and surname, at least two in a row or before a phone."""
    found = []
    for match in RE_INITIAL_NAME.finditer(text):
        surname = match[0].split()[-1]
        if (surname.lower() in stop or surname.lower() in _SPECIES
                or is_protected(*match.span())):
            continue
        found.append(match)
    spans = []
    for i, match in enumerate(found):
        dotted = bool(_INITIAL_DOT.match(match[0]))
        neighbour = any(
            0 <= other.start() - match.end() <= 3 or 0 <= match.start() - other.end() <= 3
            for other in found[max(0, i - 1):i + 2] if other is not match)
        if (dotted and neighbour) or _NEAR_PHONE.match(text, match.end()):
            spans.append(match.span())
    return spans


# Form boxes: one digit per box, read as digits separated by single spaces.
RE_BOXED_DIGITS = re.compile(
    r"(?<![\w.,/])\d{1,2}(?:[ \t](?:\.[ \t])?\d(?!\d)){6,30}(?![ \t]?[.,]?\d|\w)")
RE_LONG_NUMBER = re.compile(r"(?<![\w.,/+\-])\d{8,15}(?![\w]|[.,/]\d)")
RE_STAY_CUE = re.compile(r"(?i)\b(?:visite|s[ée]jour|venue|admission|dossier|nda)\b[^\d\n]{0,12}$")
RE_ID_CUE = re.compile(
    r"(?i)\b(?:visite|dossier|s[ée]jour|identification(?:[ \t]+patient)?|identifiant|ipp?|nip|id)"
    r"(?:[ \t]+(?:n[°ºo]|num[ée]ro))?[ \t]*[:=]?[ \t]*(?=[A-Za-z0-9]*\d)([A-Za-z0-9]{6,16})\b")
RE_PIPE_DATE = re.compile(r"(?<![\d|])(?:0?[1-9]|[12]\d|3[01])\|(?:0?[1-9]|1[0-2])\|(?:19|20)\d{2}(?![\d|])")
RE_COMMA_DATE = re.compile(
    rf"(?i)\b(?:0?[1-9]|[12]\d|3[01]),[ \t]*(?:{MONTH_PATTERN})[ \t]+(?:19|20)\d{{2}}\b")
_UNITS = (r"(?:un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|"
          r"quinze|seize|vingt|trente|quarante|cinquante|soixante|cent|et)")
_NUMBER_WORDS = rf"{_UNITS}(?:[ \t-]+{_UNITS})*"
RE_WORD_DATE = re.compile(
    rf"(?i)\b(?:(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)[ \t]+)?"
    rf"(?:premier|{_NUMBER_WORDS})[ \t]+(?:{MONTH_PATTERN})[ \t]+"
    rf"(?:deux[ \t-]+mille|mille[ \t-]+neuf[ \t-]+cent)(?:[ \t-]+{_NUMBER_WORDS})?\b")
RE_YEAR = re.compile(
    r"(?i)(?:\b(?:en|depuis|fin|d[ée]but|courant|vers|ann[ée]e|[ée]t[ée]|hiver|printemps|automne)"
    r"[ \t]+|\()((?:19|20)\d{2})(?![\d/.\-]\d|\w)")


def numeric_spans(text: str) -> list[tuple[int, int, str]]:
    """Boxed digits, bare long numbers, cued identifiers and dates in unusual notations."""
    spans: list[tuple[int, int, str]] = []
    for match in RE_BOXED_DIGITS.finditer(text):
        count = sum(c.isdigit() for c in match[0])
        spans.append((*match.span(), "DATE" if count <= 8 else "SECU"))
    for match in RE_LONG_NUMBER.finditer(text):
        digits = match[0]
        if len(digits) >= 13:
            label = "SECU" if digits[0] in "12" else ""
        elif len(digits) == 12:
            label = ""
        else:
            label = "NDA" if RE_STAY_CUE.search(text[max(0, match.start() - 40):match.start()]) else "IPP"
        if label:
            spans.append((*match.span(), label))
    for match in RE_ID_CUE.finditer(text):
        cue = match[0].lower()
        stay = cue.startswith(("visite", "dossier", "s"))
        spans.append((*match.span(1), "NDA" if stay else "IPP"))
    for regex in (RE_PIPE_DATE, RE_COMMA_DATE, RE_WORD_DATE):
        spans.extend((*match.span(), "DATE") for match in regex.finditer(text))
    spans.extend((*match.span(1), "DATE") for match in RE_YEAR.finditer(text))
    return spans
