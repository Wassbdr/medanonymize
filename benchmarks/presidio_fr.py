"""Additional French recognizers for the Presidio benchmark configuration."""

from __future__ import annotations

import gzip
import re
import unicodedata
from collections import defaultdict
from functools import cache
from importlib.resources import files

_SEP = r"[ \t.\u00a0\u202f-]?"
_GAP = r"[ \t*]*(?:[:|][ \t*]*)?"
_MONTH = (
    r"(?:janv(?:ier)?|f[ée]vr?(?:ier)?|mars|avr(?:il)?|mai|juin|juil(?:let)?|"
    r"ao[uû]t|sept(?:embre)?|oct(?:obre)?|nov(?:embre)?|d[ée]c(?:embre)?)\.?"
)
_DAY = r"(?:0?[1-9]|[12][0-9]|3[01])(?:er)?"
_WD = r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"
_YEAR = r"(?:18|19|20|21)\d{2}"
_NAME_TOKEN = r"[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ'’\-]+(?:-[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ'’\-]+)*|[A-ZÀ-ÖØ-Þ]{2,}"
_NAME = rf"(?:{_NAME_TOKEN})(?:[ \t]+(?:(?:de|du|des|le|la|van|von|der)[ \t]+){{0,3}}(?:{_NAME_TOKEN})){{0,3}}"
_INITIAL = r"[A-ZÀ-ÖØ-Þ]\."
_CIVILITY = r"m(?:\.|me|lle)?|monsieur|madame|mademoiselle|dr\.?|pr\.?|docteur|professeur"
_STREET = r"rue|avenue|av\.|boulevard|bd\.|route|chemin|impasse|place|all[ée]e|quai|passage|cours"
_WORD = re.compile(r"[^\W\d_]+")
_NIR = re.compile(
    rf"(?<!\w)[1278]{_SEP}\d{{2}}{_SEP}(?:0[1-9]|1[0-2]|[2-9][0-9]){_SEP}"
    rf"(?:\d{{2}}|2[AB]){_SEP}\d{{3}}{_SEP}\d{{3}}{_SEP}\d{{2}}(?!\w)",
    re.IGNORECASE,
)
_CLINICAL_DATE = re.compile(r"(?:\b(?:TA|PA|EVA|EN|MMS|MMSE|score|GCS|Glasgow))[ \t:=]*$", re.I)
_POSTAL = re.compile(r"\b(?P<code>\d{5})[ \t]+(?=[A-ZÀ-ÖØ-Þ])")
_CITY_CUE = re.compile(
    rf"(?im)\b(?:vit|habite|r[ée]side|domicili[ée]e?|n[ée]e?)\s+[àa]\s+|"
    rf"\b(?:originaire|commune)\s+d(?:e\s+|['’])|\b(?:ville|commune|domicile){_GAP}"
)
_CITY_TAIL = re.compile(r"(?i)[ \t]*(?:cedex\b|,[ \t]+le\b)")
_CITY_END = re.compile(r"[ \t'’\-‑–]+")


def _digits(count: int) -> str:
    return rf"\d(?:{_SEP}\d){{{count - 1}}}"


def _cued(cue: str, value: str) -> str:
    return rf"(?i)(?:\b(?:{cue})){_GAP}(?P<value>{value})(?!\w)"


_PATTERNS = {
    "FR_IPP": _cued(r"IPP|identifiant patient", rf"(?:{_digits(10)}|{_digits(8)}|{_digits(9)})"),
    "FR_NDA": _cued(
        r"NDA|n(?:°|um[ée]ro) d['’]admission|s[ée]jour|dossier(?: patient)?",
        r"(?:[A-Z]{1,3}-?\d{5,12}|\d(?:[ -]?\d){5,11})",
    ),
    "FR_RPPS": _cued(r"RPPS", rf"1{_SEP}{_digits(10)}"),
    "FR_ADELI": _cued(r"ADELI", _digits(9)),
    "FR_FINESS": _cued(r"FINESS", _digits(9)),
    "FR_ID": _cued(
        r"(?:ordonnance s[ée]curis[ée]e|pr[ée]l[èe]vement|pacemaker|t[ée]l[ée]transmission)?"
        r"[ \t]*(?:n[°ºo]|num[ée]ro|s[ée]rie|r[ée]f(?:[ée]rence)?\.?)",
        r"(?:[A-Z0-9][A-Z0-9-]{4,19})",
    ),
    "FR_ROOM": _cued(r"chambre", r"[A-Z]?\d{1,4}[A-Z]?"),
    "FR_POSTCODE": _cued(r"code postal", r"\d{5}"),
    "FR_PHONE": (
        r"(?i)(?<!\w)(?P<value>(?:(?:\+|00)33[ .-]?(?:\(?0\)?[ .-]?)?|0)"
        r"[1-9](?:[ .\u00a0\u202f-]?\d){8}"
        r"(?:[ \t]*\(?[ \t]*(?:poste|p\.|ext\.?)\s*\d{2,6}\)?)?)(?!\w)"
    ),
    "FR_SHORT_PHONE": _cued(r"t[ée]l(?:[ée]phone)?\.?|standard|appeler", r"(?:1[578]|112|\d{4})\b"),
    "FR_DATE_NUM": (
        rf"(?i)(?<![\w/.,])(?P<value>{_DAY}([/.\-])(?:0?[1-9]|1[0-2])"
        r"(?:\2(?:\d{4}|\d{2}))?)(?![/.]\d|\w)"
    ),
    "FR_DATE_TEXT": (
        rf"(?i)\b(?P<value>(?:(?:du|nuit du)\s+)?(?:{_WD}\s+)?{_DAY}"
        rf"(?:\s*(?:au|à|-)\s*{_DAY})?\s+{_MONTH}(?:\s+{_YEAR})?"
        rf"|(?:(?:d[ée]but|fin|mi)[\s-]+)?{_MONTH}\s+{_YEAR}\b)(?!\w)"
    ),
    "FR_DATE_ISO": rf"(?<!\w)(?P<value>{_YEAR}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01]))(?!\w)",
    "FR_EMAIL": (
        r"(?i)(?<![\w.+-])(?P<value>[\w%+\-]+(?:\s*\.\s*[\w%+\-]+)*[ \t]*"
        r"(?:@|\[at\]|\(at\))[ \t]*[\w-]+(?:[ \t]*(?:\.|\[dot\])[ \t]*[\w-]+)+)(?!\w)"
    ),
    "FR_URL": r"(?i)(?<![\w@])(?P<value>(?:https?://|www\.)[^\s<>()|]+[^\s<>()|.,:;!?])",
    "FR_PLATE": r"(?i)(?<!\w)(?P<value>[A-Z]{2}[- ]\d{3}[- ][A-Z]{2}|\d{2,4} [A-Z]{2,3} \d{2})(?!\w)",
    "FR_ADDRESS": (
        rf"(?im)(?<!\w)(?P<value>(?:\d{{1,4}}\s*(?:bis|ter)?\s*,?\s+|(?<=habite )|"
        rf"(?<=domicile: ))(?:{_STREET})[ \t]+[^|;,.\n]{{2,65}})"
    ),
    "FR_CIVILITY": (
        rf"\b(?P<value>(?i:{_CIVILITY}))(?=[ \t]+(?:{_NAME_TOKEN}|{_INITIAL}))"
    ),
    "FR_PERSON": (
        rf"\b(?:(?i:{_CIVILITY})[ \t]+|(?i:pr[ée]nom|nom|patient(?:e)?){_GAP})"
        rf"(?P<value>(?:{_INITIAL}[ \t]*){{1,3}}(?:[ \t]*{_NAME})?|{_NAME})"
    ),
}
_REGEXES = {label: re.compile(pattern) for label, pattern in _PATTERNS.items()}


