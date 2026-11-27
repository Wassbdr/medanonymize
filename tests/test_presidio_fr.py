import re

from benchmarks.presidio_fr import french_spans, valid_nir


def test_independent_french_recognizer_formats():
    text = (
        "|IPP|1234567890|Séjour|D-123456| RPPS 10123456789 ADELI 29 1 12345 6 FINESS 290123456.\n"
        "Mme L. Morel vit à Saint-Jean-de-Luz. 75001 Paris, le lundi 3 mars 2025.\n"
        "Du 18 au 19 août; 14.05; +33 (0)1 23 45 67 89 (poste 2854);\n"
        "lucie.morel[at]courriel.example; www.exemple.fr; AB-123-CD; Réf PJN7873667."
    )
    matches = {(label, text[start:end]) for label, start, end in french_spans(text)}
    assert {
        ("FR_IPP", "1234567890"), ("FR_NDA", "D-123456"), ("FR_RPPS", "10123456789"),
        ("FR_ADELI", "29 1 12345 6"), ("FR_FINESS", "290123456"), ("FR_CIVILITY", "Mme"),
        ("FR_PERSON", "L. Morel"), ("LOCATION", "Saint-Jean-de-Luz"), ("FR_POSTCODE", "75001"),
        ("LOCATION", "Paris"), ("FR_DATE_TEXT", "lundi 3 mars 2025"),
        ("FR_DATE_TEXT", "Du 18 au 19 août"), ("FR_DATE_NUM", "14.05"),
        ("FR_PHONE", "+33 (0)1 23 45 67 89 (poste 2854)"),
        ("FR_EMAIL", "lucie.morel[at]courriel.example"), ("FR_URL", "www.exemple.fr"),
        ("FR_PLATE", "AB-123-CD"), ("FR_ID", "PJN7873667"),
    } <= matches


def test_nir_key_and_false_positives():
    prefix = "285112A076042"
    key = 97 - int(prefix.replace("2A", "19")) % 97
    nir = f"{prefix} {key:02d}"
    assert valid_nir(nir)
    assert french_spans(nir) == [("FR_NIR", 0, len(nir))]
    assert not valid_nir(re.sub(r"\d\d$", "00", nir))
    assert not french_spans("EVA 7/10; 120/80 mmHg; J+5; Lyonnais; référence courte 154.")
    assert not french_spans("")
