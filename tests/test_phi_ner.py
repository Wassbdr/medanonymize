from __future__ import annotations

import re

import pytest

from medanonymize import phi_ner, pipeline
from medanonymize.cli import main
from medanonymize.phi_ner import GlinerNER, guarded_ner_spans, union_with_rules
from medanonymize.spans import PhiSpan


@pytest.mark.parametrize(("text", "value"), [
    ("Maladie de Charcot", "Charcot"),
    ("Score de Wells à 2", "Wells à 2"),
    ("Babinski", "Babinski"),
    ("Cortivex 20 mg et Inexium 20 mg", "Inexium 20 mg"),
    ("Traitement : Cortivex 20 mg", "Cortivex"),
    ("TA : 12/8 ; MMS 26/30", "12/8"),
    ("Suivi à J+5 et H+48", "H+48"),
    ("Revu à J0", "J0"),
    ("Patiente de 64 ans", "64 ans"),
    ("Sortie à domicile", "domicile"),
    ("Petit épanchement", "Petit"),
    ("Parkinson stable", "Parkinson"),
])
def test_guard_drops_spans_overlapping_clinical_context(text, value):
    index = text.index(value)
    prediction = PhiSpan(index, index + len(value), "NOM", "fake")
    assert guarded_ner_spans(text, lambda _: [prediction], []) == []


def test_guard_keeps_dates_and_names_but_not_numeric_or_id_spans():
    text = "Charcot est revenu le 7 mars avec élise, dossier PJ123456 et code 42."

    def span(value, label):
        start = text.index(value)
        return PhiSpan(start, start + len(value), label)

    accepted = [span("Charcot", "NOM"), span("7 mars", "DATE"), span("élise", "PRENOM")]
    rejected = [span("PJ123456", "NOM"), span("42", "ADRESSE")]
    assert guarded_ner_spans(text, lambda _: accepted + rejected, []) == accepted
    assert guarded_ner_spans(text, lambda _: accepted, [accepted[1]]) == [accepted[0], accepted[2]]
    assert guarded_ner_spans("", lambda _: [], []) == []
    assert guarded_ner_spans(text, lambda _: [PhiSpan(-1, 3, "NOM")], []) == []


class FakeModel:
    def inference(self, texts, labels, **kwargs):
        return [
            [{"start": m.start(), "end": m.end(), "label": "person"}
             for m in re.finditer("Élise Faucon", chunk)]
            for chunk in texts
        ]


def test_union_preserves_rule_tags_and_covers_both_ends_of_ner_span():
    rule = PhiSpan(3, 6, "VILLE")
    addition = PhiSpan(0, 10, "ADRESSE", "gliner")
    assert union_with_rules([rule], [addition]) == [
        PhiSpan(0, 3, "ADRESSE", "gliner"), rule, PhiSpan(6, 10, "ADRESSE", "gliner"),
    ]


def test_chunking_reassembles_offsets_and_deduplicates(monkeypatch):
    monkeypatch.setattr(phi_ner, "CHUNK_CHARS", 60)
    monkeypatch.setattr(phi_ner, "OVERLAP_CHARS", 22)
    text = "mot " * 11 + "Élise Faucon " + "mot " * 27 + "Élise Faucon"
    spans = GlinerNER(FakeModel())(text)
    assert [(s.start, s.end) for s in spans] == [
        m.span() for m in re.finditer("Élise Faucon", text)
    ]
    assert GlinerNER(FakeModel())(" \n ") == []


def test_rules_ner_explicit_mode_adds_spans_and_keeps_rules(monkeypatch):
    model = GlinerNER(FakeModel())
    monkeypatch.setattr(pipeline, "load_ner", lambda: model)
    assert pipeline.select_detection_mode("rules+ner") == ("rules+ner", model)
    text = "Le courrier cite Élise Faucon. IPP : A12345678."
    assert pipeline.anonymize_text(text, model) == "Le courrier cite <NOM_1>. IPP : <IPP>."
    monkeypatch.setattr(pipeline, "find_spec", lambda _: None)
    assert pipeline.select_detection_mode("auto") == ("rules", None)


def test_missing_local_model_is_an_explicit_cli_error(pdf_factory, monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("MEDANONYMIZE_HOME", str(tmp_path))
    source = pdf_factory("Le courrier cite Élise Faucon. Son médecin décide de poursuivre le suivi.")
    dest = tmp_path / "out.txt"
    assert main([str(source), "--mode", "rules+ner", "-o", str(dest)]) == 4
    assert "download-ner" in caplog.text
    assert not dest.exists()
