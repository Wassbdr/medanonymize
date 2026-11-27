from collections import Counter
from pathlib import Path

import pymupdf
import pytest

from benchmarks.hard import generate, render_pdf, scan
from benchmarks.hard.render import LAYOUTS, PROFILES
from benchmarks.hard.score import (
    OUTPUT,
    REPORTS_PER_SPLIT,
    SPLITS,
    _new_group,
    score_document,
    score_person_tags,
)
from medanonymize.spans import PhiSpan
from scripts.comparison import align


def _check_offsets(report):
    for spans in (report.entities, report.keep):
        prev = 0
        for span in spans:
            assert prev <= span["start"] < span["end"] <= len(report.text)
            assert report.text[span["start"]:span["end"]] == span["text"]
            prev = span["end"]
    assert report.blocks[0]["start"] == 0
    assert report.blocks[-1]["end"] == len(report.text)
    for left, right in zip(report.blocks, report.blocks[1:]):
        assert left["end"] == right["start"]


def test_gold_corpus_shape_offsets_and_nir():
    reports = generate()
    assert len(reports) == 24
    identifiers = [span for report in reports for span in report.entities]
    keep = [span for report in reports for span in report.keep]
    assert (len(identifiers), len(keep)) == (1584, 492)
    assert len({span["cat"] for span in identifiers}) == 29
    assert len({span["cat"] for span in keep}) == 9
    for report in reports:
        _check_offsets(report)
    nirs = [span["text"].replace(" ", "") for span in identifiers if span["label"] == "SECU"]
    assert len(nirs) == len(reports)
    assert all(97 - int(nir[:-2]) % 97 == int(nir[-2:]) for nir in nirs)
    assert all(span["text"].endswith(".example") for span in identifiers if span["label"] == "MAIL")


def test_heldout_gold_is_frozen():
    expected = (OUTPUT / "heldout.sha256").read_text(encoding="utf-8").splitlines()
    reports = generate(REPORTS_PER_SPLIT, SPLITS["heldout"])
    assert [f"{report.gold_sha256()}  {report.doc_id}" for report in reports] == expected
    assert generate(1, SPLITS["dev"])[0].gold_sha256() != reports[0].gold_sha256()


@pytest.mark.parametrize("layout", LAYOUTS)
def test_render_layout(tmp_path: Path, layout: str):
    report = generate(1)[0]
    path = tmp_path / "text.pdf"
    rendered = render_pdf(report, layout, path)
    assert len(rendered.entities) == len(report.entities) + (10 if layout == "paged" else 0)
    assert len(rendered.keep) == len(report.keep)
    _check_offsets(rendered)
    with pymupdf.open(path) as doc:
        assert len(doc) == (2 if layout == "paged" else 1)
        assert all(page.get_text().strip() for page in doc)
        assert sum(page.get_text().count(report.meta["ipp"]) for page in doc) == (
            3 if layout == "paged" else 1
        )


@pytest.mark.parametrize("profile", PROFILES)
def test_scan_is_image_only(tmp_path: Path, profile: str):
    pytest.importorskip("PIL")
    pytest.importorskip("numpy")
    pdf = tmp_path / "text.pdf"
    render_pdf(generate(1)[0], "letter", pdf)
    path = tmp_path / "scan.pdf"
    assert scan(pdf, path, profile, 7001) == path
    with pymupdf.open(path) as doc:
        assert len(doc) == 1
        assert doc[0].get_text() == ""
        assert len(doc[0].get_images()) == 1


def test_empty_and_invalid_inputs(tmp_path: Path):
    assert generate(0) == []
    with pytest.raises(ValueError, match="non-negative"):
        generate(-1)
    report = generate(1)[0]
    with pytest.raises(ValueError, match="layout"):
        render_pdf(report, "invalid", tmp_path / "text.pdf")
    with pytest.raises(ValueError, match="profile"):
        scan(tmp_path / "text.pdf", tmp_path / "scan.pdf", "invalid", 7001)


def test_scoring_breakdowns_and_document_coverage():
    report = generate(1)[0]
    group = _new_group()
    gold, keep = align(report, report.text)
    score_document(group, report.text, gold, keep, [(0, len(report.text))], report.doc_id)
    assert group["caught"].total() == len(report.entities)
    assert group["fully_redacted"] == 1
    assert group["by_zone"]["handnote"]["caught"] == 4
    assert group["by_keep_category"]["rule_trap"]["touched"] == 7

    gold, keep = align(report, "")
    score_document(group, "", gold, keep, [], report.doc_id)
    assert group["docs"] == 2
    assert group["fully_redacted"] == 1
    assert group["by_category"]["tel_short"]["unaligned"] == 1
    assert group["by_keep_category"]["rule_trap"]["unaligned"] == 7


def test_person_metric_uses_tag_indices_and_counts_unaligned_people_in_denominator():
    text = "Faucon Lucie Morel"
    gold = [({"start": start}, start, end) for start, end in ((0, 6), (7, 12), (13, 18))]
    gold.append(({"start": 19}, None, None))
    people = {0: "a", 7: "a", 13: "b", 19: "c"}
    spans = [PhiSpan(0, 6, "NOM"), PhiSpan(7, 12, "PRENOM"), PhiSpan(13, 18, "NOM")]
    result = Counter()
    score_person_tags(result, text, gold, people, spans, {0: "<NOM_1>", 7: "<PRENOM_1>", 13: "<NOM_2>"})
    assert result == {
        "persons": 3, "plain_distinguished": 1, "numbered_distinguished": 2, "repeated": 1, "consistent": 1,
    }
    result.clear()
    score_person_tags(result, "", [], {}, [], {})
    assert result.total() == 0
