"""
Tests dépendant du modèle eds-pseudo.

Ignorés automatiquement quand le modèle n'est pas disponible (accès HuggingFace
requis) : la CI mesure alors les règles seules, et ces tests garantissent que le
modèle apporte bien ce qu'on attend de lui.
"""

from __future__ import annotations

import pytest

from medanonymize.pipeline import anonymize_text, find_all_phi
from tests.conftest import requires_model
from tests.corpus import CASES
from tests.metrics import evaluate_case, recall

pytestmark = requires_model


def test_modele_charge(nlp):
    assert nlp is not None


def test_nom_nu_detecte(nlp):
    """
    L'apport propre du modèle : un nom sans civilité ni libellé déclencheur.

    Aucune règle ne peut trouver « Ghislaine Vandenberghe » au fil du texte sans
    produire un volume inacceptable de faux positifs.
    """
    texte = "L'état de Ghislaine Vandenberghe s'est amélioré sous traitement.\n"
    labels = {span.label for span in find_all_phi(texte, nlp)}
    assert "NOM" in labels


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_aucune_fuite_avec_modele(case, nlp):
    report = evaluate_case(case, nlp)
    assert not report.leaked, (
        f"{case.name} : PHI encore présente {report.leaked}\n--- sortie ---\n{report.output}"
    )


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_pas_de_destruction_avec_modele(case, nlp):
    report = evaluate_case(case, nlp)
    assert not report.destroyed, (
        f"{case.name} : contenu clinique détruit {report.destroyed}\n"
        f"--- sortie ---\n{report.output}"
    )


def test_rappel_complet(nlp):
    reports = [evaluate_case(case, nlp) for case in CASES]
    score = recall(reports)
    assert score >= 0.98, f"rappel règles+modèle {score:.1%} < 98%"


def test_le_modele_ne_degrade_pas_les_regles(nlp):
    """Ajouter le modèle ne doit jamais faire perdre une détection des règles."""
    for case in CASES:
        if case.needs_model:
            continue
        sans = evaluate_case(case, None)
        avec = evaluate_case(case, nlp)
        assert avec.caught >= sans.caught, f"{case.name} : régression avec le modèle"


# --------------------------------------------------------------------------------------
# Propagation des noms
# --------------------------------------------------------------------------------------


def test_propagation_rattrape_les_occurrences_manquees(nlp):
    """
    Un modèle juge chaque occurrence dans son contexte local.

    Mesure sur un courrier réel : « Mélanie » était reconnu 12 fois sur 13, l'oubli
    tombant après une phrase se terminant par un terme rare. Or l'identité d'un mot ne
    dépend pas de son contexte : s'il désigne une personne une fois, il la désigne
    partout dans le même document.
    """
    texte = (
        "La petite Mélanie NOTIN a été hospitalisée.\n"
        "L'haptoglobine est effondrée. Mélanie est alors transfusée.\n"
        "Mélanie a quitté le service.\n"
    )
    sortie = anonymize_text(texte, nlp, seed="t")
    assert "Mélanie" not in sortie, "une occurrence a échappé à la propagation"
    assert "haptoglobine" in sortie


def test_propagation_ne_masque_pas_le_vocabulaire_courant(nlp):
    """
    Garde-fou : la propagation ne doit pas mordre sur un mot commun homographe.

    La comparaison est sensible à la casse et bornée par des frontières de mot.
    """
    texte = (
        "Le patient Pierre DURAND a été opéré.\n"
        "Une pierre au niveau du rein a été retirée par lithotritie.\n"
    )
    sortie = anonymize_text(texte, nlp, seed="t")
    assert "pierre au niveau du rein" in sortie
    assert "DURAND" not in sortie


def test_propagation_desactivable(nlp):
    from medanonymize.pipeline import find_all_phi

    texte = "La petite Mélanie NOTIN. Mélanie est transfusée."
    avec = len(find_all_phi(texte, nlp, propager=True))
    sans = len(find_all_phi(texte, nlp, propager=False))
    assert avec >= sans
