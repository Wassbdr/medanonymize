#!/usr/bin/env python3
"""
Pipeline d'extraction et de pseudonymisation de documents médicaux (PDF -> Markdown anonymisé).
Exécution 100 % locale pour garantir la confidentialité des données de santé.

INSTALLATION DES DÉPENDANCES :
-----------------------------
pip install pymupdf4llm edsnlp spacy

UTILISATION :
-------------
python pipeline.py --pdf chemin/vers/document.pdf --output chemin/vers/resultat.md
"""

import sys
import logging
from pathlib import Path
import re
import argparse

import pymupdf4llm
import edsnlp
from spacy.tokens import Span

# Configuration des logs
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def build_nlp_pipeline():
    """
    Initialise et configure le pipeline EDS-NLP pour la détection des entités
    identifiantes (PHI - Protected Health Information).
    """
    # Base pipeline EDS-NLP (spécialisé pour le domaine médical francophone)
    nlp = edsnlp.blank("eds")

    # 1. Segmentation en phrases (nécessaire pour EDS-NLP)
    nlp.add_pipe("eds.sentences")

    # 2. Détection automatique des dates
    nlp.add_pipe("eds.dates")

    # 3. Composant personnalisé basé sur des règles / regex pour l'ensemble des PHI :
    #    - Téléphones & Emails
    #    - NIR (Sécurité Sociale)
    #    - Codes Postaux & Adresses
    #    - Hôpitaux / Etablissements de santé
    #    - Noms / Prénoms (règles et mots-clés médicaux préfixes)
    
    @edsnlp.registry.factory("custom_phi_rules")
    def create_custom_phi_rules(nlp, name):
        def custom_phi_component(doc):
            spans = list(doc.ents)

            # Regex pour les dates (formats numériques: 15/03/2024, 15-03-2024, 15.03.2024, 2024-03-15)
            date_num_pattern = re.compile(r"\b(?:\d{1,2}[/\.-]\d{1,2}[/\.-]\d{2,4}|\d{4}[/\.-]\d{1,2}[/\.-]\d{1,2})\b")
            for match in date_num_pattern.finditer(doc.text):
                start_char, end_char = match.span()
                span = doc.char_span(start_char, end_char, label="DATE", alignment_mode="expand")
                if span:
                    spans.append(span)

            # Regex pour les dates littérales (ex: 15 mars 2024, 1er janvier 2023)
            date_text_pattern = re.compile(
                r"\b\d{1,2}(?:er)?\s+(?:janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|septembre|octobre|novembre|décembre|decembre)\s+\d{2,4}\b",
                re.IGNORECASE
            )
            for match in date_text_pattern.finditer(doc.text):
                start_char, end_char = match.span()
                span = doc.char_span(start_char, end_char, label="DATE", alignment_mode="expand")
                if span:
                    spans.append(span)

            # Regex pour numéros de téléphone (ex: 01 42 68 99 00, 0612345678, +33 1 42 ...)
            phone_pattern = re.compile(r"\b(?:(?:\+33\s?|0)[1-9](?:[\s.\-]?\d{2}){4})\b")
            for match in phone_pattern.finditer(doc.text):
                start_char, end_char = match.span()
                span = doc.char_span(start_char, end_char, label="TELEPHONE", alignment_mode="expand")
                if span:
                    spans.append(span)

            # Regex pour adresses email
            email_pattern = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
            for match in email_pattern.finditer(doc.text):
                start_char, end_char = match.span()
                span = doc.char_span(start_char, end_char, label="EMAIL", alignment_mode="expand")
                if span:
                    spans.append(span)

            # Regex pour Numéro de Sécurité Sociale (NIR) : 13 chiffres + clé optionnelle 2 chiffres
            nir_pattern = re.compile(r"\b[12]\s?\d{2}\s?(?:0[1-9]|1[0-2])\s?\d{2,3}\s?\d{3}\s?\d{3}(?:\s?\d{2})?\b")
            for match in nir_pattern.finditer(doc.text):
                start_char, end_char = match.span()
                span = doc.char_span(start_char, end_char, label="NIR", alignment_mode="expand")
                if span:
                    spans.append(span)

            # Regex pour Code Postal (5 chiffres) + Ville (ex: 75002 Paris)
            cp_ville_pattern = re.compile(r"\b((?:0[1-9]|[1-8]\d|9[0-8])\d{3})\s+([A-ZÀ-Ÿa-zà-ÿ\-']+)\b")
            for match in cp_ville_pattern.finditer(doc.text):
                cp_start, cp_end = match.span(1)
                ville_start, ville_end = match.span(2)
                span_cp = doc.char_span(cp_start, cp_end, label="CODE_POSTAL", alignment_mode="expand")
                span_ville = doc.char_span(ville_start, ville_end, label="VILLE", alignment_mode="expand")
                if span_cp:
                    spans.append(span_cp)
                if span_ville:
                    spans.append(span_ville)

            # Regex pour Adresses (ex: 14 Rue de la Paix)
            address_pattern = re.compile(
                r"\b\d{1,4}\s+(?:Rue|Avenue|Boulevard|Bd|Av|Impasse|Place|Allée|Chemin)\s+[A-ZÀ-Ÿa-zà-ÿ\s\-']+\b"
            )
            for match in address_pattern.finditer(doc.text):
                start_char, end_char = match.span()
                span = doc.char_span(start_char, end_char, label="ADRESSE", alignment_mode="expand")
                if span:
                    spans.append(span)

            # Regex pour Noms d'hôpitaux et établissements de santé
            hospital_pattern = re.compile(
                r"\b(?:Hôpital|Hopital|Centre Hospitalier|CHU|CHR|CH|Clinique|Maison de Santé|Institut)\s+[A-ZÀ-Ÿ][a-zà-ÿA-ZÀ-Ÿ\s\-']+",
                re.IGNORECASE
            )
            for match in hospital_pattern.finditer(doc.text):
                start_char, end_char = match.span()
                span = doc.char_span(start_char, end_char, label="HOPITAL", alignment_mode="expand")
                if span:
                    spans.append(span)

            # Regex pour Noms / Prénoms précédés de civilités ou rôles
            name_pattern = re.compile(
                r"\b(?:M\.|Mme|Dr|Docteur|Pr|Professeur|Patient|Patiente)\s+([A-ZÀ-Ÿ][a-zà-ÿ\-]+(?:\s+[A-ZÀ-Ÿ][a-zà-ÿ\-]+)*)\b"
            )
            for match in name_pattern.finditer(doc.text):
                start_char, end_char = match.span()
                span = doc.char_span(start_char, end_char, label="NOM", alignment_mode="expand")
                if span:
                    spans.append(span)

            # Filtrage des superpositions de spans
            from spacy.util import filter_spans
            doc.ents = filter_spans(spans)
            return doc

        return custom_phi_component

    nlp.add_pipe("custom_phi_rules")
    return nlp


