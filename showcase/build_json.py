#!/usr/bin/env python3
"""Écrire la fiche à partir de la comparaison sur PDF fictifs."""

from __future__ import annotations

import json
import sys

from common import ROOT

HERE = ROOT / "showcase"


def recall(result: dict) -> str:
    return f"{100 * sum(result['caught'].values()) / sum(result['gold'].values()):.1f} %"


def main() -> int:
    results = json.loads((ROOT / "benchmarks" / "results.json").read_text(encoding="utf-8"))
    setup = results["setup"]
    groups = results["groups"]
    t, s = [groups[f"main / {variant}"]["MedAnonymize"] for variant in ("text", "scan")]
    base = (f"{t['docs']} CR fictifs par variante du jeu principal, graines "
            f"{', '.join(map(str, setup['seeds']))}, mode règles, CPU {setup['cpu']} "
            f"({setup['cores']} vCPU), sans GPU")
    cmd = "make bench"
    data = {
        "slug": "classify_extract",
        "title": "MedAnonymize",
        "tagline": "Extraction et pseudonymisation locales de comptes rendus médicaux PDF "
                   "en français, OCR compris, avec relecture dans une interface web.",
        "problem": "La réutilisation de comptes rendus médicaux demande de retirer les "
                   "identifiants des patients. Les PDF mêlent en-têtes "
                   "administratifs, scans et texte libre, et les envoyer à un service en "
                   "ligne pour les traiter n'est pas une option.",
        "approach": "L'extraction utilise Tesseract pour les scans. Des règles détectent les "
                    "identifiants structurés, les signataires et les communes en contexte. "
                    "Le modèle AP-HP eds-pseudo est optionnel. L'interface permet de revoir "
                    "les balises avant l'export Markdown.",
        "stack": ["Python", "FastAPI", "PyMuPDF", "Tesseract OCR", "EDS-NLP / spaCy",
                  "eds-pseudo (AP-HP)", "JavaScript", "Playwright", "PyInstaller"],
        "demo": {
            "gif": "showcase/demo.gif",
            "mp4": "showcase/demo.mp4",
            "poster": "showcase/poster.png",
            "kind": "replay",
            "caption": "Dépôt d'un PDF fictif dans l'interface locale, balises automatiques, "
                       "masquage d'un âge pendant la relecture, puis export Markdown.",
        },
        "reproduce": [
            "bash showcase/make_showcase.sh",
            "make bench",
            "medanonymize compte_rendu.pdf -o sortie.txt --mode rules",
        ],
        "results": [
            {"label": "Rappel des identifiants, PDF texte", "value": recall(t),
             "command": cmd, "setup": base},
            {"label": "Rappel des identifiants, PDF scanné (OCR)", "value": recall(s),
             "command": cmd, "setup": base + f", scan 180 dpi, {setup['ocr']}"},
            {"label": "Termes cliniques sur-masqués",
             "value": f"{t['over_masked']} / {t['keep_total']}",
             "command": cmd, "setup": base},
            {"label": "Identifiants structurés alignés non masqués (texte / scan)",
             "value": f"{t['structured_leaks']} / {s['structured_leaks']}",
             "command": cmd, "setup": base},
            {"label": "Temps par CR (texte / scan)",
             "value": " / ".join(f"{(r['extract_seconds'] + r['detect_seconds']) / r['docs']:.2f} s"
                                 for r in (t, s)),
             "command": cmd, "setup": base},
        ],
        "limits": [
            "Pseudonymisation, pas anonymisation : la sortie reste une donnée de santé (RGPD).",
            "En mode règles seules, les noms et les lieux sans contexte identifiable peuvent passer.",
            "Mode modèle non mesuré sur le benchmark : poids protégés, non disponibles ici.",
            "Benchmark sur documents fictifs générés : ne prédit pas la performance sur de "
            "vrais comptes rendus.",
            "Les signatures manuscrites, tampons et images ne sont pas vérifiés.",
        ],
        "role": "Sole developer. Integrates the AP-HP eds-pseudo model (not trained by me) "
                "with my own rule layer, review UI, benchmark and packaging.",
        "repo": "https://github.com/Wassbdr/classify_extract",
    }
    (HERE / "showcase.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Fiche : {HERE / 'showcase.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
