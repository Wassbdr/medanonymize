from io import BytesIO

import pymupdf
import pytest
from PIL import Image

from medanonymize.extraction import _clean_scan_pages, _page_texts, rejoindre_lignes
from medanonymize.ocr import OCRWord, _layout, _tsv_words, prefers_legacy_ocr
from medanonymize.phi_rules import find_ocr_phi, find_phi
from medanonymize.pipeline import anonymize_text


def _word(text, x, y, line, width=35):
    return OCRWord(text, x, y, width, 15, 90, (line, 1, 1))


def test_separate_columns_and_rebuild_aligned_table():
    words = [
        _word("Courrier", 30, 30, 1),
        _word("médical", 70, 30, 1),
        _word("Fictif", 30, 56, 2),
        _word("Bureau", 68, 56, 2),
        _word("Accueil", 30, 77, 3),
        _word("Bonjour", 250, 30, 4),
        _word("Madame", 290, 30, 4),
        _word("Nom", 250, 64, 5),
        _word("Borel", 420, 65, 6),
        _word("Prénom", 250, 87, 7),
        _word("Louise", 421, 88, 8),
    ]
    assert _layout(words, 600) == (
        "Courrier médical\nFictif Bureau\nAccueil\n\nBonjour Madame\n\n"
        "|Nom|Borel|\n|Prénom|Louise|"
    )


def test_empty_layout_and_invalid_tsv_rows():
    assert _layout([], 600) == ""
    tsv = "level\tleft\ttop\twidth\theight\tconf\tblock_num\tpar_num\tline_num\ttext\n"
    assert _tsv_words(tsv + "5\tbroken\t5\t20\t10\t90\t1\t1\t1\tInvalid\n") == []
    assert _tsv_words(tsv + '5\t4\t5\t20\t10\t90\t1\t1\t1\t"Bonjour"\n')[0].text == '"Bonjour"'


@pytest.mark.parametrize(("mode", "dpi", "fraction", "fallback"), [
    ("1", 110, 1, True),
    ("1", 150, 1, False),
    ("L", 110, 1, False),
    ("1", 110, 0.25, False),
])
def test_legacy_ocr_only_for_low_resolution_page_filling_bilevel_image(mode, dpi, fraction, fallback):
    side = int(dpi * fraction)
    image = Image.frombytes("L", (side, side), bytes(i % 256 for i in range(side ** 2))).convert(mode)
    encoded = BytesIO()
    image.save(encoded, format="PNG")
    with pymupdf.open() as doc:
        page = doc.new_page(width=72, height=72)
        assert not prefers_legacy_ocr(page)
        page.insert_image(pymupdf.Rect(0, 0, 72 * fraction, 72 * fraction), stream=encoded.getvalue())
        assert prefers_legacy_ocr(page) is fallback


@pytest.mark.parametrize("legacy_text", ["Texte de la page basse résolution. " * 4, ""])
def test_page_texts_routes_low_resolution_page_and_recovers_empty_legacy_ocr(monkeypatch, legacy_text):
    legacy_pages, word_box_pages = [], []

    def markdown(doc, *, pages, **kwargs):
        legacy_pages.extend(pages)
        return [{"text": legacy_text}]

    def word_boxes(page):
        word_box_pages.append(page.number)
        return "Texte de la page reconnue par les boîtes de mots. " * 4

    monkeypatch.setattr("pymupdf4llm.to_markdown", markdown)
    monkeypatch.setattr("medanonymize.extraction.prefers_legacy_ocr", lambda page: page.number == 0)
    monkeypatch.setattr("medanonymize.extraction.ocr_scan_page", word_boxes)
    with pymupdf.open() as doc:
        doc.new_page()
        doc.new_page()
        texts, used_ocr, scan_pages = _page_texts(doc, "fictif.pdf")
    assert used_ocr and scan_pages == {0, 1}
    assert legacy_pages == [0]
    assert word_box_pages == ([1] if legacy_text else [1, 0])
    assert texts[0] == (legacy_text or texts[1])


def test_scan_banner_is_not_deduplicated_and_noise_is_marked():
    markdown, removed, count = _clean_scan_pages(
        ["Cabinet du Sureau.\nkrt", "Cabinet du Sureau.\n|Nom|Borel|"], {0, 1},
    )
    assert markdown == "Cabinet du Sureau.\n<ILLISIBLE>\n\nCabinet du Sureau.\n|Nom|Borel|"
    assert removed == ["krt"]
    assert count == 1


def test_split_clinical_phrase_is_not_classified_as_noise():
    markdown, removed, count = _clean_scan_pages(
        ["Antécédent de maladie\nde Crohn. Poursuite : coloscopie de contrôle ;"], {0},
    )
    assert markdown == "Antécédent de maladie de Crohn. Poursuite : coloscopie de contrôle ;"
    assert removed == []
    assert count == 0


def test_reflow_keeps_table_rows_and_marker_on_their_own_lines():
    assert rejoindre_lignes(
        "Motif de\nconsultation\n|Nom|Borel|\n|Prénom|Louise|\n"
        "<ILLISIBLE>\nConclusion",
        preserve_scan_structure=True,
    ) == "Motif de consultation\n|Nom|Borel|\n|Prénom|Louise|\n<ILLISIBLE>\nConclusion"


@pytest.mark.parametrize(("text", "value", "label"), [
    ("Née le 14/07/2O24.", "14/07/2O24", "DATE_NAISSANCE"),
    ("RDV le 1470772024.", "1470772024", "DATE"),
    ("Téléphone : O6 41 33 78 32.", "O6 41 33 78 32", "TEL"),
    ("RPPS : 1O123456789", "1O123456789", "ID_PRO"),
    ("IPP : 123/45678", "123/45678", "IPP"),
])
def test_ocr_guard_preserves_original_offsets(text, value, label):
    assert any(text[span.start:span.end] == value and span.label == label for span in find_ocr_phi(text))


@pytest.mark.parametrize("text", ["", "|Glycémie|1O,3|mmol|", "CRP : 125.O mg/L.", "TA : 12O/8O mmHg."])
def test_ocr_guard_preserves_clinical_values(text):
    assert find_ocr_phi(text) == []


def test_ocr_guard_is_opt_in_for_plain_text():
    text = "Téléphone : O6 41 33 78 32."
    assert anonymize_text(text, require_model=False) == text
    assert anonymize_text(text, require_model=False, ocr=True) == "Téléphone : <TELEPHONE>."


@pytest.mark.parametrize("address", [
    "nom .x@host.example",
    "nom@ host .example",
    "nom . x @ host . example",
])
def test_ocr_mail_keeps_original_offsets_and_sentence_boundary(address):
    text = f"{address}. Suite clinique."
    spans = find_ocr_phi(text)
    assert [(text[span.start:span.end], span.label) for span in spans] == [(address, "MAIL")]
    assert not any(span.label == "MAIL" and text[span.start:span.end] == address
                   for span in find_phi(text))


@pytest.mark.parametrize("text", ["", "Contact @ accueil.", "nom@\nhost.example", "nom@host.example. Suite clinique."])
def test_ocr_mail_leaves_incomplete_or_already_clean_addresses_to_regular_rules(text):
    assert not any(span.label == "MAIL" for span in find_ocr_phi(text))
