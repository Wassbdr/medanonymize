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
