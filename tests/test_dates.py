"""
Politique de dates : conservation, masquage, décalage.

Le mode par défaut est `tag` : il protège les dates au prix de la chronologie
(délais, durée de séjour, ordre des événements).
Le mode `shift` est le compromis : intervalles préservés, dates absolues fausses.
"""

from __future__ import annotations

import hmac
import os
import re
import stat
from datetime import date

import pytest

from medanonymize.cli import main
from medanonymize.dates import (
    SHIFT_RANGE_DAYS,
    format_date,
    parse_date,
    patient_offset,
    shift_date,
)
from medanonymize.errors import MedAnonymizeError
from medanonymize.phi_rules import date_shift_identity
from medanonymize.pipeline import anonymize_text, process_pdf_detailed
from tests.metrics import anonymize

TEXTE = (
    "Patient: DUPONT Marie\n"
    "Né(e) le: 12/04/1958\n"
    "Admission le 15/03/2024, sortie le 22/03/2024.\n"
)


@pytest.fixture(autouse=True)
def key_file(monkeypatch, tmp_path):
    path = tmp_path / "config" / "key"
    monkeypatch.setenv("MEDANONYMIZE_KEY_FILE", str(path))
    return path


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
    assert "<DATE>" not in sortie

    dates = [parse_date(m)[0] for m in re.findall(r"\d{2}/\d{2}/\d{4}", sortie)]
    assert len(dates) == 3
    naissance, admission, sortie_hosp = dates
    # Chaque date est comparée à la sienne : avec un décalage de -7 jours, la sortie
    # tombe légitimement sur l'ancienne date d'admission.
    assert naissance != date(1958, 4, 12)
    assert admission != date(2024, 3, 15)
    assert sortie_hosp != date(2024, 3, 22)
    assert (sortie_hosp - admission).days == 7
    assert (admission - naissance).days == (date(2024, 3, 15) - date(1958, 4, 12)).days


def test_shift_deterministe():
    """Deux traitements du même document doivent donner le même résultat."""
    assert _anonymize(TEXTE, "shift") == _anonymize(TEXTE, "shift")


def test_shift_uses_local_hmac_key(key_file):
    key_file.parent.mkdir()
    key = bytes(range(32))
    key_file.write_bytes(key)
    digest = hmac.digest(key, b"date-shift\0ipp:08812345", "sha256")
    expected = (int.from_bytes(digest[:4], "big") % SHIFT_RANGE_DAYS + 1)
    if digest[4] % 2:
        expected = -expected
    assert patient_offset("ipp:08812345") == expected
    assert key_file.read_bytes() == key


def test_shift_creates_key_on_demand_and_refuses_invalid_key(key_file):
    assert _anonymize(TEXTE, "tag", tags="plain")
    assert _anonymize("", "shift") == ""
    assert not key_file.exists()
    one = _anonymize(TEXTE, "shift")
    key = key_file.read_bytes()
    assert len(key) == 32
    assert _anonymize(TEXTE, "shift") == one
    if os.name == "posix":
        assert stat.S_IMODE(key_file.stat().st_mode) == 0o600
    key_file.write_bytes(b"invalid")
    with pytest.raises(MedAnonymizeError, match="clé locale") as failure:
        _anonymize(TEXTE, "shift")
    assert str(key_file) not in str(failure.value)
    assert key_file.read_bytes() == b"invalid"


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
        ("15 fe\u0301vrier 2024", date(2024, 2, 15)),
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


def test_date_partielle_sans_ancre_est_balisee():
    assert shift_date("3 mai", 30) is None
    sortie = _anonymize("Revu le 3 mai pour contrôle.\n", "shift")
    assert sortie == "Revu le <DATE> pour contrôle.\n"


@pytest.mark.parametrize("value", [
    "19/09", "19.09", "18 au 19 août", "3 au 5 mars", "lundi 4 novembre", "19 sept.",
    "3 janv", "début novembre 2024", "fin novembre 2024", "mi-novembre 2024",
    "février 2023", "mars 2024", "3 mars",
])
def test_dates_partielles_et_prose_avec_les_trois_politiques(value, monkeypatch):
    monkeypatch.setattr("medanonymize.pipeline.patient_offset", lambda _: 45)
    text = f"Écrit le 15/09/2024. Revu le {value} pour contrôle."
    assert _anonymize(text, "tag") == "Écrit le <DATE>. Revu le <DATE> pour contrôle."
    assert _anonymize(text, "keep") == text
    shifted = _anonymize(text, "shift")
    assert value not in shifted and "<DATE>" not in shifted