def extract_text(pdf_path: str | Path) -> str:
    """
    ÉTAPE 1 : Extraire le texte structuré (Markdown) d'un document PDF.

    :param pdf_path: Chemin du fichier PDF à extraire.
    :return: Chaîne Markdown du document.
    :raises FileNotFoundError: Si le fichier PDF est introuvable.
    """
    path = Path(pdf_path)
    if not path.is_file():
        raise FileNotFoundError(f"Le fichier PDF spécifié n'existe pas : {path.resolve()}")

    logger.info(f"Extraction du contenu PDF vers Markdown : {path.name}")
    try:
        # Pymupdf4llm extrait le texte tout en préservant les titres, listes et structures MD
        markdown_text = pymupdf4llm.to_markdown(str(path))
        return markdown_text
    except Exception as e:
        logger.error(f"Erreur lors de l'extraction du PDF {path.name} : {e}")
        raise


def anonymize_text(text: str, nlp=None) -> str:
    """
    ÉTAPE 2 : Pseudonymiser le texte extrait en remplaçant les PHI par des balises génériques.

    :param text: Texte brut ou Markdown.
    :param nlp: Instance configurée d'EDS-NLP (optionnel).
    :return: Texte pseudonymisé avec balises génériques.
    """
    if not text.strip():
        return ""

    if nlp is None:
        nlp = build_nlp_pipeline()

    doc = nlp(text)

    # Dictionnaire de correspondance des labels d'entités vers les balises de remplacement
    label_to_tag = {
        "DATE": "<DATE>",
        "date": "<DATE>",
        "telephone_number": "<TELEPHONE>",
        "TELEPHONE": "<TELEPHONE>",
        "email": "<EMAIL>",
        "EMAIL": "<EMAIL>",
        "address": "<ADRESSE>",
        "ADRESSE": "<ADRESSE>",
        "CODE_POSTAL": "<CODE_POSTAL>",
        "VILLE": "<VILLE>",
        "NIR": "<NIR>",
        "HOPITAL": "<HOPITAL>",
        "NOM": "<NOM>",
    }

    # Extraction des entités triées en ordre inverse de leur position pour remplacement propre
    entities = sorted(doc.ents, key=lambda e: e.start_char, reverse=True)
    
    anonymized_text = list(text)

    for ent in entities:
        tag = label_to_tag.get(ent.label_, f"<{ent.label_.upper()}>")
        # Remplacement dans la chaîne par la balise anonymisée
        anonymized_text[ent.start_char:ent.end_char] = tag

    return "".join(anonymized_text)


def process_pdf_pipeline(input_pdf: str | Path, output_md: str | Path | None = None) -> str:
    """
    Pipeline complet : Extraction PDF -> Pseudonymisation EDS-NLP -> Restitution Markdown anonymisé.
    """
    # Étape 1 : Extraction
    raw_markdown = extract_text(input_pdf)

    # Étape 2 : Pseudonymisation
    anonymized_markdown = anonymize_text(raw_markdown)

    # Sauvegarde optionnelle
    if output_md:
        output_path = Path(output_md)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(anonymized_markdown, encoding="utf-8")
        logger.info(f"Fichier anonymisé sauvegardé dans : {output_path.resolve()}")

    return anonymized_markdown


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Pipeline d'extraction et de pseudonymisation de documents médicaux PDF."
    )
    parser.add_argument("--pdf", type=str, help="Chemin du fichier PDF d'entrée")
    parser.add_argument("--output", type=str, help="Chemin du fichier Markdown anonymisé de sortie")

    args = parser.parse_args()

    if not args.pdf:
        print("Usage: python pipeline.py --pdf <chemin_pdf> [--output <chemin_markdown>]")
        sys.exit(1)

    try:
        result = process_pdf_pipeline(args.pdf, args.output)
        if not args.output:
            print("\n--- TEXTE ANONYMISÉ ---\n")
            print(result)
    except FileNotFoundError as fnf_err:
        logger.error(fnf_err)
        sys.exit(2)
    except Exception as err:
        logger.critical(f"Échec de l'exécution du pipeline : {err}")
        sys.exit(3)
