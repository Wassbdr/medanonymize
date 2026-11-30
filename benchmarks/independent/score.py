"""Score every system on annotated snippets that the rule author did not write.

Source: `data/templates.txt` of aphp/eds-pseudo (BSD 3-Clause), fictitious text
written by that project's authors, vendored unchanged. The set is reporting only:
no rule, guard or threshold is tuned on it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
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


def evaluate(detectors: Mapping[str, Detector], snippets: list[Snippet] | None = None) -> dict:
    snippets = load() if snippets is None else snippets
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
        "source": SOURCE, "snippets": len(snippets),
        "characters": sum(len(snippet.text) for snippet in snippets),
        "systems": systems,
    }


def markdown(results: dict) -> str:
    source = results["source"]
    systems = results["systems"]
    labels = sorted({label for r in systems.values() for label in r["gold"]},
                    key=lambda label: -next(iter(systems.values()))["gold"].get(label, 0))
    lines = [
        "# Independent held-out set", "",
        f"{results['snippets']} annotated snippets ({results['characters']} characters) from "
        f"[`{source['path']}`]({source['repository']}/blob/{source['commit']}/{source['path']}) "
        f"of aphp/eds-pseudo, {source['licence']}, commit `{source['commit'][:7]}`, vendored "
        "unchanged. Its authors describe the text as entirely fictitious. They wrote the "
        "snippets and the annotations; nobody who wrote the MedAnonymize rules did.", "",
        "Reporting only: no rule, guard or threshold was tuned on this set, and it was scored "
        "once the rules were frozen. Each system receives the snippet text directly, without "
        "PDF rendering. The set has no keep phrases, so over-masking is reported as character "
        "precision. The source generator, which substitutes names drawn from public civil "
        "registers, is not used. No model weights from that project are involved.", "",
        "Regenerate: `python -m benchmarks.independent --all-systems`", "",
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


def _jsonable(results: dict) -> dict:
    return json.loads(json.dumps(results, default=lambda value: dict(value)
                                 if isinstance(value, Counter) else str(value)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-systems", action="store_true",
                        help="include the six reference systems (needs the benchmark extra)")
    parser.add_argument("--out", type=Path, help="directory for results.json and results.md")
    args = parser.parse_args(argv)
    detectors: dict[str, Detector] = {
        RULES: lambda text: [(span.start, span.end) for span in find_all_phi(text)],
    }
    with tempfile.TemporaryDirectory(prefix="medanonymize-independent-") as work:
        if args.all_systems:
            from benchmarks.baselines import final_detectors

            detectors, _ = final_detectors(Path(work))
        results = _jsonable(evaluate(detectors))
    output = args.out or (OUTPUT if args.all_systems else None)
    summary = markdown(results)
    if output is None:
        print(summary)
    else:
        output.mkdir(parents=True, exist_ok=True)
        (output / "results.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (output / "results.md").write_text(summary, encoding="utf-8")
    return 0
