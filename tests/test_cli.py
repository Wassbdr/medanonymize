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
