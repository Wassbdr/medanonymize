"""
L'extraction ne doit pas perdre de texte clinique, et tout retrait doit être signalé.

Tout le texte ci-dessous est fictif. Tesseract n'est pas requis : les pages scannées
sont simulées en remplaçant la reconnaissance par un texte connu.
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from medanonymize.extraction import _clean_scan_pages, _strip_noise, extract

SHORT_LINES = [
    "Pas de RCH",
    "Pas de TVP",
    "HTA",
    "DNID",
    "FC : 72",
    "TA : 12/8",
    "ECG : RS",
    "TC : RAS",
    "Pas de CI",
    "Dr B. Ly",
    "Mode de vie :",
    "Motif de consultation :",
]
BEFORE = "La personne examinée décrit une gêne ancienne, stable depuis plusieurs semaines."
AFTER = "Aucune aggravation notée lors de la visite, la surveillance continue à domicile."


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[#*_`|]", " ", text)).strip()


def _around(line: str) -> str:
    return f"{BEFORE}\n\n{line}\n\n{AFTER}"


def _assert_in_body_or_reported(result, line: str) -> None:
    assert _flat(line) in _flat(result.body) or _flat(line) in _flat(
        "\n".join(result.removed_for(body_only=True))
    ), f"« {line} » a disparu du corps sans être signalé"


# -- A. Lignes courtes ---------------------------------------------------------


@pytest.mark.parametrize("line", SHORT_LINES)
def test_native_short_line_alone_is_kept(line):
    cleaned, removed = _strip_noise([line])
    assert cleaned == line
    assert removed == []


@pytest.mark.parametrize("line", SHORT_LINES)
def test_native_short_line_among_text_is_kept(pdf_factory, line):
    result = extract(pdf_factory(_around(line)))
    assert _flat(line) in _flat(result.markdown)  # --full
    _assert_in_body_or_reported(result, line)  # sans --full


@pytest.mark.parametrize("line", SHORT_LINES)
def test_scan_short_line_alone_is_kept(line):
    cleaned, removed, illegible = _clean_scan_pages([line], {0})
    assert cleaned == line
    assert removed == [] and illegible == 0


@pytest.mark.parametrize("line", SHORT_LINES)
def test_scan_short_line_among_text_is_kept(monkeypatch, scanned_pdf, line):
    monkeypatch.setattr("medanonymize.extraction.ocr_scan_page", lambda page: _around(line))
    result = extract(scanned_pdf)
    assert _flat(line) in _flat(result.markdown)
    assert result.illegible_lines == 0
    _assert_in_body_or_reported(result, line)


def test_scan_noise_is_still_marked():
    cleaned, removed, illegible = _clean_scan_pages([f"{BEFORE}\n\nkrt Ï qz\n\n{AFTER}"], {0})
    assert "<ILLISIBLE>" in cleaned and "krt" not in cleaned
    assert removed == ["krt Ï qz"] and illegible == 1


# -- B. Lignes répétées --------------------------------------------------------

REPEATED = "Pas de fièvre depuis hier soir"
FILLER = [f"Observation numéro {i} : état général conservé ce jour." for i in "abcdefghijklmnop"]


@pytest.mark.parametrize("pages", [2, 3])
@pytest.mark.parametrize("long", [False, True])
@pytest.mark.parametrize("position", ["top", "bottom"])
def test_repeated_clinical_line_is_kept_on_every_page(pdf_factory, pages, long, position):
    content = []
    for number in range(pages):
        own = [f"Journée {'ABC'[number]} : {line}" for line in (FILLER if long else FILLER[:2])]
        content.append("\n".join([REPEATED, *own] if position == "top" else [*own, REPEATED]))
    result = extract(pdf_factory(content))
    assert _flat(result.markdown).count(REPEATED) == pages


@pytest.mark.parametrize(("first", "second", "answer"), [
    (f"Allergies : Néant\n{BEFORE}", f"Antécédents : Néant\n{AFTER}", "Néant"),
    (f"Allergies :\nAucune connue.\n{BEFORE}", f"Antécédents :\nAucune connue.\n{AFTER}", "Aucune connue."),
])
def test_same_answer_under_two_headings_is_kept(pdf_factory, first, second, answer):
    result = extract(pdf_factory([first, second]))
    assert _flat(result.markdown).count(answer) == 2


def test_lines_differing_only_by_values_are_both_kept(pdf_factory):
    pages = [f"TA : 12/8 et FC : 72 au lever ce matin\n{BEFORE}",
             f"TA : 16/10 et FC : 110 au lever ce matin\n{AFTER}"]
    result = extract(pdf_factory(pages))
    assert "TA : 12/8 et FC : 72" in _flat(result.markdown)
    assert "TA : 16/10 et FC : 110" in _flat(result.markdown)


def test_common_start_of_two_lines_keeps_the_negation(pdf_factory):
    pages = [f"Examen du soir au lit : pas de fièvre.\n{BEFORE}",
             f"Examen du soir au lit : pas de toux.\n{AFTER}"]
    result = extract(pdf_factory(pages))
    assert "Examen du soir au lit : pas de toux." in _flat(result.markdown)


def test_banner_and_identical_clinical_line(pdf_factory):
    banner = "DUPONT Marie - né(e) le 12/03/1958 - IPP 8004512377"
    pages = [f"{banner}\n{REPEATED}\n{BEFORE}", f"{banner}\n{REPEATED}\n{AFTER}"]
    result = extract(pdf_factory(pages))
    assert result.markdown.count("8004512377") == 1
    assert _flat(result.markdown).count(REPEATED) == 2


# -- Autres retraits sur page native -------------------------------------------


@pytest.mark.parametrize("line", [
    "2/6",
    "12/8",
    "10/10",
    "Souffle systolique coté",
    "Voir page 2 du carnet de suivi.",
    "Consignes : ne pas jeter les patchs usagés avec les ordures.",
    "Conformément à la loi, la personne informée refuse la transfusion.",
    "Échappe : 2 battements, RGPD sans objet.",
])
def test_clinical_line_is_not_taken_for_page_furniture(pdf_factory, line):
    result = extract(pdf_factory(_around(line)))
    assert _flat(line) in _flat(result.markdown)


@pytest.mark.parametrize("line", [
    "Page 1/1", "1 / 1", "- 1 -", "Document strictement confidentiel",
    "Ne pas jeter sur la voie publique.", "SIRET 123 456 789 00012 - code APE 8610Z",
])
def test_page_furniture_is_still_removed_and_reported(pdf_factory, line):
    result = extract(pdf_factory(f"{BEFORE}\n\n{AFTER}\n\n{line}"))
    assert line not in result.markdown
    assert line in result.removed_lines


@pytest.mark.parametrize("ending", ["Tolérance : très bien", "La personne va très", "Elle dort bien"])
def test_last_word_of_the_body_is_kept(pdf_factory, ending):
    result = extract(pdf_factory(f"{BEFORE}\n\n{ending}"))
    assert _flat(result.body).endswith(ending)


def test_native_page_is_not_replaced_by_a_new_reading(monkeypatch, pdf_factory):
    """La relecture géométrique ne doit pas remplacer le texte exact d'une page native."""
    monkeypatch.setattr("medanonymize.extraction._texte_hors_colonne_entete",
                        lambda page: "Cher Confrère,\nTexte relu et tronqué.")
    result = extract(pdf_factory(f"{BEFORE}\n\nCher Confrère,\n\n{AFTER}"))
    assert _flat(BEFORE) in _flat(result.markdown)
    assert _flat(AFTER) in _flat(result.markdown)


