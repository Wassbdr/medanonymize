"""Score every system on annotated snippets that the rule author did not write.

Source: `data/templates.txt` of aphp/eds-pseudo (BSD 3-Clause), fictitious text
written by that project's authors, vendored unchanged. The snippets are split once,
by snippet, into a dev part (tuning and training allowed) and a held-out part
(reporting only). `baseline/` holds the scores on all snippets before the split existed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import tempfile
import time
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from medanonymize.pipeline import find_all_phi
from scripts.comparison import Detector, measure, new_result, pct

OUTPUT = Path(__file__).resolve().parent
TEMPLATES = OUTPUT / "templates.txt"
SOURCE = {
    "repository": "https://github.com/aphp/eds-pseudo",
    "commit": "844a6cbb3280c53d008559733e2fccc986d5e1f5",
    "path": "data/templates.txt",
    "licence": "BSD-3-Clause",
    "sha256": "40cd7f33c6e076dbd407a95bd37f0beeeeef8d5a52d4a2d540776f27709c3dd0",
}
SPLIT_FILE = OUTPUT / "split.json"
SPLIT_SEED = 20261130
RULES = "MedAnonymize rules"
# Same pattern and label fix as parse_formatted_sample in the source generator.
ANNOTATION = re.compile(r"\[([^\]]*)\] *\(([^\)]*)\)")
LABELS = {"ADDRESSE": "ADRESSE", "ADDRESS": "ADRESSE"}


@dataclass
class Snippet:
    doc_id: str
    text: str
    entities: list[dict] = field(default_factory=list)


def parse(sample: str, doc_id: str) -> Snippet:
    text, offset, entities = "", 0, []
    for match in ANNOTATION.finditer(sample):
        text += sample[offset:match.start()]
        label = match[2].upper()
        entities.append({"label": LABELS.get(label, label), "text": match[1],
                         "start": len(text), "end": len(text) + len(match[1])})
        text += match[1]
        offset = match.end()
    return Snippet(doc_id, text + sample[offset:], entities)


def load(path: Path = TEMPLATES) -> list[Snippet]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE["sha256"]:
        raise RuntimeError(f"{path.name} differs from the vendored source file")
    samples = raw.decode("utf-8").split("\n\n")
    snippets = [parse(sample, f"T{i:03d}") for i, sample in enumerate(samples, 1)]
    return [snippet for snippet in snippets if snippet.entities]


TITLES = {"dev": "dev part", "heldout": "held-out part", "all": "all snippets"}
NOTES = {
    "dev": "Dev part of the seeded split in `split.json`: rules are tuned on it and the "
           "local model is trained on substitutions of these snippets.",
    "heldout": "Held-out part of the seeded split in `split.json`: no rule, guard, threshold "
               "or training example comes from these snippets, and they were scored once "
               "everything else was frozen.",
    "all": "All snippets, as scored before the split existed.",
}


def _digest(snippets: list[Snippet]) -> str:
    payload = json.dumps([[s.doc_id, s.text, s.entities] for s in snippets],
                         ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


SPLIT_SIMILARITY = 0.6


def _skeleton(snippet: Snippet) -> frozenset[str]:
    """Words of a template once its entities are replaced by their label."""
    parts, cursor = [], 0
    for item in sorted(snippet.entities, key=lambda item: item["start"]):
        parts += [snippet.text[cursor:item["start"]], f" <{item['label']}> "]
        cursor = item["end"]
    parts.append(snippet.text[cursor:])
    return frozenset(re.findall(r"<\w+>|[^\W\d_]{2,}", "".join(parts).lower()))


def template_groups(snippets: list[Snippet]) -> dict[str, str]:
    """Group near-duplicate templates (word Jaccard of the skeletons) under one identifier."""
    skeletons = {snippet.doc_id: _skeleton(snippet) for snippet in snippets}
    parent = {doc_id: doc_id for doc_id in skeletons}

    def find(doc_id: str) -> str:
        while parent[doc_id] != doc_id:
            parent[doc_id] = parent[parent[doc_id]]
            doc_id = parent[doc_id]
        return doc_id

    ids = list(skeletons)
    for i, left in enumerate(ids):
        for right in ids[i + 1:]:
            union = skeletons[left] | skeletons[right]
            if union and len(skeletons[left] & skeletons[right]) / len(union) >= SPLIT_SIMILARITY:
                parent[find(right)] = find(left)
    return {doc_id: find(doc_id) for doc_id in ids}


def make_split(snippets: list[Snippet]) -> dict:
    """Seeded split by template; a group of near-duplicate templates never straddles it.

    Templates are shuffled with the seed and the first half goes to dev. A held-out template
    whose group has a member in dev moves to dev, so held-out only holds templates with no
    near-duplicate among the tuning examples.
    """
    ids = [snippet.doc_id for snippet in snippets]
    random.Random(SPLIT_SEED).shuffle(ids)
    dev = set(ids[:(len(ids) + 1) // 2])
    groups = template_groups(snippets)
    dev_groups = {groups[doc_id] for doc_id in dev}
    dev |= {doc_id for doc_id in ids if groups[doc_id] in dev_groups}
    parts = {"dev": [s for s in snippets if s.doc_id in dev],
             "heldout": [s for s in snippets if s.doc_id not in dev]}
    return {"seed": SPLIT_SEED, "similarity": SPLIT_SIMILARITY,
            **{name: {"ids": [s.doc_id for s in part], "sha256": _digest(part)}
               for name, part in parts.items()}}


def load_split(name: str) -> list[Snippet]:
    """Snippets of `dev`, `heldout` or `all`, checked against the committed split."""
    snippets = load()
    if name == "all":
        return snippets
    frozen = json.loads(SPLIT_FILE.read_text(encoding="utf-8"))[name]
    wanted = set(frozen["ids"])
    part = [snippet for snippet in snippets if snippet.doc_id in wanted]
    if _digest(part) != frozen["sha256"]:
        raise RuntimeError(f"{name} part differs from the committed split")
    return part


def evaluate(detectors: Mapping[str, Detector], split: str = "heldout",
             snippets: list[Snippet] | None = None) -> dict:
    snippets = load_split(split) if snippets is None else snippets
    systems = {}
    for name, detect in detectors.items():
        result = {**new_result(), "fully_redacted": 0, "docs": 0, "detect_seconds": 0.0}
        for snippet in snippets:
            gold = [(item, item["start"], item["end"]) for item in snippet.entities
                    if any(char.isalnum() for char in item["text"])]
            start = time.perf_counter()
            mask = detect(snippet.text)
            result["detect_seconds"] += time.perf_counter() - start
            before = result["caught"].total()
            measure(result, snippet.text, gold, [], mask, snippet.doc_id)
            result["fully_redacted"] += result["caught"].total() - before == len(gold)
            result["docs"] += 1
        del result["misses"]
        systems[name] = result
    return {
        "source": SOURCE, "split": split, "snippets": len(snippets),
        "characters": sum(len(snippet.text) for snippet in snippets),
        "systems": systems,
    }


def markdown(results: dict) -> str:
    source = results["source"]
    systems = results["systems"]
    labels = sorted({label for r in systems.values() for label in r["gold"]},
                    key=lambda label: -next(iter(systems.values()))["gold"].get(label, 0))
    lines = [
        f"# Independent set, {TITLES[results['split']]}", "",
        f"{results['snippets']} annotated snippets ({results['characters']} characters) from "
        f"[`{source['path']}`]({source['repository']}/blob/{source['commit']}/{source['path']}) "
        f"of aphp/eds-pseudo, {source['licence']}, commit `{source['commit'][:7]}`, vendored "
        "unchanged. Its authors describe the text as entirely fictitious. They wrote the "
        "snippets and the annotations; nobody who wrote the MedAnonymize rules did.", "",
        NOTES[results["split"]] + " Each system receives the snippet text directly, without "
        "PDF rendering. The set has no keep phrases, so over-masking is reported as character "
        "precision. No model weights from that project are involved.", "",
        f"Regenerate: `python -m benchmarks.independent --all-systems --split {results['split']}`",
        "",
        "| System | Recall | Fully redacted snippets | Char precision | ms/snippet |",
        "| --- | --- | --- | --- | ---: |",
    ]
    for name, r in systems.items():
        caught, total = sum(r["caught"].values()), sum(r["gold"].values())
        lines.append(
            f"| {name} | {caught}/{total} ({pct(caught, total)}) | "
            f"{r['fully_redacted']}/{r['docs']} | {pct(r['true_chars'], r['predicted_chars'])} | "
            f"{1000 * r['detect_seconds'] / r['docs']:.1f} |"
        )
    lines += ["", "## Recall by annotated label", "",
              "| Label | Count | " + " | ".join(systems) + " |",
              "| --- | ---: | " + " | ".join("---:" for _ in systems) + " |"]
    for label in labels:
        total = next(iter(systems.values()))["gold"][label]
        cells = [pct(r["caught"].get(label, 0), total) for r in systems.values()]
        lines.append(f"| {label} | {total} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _print_misses(detectors: Mapping[str, Detector], snippets: list[Snippet]) -> int:
    detect = next(iter(detectors.values()))
    for snippet in snippets:
        covered = set()
        for start, end in detect(snippet.text):
            covered.update(range(start, end))
        for item in snippet.entities:
            span = range(item["start"], item["end"])
            if any(c.isalnum() for c in item["text"]) and not all(
                    i in covered for i in span if snippet.text[i].isalnum()):
                left = snippet.text[max(0, item["start"] - 40):item["start"]]
                right = snippet.text[item["end"]:item["end"] + 25]
                print(f"{snippet.doc_id} {item['label']:<15} {left!r} [{item['text']}] {right!r}")
    return 0


def _jsonable(results: dict) -> dict:
    return json.loads(json.dumps(results, default=lambda value: dict(value)
                                 if isinstance(value, Counter) else str(value)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-systems", action="store_true",
                        help="include the tagger, NER and reference systems (needs the benchmark extra)")
    parser.add_argument("--split", choices=("dev", "heldout", "all"), default="heldout")
    parser.add_argument("--misses", action="store_true",
                        help="print the missed entities of the rules (dev part only)")
    parser.add_argument("--out", type=Path, help="directory for results.json and results.md")
    args = parser.parse_args(argv)
    detectors: dict[str, Detector] = {
        RULES: lambda text: [(span.start, span.end) for span in find_all_phi(text)],
    }
    with tempfile.TemporaryDirectory(prefix="medanonymize-independent-") as work:
        if args.all_systems:
            from benchmarks.baselines import final_detectors

            detectors, _ = final_detectors(Path(work))
        if args.misses:
            if args.split != "dev":
                parser.error("--misses is for the dev part")
            return _print_misses(detectors, load_split("dev"))
        results = _jsonable(evaluate(detectors, args.split))
    default = OUTPUT if args.split == "heldout" else OUTPUT / args.split
    output = args.out or (default if args.all_systems else None)
    summary = markdown(results)
    if output is None:
        print(summary)
    else:
        output.mkdir(parents=True, exist_ok=True)
        (output / "results.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (output / "results.md").write_text(summary, encoding="utf-8")
    return 0
