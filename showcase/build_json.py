#!/usr/bin/env python3
"""Écrire la fiche à partir de la comparaison sur PDF fictifs."""

from __future__ import annotations

import json
import sys

from common import (
    EXISTING_COMMAND,
    HARD_COMMAND,
    INDEPENDENT_COMMAND,
    NER,
    ROOT,
    RULES,
    TAGGER,
)

HERE = ROOT / "showcase"


def recall(result: dict) -> str:
    return f"{100 * sum(result['caught'].values()) / sum(result['gold'].values()):.1f} %"


def main() -> int:
    hard = json.loads((ROOT / "benchmarks" / "hard" / "results.json").read_text(encoding="utf-8"))
    heldout = hard["splits"]["heldout"]
    letter = heldout["variants"]["text/letter"]
    hard_setup = (f"{letter[RULES]['docs']} lettres fictives, jeu difficile de test, graine "
                  f"{heldout['seed']}, CPU {hard['setup']['cpu']}, sans GPU")
    independent = json.loads(
        (ROOT / "benchmarks" / "independent" / "results.json").read_text(encoding="utf-8"))
    independent_setup = (f"{independent['snippets']} extraits fictifs écrits et annotés par les "
                         "auteurs d'eds-pseudo, partie de test du découpage à graine fixe, "
                         f"CPU {hard['setup']['cpu']}, sans GPU")
    results = json.loads((ROOT / "benchmarks" / "results.json").read_text(encoding="utf-8"))
    setup = results["setup"]
    groups = results["groups"]
    t, s = [groups[f"heldout / {variant}"][RULES] for variant in ("text", "scan")]
    base = (f"{t['docs']} CR fictifs par variante du jeu existant de test, graines "
            f"{', '.join(map(str, setup['seeds']))}, mode règles, CPU {setup['cpu']} "
            f"({setup['cores']} vCPU), sans GPU")
    cmd = EXISTING_COMMAND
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
                    "Un classifieur de tokens CamemBERT, entraîné localement sur des textes "
                    "synthétiques, complète les règles. L'interface permet de revoir "
                    "les balises avant l'export Markdown.",
        "stack": ["Python", "FastAPI", "PyMuPDF", "Tesseract OCR", "CamemBERT",
                  "EDS-NLP / spaCy", "eds-pseudo (AP-HP)", "JavaScript", "Playwright", "PyInstaller"],
        "demo": {
            "gif": "showcase/hero.gif",
            "mp4": "showcase/videos/demo.mp4",
            "poster": "showcase/poster.png",
            "kind": "replay",
            "caption": "Lettre scannée fictive dans l'interface locale : balises automatiques, "
                       "nom de famille distingué d'un diagnostic, correction d'un nom à la main.",
        },
        "reproduce": [
            "SKIP_BENCH=1 bash showcase/make_showcase.sh",
            INDEPENDENT_COMMAND,
            HARD_COMMAND,
            EXISTING_COMMAND,
            "medanonymize compte_rendu.pdf -o sortie.txt --mode rules",
        ],
        "results": [
            {"label": "Rappel, partie de test du jeu indépendant (règles + tagger local)",
             "value": recall(independent["systems"][TAGGER]), "command": INDEPENDENT_COMMAND,
             "setup": independent_setup},
            {"label": "Rappel, partie de test du jeu indépendant (règles)",
             "value": recall(independent["systems"][RULES]), "command": INDEPENDENT_COMMAND,
             "setup": independent_setup},
            {"label": "Rappel, lettres texte du jeu difficile de test (règles)",
             "value": recall(letter[RULES]), "command": HARD_COMMAND, "setup": hard_setup},
            {"label": "Rappel, lettres texte du jeu difficile de test (règles + NER)",
             "value": recall(letter[NER]), "command": HARD_COMMAND, "setup": hard_setup},
            {"label": "Rappel des identifiants, PDF texte du jeu existant", "value": recall(t),
             "command": cmd, "setup": base},
            {"label": "Rappel des identifiants, scan du jeu existant (OCR)", "value": recall(s),
             "command": cmd, "setup": base + f", scan 160 dpi, {setup['tesseract']}"},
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
            "eds-pseudo n'a pas été exécuté pour cette comparaison.",
            "Le jeu difficile change de graines, pas de famille de modèles de courrier. "
            "Il ne prédit pas les performances sur de nouveaux courriers.",
            "Les fax restent difficiles : relire chaque document.",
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
