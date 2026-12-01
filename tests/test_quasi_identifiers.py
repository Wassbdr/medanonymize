import pytest

from medanonymize import anonymize_text
from medanonymize.phi_rules import find_phi


def _values(text, label):
    return {text[s.start:s.end] for s in find_phi(text) if s.label == label}


@pytest.mark.parametrize(("text", "value"), [
    ("Originaire de Saint-Jean-de-Luz.", "Saint-Jean-de-Luz"),
    ("Commune de Le Kremlin-Bicêtre.", "Le Kremlin-Bicêtre"),
    ("Domiciliée au 12 rue des Aulnes (Sens).", "Sens"),
    ("Docteur Élise Lenoir (Die).", "Die"),
    ("Copie : Dr Faux, Maison des Aulnes, Dole.", "Dole"),
    ("Nice, le 7 mars 2024\nCher Paul,", "Nice"),
    ("Service courrier, Vienne Cedex 09.", "Vienne"),
])
def test_contextual_communes(text, value):
    assert value in _values(text, "VILLE")


@pytest.mark.parametrize("city", ["Tours", "Nice", "Sens", "Vienne", "Orange", "Gap", "Die", "Dole"])
def test_common_word_commune_requires_context(city):
    assert _values(f"Elle vit à {city}.", "VILLE") == {city}
    assert not _values(f"Examen : {city} dans le texte clinique.", "VILLE")
    assert not _values(f"Suivi en {city} modéré.", "VILLE")


@pytest.mark.parametrize(("text", "value"), [
    ("Mme P.", "P."),
    ("Dr A.C.", "A.C."),
    ("le Dr P.Lenoir", "P.Lenoir"),
    ("P. Lenoir\n", "P. Lenoir"),
    ("|Nom|LENOIR P.|", "LENOIR P."),
    ("Chère Élise,", "Élise"),
    ("Confraternellement,\nÉlise Lenoir\n", "Élise Lenoir"),
    ("Rappeler Élise au 01 23 45 67 89.", "Élise"),
    ("mme lenoir", "lenoir"),
    ("|nom|lenoir|prénom|élise|", "élise"),
    ("NOUS AVONS REVU M LENOIR PIERRE", "M LENOIR PIERRE"),
    ("NOUS AVONS REVU MME LENOIR ÉLISE", "MME LENOIR ÉLISE"),
])
def test_names_with_sparse_cues(text, value):
    assert value in _values(text, "NOM")


def test_dictation_reference_remains_labelled():
    assert _values("Dicté par A. Lenoir, réf : AC/ih.", "NDA") == {"AC/ih"}
    assert not _values("Hémoglobine g/dl", "NDA")


def test_lowercase_propagation_leaves_clinical_collisions():
    assert anonymize_text(
        "Mme petit revient. petit a téléphoné. petit épanchement. "
        "Mme parkinson a répondu. parkinson stable.", require_model=False,
    ) == (
        "Mme <NOM_1> revient. <NOM_1> a téléphoné. petit épanchement. "
        "Mme <NOM_2> a répondu. parkinson stable."
    )


@pytest.mark.parametrize(("text", "value"), [
    ("Âge : 93 a.", "93 a."),
    ("Une patiente de 100 ans.", "patiente de 100 ans"),
    ("Patient nonagénaire.", "nonagénaire"),
    ("Patiente centenaire.", "centenaire"),
    ("Cette personne est née en 1918.", "1918"),
])
def test_age_quasi_identifiers(text, value):
    assert value in _values(text, "AGE")
    assert value not in anonymize_text(text, require_model=False)


def test_normal_ages_and_unrelated_clinical_numbers_stay_clear():
    assert not _values("Enfant de 8 ans. Patiente de 89 ans. Âge 88 a. courant 93 A.", "AGE")
    assert anonymize_text("Née en 1918.", require_model=False, age_mode="generalise") == "Née en <AGE>."
    assert anonymize_text(
        "Patient centenaire.", require_model=False, age_mode="generalise",
    ) == "Patient 90+."


@pytest.mark.parametrize(("text", "value"), [
    ("Ancienne institutrice à l'école des Aulnes.", "institutrice à l'école des Aulnes"),
    ("Retraité de boulangerie.", "boulangerie"),
    ("Retraitée de la menuiserie.", "la menuiserie"),
    ("Retraité du commerce.", "commerce"),
    ("Ancien marin-pêcheur.", "marin-pêcheur"),
    ("Ancien infarctus et ancienne fracture.", None),
])
def test_former_profession(text, value):
    assert _values(text, "PROFESSION") == ({value} if value else set())


