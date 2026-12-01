"""
Non-régression sur la destruction de contenu clinique.

Le bug d'origine : le motif hôpital, en `IGNORECASE` avec `\\s` gourmand, avalait le
texte des lignes suivantes, et `CH` mordait dans `CHIRURGIE`, `CHOREE`, `CHOLESTASE`.
Masquer du contenu médical est un défaut aussi grave qu'une fuite : le document
anonymisé devient inexploitable, sans que personne ne s'en aperçoive.
"""

from __future__ import annotations

import random
from string import ascii_lowercase

import pytest

from medanonymize.phi_rules import find_phi
from tests.corpus import CASES
from tests.metrics import anonymize, evaluate_case

TERMES_CLINIQUES = [
    "CHIRURGIE",
    "CHOREE",
    "CHOLESTASE",
    "CHOC",
    "CHIMIOTHERAPIE",
    "CHOLECYSTECTOMIE",
    "CHARGE",
    "CHUTE",
    "CHONDROCALCINOSE",
    "chorée",
    "chirurgical",
    "Huntington",
    "Parkinson",
    "Crohn",
]


def test_communes_in_context_without_clinical_eponym():
    from medanonymize import anonymize_text

    src = ("Réside à Aix-en-Provence. Retour prévu vers L’Haÿ-les-Roses. "
           "Évaluation du syndrome de Paris et de la maladie de Crohn.")
    assert anonymize_text(src, require_model=False) == (
        "Réside à <VILLE>. Retour prévu vers <VILLE>. "
        "Évaluation du syndrome de Paris et de la maladie de Crohn."
    )


def test_name_propagation_does_not_mask_eponym():
    from medanonymize import anonymize_text

    src = "Patient : Jules Parkinson. Parkinson signale une fatigue. Maladie de Parkinson."
    out = anonymize_text(src, require_model=False)
    assert out == "Patient : <NOM_1>. <NOM_1> signale une fatigue. Maladie de Parkinson."


def test_propagation_respects_clinical_use_not_just_the_surname():
    src = (
        "Patient : Jean Petit. Petit se plaint peu. Petit épanchement pleural.\n"
        "Patient : Jules Parkinson. Parkinson stable. Signe de Parkinson.\n"
        "Patient : Léa Hodgkin. Lymphome de Hodgkin.\n"
        "Patient : Jules Dupont. Dupont stable."
    )
    assert anonymize(src) == (
        "Patient : <NOM_1>. <NOM_1> se plaint peu. Petit épanchement pleural.\n"
        "Patient : <NOM_2>. Parkinson stable. Signe de Parkinson.\n"
        "Patient : <NOM_3>. Lymphome de Hodgkin.\n"
        "Patient : <NOM_4>. <NOM_4> stable."
    )


def test_postcodes_never_capture_parts_of_longer_digit_strings():
    rng = random.Random(620)
    for _ in range(80):
        code = f"{rng.randrange(1000, 99000):05d}"
        digits = "".join(rng.choices("0123456789", k=rng.randint(1, 15)))
        assert (code, "ZIP") in _hits(f"{code} Paris")
        for identifier in (digits + code, code + digits, digits + code + digits):
            assert not any(label == "ZIP" for _, label in _hits(f"{identifier} Paris"))


def _hits(text):
    return {(text[s.start:s.end], s.label) for s in find_phi(text)}


def test_lowercase_words_are_not_administrative_values_or_an_implicit_profession():
    rng = random.Random(619)
    for _ in range(80):
        word = "".join(rng.choices(ascii_lowercase, k=rng.randint(3, 15)))
        for cue, forbidden in (
            ("lit", "CHAMBRE"), ("chambre", "CHAMBRE"), ("ALD", "ID_ASSURANCE"),
            ("travaille comme", "PROFESSION"),
        ):
            assert not any(label == forbidden for _, label in _hits(f"{cue} {word}"))
    assert ("B-21", "CHAMBRE") in _hits("Lit B-21")
    assert ("AXB3-9", "ID_ASSURANCE") in _hits("ALD : AXB3-9")
    assert ("infirmière", "PROFESSION") in _hits("Travaille comme infirmière depuis mai")
    assert ("architecte", "PROFESSION") in _hits("Profession : architecte à domicile")


@pytest.mark.parametrize("value", ["AB-123-CD", "1234 AB 29", "456 AB 2A"])
def test_plate_requires_a_nearby_vehicle_cue(value):
    assert (value, "PLAQUE") in _hits(f"Véhicule immatriculé {value}.")
    assert (value, "PLAQUE") in _hits(f"{value} (plaque)")
    assert (value, "PLAQUE") not in _hits(f"Référence {value}.")
    assert (value, "PLAQUE") not in _hits(f"Voiture {'x' * 31} {value}.")


