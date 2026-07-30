"""Représentation et fusion des empans PHI, en offsets caractères.

Les règles et le modèle produisent tous deux des `PhiSpan`. On raisonne en offsets
caractères plutôt qu'en tokens spaCy : `Doc.char_span(..., alignment_mode="expand")`
élargit l'empan jusqu'aux frontières de tokens, ce qui fait mordre la balise sur le
texte clinique voisin.
"""

from __future__ import annotations

from dataclasses import dataclass


#: À longueur égale, le label le plus spécifique gagne : sans cela, `DATE` masquerait
#: `DATE_NAISSANCE` sur le même empan et on perdrait l'information de nature.
LABEL_PRIORITY = {
    "DATE_NAISSANCE": 30,
    "SECU": 25,
    "IPP": 25,
    "NDA": 25,
    "ID_PRO": 24,
    "ID_ASSURANCE": 24,
    "IBAN": 24,
    "NOM": 20,
    "PRENOM": 20,
    "PLAQUE": 16,
    "ADRESSE": 15,
    "PROFESSION": 14,
    "AGE": 13,
    "HOPITAL": 12,
    "VILLE": 10,
    "ZIP": 10,
    "TEL": 10,
    "MAIL": 10,
    "CHAMBRE": 8,
    "DATE": 5,
    "URL": 5,
}


@dataclass(frozen=True, order=True)
class PhiSpan:
    """Une entité identifiante localisée dans le texte."""

    start: int
    end: int
    label: str
    source: str = "rules"

    @property
    def length(self) -> int:
        return self.end - self.start

    @property
    def priority(self) -> int:
        return LABEL_PRIORITY.get(self.label, 15)


def merge_spans(spans: list[PhiSpan]) -> list[PhiSpan]:
    """
    Résoudre les chevauchements en gardant l'empan le plus long.

    Le plus long gagne parce qu'en pseudonymisation un faux négatif (PHI qui fuit)
    coûte plus cher qu'un faux positif (texte masqué en trop).
    """
    ordered = sorted(spans, key=lambda s: (-s.length, -s.priority, s.start))
    kept: list[PhiSpan] = []
    for span in ordered:
        if any(span.start < k.end and k.start < span.end for k in kept):
            continue
        kept.append(span)
    return sorted(kept)


def apply_spans(text: str, spans: list[PhiSpan], tag_for: dict[str, str]) -> str:
    """Remplacer chaque empan par sa balise, de la fin vers le début."""
    out = text
    for span in sorted(merge_spans(spans), reverse=True):
        tag = tag_for.get(span.label, f"<{span.label.upper()}>")
        out = out[: span.start] + tag + out[span.end :]
    return out
