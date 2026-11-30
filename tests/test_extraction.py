"""
Extraction : isolation du corps du CR, nettoyage, détection de scan, métadonnées.

La version 1 renvoyait le Markdown brut de bout en bout, pagination et en-têtes
compris, et retournait un texte vide sur un PDF scanné.
"""

from __future__ import annotations

import pytest

from medanonymize.errors import CorruptedPdfError, EncryptedPdfError, ScannedPdfError
from medanonymize.extraction import extract, extract_text

CR_PAGE_1 = (
    "CENTRE HOSPITALIER DE SABLELUNE\n"
    "2 rue des Galets Mauves - 77000 SABLELUNE\n"
    "COMPTE RENDU DE CONSULTATION\n"
    "Patient: DUPONT Marie\n"
    "Motif de consultation:\n"
    "Suivi de maladie de Huntington.\n"
    "Examen clinique:\n"
    "Choree des membres superieurs, marche ataxique.\n"
    "Page 1/2\n"
)

CR_PAGE_2 = (
    "CENTRE HOSPITALIER DE SABLELUNE\n"
    "2 rue des Galets Mauves - 77000 SABLELUNE\n"
    "Conclusion:\n"
    "Traitement reevalue, majoration de la tetrabenazine.\n"
    "Confraternellement,\n"
    "Dr Bernard LEROY\n"
    "Page 2/2\n"
)


def test_pagination_supprimee(pdf_factory):
    result = extract(pdf_factory([CR_PAGE_1, CR_PAGE_2]))
    assert "Page 1/2" not in result.markdown
    assert "Page 2/2" not in result.markdown


def test_entete_repete_garde_un_seul_exemplaire(pdf_factory):
    """Un en-tête présent sur les deux pages n'est gardé qu'une fois, en tête."""
    result = extract(pdf_factory([CR_PAGE_1, CR_PAGE_2]))
    assert result.markdown.count("CENTRE HOSPITALIER DE SABLELUNE") == 1
    assert result.markdown.count("Galets Mauves") == 1
    assert result.markdown.index("Galets Mauves") < result.markdown.index("Motif")
    assert any("Galets Mauves" in line for line in result.removed_lines)
    assert "Galets Mauves" not in result.body


def test_bandeau_patient_repete_reste_masquable(pdf_factory):
    """Les identifiants d'un bandeau paginé restent dans le texte, une seule fois."""
    banner = "DUPONT Marie - né(e) le 12/03/1958 - IPP 8004512377\n"
    footer = "\nService de cardiologie - Tél. 01 60 55 01 23 - Page {}\n"
    pages = [banner + "Motif : dyspnée d'effort depuis trois semaines.\n" * 3 + footer.format(1),
             banner + "Conclusion : insuffisance cardiaque stable.\n" * 3 + footer.format(2)]
    result = extract(pdf_factory(pages))
    assert result.markdown.count("8004512377") == 1
    assert result.markdown.count("01 60 55 01 23") == 1
    assert result.markdown.index("8004512377") < result.markdown.index("Motif")
    assert result.markdown.index("Conclusion") < result.markdown.index("01 60 55 01 23")
    assert "Page" not in result.markdown


def test_contenu_clinique_preserve(pdf_factory):
    result = extract(pdf_factory([CR_PAGE_1, CR_PAGE_2]))
    for terme in ("Huntington", "Choree", "ataxique", "tetrabenazine"):
        assert terme in result.markdown, f"« {terme} » perdu à l'extraction"


def test_sections_detectees(pdf_factory):
    result = extract(pdf_factory([CR_PAGE_1, CR_PAGE_2]))
    assert "MOTIF" in result.sections
    assert "EXAMEN" in result.sections
    assert "CONCLUSION" in result.sections
    assert "Huntington" in result.sections["MOTIF"]
    assert "tetrabenazine" in result.sections["CONCLUSION"]


def test_signature_hors_du_corps(pdf_factory):
    """La formule de politesse et la signature ne sont pas du contenu clinique."""
    result = extract(pdf_factory([CR_PAGE_1, CR_PAGE_2]))
    assert "Confraternellement" not in result.body
    assert "tetrabenazine" in result.body


def test_corps_plus_court_que_markdown(pdf_factory):
    result = extract(pdf_factory([CR_PAGE_1, CR_PAGE_2]))
    assert len(result.body) <= len(result.markdown)
    assert result.pages == 2


def test_rpps_in_signature_preserved_for_full_pseudonymisation(pdf_factory):
    from medanonymize import process_pdf_pipeline

    pdf = pdf_factory(CR_PAGE_1 + "\nDr Pascal Exemple\nRPPS : 10123456789\n")
    output = process_pdf_pipeline(pdf, body_only=False, require_model=False)
    assert "<ID_PRO>" in output and "10123456789" not in output


def test_pdf_scanne_leve_une_erreur(scanned_pdf):
    """
    Un PDF sans couche texte ne doit jamais produire un résultat vide.

    Un texte vide donnerait « 0 PHI détecté » sur un document qui en contient : c'est
    le faux sentiment de sécurité que cette erreur existe pour empêcher.
    """
    with pytest.raises(ScannedPdfError):
        extract(scanned_pdf)


def test_pdf_chiffre_refuse(pdf_factory):
    with pytest.raises(EncryptedPdfError):
        extract(pdf_factory(CR_PAGE_1, encrypt=True))


def test_fichier_absent():
    with pytest.raises(FileNotFoundError):
        extract("/introuvable/nulle_part.pdf")


def test_fichier_non_pdf(tmp_path):
    faux = tmp_path / "faux.pdf"
    faux.write_bytes(b"ceci n'est pas un PDF")
    with pytest.raises(CorruptedPdfError):
        extract(faux)


def test_extract_text_compat(pdf_factory):
    """L'API historique reste utilisable."""
    texte = extract_text(pdf_factory(CR_PAGE_1))
    assert isinstance(texte, str)
    assert "Huntington" in texte


def test_metadonnees_identifiantes_signalees(tmp_path):
    """
    Les métadonnées survivent à toute extraction de texte et sont invisibles à la
    lecture : c'est la fuite la plus facile à oublier.
    """
    import pymupdf

    chemin = tmp_path / "avec_metadata.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 545, 780), CR_PAGE_1, fontname="helv", fontsize=10)
    doc.set_metadata({"author": "Dr Bernard LEROY", "title": "CR DUPONT Marie"})
    doc.save(str(chemin))
    doc.close()

    result = extract(chemin)
    assert result.source_has_phi_metadata
    assert "author" in result.metadata_phi


def test_metadonnees_logicielles_non_signalees(pdf_factory):
    """`Producer` nommant un logiciel ne doit pas déclencher d'alerte."""
    result = extract(pdf_factory(CR_PAGE_1))
    assert "producer" not in result.metadata_phi


def test_annotations_recuperees(tmp_path):
    """Le texte des annotations doit être traité, pas ignoré en silence."""
    import pymupdf

    chemin = tmp_path / "annote.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 545, 780), CR_PAGE_1, fontname="helv", fontsize=10)
    annot = page.add_text_annot((100, 400), "Rappeler Madame DUPONT au 01 42 68 99 00")
    annot.update()
    doc.save(str(chemin))
    doc.close()

    result = extract(chemin)
    assert result.annotations >= 1
    assert "DUPONT" in result.body


def test_document_vide_refuse(tmp_path):
    import pymupdf

    chemin = tmp_path / "vide.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(chemin))
    doc.close()

    with pytest.raises(ScannedPdfError):
        extract(chemin)