def valid_nir(value: str) -> bool:
    compact = re.sub(r"[^0-9AB]", "", value.upper())
    compact = compact[:5] + compact[5:7].replace("2A", "19").replace("2B", "18") + compact[7:]
    return compact.isdigit() and len(compact) == 15 and 97 - int(compact[:13]) % 97 == int(compact[13:])


def _fold(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", word.casefold()) if not unicodedata.combining(c))


@cache
def _gazetteer() -> dict[str, set[tuple[str, ...]]]:
    index: dict[str, set[tuple[str, ...]]] = defaultdict(set)
    with files("medanonymize").joinpath("communes.txt.gz").open("rb") as stream:
        for line in gzip.decompress(stream.read()).decode("utf-8").splitlines():
            first, *rest = map(_fold, _WORD.findall(line))
            index[first].add(tuple(rest))
    return dict(index)


def _city_end(text: str, start: int) -> int | None:
    first = _WORD.match(text, start)
    if not first:
        return None
    tails = _gazetteer().get(_fold(first[0]), set())
    if not tails:
        return None
    cursor = first.end()
    best = cursor if () in tails else None
    parts = []
    for _ in range(max(map(len, tails))):
        gap = _CITY_END.match(text, cursor)
        word = _WORD.match(text, gap.end()) if gap else None
        if word is None:
            break
        cursor = word.end()
        parts.append(_fold(word[0]))
        if tuple(parts) in tails:
            best = cursor
    return best


def french_spans(text: str) -> list[tuple[str, int, int]]:
    matches = [("FR_NIR", m.start(), m.end()) for m in _NIR.finditer(text) if valid_nir(m[0])]
    for label, regex in _REGEXES.items():
        for m in regex.finditer(text):
            start, end = m.span("value")
            if label == "FR_ID" and sum(c.isdigit() for c in m["value"]) < 5:
                continue
            if label == "FR_DATE_NUM" and (
                _CLINICAL_DATE.search(text[max(0, start - 18):start])
                or re.match(r"(?i)\s*(?:mmHg|mg|mmol|g/L)\b", text[end:end + 12])
            ):
                continue
            if label == "FR_ADDRESS":
                end = start + len(re.split(r"\s+\d{5}\s", text[start:end], maxsplit=1)[0].rstrip())
            matches.append((label, start, end))
    for m in _POSTAL.finditer(text):
        if end := _city_end(text, m.end()):
            matches.extend([("FR_POSTCODE", *m.span("code")), ("LOCATION", m.end(), end)])
    for m in _CITY_CUE.finditer(text):
        if end := _city_end(text, m.end()):
            matches.append(("LOCATION", m.end(), end))
    for m in re.finditer(r"(?m)^[A-ZÀ-ÖØ-Þ]|(?<=[(,;|])[ \t]*[A-ZÀ-ÖØ-Þ]", text):
        start = m.end() - 1
        if (end := _city_end(text, start)) and _CITY_TAIL.match(text, end):
            matches.append(("LOCATION", start, end))
    return matches


def french_recognizer():
    from presidio_analyzer import EntityRecognizer, RecognizerResult

    class FrenchRecognizer(EntityRecognizer):
        def load(self) -> None:
            _gazetteer()

        def analyze(self, text, entities, nlp_artifacts=None):
            return [
                RecognizerResult(label, start, end, 0.85)
                for label, start, end in french_spans(text) if label in entities
            ]

    return FrenchRecognizer(
        [*_PATTERNS, "FR_NIR", "LOCATION"],
        name="FrenchFormats", supported_language="fr",
    )
