"""Éléments partagés par les scripts de `showcase/` : le CR fictif de la démo."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SEED = 2026
DEMO_INDEX = 0


def demo_report():
    from medanonymize.synthetic import generate_reports

    return generate_reports(DEMO_INDEX + 1, SEED)[DEMO_INDEX]


def demo_pdf(path: Path) -> Path:
    from medanonymize.synthetic import write_text_pdf

    return write_text_pdf(demo_report(), path)
