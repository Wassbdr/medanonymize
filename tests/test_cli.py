"""Interface en ligne de commande `medanonymize` (mode règles, sans modèle)."""

from __future__ import annotations

import pytest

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
    assert "<NOM>" in texte and "Huntington" in texte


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


def test_dossier_continue_apres_un_pdf_invalide(pdf_factory, tmp_path):
    notes = tmp_path / "notes"
    notes.mkdir()
    pdf_factory(CR).rename(notes / "b.PDF")
    (notes / "a.pdf").write_text("invalid", encoding="utf-8")
    out = tmp_path / "rendus"
    assert main([str(notes), "-o", str(out), "--mode", "rules", "--entities", "IPP"]) == 5
    assert not (out / "a.txt").exists()
    text = (out / "b.txt").read_text(encoding="utf-8")
    assert "<IPP>" in text and "DUPONT" in text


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
    import os

    from medanonymize import server

    modes = []
    monkeypatch.setenv("MEDANONYMIZE_MODE", "rules")
    monkeypatch.setattr(server, "run", lambda: modes.append(os.environ["MEDANONYMIZE_MODE"]))
    assert main(["serve", "--mode", "model"]) == 0
    assert modes == ["model"]
