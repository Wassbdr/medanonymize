#!/usr/bin/env python3
"""
Mesure du rappel de pseudonymisation sur le corpus annoté.

    python scripts/eval.py              # règles seules
    python scripts/eval.py --model      # règles + modèle eds-pseudo

Le rappel affiché est celui du corpus synthétique de `tests/corpus.py`, pas une
garantie sur des documents réels : il sert à détecter les régressions et à donner un
ordre de grandeur honnête, pas à certifier l'anonymat.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.corpus import CASES, rules_only_cases  # noqa: E402
from tests.metrics import evaluate, recall  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rappel de pseudonymisation par cas.")
    parser.add_argument(
        "--model", action="store_true", help="Inclure le modèle eds-pseudo (téléchargement)"
    )
    parser.add_argument(
        "--date-mode",
        choices=("keep", "tag", "shift"),
        default="tag",
        help="Politique de dates pour la mesure (défaut : tag, pour évaluer la détection)",
    )
    parser.add_argument("--markdown", action="store_true", help="Sortie en tableau Markdown")
    args = parser.parse_args(argv)

    nlp = None
    if args.model:
        from medanonymize.phi_model import load_model

        nlp = load_model()

    cases = CASES if args.model else rules_only_cases()
    reports = evaluate(cases, nlp, args.date_mode)

    if args.markdown:
        print("| Cas | Détectées | Attendues | Fuites | Contenu détruit |")
        print("| --- | ---: | ---: | --- | --- |")
        for report in reports:
            print(
                f"| {report.case} | {report.caught} | {report.expected} | "
                f"{', '.join(report.leaked) or '—'} | "
                f"{', '.join(report.destroyed) or '—'} |"
            )
    else:
        width = max(len(r.case) for r in reports)
        for report in reports:
            status = "OK  " if report.ok else "FAIL"
            print(f"{status} {report.case:<{width}}  {report.caught}/{report.expected}")
            if report.leaked:
                print(f"       fuites : {', '.join(report.leaked)}")
            if report.destroyed:
                print(f"       détruit : {', '.join(report.destroyed)}")

    score = recall(reports)
    moteur = "règles + modèle" if args.model else "règles seules"
    print(f"\nRappel ({moteur}, dates={args.date_mode}) : {score:.1%}")
    print(f"Cas sans défaut : {sum(1 for r in reports if r.ok)}/{len(reports)}")

    return 0 if all(r.ok for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
