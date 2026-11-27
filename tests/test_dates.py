"""
Politique de dates : conservation, masquage, décalage.

Le mode par défaut est `tag` : il protège les dates au prix de la chronologie
(délais, durée de séjour, ordre des événements).
Le mode `shift` est le compromis : intervalles préservés, dates absolues fausses.
"""

from __future__ import annotations

from datetime import date

import pytest

from medanonymize.dates import document_offset, format_date, parse_date, shift_date
from medanonymize.pipeline import anonymize_text
from tests.metrics import anonymize

TEXTE = (
    "Patient: DUPONT Marie\n"
    "Né(e) le: 12/04/1958\n"
    "Admission le 15/03/2024, sortie le 22/03/2024.\n"
)


def _anonymize(text: str, mode: str, **kwargs) -> str:
    return anonymize_text(text, None, require_model=False, date_mode=mode, seed="t", **kwargs)


def test_mode_keep_conserve_les_dates(caplog):
    sortie = _anonymize(TEXTE, "keep")
    assert "12/04/1958" in sortie
    assert "15/03/2024" in sortie
    assert "22/03/2024" in sortie
    assert "Conservation explicite des dates" in caplog.text
    # Le nom reste masqué : seule la politique de dates change.
    assert "DUPONT" not in sortie


def test_mode_tag_masque_les_dates():
    sortie = _anonymize(TEXTE, "tag")
    assert "15/03/2024" not in sortie
    assert "12/04/1958" not in sortie
    assert "<DATE>" in sortie
    assert "<DATE_NAISSANCE>" in sortie


def test_mode_shift_preserve_les_intervalles():
    """L'invariant central du décalage : les durées restent exactes."""
    sortie = _anonymize(TEXTE, "shift")
    assert "15/03/2024" not in sortie
    assert "<DATE>" not in sortie

    import re

    dates = [parse_date(m)[0] for m in re.findall(r"\d{2}/\d{2}/\d{4}", sortie)]
    assert len(dates) == 3
    naissance, admission, sortie_hosp = dates
    assert (sortie_hosp - admission).days == 7
    assert (admission - naissance).days == (date(2024, 3, 15) - date(1958, 4, 12)).days


def test_shift_deterministe():
    """Deux traitements du même document doivent donner le même résultat."""
    assert _anonymize(TEXTE, "shift") == _anonymize(TEXTE, "shift")


def test_shift_differe_entre_documents():
    a = document_offset("dossier_a.pdf")
    b = document_offset("dossier_b.pdf")
    assert a != b


def test_birthdate_mode_independant():
    """La date de naissance peut être durcie séparément."""
    sortie = _anonymize(TEXTE, "keep", birthdate_mode="tag")
    assert "<DATE_NAISSANCE>" in sortie
    assert "12/04/1958" not in sortie
    # Les dates de soins restent intactes.
    assert "15/03/2024" in sortie


@pytest.mark.parametrize(
    "brut,attendu",
    [
        ("15/03/2024", date(2024, 3, 15)),
        ("15-03-2024", date(2024, 3, 15)),
        ("15.03.24", date(2024, 3, 15)),
        ("2024-03-15", date(2024, 3, 15)),
        ("15 mars 2024", date(2024, 3, 15)),
        ("1er janvier 2023", date(2023, 1, 1)),
        ("12/04/58", date(1958, 4, 12)),
    ],
)
def test_parse_date(brut, attendu):
    parsed = parse_date(brut)
    assert parsed is not None, brut
    assert parsed[0] == attendu


@pytest.mark.parametrize(
    "brut", ["15/03/2024", "2024-03-15", "15 mars 2024", "1er janvier 2023", "15.03.24"]
)
def test_format_preserve_la_forme(brut):
    """Une date décalée doit garder son style d'écriture d'origine."""
    value, fmt = parse_date(brut)
    assert format_date(value, fmt) == brut


def test_date_invalide_refusee():
    assert parse_date("32/13/2024") is None
    assert parse_date("pas une date") is None


def test_date_partielle_non_decalee():
    """« 3 mai » n'a pas d'année : le décalage est mal défini, on laisse tel quel."""
    assert shift_date("3 mai", 30) is None
    sortie = _anonymize("Revu le 3 mai pour contrôle.\n", "shift")
    assert "3 mai" in sortie


def test_dates_conservees_avec_keep_dans_le_corpus():
    from tests.corpus import CASES

    for case in CASES:
        if not case.date_leaks:
            continue
        sortie = anonymize(case.text, date_mode="keep")
        for valeur in case.date_leaks:
            assert valeur in sortie, f"{case.name} : « {valeur} » masquée alors que keep"


def test_default_masks_full_and_birth_dates():
    sortie = anonymize_text(TEXTE, require_model=False)
    assert "<DATE_NAISSANCE>" in sortie and sortie.count("<DATE>") == 2
    assert "12/04/1958" not in sortie
    assert "15/03/2024" not in sortie
    assert "22/03/2024" not in sortie
