"""GLiNER local et filtrage des empans proposés."""

from __future__ import annotations

import json
import os
import re
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from medanonymize.errors import ModelUnavailableError
from medanonymize.phi_model import user_model_dir
from medanonymize.spans import PhiSpan

MODEL_ID = "urchade/gliner_multi_pii-v1"
MODEL_REVISION = "1fcf13e85f4eef5394e1fcd406cf2ca9ea82351d"
ENCODER_ID = "microsoft/mdeberta-v3-base"
ENCODER_REVISION = "a0484667b22365f84929a935b5e50a51f71f159d"
ENCODER_FILES = ("config.json", "tokenizer_config.json", "spm.model")
MODEL_FILES = ("gliner_config.json", "pytorch_model.bin")
LABELS = {
    "person": "NOM", "first name": "PRENOM", "last name": "NOM",
    "city": "VILLE", "address": "ADRESSE", "date": "DATE", "hospital": "HOPITAL",
    "organization": "HOPITAL", "profession": "PROFESSION", "url": "URL", "email": "MAIL",
}
DEFAULT_THRESHOLD = 0.5
RAW_DEFAULT_THRESHOLD = 0.5
CHUNK_CHARS = 1024
OVERLAP_CHARS = 150

Detection = Callable[[str], list[PhiSpan]]


def user_ner_dir() -> Path:
    return user_model_dir().with_name("gliner-multi-pii-v1")


def ner_is_installed(path: Path | None = None) -> bool:
    path = path or user_ner_dir()
    return all((path / name).is_file() for name in (*MODEL_FILES, *ENCODER_FILES))


def download_ner() -> Path:
    path = user_ner_dir()
    try:
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        raise ModelUnavailableError("Installez d'abord l'extra medanonymize[ner].") from exc
    try:
        path.mkdir(parents=True, exist_ok=True)
        snapshot_download(MODEL_ID, revision=MODEL_REVISION, local_dir=path,
                          allow_patterns=list(MODEL_FILES), token=False)
        snapshot_download(ENCODER_ID, revision=ENCODER_REVISION, local_dir=path,
                          allow_patterns=list(ENCODER_FILES), token=False)
        config_path = path / "gliner_config.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config["encoder_config"] = json.loads((path / "config.json").read_text(encoding="utf-8"))
        temporary = config_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        temporary.replace(config_path)
    except Exception as exc:
        raise ModelUnavailableError(f"Téléchargement du modèle public {MODEL_ID} impossible.") from exc
    return path


def _chunks(text: str) -> Iterable[tuple[int, str]]:
    start = 0
    while start < len(text):
        end = min(start + CHUNK_CHARS, len(text))
        if end < len(text):
            split = max(text.rfind(" ", end - OVERLAP_CHARS, end),
                        text.rfind("\n", end - OVERLAP_CHARS, end))
            if split > start:
                end = split
        if text[start:end].strip():
            yield start, text[start:end]
        if end == len(text):
            break
        next_start = end - OVERLAP_CHARS
        while next_start < end and not text[next_start].isspace():
            next_start += 1
        start = next_start


@dataclass
class GlinerNER:
    model: object
    threshold: float = DEFAULT_THRESHOLD

    def __call__(self, text: str) -> list[PhiSpan]:
        chunks = list(_chunks(text))
        if not chunks:
            return []
        predictions = self.model.inference(  # type: ignore[attr-defined]
            [chunk for _, chunk in chunks], list(LABELS), threshold=self.threshold, batch_size=4,
        )
        spans: set[PhiSpan] = set()
        for (offset, chunk), group in zip(chunks, predictions, strict=True):
            for entity in group:
                start, end = entity["start"], entity["end"]
                label = LABELS.get(entity["label"])
                if label and 0 <= start < end <= len(chunk):
                    spans.add(PhiSpan(offset + start, offset + end, label, source="gliner"))
        return sorted(spans)


