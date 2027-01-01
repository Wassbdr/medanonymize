#!/usr/bin/env python3
"""
Pipeline complet : PDF -> corps du CR -> pseudonymisation.

La détection PHI combine deux couches indépendantes (défense en profondeur) :

* le modèle **eds-pseudo** (AP-HP), entraîné sur de vrais comptes rendus français ;
* un jeu de **règles durcies**, qui rattrape les identifiants structurés
  (IPP, NDA, NIR, RPPS) et sert de filet si le modèle manque une occurrence.

En cas de chevauchement, l'empan le plus long gagne : un faux négatif (PHI qui fuit)
coûte plus cher qu'un faux positif.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
import os
import re
import sys
from collections import Counter, deque
from collections.abc import Callable, Collection, Iterator
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from datetime import date
from importlib.util import find_spec
from itertools import islice
from multiprocessing import get_context
from pathlib import Path
from time import perf_counter
from typing import Literal

from medanonymize.clinical_guards import (
    COMMON_SURNAME_ADJECTIVES,
    RE_CLINICAL_EPONYM_SUFFIX,
    RE_CLINICAL_NOUN,
    RE_EPONYME,
    RE_PARTICLE_BEFORE,
    SURNAME_EPONYMS,
)
from medanonymize.dates import DateMode, letter_date, parse_date, patient_offset, shift_date
from medanonymize.errors import ExtractionError, MedAnonymizeError, ModelUnavailableError
from medanonymize.extraction import ExtractionResult, extract
from medanonymize.generalisation import generalise, generalise_age
from medanonymize.name_tags import DEFAULT_TAG_MODE, NUMBERED_TAG, NameTags, TagMode
from medanonymize.phi_ner import GlinerNER, guarded_ner_spans, load_ner, union_with_rules
from medanonymize.phi_rules import NOT_A_NAME, date_shift_identity, find_ocr_phi, find_phi
from medanonymize.phi_tagger import Tagger, load_tagger, tagger_is_installed
from medanonymize.spans import PhiSpan, merge_spans

logger = logging.getLogger(__name__)
DETECTION_MODES = ("auto", "model", "rules", "rules+ner", "rules+tagger")

#: Balises de remplacement, par label d'entité.
PHI_TAGS: dict[str, str] = {
    "NOM": "<NOM>",
    "PRENOM": "<NOM>",
    "DATE": "<DATE>",
    "DATE_NAISSANCE": "<DATE_NAISSANCE>",
    "SECU": "<NIR>",
    "IPP": "<IPP>",
    "NDA": "<NDA>",
    "ID_PRO": "<ID_PRO>",
    "CHAMBRE": "<CHAMBRE>",
    "HOPITAL": "<HOPITAL>",
    "ADRESSE": "<ADRESSE>",
    "VILLE": "<VILLE>",
    "ZIP": "<CODE_POSTAL>",
    "TEL": "<TELEPHONE>",
    "MAIL": "<EMAIL>",
    "URL": "<URL>",
    "IBAN": "<IBAN>",
    "PLAQUE": "<IMMATRICULATION>",
    "ID_ASSURANCE": "<ID_ASSURANCE>",
    "PROFESSION": "<PROFESSION>",
    "AGE": "<AGE>",
}
_OUTPUT_TAG = re.compile("|".join([NUMBERED_TAG, *map(re.escape, sorted(set(PHI_TAGS.values())))]))

#: Labels dont une fuite est la plus grave, surveillés par les tests bloquants.
CRITICAL_LABELS = ("NOM", "PRENOM", "SECU", "IPP", "NDA")

#: Politique par défaut pour les dates (`tag` masque par défaut ; `shift` décale par patient).
DEFAULT_DATE_MODE: DateMode = "tag"

#: Labels soumis à la politique de dates (`birthdate_mode` permet de durcir la naissance à part).
DATE_LABELS = ("DATE", "DATE_NAISSANCE")

#: Politique d'âge (seuls les âges > 89 ans sont ciblés ; le sexe n'est jamais masqué).
AgeMode = Literal["keep", "tag", "generalise"]
DEFAULT_AGE_MODE: AgeMode = "tag"


def _resolve_ages(
    text: str, spans: list[PhiSpan], *, age_mode: AgeMode
) -> tuple[list[PhiSpan], dict[int, str]]:
    """Appliquer la politique d'âge aux empans concernés."""
    kept: list[PhiSpan] = []
    replacements: dict[int, str] = {}

    for span in spans:
        if span.label != "AGE":
            kept.append(span)
            continue
        if age_mode == "keep":
            continue
        if age_mode == "generalise":
            replacements[span.start] = generalise_age(text[span.start : span.end])
        kept.append(span)

    return kept, replacements


