from io import BytesIO

import pymupdf
import pytest
from PIL import Image

from medanonymize.extraction import _clean_scan_pages, _page_texts, rejoindre_lignes
from medanonymize.ocr import (
    OCRWord,
    _layout,
    _scan_image,
    _tsv_words,
    estimate_skew,
    prepare_scan,
)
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


def _ruled_page(mode="L", angle=0.0):
    image = Image.new("L", (440, 600), 255)
    for y in range(60, 540, 24):
        image.paste(0, (40, y, 400, y + 8))
    if angle:
        image = image.rotate(angle, Image.Resampling.BICUBIC, fillcolor=255)
    return image.convert(mode)


@pytest.mark.parametrize("angle", [-1.6, -0.4, 0.0, 1.0, 2.5])
def test_estimate_skew_returns_the_correcting_angle(angle):
    assert estimate_skew(_ruled_page(angle=angle)) == pytest.approx(-angle, abs=0.11)


def test_prepare_scan_straightens_and_upscales_a_fax_page():
    fax = _ruled_page("1", angle=1.0).convert("L")
    prepared = prepare_scan(fax, 110, True, 300)
    assert prepared.size == (round(440 * 3), round(600 * 3))
    assert abs(estimate_skew(prepared)) < 0.15
    assert len(prepared.getcolors()) > 2


def test_prepare_scan_leaves_a_straight_page_at_target_resolution_untouched():
    page = _ruled_page()
    assert prepare_scan(page, 300, False, 300) is page


@pytest.mark.parametrize(("mode", "fraction", "direct"), [("1", 1, True), ("L", 1, True), ("1", 0.25, False)])
def test_scan_image_reuses_a_page_filling_image_at_its_own_resolution(mode, fraction, direct):
    side = int(110 * fraction)
    encoded = BytesIO()
    Image.frombytes("L", (side, side), bytes(i % 256 for i in range(side ** 2))).convert(mode).save(
        encoded, format="PNG")
    with pymupdf.open() as doc:
        page = doc.new_page(width=72, height=72)
        page.insert_image(pymupdf.Rect(0, 0, 72 * fraction, 72 * fraction), stream=encoded.getvalue())
        image, dpi, bilevel = _scan_image(page, 300)
    if direct:
        assert (image.size, round(dpi), bilevel) == ((110, 110), 110, mode == "1")
    else:
        assert (image.size, dpi, bilevel) == ((300, 300), 300, False)


def test_page_texts_reads_every_scan_page_from_word_boxes(monkeypatch):
    monkeypatch.setattr("medanonymize.extraction.ocr_scan_page",
                        lambda page: f"Texte de la page {page.number} reconnue par les boîtes de mots. " * 4)
    with pymupdf.open() as doc:
        doc.new_page()
        doc.new_page()
        texts, used_ocr, scan_pages = _page_texts(doc, "fictif.pdf")
    assert used_ocr and scan_pages == {0, 1}
    assert "page 0" in texts[0] and "page 1" in texts[1]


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


def test_tesseract_runs_single_threaded_unless_configured(monkeypatch):
    from medanonymize import ocr

    monkeypatch.delenv("OMP_THREAD_LIMIT", raising=False)
    assert ocr._tesseract_env()["OMP_THREAD_LIMIT"] == "1"
    monkeypatch.setenv("OMP_THREAD_LIMIT", "3")
    assert ocr._tesseract_env()["OMP_THREAD_LIMIT"] == "3"
