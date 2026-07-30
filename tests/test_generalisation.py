"""
Généralisation : conserver de l'information exploitable au lieu de tout effacer.

Le triplet *date de naissance complète + sexe + code postal* est le vecteur de
ré-identification le plus efficace. Généraliser deux de ses trois membres le casse
sans rien retirer de cliniquement utile.
"""

from __future__ import annotations

import pytest

from medanonymize.generalisation import (
    generalise_age,
    generalise_date,
    generalise_hopital,
    generalise_zip,
)
from medanonymize.pipeline import anonymize_text


def _gen(text: str, **kwargs) -> str:
    return anonymize_text(
        text, None, require_model=False, generalise_mode=True, seed="t", **kwargs
    )


@pytest.mark.parametrize(
    "brut,attendu",
    [
        ("75002", "75***"),
        ("13008", "13***"),
        ("59000", "59***"),
        # Corse et outre-mer se codent sur trois chiffres.
        ("20000", "200**"),
        ("97400", "974**"),
        ("98800", "988**"),
    ],
)
def test_zip_vers_departement(brut, attendu):
    assert generalise_zip(brut) == attendu


@pytest.mark.parametrize(
    "brut,attendu",
    [("45", "45"), ("89", "89"), ("90", "90+"), ("97", "90+"), ("104", "90+")],
)
def test_age_plafonne(brut, attendu):
    """Les grands âges sont rares, donc singularisants : classe ouverte au-delà de 89."""
    assert generalise_age(brut) == attendu


@pytest.mark.parametrize(
    "brut,attendu",
    [
        ("CHU de Bordeaux", "<CHU>"),
        ("Clinique Pasteur", "<CLINIQUE>"),
        ("Hôpital Necker", "<HOPITAL>"),
        ("EHPAD Les Tilleuls", "<EHPAD>"),
        ("Institut Gustave Roussy", "<INSTITUT>"),
    ],
)
def test_hopital_vers_type(brut, attendu):
    """Le niveau de recours est cliniquement informatif, le nom ne l'est pas."""
    assert generalise_hopital(brut) == attendu


def test_date_naissance_vers_annee():
    assert generalise_date("12/04/1958") == "1958"
    assert generalise_date("12/04/1958", precision="month") == "04/1958"


def test_date_incomplete_reste_masquee():
    assert generalise_date("3 mai") == "<DATE>"


def test_pipeline_generalise():
    texte = (
        "Patiente DUPONT Marie, née le 12/04/1958, âgée de 97 ans.\n"
        "Domiciliée 75002 Paris. Transfert au CHU de Bordeaux.\n"
    )
    sortie = _gen(texte, birthdate_mode="tag")

    assert "1958" in sortie
    assert "12/04/1958" not in sortie
    assert "90+" in sortie
    assert "97" not in sortie
    assert "75***" in sortie
    assert "<CHU>" in sortie
    # Le nom n'admet pas de version moins précise : il reste masqué.
    assert "DUPONT" not in sortie


def test_pas_de_generalisation_pour_les_identifiants_directs():
    """Un NIR ou un nom n'a pas de forme intermédiaire qui garde du sens."""
    sortie = _gen("NIR: 2 58 04 75 116 001 42 - Patient: DUPONT Marie\n")
    assert "<NIR>" in sortie
    assert "<NOM>" in sortie


def test_generalisation_desactivee_par_defaut():
    texte = "Domiciliée 75002 Paris.\n"
    assert "<CODE_POSTAL>" in anonymize_text(texte, None, require_model=False, seed="t")
