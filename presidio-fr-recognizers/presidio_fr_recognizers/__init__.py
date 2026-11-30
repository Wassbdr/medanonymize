"""French identifier recognizers for Microsoft Presidio.

`patterns` works without Presidio installed; the recognizer classes are loaded
on first access so that importing this package does not require it.
"""

from .patterns import ENTITIES, french_spans, valid_nir

__version__ = "0.1.0"
_RECOGNIZER_NAMES = {
    "DEFAULT_SCORE", "RECOGNIZERS", "FrenchRecognizer", "FrNirRecognizer",
    "FrHealthIdRecognizer", "FrPhoneRecognizer", "FrDateRecognizer", "FrContactRecognizer",
    "FrAddressRecognizer", "FrPersonRecognizer", "french_recognizers", "add_french_recognizers",
}
__all__ = ["ENTITIES", "french_spans", "valid_nir", *sorted(_RECOGNIZER_NAMES)]


def __getattr__(name: str):
    if name in _RECOGNIZER_NAMES:
        from . import recognizers

        return getattr(recognizers, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
