"""Local token-classification model trained on synthetic text (see `training/`)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from medanonymize.errors import ModelUnavailableError
from medanonymize.phi_model import user_model_dir
from medanonymize.spans import PhiSpan

MODEL_FILES = ("config.json", "model.safetensors", "tokenizer.json")
MAX_TOKENS = 384
STRIDE = 96
DEFAULT_THRESHOLD = 0.5


def user_tagger_dir() -> Path:
    if custom := os.environ.get("MEDANONYMIZE_TAGGER"):
        return Path(custom)
    return user_model_dir().with_name("medanonymize-tagger")


def tagger_is_installed(path: Path | None = None) -> bool:
    path = path or user_tagger_dir()
    return all((path / name).is_file() for name in MODEL_FILES)


@dataclass
class Tagger:
    model: object
    tokenizer: object
    threshold: float = DEFAULT_THRESHOLD

    def __call__(self, text: str) -> list[PhiSpan]:
        import torch

        if not text.strip():
            return []
        batch = self.tokenizer(  # type: ignore[operator]
            text, return_offsets_mapping=True, truncation=True, max_length=MAX_TOKENS,
            stride=STRIDE, return_overflowing_tokens=True, padding=True, return_tensors="pt")
        labels = self.model.config.id2label  # type: ignore[attr-defined]
        with torch.inference_mode():
            logits = torch.cat([
                self.model(input_ids=batch["input_ids"][i:i + 8],  # type: ignore[operator]
                           attention_mask=batch["attention_mask"][i:i + 8]).logits
                for i in range(0, len(batch["input_ids"]), 8)])
        probabilities = logits.softmax(-1)
        # One label per character: the most confident prediction among overlapping windows.
        best: dict[int, tuple[float, str]] = {}
        for window, offsets in enumerate(batch["offset_mapping"].tolist()):
            outside = probabilities[window, :, 0].tolist()
            scores, tags = probabilities[window, :, 1:].max(-1)
            for position, (start, end) in enumerate(offsets):
                if end <= start or 1.0 - outside[position] < self.threshold:
                    continue
                label = labels[int(tags[position]) + 1].split("-", 1)[1]
                score = float(scores[position])
                for char in range(start, end):
                    if char not in best or best[char][0] < score:
                        best[char] = (score, label)
        spans: list[PhiSpan] = []
        start = previous = -1
        current = ""
        for char in sorted(best):
            label = best[char][1]
            joined = previous >= 0 and label == current and not text[previous + 1:char].strip(" \t")
            if not joined:
                if start >= 0:
                    spans.append(_span(text, start, previous + 1, current))
                start, current = char, label
            previous = char
        if start >= 0:
            spans.append(_span(text, start, previous + 1, current))
        return [span for span in spans if span.end > span.start]


def _span(text: str, start: int, end: int, label: str) -> PhiSpan:
    """Extend to the whole word and drop surrounding blanks and punctuation."""
    while start > 0 and text[start - 1].isalnum() and text[start].isalnum():
        start -= 1
    while end < len(text) and text[end].isalnum() and text[end - 1].isalnum():
        end += 1
    while start < end and text[start] in " \t\n,;:|":
        start += 1
    while end > start and text[end - 1] in " \t\n,;:|":
        end -= 1
    return PhiSpan(start, end, label, source="tagger")


def load_tagger(*, threshold: float = DEFAULT_THRESHOLD, path: Path | None = None) -> Tagger:
    path = path or user_tagger_dir()
    if not tagger_is_installed(path):
        raise ModelUnavailableError(
            f"Modèle local absent de {path}. Construisez-le avec `python -m training.train`.")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        from transformers import AutoModelForTokenClassification, AutoTokenizer
    except ImportError as exc:
        raise ModelUnavailableError("Installez l'extra medanonymize[ner] pour utiliser le modèle.") from exc
    try:
        tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
        model = AutoModelForTokenClassification.from_pretrained(path, local_files_only=True)
    except Exception as exc:
        raise ModelUnavailableError(f"Modèle local illisible dans {path}.") from exc
    model.eval()
    return Tagger(model, tokenizer, threshold)