def _resolve_dates(
    text: str,
    spans: list[PhiSpan],
    *,
    date_mode: DateMode,
    birthdate_mode: DateMode | None,
    identity_text: str,
    fallback_seed: Callable[[], str],
) -> tuple[list[PhiSpan], dict[int, str]]:
    """
    Appliquer la politique de dates.

    Retourne les empans restant à masquer et, en mode `shift`, les remplacements
    littéraux à effectuer (date décalée au lieu d'une balise).
    """
    kept: list[PhiSpan] = []
    replacements: dict[int, str] = {}
    offset: int | None = None
    preferred_anchor: date | None = None
    anchors: list[tuple[int, date]] = []
    origin = 0

    for span in spans:
        if span.label not in DATE_LABELS:
            kept.append(span)
            continue

        mode = (
            birthdate_mode
            if (span.label == "DATE_NAISSANCE" and birthdate_mode)
            else date_mode
        )

        if mode == "keep":
            continue
        if mode == "tag":
            kept.append(span)
            continue

        if offset is None:
            identity = date_shift_identity(identity_text)
            offset = patient_offset(identity or "file:" + fallback_seed())
            preferred_anchor = letter_date(identity_text)
            if preferred_anchor is None:
                anchor_text = text
                anchor_spans = spans
                if identity_text != text and (position := identity_text.find(text)) >= 0:
                    origin = position
                    anchor_text = identity_text
                    anchor_spans = merge_spans([
                        s for s in find_phi(identity_text) if s.label in DATE_LABELS
                    ])
                anchors = [
                    (s.start, parsed[0]) for s in anchor_spans
                    if s.label == "DATE" and (parsed := parse_date(anchor_text[s.start:s.end]))
                ]
        anchor = preferred_anchor
        if anchor is None and anchors:
            anchor = min(anchors, key=lambda candidate: abs(candidate[0] - origin - span.start))[1]
        shifted = shift_date(text[span.start:span.end], offset, anchor=anchor)
        replacements[span.start] = shifted if shifted is not None else PHI_TAGS[span.label]
        kept.append(span)

    return kept, replacements


def _warn_if_keeping_dates(date_mode: DateMode, birthdate_mode: DateMode | None) -> None:
    if date_mode == "keep" or birthdate_mode == "keep":
        logger.warning("Conservation explicite des dates : des dates peuvent rester identifiantes.")


def _pdf_date_seed(input_pdf: str | Path) -> str:
    try:
        with Path(input_pdf).open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError:
        raise ExtractionError("Impossible de relire le PDF pour décaler les dates.") from None


def _render(
    text: str,
    spans: list[PhiSpan],
    replacements: dict[int, str],
    *,
    name_tags: NameTags | None = None,
    generalise_mode: bool = False,
    birth_precision: str = "year",
    output_spans: list[dict[str, int | str]] | None = None,
) -> str:
    """
    Remplacer chaque empan par sa balise, sa valeur décalée, ou sa forme généralisée.

    En mode généralisation, une entité qui admet une version moins précise mais encore
    exploitable (code postal -> département, établissement -> type) la reçoit plutôt
    qu'une balise opaque.
    """
    spans = merge_spans(spans)
    if name_tags is not None:
        replacements = replacements | name_tags.replacements(text, spans)
    out: list[str] = []
    cursor = offset = 0
    for span in spans:
        literal = replacements.get(span.start)
        if literal is None and generalise_mode:
            literal = generalise(
                span.label, text[span.start : span.end], birth_precision=birth_precision
            )
        tag = literal if literal is not None else PHI_TAGS.get(span.label, f"<{span.label}>")
        out.extend((text[cursor:span.start], tag))
        offset += span.start - cursor
        if output_spans is not None:
            output_spans.append({"start": offset, "end": offset + len(tag), "label": span.label})
        offset += len(tag)
        cursor = span.end
    out.append(text[cursor:])
    return "".join(out)


def build_nlp_pipeline(*, require_model: bool = True):
    """
    Construire le pipeline de détection.

    Avec `require_model=False`, retourne `None` et le traitement s'appuie sur les
    seules règles — réservé aux tests, jamais au traitement de données réelles.
    """
    if not require_model:
        logger.warning("Modèle désactivé : détection par règles seules (rappel réduit)")
        return None

    from medanonymize.phi_model import load_model

    return load_model()


def select_detection_mode(mode: str):
    if mode == "model":
        return "model", build_nlp_pipeline()
    if mode == "rules+ner":
        return "rules+ner", load_ner()
    if mode == "rules+tagger":
        return "rules+tagger", load_tagger()
    if mode == "rules":
        logger.warning("Mode règles seules : relisez chaque sortie avant de la partager.")
        return "rules", None

    from medanonymize.phi_model import MODEL_ID, load_model, resolve_model_source

    if tagger_is_installed() and find_spec("transformers") is not None:
        try:
            return "rules+tagger", load_tagger()
        except ModelUnavailableError:
            pass
    if find_spec("edsnlp") is not None:
        try:
            source = resolve_model_source()
            if source != MODEL_ID:
                return "model", load_model(source)
        except ModelUnavailableError:
            pass
    logger.warning(
        "Mode automatique : modèle local indisponible, utilisation des règles seules. "
        "Relisez chaque sortie avant de la partager."
    )
    return "rules", None


