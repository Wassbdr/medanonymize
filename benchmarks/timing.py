"""CPU time per page of each detection mode: `python -m benchmarks.timing`.

Twelve fictitious family 1 letters (dev seed), as text PDFs and as office scans. Extraction
(with OCR for scans) is timed once; each mode then detects on the same extracted text. The
first document warms each mode up and is not counted. No GPU is used.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import tempfile
import time
from pathlib import Path

from benchmarks.baselines import setup
from benchmarks.hard.generator import generate
from benchmarks.hard.render import render_pdf, scan
from medanonymize.extraction import extract
from medanonymize.phi_ner import load_ner
from medanonymize.phi_tagger import load_tagger
from medanonymize.pipeline import find_all_phi

OUTPUT = Path(__file__).parent
DOCUMENTS = 12
SEED = 7001


def measure(threads: int) -> dict:
    import torch

    torch.set_num_threads(threads)
    ner, tagger = load_ner(), load_tagger()
    modes = {
        "rules": lambda text, ocr: find_all_phi(text, ocr=ocr),
        "rules+ner": lambda text, ocr: find_all_phi(text, ner, ocr=ocr),
        "rules+tagger": lambda text, ocr: find_all_phi(text, tagger, ocr=ocr),
    }
    results: dict = {"setup": {**setup(1), "torch_threads": threads, "documents": DOCUMENTS},
                     "inputs": {}}
    with tempfile.TemporaryDirectory(prefix="medanonymize-timing-") as directory:
        for kind in ("text", "scan"):
            texts, extract_ms, pages = [], [], 0
            for index, report in enumerate(generate(DOCUMENTS + 1, SEED)):
                path = Path(directory) / f"{kind}-{index}.pdf"
                render_pdf(report, "letter", path)
                if kind == "scan":
                    scanned = path.with_name(f"scanned-{index}.pdf")
                    scan(path, scanned, "office", index)
                    path = scanned
                start = time.perf_counter()
                extraction = extract(path)
                if index:
                    extract_ms.append(1000 * (time.perf_counter() - start) / extraction.pages)
                    pages += extraction.pages
                texts.append((extraction.markdown, extraction.pages))
            entry = {"pages": pages, "extract_ms_per_page": round(statistics.mean(extract_ms), 1),
                     "modes": {}}
            for name, detect in modes.items():
                per_page = []
                for index, (text, count) in enumerate(texts):
                    start = time.perf_counter()
                    detect(text, kind == "scan")
                    if index:
                        per_page.append(1000 * (time.perf_counter() - start) / count)
                mean = statistics.mean(per_page)
                entry["modes"][name] = {
                    "detect_ms_per_page": round(mean, 1),
                    "detect_ms_per_page_max": round(max(per_page), 1),
                    "total_ms_per_page": round(mean + entry["extract_ms_per_page"], 1),
                }
            results["inputs"][kind] = entry
    return results


def markdown(results: dict) -> str:
    info = results["setup"]
    lines = [
        "# CPU time per page", "",
        f"{info['documents']} fictitious family 1 letters (seed {SEED}), one page each, on "
        f"{info['cpu']}, {info['logical_cpus']} logical CPUs, {info['torch_threads']} torch "
        f"threads, no GPU. Extraction includes Tesseract {info['tesseract']} for scans. "
        "Mean over the letters after one warm-up document; model loading is not counted.", "",
        "Regenerate: `python -m benchmarks.timing`", "",
        "| Input | Mode | Detection (ms/page) | Slowest page (ms) | Extraction (ms/page) "
        "| Total (ms/page) |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for kind, entry in results["inputs"].items():
        for name, mode in entry["modes"].items():
            lines.append(
                f"| {kind} | {name} | {mode['detect_ms_per_page']} | "
                f"{mode['detect_ms_per_page_max']} | {entry['extract_ms_per_page']} | "
                f"{mode['total_ms_per_page']} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--threads", type=int, default=min(8, os.cpu_count() or 1))
    args = parser.parse_args()
    results = measure(args.threads)
    (OUTPUT / "timing.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    (OUTPUT / "timing.md").write_text(markdown(results), encoding="utf-8")
    print(markdown(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
