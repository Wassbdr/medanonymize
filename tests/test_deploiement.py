"""
Isolation du site public.

Régression corrigée : `static/index.html` — l'interface de traitement, qui envoie le
fichier déposé à `/api/anonymize` — se retrouvait déployée sur Vercel, et sous le nom
`index.html`, donc servie comme page d'accueil. Un visiteur y aurait déposé un compte
rendu, et son navigateur aurait transmis le PDF au serveur avant d'échouer en 404.
Les octets du document auraient traversé le réseau.

La seule garantie est la séparation physique : `web/` est déployé, `static/` ne l'est
jamais. Ces tests verrouillent cette frontière.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
STATIC = ROOT / "static"


@pytest.fixture(scope="module")
def vercel() -> dict:
    return json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))


def test_vercel_deploie_uniquement_web(vercel):
    assert vercel["outputDirectory"] == "web"


def test_web_ne_contient_aucun_appel_api():
    """Aucun fichier publiquement déployé ne doit pouvoir envoyer un document."""
    for path in WEB.rglob("*"):
        if path.is_file():
            contenu = path.read_text(encoding="utf-8", errors="ignore")
            assert "/api/anonymize" not in contenu, f"{path.name} peut envoyer un fichier"
            assert "FormData" not in contenu, f"{path.name} construit un envoi de fichier"


def test_web_ne_contient_aucun_champ_fichier():
    for path in WEB.glob("*.html"):
        contenu = path.read_text(encoding="utf-8")
        assert 'type="file"' not in contenu, f"{path.name} expose un sélecteur de fichier"


def test_web_est_autonome():
    """
    La page publique ne doit référencer aucune ressource de `static/`.

    Un fichier partagé recréerait le couplage qui a mis l'interface en ligne.
    """
    fichiers = {p.name for p in WEB.iterdir() if p.is_file()}
    for path in WEB.glob("*.html"):
        contenu = path.read_text(encoding="utf-8")
        assert "/static/" not in contenu, f"{path.name} référence static/"
        import re

        for asset in re.findall(r'(?:href|src)="([^":]+\.(?:css|js))"', contenu):
            assert asset in fichiers, f"{path.name} référence {asset}, absent de web/"


def test_web_contient_bien_la_page_d_accueil():
    """`index.html` est servi comme page d'accueil : ce doit être la présentation."""
    accueil = WEB / "index.html"
    assert accueil.is_file()
    contenu = accueil.read_text(encoding="utf-8")
    assert "download/win" in contenu, "la page publique doit proposer le téléchargement"


def test_aucune_ressource_distante():
    """
    Ni la page publique ni l'application ne doivent charger de ressource externe.

    Un `@import` vers une fonderie de polices envoie l'adresse IP de l'utilisateur à
    un tiers à chaque ouverture, et bloque le rendu dans le binaire hors ligne.
    """
    for dossier in (WEB, STATIC):
        for path in dossier.rglob("*"):
            if path.suffix in (".html", ".css", ".js"):
                contenu = path.read_text(encoding="utf-8", errors="ignore")
                for motif in ("fonts.googleapis", "@import url(http", "cdn.", "unpkg.com"):
                    assert motif not in contenu, f"{path.name} charge une ressource distante"


def test_redirection_de_telechargement_presente(vercel):
    sources = {r["source"] for r in vercel["redirects"]}
    assert "/download/win" in sources


def test_static_reste_l_interface_locale():
    """L'application locale garde son interface, elle n'a pas été déplacée par erreur."""
    contenu = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'type="file"' in contenu
    assert (STATIC / "editor.js").is_file()


# --------------------------------------------------------------------------------------
# Adresse d'écoute de l'application locale
# --------------------------------------------------------------------------------------


def test_ecoute_locale_par_defaut():
    import app as application

    application.check_bind_address("127.0.0.1", allow_remote=False)
    application.check_bind_address("::1", allow_remote=False)


def test_refus_d_exposition_reseau():
    """
    L'application n'a aucune authentification.

    Écouter sur `0.0.0.0` la rendrait joignable par tout le réseau, où n'importe qui
    pourrait déposer un compte rendu sur cette machine.
    """
    import app as application

    with pytest.raises(SystemExit) as erreur:
        application.check_bind_address("0.0.0.0", allow_remote=False)
    assert "MEDANONYMIZE_ALLOW_REMOTE" in str(erreur.value)


def test_exposition_possible_si_explicite():
    """L'exposition délibérée reste possible, mais jamais par accident."""
    import app as application

    application.check_bind_address("0.0.0.0", allow_remote=True)
