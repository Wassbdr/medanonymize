#!/usr/bin/env python3
"""Écrire `showcase/showcase.json` à partir de `benchmark/results.json`."""

from __future__ import annotations

import json
import sys

from common import ROOT, SEED

HERE = ROOT / "showcase"


def pct(x: float) -> str:
    return f"{100 * x:.1f} %"


def main() -> int:
    results = json.loads((ROOT / "benchmark" / "results.json").read_text(encoding="utf-8"))
    setup = results["setup"]
    rules = results["modes"]["rules"]
    t, s = rules["texte"], rules["scan"]
    base = (f"{setup['documents']} CR fictifs générés (graine {SEED}), mode règles, dates=tag, "
            f"CPU {setup['cpu']}, sans GPU")
    cmd = "python scripts/benchmark.py --mode rules"
    data = {
        "slug": "classify_extract",
        "title": "MedAnonymize",
        "tagline": "Extraction et pseudonymisation locales de comptes rendus médicaux PDF "
                   "en français, OCR compris, avec relecture dans une interface web.",
        "problem": "Les équipes data hospitalières doivent réutiliser des comptes rendus "
                   "médicaux sans exposer l'identité des patients. Les PDF mêlent en-têtes "
                   "administratifs, scans et texte libre, et les envoyer à un service en "
                   "ligne pour les traiter n'est pas une option.",
        "approach": "Le corps clinique est extrait du PDF (OCR Tesseract pour les scans) et "
                    "les en-têtes administratifs sont écartés. Des règles couvrent les "
                    "identifiants structurés (IPP, NDA, NIR, RPPS, IBAN, coordonnées) ; le "
                    "modèle AP-HP eds-pseudo, téléchargé par l'utilisateur, couvre les noms en "
                    "texte libre. Les empans qui se chevauchent sont fusionnés (le plus long "
                    "gagne), puis l'utilisateur corrige à la main avant d'exporter.",
        "stack": ["Python", "FastAPI", "PyMuPDF", "Tesseract OCR", "EDS-NLP / spaCy",
                  "eds-pseudo (AP-HP)", "JavaScript", "Playwright", "PyInstaller"],
        "demo": {
            "gif": "showcase/demo.gif",
            "mp4": "showcase/demo.mp4",
            "poster": "showcase/poster.png",
            "kind": "replay",
            "caption": "Enregistrement Playwright d'une exécution réelle de l'interface locale "
                       "(mode règles, CR fictif) : dépôt du PDF, balises posées, correction "
                       "manuelle d'une ville manquée, export Markdown.",
        },
        "reproduce": [
            "pip install '.[showcase]' && playwright install chromium",
            "bash showcase/make_showcase.sh",
            "medanonymize compte_rendu.pdf -o sortie.txt --mode rules",
        ],
        "results": [
            {"label": "Rappel des identifiants, PDF texte", "value": pct(t["recall"]),
             "command": cmd, "setup": base},
            {"label": "Rappel des identifiants, PDF scanné (OCR)", "value": pct(s["recall"]),
             "command": cmd, "setup": base + f", scan 200 dpi, Tesseract {setup['tesseract']}"},
            {"label": "Précision, PDF texte", "value": pct(t["precision"]),
             "command": cmd, "setup": base},
            {"label": "Termes cliniques sur-masqués",
             "value": f"{len(t['over_masked'])} / {t['keep_total']}",
             "command": cmd, "setup": base},
            {"label": "Identifiants distincts encore lisibles (texte)",
             "value": f"{len(t['leaks'])} / {t['entities_total']}",
             "command": cmd, "setup": base},
            {"label": "Temps par CR (texte / scan)",
             "value": f"{t['seconds_per_doc']:.2f} s / {s['seconds_per_doc']:.2f} s",
             "command": cmd, "setup": base},
        ],
        "limits": [
            "Pseudonymisation, pas anonymisation : la sortie reste une donnée de santé (RGPD).",
            "En mode règles seules, les villes citées hors adresse et les noms sans civilité "
            "peuvent passer ; le modèle eds-pseudo (accès Hugging Face requis) réduit ce risque.",
            "Mode modèle non mesuré sur le benchmark : poids protégés, non disponibles ici.",
            "Benchmark sur documents fictifs générés : ne prédit pas la performance sur de "
            "vrais comptes rendus.",
            "Signatures, tampons et images ne sont pas analysés.",
        ],
        "role": "TODO",
        "repo": "https://github.com/Wassbdr/classify_extract",
    }
    (HERE / "showcase.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Fiche : {HERE / 'showcase.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
