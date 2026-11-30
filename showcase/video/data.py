#!/usr/bin/env python3
"""Run the real pipeline on one fictitious scanned letter and dump what the videos animate.

Everything drawn in the explainer, the GIF and the poster comes from this file's
output: Tesseract word boxes, rebuilt rows, detected spans, guard decisions, tags,
shifted dates, and the numbers read from the benchmark result files.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
BUILD = Path(os.environ.get("SHOWCASE_BUILD", ROOT / "showcase" / "video" / "build"))

DOC_SEED, DOC_INDEX = 7001, 9          # hard-set dev split, patient surname Parkinson
PROFILE, SCAN_SEED = "noisy", 2
RULES, NER = "MedAnonymize rules", "MedAnonymize rules+NER"
TAGGER = "MedAnonymize rules+tagger"
SYSTEMS = [RULES, NER, TAGGER, "Presidio + French recognizers", "GLiNER alone", "Philter stock",
           "Presidio repo config", "spaCy fr_core_news_lg"]


def demo_key() -> Path:
    """A fixed, public demo key so tags and date shifts are identical on every render."""
    path = BUILD / "demo.key"
    path.write_bytes(hashlib.sha256(b"medanonymize showcase demo key").digest())
    path.chmod(0o600)
    os.environ["MEDANONYMIZE_KEY_FILE"] = str(path)
    return path


def demo_documents() -> tuple[Path, Path]:
    from benchmarks.hard.generator import generate
    from benchmarks.hard.render import render_pdf, scan

    report = generate(DOC_INDEX + 1, DOC_SEED)[DOC_INDEX]
    native = BUILD / "lettre_fictive.pdf"
    scanned = BUILD / "lettre_fictive_scan.pdf"
    render_pdf(report, "letter", native)
    scan(native, scanned, PROFILE, SCAN_SEED)
    (BUILD / "gold.json").write_text(json.dumps(
        {"text": report.text, "entities": report.entities, "keep": report.keep},
        ensure_ascii=False), encoding="utf-8")
    return native, scanned


def batch_documents(folder: Path, n: int = 12) -> None:
    from benchmarks.hard.generator import generate
    from benchmarks.hard.render import render_pdf, scan

    folder.mkdir(parents=True, exist_ok=True)
    for i, report in enumerate(generate(n, DOC_SEED)):
        native = folder / f"lettre_{i + 1:02d}.pdf"
        render_pdf(report, "letter", native)
        if i % 2:
            scan(native, folder / f"scan_{i + 1:02d}.pdf", "office", i)
            native.unlink()


def ocr_structures(scanned: Path) -> dict:
    import pymupdf

    from medanonymize import ocr

    with pymupdf.open(scanned) as doc:
        source, source_dpi, bilevel = ocr._scan_image(doc[0], ocr.OCR_DPI)
    skew = ocr.estimate_skew(source)
    image = ocr.prepare_scan(source, source_dpi, bilevel, ocr.OCR_DPI)
    source.save(BUILD / "scan_source.png")
    image.save(BUILD / "scan.png")
    width = image.width
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    words = ocr._tesseract_words(encoded.getvalue(), ocr.OCR_LANG, ocr.OCR_DPI)
    text = ocr._layout(words, width)
    from statistics import median

    height = max(1, median(word.height for word in words))
    columns = ocr._columns(words, width)
    index = {id(word): i for i, word in enumerate(words)}
    rows = []
    for c, column in enumerate(columns):
        lines = ocr._column_text(column, height).split("\n")
        lines = [line for line in lines if line]
        for row, line in zip(ocr._ocr_rows(column, height), lines):
            rows.append({"column": c, "words": [index[id(word)] for word in row],
                         "text": line, "table": line.startswith("|")})
    return {
        "width": width, "height": image.height, "dpi": ocr.OCR_DPI, "skew": skew,
        "source_dpi": round(source_dpi),
        "words": [{"text": w.text, "box": [w.left, w.top, w.width, w.height],
                   "conf": w.confidence} for w in words],
        "columns": len(columns), "rows": rows, "layout_text": text,
    }


def detection(scanned: Path) -> dict:
    from medanonymize.clinical_guards import protected_clinical_spans
    from medanonymize.dates import patient_offset
    from medanonymize.phi_rules import date_shift_identity
    from medanonymize.pipeline import _resolve_dates, find_all_phi, process_pdf_detailed

    clear = process_pdf_detailed(scanned, require_model=False, body_only=False, anonymize=False)
    tagged = process_pdf_detailed(scanned, require_model=False, body_only=False)
    shifted = process_pdf_detailed(scanned, require_model=False, body_only=False,
                                   date_mode="shift")
    text = clear["raw"]
    entities = clear["detected"]
    guards = sorted({(s, e) for s, e in protected_clinical_spans(text)})
    spans = find_all_phi(text, None, ocr=True)
    _, moved = _resolve_dates(text, spans, date_mode="shift", birthdate_mode=None,
                              identity_text=text, fallback_seed=lambda: "showcase")
    by_start = {span.start: span for span in spans}
    dates = [{"raw": text[by_start[start].start:by_start[start].end], "shifted": value}
             for start, value in sorted(moved.items()) if start in by_start]
    identity = date_shift_identity(text)
    offset = patient_offset(identity) if identity else None
    return {
        "text": text, "entities": entities,
        "guards": [{"start": s, "end": e, "text": text[s:e]} for s, e in guards],
        "tagged": tagged["anonymized"], "shifted": shifted["anonymized"],
        "offset_days": offset, "identity_kind": identity.split(":")[0] if identity else None,
        "dates": dates,
    }


def recall(cell: dict) -> tuple[int, int]:
    return sum(cell["caught"].values()), sum(cell["gold"].values())


def numbers() -> dict:
    hard = json.loads((ROOT / "benchmarks/hard/results.json").read_text(encoding="utf-8"))
    existing = json.loads((ROOT / "benchmarks/results.json").read_text(encoding="utf-8"))
    heldout = hard["splits"]["heldout"]["variants"]
    out: dict = {"hard": {}, "existing": {}, "seed": hard["splits"]["heldout"]["seed"]}
    for variant, cells in heldout.items():
        out["hard"][variant] = {
            name: {"caught": recall(cell)[0], "gold": recall(cell)[1],
                   "keep_touched": cell["over_masked"], "keep_total": cell["keep_total"],
                   "full": cell["fully_redacted"], "docs": cell["docs"]}
            for name, cell in cells.items()
        }
    for variant in ("text", "scan"):
        cell = existing["groups"][f"heldout / {variant}"][RULES]
        out["existing"][variant] = {"caught": recall(cell)[0], "gold": recall(cell)[1],
                                    "keep_touched": cell["over_masked"],
                                    "keep_total": cell["keep_total"]}
    independent = json.loads(
        (ROOT / "benchmarks/independent/results.json").read_text(encoding="utf-8"))
    out["independent"] = {
        "snippets": independent["snippets"],
        "systems": {
            name: {"caught": recall(cell)[0], "gold": recall(cell)[1],
                   "true_chars": cell["true_chars"], "predicted_chars": cell["predicted_chars"],
                   "full": cell["fully_redacted"], "docs": cell["docs"]}
            for name, cell in independent["systems"].items()
        },
    }
    return out


def pct(caught: int, gold: int) -> str:
    """Same rounding as the result reports: one decimal."""
    return f"{100 * caught / gold:.1f}%"


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    demo_key()
    _, scanned = demo_documents()
    data = {"ocr": ocr_structures(scanned), "detection": detection(scanned),
            "numbers": numbers(), "profile": PROFILE}
    (BUILD / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    d = data["detection"]
    print(f"{len(data['ocr']['words'])} word boxes, {len(data['ocr']['rows'])} rows, "
          f"{len(d['entities'])} spans, {len(d['guards'])} guarded clinical spans, "
          f"offset {d['offset_days']} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
