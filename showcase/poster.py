#!/usr/bin/env python3
"""
Affiche 1280x720 : CR fictif original | sortie pseudonymisée, entités en couleur.

La sortie est calculée ici même par le pipeline (mode règles), et les chiffres du
bandeau sont lus dans `benchmarks/results.json` produit par `make bench`.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import textwrap
from pathlib import Path

from common import ROOT, demo_pdf, demo_report
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(ROOT / "scripts"))

W, H = 1280, 720
COLORS = {
    "NOM": "#f4a3a3", "DATE": "#a9cdf5", "DATE_NAISSANCE": "#a9cdf5", "ADRESSE": "#f7d58b",
    "ZIP": "#f7d58b", "CODE_POSTAL": "#f7d58b", "VILLE": "#f7d58b", "TEL": "#b9e4b0",
    "TELEPHONE": "#b9e4b0", "MAIL": "#b9e4b0", "EMAIL": "#b9e4b0", "SECU": "#d7b8f0",
    "NIR": "#d7b8f0", "IBAN": "#d7b8f0", "HOPITAL": "#9fe0dc", "IPP": "#d7b8f0",
    "NDA": "#d7b8f0", "ID_PRO": "#d7b8f0",
}
LEGEND = [("Noms", "#f4a3a3"), ("Dates", "#a9cdf5"), ("Adresse, ville", "#f7d58b"),
          ("Téléphone, mail", "#b9e4b0"), ("NIR, IBAN", "#d7b8f0"), ("Établissement", "#9fe0dc")]


def font(size: int, bold: bool = False):
    path = font_manager.findfont(font_manager.FontProperties(
        family="DejaVu Sans", weight="bold" if bold else "normal"))
    return ImageFont.truetype(path, size)


def layout(text: str, marks: list[tuple[int, int, str]], width_chars: int):
    """Découper en lignes et reporter les marques (offsets) ligne par ligne."""
    lines = []
    for paragraph in re.finditer(r"[^\n]+", text):
        para, offset = paragraph[0], paragraph.start()
        wrapped = textwrap.wrap(para, width_chars, break_long_words=False) or [""]
        cursor = 0
        for line in wrapped:
            start = para.index(line, cursor)
            cursor = start + len(line)
            a, b = offset + start, offset + start + len(line)
            lm = [(max(s, a) - a, min(e, b) - a, lab) for s, e, lab in marks if s < b and e > a]
            lines.append((line, lm))
    return lines


def draw_column(draw, x, y, w, h, title, text, marks, fnt):
    draw.rounded_rectangle((x, y, x + w, y + h), 12, fill="#ffffff", outline="#d8dde6")
    draw.text((x + 18, y + 12), title, font=font(17, True), fill="#1f2a44")
    char_w = fnt.getlength("n")
    lines = layout(text, marks, int((w - 36) / char_w))
    ty, line_h = y + 46, 17
    for line, lm in lines:
        if ty > y + h - line_h - 8:
            draw.text((x + 18, ty), "…", font=fnt, fill="#556")
            break
        for s, e, lab in lm:
            x0 = x + 18 + fnt.getlength(line[:s])
            x1 = x + 18 + fnt.getlength(line[:e])
            draw.rounded_rectangle((x0 - 1, ty - 1, x1 + 1, ty + line_h - 3), 4,
                                   fill=COLORS.get(lab, "#ddd"))
        draw.text((x + 18, ty), line, font=fnt, fill="#1b1b1b")
        ty += line_h


def main() -> int:
    from benchmark import _locate
    from medanonymize.extraction import extract
    from medanonymize.pipeline import anonymize_text

    report = demo_report()
    with tempfile.TemporaryDirectory() as tmp:
        body = extract(demo_pdf(Path(tmp) / "cr_demo.pdf")).body
    output = anonymize_text(body, None, require_model=False, date_mode="tag")

    marks, cursor = [], 0
    for ent in report.entities:
        if ent["zone"] != "corps":
            continue
        found = _locate(ent["text"], body, cursor)
        if found:
            cursor = found[1]
            marks.append((*found, ent["label"]))
    out_marks = [(m.start(), m.end(), m.group(1)) for m in re.finditer(r"<([A-Z_]+)>", output)]

    img = Image.new("RGB", (W, H), "#eef1f6")
    d = ImageDraw.Draw(img)
    d.text((40, 22), "MedAnonymize", font=font(30, True), fill="#1f2a44")
    d.text((40 + font(30, True).getlength("MedAnonymize") + 18, 34), "pseudonymisation locale de comptes rendus médicaux PDF (français)",
           font=font(18), fill="#3b4660")
    fnt = font(12)
    draw_column(d, 40, 76, 580, 500, "Compte rendu fictif (PDF d'entrée)", body, marks, fnt)
    draw_column(d, 660, 76, 580, 500, "Sortie pseudonymisée (mode règles, sur le poste)",
                output, out_marks, fnt)
    d.polygon([(626, 316), (654, 326), (626, 336)], fill="#1f2a44")

    lx = 40
    for name, color in LEGEND:
        d.rounded_rectangle((lx, 590, lx + 16, 606), 4, fill=color)
        d.text((lx + 22, 589), name, font=font(14), fill="#1f2a44")
        lx += 34 + font(14).getlength(name) + 12

    results = json.loads((ROOT / "benchmarks" / "results.json").read_text(encoding="utf-8"))
    t = results["groups"]["main / text"]["MedAnonymize"]
    s = results["groups"]["main / scan"]["MedAnonymize"]
    recall = [100 * sum(r["caught"].values()) / sum(r["gold"].values()) for r in (t, s)]
    line1 = (f"Rappel {recall[0]:.1f} % (PDF texte) · {recall[1]:.1f} % (scan, OCR)"
             f"   ·   {t['over_masked']}/{t['keep_total']} termes cliniques sur-masqués"
             f"   ·   {(t['extract_seconds'] + t['detect_seconds']) / t['docs']:.2f} s/CR")
    setup = results["setup"]
    line2 = (f"Jeu principal : {t['docs']} CR fictifs par variante, graines "
             f"{', '.join(map(str, setup['seeds']))}, règles seules, "
             f"CPU {setup['cpu']} ({setup['cores']} vCPU) · make bench")
    d.text((40, 626), line1, font=font(19, True), fill="#1f2a44")
    d.text((40, 658), line2, font=font(13), fill="#3b4660")
    d.text((40, 682), "Données 100 % fictives. Pseudonymisation ≠ anonymisation : relecture humaine requise.",
           font=font(13), fill="#8a3b12")

    target = Path(__file__).resolve().parent / "poster.png"
    img.save(target, optimize=True)
    print(f"Affiche : {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