def test_clinical_fractions_and_relative_dates_are_preserved():
    text = (
        "TA 12/8 ; PA : 11.8 ; EVA 3/10 ; MMS 26/30 ; score de Wells 2/3 ; "
        "12/8 mmHg ; 4/20 ; fraction 3/10 ; 10.5 mg ; 32/03 ; 07/13 ; J+5 H+48 J0"
    )
    assert _anonymize(text, "tag") == text
    assert _anonymize("Revu le 03/10.", "tag") == "Revu le <DATE>."


def test_shift_preserves_ranges_and_drops_weekday():
    anchor = date(2024, 12, 30)
    assert shift_date("31/12", 2, anchor=anchor) == "02/01"
    assert shift_date("lundi 30 décembre", 2, anchor=anchor) == "1 janvier"
    assert shift_date("30 au 31 décembre", 1, anchor=anchor) == "31 décembre au 1 janvier"
    assert shift_date("du 30 au 31 décembre", 1, anchor=anchor) == "du 31 décembre au 1 janvier"
    assert shift_date("mardi 19 mars 2024", 1) == "20 mars 2024"
    assert shift_date("février 2024", 3) == "02/2024 à 03/2024"
    assert shift_date("31 février", 31, anchor=anchor) is None
    assert _anonymize("Chute dans la nuit du 18 au 19 août.", "tag") == "Chute dans la nuit <DATE>."


def test_inferred_year_uses_letter_date_then_nearest_care_date(monkeypatch):
    monkeypatch.setattr("medanonymize.pipeline.patient_offset", lambda _: 1)
    text = "Revu le 28/02, contrôle le 01/03/2023.\nFableville, le 10 mars 2024."
    assert "Revu le 29/02" in _anonymize(text, "shift")
    assert "Revu le 01/03" in _anonymize(text.splitlines()[0], "shift")


@pytest.mark.parametrize(("source", "expected"), [
    ("|IPP|AB-08812345|\n|INS|1 58 04 59 826 096 91|", "ipp:ab08812345"),
    ("|INS|1 58 04 59 826 096 91|", "nir:1580459826096"),
    ("NIR : 1580459826096", "nir:1580459826096"),
    ("|Nom|Des Aulnes|\n|Né(e) le|12/04/1958|", "birth:1958-04-12:desaulnes"),
    ("Patient : Élise FAUCON\nNée le 12/04/1958", "birth:1958-04-12:faucon"),
    ("Signé par Élise Faucon\nNé(e) le 12/04/1958", None),
    ("", None),
])
def test_patient_identity_precedence(source, expected):
    assert date_shift_identity(source) == expected


def test_patient_shift_same_across_files_and_renames(pdf_factory, tmp_path, key_file, caplog):
    base = "COMPTE RENDU DE CONSULTATION\nPatient : FAUCON Élise\n"
    first = pdf_factory(base + "IPP : AB-08812345\nAdmission le 15/03/2024.\n")
    patient = first.rename(tmp_path / "first.pdf")
    second = pdf_factory(base + "IPP : ab08812345\nAdmission le 20/03/2024.\n")
    other = second.rename(tmp_path / "second.pdf")
    output = tmp_path / "out.txt"

    def shift(path):
        assert main([str(path), "-o", str(output), "--mode", "rules", "--date-mode", "shift",
                     "--full"]) == 0
        return output.read_text(encoding="utf-8")

    one, two = shift(patient), shift(other)
    dates = [parse_date(re.search(r"\d{2}/\d{2}/\d{4}", text)[0])[0] for text in (one, two)]
    assert (dates[1] - dates[0]).days == 5
    renamed = patient.rename(tmp_path / "renamed.pdf")
    assert shift(renamed) == one
    assert process_pdf_detailed(
        renamed, require_model=False, body_only=False, date_mode="shift",
    )["anonymized"] == one
    key = key_file.read_bytes()
    assert key not in output.read_bytes() and key.hex() not in one + two + caplog.text
    assert str(key_file) not in one + two + caplog.text


def test_file_fallback_does_not_depend_on_name(pdf_factory, tmp_path):
    pdf = pdf_factory(
        "Consultation le 15/03/2024.\n"
        "Un bilan clinique est prévu lors de la prochaine consultation.\n"
        "Le traitement et la surveillance restent inchangés.\n"
    )

    def shift(path):
        return process_pdf_detailed(
            path, require_model=False, body_only=False, date_mode="shift",
        )["anonymized"]

    initial = shift(pdf)
    assert "15/03/2024" not in initial
    assert shift(pdf.rename(tmp_path / "renamed.pdf")) == initial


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
