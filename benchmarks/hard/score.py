"""Score the hard set with the same alignment and coverage as scripts.comparison."""

from __future__ import annotations

import argparse
import json
import os
import platform
import tempfile
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path

from medanonymize.extraction import ExtractionResult, extract
from medanonymize.name_tags import NAME_LABELS, NameTags
from medanonymize.ocr import ocr_language_available, ocr_version
from medanonymize.pipeline import find_all_phi
from medanonymize.spans import PhiSpan
from scripts.comparison import Detector, align, measure, new_result, normalized, pct

from . import family2
from .generator import generate
from .render import font_path, render_pdf, scan

SPLITS = {"heldout": 7919, "dev": 7001}
REPORTS_PER_SPLIT = 24
OUTPUT = Path(__file__).resolve().parent
VARIANTS = (
    ("letter", None), ("twocol", None), ("paged", None),
    ("letter", "clean"), ("letter", "office"), ("letter", "noisy"),
    ("letter", "fax"), ("paged", "noisy"),
)
NER_VARIANTS = (("letter", None), ("twocol", None), ("paged", None),
                ("letter", "office"), ("letter", "noisy"))


def _rules(text: str, *, ocr: bool = False) -> list[tuple[int, int]]:
    return [(span.start, span.end) for span in find_all_phi(text, ocr=ocr)]


DETECTORS: dict[str, Detector] = {"MedAnonymize rules": _rules}


def _new_group() -> dict:
    return {
        **new_result(), "by_category": defaultdict(Counter),
        "by_zone": defaultdict(Counter), "by_keep_category": defaultdict(Counter),
        "pages": 0, "illegible_lines": 0, "scored_on_kept_banner": 0,
        "unmasked_within_two_edits": 0, "unmasked_with_one_or_two_edits": 0,
    }


def score_document(result: dict, text: str, gold: list, terms: list,
                   mask: list[tuple[int, int]], report_id: str, *, ocr: bool = False) -> None:
    caught_before = result["caught"].total()
    missed_before = len(result["misses"])

    def identifier(item: dict, outcome: str) -> None:
        result["by_category"][item["cat"]][outcome] += 1
        result["by_zone"][item["zone"]][outcome] += 1

    def keep(item: dict, outcome: str) -> None:
        result["by_keep_category"][item["cat"]][outcome] += 1

    measure(result, text, gold, terms, mask, report_id, on_identifier=identifier, on_keep=keep)
    if ocr:
        for _, _, value, read in result["misses"][missed_before:]:
            if read is None:
                continue
            left, _ = normalized(value)
            right, _ = normalized(read)
            if abs(len(left) - len(right)) > 2:
                continue
            distance = _edit_distance(left, right)
            result["unmasked_within_two_edits"] += distance <= 2
            result["unmasked_with_one_or_two_edits"] += 0 < distance <= 2
    result["fully_redacted"] += bool(gold) and result["caught"].total() - caught_before == len(gold)
    result["docs"] += 1


def share_kept_banners(gold: list) -> tuple[list, int]:
    """Score a banner identifier whose page copy was removed on the copy that was kept.

    Extraction keeps one copy of a repeated page banner. An identifier in a removed
    copy is absent from the output; whether its value leaks depends only on the kept
    copy, so it takes that copy's position and is caught or missed with it.
    """
    kept = {(item["label"], item["text"]): (start, end) for item, start, end in gold
            if item.get("zone") == "banner" and start is not None}
    shared, out = 0, []
    for item, start, end in gold:
        key = (item["label"], item["text"])
        if start is None and item.get("zone") == "banner" and key in kept:
            start, end = kept[key]
            shared += 1
        out.append((item, start, end))
    return out, shared


def _edit_distance(left: str, right: str) -> int:
    row = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        prev, row = row, [i]
        for j, b in enumerate(right, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + (a != b)))
    return row[-1]


