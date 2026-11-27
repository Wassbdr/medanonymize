"""Interface en ligne de commande `medanonymize` (mode règles, sans modèle)."""

from __future__ import annotations

import csv
import logging
import os
import stat

import pytest

from medanonymize import pipeline
from medanonymize.cli import main

CR = (
    "COMPTE RENDU DE CONSULTATION\n"
    "Motif de consultation:\n"
    "Mme DUPONT Marie, IPP 08812345, suivie pour maladie de Huntington.\n"
    "Tel 06 12 34 56 78.\n"
)


def test_mode_regles_ecrit_la_sortie(pdf_factory, tmp_path):
    sortie = tmp_path / "out.txt"
    assert main([str(pdf_factory(CR)), "-o", str(sortie), "--mode", "rules"]) == 0
    texte = sortie.read_text(encoding="utf-8")
    assert "DUPONT" not in texte and "08812345" not in texte
    assert "<NOM_1>" in texte and "Huntington" in texte


def test_ancienne_option_pdf_toujours_acceptee(pdf_factory, tmp_path):
    sortie = tmp_path / "out.txt"
    assert main(["--pdf", str(pdf_factory(CR)), "--output", str(sortie), "--no-model"]) == 0
    assert "<IPP>" in sortie.read_text(encoding="utf-8")


def test_pdf_absent(tmp_path):
    assert main([str(tmp_path / "absent.pdf"), "--mode", "rules"]) == 2


def test_sans_argument_erreur_explicite(capsys):
    with pytest.raises(SystemExit):
        main([])
    assert "medanonymize compte_rendu.pdf" in capsys.readouterr().err


def test_mode_modele_sans_modele_echoue_explicitement(pdf_factory, monkeypatch, tmp_path):
    """Pas de repli silencieux sur les règles : le mode modèle échoue s'il manque."""
    from medanonymize import phi_model
    from medanonymize.errors import ModelUnavailableError

    def indisponible(*args, **kwargs):
        raise ModelUnavailableError("modèle absent")

    monkeypatch.setattr(phi_model, "load_model", indisponible)
    assert main([str(pdf_factory(CR)), "-o", str(tmp_path / "o.txt"), "--mode", "model"]) == 4


def test_auto_sans_edsnlp_ecrit_en_masquant_les_dates(pdf_factory, monkeypatch, tmp_path, caplog):
    monkeypatch.delenv("MEDANONYMIZE_MODE", raising=False)
    monkeypatch.setattr(pipeline, "find_spec", lambda name: None)
    notes = tmp_path / "notes"
    notes.mkdir()
    pdf = pdf_factory(CR + "Mme née le 12/04/1958, revue le 15/03/2024.\n")
    source = pdf.rename(notes / "DUPONT, Marie.pdf")
    out = tmp_path / "protected" / "review"
    with caplog.at_level(logging.INFO):
        assert main([str(notes), "-o", str(out)]) == 0
    text = (out / "doc_0001.txt").read_text(encoding="utf-8")
    assert "<DATE>" in text and "<DATE_NAISSANCE>" in text
    assert "12/04/1958" not in text and "15/03/2024" not in text
    assert sorted(p.name for p in out.iterdir()) == ["doc_0001.txt", "index.csv"]
    index = out / "index.csv"
    with index.open(encoding="utf-8", newline="") as handle:
        assert list(csv.DictReader(handle)) == [
            {"input_path": str(source), "output_name": "doc_0001.txt"}
        ]
    warnings = [r.message for r in caplog.records if r.levelno == logging.WARNING]
    assert len([w for w in warnings if "Mode automatique" in w and "règles seules" in w]) == 1
    for record in caplog.records:
        if record.levelno == logging.INFO:
            assert source.name not in record.message and str(notes) not in record.message
    if os.name != "nt":
        for directory in (out.parent, out):
            assert stat.S_IMODE(directory.stat().st_mode) == 0o700
        for file in (out / "doc_0001.txt", index):
            assert stat.S_IMODE(file.stat().st_mode) == 0o600


@pytest.mark.skipif(os.name == "nt", reason="Permissions POSIX")
def test_single_output_keeps_name_and_repairs_permissions(pdf_factory, tmp_path):
    source = pdf_factory(CR)
    output = tmp_path / "chosen.txt"
    output.write_text("x" * 4096, encoding="utf-8")
    output.chmod(0o644)
    old_umask = os.umask(0o777)
    try:
        assert main([str(source), "-o", str(output), "--mode", "rules"]) == 0
    finally:
        os.umask(old_umask)
    assert stat.S_IMODE(output.stat().st_mode) == 0o600
    assert "<IPP>" in output.read_text(encoding="utf-8")
    assert "xxxx" not in output.read_text(encoding="utf-8")


def test_auto_requires_local_model(monkeypatch, caplog):
    from medanonymize import phi_model

    model = object()
    loaded = []

    def load(source):
        loaded.append(source)
        return model

    monkeypatch.setattr(pipeline, "find_spec", lambda name: object())
    monkeypatch.setattr(phi_model, "load_model", load)
    monkeypatch.setattr(phi_model, "resolve_model_source", lambda: phi_model.MODEL_ID)
    assert pipeline.select_detection_mode("auto") == ("rules", None)
    assert loaded == []
    monkeypatch.setattr(phi_model, "resolve_model_source", lambda: "/local/model")
    assert pipeline.select_detection_mode("auto") == ("model", model)
    assert loaded == ["/local/model"]


def test_empty_batch_has_no_outputs(tmp_path):
    with pytest.raises(SystemExit, match="2"):
        main([str(tmp_path), "-o", str(tmp_path / "out"), "--mode", "rules"])
    assert not (tmp_path / "out").exists()


def test_dossier_continue_apres_un_pdf_invalide(pdf_factory, tmp_path):
    notes = tmp_path / "notes"
    notes.mkdir()
    pdf_factory(CR).rename(notes / "b.PDF")
    (notes / "a.pdf").write_text("invalid", encoding="utf-8")
    out = tmp_path / "rendus"
    assert main([str(notes), "-o", str(out), "--mode", "rules", "--entities", "IPP"]) == 5
    assert not (out / "doc_0001.txt").exists()
    text = (out / "doc_0002.txt").read_text(encoding="utf-8")
    assert "<IPP>" in text and "DUPONT" in text
    with (out / "index.csv").open(encoding="utf-8", newline="") as handle:
        assert list(csv.DictReader(handle)) == [
            {"input_path": str(notes / "b.PDF"), "output_name": "doc_0002.txt"}
        ]


def test_entite_inconnue_expliquee(capsys):
    with pytest.raises(SystemExit):
        main(["note.pdf", "--entities", "OTHER"])
    assert "types inconnus : OTHER" in capsys.readouterr().err


def test_sortie_ne_remplace_pas_la_source(pdf_factory):
    pdf = pdf_factory(CR)
    before = pdf.read_bytes()
    assert main([str(pdf), "-o", str(pdf), "--mode", "rules"]) == 2
    assert pdf.read_bytes() == before


def test_serve_respects_explicit_mode(monkeypatch):
    from medanonymize import server

    modes = []
    monkeypatch.setenv("MEDANONYMIZE_MODE", "rules")
    monkeypatch.setattr(server, "run", lambda: modes.append(os.environ["MEDANONYMIZE_MODE"]))
    assert main(["serve", "--mode", "model"]) == 0
    assert modes == ["model"]