@pytest.mark.parametrize("value", ["OI-123-CD", "AB-123-EU", "AB-123-SS", "WW-123-AB", "AB-000-XY"])
def test_plate_respects_siv_exclusions(value):
    assert not any(label == "PLAQUE" for _, label in _hits(f"Plaque : {value}."))


@pytest.mark.parametrize("text", [
    "", "Repos au lit strict, lit du malade.", "ALD exonérante.", "VS 102 MM.",
    "EXAMEN CLINIQUE NORMAL TA 12/8 ; EVA 3/10.", "Bilan clinique rassurant.",
    "Travaille comme avant sans dyspnée d'effort.", "Travaille à mi-temps depuis son infarctus.",
    "Patient sous Augmentin 1 g.", "Patiente sous Inexium.", "Patiente : SOUS Inexium.",
    "Retour de son fils. Suivi en ville.",
])
def test_clinical_text_is_not_an_identifier(text):
    assert anonymize(text) == text


def test_establishment_stops_before_vital_signs_and_prose_date_before_age():
    text = "Clinique des Aulnes TA 12/8. Revu le 10 décembre. 65 ans."
    assert anonymize(text) == "<HOPITAL> TA 12/8. Revu le <DATE>. 65 ans."
    assert ("10 déc. 2024", "DATE") in _hits("Revu le 10 déc. 2024.")


def test_unicode_email_and_url_without_scheme():
    emails = ("élodie.ça@example.org", "e\u0301lodie@example.org")
    for email in emails:
        assert (email, "MAIL") in _hits(f"Contact : {email}.")
    assert ("www.portail.example/rdv", "URL") in _hits("RDV : www.portail.example/rdv.")
    assert not any(label == "URL" for _, label in _hits("nom@www.portail.example"))


def test_table_rules_preserve_cells_and_use_original_offsets():
    source = (
        "Données d'identité :\r\n"
        "| **Nom** | LE FABLE | Prénom | Élise |\r\n"
        "| Né(e) le|11/04/1958|Sexe|F|\n"
        "IPP|9515054508|Séjour|781937346\n"
        "| INS | 1 58 04 59 826 096 91 | Chambre | B-21 |\n"
        "| profession | infirmière | Adresse|12 rue des Lilas|Ville|Paris|\n"
        "| validé par | FAUCON É. | Courriel | élise @ local.example |"
    )
    assert anonymize(source) == (
        "Données d'identité :\r\n"
        "| **Nom** | <NOM_1> | Prénom | <PRENOM_1> |\r\n"
        "| Né(e) le|<DATE_NAISSANCE>|Sexe|F|\n"
        "IPP|<IPP>|Séjour|<NDA>\n"
        "| INS | <NIR> | Chambre | <CHAMBRE> |\n"
        "| profession | <PROFESSION> | Adresse|<ADRESSE>|Ville|<VILLE>|\n"
        "| validé par | <NOM_2> | Courriel | <EMAIL> |"
    )


def test_table_labels_work_in_glued_rows_without_crossing_empty_cells_or_lines():
    source = (
        "|patient|le fable élise||| |IPP|9515054508| |Séjour|781937346|\n"
        "|Nom|Prénom|\n"
        "|Nom||IPP|\n"
        "|---|---|\n"
        "|Patiente|sous Inexium|\n"
        "|Papier|"
    )
    assert anonymize(source) == (
        "|patient|<NOM_1>||| |IPP|<IPP>| |Séjour|<NDA>|\n"
        "|Nom|Prénom|\n"
        "|Nom||IPP|\n"
        "|---|---|\n"
        "|Patiente|sous Inexium|\n"
        "|Papier|"
    )


@pytest.mark.parametrize(("source", "value", "label"), [
    ("numéro 25H56194", "25H56194", "NDA"),
    ("n°12345", "12345", "NDA"),
    ("N° de série PJN7873667", "PJN7873667", "NDA"),
    ("Pacemaker série PJN7873667", "PJN7873667", "ID_PRO"),
    ("Ordonnance sécurisée n° 089058180", "089058180", "NDA"),
    ("| Prélèvement n° | 25H56194 |", "25H56194", "NDA"),
    ("Réf : AC/ih", "AC/ih", "NDA"),
    ("Référence: AB12345-CD", "AB12345-CD", "NDA"),
    ("RPPS 10001966860 - ADELI", "10001966860", "ID_PRO"),
    ("RPPS 103579511117", "103579511117", "ID_PRO"),
    ("ADELI 29 1 91330 1 Dicté par", "29 1 91330 1", "ID_PRO"),
    ("FINESS : 295443577 57 route", "295443577", "ID_PRO"),
    ("| FINESS | 295443577 |", "295443577", "ID_PRO"),
])
def test_reference_and_professional_id_spans(source, value, label):
    assert (value, label) in _hits(source)