def score_person_tags(result: Counter, text: str, gold: list, person_at: Mapping[int, str],
                      spans: list[PhiSpan], tags: Mapping[int, str]) -> None:
    plain: dict[str, Counter] = defaultdict(Counter)
    numbered: dict[str, Counter] = defaultdict(Counter)
    repeats: Counter = Counter()
    tagged_positions: dict[int, str] = {}
    for span in spans:
        if span.label in NAME_LABELS and span.start in tags:
            index = tags[span.start].rsplit("_", 1)[-1][:-1]
            tagged_positions.update(dict.fromkeys(range(span.start, span.end), index))
    for item, start, end in gold:
        person = person_at.get(item["start"])
        if person is None or start is None:
            continue
        chars = [i for i in range(start, end) if text[i].isalnum()]
        if chars and all(i in tagged_positions for i in chars):
            plain[person]["NOM"] += 1
            numbered[person].update(dict.fromkeys(tagged_positions[i] for i in chars).keys())
            repeats[person] += 1
    result["persons"] += len(set(person_at.values()))
    result["plain_distinguished"] += len({counts.most_common(1)[0][0] for counts in plain.values()})
    result["numbered_distinguished"] += len({counts.most_common(1)[0][0] for counts in numbered.values()})
    repeated = [counts for person, counts in numbered.items() if repeats[person] > 1]
    result["repeated"] += len(repeated)
    result["consistent"] += sum(len(counts) == 1 for counts in repeated)


def _setup() -> dict:
    cpu = platform.processor() or platform.machine()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        cpu = next((line.split(":", 1)[1].strip() for line in cpuinfo.read_text().splitlines()
                    if line.startswith("model name")), cpu)
    return {
        "n": REPORTS_PER_SPLIT, "cpu": cpu, "logical_cpus": os.cpu_count(),
        "omp_thread_limit": os.environ.get("OMP_THREAD_LIMIT"),
        "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
        "platform": platform.platform(), "python": platform.python_version(),
        "tesseract": ocr_version(), "text_font": "DejaVu Sans" if font_path() else "Helvetica",
        "handnote_font": "Times Italic",
        "versions": {name: version(name) for name in ("pymupdf", "pymupdf4llm", "pillow", "numpy")},
    }


def _cpu_seconds() -> float:
    times = os.times()
    return time.process_time() + times.children_user + times.children_system


def evaluate(splits: Mapping[str, int], detectors: Mapping[str, Detector], *,
             quick: bool = False,
             variants: tuple[tuple[str, str | None], ...] = VARIANTS,
             cpu_timing: bool = False,
             ocr_detectors: Mapping[str, Detector] | None = None,
             extractor: Callable[[Path], ExtractionResult] = extract) -> dict:
    """Extract once per variant, then apply each registered detector to identical text."""
    if not detectors:
        raise ValueError("register at least one detector")
    results: dict = {"setup": _setup(), "splits": {}}
    with tempfile.TemporaryDirectory(prefix="medanonymize-hard-") as directory:
        work = Path(directory)
        for split, seed in splits.items():
            if split == family2.SPLIT:
                if seed != family2.SEED:
                    raise ValueError("family 2 has a fixed held-out seed")
                reports = family2.generate(REPORTS_PER_SPLIT)
            else:
                reports = generate(REPORTS_PER_SPLIT, seed)
            groups = {}
            person_tags: Counter = Counter()
            results["splits"][split] = {"seed": seed, "variants": groups, "person_tags": person_tags}
            for layout, profile in variants[:1] if quick else variants:
                variant = f"scan/{layout}-{profile}" if profile else f"text/{layout}"
                group = {name: _new_group() for name in detectors}
                groups[variant] = group
                for i, report in enumerate(reports):
                    pdf = work / "text.pdf"
                    rendered = render_pdf(report, layout, pdf)
                    if profile:
                        pdf = scan(pdf, work / "scan.pdf", profile, seed + i)
                    start = time.perf_counter()
                    extract_cpu_start = _cpu_seconds() if cpu_timing else 0.0
                    extraction = extractor(pdf)
                    extract_time = time.perf_counter() - start
                    extract_cpu = _cpu_seconds() - extract_cpu_start if cpu_timing else 0.0
                    if profile and not extraction.ocr_used:
                        raise RuntimeError(f"{split}/{variant}/{report.doc_id} did not exercise OCR")
                    text = extraction.markdown
                    gold, terms = align(rendered, text)
                    gold, shared = share_kept_banners(gold)
                    if variant == "text/letter":
                        name_spans = find_all_phi(text)
                        tags = NameTags().replacements(text, name_spans)
                        score_person_tags(person_tags, text, gold, rendered.person_at, name_spans, tags)
                    for name, detect in detectors.items():
                        start = time.perf_counter()
                        detect_cpu_start = _cpu_seconds() if cpu_timing else 0.0
                        detector = (ocr_detectors or {}).get(name, detect) if extraction.ocr_used else detect
                        mask = detector(text)
                        result = group[name]
                        result["detect_seconds"] += time.perf_counter() - start
                        result["extract_seconds"] += extract_time
                        result["pages"] += extraction.pages
                        result["illegible_lines"] += extraction.illegible_lines
                        result["scored_on_kept_banner"] += shared
                        if cpu_timing:
                            result["cpu_seconds"] = (result.get("cpu_seconds", 0.0) + extract_cpu
                                                     + _cpu_seconds() - detect_cpu_start)
                        score_document(result, text, gold, terms, mask, report.doc_id, ocr=bool(profile))
                for result in group.values():
                    del result["misses"]
                print(f"{split} / {variant}: {len(reports)} documents", flush=True)
    return results


