import pytest

presidio = pytest.importorskip("presidio_analyzer")

from presidio_fr_recognizers import (  # noqa: E402
    ENTITIES,
    RECOGNIZERS,
    FrDateRecognizer,
    FrenchRecognizer,
    FrNirRecognizer,
    add_french_recognizers,
    french_recognizers,
)

TEXT = ("Mme L. Morel, IPP 1234567890, née le 3 mars 1958, vit à Quimper. "
        "Tél. 01 23 45 67 89. TA 120/80 mmHg.")


def hits(results, text=TEXT):
    return {(r.entity_type, text[r.start:r.end]) for r in results}


def test_groups_cover_every_entity_exactly_once():
    grouped = [entity for cls in RECOGNIZERS for entity in cls.ENTITIES]
    assert sorted(grouped) == sorted(ENTITIES)


def test_grouped_recognizers_match_the_single_recognizer():
    single = hits(FrenchRecognizer().analyze(TEXT, list(ENTITIES)))
    grouped = set()
    for recognizer in french_recognizers():
        grouped |= hits(recognizer.analyze(TEXT, list(ENTITIES)))
    assert grouped == single
    assert {("FR_PERSON", "L. Morel"), ("FR_IPP", "1234567890"), ("FR_DATE_TEXT", "3 mars 1958"),
            ("LOCATION", "Quimper"), ("FR_PHONE", "01 23 45 67 89")} <= single


def test_recognizer_only_reports_requested_entities():
    recognizer = FrDateRecognizer()
    assert hits(recognizer.analyze(TEXT, ["FR_DATE_TEXT"])) == {("FR_DATE_TEXT", "3 mars 1958")}
    assert recognizer.analyze(TEXT, ["FR_PHONE"]) == []
    assert FrNirRecognizer(score=0.4).score == 0.4


def test_registry_and_analyzer_engine_without_an_nlp_model():
    from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
    from presidio_analyzer.nlp_engine import NlpArtifacts, NlpEngine

    class NoModel(NlpEngine):
        def load(self): ...
        def is_loaded(self): return True
        def process_text(self, text, language):
            return NlpArtifacts([], [], [], [], None, language)
        def process_batch(self, texts, language, **kwargs):
            return ((text, self.process_text(text, language)) for text in texts)
        def is_stopword(self, word, language): return False
        def is_punct(self, word, language): return False
        def get_supported_entities(self): return []
        def get_supported_languages(self): return ["fr"]

    registry = RecognizerRegistry(supported_languages=["fr"])
    add_french_recognizers(registry)
    assert {r.name for r in registry.recognizers} == {cls.__name__ for cls in RECOGNIZERS}
    engine = AnalyzerEngine(registry=registry, nlp_engine=NoModel(), supported_languages=["fr"])
    results = engine.analyze(text=TEXT, language="fr")
    assert {("FR_IPP", "1234567890"), ("LOCATION", "Quimper")} <= hits(results)
    assert all(r.score == 0.85 for r in results)
    assert not engine.analyze(text="TA 120/80 mmHg, EVA 7/10.", language="fr")
