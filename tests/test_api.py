"""
API HTTP locale.

Point central : la réponse ne doit **jamais** contenir le texte brut. La version
précédente renvoyait `raw_markdown`, exposant le PHI en clair dans l'historique du
navigateur, les journaux et tout cache intermédiaire.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import medanonymize.server as app_module
from medanonymize import phi_model, pipeline
from medanonymize.errors import ModelUnavailableError
from tests.test_extraction import CR_PAGE_1 as _CR_ENTETE

# L'en-tête administratif (« Patient: DUPONT Marie ») est écarté par l'extraction du
# corps : pour exercer le masquage, le nom doit aussi figurer dans le corps du CR.
CR_PAGE_1 = _CR_ENTETE.replace(
    "Suivi de maladie de Huntington.\n",
    "Mme DUPONT, suivie pour maladie de Huntington.\n",
)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("MEDANONYMIZE_MODE", "rules")
    monkeypatch.setenv("MEDANONYMIZE_PORT", "8050")
    with TestClient(app_module.app, base_url="http://127.0.0.1:8050") as test_client:
        yield test_client


def _upload(client, path):
    with open(path, "rb") as handle:
        return client.post(
            "/api/anonymize", files={"file": (path.name, handle, "application/pdf")}
        )


def test_reponse_sans_texte_brut(client, pdf_factory):
    """Régression : `raw_markdown` exposait le PHI en clair dans la réponse."""
    response = _upload(client, pdf_factory(CR_PAGE_1))
    assert response.status_code == 200
    payload = response.json()

    assert "raw_markdown" not in payload
    assert "filename" not in payload
    assert "DUPONT" not in payload["anonymized_markdown"]
    body = response.text
    assert "DUPONT" not in body, "le nom du patient apparaît dans la réponse HTTP"


def test_reponse_complete(client, pdf_factory):
    payload = _upload(client, pdf_factory(CR_PAGE_1)).json()
    assert payload["status"] == "success"
    assert payload["total_phi"] >= 1
    assert isinstance(payload["stats"], dict)
    assert isinstance(payload["sections"], dict)
    assert payload["pages"] == 1


def test_extension_non_pdf_refusee(client, tmp_path):
    fichier = tmp_path / "note.txt"
    fichier.write_text("du texte")
    with open(fichier, "rb") as handle:
        response = client.post(
            "/api/anonymize", files={"file": ("note.txt", handle, "text/plain")}
        )
    assert response.status_code == 400


def test_contenu_non_pdf_refuse(client, tmp_path):
    """Valider l'extension ne suffit pas : il faut vérifier la signature %PDF."""
    piege = tmp_path / "piege.pdf"
    piege.write_bytes(b"GIF89a ceci n'est pas un PDF")
    with open(piege, "rb") as handle:
        response = client.post(
            "/api/anonymize", files={"file": ("piege.pdf", handle, "application/pdf")}
        )
    assert response.status_code == 400
    assert "signature" in response.json()["detail"].lower()


def test_fichier_vide_refuse(client, tmp_path):
    vide = tmp_path / "vide.pdf"
    vide.write_bytes(b"")
    with open(vide, "rb") as handle:
        response = client.post(
            "/api/anonymize", files={"file": ("vide.pdf", handle, "application/pdf")}
        )
    assert response.status_code == 400


def test_fichier_trop_gros_refuse(client, tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "MAX_UPLOAD_BYTES", 1024)
    gros = tmp_path / "gros.pdf"
    gros.write_bytes(b"%PDF-1.4" + b"0" * 5000)
    with open(gros, "rb") as handle:
        response = client.post(
            "/api/anonymize", files={"file": ("gros.pdf", handle, "application/pdf")}
        )
    assert response.status_code == 413


def test_pdf_scanne_message_explicite(client, scanned_pdf):
    """Un scan doit produire une erreur claire, jamais « 0 PHI détecté »."""
    response = _upload(client, scanned_pdf)
    assert response.status_code == 422
    assert "scann" in response.json()["detail"].lower()


def test_pdf_chiffre_message_explicite(client, pdf_factory):
    response = _upload(client, pdf_factory(CR_PAGE_1, encrypt=True))
    assert response.status_code == 422
    assert "mot de passe" in response.json()["detail"].lower()


def test_refus_si_modele_absent(monkeypatch, pdf_factory):
    """
    Sans modèle, le traitement est refusé plutôt que dégradé en silence.

    Produire un résultat sous-anonymisé sans le dire est le mode de défaillance le
    plus dangereux pour un outil de pseudonymisation.
    """
    def missing():
        raise ModelUnavailableError("modèle absent")

    monkeypatch.setenv("MEDANONYMIZE_MODE", "model")
    monkeypatch.setattr(phi_model, "load_model", missing)
    with TestClient(app_module.app, base_url="http://127.0.0.1:8050") as client:
        response = _upload(client, pdf_factory(CR_PAGE_1))
    assert response.status_code == 503


def test_api_auto_fallback_and_dates(monkeypatch, pdf_factory, caplog):
    monkeypatch.delenv("MEDANONYMIZE_MODE", raising=False)
    monkeypatch.setattr(pipeline, "find_spec", lambda name: None)
    with TestClient(app_module.app, base_url="http://127.0.0.1:8050") as client:
        response = _upload(
            client, pdf_factory(CR_PAGE_1 + "Mme née le 12/04/1958, revue le 15/03/2024.\n")
        )
        assert client.get("/health").json()["model_error"] is None
    assert response.status_code == 200
    assert response.json()["mode"] == "rules"
    output = response.json()["anonymized_markdown"]
    assert "<DATE>" in output and "<DATE_NAISSANCE>" in output
    assert "12/04/1958" not in output and "15/03/2024" not in output
    assert sum("Mode automatique" in r.message for r in caplog.records) == 1