@pytest.mark.parametrize(("text", "value", "label"), [
    ("Elle habite route du Val Bleu.", "route du Val Bleu", "ADRESSE"),
    ("Domicile : lieu-dit du Val Bleu.", "lieu-dit du Val Bleu", "ADRESSE"),
    ("Domicile : résidence Les Aulnes.", "résidence Les Aulnes", "ADRESSE"),
    ("bâtiment C, appartement 12 (Orange)", "bâtiment C, appartement 12 (Orange)", "ADRESSE"),
    ("hôpital de la Dune Mauve", "hôpital de la Dune Mauve", "HOPITAL"),
    ("clinique mutualiste de la Porte Indigo", "clinique mutualiste de la Porte Indigo", "HOPITAL"),
    ("SSR des Roches Claires", "SSR des Roches Claires", "HOPITAL"),
    ("Contrôle prévu le 7 déc. à Cavale des Brumes.", "Cavale des Brumes", "HOPITAL"),
    ("Courriel : x.y[at]mail.example.", "x.y[at]mail.example", "MAIL"),
])
def test_partial_addresses_care_sites_and_mail(text, value, label):
    assert value in _values(text, label)


def test_nonidentifying_structures_and_invalid_inputs():
    text = "Examen clinique normal. SSR de suite. Résidence surveillée. Rappeler au besoin."
    assert not _values(text, "HOPITAL")
    assert not _values(text, "ADRESSE")
    assert not _values(text, "NOM")
    assert not find_phi("")
    assert not find_phi("x.y[at]mail")


@pytest.mark.parametrize("title", [
    "Mr.", "mr", "m.", "mme", "mlle", "docteur", "dr", "pr", "professeur", "madame", "monsieur",
])
def test_title_bounds_lower_and_mixed_case_names(title):
    text = f"Relais : {title} gaelle Beaumel derval revient demain."
    assert "gaelle Beaumel derval" in _values(text, "NOM")


@pytest.mark.parametrize("text", [
    "Le docteur traitant est informe.", "madame est vue en consultation.", "monsieur presente une toux.",
    "mr. petit epanchement persistant.", "Le dr lasègue reste positif.", "pr.\nLes suites sont simples.",
])
def test_title_keeps_clinical_and_ordinary_text(text):
    assert not _values(text, "NOM")


@pytest.mark.parametrize("address", ["19 Saules Rue", "42 Grand Chemin", "5 rue Haute", "30 du Moulin Avenue"])
def test_numbered_street_without_postcode(address):
    assert _values(f"Adresse : {address}\nLe bilan est rassurant.", "ADRESSE") == {address}


def test_street_without_number_and_clinical_fraction_stay_clear():
    assert not _values("Route de soins. Sous surveillance, EVA 3/10. Les Saules Rue.", "ADRESSE")


@pytest.mark.parametrize(("text", "city"), [
    ("Il conduit un car a Annecy et rentre en fin de semaine.", "Annecy"),
    ("Il travaille pres de Carcassonne.", "Carcassonne"),
    ("Elle revient de Strasbourg demain.", "Strasbourg"),
    ("Il est domicilie a Morlaix.", "Morlaix"),
    ("hopital des Pivoines Cuivrees Amiens\nSecretariat", "Amiens"),
    ("clinique du Sureau Argent, Montauban\nSecretariat", "Montauban"),
])
def test_gazetteer_in_prose_and_letterheads(text, city):
    assert _values(text, "VILLE") == {city}


def test_generic_preposition_preserves_ambiguous_and_clinical_terms():
    assert not _values("Examen du Sens de position. Score de Nantes. Fatigue en Orange.", "VILLE")


@pytest.mark.parametrize(("text", "value", "label"), [
    ("ne le 17/05/1958", "17/05/1958", "DATE_NAISSANCE"),
    ("nee le 23 fevrier 1970", "23 fevrier 1970", "DATE_NAISSANCE"),
    ("Ne\u0301e le 1er aou\u0302t 1970.", "1er aou\u0302t 1970", "DATE_NAISSANCE"),
    ("me\u0301decin traitant : gaelle Beaumel", "gaelle Beaumel", "NOM"),
    ("medecin traitant : gaelle Beaumel", "gaelle Beaumel", "NOM"),
    ("hopital des Pivoines Cuivrees", "hopital des Pivoines Cuivrees", "HOPITAL"),
    ("secretariat, telephone : 01 99 00 00 21", "01 99 00 00 21", "TEL"),
    ("chambre 014", "014", "CHAMBRE"),
    ("Adresse : rue des Pivoines", "rue des Pivoines", "ADRESSE"),
    ("Il est domicilie a rue des Pivoines.", "rue des Pivoines", "ADRESSE"),
    ("Ancienne boulangere.", "boulangere", "PROFESSION"),
    ("Pendant 93 annees.", "93", "AGE"),
])
def test_unaccented_and_decomposed_cues_keep_original_offsets(text, value, label):
    assert value in _values(text, label)
