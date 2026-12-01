"""Générateur de CR fictifs et benchmark PDF (mode règles)."""

from __future__ import annotations

import sys
from pathlib import Path

from medanonymize.synthetic import generate_reports, write_scanned_pdf, write_text_pdf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def test_annotations_exactes():
    for report in generate_reports(10, seed=7):
        for item in report.entities + report.keep:
            assert report.text[item["start"] : item["end"]] == item["text"]


def test_generation_deterministe():
    a = [r.text for r in generate_reports(5, seed=3)]
    b = [r.text for r in generate_reports(5, seed=3)]
    assert a == b
    assert a != [r.text for r in generate_reports(5, seed=4)]


def test_scan_sans_couche_texte(tmp_path):
    import pymupdf

    report = generate_reports(1)[0]
    text_pdf = write_text_pdf(report, tmp_path / "cr.pdf")
    scan = write_scanned_pdf(text_pdf, tmp_path / "scan.pdf")
    with pymupdf.open(str(scan)) as doc:
        assert doc[0].get_text().strip() == ""


def test_benchmark_regles_sans_sur_masquage(tmp_path):
    import benchmark

    report = generate_reports(1)[0]
    pdf = write_text_pdf(report, tmp_path / "cr.pdf")
    doc = benchmark.evaluate_document(report, pdf, None, "rules")
    assert doc["over_masked"] == []
    totals = benchmark.aggregate([doc])
    assert totals["recall"] > 0.8 and totals["precision"] > 0.8


def test_comparison_alignment_handles_reordered_columns_and_keeps_repeats_distinct():
    from medanonymize.synthetic import Report
    from scripts.comparison import align

    text = "Patient: Alice Dupont\nCorrespondant: Paul Exemple\nAvis: Alice Dupont"
    entities = [{"text": name, "label": "NOM", "start": start, "end": start + len(name)}
                for name, start in (("Alice Dupont", 9), ("Paul Exemple", 35), ("Alice Dupont", 54))]
    report = Report("test", "", text, entities)
    body = "Patient: Alice Dupont\nAvis: Alice Dupont\nCorrespondant: Paul Exemple"
    gold, _ = align(report, body)
    assert [body[a:b] for _, a, b in gold] == ["Alice Dupont", "Paul Exemple", "Alice Dupont"]
    assert len({a for _, a, _ in gold}) == 3


def test_comparison_alignment_finds_iban_with_ocr_check_digit_errors():
    from medanonymize.synthetic import Report
    from scripts.comparison import align

    iban = "FR05 0819 6727 3177 8486 4887 663"
    report = Report("test", "", f"Virement : {iban}\nSignature\nBiologie", [
        {"text": iban, "label": "IBAN", "start": 11, "end": 11 + len(iban)},
    ], [{"text": "Biologie", "start": 22 + len(iban), "end": 30 + len(iban)}])
    scanned = "FROS5 0819 6727 3177 8486 4887 663"
    text = f"Signature\nVirement : {scanned}."
    gold, terms = align(report, text)
    _, start, end = gold[0]
    assert start is not None and end is not None
    assert text[start:end] == scanned
    assert terms[0][1:] == (None, None)


def test_extended_layout_annotations(tmp_path):
    for layout in ("main", "heldout"):
        for report in generate_reports(2, seed=99, layout=layout):
            assert all(report.text[e["start"]:e["end"]] == e["text"]
                       for e in report.entities + report.keep)
            assert write_text_pdf(report, tmp_path / "sample.pdf").is_file()
