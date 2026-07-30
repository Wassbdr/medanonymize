"""
Signalement des passages mal reconnus.

Une erreur d'OCR silencieuse est le pire cas : `2250 µg/l` lu `X250` reste plausible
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
        ("La ferritine était un peu élevée à X250 µg/l, ce qui", "X250"),
        ("puis, 15 mpg/kg/jour, pendant 7 jours", "mpg/kg/jour"),
        ("Les ALAT sont à 38 UT/I, les GGT", "UT/I"),
        ("vu le 3.419850, en consultation", "3.419850,"),
        ("Hb à 128 g/1, et une carence", "g/1"),
    ],
)
def test_erreurs_signalees(texte, attendu):
    assert any(attendu in t for t in _textes(texte)), f"« {attendu} » non signalé"


@pytest.mark.parametrize(
    "texte",
    [
        "Les ASAT sont à 35 UI/l et les ALAT à 41 UI/l.",
        "une Hb à 131 g/l, une BT à 12 µmol/l et une BC à 4 µmol/l.",
        "Les GB sont à 7,45 G/l ; les Pq sont à 254 g/l.",
        "DOLIPRANE : 500 mg x 3/jour ; SPECIAFOLDINE : 5 mg/jour.",
        "Le rein droit est mesuré à 108 mm de grand axe.",
        "une taille à - 1DS, un poids stable",
        "hospitalisé du 3 mars au 12 avril 2019 pour maladie de Crohn.",
        "Le dosage réalisé le 4.5.19 retrouvait un taux à 0,031 g/l.",
        "La carence en vitamine B12 est corrigée.",
        "une maladie de Charcot-Marie-Tooth connue",
        "traitement par L-Thyroxine à doses croissantes",
        "ne met pas en évidence de shunt porto-cave.",
        "L'albumine est normale. L'examen clinique retrouve",
        "pas d'hypertension, pas d'hépatomégalie",
        "TP à 75 % et un hématocrite à 41 %.",
    ],
)
def test_aucun_faux_positif_sur_du_contenu_correct(texte):
    """
    Un détecteur bruyant serait ignoré par le relecteur, donc inutile.

    Ce jeu couvre les pièges : unités correctes, dates françaises abrégées,
    nomenclatures (« B12 »), noms composés, élisions et emprunts (« shunt »).
    """
    assert not detecter_suspicions(texte), f"faux positif sur : {texte}"


def test_rien_a_signaler_sur_un_texte_propre():
    assert detecter_suspicions("Le patient va bien. Sortie autorisée.") == []


def test_positions_exploitables():
    texte = "élevée à X250 µg/l"
    for suspicion in detecter_suspicions(texte):
        assert texte[suspicion.start : suspicion.end] == suspicion.texte
