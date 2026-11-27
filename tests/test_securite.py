"""
Garde-fous de l'application locale : aucune ressource distante, écoute locale.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import medanonymize.server as application

STATIC = Path(application.__file__).resolve().parent / "static"


def test_aucune_ressource_distante():
    """
    L'interface ne doit charger aucune ressource externe.

    Un `@import` vers une fonderie de polices envoie l'adresse IP de l'utilisateur à
    un tiers à chaque ouverture, et bloque le rendu dans le binaire hors ligne.
    """
    for path in STATIC.rglob("*"):
        if path.suffix in (".html", ".css", ".js"):
            contenu = path.read_text(encoding="utf-8", errors="ignore")
            for motif in ("fonts.googleapis", "@import url(http", "cdn.", "unpkg.com"):
                assert motif not in contenu, f"{path.name} charge une ressource distante"


def test_static_reste_l_interface_locale():
    contenu = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'type="file"' in contenu
    assert (STATIC / "editor.js").is_file()


def test_ecoute_locale_par_defaut():
    application.check_bind_address("127.0.0.1", allow_remote=False)
    application.check_bind_address("::1", allow_remote=False)


def test_refus_d_exposition_reseau():
    """
    L'application n'a aucune authentification.

    Écouter sur `0.0.0.0` la rendrait joignable par tout le réseau, où n'importe qui
    pourrait déposer un compte rendu sur cette machine.
    """
    with pytest.raises(SystemExit) as erreur:
        application.check_bind_address("0.0.0.0", allow_remote=False)
    assert "MEDANONYMIZE_ALLOW_REMOTE" in str(erreur.value)


def test_exposition_possible_si_explicite():
    """L'exposition délibérée reste possible, mais jamais par accident."""
    application.check_bind_address("0.0.0.0", allow_remote=True)
