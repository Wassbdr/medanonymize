"""Compare recognizers on identical extracted text from fictitious French PDFs."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import sys
import tempfile
import time
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from difflib import SequenceMatcher
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from typing import Callable, Protocol

from medanonymize.extraction import extract
from medanonymize.ocr import ocr_language_available, ocr_version
from medanonymize.pipeline import find_all_phi
from medanonymize.synthetic import (
    Layout,
    generate_reports,
    write_scanned_pdf,
    write_text_pdf,
)

STRUCTURED = {"SECU", "IPP", "NDA", "ID_PRO", "IBAN", "TEL", "MAIL"}
SEEDS = (2026, 2027, 2028)
TOOLS = ("MedAnonymize", "Presidio", "spaCy", "Philter")
Mask = list[tuple[int, int]]
Detector = Callable[[str], Mask]
Outcome = Callable[[dict, str], None]


class GoldReport(Protocol):
    text: str
    entities: list[dict]
    keep: list[dict]


def normalized(text: str) -> tuple[str, list[int]]:
    chars, positions = [], []
    for i, char in enumerate(text):
        for part in unicodedata.normalize("NFKD", char.casefold()):
            if part.isalnum():
                chars.append(part)
                positions.append(i)
    return "".join(chars), positions


def align(report: GoldReport, text: str) -> tuple[list, list]:
    source, source_positions = normalized(report.text)
    target, positions = normalized(text)
    matcher = SequenceMatcher(None, source, target, autojunk=False)
    offsets = {}
    for op, a, b, c, d in matcher.get_opcodes():
        if op == "equal" or (op == "replace" and b - a == d - c <= 3):
            offsets.update(zip(range(a, b), positions[c:d]))
    indices: dict[int, list[int]] = {}
    for i, pos in enumerate(source_positions):
        indices.setdefault(pos, []).append(i)

    def locate(items: list[dict]) -> list:
        located = []
        used: dict[str, set[int]] = {}
        for item in items:
            chars = [i for p in range(item["start"], item["end"]) for i in indices.get(p, ())]
            value, _ = normalized(item["text"])
            claimed = used.setdefault(value, set())

            def whole_matches(pattern: str) -> list[tuple[int, int]]:
                return [
                    (match.start(), match.end()) for match in re.finditer(pattern, target)
                    if match.start() not in claimed
                    and (positions[match.start()] == 0
                         or not text[positions[match.start()] - 1].isalnum())
                    and (positions[match.end() - 1] + 1 == len(text)
                         or not text[positions[match.end() - 1] + 1].isalnum())
                ]

            candidates = whole_matches(re.escape(value)) if chars else []
            if not candidates and item.get("label") == "IBAN" and len(value) >= 15 and chars:
                candidates = [
                    (a, b) for a, b in whole_matches(
                        re.escape(value[:2]) + r"[a-z0-9]{2,3}" + re.escape(value[4:])
                    )
                    if text[positions[a]:positions[a + 3] + 1].isalnum()
                ]
            if candidates:
                def context_score(candidate: tuple[int, int]) -> float:
                    a, b = candidate
                    before = SequenceMatcher(None, source[max(0, chars[0] - 24):chars[0]],
                                             target[max(0, a - 24):a]).ratio()
                    after = SequenceMatcher(None, source[chars[-1] + 1:chars[-1] + 25],
                                            target[b:b + 24]).ratio()
                    return before + after

                a, b = max(candidates, key=context_score)
                claimed.add(a)
                located.append((item, positions[a], positions[b - 1] + 1))
                continue
            found = [offsets[i] for i in chars if i in offsets]
            if found and len(found) >= 0.8 * len(chars):
                start, end = min(found), max(found) + 1
                read, _ = normalized(text[start:end])
                if SequenceMatcher(None, value, read, autojunk=False).ratio() >= 0.8:
                    located.append((item, start, end))
                    continue
            located.append((item, None, None))
        return located

    return locate(report.entities), locate(report.keep)


def _french_spacy_engine():
    from presidio_analyzer.nlp_engine import NerModelConfiguration, SpacyNlpEngine

    mapping = {"PER": "PERSON", "LOC": "LOCATION", "ORG": "ORGANIZATION", "MISC": "OTHER"}
    nlp = SpacyNlpEngine(
        models=[{"lang_code": "fr", "model_name": "fr_core_news_lg"}],
        ner_model_configuration=NerModelConfiguration(model_to_presidio_entity_mapping=mapping),
    )
    nlp.load()
    return nlp


def presidio(*, french: bool = False, nlp=None) -> Detector:
    from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
    from presidio_analyzer.predefined_recognizers import (
        DateRecognizer,
        EmailRecognizer,
        IbanRecognizer,
        PhoneRecognizer,
    )

    nlp = _french_spacy_engine() if nlp is None else nlp
    registry = RecognizerRegistry(supported_languages=["fr"])
    registry.add_nlp_recognizer(nlp)
    for recognizer in (
        PhoneRecognizer(supported_language="fr", supported_regions=("FR",),
                        context=["téléphone", "portable", "fax"]),
        EmailRecognizer(supported_language="fr", context=["courriel", "email"]),
        IbanRecognizer(supported_language="fr", context=["iban", "compte", "banque"]),
    ):
        registry.add_recognizer(recognizer)
    if french:
        from benchmarks.presidio_fr import french_recognizer

        registry.add_recognizer(french_recognizer())
    else:
        registry.add_recognizer(DateRecognizer(supported_language="fr", context=["date", "naissance"]))
        registry.add_recognizer(PatternRecognizer(
            supported_entity="FR_NIR", supported_language="fr", context=["nir", "ins", "sociale"],
            patterns=[Pattern("NIR", r"(?<!\w)[12][ .-]?\d{2}[ .-]?\d{2}[ .-]?"
                              r"(?:\d{2}|2[AB])[ .-]?\d{3}[ .-]?\d{3}[ .-]?\d{2}(?!\w)", 0.65)],
        ))
    engine = AnalyzerEngine(registry=registry, nlp_engine=nlp, supported_languages=["fr"])
    return lambda text: [(hit.start, hit.end) for hit in
                         engine.analyze(text=text, language="fr", score_threshold=0.35)]


def spacy_ner() -> Detector:
    import spacy

    spacy.require_cpu()
    nlp = spacy.load("fr_core_news_lg")
    return lambda text: [(e.start_char, e.end_char) for e in nlp(text).ents]


def philter(work: Path) -> Detector:
    from philter_ucsf import philter as package

    class Utf8Philter(package.Philter):
        def detect_encoding(self, filename: str) -> dict[str, str]:
            return {"encoding": "utf-8"}

        def precompile(self, filepath: str) -> re.Pattern[str]:
            pattern = Path(filepath).read_text(encoding="utf-8").strip()
            flags = set("".join(re.findall(r"\(\?([aiLmsux]+)\)", pattern)))
            pattern = re.sub(r"\(\?[aiLmsux]+\)", "", pattern)
            return re.compile(f"(?{''.join(sorted(flags))}){pattern}" if flags else pattern)

    root = Path(package.__file__).parent
    config = json.loads((root / "configs/philter_delta.json").read_text(encoding="utf-8"))
    for pattern in config:
        if "filepath" in pattern:
            pattern["filepath"] = str(root / pattern["filepath"])
    filters = work / "philter.json"
    filters.write_text(json.dumps(config), encoding="utf-8")
    notes = work / "notes"
    notes.mkdir()
    note = notes / "note.txt"

    def detect(text: str) -> Mask:
        note.write_text(text, encoding="utf-8")
        tool = Utf8Philter({"filters": str(filters), "finpath": str(notes), "verbose": False})
        with open(os.devnull, "w", encoding="utf-8") as sink, redirect_stdout(sink):
            tool.map_coordinates()
        masked = tool.transform_text_asterisk(text, str(note))
        if len(masked) != len(text):
            raise ValueError("Philter changed document length")
        return [(m.start(), m.end()) for m in re.finditer(r"\x01+", "".join(
            "\x01" if a != b else " " for a, b in zip(text, masked, strict=True)
        ))]

    return detect


def measure(result: dict, text: str, gold: list, terms: list, mask: Mask, report_id: str, *,
            on_identifier: Outcome | None = None, on_keep: Outcome | None = None) -> None:
    covered = {i for start, end in mask for i in range(start, end)}
    gold_chars: set[int] = set()
    misses = result["misses"]
    for item, start, end in gold:
        label = item["label"]
        result["gold"][label] += 1
        if start is None:
            result["missing"][label] += 1
            misses.append([report_id, label, item["text"], None])
            if on_identifier:
                on_identifier(item, "unaligned")
            continue
        chars = {i for i in range(start, end) if text[i].isalnum()}
        gold_chars.update(chars)
        if chars <= covered:
            result["caught"][label] += 1
            if on_identifier:
                on_identifier(item, "caught")
        else:
            misses.append([report_id, label, item["text"], text[start:end]])
            if label in STRUCTURED:
                result["structured_leaks"] += 1
            if on_identifier:
                on_identifier(item, "missed")
    for item, start, end in terms:
        result["keep_total"] += 1
        if start is None:
            result["keep_missing"] += 1
            if on_keep:
                on_keep(item, "unaligned")
        else:
            touched = any(i in covered for i in range(start, end) if text[i].isalnum())
            result["over_masked"] += touched
            if on_keep:
                on_keep(item, "touched" if touched else "preserved")
    predicted = {i for i in covered if text[i].isalnum()}
    result["predicted_chars"] += len(predicted)
    result["true_chars"] += len(predicted & gold_chars)


def new_result() -> dict:
    return {
        "gold": Counter(), "caught": Counter(), "missing": Counter(), "misses": [],
        "structured_leaks": 0, "keep_total": 0, "keep_missing": 0, "over_masked": 0,
        "predicted_chars": 0, "true_chars": 0, "extract_seconds": 0., "detect_seconds": 0.,
        "docs": 0, "fully_redacted": 0,
    }


def pct(num: int, den: int) -> str:
    return f"{100 * num / den:.1f}%" if den else "n/a"


def markdown(results: dict, history: dict) -> str:
    setup = results["setup"]
    final = "cited_model_card" in setup
    if final:
        from benchmarks.baselines import card_line, hardware_line

        environment = hardware_line(setup)
        versions = ", ".join(f"{name} {value}" for name, value in setup["versions"].items())
    else:
        environment = (
            f"{setup['cpu']} ({setup['cores']} vCPU), Python {setup['python']}, "
            f"{setup['ocr']}; no GPU."
        )
        versions = setup["versions"]
    lines = [
        "# French clinical PDF benchmark", "",
        f"{setup['n']} fictitious reports per seed "
        f"({', '.join(map(str, setup['seeds']))}), per layout and modality; "
        f"{environment} Versions: {versions}.", "",
        "Main scans: 180 dpi, JPEG quality 55 and 0.35° skew. Held-out scans: "
        "160 dpi, JPEG quality 42 and -0.65° skew. Tesseract uses French data.", "",
        "All recognizers receive the same full extracted Markdown, including headers and "
        "signatures. Recall requires every alphanumeric character of an annotation to be "
        "masked, regardless of its predicted label. Unaligned annotations count as misses, "
        "not as leaks or successes. A structured leak is an aligned occurrence not fully masked. "
        "Clinical terms count as over-masked when any alphanumeric character is masked. "
        "Precision measures alphanumeric character overlap. Timing excludes initialization "
        "and PDF generation.", "",
        "Presidio: French spaCy pipeline, phone region FR, French context and NIR pattern "
        "(score threshold 0.35). spaCy: all NER spans. Philter: stock English delta filters, "
        "with inline regex flags moved to the start for Python 3.11.", "",
    ]
    if final:
        lines += [
            f"Total run wall time: {setup['runtime_seconds']:.1f} s. "
            "Per-document timings are elapsed under concurrent benchmark load.", "",
            "After `make bench-setup`, CPU NER installation and `medanonymize download-ner`, rerun with:", "",
            "```sh",
            "OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 "
            f"python -m scripts.comparison --all-systems --jobs {setup['jobs']}",
            "```", "",
            card_line(), "",
            "Presidio + French recognizers replaces the unvalidated NIR pattern with a key check "
            f"and adds contextual French formats and commune matching. GLiNER alone uses `{setup['gliner_model']}` "
            "with the full PII prompt set, threshold 0.5 and overlapping chunks, without the production guards. "
            "See the hard-set report for the prompt list and chunk diagnostic.", "",
        ]
    columns = ("| Tool | Recall | Unaligned | Char precision | Structured leaks | Clinical terms masked "
               "| Fully redacted | Detect only (s/doc) | Extract + detect (s/doc) |")
    for group, variants in results["groups"].items():
        lines.extend([f"## {group}", "", columns, "| --- |" + " ---: |" * 8])
        for tool, r in variants.items():
            caught, total = sum(r["caught"].values()), sum(r["gold"].values())
            lines.append(f"| {tool} | {caught}/{total} ({pct(caught, total)}) "
                         f"| {sum(r['missing'].values())} "
                         f"| {pct(r['true_chars'], r['predicted_chars'])} "
                         f"| {r['structured_leaks']} | {r['over_masked']}/{r['keep_total']} "
                         f"| {r['fully_redacted']}/{r['docs']} | {r['detect_seconds'] / r['docs']:.3f} "
                         f"| {(r['extract_seconds'] + r['detect_seconds']) / r['docs']:.3f} |")
        first = next(iter(variants.values()))
        lines.extend(["", f"Clinical terms unaligned: {first['keep_missing']}/{first['keep_total']}.",
                      "", "| Identifier | Gold | Unaligned | " + " | ".join(variants) + " |",
                      "| --- | ---: | ---: | " + " | ".join("---:" for _ in variants) + " |"])
        for label, count in sorted(first["gold"].items()):
            scores = [pct(r["caught"].get(label, 0), count) for r in variants.values()]
            lines.append(f"| {label} | {count} | {first['missing'].get(label, 0)} | "
                         + " | ".join(scores) + " |")
        lines.append("")
    if history:
        lines.extend(["## Iterations", ""])
        for name, row in history.items():
            lines.extend([f"### {name}", "",
                          "| Change | Metric | Value | Delta |",
                          "| --- | --- | --- | --- |",
                          *[f"| {' | '.join(cells)} |" for cells in row], ""])
    return "\n".join(lines)


def _score_group(
    layout: Layout, variant: str, n: int, seeds: tuple[int, ...], work: Path,
    detectors: dict[str, Detector], ocr_detectors: dict[str, Detector],
) -> dict:
    group = {name: new_result() for name in detectors}
    for seed in seeds:
        for report in generate_reports(n, seed, layout=layout):
            pdf = write_text_pdf(report, work / "text.pdf")
            if variant == "scan":
                pdf = write_scanned_pdf(
                    pdf, work / "scan.pdf", dpi=180 if layout == "main" else 160,
                    jpeg_quality=55 if layout == "main" else 42,
                    skew=0.35 if layout == "main" else -0.65,
                )
            start = time.perf_counter()
            extracted = extract(pdf)
            extract_seconds = time.perf_counter() - start
            if variant == "scan" and not extracted.ocr_used:
                raise RuntimeError("generated scan did not exercise OCR")
            text = extracted.markdown
            gold, terms = align(report, text)
            for name, detect in detectors.items():
                detector = ocr_detectors.get(name, detect) if extracted.ocr_used else detect
                start = time.perf_counter()
                mask = detector(text)
                r = group[name]
                r["detect_seconds"] += time.perf_counter() - start
                r["extract_seconds"] += extract_seconds
                r["docs"] += 1
                caught_before = r["caught"].total()
                measure(r, text, gold, terms, mask, f"{seed}/{report.doc_id}")
                r["fully_redacted"] += bool(gold) and r["caught"].total() - caught_before == len(gold)
    print(f"{layout} / {variant}: {n * len(seeds)} documents", flush=True)
    return group


def _final_existing_group(job: tuple[Layout, str, int, tuple[int, ...]]) -> tuple[str, dict]:
    from benchmarks.baselines import final_detectors

    layout, variant, n, seeds = job
    with tempfile.TemporaryDirectory(prefix="medanonymize-comparison-") as directory:
        work = Path(directory)
        detectors, ocr_detectors = final_detectors(work)
        group = _score_group(layout, variant, n, seeds, work, detectors, ocr_detectors)
    for result in group.values():
        del result["misses"]
    return f"{layout} / {variant}", group


def _all_existing(layouts: tuple[Layout, ...], args: argparse.Namespace) -> dict:
    from benchmarks.baselines import setup

    start = time.perf_counter()
    metadata = {**setup(args.jobs), "n": args.n, "seeds": args.seeds}
    jobs = [(layout, variant, args.n, tuple(args.seeds)) for layout in layouts for variant in ("text", "scan")]
    if args.jobs == 1:
        groups = dict(map(_final_existing_group, jobs))
    else:
        with ProcessPoolExecutor(max_workers=args.jobs, mp_context=get_context("spawn")) as pool:
            groups = dict(pool.map(_final_existing_group, jobs))
    metadata["runtime_seconds"] = time.perf_counter() - start
    print(f"Existing-set comparison wall time: {metadata['runtime_seconds']:.1f} s", flush=True)
    return {"setup": metadata, "groups": groups}


def _write_results(path: Path, results: dict) -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    history_file = Path("benchmarks/iterations.json")
    history = json.loads(history_file.read_text(encoding="utf-8")) if history_file.exists() else {}
    (path / "results.md").write_text(markdown(results, history).rstrip() + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=12, help="reports per seed and layout")
    parser.add_argument("--seeds", type=int, nargs="+", default=SEEDS)
    parser.add_argument("--out", type=Path, default=Path("benchmarks"))
    parser.add_argument("--layout", choices=("main", "heldout"), action="append")
    parser.add_argument("--rules-only", action="store_true")
    parser.add_argument("--with-ner", action="store_true", help="include the guarded local NER mode")
    parser.add_argument("--all-systems", action="store_true", help="include all seven final comparison systems")
    parser.add_argument("--jobs", type=int, default=1, help="workers for --all-systems")
    args = parser.parse_args(argv)
    if args.n < 1 or not ocr_language_available():
        parser.error("use --n >= 1 and install tesseract-ocr with French language data")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    layouts: tuple[Layout, ...] = tuple(args.layout or (("heldout", "main") if args.all_systems else (
        "main", "heldout",
    )))
    if args.all_systems:
        if args.rules_only or args.with_ner:
            parser.error("--all-systems cannot be combined with --rules-only or --with-ner")
        _write_results(args.out, _all_existing(layouts, args))
        return 0
    cpuinfo = Path("/proc/cpuinfo")
    cpu = platform.processor() or platform.machine()
    if cpuinfo.is_file():
        cpu = next((line.split(":", 1)[1].strip() for line in cpuinfo.read_text().splitlines()
                    if line.startswith("model name")), cpu)
    results: dict = {"setup": {
        "n": args.n, "seeds": args.seeds, "cpu": cpu, "cores": os.cpu_count(),
        "ocr": ocr_version(), "python": platform.python_version(),
        "versions": ", ".join(f"{p} {version(p)}" for p in (
            ("pymupdf", "pymupdf4llm") if args.rules_only else
            ("pymupdf", "pymupdf4llm", "presidio-analyzer", "fr-core-news-lg", "philter-ucsf")
        )),
    }, "groups": {}}
    if args.with_ner:
        results["setup"]["versions"] += f", gliner {version('gliner')}, torch {version('torch')}"
    with tempfile.TemporaryDirectory(prefix="medanonymize-bench-") as tmp:
        work = Path(tmp)
        detectors: dict[str, Detector] = {
            TOOLS[0]: lambda text: [(s.start, s.end) for s in find_all_phi(text)],
        }
        ocr_detectors: dict[str, Detector] = {
            TOOLS[0]: lambda text: [(s.start, s.end) for s in find_all_phi(text, ocr=True)],
        }
        if args.with_ner:
            from medanonymize.phi_ner import load_ner

            local_ner = load_ner()
            detectors["MedAnonymize rules+NER"] = (
                lambda text: [(s.start, s.end) for s in find_all_phi(text, local_ner)]
            )
            ocr_detectors["MedAnonymize rules+NER"] = (
                lambda text: [(s.start, s.end) for s in find_all_phi(text, local_ner, ocr=True)]
            )
        if not args.rules_only:
            detectors.update({TOOLS[1]: presidio(), TOOLS[2]: spacy_ner(), TOOLS[3]: philter(work)})
        for layout in layouts:
            for variant in ("text", "scan"):
                results["groups"][f"{layout} / {variant}"] = _score_group(
                    layout, variant, args.n, tuple(args.seeds), work, detectors, ocr_detectors,
                )
    _write_results(args.out, results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
