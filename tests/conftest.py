"""Fixtures partagées : génération de PDF synthétiques et détection du modèle."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

pytest.register_assert_rewrite("tests.metrics")


def _pymupdf():
    try:
        import pymupdf

        return pymupdf
    except ImportError:  # pragma: no cover
        import fitz

        return fitz


def write_pdf(path: Path, pages: list[str], *, encrypt: bool = False) -> Path:
    """
    Écrire un PDF texte à partir d'une liste de pages.

    Les PDF sont générés à l'exécution plutôt que versionnés : `.gitignore` exclut
    `*.pdf`, et versionner des comptes rendus, même fictifs, est une mauvaise
    habitude sur un dépôt de traitement de données de santé.
    """
    pymupdf = _pymupdf()
    doc = pymupdf.open()
    for content in pages:
        page = doc.new_page()
        page.insert_textbox(
            pymupdf.Rect(50, 50, 545, 780),
            content,
            fontname="helv",
            fontsize=10,
        )
    kwargs = {}
    if encrypt:
        kwargs = {
            "encryption": pymupdf.PDF_ENCRYPT_AES_256,
            "owner_pw": "secret",
            "user_pw": "secret",
        }
    doc.save(str(path), **kwargs)
    doc.close()
    return path


def write_image_pdf(path: Path) -> Path:
    """PDF d'une page sans aucune couche texte, pour simuler un scan."""
    pymupdf = _pymupdf()
    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(60, 60, 400, 200), color=(0, 0, 0), fill=(0.85, 0.85, 0.85))
    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture
def pdf_factory(tmp_path: Path):
    """Fabrique de PDF : `pdf_factory(["page 1", "page 2"])`."""

    counter = {"n": 0}

    def make(pages: list[str] | str, *, encrypt: bool = False, name: str | None = None) -> Path:
        counter["n"] += 1
        target = tmp_path / (name or f"cr_{counter['n']}.pdf")
        return write_pdf(target, [pages] if isinstance(pages, str) else pages, encrypt=encrypt)

    return make


@pytest.fixture
def scanned_pdf(tmp_path: Path) -> Path:
    return write_image_pdf(tmp_path / "scan.pdf")


def model_available() -> bool:
    """Le modèle eds-pseudo est-il chargeable sans réseau ?"""
    if os.environ.get("MEDANONYMIZE_SKIP_MODEL") == "1":
        return False
    try:
        from medanonymize.phi_model import MODEL_ID, resolve_model_source

        source = resolve_model_source()
        if source != MODEL_ID:
            return True
        from huggingface_hub import snapshot_download

        snapshot_download(MODEL_ID, local_files_only=True)
        return True
    except Exception:
        return False


requires_model = pytest.mark.skipif(
    not model_available(),
    reason="modèle eds-pseudo absent (accès HuggingFace requis) — voir README",
)


@pytest.fixture(scope="session")
def nlp():
    """Modèle chargé une fois pour la session, ou `None` s'il est indisponible."""
    if not model_available():
        return None
    from medanonymize.phi_model import load_model

    return load_model()


@pytest.fixture(autouse=True)
def _no_installed_tagger(monkeypatch, tmp_path):
    """Tests never depend on a tagger trained on the developer's machine."""
    monkeypatch.setenv("MEDANONYMIZE_TAGGER", str(tmp_path / "no-tagger"))