def _final_group(job: tuple[str, int, tuple[str, str | None]]) -> tuple[str, dict]:
    from benchmarks.baselines import final_detectors

    split, seed, variant = job
    with tempfile.TemporaryDirectory(prefix="medanonymize-hard-baselines-") as directory:
        detectors, ocr_detectors = final_detectors(Path(directory))
        scored = evaluate({split: seed}, detectors, variants=(variant,), ocr_detectors=ocr_detectors)
    return split, scored["splits"][split]


def evaluate_final(splits: Mapping[str, int], *, jobs: int, quick: bool = False) -> dict:
    from benchmarks.baselines import setup

    start = time.perf_counter()
    tasks = [(split, seed, variant) for split, seed in sorted(splits.items(), key=lambda item: item[0] != "dev")
             for variant in (VARIANTS[:1] if quick else VARIANTS)]
    results: dict = {
        "setup": {**_setup(), **setup(jobs)},
        "splits": {split: {"seed": seed, "variants": {}, "person_tags": {}} for split, seed in splits.items()},
    }

    def merge(scored) -> None:
        for split, values in scored:
            destination = results["splits"][split]
            destination["variants"].update(values["variants"])
            if values["person_tags"]:
                destination["person_tags"] = values["person_tags"]

    if jobs == 1:
        merge(map(_final_group, tasks))
    else:
        with ProcessPoolExecutor(max_workers=jobs, mp_context=get_context("spawn")) as pool:
            merge(pool.map(_final_group, tasks))
    results["setup"]["runtime_seconds"] = time.perf_counter() - start
    print(f"Hard-set comparison wall time: {results['setup']['runtime_seconds']:.1f} s", flush=True)
    return results


def _table(score: dict, metric: str) -> tuple[int, int]:
    counts = score.get(metric, {})
    return counts.get("touched", 0), sum(counts.values())


def _detail(variants: dict, key: str, outcome: str, name: str) -> list[str]:
    columns = [(variant, tool, result[key]) for variant, tools in variants.items()
               for tool, result in tools.items()]
    labels = sorted({label for _, _, column in columns for label in column})
    multi_tool = any(len(tools) > 1 for tools in variants.values())
    headings = [f"{variant}: {tool}" if multi_tool else variant for variant, tool, _ in columns]
    lines = [
        f"| {name} | " + " | ".join(headings) + " |",
        "| --- |" + " --- |" * len(columns),
    ]
    for label in labels:
        cells = []
        for _, _, column in columns:
            counts = column.get(label, {})
            den = sum(counts.values())
            unaligned = counts.get("unaligned", 0)
            cells.append(f"{counts.get(outcome, 0)}/{den}" + (f" ({unaligned} unaligned)" if unaligned else "")
                         if den else "n/a")
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return lines


