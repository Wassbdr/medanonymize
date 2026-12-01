"""Local tagger: label alignment for training and span decoding, without model weights."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from medanonymize.errors import ModelUnavailableError
from medanonymize.phi_ner import guarded_ner_spans
from medanonymize.phi_tagger import Tagger, load_tagger, tagger_is_installed
from medanonymize.spans import PhiSpan

torch = pytest.importorskip("torch")


class WordTokenizer:
    """One token per blank-separated word, as a fast tokenizer would return it."""

    def __call__(self, text, **_):
        offsets, cursor = [(0, 0)], 0
        for word in text.split():
            start = text.index(word, cursor)
            cursor = start + len(word)
            offsets.append((start, cursor))
        offsets.append((0, 0))
        return {"input_ids": torch.zeros((1, len(offsets)), dtype=torch.long),
                "attention_mask": torch.ones((1, len(offsets)), dtype=torch.long),
                "offset_mapping": torch.tensor([offsets])}


class FixedModel:
    config = SimpleNamespace(id2label={0: "O", 1: "B-NOM", 2: "I-NOM", 3: "B-IPP", 4: "I-IPP"})

    def __init__(self, tags):
        self.tags = tags

    def __call__(self, input_ids, attention_mask):
        logits = torch.full((1, input_ids.shape[1], 5), -10.0)
        for position, tag in enumerate([0, *self.tags, 0]):
            logits[0, position, tag] = 10.0
        return SimpleNamespace(logits=logits)


def test_adjacent_tokens_of_one_label_form_one_span():
    text = "Vu par Anne Lemoine, dossier 12345678 ce jour"
    tagger = Tagger(FixedModel([0, 0, 1, 2, 0, 3, 0, 0]), WordTokenizer())
    assert [(text[s.start:s.end], s.label) for s in tagger(text)] == [
        ("Anne Lemoine", "NOM"), ("12345678", "IPP")]


def test_guards_drop_a_clinical_term_and_keep_a_number():
    text = "Maladie de Crohn, dossier 12345678"
    proposed = [PhiSpan(11, 16, "NOM", source="tagger"), PhiSpan(26, 34, "IPP", source="tagger")]
    kept = guarded_ner_spans(text, lambda _: proposed, [], numeric=True)
    assert [(text[s.start:s.end]) for s in kept] == ["12345678"]


def test_missing_weights_are_reported(tmp_path):
    assert not tagger_is_installed(tmp_path)
    with pytest.raises(ModelUnavailableError):
        load_tagger(path=tmp_path)


def test_training_labels_follow_entity_offsets():
    from training.data import Sample
    from training.train import TAGS, encode

    class Tokenizer:
        def __call__(self, text, **_):
            offsets = WordTokenizer()(text)["offset_mapping"][0].tolist()
            return {"input_ids": [[0] * len(offsets)], "offset_mapping": [offsets]}

    sample = Sample("Mme Anne Lemoine vue", [(4, 16, "NOM")], "test")
    row = encode([sample], Tokenizer())[0]
    assert [TAGS[tag] if tag >= 0 else None for tag in row["labels"]] == [
        None, "O", "B-NOM", "I-NOM", "O", None]


def test_guards_drop_an_eponym_misread_by_ocr_and_a_short_number():
    text = "städe de Hoëehn et Yahr. VS102MM"
    proposed = [PhiSpan(9, 15, "NOM", source="tagger"), PhiSpan(19, 23, "NOM", source="tagger"),
                PhiSpan(25, 32, "IPP", source="tagger")]
    assert guarded_ner_spans(text, lambda _: proposed, [], numeric=True) == []


def test_guards_keep_a_disease_name_after_a_misread_word():
    text = "Diagnostic : iymphome de Hodgkin. Epouse de Mme Raynaud."
    proposed = [PhiSpan(25, 32, "NOM", source="tagger"), PhiSpan(48, 55, "NOM", source="tagger")]
    kept = guarded_ner_spans(text, lambda _: proposed, [], numeric=True)
    assert [text[s.start:s.end] for s in kept] == ["Raynaud"]
