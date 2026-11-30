import re

import pytest
from presidio_fr_recognizers import ENTITIES, french_spans, valid_nir


def found(text):
    return {(label, text[start:end]) for label, start, end in french_spans(text)}


@pytest.mark.parametrize(("text", "expected"), [
    ("|IPP|1234567890|", ("FR_IPP", "1234567890")),
    ("Séjour : D-123456", ("FR_NDA", "D-123456")),
    ("RPPS 10123456789", ("FR_RPPS", "10123456789")),
    ("ADELI 29 1 12345 6", ("FR_ADELI", "29 1 12345 6")),
    ("FINESS 290123456.", ("FR_FINESS", "290123456")),
    ("Réf PJN7873667", ("FR_ID", "PJN7873667")),
    ("chambre 214B", ("FR_ROOM", "214B")),
    ("code postal : 29100", ("FR_POSTCODE", "29100")),
    ("+33 (0)1 23 45 67 89 (poste 2854)", ("FR_PHONE", "+33 (0)1 23 45 67 89 (poste 2854)")),
    ("Tél. 01.23.45.67.89", ("FR_PHONE", "01.23.45.67.89")),
    ("standard : 4512", ("FR_SHORT_PHONE", "4512")),
    ("vu le 14.05 en consultation", ("FR_DATE_NUM", "14.05")),
    ("le lundi 3 mars 2025", ("FR_DATE_TEXT", "lundi 3 mars 2025")),
    ("Du 18 au 19 août", ("FR_DATE_TEXT", "Du 18 au 19 août")),
    ("début janvier 2024", ("FR_DATE_TEXT", "début janvier 2024")),
    ("prélevé 2025-03-07", ("FR_DATE_ISO", "2025-03-07")),
    ("lucie.morel[at]courriel.example", ("FR_EMAIL", "lucie.morel[at]courriel.example")),
    ("voir www.exemple.fr.", ("FR_URL", "www.exemple.fr")),
    ("véhicule AB-123-CD", ("FR_PLATE", "AB-123-CD")),
    ("12 bis rue des Lilas, 3e étage", ("FR_ADDRESS", "12 bis rue des Lilas")),
    ("Mme L. Morel", ("FR_CIVILITY", "Mme")),
    ("Mme L. Morel", ("FR_PERSON", "L. Morel")),
    ("Dr Jean-Pierre de La Tour", ("FR_PERSON", "Jean-Pierre de La Tour")),
    ("Nom : DUPONT", ("FR_PERSON", "DUPONT")),
    ("Pr LE GOFF-MARTIN Anne-Sophie", ("FR_PERSON", "LE GOFF-MARTIN Anne-Sophie")),
    ("vit à Saint-Jean-de-Luz depuis 2010", ("LOCATION", "Saint-Jean-de-Luz")),
    ("75001 Paris", ("FR_POSTCODE", "75001")),
    ("75001 Paris", ("LOCATION", "Paris")),
    ("Quimper, le 3 mars 2025", ("LOCATION", "Quimper")),
])
def test_formats(text, expected):
    assert expected in found(text)
    assert expected[0] in ENTITIES


def nir(prefix):
    key = 97 - int(prefix.replace("2A", "19").replace("2B", "18")) % 97
    return f"{prefix} {key:02d}"


@pytest.mark.parametrize("prefix", ["185057512345", "285112A07604", "1 85 05 2B 123 456"])
def test_nir_requires_a_valid_key(prefix):
    compact = re.sub(r"\s", "", prefix).ljust(13, "2")
    value = nir(compact)
    assert valid_nir(value)
    assert found(value) == {("FR_NIR", value)}
    wrong = value[:-2] + f"{(int(value[-2:]) + 1) % 97:02d}"
    assert not valid_nir(wrong)
    assert ("FR_NIR", wrong) not in found(wrong)


@pytest.mark.parametrize("text", [
    "", "EVA 7/10", "TA 120/80 mmHg", "J+5", "Lyonnais", "référence courte 154",
    "score 3/5", "maladie de Parkinson", "Glasgow 15/15",
])
def test_clinical_text_is_left_alone(text):
    assert not french_spans(text)
