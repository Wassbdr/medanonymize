"""
Signalement des passages mal reconnus.

Une erreur d'OCR silencieuse est le pire cas : `4130 µg/l` lu `X130` reste plausible
à l'œil dans un pavé de texte. Ces tests garantissent que les erreurs typiques sont
désignées, et surtout que le contenu clinique correct ne l'est pas — un détecteur
bruyant serait ignoré, donc inutile.
"""

from __future__ import annotations

import pytest

from medanonymize.qualite import detecter_suspicions


def _textes(texte: str) -> list[str]:
    return [s.texte for s in detecter_suspicions(texte)]


@pytest.mark.parametrize(
    "texte,attendu",
    [
        ("La cuprurie était très élevée à X130 µg/l, ce qui", "X130"),
        ("puis, 20 mpg/kg/jour, pendant 5 jours", "mpg/kg/jour"),
        ("Les ASAT sont à 72 UT/I, les ALAT", "UT/I"),
        ("née le 7.919900, a été hospitalisée", "7.919900,"),
        ("Hb à 43 g/1, et une insuffisance", "g/1"),
    ],
)
def test_erreurs_signalees(texte, attendu):
    assert any(attendu in t for t in _textes(texte)), f"« {attendu} » non signalé"


@pytest.mark.parametrize(
    "texte",
    [
        "Les ASAT sont à 93 UI/l et les ALAT à 29 UI/l.",
        "une Hb à 43 g/l, une BT à 189 µmol/l et une BC à 53 µmol/l.",
        "Les GB sont à 16,12 G/l ; les Pq sont à 216 g/l.",
        "TROLOVOL : 300 mg x 3/jour ; BECILAN : 250 mg/jour.",
        "La rate est mesurée à 125 mm de grand axe.",
        "une masse osseuse à - 2DS, une masse grasse",
        "hospitalisée du 26 juillet au 21 août 2002 pour maladie de Wilson.",
        "Le dosage réalisé le 26.7.02 retrouvait un taux à 0,088 g/l.",
        "La sérologie Parovirus B19 est positive en IgG.",
        "un anneau de Kayser-Fleischer bilatéral",
        "traitement par D-Pénicillamine à doses croissantes",
        "ne met pas en évidence de shunt intra-pulmonaire.",
        "L'haptoglobine est effondrée. L'examen clinique retrouve",
        "pas d'hypoglycémie, pas d'hippocratisme digital",
        "TP à 28 % et un facteur V à 21 %.",
    ],
)
def test_aucun_faux_positif_sur_du_contenu_correct(texte):
    """
    Un détecteur bruyant serait ignoré par le relecteur, donc inutile.

    Ce jeu couvre les pièges : unités correctes, dates françaises abrégées,
    nomenclatures (« B19 »), noms composés, élisions et emprunts (« shunt »).
    """
    assert not detecter_suspicions(texte), f"faux positif sur : {texte}"


def test_rien_a_signaler_sur_un_texte_propre():
    assert detecter_suspicions("Le patient va bien. Sortie autorisée.") == []


def test_positions_exploitables():
    texte = "élevée à X130 µg/l"
    for suspicion in detecter_suspicions(texte):
        assert texte[suspicion.start : suspicion.end] == suspicion.texte
