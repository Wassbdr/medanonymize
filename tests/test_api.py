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
from tests.test_extraction import CR_PAGE_1 as _CR_ENTETE

# L'en-tête administratif (« Patient: DUPONT Marie ») est écarté par l'extraction du
# corps : pour exercer le masquage, le nom doit aussi figurer dans le corps du CR.
CR_PAGE_1 = _CR_ENTETE.replace(
    "Suivi de maladie de Huntington.\n",
    "Mme DUPONT, suivie pour maladie de Huntington.\n",
)


@pytest.fixture
def client(monkeypatch):
    """
    Client de test avec le modèle simulé comme chargé.

    Le modèle eds-pseudo n'est pas disponible en CI (accès HuggingFace) : on force
    l'état « chargé » avec `nlp=None`, ce qui fait tourner les règles seules.
    """
    monkeypatch.setitem(app_module.state, "nlp", object())
    monkeypatch.setitem(app_module.state, "model_error", None)

    real = app_module.process_pdf_detailed
    monkeypatch.setattr(
        app_module,
        "process_pdf_detailed",
        lambda path, **kwargs: real(path, **{**kwargs, "nlp": None, "require_model": False}),
    )
    with TestClient(app_module.app) as test_client:
        monkeypatch.setitem(app_module.state, "nlp", object())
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
    with TestClient(app_module.app) as client:
        monkeypatch.setitem(app_module.state, "nlp", None)
        monkeypatch.setitem(app_module.state, "model_error", "modèle absent")
        response = _upload(client, pdf_factory(CR_PAGE_1))
    assert response.status_code == 503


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
    assert "<NIR>" in payload["tags"]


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
