"""
Non-régression sur les fuites de PHI.

Ces tests tournent **sans le modèle** : ils mesurent donc le filet de sécurité seul.
Toute règle qu'on affaiblirait ferait échouer un cas ici. Les tests équivalents avec
modèle sont dans `test_model.py`.
"""

from __future__ import annotations

import pytest

from medanonymize.phi_rules import find_phi
from tests.corpus import CASES, rules_only_cases
from tests.metrics import anonymize, evaluate_case, recall

#: Rappel minimal exigé des règles seules sur le corpus hors cas « nom nu ».
MIN_RECALL_RULES = 0.95


@pytest.mark.parametrize("case", rules_only_cases(), ids=lambda c: c.name)
def test_aucune_fuite_par_regles(case):
    report = evaluate_case(case)
    assert not report.leaked, (
        f"{case.name} : PHI encore présente {report.leaked}\n--- sortie ---\n{report.output}"
    )


def test_rappel_global_regles():
    reports = [evaluate_case(case) for case in rules_only_cases()]
    score = recall(reports)
    assert score >= MIN_RECALL_RULES, f"rappel des règles {score:.1%} < {MIN_RECALL_RULES:.0%}"


@pytest.mark.parametrize(
    "label,texte,attendu",
    [
        ("IPP", "IPP: 08812345", "08812345"),
        ("NDA", "N° de séjour: 9988776", "9988776"),
        ("ID_PRO", "RPPS: 10101234567", "10101234567"),
        ("SECU", "NIR: 2 58 04 75 116 001 42", "2 58 04 75 116"),
        ("NOM", "adressée par le docteur bernard Leroy", "Leroy"),
        ("NOM", "DUPONT Marie, née le 12/04/1958", "DUPONT"),
        ("TEL", "Tél 01 42 68 99 00", "01 42 68 99 00"),
        ("MAIL", "contact: a.b@chu-exemple.fr", "a.b@chu-exemple.fr"),
    ],
)
def test_labels_critiques_detectes(label, texte, attendu):
    """Chaque famille d'identifiant a au moins une détection garantie."""
    assert attendu not in anonymize(texte), f"{label} non détecté dans « {texte} »"


@pytest.mark.parametrize(
    "label,texte,attendu",
    [
        ("DATE", "revu le 3 mai", "3 mai"),
        ("DATE", "admission le 15/03/2024", "15/03/2024"),
        ("DATE_NAISSANCE", "Né(e) le: 03/03/1970", "03/03/1970"),
    ],
)
def test_dates_detectees_en_mode_tag(label, texte, attendu):
    """
    Les dates sont bien localisées, même si la politique par défaut les conserve.

    Voir `medanonymize.dates` : masquer les dates détruit la chronologie, donc le
    défaut est `keep`. Ce test vérifie la détection, pas la politique.
    """
    assert attendu not in anonymize(texte, date_mode="tag")


def test_nir_faux_positif_evite():
    """Une suite de chiffres qui n'a pas la longueur d'un NIR n'est pas un NIR."""
    spans = find_phi("Numération: 12345678 leucocytes")
    assert not [s for s in spans if s.label == "SECU"]


def test_aucun_span_traverse_un_saut_de_ligne():
    """
    Invariant structurel : la cause première de la sur-capture d'origine.
    """
    for case in CASES:
        for span in find_phi(case.text):
            fragment = case.text[span.start : span.end]
            assert "\n" not in fragment, (
                f"{case.name} : l'empan {span.label} franchit un saut de ligne "
                f"-> {fragment!r}"
            )


def test_longueur_des_spans_bornee():
    from medanonymize.phi_rules import MAX_SPAN_LEN

    for case in CASES:
        for span in find_phi(case.text):
            assert span.length <= MAX_SPAN_LEN, f"{case.name} : empan {span.label} trop long"
