"""Contextual lookup of French commune names."""

from __future__ import annotations

import gzip
import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterator
from functools import cache
from importlib.resources import files

WORD = re.compile(r"[^\W\d_]+")
CONNECTOR = re.compile(r"[ \t'’\-‑–]+")
LOCATION = re.compile(
    r"\b(?:"
    r"(?:habite|vit|r[ée]side|r[ée]sidant|domicili[ée]e?|s[ée]journe|"
    r"install[ée]e?|n[ée]e?|suivi[e]?|consult(?:ation|e)|m[ée]decin traitant)"
    r"[ \t]+(?:[àa]|au|aux|en)|"
    r"(?:retour|transfert|admission|d[ée]m[ée]nagement)(?:[ \t]+(?:pr[ée]vu[e]?|organis[ée]e?))?"
    r"[ \t]+(?:[àa]|au|aux|vers|de|du|des)|"
    r"(?:commune|ville|domicile|lieu)[ \t]*:[ \t]*|"
    r"(?:originaire|commune)[ \t]+d(?:e[ \t]+|['’])"
    r")[ \t]*",
    re.IGNORECASE,
)
COMMON_WORDS = frozenset({"tours", "nice", "sens", "vienne", "orange", "gap", "die", "dole"})
_COMMON_WORD_TAIL = re.compile(r"(?=[ \t]*(?:[,.;!?|)\n]|$|[Cc][Ee][Dd][Ee][Xx]\b))")


def _word(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", word.casefold())
                   if not unicodedata.combining(c)).replace("œ", "oe").replace("æ", "ae")


@cache
def _communes() -> dict[str, set[tuple[str, ...]]]:
    names: dict[str, set[tuple[str, ...]]] = defaultdict(set)
    raw = files("medanonymize").joinpath("communes.txt.gz").read_bytes()
    for name in gzip.decompress(raw).decode().splitlines():
        first, *rest = map(_word, WORD.findall(name))
        names[first].add(tuple(rest))
    return dict(names)


def commune_end(text: str, start: int) -> int | None:
    first = WORD.match(text, start)
    if not first or not (tails := _communes().get(_word(first[0]))):
        return None
    best = first.end() if () in tails else None
    current = first.end()
    words: tuple[str, ...] = ()
    for _ in range(max(map(len, tails))):
        connector = CONNECTOR.match(text, current)
        following = WORD.match(text, connector.end()) if connector else None
        if not following:
            break
        words += (_word(following[0]),)
        current = following.end()
        if words in tails:
            best = current
    return best


def find_communes(text: str) -> Iterator[tuple[int, int]]:
    for cue in LOCATION.finditer(text):
        start = cue.end()
        end = commune_end(text, start)
        if end is None:
            continue
        name = text[start:end]
        if name.casefold() in COMMON_WORDS:
            if not name[0].isupper() or not _COMMON_WORD_TAIL.match(text, end):
                continue
            if not re.match(r"(?i:vit|habite|r[ée]sid\w*|domicili\w*|n[ée]e?|originaire|commune)\b",
                            cue[0]):
                continue
        yield start, end
