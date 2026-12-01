"""Éléments partagés par les scripts de `showcase/` : le CR fictif de la démo."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SEED = 2026
DEMO_INDEX = 0
HARD_COMMAND = 'OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 make bench-hard BENCH_HARD_FLAGS="--all-systems --jobs 5"'
EXISTING_COMMAND = 'OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 make bench BENCH_FLAGS="--all-systems --jobs 3"'
RULES = "MedAnonymize rules"
NER = "MedAnonymize rules+NER"
TAGGER = "MedAnonymize rules+tagger"
INDEPENDENT_COMMAND = "python -m benchmarks.independent --all-systems --split heldout"


def demo_report():
    from medanonymize.synthetic import generate_reports

    return generate_reports(DEMO_INDEX + 1, SEED)[DEMO_INDEX]


def demo_pdf(path: Path) -> Path:
    from medanonymize.synthetic import write_text_pdf

    return write_text_pdf(demo_report(), path)