@pytest.mark.parametrize("text", [
    "Réf : mg/L", "n° 1234", "Dose n° 12345 mg", "n° 12345mg",
    "Référence : 12345,6", "Réf. 12345 µmol/L", "| Réf | 12345 UI/L |",
    "n° 12345/67", "Numéro 12345 %", "| CRP mg/L | 12,8 |", "| Réf | 12345 | UI/L |",
])
def test_reference_rule_does_not_mask_clinical_values(text):
    assert anonymize(text) == text


@pytest.mark.parametrize("text", [
    "RPPS : 90512345678", "RPPS : 1000196686000",
    "ADELI : 2919133010", "FINESS : 12345678",
])
def test_wrong_professional_id_shape_not_given_professional_label(text):
    assert not any(label == "ID_PRO" for _, label in _hits(text))


@pytest.mark.parametrize(("phone", "extension"), [
    ("01.02.03.04.05", "(poste 1234)"), ("+33 1 02 03 04 05", "poste 1234"),
    ("+41 22 555 01 23", "p. 1234"),
])
def test_extension_is_masked_only_after_phone(phone, extension):
    assert (phone, "TEL") in _hits(f"{phone} {extension}")
    assert ("1234", "TEL") in _hits(f"{phone} {extension}")
    assert not any(label == "TEL" for _, label in _hits(f"Voir {extension}"))


def test_admin_context_handles_particles_and_ocr_contact_formats():
    from medanonymize import anonymize_text

    src = ("Validé par Anaïs de La Rivière.\nTéléphone : +33 (0)6 12 34 56 78.\n"
           "Courriel : anais.service @ example.org.\nIBAN FRO5 0819 6727 3177 8486 4887 663.")
    out = anonymize_text(src, require_model=False)
    assert "<NOM_1>" in out and "Rivière" not in out
    assert "<TELEPHONE>" in out and "12 34" not in out
    assert "<EMAIL>" in out and "example.org" not in out
    assert "<IBAN>" in out and "4887" not in out


@pytest.mark.parametrize("terme", TERMES_CLINIQUES)
def test_terme_clinique_preserve(terme):
    texte = f"Le bilan retrouve une {terme} évolutive sans complication."
    assert terme in anonymize(texte), f"« {terme} » a été masqué à tort"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_termes_a_conserver(case):
    report = evaluate_case(case)
    assert not report.destroyed, (
        f"{case.name} : contenu clinique détruit {report.destroyed}\n"
        f"--- sortie ---\n{report.output}"
    )


def test_hopital_ne_mange_pas_la_ligne_suivante():
    texte = (
        "CENTRE HOSPITALIER UNIVERSITAIRE DE SABLELUNE\n"
        "Le patient présente une insuffisance cardiaque stade III.\n"
    )
    sortie = anonymize(texte)
    assert "insuffisance cardiaque stade III" in sortie
    assert "SABLELUNE" not in sortie


def test_ne_le_non_happe_par_le_nom():
    """« Patient: Marie Dupont / Né(e) le: » donnait « <NOM>(e) le: »."""
    sortie = anonymize("Patient: Marie Dupont\nNé(e) le: 03/03/1970\n")
    assert "Né(e) le" in sortie
    assert "Dupont" not in sortie


def test_titres_de_sections_non_masques():
    texte = "COMPTE RENDU D'HOSPITALISATION\nEXAMEN CLINIQUE\nSERVICE DE CARDIOLOGIE\n"
    sortie = anonymize(texte)
    for titre in ("COMPTE RENDU", "EXAMEN CLINIQUE", "CARDIOLOGIE"):
        assert titre in sortie


def test_valeurs_biologiques_preservees():
    texte = (
        "Hémoglobine 12.4 g/dL, plaquettes 245 G/L, créatinine 78 µmol/L.\n"
        "TA 130/80 mmHg, FC 72 bpm, SpO2 98%.\n"
    )
    sortie = anonymize(texte)
    for valeur in ("12.4 g/dL", "245 G/L", "78 µmol/L", "72 bpm", "98%"):
        assert valeur in sortie, f"valeur biologique « {valeur} » altérée"


def test_posologies_preservees():
    texte = "Tétrabénazine 25 mg matin et soir, soit 50 mg/j. Lévodopa 100/25 mg x3.\n"
    sortie = anonymize(texte)
    assert "25 mg" in sortie
    assert "50 mg/j" in sortie


def test_aucun_chevauchement_dans_la_sortie():
    from medanonymize.spans import merge_spans

    for case in CASES:
        merged = merge_spans(find_phi(case.text))
        for previous, current in zip(merged, merged[1:]):
            assert previous.end <= current.start, f"{case.name} : empans chevauchants"
