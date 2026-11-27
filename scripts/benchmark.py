#!/usr/bin/env python3
"""
Benchmark sur PDF fictifs : comptes rendus générés, en PDF texte et en PDF scanné.

Chaque compte rendu est généré avec une graine fixe par `medanonymize.synthetic`,
annoté exactement (identifiants à masquer, termes cliniques à préserver), écrit en
PDF texte puis rastérisé (200 dpi, JPEG) pour simuler un scan passé à l'OCR.

Mesures, par mode (`rules`, et `model` si le modèle est installé) et par variante :
  * rappel par entité    : identifiant entièrement couvert par un masque ;
  * précision par entité : masque posé sur un identifiant réel (chevauchement) ;
  * identifiants fuités  : valeur encore lisible dans la sortie, en-tête compris
                           (tolérance d'une faute de frappe pour les noms OCRisés) ;
  * termes sur-masqués   : terme clinique annoté touché par un masque.

    python scripts/benchmark.py                    # règles seules, 20 CR x 2 variantes
    python scripts/benchmark.py --mode model       # nécessite le modèle eds-pseudo
    python scripts/benchmark.py --make-sample cr.pdf
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import sys
import tempfile
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from medanonymize.extraction import extract  # noqa: E402
from medanonymize.pipeline import anonymize_text, find_all_phi  # noqa: E402
from medanonymize.synthetic import (  # noqa: E402
    generate_reports,
    write_scanned_pdf,
    write_text_pdf,
)

#: Labels prédits ramenés au vocabulaire des annotations.
PRED_LABEL = {"PRENOM": "NOM"}
LABELS = ["NOM", "DATE", "DATE_NAISSANCE", "IPP", "NDA", "SECU", "ID_PRO", "TEL", "MAIL",
          "ADRESSE", "ZIP", "VILLE", "HOPITAL", "IBAN"]


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def _locate(value: str, text: str, start: int = 0) -> tuple[int, int] | None:
    """Retrouver `value` dans le texte extrait (espaces, retours et casse tolérés)."""
    tokens = [re.escape(t) for t in value.split()]
    pattern = r"[\s*_]+".join(tokens)
    match = re.compile(pattern, re.IGNORECASE).search(text, start)
    return (match.start(), match.end()) if match else None


def _levenshtein_le1(a: str, b: str) -> bool:
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) <= 1
    if len(a) > len(b):
        a, b = b, a
    for i in range(len(b)):
        if b[:i] + b[i + 1:] == a:
            return True
    return False


def _leaked(entity: dict, output: str) -> bool:
    """La valeur reste-t-elle lisible dans la sortie ?"""
    if entity["label"] == "NOM":
        words = set(re.findall(r"[a-z0-9]+", _norm(output)))
        for token in re.findall(r"[a-z0-9]+", _norm(entity["text"])):
            if len(token) < 3:
                continue
            if token in words or (len(token) >= 5 and any(
                    _levenshtein_le1(token, w) for w in words if abs(len(w) - len(token)) <= 1)):
                return True
        return False
    squash = re.sub(r"[^a-z0-9@]", "", _norm(entity["text"]))
    return bool(squash) and squash in re.sub(r"[^a-z0-9@]", "", _norm(output))


def _covered(start: int, end: int, text: str, spans) -> bool:
    masked = set()
    for span in spans:
        masked.update(range(span.start, span.end))
    return all(i in masked for i in range(start, end) if text[i].isalnum())


def evaluate_document(report, pdf: Path, nlp, mode: str) -> dict:
    t0 = time.perf_counter()
    result = extract(pdf)
    body = result.body
    spans = find_all_phi(body, nlp, ocr=result.ocr_used)
    output = anonymize_text(body, nlp, require_model=mode == "model", date_mode="tag",
                            seed=pdf.name, ocr=result.ocr_used)
    elapsed = time.perf_counter() - t0

    # Les annotations sont dans l'ordre du texte : un curseur unique évite d'ancrer
    # « Fontaine » dans « Hélène Fontaine » quelques lignes plus haut.
    gold, cursor = [], 0
    for entity in report.entities:
        found = None
        if entity["zone"] == "corps":
            found = _locate(entity["text"], body, cursor)
            if found:
                cursor = found[1]
        gold.append({**entity, "found": found})

    per = defaultdict(lambda: {"gold": 0, "tp_gold": 0, "pred": 0, "tp_pred": 0})
    for g in gold:
        if g["found"]:
            per[g["label"]]["gold"] += 1
            per[g["label"]]["tp_gold"] += _covered(*g["found"], body, spans)
    located = [g["found"] for g in gold if g["found"]]
    for span in spans:
        label = PRED_LABEL.get(span.label, span.label)
        per[label]["pred"] += 1
        per[label]["tp_pred"] += any(s < span.end and span.start < e for s, e in located)

    # Une valeur répétée (le nom du patient cité cinq fois) compte une fois : la
    # question est « cet identifiant reste-t-il lisible dans la sortie ? ».
    distinct = {(g["label"], _norm(g["text"])): g for g in gold}
    leaks = [{"doc": report.doc_id, "label": g["label"], "text": g["text"]}
             for g in distinct.values() if _leaked(g, output)]

    over, lost = [], 0
    for term in report.keep:
        found = _locate(term["text"], body, 0)
        if not found:
            lost += 1
            continue
        if any(s.start < found[1] and found[0] < s.end for s in spans):
            over.append({"doc": report.doc_id, "text": term["text"]})

    return {
        "output": output,
        "per_label": dict(per), "leaks": leaks, "over_masked": over,
        "keep_total": len(report.keep), "keep_lost_extraction": lost,
        "entities_total": len(distinct),
        "entities_in_body": sum(1 for g in gold if g["found"]),
        "seconds": elapsed, "ocr_used": result.ocr_used,
    }


def aggregate(docs: list[dict]) -> dict:
    per = defaultdict(lambda: {"gold": 0, "tp_gold": 0, "pred": 0, "tp_pred": 0})
    for doc in docs:
        for label, c in doc["per_label"].items():
            for k, v in c.items():
                per[label][k] += v
    table = {}
    for label in LABELS + sorted(set(per) - set(LABELS)):
        c = per.get(label)
        if not c or (c["gold"] == 0 and c["pred"] == 0):
            continue
        table[label] = {
            **c,
            "recall": c["tp_gold"] / c["gold"] if c["gold"] else None,
            "precision": c["tp_pred"] / c["pred"] if c["pred"] else None,
        }
    gold = sum(c["gold"] for c in per.values())
    pred = sum(c["pred"] for c in per.values())
    return {
        "per_label": table,
        "recall": sum(c["tp_gold"] for c in per.values()) / gold if gold else None,
        "precision": sum(c["tp_pred"] for c in per.values()) / pred if pred else None,
        "leaks": [x for d in docs for x in d["leaks"]],
        "entities_total": sum(d["entities_total"] for d in docs),
        "over_masked": [x for d in docs for x in d["over_masked"]],
        "keep_total": sum(d["keep_total"] for d in docs),
        "keep_lost_extraction": sum(d["keep_lost_extraction"] for d in docs),
        "seconds_per_doc": sum(d["seconds"] for d in docs) / len(docs),
        "documents": len(docs),
    }


def _pct(x) -> str:
    return "—" if x is None else f"{100 * x:.1f} %"


def to_markdown(results: dict) -> str:
    setup = results["setup"]
    lines = [
        f"Setup : {setup['documents']} CR fictifs × 2 variantes (texte, scan 200 dpi), "
        f"graine {setup['seed']}, dates en mode `tag`, CPU {setup['cpu']}, "
        f"OCR {setup['tesseract'] or 'absent'}.",
        "",
    ]
    for mode, variants in results["modes"].items():
        if "error" in variants:
            lines += [f"**Mode `{mode}`** : non mesuré — {variants['error']}", ""]
            continue
        lines += [f"**Mode `{mode}`**", "",
                  "| Entité | Rappel texte | Précision texte | Rappel scan | Précision scan |",
                  "|---|---:|---:|---:|---:|"]
        labels = list(dict.fromkeys(list(variants["texte"]["per_label"]) +
                                    list(variants["scan"]["per_label"])))
        for label in labels:
            t = variants["texte"]["per_label"].get(label, {})
            s = variants["scan"]["per_label"].get(label, {})
            lines.append(f"| {label} | {_pct(t.get('recall'))} | {_pct(t.get('precision'))} | "
                         f"{_pct(s.get('recall'))} | {_pct(s.get('precision'))} |")
        t, s = variants["texte"], variants["scan"]
        lines.append(f"| **Total** | **{_pct(t['recall'])}** | **{_pct(t['precision'])}** | "
                     f"**{_pct(s['recall'])}** | **{_pct(s['precision'])}** |")
        lines += ["",
                  "| | Texte | Scan |", "|---|---:|---:|",
                  f"| Identifiants distincts encore lisibles (en-tête compris) | {len(t['leaks'])} / {t['entities_total']} "
                  f"| {len(s['leaks'])} / {s['entities_total']} |",
                  f"| Termes cliniques sur-masqués | {len(t['over_masked'])} / {t['keep_total']} "
                  f"| {len(s['over_masked'])} / {s['keep_total']} |",
                  f"| Termes cliniques perdus à l'extraction | {t['keep_lost_extraction']} "
                  f"| {s['keep_lost_extraction']} |",
                  f"| Temps moyen par document | {t['seconds_per_doc']:.2f} s "
                  f"| {s['seconds_per_doc']:.2f} s |", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--n", type=int, default=20, help="nombre de comptes rendus")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--mode", choices=("rules", "model", "all"), default="all",
                        help="all = règles, puis modèle s'il est installé")
    parser.add_argument("--out", default=str(ROOT / "benchmark"), help="dossier des résultats")
    parser.add_argument("--pdf-dir", help="conserver les PDF générés dans ce dossier")
    parser.add_argument("--make-sample", metavar="PDF", help="écrire un CR fictif et quitter")
    args = parser.parse_args(argv)

    if args.make_sample:
        report = generate_reports(1, args.seed)[0]
        write_text_pdf(report, Path(args.make_sample))
        print(f"CR fictif écrit : {args.make_sample}")
        return 0

    from medanonymize.ocr import ocr_version
    from medanonymize.phi_model import model_is_installed

    modes = ["rules", "model"] if args.mode == "all" else [args.mode]
    reports = generate_reports(args.n, args.seed)
    pdf_dir = Path(args.pdf_dir) if args.pdf_dir else Path(tempfile.mkdtemp(prefix="medanon-bench-"))
    pdf_dir.mkdir(parents=True, exist_ok=True)
    pdfs = []
    for report in reports:
        text_pdf = write_text_pdf(report, pdf_dir / f"{report.doc_id}_texte.pdf")
        scan_pdf = write_scanned_pdf(text_pdf, pdf_dir / f"{report.doc_id}_scan.pdf")
        pdfs.append((report, text_pdf, scan_pdf))

    results = {
        "setup": {
            "documents": len(reports), "seed": args.seed,
            "cpu": platform.processor() or platform.machine(),
            "python": platform.python_version(), "tesseract": ocr_version(),
            "command": "python scripts/benchmark.py " + " ".join(argv or sys.argv[1:]),
        },
        "modes": {},
    }
    try:
        import os

        cpu = next((line.split(":", 1)[1].strip() for line in open("/proc/cpuinfo")
                    if line.startswith("model name")), None)
        results["setup"]["cpu"] = f"{cpu} ({os.cpu_count()} vCPU)" if cpu else results["setup"]["cpu"]
    except OSError:
        pass

    for mode in modes:
        nlp = None
        if mode == "model":
            if not model_is_installed():
                results["modes"][mode] = {"error": "modèle eds-pseudo non installé "
                                          "(`medanonymize download-model`)"}
                continue
            from medanonymize.phi_model import load_model

            nlp = load_model()
        variants = {}
        for variant, index in (("texte", 1), ("scan", 2)):
            docs = [evaluate_document(item[0], item[index], nlp, mode) for item in pdfs]
            variants[variant] = aggregate(docs)
            v = variants[variant]
            print(f"[{mode}/{variant}] rappel {_pct(v['recall'])}, précision "
                  f"{_pct(v['precision'])}, fuites {len(v['leaks'])}, sur-masqués "
                  f"{len(v['over_masked'])}", flush=True)
        results["modes"][mode] = variants

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    (out / "results.md").write_text(to_markdown(results), encoding="utf-8")
    print(to_markdown(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
