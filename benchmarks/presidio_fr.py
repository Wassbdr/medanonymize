"""French recognizers for the Presidio comparison, from the local presidio-fr-recognizers pack."""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import presidio_fr_recognizers
except ModuleNotFoundError:  # run from a clone without `make bench-setup`
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "presidio-fr-recognizers"))
    import presidio_fr_recognizers

french_spans = presidio_fr_recognizers.french_spans
valid_nir = presidio_fr_recognizers.valid_nir


def french_recognizer():
    return presidio_fr_recognizers.FrenchRecognizer(name="FrenchFormats")
