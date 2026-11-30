"""Contexte qui distingue les termes cliniques des données identifiantes."""

from __future__ import annotations

import re
from collections.abc import Iterator

from medanonymize.phi_rules import RE_SCORE_CONTEXT, WEAK_CITY_WORDS

_EPONYM_HEAD = (
    r"(?:maladie|syndrome|signe|score|test|m[ée]thode|[ée]chelle|man(?:oe|œ|o)uvre|"
    r"lymphome|tumeur|montage|anse[ \t]+en[ \t]+Y|r[ée]action)"
)
_EPONYM_CUE = rf"\b{_EPONYM_HEAD}[ \t]+(?:de[ \t]+|d['’])"
RE_EPONYME = re.compile(_EPONYM_CUE + "$", re.IGNORECASE)
COMMON_SURNAME_ADJECTIVES = {"blanc", "court", "grand", "léger", "leger", "long", "petit", "rose", "roux"}
SURNAME_EPONYMS = {
    "alzheimer", "crohn", "hodgkin", "huntington", "ménière", "meniere", "parkinson", "raynaud", "roux",
}
#: « … de Hodgkin » sans civilité : nom de maladie dont l'OCR a abîmé le mot d'avant.
RE_PARTICLE_BEFORE = re.compile(r"(?<![.\w])[^\W\d_]*[a-zà-ÿ][ \t]+(?:de[ \t]+|d['’])$")
RE_CLINICAL_NOUN = re.compile(
    r"[ \t]+(?:[ée]panchement|[ée]pisode|souffle|axe|discours|cutan[ée]|"
    r"de[ \t]+l['’](?:oe|œ|o)il|foyer|fracture|nodule|(?:œ|oe)d[èe]me|h[ée]matome|"
    r"douleur|ulc[èe]re|[ée]ryth[èe]me)\b"
)
RE_CLINICAL_EPONYM_SUFFIX = re.compile(
    r"[ \t]+(?:stable|idiopathique|[ée]volutif|[ée]volutive|"
    r"au[ \t]+stade|(?:actuellement[ \t]+)?en[ \t]+r[ée]mission|"
    r"des[ \t]+deux[ \t]+mains|sans[ \t]+crise|est[ \t]+le[ \t]+montage)\b"
)
_CLINICAL_WORD = re.compile(
    r"\b(?:" + "|".join(sorted(COMMON_SURNAME_ADJECTIVES | SURNAME_EPONYMS)) + r")\b",
    re.IGNORECASE,
)
_WORD = r"[^\W\d_]+(?:[-'’][^\W\d_]+)*"
_FRACTION = r"\d{1,3}[ \t]*/[ \t]*\d{1,3}(?![\d/])"
_DOSE = r"\d+(?:[.,]\d+)?[ \t]*(?:[mµμu]?g|[mµμu]?l|UI|IU|mmol|comprim[ée]s?)\b"
_PROTECTED = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
    rf"{_EPONYM_CUE}{_WORD}(?:[ \t]+Yahr)?(?:[ \t]+[àa][ \t]+\d+(?:°|/\d+)?)?",
    r"\b(?:stade[ \t]+de[ \t]+Hoehn[ \t]+et[ \t]+Yahr|physe[ \t]+de[ \t]+Salter-Harris|"
    r"valve[ \t]+Saint-Jude|Gleason[ \t]+\d+(?:[ \t]+\(\d+\+\d+\))?|"
    r"Las[èe]gue[ \t]+[àa][ \t]+\d+°)(?!\w)",
    r"\b(?:Babinski|Las[èe]gue|Gleason|Hoffmann|Tinel|Romberg|Valsalva|Schober|Mallampati|Apgar)\b",
    r"\b(?:Inexium|Augmentin|L[ée]vothyrox(?:ine)?|Bisoce|Doliprane|Modopar|Kard[ée]gic|"
    r"Tahor|Metformine|Tareg|Lasilix|Imovane|Seresta|Xarelto|L[ée]vodopa|Bisoprolol|"
    rf"Infliximab|Azathioprine|M[ée]thotrexate|Prednisone)\b(?:[ \t]+{_DOSE})?",
    rf"\b(?:TA|PA|EVA|MMS)\b[ \t]*:?[ \t]*(?:[àa][ \t]+)?{_FRACTION}",
    rf"\b{_FRACTION}(?:[ \t]*mmHg|(?<=/10|/20|/30))(?!\w)",
    r"\b[JH](?:[+−-][ \t]*\d+|0)\b",
    r"\b(?:[1-8]?\d[ \t]+ans?|[1-8]?\d[ \t]+ann[ée]es?)\b",
    rf"\b(?:suivi|retour|sortie|admission)[ \t]+(?:(?:de|du|des|en|[àa])[ \t]+"
    rf"(?:{'|'.join(sorted(WEAK_CITY_WORDS))})\b)[^\n.;,:|!?]*",
    r"\b(?:examen[ \t]+clinique[ \t]+(?:normal|anormal|rassurant)|"
    r"ALD[ \t]+exon[ée]rante|(?:repos[ \t]+au[ \t]+)?lit[ \t]+(?:strict|du[ \t]+malade)|"
    r"travaille[ \t]+(?:comme[ \t]+avant|[àa][ \t]+mi-temps)[^\n.;,:|!?]*|"
    r"VS[ \t]*(?:[àa][ \t]*)?\d+[ \t]*mm)\b",
))
_PATIENT_SOUS = re.compile(rf"\bpatient[e]?[ \t]+sous[ \t]+{_WORD}(?:[ \t]+{_DOSE})?",
                           re.IGNORECASE)
_RX = re.compile(rf"\b(?P<name>{_WORD})[ \t]+{_DOSE}", re.IGNORECASE)
_RX_CUE = re.compile(r"\b(?:sous|traitement|posologie|prescription)[ \t:]*$", re.IGNORECASE)
_SCORE_VALUE = re.compile(rf"\b{_FRACTION}\b")


def protected_clinical_spans(text: str) -> Iterator[tuple[int, int]]:
    for regex in (*_PROTECTED, _PATIENT_SOUS):
        for match in regex.finditer(text):
            yield match.span()
    for match in _CLINICAL_WORD.finditer(text):
        lower = match[0].casefold()
        if lower in COMMON_SURNAME_ADJECTIVES and (tail := RE_CLINICAL_NOUN.match(text, match.end())):
            yield match.start(), tail.end()
        if lower in SURNAME_EPONYMS and (tail := RE_CLINICAL_EPONYM_SUFFIX.match(text, match.end())):
            yield match.start(), tail.end()
    for match in _RX.finditer(text):
        if _RX_CUE.search(text[max(0, match.start() - 32):match.start()]):
            yield match.span()
    for match in _SCORE_VALUE.finditer(text):
        if before := RE_SCORE_CONTEXT.search(text[max(0, match.start() - 48):match.start()]):
            yield match.start() - (before.end() - before.start()), match.end()