# -- Règle générale ------------------------------------------------------------

ONE_PAGE = "\n".join([
    "CENTRE HOSPITALIER DE SABLELUNE",
    "COMPTE RENDU DE CONSULTATION",
    "Patient : DUPONT Marie",
    "Motif de consultation :",
    "Essoufflement à la marche.",
    "Antécédents :",
    "HTA",
    "DNID",
    "Allergies :",
    "Pas de RCH",
    "Mode de vie :",
    "Vit seule, marche avec une canne.",
    "Examen clinique :",
    "FC : 72",
    "TA : 12/8",
    "ECG : RS",
    "Souffle systolique",
    "2/6",
    "TC : RAS",
    "Pas de TVP",
    "Pas de CI",
    "Dr B. Ly revoit la personne demain.",
    "Tolérance : très bien",
    "Confraternellement,",
    "Dr Bernard LEROY",
    "Document strictement confidentiel",
    "Page 1/1",
])


@pytest.mark.parametrize("body_only", [False, True])
def test_every_source_line_is_in_the_output_or_reported(pdf_factory, body_only):
    result = extract(pdf_factory(ONE_PAGE))
    output = result.body if body_only else result.markdown
    removed = result.removed_for(body_only) if body_only else result.removed_lines
    seen = _flat(output) + " " + _flat(" ".join(removed))
    missing = [line for line in ONE_PAGE.splitlines() if _flat(line) not in seen]
    assert missing == []