#: Longueur minimale d'un nom pour etre propage : en deca, le risque de collision
#: avec un mot courant devient superieur au gain.
MIN_LONGUEUR_PROPAGATION = 4
RE_PARTICULE_NOM = re.compile(r"\b(?:L[ea]|D[ue]|Des)[ \t]+[A-ZÀ-Ÿ][\w'’\-]+\b")


def propager_noms(text: str, spans: list[PhiSpan]) -> list[PhiSpan]:
    """
    Masquer toutes les occurrences d'un nom deja identifie ailleurs.

    Un modele de reconnaissance juge chaque occurrence dans son contexte local, et
    peut donc manquer un nom qu'il a pourtant reconnu trois lignes plus haut. Mesure :
    un meme prenom etait detecte 12 fois sur 13.

    La longueur et le contexte clinique limitent les collisions entre
    les patronymes, les mots courants et les éponymes.
    """
    # Chaque mot d'un nom composé est propagé séparément : « Hélène Fontaine »
    # masqué ne protégeait pas « Fontaine décrit une fatigue » quelques lignes plus bas.
    sources = [text[s.start:s.end] for s in spans if s.label in ("NOM", "PRENOM")]
    noms = {
        mot
        for source in sources
        for mot in source.split()
    }
    candidats = {
        nom
        for nom in noms
        if len(nom) >= MIN_LONGUEUR_PROPAGATION
        and nom.casefold() not in NOT_A_NAME
        and nom.replace("-", "").replace("'", "").replace("’", "").isalpha()
    }
    candidats.update(m[0] for source in sources for m in RE_PARTICULE_NOM.finditer(source))
    if not candidats:
        return spans

    ajoutes = list(spans)
    for nom in {value.casefold() for value in candidats}:
        for occurrence in re.finditer(rf"\b{re.escape(nom)}\b", text, re.IGNORECASE):
            if RE_EPONYME.search(text[max(0, occurrence.start() - 40):occurrence.start()]):
                continue
            if (nom.casefold() in SURNAME_EPONYMS
                    and RE_CLINICAL_EPONYM_SUFFIX.match(text[occurrence.end():].casefold())):
                continue
            if (nom.casefold() in SURNAME_EPONYMS
                    and RE_PARTICLE_BEFORE.search(text[:occurrence.start()][-40:])):
                continue
            if (nom.casefold() in COMMON_SURNAME_ADJECTIVES
                    and RE_CLINICAL_NOUN.match(text[occurrence.end():].casefold())):
                continue
            ajoutes.append(
                PhiSpan(occurrence.start(), occurrence.end(), "NOM", source="propagation")
            )
    return ajoutes


def find_all_phi(
    text: str, nlp=None, *, propager: bool = True, entity_types: Collection[str] | None = None,
    ocr: bool = False,
) -> list[PhiSpan]:
    """Réunir les empans du modèle et des règles."""
    selected = None if entity_types is None else frozenset(entity_types)
    if selected is not None and (unknown := selected - PHI_TAGS.keys()):
        raise ValueError(f"Types inconnus : {', '.join(sorted(unknown))}. Consulter PHI_TAGS.")
    rules = find_phi(text)
    if ocr:
        rules.extend(find_ocr_phi(text))
    spans = rules.copy()
    ner = nlp if isinstance(nlp, GlinerNER | Tagger) else None
    if nlp is not None and ner is None:
        from medanonymize.phi_model import find_phi_model

        spans += find_phi_model(text, nlp)
    if selected is not None:
        spans = [span for span in spans if span.label in selected]
    if propager:
        spans = propager_noms(text, merge_spans(spans))
    if ner is not None:
        ner_spans = guarded_ner_spans(text, ner, rules, numeric=isinstance(ner, Tagger))
        if selected is not None:
            ner_spans = [span for span in ner_spans if span.label in selected]
        return union_with_rules(merge_spans(spans), ner_spans)
    if selected is not None:
        spans = [span for span in spans if span.label in selected]
    return merge_spans(spans)


