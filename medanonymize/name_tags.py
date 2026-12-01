"""Run-local numbered tags for detected names."""

from __future__ import annotations

import hmac
import re
import unicodedata
from collections import defaultdict
from typing import Literal

from medanonymize.dates import load_local_key
from medanonymize.spans import PhiSpan

TagMode = Literal["numbered", "plain"]
DEFAULT_TAG_MODE: TagMode = "numbered"
NAME_LABELS = frozenset({"NOM", "PRENOM"})
NUMBERED_TAG = r"<(?:NOM|PRENOM)_[1-9][0-9]*>"
_HONORIFIC = re.compile(r"^(?:m(?:me|lle)?|dr|pr|monsieur|madame|docteur|professeur)\.?\s+(?=\w)")
_COMPONENT = re.compile(
    r"(?:(?:de(?: (?:la|le))?|du|des|la|le|(?:van|von)(?: (?:der|den))?) )*"
    r"[^\W\d_]+(?:['-][^\W\d_]+)*\.?"
)
_SURNAME_FIELD = re.compile(r"\bnom[ *]*[:|][ *]*$", re.IGNORECASE)
_GIVEN_FIELD = re.compile(r"\bpr[ée]nom[ *]*[:|][ *]*$", re.IGNORECASE)
_BETWEEN_FIELDS = re.compile(r"[ \t*|\r\n]*pr[ée]nom[ *]*[:|][ *]*", re.IGNORECASE)


def _parts(raw: str, *, field: bool) -> tuple[str, ...]:
    folded = unicodedata.normalize("NFKD", raw.casefold()).replace("’", "'")
    value = " ".join("".join(char for char in folded if not unicodedata.combining(char)).split())
    value = _HONORIFIC.sub("", value)
    if "/" in value:
        return (value,)
    parts = [part[0].rstrip(".") for part in _COMPONENT.finditer(value)]
    if not field and len(parts) > 2 and parts[-1] in {"praticien", "praticiens"}:
        parts.pop()
    if field and parts:
        return (" ".join(parts),)
    return tuple(sorted(parts)) if parts else (value,)


def _keys_to_link(parts: tuple[str, ...]) -> set[tuple[str, ...]]:
    if len(parts) < 2 or not all(parts):
        return set()
    aliases: set[tuple[str, ...]] = {(part,) for part in parts} | {(part[0],) for part in parts}
    aliases.update((part.rsplit(" ", 1)[-1],) for part in parts)
    aliases.add(tuple(sorted(part[0] for part in parts)))
    aliases.update(
        tuple(sorted((*parts[:index], part[0], *parts[index + 1:])))
        for index, part in enumerate(parts)
    )
    aliases.discard(parts)
    return aliases


def _name_mentions(text: str, spans: list[PhiSpan]) -> list[tuple[PhiSpan, str, tuple[str, ...]]]:
    mentions: list[tuple[PhiSpan, str, tuple[str, ...]]] = []
    for span in spans:
        if span.label not in NAME_LABELS:
            continue
        prefix = text[max(0, span.start - 40):span.start]
        given = bool(_GIVEN_FIELD.search(prefix))
        label = "PRENOM" if given else span.label
        parts = _parts(text[span.start:span.end], field=given or bool(_SURNAME_FIELD.search(prefix)))
        if mentions:
            previous, previous_label, previous_parts = mentions[-1]
            between = text[previous.end:span.start]
            grid = _SURNAME_FIELD.search(text[max(0, previous.start - 40):previous.start])
            pair = (_BETWEEN_FIELDS.fullmatch(between) and grid) or (
                label != previous_label and between and not between.strip(" \t")
            )
            if pair and len(parts) == len(previous_parts) == 1:
                parts = tuple(sorted((*previous_parts, *parts)))
                mentions[-1] = (previous, previous_label, parts)
        mentions.append((span, label, parts))
    return mentions


class NameTags:
    def __init__(self) -> None:
        self._key: bytes | None = None
        self._owners: dict[bytes, dict[int, set[bytes]]] = {}
        self._indices: dict[bytes, int] = {}
        self._next_index = 1

    def _digest(self, parts: tuple[str, ...]) -> bytes:
        if self._key is None:
            self._key = load_local_key()
        return hmac.digest(self._key, b"person-tag\0" + "\0".join(parts).encode(), "sha256")

    def replacements(self, text: str, spans: list[PhiSpan]) -> dict[int, str]:
        mentions = _name_mentions(text, spans)
        local: dict[bytes, dict[int, set[bytes]]] = {}
        keys: dict[tuple[str, ...], bytes] = {}
        links: dict[bytes, set[bytes]] = defaultdict(set)
        for _, _, parts in mentions:
            if parts in keys:
                continue
            key = keys[parts] = self._digest(parts)
            rank = sum(len(part) > 1 for part in parts)
            if rank:
                for variant in _keys_to_link(parts):
                    alias = self._digest(variant)
                    links[key].add(alias)
                    local.setdefault(alias, {}).setdefault(rank, set()).add(key)
                    self._owners.setdefault(alias, {}).setdefault(rank, set()).add(key)

        def resolve(key: bytes, owners: dict[bytes, dict[int, set[bytes]]]) -> bytes:
            while candidates := owners.get(key):
                highest = candidates[max(candidates)]
                if len(highest) != 1:
                    break
                key = next(iter(highest))
            return key

        result = {}
        for span, label, parts in mentions:
            raw_key = keys[parts]
            key = resolve(resolve(raw_key, local), self._owners)
            if key not in self._indices:
                inherited = [
                    alias for alias in links[key] if alias in self._indices
                    and resolve(alias, self._owners) == key
                ]
                if inherited:
                    self._indices[key] = self._indices.pop(min(inherited, key=self._indices.__getitem__))
                else:
                    self._indices[key] = self._next_index
                    self._next_index += 1
            result[span.start] = f"<{label}_{self._indices[key]}>"
        return result
