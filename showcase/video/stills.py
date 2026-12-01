#!/usr/bin/env python3
"""Still images in the shared identity: pipeline diagram, poster, video thumbnails."""

from __future__ import annotations

import subprocess
import sys

from data import ROOT, RULES, TAGGER, pct
from draw import H, W, canvas, panel, rgb, text
from explainer import Scenes
from PIL import Image, ImageDraw

sys.path.insert(0, str(ROOT / "showcase"))
import style  # noqa: E402

SHOWCASE = ROOT / "showcase"
STAGES = [
    ("PDF", ["text layer", "or page image"], style.BOX),
    ("Scan OCR", ["deskew, upscale", "Tesseract word boxes"], style.BOX),
    ("Layout", ["columns, rows, table cells", "one copy of page banners"], style.BOX),
    ("Clinical body", ["letterhead and footer", "set apart from the body"], style.KEEP),
    ("Rules + guards", ["formats, names in context,", "clinical terms kept"], style.MASK),
    ("Replacement", ["numbered tags, keyed", "date shift per patient"], style.MASK),
    ("Review", ["local UI, CLI batch,", "JSON spans and report"], style.TEXT),
]
THUMBS = {"demo": 17.0, "explainer": 31.0}


def diagram() -> None:
    width, height = 2240, 520
    image = Image.new("RGB", (width, height), style.BG)
    draw = ImageDraw.Draw(image, "RGBA")
    box_w, gap, top = 272, 36, 150
    left = (width - len(STAGES) * box_w - (len(STAGES) - 1) * gap) // 2
    text(draw, (left, 44), "MedAnonymize pipeline", 40, style.TEXT, "SemiBold")
    text(draw, (width - left, 56), "everything runs on the local machine", 28, style.MUTED,
         anchor="ra")
    for index, (title, lines, colour) in enumerate(STAGES):
        x = left + index * (box_w + gap)
        panel(draw, (x, top, x + box_w, top + 210), style.PANEL, colour, width=3)
        text(draw, (x + 20, top + 22), f"{index + 1}", 24, colour, "SemiBold", mono=True)
        text(draw, (x + 20, top + 58), title, 32, style.TEXT, "SemiBold")
        for row, line in enumerate(lines):
            text(draw, (x + 20, top + 114 + row * 34), line, 21, style.MUTED)
        if index:
            y = top + 105
            draw.line((x - gap + 4, y, x - 8, y), fill=(*rgb(style.MUTED), 255), width=4)
            draw.polygon([(x - 2, y), (x - 16, y - 9), (x - 16, y + 9)], fill=(*rgb(style.MUTED), 255))
    x = left + 4 * (box_w + gap)
    panel(draw, (x, top + 240, x + box_w, top + 320), style.BG, style.LINE, width=2)
    text(draw, (x + 20, top + 252), "optional local NER", 24, style.TEXT, "Medium")
    text(draw, (x + 20, top + 284), "public weights, same guards", 20, style.MUTED)
    draw.line((x + box_w // 2, top + 240, x + box_w // 2, top + 212), fill=(*rgb(style.LINE), 255),
              width=3)
    image.save(SHOWCASE / "pipeline.png", optimize=True)


def poster(scenes: Scenes) -> None:
    image, draw = canvas()
    text(draw, (96, 56), "MedAnonymize", 76, style.TEXT, "SemiBold")
    text(draw, (96, 152), "Local extraction and pseudonymisation of French medical report PDFs, "
         "scans included", 36, style.MUTED)
    x, y = 96, 240
    page = scenes.page.resize((round(scenes.page.width * 0.86), round(scenes.page.height * 0.86)))
    k = page.width / scenes.scan.width
    panel(draw, (x - 10, y - 10, x + page.width + 10, y + page.height + 10), style.PAPER,
          style.LINE, 6)
    image.paste(page, (x, y))
    for word in scenes.words:
        bx, by, bw, bh = word["box"]
        draw.rectangle((x + bx * k, y + by * k, x + (bx + bw) * k, y + (by + bh) * k),
                       outline=(*rgb(style.BOX), 255), width=2)
    text(draw, (x, y + page.height + 22), f"{len(scenes.words)} OCR word boxes",
         26, style.BOX, "SemiBold", mono=True)
    right = x + page.width + 60
    panel(draw, (right, 230, W - 96, 660))
    scenes.code(draw, scenes.tag_lines[:8], (right + 34, 262), 26)
    independent = scenes.data["numbers"]["independent"]
    ours, tagger = independent["systems"][RULES], independent["systems"][TAGGER]
    own = scenes.data["numbers"]["hard"]["text/letter"][TAGGER]
    figures = [
        (pct(tagger["caught"], tagger["gold"]), "masked, rules + local tagger"),
        (pct(ours["caught"], ours["gold"]), "masked, rules only"),
        (f"{own['keep_touched']}/{own['keep_total']}", "clinical phrases touched*"),
    ]
    width = (W - 96 - right - 2 * 24) / 3
    for index, (value, label) in enumerate(figures):
        left = right + index * (width + 24)
        panel(draw, (left, 690, left + width, 880))
        text(draw, (left + 28, 706), value, 84, style.KEEP if index == 2 else style.MASK, "SemiBold")
        text(draw, (left + 28, 822), label, 25, style.MUTED)
    text(draw, (right, 906), f"Independent held-out part: {independent['snippets']} snippets by the eds-pseudo authors. "
         "*Author-written hard set.", 26, style.MUTED)
    text(draw, (right, 946), "Pseudonymisation is not anonymisation: review the output.", 26,
         style.MASK, "Medium")
    image.resize((1280, 720), Image.Resampling.LANCZOS).save(SHOWCASE / "poster.png", optimize=True)


def thumbnail(name: str, at: float) -> None:
    """Frame of the video with a play mark, used as the README link to the MP4."""
    target = SHOWCASE / "videos" / f"{name}.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(at), "-i",
                    str(SHOWCASE / "videos" / f"{name}.mp4"), "-frames:v", "1", str(target)],
                   check=True)
    image = Image.open(target).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(image, "RGBA")
    cx, cy, r = 640, 360, 64
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*rgb(style.BG), 225),
                 outline=(*rgb(style.MASK), 255), width=5)
    draw.polygon([(cx - 20, cy - 30), (cx - 20, cy + 30), (cx + 34, cy)], fill=(*rgb(style.MASK), 255))
    image.save(target, optimize=True)


def main() -> int:
    assert (W, H) == (1920, 1080)
    diagram()
    poster(Scenes())
    for name, at in THUMBS.items():
        if (SHOWCASE / "videos" / f"{name}.mp4").exists():
            thumbnail(name, at)
    print("pipeline.png, poster.png, video thumbnails")
    return 0


if __name__ == "__main__":
    sys.exit(main())