def anonymize_text(
    text: str,
    nlp=None,
    *,
    require_model: bool = True,
    date_mode: DateMode = DEFAULT_DATE_MODE,
    birthdate_mode: DateMode | None = None,
    age_mode: AgeMode = DEFAULT_AGE_MODE,
    generalise_mode: bool = False,
    birth_precision: str = "year",
    seed: str | None = None,
    entity_types: Collection[str] | None = None,
    ocr: bool = False,
    tags: TagMode = DEFAULT_TAG_MODE,
) -> str:
    """
    Pseudonymiser un texte en remplaçant chaque entité identifiante par sa balise.

    `date_mode` gouverne les dates : `tag` (défaut), `keep` ou `shift`.
    """
    if not text.strip():
        return ""
    _warn_if_keeping_dates(date_mode, birthdate_mode)
    if nlp is None and require_model:
        nlp = build_nlp_pipeline()

    spans, replacements = _resolve_dates(
        text,
        find_all_phi(text, nlp, entity_types=entity_types, ocr=ocr),
        date_mode=date_mode,
        birthdate_mode=birthdate_mode,
        identity_text=text,
        fallback_seed=lambda: hashlib.sha256((text if seed is None else seed).encode()).hexdigest(),
    )
    spans, remplacements_age = _resolve_ages(text, spans, age_mode=age_mode)
    replacements |= remplacements_age
    return _render(
        text,
        spans,
        replacements,
        name_tags=NameTags() if tags == "numbered" else None,
        generalise_mode=generalise_mode,
        birth_precision=birth_precision,
    )


def count_phi(anonymized: str) -> tuple[int, dict[str, int]]:
    """Compter les balises PHI présentes dans un texte pseudonymisé."""
    stats: dict[str, int] = {}
    for tag in _OUTPUT_TAG.findall(anonymized):
        stats[tag] = stats.get(tag, 0) + 1
    return sum(stats.values()), dict(sorted(stats.items()))


def process_pdf_pipeline(
    input_pdf: str | Path,
    output_md: str | Path | None = None,
    *,
    nlp=None,
    body_only: bool = True,
    require_model: bool = True,
    date_mode: DateMode = DEFAULT_DATE_MODE,
    birthdate_mode: DateMode | None = None,
    age_mode: AgeMode = DEFAULT_AGE_MODE,
    generalise_mode: bool = False,
    birth_precision: str = "year",
    entity_types: Collection[str] | None = None,
    tags: TagMode = DEFAULT_TAG_MODE,
) -> str:
    """
    Extraction PDF -> pseudonymisation -> Markdown anonymisé.

    `body_only=True` (défaut) ne traite que le corps clinique du CR : en-têtes
    administratifs, pieds de page et formule de politesse sont écartés en amont.
    """
    _warn_if_keeping_dates(date_mode, birthdate_mode)
    result = extract(input_pdf)
    source = result.body if body_only else result.markdown

    if nlp is None and require_model:
        nlp = build_nlp_pipeline()

    spans, replacements = _resolve_dates(
        source,
        find_all_phi(source, nlp, entity_types=entity_types, ocr=result.ocr_used),
        date_mode=date_mode,
        birthdate_mode=birthdate_mode,
        identity_text=result.markdown,
        fallback_seed=lambda: _pdf_date_seed(input_pdf),
    )
    spans, remplacements_age = _resolve_ages(source, spans, age_mode=age_mode)
    replacements |= remplacements_age
    anonymized = _render(
        source,
        spans,
        replacements,
        name_tags=NameTags() if tags == "numbered" else None,
        generalise_mode=generalise_mode,
        birth_precision=birth_precision,
    )

    if output_md:
        output_path = Path(output_md)
        _write_private_text(output_path, anonymized)
        logger.info("Fichier anonymisé sauvegardé")

    return anonymized


def _pdf_redactions(
    input_pdf: str | Path, result: ExtractionResult, text: str, nlp, *,
    date_mode: DateMode, birthdate_mode: DateMode | None, age_mode: AgeMode,
    entity_types: Collection[str] | None,
) -> tuple[list[PhiSpan], dict[int, str]]:
    spans, replacements = _resolve_dates(
        text,
        find_all_phi(text, nlp, entity_types=entity_types, ocr=result.ocr_used),
        date_mode=date_mode,
        birthdate_mode=birthdate_mode,
        identity_text=result.markdown,
        fallback_seed=lambda: _pdf_date_seed(input_pdf),
    )
    spans, ages = _resolve_ages(text, spans, age_mode=age_mode)
    return spans, replacements | ages