# -- C. Prévenir ---------------------------------------------------------------

WARNED = f"{BEFORE}\n\n{AFTER}\n\nDocument strictement confidentiel\n\nPage 1/1"


#: Un titre puis un nom : les deux sortent du corps, et le nom ne doit pas fuiter.
HEADER = "COMPTE RENDU DE CONSULTATION\n\nPatient : ZORGLUB Ursule"


def test_cli_warns_on_stderr_without_the_text(pdf_factory, tmp_path):
    pdf = pdf_factory(f"{HEADER}\n\n{WARNED}")
    removed = extract(pdf).removed_for(body_only=True)
    assert any("ZORGLUB" in line for line in removed)
    report = tmp_path / "report.json"
    output = tmp_path / "out.txt"
    run = subprocess.run(
        [sys.executable, "-m", "medanonymize.cli", str(pdf), "--mode", "rules", "--quiet",
         "-o", str(output), "--report", str(report)],
        capture_output=True, text=True, encoding="utf-8", check=True,
        cwd=Path(__file__).parents[1],
    )
    assert f"{len(removed)} ligne(s) retirée(s)" in run.stderr
    assert "PDF" in run.stderr
    for text in (run.stderr, run.stdout, report.read_text(encoding="utf-8"),
                 output.read_text(encoding="utf-8")):
        assert "ZORGLUB" not in text and "confidentiel" not in text
    document = json.loads(report.read_text(encoding="utf-8"))["files"][0]
    assert document["removed_lines"] == len(removed)
    assert document["illegible_lines"] == 0


def test_cli_counts_unreadable_passages(monkeypatch, scanned_pdf, caplog):
    from medanonymize.cli import main

    monkeypatch.setattr("medanonymize.extraction.ocr_scan_page",
                        lambda page: f"{BEFORE}\n\nkrt Ï qz\n\n{AFTER}")
    with caplog.at_level(logging.WARNING):
        assert main([str(scanned_pdf), "--mode", "rules", "--full"]) == 0
    assert "1 passage(s) illisible(s)" in caplog.text
    assert "krt" not in caplog.text


@pytest.fixture
def client(monkeypatch):
    import medanonymize.server as server

    monkeypatch.setenv("MEDANONYMIZE_MODE", "rules")
    with TestClient(server.app, base_url="http://127.0.0.1:8050") as test_client:
        yield test_client


def _post(client, path, **data):
    with open(path, "rb") as handle:
        return client.post("/api/anonymize", data=data,
                           files={"file": (path.name, handle, "application/pdf")})


def test_api_returns_removed_text_only_on_request(client, pdf_factory, caplog):
    pdf = pdf_factory(f"{HEADER}\n\n{WARNED}")
    with caplog.at_level(logging.DEBUG):
        default = _post(client, pdf).json()
        asked = _post(client, pdf, show_removed="true").json()
    assert default["removed_lines"] >= 3 and default["illegible_lines"] == 0
    assert "removed_text" not in default
    assert "ZORGLUB" not in json.dumps(default)
    assert any("ZORGLUB" in line for line in asked["removed_text"])
    assert len(asked["removed_text"]) == asked["removed_lines"]
    assert "ZORGLUB" not in asked["anonymized_markdown"]
    assert "ZORGLUB" not in caplog.text


def test_api_never_sends_removed_text_to_a_remote_caller(client, monkeypatch, pdf_factory):
    monkeypatch.setattr("medanonymize.server._is_local", lambda request: False)
    payload = _post(client, pdf_factory(f"{HEADER}\n\n{WARNED}"),
                    show_removed="true").json()
    assert "removed_text" not in payload


def test_interface_label_does_not_blame_the_header():
    script = (Path(__file__).parents[1] / "medanonymize" / "static" / "editor.js").read_text("utf-8")
    assert "ligne(s) d'en-tête retirée(s)" not in script
    assert "show_removed" in script and "removed_text" in script