@pytest.mark.parametrize("host", ["127.0.0.1:8050", "localhost:8050", "[::1]:8050"])
def test_loopback_host_and_security_headers(client, host):
    response = client.get("/", headers={"host": host})
    assert response.status_code == 200
    assert response.headers["Content-Security-Policy"] == "default-src 'self'"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    for asset in ("base.css", "app.css", "editor.js", "shield.svg"):
        assert client.get(f"/{asset}", headers={"host": host}).status_code == 200


@pytest.mark.parametrize("host", ["forged.example:8050", "localhost", "127.0.0.1:8051"])
def test_forged_host_is_rejected(client, host):
    response = client.get("/", headers={"host": host})
    assert response.status_code == 400
    assert response.headers["Cache-Control"] == "no-store"


def test_remote_requires_explicit_bind_host_and_port(client, monkeypatch):
    monkeypatch.setenv("MEDANONYMIZE_HOST", "bound.example")
    monkeypatch.setenv("MEDANONYMIZE_PORT", "8181")
    monkeypatch.delenv("MEDANONYMIZE_ALLOW_REMOTE", raising=False)
    assert client.get("/", headers={"host": "bound.example:8181"}).status_code == 400
    monkeypatch.setenv("MEDANONYMIZE_ALLOW_REMOTE", "1")
    assert client.get("/", headers={"host": "bound.example:8181"}).status_code == 200
    assert client.get("/", headers={"host": "forged.example:8181"}).status_code == 400
    assert client.get("/", headers={"host": "localhost:8181"}).status_code == 200


def test_mode_extraction_seule(client, pdf_factory):
    """
    Repli manuel : le texte est rendu tel quel, avec les entités localisées.

    Ce mode existe parce que l'anonymisation automatique peut rater — mieux vaut un
    balisage manuel explicite qu'un résultat incomplet qu'on croit fiable.
    """
    path = pdf_factory(CR_PAGE_1)
    with open(path, "rb") as handle:
        response = client.post(
            "/api/anonymize",
            files={"file": (path.name, handle, "application/pdf")},
            data={"anonymize": "false"},
        )
    assert response.status_code == 200
    payload = response.json()

    assert payload["anonymized_mode"] is False
    # Le texte est volontairement non masqué : c'est tout l'objet du mode.
    assert "DUPONT" in payload["anonymized_markdown"]
    # ... mais les entités sont fournies pour guider le balisage.
    assert payload["detected"], "aucune entité proposée à l'utilisateur"
    assert any(e["label"] == "NOM" for e in payload["detected"])
    assert all({"start", "end", "label", "tag", "text"} <= set(e) for e in payload["detected"])


def test_mode_anonymise_ne_renvoie_pas_les_entites_en_clair(client, pdf_factory):
    """En mode anonymisé, aucune entité brute ne doit transiter."""
    payload = _upload(client, pdf_factory(CR_PAGE_1)).json()
    assert payload["anonymized_mode"] is True
    assert payload["detected"] == []


def test_palette_de_balises_fournie(client, pdf_factory):
    payload = _upload(client, pdf_factory(CR_PAGE_1)).json()
    assert "<NOM>" in payload["tags"]
    assert "<NOM_1>" in payload["tags"]
    assert payload["stats"]["<NOM_1>"] >= 1
    assert payload["total_phi"] == sum(payload["stats"].values())
    assert "<NIR>" in payload["tags"]


def test_balises_sans_numero_sur_demande(client, pdf_factory):
    path = pdf_factory(CR_PAGE_1)
    with path.open("rb") as handle:
        response = client.post("/api/anonymize", files={"file": (path.name, handle, "application/pdf")},
                               data={"tags": "plain"})
    assert response.status_code == 200
    payload = response.json()
    assert "<NOM>" in payload["anonymized_markdown"] and "<NOM_1>" not in payload["tags"]
    with path.open("rb") as handle:
        response = client.post("/api/anonymize", files={"file": (path.name, handle, "application/pdf")},
                               data={"tags": "incorrect"})
    assert response.status_code == 400


def test_date_mode_transmis(client, pdf_factory):
    path = pdf_factory(
        "COMPTE RENDU DE CONSULTATION\n"
        "Admission le 15/03/2024, sortie le 22/03/2024.\n"
        "Motif de consultation:\n"
        "Suivi de maladie de Huntington, choree des membres superieurs.\n"
        "Conclusion:\n"
        "Traitement reevalue, majoration de la posologie.\n"
    )
    with open(path, "rb") as handle:
        keep = client.post(
            "/api/anonymize",
            files={"file": (path.name, handle, "application/pdf")},
            data={"date_mode": "keep"},
        ).json()
    with open(path, "rb") as handle:
        tag = client.post(
            "/api/anonymize",
            files={"file": (path.name, handle, "application/pdf")},
            data={"date_mode": "tag"},
        ).json()

    assert "15/03/2024" in keep["anonymized_markdown"]
    assert "15/03/2024" not in tag["anonymized_markdown"]


def test_date_mode_invalide_refuse(client, pdf_factory):
    path = pdf_factory(CR_PAGE_1)
    with open(path, "rb") as handle:
        response = client.post(
            "/api/anonymize",
            files={"file": (path.name, handle, "application/pdf")},
            data={"date_mode": "n_importe_quoi"},
        )
    assert response.status_code == 400


def test_health(client):
    payload = client.get("/health").json()
    assert "model_loaded" in payload
    assert "ocr_available" in payload
    assert "version" in payload