def markdown(results: dict) -> str:
    setup = results["setup"]
    versions = ", ".join(f"{name} {value}" for name, value in setup["versions"].items())
    final = "cited_model_card" in setup
    if final:
        from benchmarks.baselines import card_line, hardware_line

        environment = hardware_line(setup)
    else:
        environment = (
            f"CPU only: {setup['cpu']} ({setup['logical_cpus']} logical CPUs; OMP thread limit "
            f"{setup['omp_thread_limit'] or 'unset'}); {setup['platform']}; "
            f"Python {setup['python']}; Tesseract {setup['tesseract']}."
        )
    lines = [
        "# Hard-set comparison", "",
        f"{setup['n']} fictitious letters per split. {environment} Versions: {versions}.",
        f"Text font: {setup['text_font']}; note font: {setup['handnote_font']}.", "",
        "Unaligned identifiers count as missed, even when extraction removed them from output. "
        "Document coverage means all gold identifiers are covered by detector spans; "
        "it does not test the final replacement policy. Timings exclude rendering, alignment "
        "and scoring. All keep phrases are counted, and regex traps "
        "are also reported separately.", "",
    ]
    if final:
        lines += [
            f"Total run wall time: {setup['runtime_seconds']:.1f} s. "
            "Per-document timings are elapsed under concurrent benchmark load.", "",
            "To rerun, use `make bench-setup`, install the CPU NER extra, run "
            "`medanonymize download-ner`, and then run:", "",
            "```sh",
            "OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 "
            f"python -m benchmarks.hard --all-systems --jobs {setup['jobs']}",
            "```", "",
            card_line(), "",
            "Presidio uses French spaCy NER and the repository configuration at threshold 0.35; "
            "the augmented variant adds contextual identifiers, format rules and commune matching. "
            "Philter uses the stock English delta profile with compatibility fixes for inline regex "
            "flags and UTF-8. The eight systems receive identical extracted text.", "",
            f"GLiNER alone uses `{setup['gliner_model']}` at threshold {setup['gliner_threshold']}, "
            f"{setup['gliner_chunk_chars']}-character windows with {setup['gliner_overlap_chars']} "
            "characters of overlap, and no clinical or numeric guards. Prompts: "
            + ", ".join(setup["gliner_labels"]) + ".", "",
        ]
        if diagnostic := setup.get("gliner_diagnostic"):
            lines += [diagnostic, ""]
        if effort := setup.get("presidio_fr_effort"):
            lines += [effort, ""]
    for split, data in results["splits"].items():
        title = family2.TITLE if split == family2.SPLIT else "Held-out" if split == "heldout" else "Dev"
        variants = data["variants"]
        cpu_timing = any("cpu_seconds" in r for systems in variants.values() for r in systems.values())
        if split == family2.SPLIT:
            lines += [
                f"## {title} (seed {data['seed']})", "",
                "The ASCII referral memos are held out from tuning. "
                "Counts are recall, keep phrases touched and fully redacted documents.", "",
                "Native paged extraction removes common page prefixes and suffixes and filters "
                "repeated lines before detection. Removed source identifiers remain in gold "
                "and count as unaligned, not detector misses.", "",
                "| Variant | System | Family 2 held-out |",
                "| --- | --- | --- |",
            ]
            for variant, systems in variants.items():
                for system, r in systems.items():
                    caught, total = sum(r["caught"].values()), sum(r["gold"].values())
                    lines.append(
                        f"| {variant} | {system} | {caught}/{total} ({pct(caught, total)}); "
                        f"{r['over_masked']}/{r['keep_total']}; {r['fully_redacted']}/{r['docs']} |"
                    )
            lines += ["", "### Detailed scores", ""]
        else:
            lines += [f"## {title} (seed {data['seed']})", ""]
        lines += [
            "| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | "
            "Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | "
            "Detect only (s/doc) | Extract + detect (s/doc) |"
            + (" CPU s/doc |" if cpu_timing else ""),
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |"
            + (" ---: |" if cpu_timing else ""),
        ]
        for variant, systems in variants.items():
            for system, r in systems.items():
                total = sum(r["gold"].values())
                caught = sum(r["caught"].values())
                unaligned = sum(r["missing"].values())
                touched, keep_total = r["over_masked"], r["keep_total"]
                trap_touched, traps = _table(r["by_keep_category"], "rule_trap")
                total_seconds = r["extract_seconds"] + r["detect_seconds"]
                secs = total_seconds / r["docs"]
                page_seconds = total_seconds / (r.get("pages") or r["docs"])
                lines.append(
                    f"| {variant} | {system} | {caught}/{total} ({pct(caught, total)}) | "
                    f"{unaligned} | {pct(caught, total - unaligned)} | "
                    f"{pct(r['true_chars'], r['predicted_chars'])} | {touched}/{keep_total} | "
                    f"{touched - trap_touched}/{keep_total - traps} | "
                    f"{r['fully_redacted']}/{r['docs']} | {r.get('illegible_lines', 0)} | "
                    f"{page_seconds:.3f} | {r['detect_seconds'] / r['docs']:.3f} | {secs:.3f} |"
                    + (f" {r['cpu_seconds'] / r['docs']:.3f} |" if cpu_timing else "")
                )
        if final:
            if split == "heldout":
                for variant in ("text/letter", "scan/letter-office"):
                    if variant in variants:
                        lines += ["", f"### Identifier recall by category: {variant}", "",
                                  *_detail({variant: variants[variant]}, "by_category", "caught", "Category")]
        else:
            for heading, key, outcome, label in (
                ("Identifier recall by category", "by_category", "caught", "Category"),
                ("Identifier recall by zone", "by_zone", "caught", "Zone"),
                ("Keep phrases touched by category", "by_keep_category", "touched", "Category"),
            ):
                lines += ["", f"### {heading}", "", *_detail(variants, key, outcome, label)]
        if tags := data.get("person_tags"):
            total = tags["persons"]
            plain, numbered = tags["plain_distinguished"], tags["numbered_distinguished"]
            lines += [
                "", "### Persons distinguished (rules, text/letter)", "",
                "Use each gold person's most frequent identifier among fully masked name mentions. "
                "Count distinct identifiers per letter, summed over letters; unmatched persons "
                "remain in the denominator. NOM and PRENOM with the same index count as one.",
                "",
                f"Plain: {plain}/{total} ({pct(plain, total)}); "
                f"numbered: {numbered}/{total} ({pct(numbered, total)}). "
                f"Repeated persons with exactly one index: {tags['consistent']}/{tags['repeated']}.",
            ]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="score only text/letter")
    parser.add_argument("--split", choices=(*SPLITS, family2.SPLIT, "all"), default="all",
                        help="all selects the original family; family2-heldout is reporting only")
    parser.add_argument("--with-ner", action="store_true",
                        help="compare rules and guarded local NER; adds raw GLiNER for family 1")
    parser.add_argument("--all-systems", action="store_true", help="include all eight final comparison systems")
    parser.add_argument("--jobs", type=int, default=1, help="variant workers for --all-systems")
    parser.add_argument("--out", type=Path, help="directory for results.json and results.md")
    args = parser.parse_args(argv)
    if args.jobs < 1 or (args.all_systems and args.with_ner):
        parser.error("use positive --jobs and only one of --all-systems or --with-ner")
    if not args.quick and not ocr_language_available():
        parser.error("install Tesseract with French language data, or use --quick")
    family2_only = args.split == family2.SPLIT
    if family2_only:
        splits = {family2.SPLIT: family2.SEED}
    else:
        splits = SPLITS if args.split == "all" else {args.split: SPLITS[args.split]}
    detectors = DETECTORS.copy()
    ocr_detectors: dict[str, Detector] = {"MedAnonymize rules": lambda text: _rules(text, ocr=True)}
    if args.with_ner:
        from benchmarks.baselines import raw_gliner
        from medanonymize.phi_ner import load_ner

        model = load_ner()
        detectors["MedAnonymize rules+NER"] = (
            lambda text: [(s.start, s.end) for s in find_all_phi(text, model)]
        )
        ocr_detectors["MedAnonymize rules+NER"] = (
            lambda text: [(s.start, s.end) for s in find_all_phi(text, model, ocr=True)]
        )
        from medanonymize.phi_tagger import load_tagger, tagger_is_installed

        if tagger_is_installed():
            tagger = load_tagger()
            detectors["MedAnonymize rules+tagger"] = (
                lambda text: [(s.start, s.end) for s in find_all_phi(text, tagger)]
            )
            ocr_detectors["MedAnonymize rules+tagger"] = (
                lambda text: [(s.start, s.end) for s in find_all_phi(text, tagger, ocr=True)]
            )
        if not family2_only:
            detectors["GLiNER alone"] = lambda text: raw_gliner(model.model, text)
    if args.all_systems:
        results = evaluate_final(splits, jobs=args.jobs, quick=args.quick)
    else:
        results = evaluate(splits, detectors, quick=args.quick,
                           variants=NER_VARIANTS if args.with_ner and not family2_only else VARIANTS,
                           cpu_timing=args.with_ner, ocr_detectors=ocr_detectors)
    if args.with_ner:
        results["setup"]["versions"].update({name: version(name) for name in ("gliner", "torch")})
    output = args.out
    if output is None and not args.quick and not args.with_ner and args.split == "all":
        output = OUTPUT
    summary = markdown(results)
    if output is None:
        print(summary)
    else:
        output.mkdir(parents=True, exist_ok=True)
        (output / "results.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
        (output / "results.md").write_text(summary, encoding="utf-8")
    return 0
