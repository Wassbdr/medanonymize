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
        ("CHU des Saules Bleus", "<CHU>"),
        ("Clinique Cormoran", "<CLINIQUE>"),
        ("Hôpital Aurorelune", "<HOPITAL>"),
        ("EHPAD Les Tilleuls Mauves", "<EHPAD>"),
        ("Institut des Aurores d'Argile", "<INSTITUT>"),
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
        "Domiciliée 75002 Paris. Transfert au CHU des Saules Bleus.\n"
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
    assert "<NOM_1>" in sortie


def test_generalisation_desactivee_par_defaut():
    texte = "Domiciliée 75002 Paris.\n"
    assert "<CODE_POSTAL>" in anonymize_text(texte, None, require_model=False, seed="t")


# --------------------------------------------------------------------------------------
# Politique d'âge et traitement du sexe
# --------------------------------------------------------------------------------------


def _anon(texte: str, **kwargs) -> str:
    return anonymize_text(texte, None, require_model=False, seed="t", **kwargs)


@pytest.mark.parametrize(
    "texte,valeur",
    [
        ("Patiente de 45 ans, autonome.", "45"),
        ("Homme de 72 ans, marié.", "72"),
        ("Enfant de 8 ans.", "8"),
        ("Patient de 89 ans.", "89"),
    ],
)
def test_ages_courants_toujours_conserves(texte, valeur):
    """Un âge courant n'identifie personne : il est conservé quelle que soit la politique."""
    for mode in ("keep", "tag", "generalise"):
        assert valeur in _anon(texte, age_mode=mode), f"âge {valeur} perdu en mode {mode}"


@pytest.mark.parametrize("mode,attendu", [("keep", "97"), ("tag", "<AGE>"), ("generalise", "90+")])
def test_politique_des_grands_ages(mode, attendu):
    """Au-delà de 89 ans, la population est rare donc singularisante."""
    assert attendu in _anon("Patiente âgée de 97 ans, autonome.", age_mode=mode)


def test_age_mode_keep_conserve_les_grands_ages():
    sortie = _anon("Femme de 91 ans en institution.", age_mode="keep")
    assert "91 ans" in sortie


@pytest.mark.parametrize(
    "texte",
    [
        "Sexe: masculin.",
        "Sexe : F",
        "Patiente de sexe féminin.",
        "Homme de 60 ans.",
        "Femme ménopausée.",
    ],
)
def test_sexe_jamais_masque(texte):
    """
    Le sexe n'est ciblé par aucune règle.

    Faiblement identifiant seul, il est le troisième terme du triplet
    *naissance + sexe + code postal* : le risque se casse en généralisant les deux
    autres, pas en effaçant celui-ci — qui est cliniquement indispensable.
    """
    assert _anon(texte) == texte


def test_sexe_conserve_meme_en_generalisation():
    texte = "Patient de sexe masculin, 45 ans, domicilié 75002 Paris.\n"
    sortie = _anon(texte, generalise_mode=True)
    assert "sexe masculin" in sortie
    assert "45 ans" in sortie
    assert "75***" in sortie
