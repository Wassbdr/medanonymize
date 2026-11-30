"""Presidio recognizers for French identifiers, grouped by kind of data."""

from __future__ import annotations

from functools import lru_cache

from presidio_analyzer import EntityRecognizer, RecognizerResult

from .patterns import ENTITIES, _gazetteer, french_spans

DEFAULT_SCORE = 0.85


@lru_cache(maxsize=4)
def _spans(text: str) -> tuple[tuple[str, int, int], ...]:
    # Presidio calls each recognizer in turn on the same text.
    return tuple(french_spans(text))


class FrenchRecognizer(EntityRecognizer):
    """Report the French formats listed in `ENTITIES`, or in a subclass, as Presidio results."""

    ENTITIES: tuple[str, ...] = ENTITIES
    CONTEXT: tuple[str, ...] = ()

    def __init__(self, supported_entities: list[str] | None = None, *, name: str | None = None,
                 supported_language: str = "fr", score: float = DEFAULT_SCORE,
                 context: list[str] | None = None) -> None:
        self.score = score
        super().__init__(
            supported_entities=list(supported_entities or self.ENTITIES),
            name=name or type(self).__name__, supported_language=supported_language,
            context=list(context or self.CONTEXT),
        )

    def load(self) -> None:
        if "LOCATION" in self.supported_entities:
            _gazetteer()

    def analyze(self, text, entities, nlp_artifacts=None):
        wanted = set(self.supported_entities) & set(entities)
        return [
            RecognizerResult(entity_type=label, start=start, end=end, score=self.score)
            for label, start, end in _spans(text) if label in wanted
        ]


class FrNirRecognizer(FrenchRecognizer):
    """Social security number (NIR), accepted only when its control key is valid."""

    ENTITIES = ("FR_NIR",)
    CONTEXT = ("nir", "sécurité sociale", "ins")


class FrHealthIdRecognizer(FrenchRecognizer):
    """Patient, stay, practitioner and facility numbers introduced by their usual cue."""

    ENTITIES = ("FR_IPP", "FR_NDA", "FR_RPPS", "FR_ADELI", "FR_FINESS", "FR_ID", "FR_ROOM")
    CONTEXT = ("ipp", "nda", "séjour", "dossier", "rpps", "adeli", "finess", "chambre")


class FrPhoneRecognizer(FrenchRecognizer):
    """French phone numbers with optional extension, and cued short numbers."""

    ENTITIES = ("FR_PHONE", "FR_SHORT_PHONE")
    CONTEXT = ("téléphone", "tél", "portable", "fax", "poste")


class FrDateRecognizer(FrenchRecognizer):
    """Numeric, written and ISO dates; blood pressure and score fractions are skipped."""

    ENTITIES = ("FR_DATE_NUM", "FR_DATE_TEXT", "FR_DATE_ISO")
    CONTEXT = ("date", "né", "née", "naissance", "le")


class FrContactRecognizer(FrenchRecognizer):
    """E-mail addresses, including `[at]` and `[dot]` spellings, URLs and number plates."""

    ENTITIES = ("FR_EMAIL", "FR_URL", "FR_PLATE")
    CONTEXT = ("courriel", "mail", "site", "immatriculation")


class FrAddressRecognizer(FrenchRecognizer):
    """Street addresses, postcodes and commune names from the bundled INSEE list."""

    ENTITIES = ("FR_ADDRESS", "FR_POSTCODE", "LOCATION")
    CONTEXT = ("adresse", "domicile", "habite", "code postal", "commune")


class FrPersonRecognizer(FrenchRecognizer):
    """Names introduced by a civility or a form label, and the civility itself."""

    ENTITIES = ("FR_CIVILITY", "FR_PERSON")
    CONTEXT = ("nom", "prénom", "patient", "patiente")


RECOGNIZERS: tuple[type[FrenchRecognizer], ...] = (
    FrNirRecognizer, FrHealthIdRecognizer, FrPhoneRecognizer, FrDateRecognizer,
    FrContactRecognizer, FrAddressRecognizer, FrPersonRecognizer,
)


def french_recognizers(*, supported_language: str = "fr",
                       score: float = DEFAULT_SCORE) -> list[FrenchRecognizer]:
    """One instance of each grouped recognizer."""
    return [cls(supported_language=supported_language, score=score) for cls in RECOGNIZERS]


def add_french_recognizers(registry, *, supported_language: str = "fr",
                           score: float = DEFAULT_SCORE) -> None:
    """Add every grouped recognizer to a Presidio `RecognizerRegistry`."""
    for recognizer in french_recognizers(supported_language=supported_language, score=score):
        registry.add_recognizer(recognizer)
