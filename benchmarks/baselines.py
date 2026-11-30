"""Reproducible detector presets for the final benchmark comparison."""

from __future__ import annotations

import json
import os
import platform
from functools import cache
from importlib.metadata import version
from pathlib import Path

from medanonymize.ocr import ocr_version
from medanonymize.phi_ner import (
    CHUNK_CHARS,
    LABELS,
    MODEL_ID,
    MODEL_REVISION,
    OVERLAP_CHARS,
    RAW_DEFAULT_THRESHOLD,
    _chunks,
    load_ner,
)
from medanonymize.phi_tagger import load_tagger, user_tagger_dir
from medanonymize.pipeline import find_all_phi
from scripts.comparison import Detector, _french_spacy_engine, philter, presidio

SYSTEMS = (
    "MedAnonymize rules", "MedAnonymize rules+NER", "MedAnonymize rules+tagger",
    "Presidio repo config",
    "Presidio + French recognizers", "spaCy fr_core_news_lg", "Philter stock", "GLiNER alone",
)
GLINER_LABELS = (*LABELS, "phone number", "date of birth", "medical record number", "ID number",
                 "passport number", "Social Security Number", "postal code", "license plate",
                 "full address", "account number", "IBAN")
CARD = {
    "label": "eds-pseudo (model card, not run here)",
    "url": "https://huggingface.co/AP-HP/eds-pseudo-public",
    "dataset": "AP-HP Pseudo Test Token Scores",
    "micro_precision": 97.0, "micro_recall": 97.8, "micro_f1": 97.4,
    "redact": 98.8, "redact_full": 63.1,
    "source": "Quoted in the audit; unauthenticated model-card source returned HTTP 401.",
}


def card_line() -> str:
    return (
        "| External model | Dataset | Micro precision | Micro recall | Micro F1 | Redact | Redact Full |\n"
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |\n"
        f"| [{CARD['label']}]({CARD['url']}) | {CARD['dataset']} | {CARD['micro_precision']}% "
        f"| {CARD['micro_recall']}% | {CARD['micro_f1']}% | {CARD['redact']}% | {CARD['redact_full']}% |\n\n"
        f"{CARD['source']} These are not comparable benchmark measurements."
    )


def raw_gliner(model, text: str, *, labels=GLINER_LABELS, chunker=_chunks) -> list[tuple[int, int]]:
    chunks = list(chunker(text))
    if not chunks:
        return []
    predictions = model.inference(
        [chunk for _, chunk in chunks], list(labels), threshold=RAW_DEFAULT_THRESHOLD, batch_size=4,
    )
    return sorted({
        (offset + hit["start"], offset + hit["end"])
        for (offset, chunk), group in zip(chunks, predictions, strict=True)
        for hit in group if 0 <= hit["start"] < hit["end"] <= len(chunk)
    })


@cache
def _shared_detectors() -> tuple[dict[str, Detector], dict[str, Detector]]:
    import spacy

    spacy.require_cpu()
    nlp = _french_spacy_engine()
    spacy_model = nlp.nlp["fr"]
    ner = load_ner()
    tagger = load_tagger()

    def rules(text: str) -> list[tuple[int, int]]:
        return [(span.start, span.end) for span in find_all_phi(text)]

    def guarded(text: str) -> list[tuple[int, int]]:
        return [(span.start, span.end) for span in find_all_phi(text, ner)]

    def tagged(text: str) -> list[tuple[int, int]]:
        return [(span.start, span.end) for span in find_all_phi(text, tagger)]

    def tagged_ocr(text: str) -> list[tuple[int, int]]:
        return [(span.start, span.end) for span in find_all_phi(text, tagger, ocr=True)]

    def rules_ocr(text: str) -> list[tuple[int, int]]:
        return [(span.start, span.end) for span in find_all_phi(text, ocr=True)]

    def guarded_ocr(text: str) -> list[tuple[int, int]]:
        return [(span.start, span.end) for span in find_all_phi(text, ner, ocr=True)]

    detectors: dict[str, Detector] = {
        SYSTEMS[0]: rules,
        SYSTEMS[1]: guarded,
        SYSTEMS[2]: tagged,
        SYSTEMS[3]: presidio(nlp=nlp),
        SYSTEMS[4]: presidio(french=True, nlp=nlp),
        SYSTEMS[5]: lambda text: [(e.start_char, e.end_char) for e in spacy_model(text).ents],
        SYSTEMS[7]: lambda text: raw_gliner(ner.model, text),
    }
    return detectors, {SYSTEMS[0]: rules_ocr, SYSTEMS[1]: guarded_ocr, SYSTEMS[2]: tagged_ocr}


def final_detectors(work: Path) -> tuple[dict[str, Detector], dict[str, Detector]]:
    shared, ocr_detectors = _shared_detectors()
    detectors = {**shared, SYSTEMS[6]: philter(work)}
    return {name: detectors[name] for name in SYSTEMS}, ocr_detectors


def setup(jobs: int) -> dict:
    import psutil

    cpu = platform.processor() or platform.machine()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        cpu = next((
            line.split(":", 1)[1].strip() for line in cpuinfo.read_text().splitlines()
            if line.startswith("model name")
        ), cpu)
    return {
        "cpu": cpu, "cores": psutil.cpu_count(logical=False), "logical_cpus": os.cpu_count(),
        "ram_gib": round(psutil.virtual_memory().total / 1024**3, 1),
        "gpu": False, "python": platform.python_version(), "tesseract": ocr_version(),
        "jobs": jobs, "omp_thread_limit": os.environ.get("OMP_THREAD_LIMIT"),
        "gliner_model": MODEL_ID, "gliner_revision": MODEL_REVISION,
        "gliner_labels": GLINER_LABELS, "gliner_threshold": RAW_DEFAULT_THRESHOLD,
        "tagger": _tagger_card(),
        "gliner_chunk_chars": CHUNK_CHARS, "gliner_overlap_chars": OVERLAP_CHARS,
        "versions": {name: version(name) for name in (
            "pymupdf", "pymupdf4llm", "pillow", "numpy", "presidio-analyzer",
            "spacy", "fr-core-news-lg", "philter-ucsf", "gliner", "torch", "transformers",
        )},
        "cited_model_card": CARD,
    }


def _tagger_card() -> dict | None:
    card = user_tagger_dir() / "training.json"
    return json.loads(card.read_text(encoding="utf-8")) if card.is_file() else None


def hardware_line(data: dict) -> str:
    return (
        f"{data['cpu']} ({data['cores']} physical / {data['logical_cpus']} logical CPUs), "
        f"{data['ram_gib']} GiB RAM, no GPU; Python {data['python']}; Tesseract {data['tesseract']}; "
        f"{data['jobs']} workers, OMP thread limit {data['omp_thread_limit'] or 'unset'}."
    )