def load_ner(*, threshold: float = DEFAULT_THRESHOLD) -> GlinerNER:
    path = user_ner_dir()
    if not ner_is_installed(path):
        raise ModelUnavailableError("Modèle NER local absent. Lancez `medanonymize download-ner`.")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        from gliner import GLiNER
    except ImportError as exc:
        raise ModelUnavailableError("Installez l'extra medanonymize[ner] pour utiliser le modèle NER.") from exc
    try:
        model = GLiNER.from_pretrained(path, local_files_only=True, map_location="cpu")
    except Exception as exc:
        raise ModelUnavailableError(
            "Modèle NER local illisible. Relancez `medanonymize download-ner`."
        ) from exc
    return GlinerNER(model, threshold)


RE_HARD_IDENTIFIER = re.compile(r"[\w.+/()-]+", re.ASCII)


#: Étiquettes d'identifiant qu'un modèle ne peut poser que sur une valeur d'au moins cinq
#: chiffres : en deçà, c'est le plus souvent une mesure lue de travers par l'OCR.
MODEL_IDENTIFIERS = frozenset({"IPP", "NDA", "SECU", "ID_PRO"})
#: Nom propre qui suit un terme clinique (« maladie de X », « stade de X et Y ») : éponyme.
RE_EPONYM_BEFORE = re.compile(
    r"(?i)\b(?:maladie|syndrome|signe|score|test|methode|echelle|manoeuvre|lymphome|tumeur|"
    r"stade|classification|criteres|reaction)[ \t]+(?:de[ \t]+|d['’])"
    r"(?:[^\W\d_]+(?:-[^\W\d_]+)*[ \t]+et[ \t]+)?$"
)

def _unaccented(value: str) -> str:
    folded = unicodedata.normalize("NFD", value.replace("œ", "oe").replace("Œ", "OE"))
    return "".join(char for char in folded if not unicodedata.combining(char))


def guarded_ner_spans(
    text: str, detect: Detection, rules: list[PhiSpan], *, numeric: bool = False,
) -> list[PhiSpan]:
    """Spans of a model that the clinical guards and the rules do not contradict.

    `numeric` keeps identifiers, phone numbers and postcodes proposed by a model trained
    on them; GLiNER is only trusted for values that contain letters.
    """
    from medanonymize.clinical_guards import (
        RE_PARTICLE_BEFORE,
        SURNAME_EPONYMS,
        protected_clinical_spans,
    )

    protected = list(protected_clinical_spans(text))
    authoritative = {
        "IPP", "NDA", "SECU", "CHAMBRE", "ID_PRO", "ID_ASSURANCE",
        "TEL", "IBAN", "PLAQUE", "ZIP", "DATE", "DATE_NAISSANCE",
    }
    result = []
    for span in detect(text):
        if not 0 <= span.start < span.end <= len(text):
            continue
        if any(start < span.end and span.start < end for start, end in protected):
            continue
        if any(rule.start < span.end and span.start < rule.end and rule.label in authoritative
               for rule in rules):
            continue
        value = text[span.start:span.end].strip()
        if numeric:
            if not any(char.isalnum() for char in value):
                continue
            if span.label in MODEL_IDENTIFIERS and sum(c.isdigit() for c in value) < 5:
                continue
            if span.label == "NOM" and RE_EPONYM_BEFORE.search(_unaccented(text[:span.start])):
                continue
            if (span.label == "NOM" and value.casefold() in SURNAME_EPONYMS
                    and RE_PARTICLE_BEFORE.search(text[:span.start])):
                continue
        elif span.label not in ("DATE", "DATE_NAISSANCE"):
            digits = sum(char.isdigit() for char in value)
            if not any(char.isalpha() for char in value):
                continue
            if digits >= 5 and RE_HARD_IDENTIFIER.fullmatch(value):
                continue
        result.append(span)
    return result


def union_with_rules(rules: list[PhiSpan], additions: list[PhiSpan]) -> list[PhiSpan]:
    """Conserver les balises des règles, y compris dans les chevauchements partiels."""
    result = rules.copy()
    for span in sorted(additions, key=lambda s: (-s.length, -s.priority, s.start)):
        start = span.start
        for covered in sorted(result):
            if covered.end <= start:
                continue
            if covered.start >= span.end:
                break
            if covered.start > start:
                result.append(PhiSpan(start, covered.start, span.label, span.source))
            start = max(start, covered.end)
        if start < span.end:
            result.append(PhiSpan(start, span.end, span.label, span.source))
    return sorted(result)