def process_pdf_detailed(
    input_pdf: str | Path,
    *,
    nlp=None,
    body_only: bool = True,
    require_model: bool = True,
    date_mode: DateMode = DEFAULT_DATE_MODE,
    birthdate_mode: DateMode | None = None,
    age_mode: AgeMode = DEFAULT_AGE_MODE,
    generalise_mode: bool = False,
    birth_precision: str = "year",
    anonymize: bool = True,
    entity_types: Collection[str] | None = None,
    tags: TagMode = DEFAULT_TAG_MODE,
    name_tags: NameTags | None = None,
    include_sections: bool = True,
) -> dict:
    """
    Variante retournant les sections anonymisées et les statistiques.

    `anonymize=False` renvoie le texte extrait **en clair**, avec la liste des
    entités détectées et leurs offsets, pour une revue ou un balisage manuel.
    Ce mode ne doit servir qu'en local : le contenu est du PHI brut.
    """
    result: ExtractionResult = extract(input_pdf)
    source = result.body if body_only else result.markdown
    name_tags = (name_tags or NameTags()) if tags == "numbered" else None

    if nlp is None and require_model:
        nlp = build_nlp_pipeline()

    def treat(text: str) -> str:
        spans, replacements = _pdf_redactions(
            input_pdf, result, text, nlp,
            date_mode=date_mode,
            birthdate_mode=birthdate_mode,
            age_mode=age_mode,
            entity_types=entity_types,
        )
        return _render(
            text,
            spans,
            replacements,
            name_tags=name_tags,
            generalise_mode=generalise_mode,
            birth_precision=birth_precision,
        )

    if not anonymize:
        # Revue manuelle : texte brut + entités localisées, pour que l'interface
        # puisse proposer, corriger ou poser des balises à la main.
        spans = find_all_phi(source, nlp, entity_types=entity_types, ocr=result.ocr_used)
        replacements = name_tags.replacements(source, spans) if name_tags is not None else {}
        detected = [
            {
                "start": span.start,
                "end": span.end,
                "label": span.label,
                "tag": replacements.get(span.start, PHI_TAGS.get(span.label, f"<{span.label}>")),
                "text": source[span.start : span.end],
                "source": span.source,
            }
            for span in spans
        ]
        return {
            "anonymized": source,
            "raw": source,
            "detected": detected,
            "sections": result.sections,
            "pages": result.pages,
            "ocr_used": result.ocr_used,
            "removed_lines": len(result.removed_for(body_only)),
            "removed_text": result.removed_for(body_only),
            "illegible_lines": result.illegible_lines,
            "total_phi": len(detected),
            "stats": {},
            "date_mode": date_mode,
            "generalise_mode": generalise_mode,
            "metadata_phi": result.metadata_phi,
            "annotations": result.annotations,
            "anonymized_mode": False,
            "discarded_phi": 0,
            "suspicions": [
                {"start": x.start, "end": x.end, "texte": x.texte,
                 "genre": x.genre, "raison": x.raison}
                for x in result.suspicions
            ],
        }

    _warn_if_keeping_dates(date_mode, birthdate_mode)
    anonymized = treat(source)
    total, stats = count_phi(anonymized)

    # Les identifiants de l'en-tete administratif sont ECARTES par l'extraction du
    # corps, pas masques : ils n'apparaissent donc pas dans `stats`. Sans ce
    # decompte, l'interface afficherait « 0 entite masquee » sur un compte rendu
    # bourre de donnees patient — la signature exacte du faux sentiment de securite
    # que l'outil doit eviter.
    ecartes = 0
    if body_only and result.markdown != source:
        full = find_all_phi(result.markdown, nlp, entity_types=entity_types, ocr=result.ocr_used)
        body = find_all_phi(source, nlp, entity_types=entity_types, ocr=result.ocr_used)
        ecartes = max(0, len(full) - len(body))

    return {
        "anonymized": anonymized,
        "discarded_phi": ecartes,
        "detected": [],
        "anonymized_mode": True,
        "sections": {name: treat(text) for name, text in result.sections.items()} if include_sections else {},
        "pages": result.pages,
        "ocr_used": result.ocr_used,
        "removed_lines": len(result.removed_for(body_only)),
        # Texte en clair, pour la relecture locale seulement : ni journal ni rapport.
        "removed_text": result.removed_for(body_only),
        "illegible_lines": result.illegible_lines,
        "total_phi": total,
        "stats": stats,
        "date_mode": date_mode,
        "generalise_mode": generalise_mode,
        # Signalement, pas fuite : ces champs ne sont pas recopiés, mais l'utilisateur
        # doit savoir que le PDF d'origine reste porteur d'identifiants.
        "metadata_phi": result.metadata_phi,
        "annotations": result.annotations,
        "suspicions": [
            {"start": x.start, "end": x.end, "texte": x.texte,
             "genre": x.genre, "raison": x.raison}
            for x in result.suspicions
        ],
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="medanonymize",
        description="Extraction et pseudonymisation locale de comptes rendus médicaux PDF.",
        epilog=(
            "Autres commandes : `medanonymize serve` (interface locale sur "
            "http://127.0.0.1:8050), `medanonymize download-ner` (GLiNER public) et "
            "`medanonymize download-model` (télécharge eds-pseudo avec votre accès HuggingFace)."
        ),
    )
    parser.add_argument("pdf", nargs="?", help="Fichier PDF ou dossier de PDF")
    parser.add_argument("--pdf", dest="pdf_option", help=argparse.SUPPRESS)
    parser.add_argument("-o", "--output", help="Fichier ou dossier de sortie")
    parser.add_argument("--jobs", type=int, default=1, metavar="N", help="Nombre de processus pour un lot")
    parser.add_argument("--recursive", action="store_true", help="Inclure les sous-dossiers")
    parser.add_argument("--report", type=Path, metavar="FICHIER", help="Écrire un rapport JSON sans identifiants")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Format des sorties")
    parser.add_argument("--entities", metavar="TYPES", help="Types séparés par des virgules : "
                        + ", ".join(sorted(PHI_TAGS)))
    parser.add_argument(
        "--mode",
        choices=DETECTION_MODES,
        default=os.environ.get("MEDANONYMIZE_MODE", "auto"),
        help=(
            "auto (défaut) = modèle local s'il est disponible, sinon règles ; "
            "model = modèle obligatoire ; rules = règles seules ; rules+ner = règles et GLiNER local ; rules+tagger = règles et modèle entraîné localement"
        ),
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Traiter le document entier au lieu du seul corps du CR",
    )
    parser.add_argument(
        "--sections",
        action="store_true",
        help="Afficher les sections détectées (JSON) plutôt que le texte brut",
    )
    parser.add_argument(
        "--date-mode",
        choices=("keep", "tag", "shift"),
        default=DEFAULT_DATE_MODE,
        help=(
            "Politique de dates : tag = remplacer par une balise (défaut) ; "
            "keep = conserver en clair (risque de ré-identification) ; "
            "shift = décalage secret par patient (préserve les intervalles)"
        ),
    )
    parser.add_argument(
        "--birthdate-mode",
        choices=("keep", "tag", "shift"),
        default=None,
        help="Politique spécifique à la date de naissance (défaut : identique à --date-mode)",
    )
    parser.add_argument(
        "--age-mode",
        choices=("keep", "tag", "generalise"),
        default=DEFAULT_AGE_MODE,
        help=(
            "Politique d'age, appliquee aux seuls ages > 89 ans (les autres sont "
            "toujours conserves) : keep = tout conserver ; tag = <AGE> (defaut) ; "
            "generalise = 90+. Le sexe n'est jamais masque."
        ),
    )
    parser.add_argument(
        "--generalise",
        action="store_true",
        help=(
            "Généraliser au lieu de masquer quand c'est possible : code postal -> "
            "département (75***), établissement -> type (<CHU>), âge > 89 -> 90+, "
            "date de naissance -> année. Conserve de l'information exploitable."
        ),
    )
    parser.add_argument(
        "--tags", choices=("numbered", "plain"), default=DEFAULT_TAG_MODE,
        help="Balises de noms numérotées par lot (défaut) ou balises sans numéro",
    )
    parser.add_argument(
        "--birth-precision",
        choices=("year", "month"),
        default="year",
        help="Précision conservée pour la date de naissance en mode --generalise",
    )
    parser.add_argument(
        "--no-model",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    parser.add_argument("--quiet", action="store_true", help="Réduire la verbosité des logs")
    return parser


def _make_output_dir(path: Path) -> None:
    if path.is_dir():
        return
    _make_output_dir(path.parent)
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        if not path.is_dir():
            raise
    else:
        if os.name != "nt":
            path.chmod(0o700)


def _write_private_text(path: Path, content: str) -> None:
    _make_output_dir(path.parent)
    if os.name == "nt":
        path.write_text(content, encoding="utf-8", newline="")
        return
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.truncate(0)
        stream.write(content)


@dataclass
class _CliDocument:
    text: str = ""
    spans: list[PhiSpan] = field(default_factory=list)
    replacements: dict[int, str] = field(default_factory=dict)
    sections: dict[str, tuple[str, list[PhiSpan], dict[int, str]]] = field(default_factory=dict)
    pages: int | None = None
    ocr_used: bool | None = None
    warnings: list[str] = field(default_factory=list)
    removed_lines: int = 0
    illegible_lines: int = 0
    seconds: float = 0
    status: int = 0


def _prepare_cli_file(source: Path, args: argparse.Namespace, nlp) -> _CliDocument:
    started = perf_counter()
    document = _CliDocument()
    try:
        result = extract(source)
        document.pages = result.pages
        document.ocr_used = result.ocr_used
        document.removed_lines = len(result.removed_for(not args.full))
        document.illegible_lines = result.illegible_lines
        if result.metadata_phi:
            document.warnings.append("identifying_pdf_metadata")
        if result.illegible_lines:
            document.warnings.append("unreadable_lines")
        if "keep" in (args.date_mode, args.birthdate_mode):
            document.warnings.append("dates_kept")
        if args.age_mode == "keep":
            document.warnings.append("ages_kept")

        def prepare(text: str) -> tuple[str, list[PhiSpan], dict[int, str]]:
            spans, replacements = _pdf_redactions(
                source, result, text, nlp, date_mode=args.date_mode,
                birthdate_mode=args.birthdate_mode, age_mode=args.age_mode, entity_types=args.entities,
            )
            return text, spans, replacements

        document.text, document.spans, document.replacements = prepare(
            result.markdown if args.full else result.body
        )
        if args.sections and not args.output:
            document.sections = {name: prepare(text) for name, text in result.sections.items()}
    except ModelUnavailableError:
        document.status = 4
        document.warnings.append("model_unavailable")
    except ExtractionError:
        document.status = 5
        document.warnings.append("extraction_failed")
    except MedAnonymizeError:
        document.status = 3
        document.warnings.append("processing_failed")
    except (OSError, ValueError):
        document.status = 2
        document.warnings.append("input_unavailable")
    document.seconds = perf_counter() - started
    return document


_worker_args: argparse.Namespace
_worker_nlp = None
_worker_mode_ready = False


def _init_cli_worker(args: argparse.Namespace) -> None:
    global _worker_args, _worker_mode_ready, _worker_nlp
    _worker_args, _worker_mode_ready, _worker_nlp = args, False, None
    logging.basicConfig(level=logging.WARNING)


def _prepare_in_worker(path: Path) -> _CliDocument:
    global _worker_mode_ready, _worker_nlp
    if not _worker_mode_ready:
        try:
            _, _worker_nlp = select_detection_mode(_worker_args.mode)
        except ModelUnavailableError as exc:
            logger.error(exc)
            return _CliDocument(warnings=["model_unavailable"], status=4)
        _worker_mode_ready = True
    return _prepare_cli_file(path, _worker_args, _worker_nlp)


def _prepare_batch(inputs: list[Path], args: argparse.Namespace, nlp) -> Iterator[_CliDocument]:
    if args.jobs == 1:
        for pdf in inputs:
            yield _prepare_cli_file(pdf, args, nlp)
        return

    workers = min(args.jobs, len(inputs))
    with ProcessPoolExecutor(
        max_workers=workers, mp_context=get_context("spawn"),
        initializer=_init_cli_worker, initargs=(args,),
    ) as pool:
        paths = iter(inputs)
        pending = deque(pool.submit(_prepare_in_worker, pdf) for pdf in islice(paths, 2 * workers))
        while pending:
            document = pending.popleft().result()
            if path := next(paths, None):
                pending.append(pool.submit(_prepare_in_worker, path))
            yield document


def _finish_cli_file(
    document: _CliDocument, output: Path | None, args: argparse.Namespace, index: int,
    name_tags: NameTags | None,
) -> tuple[int, dict]:
    started = perf_counter()
    output_spans: list[dict[str, int | str]] = []

    def render(text: str, spans: list[PhiSpan], replacements: dict[int, str], *, collect=False) -> str:
        return _render(
            text, spans, replacements, name_tags=name_tags,
            generalise_mode=args.generalise, birth_precision=args.birth_precision,
            output_spans=output_spans if collect else None,
        )

    if not document.status:
        try:
            anonymized = render(document.text, document.spans, document.replacements, collect=True)
            content = anonymized
            if args.format == "json":
                content = json.dumps({"text": anonymized, "spans": output_spans}, ensure_ascii=False, indent=2)
            if output is not None:
                _write_private_text(output, content)
                logger.info("Document %04d : fichier anonymisé sauvegardé", index)
            elif args.sections:
                sections = {name: render(*parts) for name, parts in document.sections.items()}
                print(json.dumps(sections, ensure_ascii=False, indent=2))
            elif args.format == "json":
                print(content)
            else:
                print("\n--- TEXTE ANONYMISÉ ---\n")
                print(content)
            logger.info(
                "%d entités identifiantes remplacées (dates : %s)%s",
                len(output_spans), args.date_mode, " (OCR utilisé)" if document.ocr_used else "",
            )
        except MedAnonymizeError as exc:
            logger.critical("Échec de l'exécution du pipeline : %s", exc)
            document.status = 3
            document.warnings.append("processing_failed")
        except (OSError, ValueError):
            document.status = 2
            document.warnings.append("output_unavailable")

    if document.status:
        logger.error("Document %04d : traitement impossible (%s).", index, document.warnings[-1])
    if "identifying_pdf_metadata" in document.warnings:
        logger.warning("Métadonnées identifiantes : le PDF source n'est pas anonymisé.")
    if document.removed_lines or document.illegible_lines:
        # Des nombres seulement : une ligne retirée peut contenir une identité.
        logger.warning(
            "Document %04d : %d ligne(s) retirée(s), %d passage(s) illisible(s). "
            "Comparez avec le PDF d'origine.",
            index, document.removed_lines, document.illegible_lines,
        )
    return document.status, {
        "output_name": output.name if output is not None else None,
        "pages": document.pages,
        "ocr_used": document.ocr_used,
        "counts": dict(sorted(Counter(span["label"] for span in output_spans).items())),
        "warnings": document.warnings,
        "removed_lines": document.removed_lines,
        "illegible_lines": document.illegible_lines,
        "seconds": round(document.seconds + perf_counter() - started, 6),
    }


def _write_cli_report(path: Path | None, reports: list[dict]) -> bool:
    if path is None:
        return True
    try:
        _write_private_text(path, json.dumps({"files": reports}, ensure_ascii=False, indent=2) + "\n")
    except OSError:
        logger.error("Impossible d'écrire le rapport. Vérifiez les droits d'accès.")
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    args.pdf = args.pdf or args.pdf_option
    if not args.pdf:
        parser.error("indiquez le PDF à traiter : medanonymize compte_rendu.pdf -o sortie.txt")
    if args.no_model:
        args.mode = "rules"
    if args.jobs < 1 or (os.name == "nt" and args.jobs > 61):
        parser.error("--jobs doit être positif et ne peut pas dépasser 61 sous Windows")
    if args.sections and args.format == "json":
        parser.error("--sections et --format json sont incompatibles")
    if args.entities is not None:
        args.entities = {name.strip().upper() for name in args.entities.split(",")}
        if unknown := args.entities - PHI_TAGS.keys():
            parser.error(f"types inconnus : {', '.join(sorted(unknown))}. Voir --help.")
    logging.basicConfig(
        level=logging.WARNING if args.quiet else logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )
    source = Path(args.pdf)
    output = Path(args.output) if args.output else None
    if not source.is_file() and not source.is_dir():
        logger.error("Le fichier PDF spécifié n'existe pas.")
        return 2
    nlp = None
    if args.jobs == 1 or not source.is_dir():
        try:
            args.mode, nlp = select_detection_mode(args.mode)
        except ModelUnavailableError as exc:
            logger.error(exc)
            return 4
    if args.report is not None and args.report.resolve().suffix.lower() == ".pdf":
        parser.error("--report ne doit pas écraser un PDF")
    _warn_if_keeping_dates(args.date_mode, args.birthdate_mode)
    name_tags = NameTags() if args.tags == "numbered" else None
    if not source.is_dir():
        if args.recursive or args.jobs != 1:
            parser.error("--recursive et --jobs sont réservés aux dossiers")
        if output is not None and output.resolve() == source.resolve():
            logger.error("Choisissez une sortie distincte du fichier PDF source.")
            return 2
        if output is not None and args.report is not None and args.report.resolve() == output.resolve():
            parser.error("--report et -o doivent désigner des fichiers distincts")
        if args.format == "json" and output is None:
            with redirect_stdout(sys.stderr):
                document = _prepare_cli_file(source, args, nlp)
        else:
            document = _prepare_cli_file(source, args, nlp)
        status, details = _finish_cli_file(document, output, args, 1, name_tags)
        return status if _write_cli_report(args.report, [details]) else 2
    if output is None or (output.exists() and not output.is_dir()):
        parser.error("pour un dossier de PDF, indiquez un dossier de sortie avec -o")
    try:
        paths = source.rglob("*") if args.recursive else source.iterdir()
        inputs = sorted(
            (p for p in paths if p.is_file() and p.suffix.lower() == ".pdf"),
            key=lambda p: p.relative_to(source).as_posix(),
        )
    except OSError as exc:
        logger.error("Impossible de lire le dossier : %s", exc)
        return 2
    if not inputs:
        parser.error("aucun fichier PDF trouvé dans le dossier d'entrée")

    status = 0
    reports = []
    manifest = io.StringIO(newline="")
    writer = csv.writer(manifest)
    writer.writerow(("input_path", "output_name"))
    suffix = "json" if args.format == "json" else "txt"
    destinations = [output / f"doc_{index:04d}.{suffix}" for index in range(1, len(inputs) + 1)]
    index_path = output / "index.csv"
    if args.report is not None and args.report.resolve() in {
        path.resolve() for path in [*destinations, index_path]
    }:
        parser.error("--report ne doit pas écraser une sortie du lot")
    for index, (pdf, destination, document) in enumerate(
        zip(inputs, destinations, _prepare_batch(inputs, args, nlp), strict=True), 1
    ):
        result, details = _finish_cli_file(document, destination, args, index, name_tags)
        if args.report is not None:
            reports.append(details)
        if result:
            status = result
        else:
            path = pdf.relative_to(source).as_posix() if args.recursive else str(pdf.absolute())
            writer.writerow((path, destination.name))
    try:
        _write_private_text(index_path, manifest.getvalue())
    except OSError:
        logger.error("Impossible d'écrire l'index des sorties. Vérifiez les droits d'accès.")
        return 2
    return status if _write_cli_report(args.report, reports) else 2


if __name__ == "__main__":
    sys.exit(main())
