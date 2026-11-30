#!/usr/bin/env python3
"""Explainer video: a scanned letter becomes word boxes, layout, decisions, then tags.

Every structure drawn is the one the pipeline produced for the fictitious letter of
`data.py` (build/data.json); every number comes from the benchmark result files.
"""

from __future__ import annotations

import json
import sys

from data import BUILD, NER, ROOT, RULES, TAGGER, pct
from draw import (
    H,
    W,
    canvas,
    caption,
    ease,
    fit,
    header,
    lerp,
    mix,
    panel,
    render,
    rgb,
    span,
    text,
)
from PIL import Image, ImageDraw

sys.path.insert(0, str(ROOT / "showcase"))
import style  # noqa: E402

OUT = ROOT / "showcase" / "videos" / "explainer.mp4"
REPO = "github.com/Wassbdr/classify_extract"
PAGE_BOX = (620, 770)            # full page on the left
ZOOM_BOX = (1010, 770)           # moving close-up on the right
ZOOM = 0.62                      # close-up pixels per scan pixel
COLS = 78                        # characters per line of pipeline text
SHORT = {RULES: "MedAnonymize rules", NER: "MedAnonymize rules + NER",
         TAGGER: "MedAnonymize rules + tagger",
         "Presidio + French recognizers": "Presidio + French recognizers",
         "GLiNER alone": "GLiNER alone", "Philter stock": "Philter",
         "Presidio repo config": "Presidio, stock config", "spaCy fr_core_news_lg": "spaCy fr_core_news_lg"}


class Scenes:
    def __init__(self) -> None:
        self.data = json.loads((BUILD / "data.json").read_text(encoding="utf-8"))
        self.ocr, self.det = self.data["ocr"], self.data["detection"]
        self.scan = Image.open(BUILD / "scan.png").convert("RGB")
        self.source = Image.open(BUILD / "scan_source.png").convert("RGB")
        self.page = fit(self.scan, PAGE_BOX)
        self.source_page = fit(self.source, PAGE_BOX)
        self.k = self.page.width / self.scan.width
        self.close = self.scan.resize((round(self.scan.width * ZOOM), round(self.scan.height * ZOOM)),
                                      Image.Resampling.LANCZOS)
        self.words = self.ocr["words"]
        self.rows = self.ocr["rows"]
        self.excerpt()

    # ------------------------------------------------------------------ helpers

    def page_origin(self) -> tuple[int, int]:
        return 96 + (PAGE_BOX[0] - self.page.width) // 2, 190

    def paste_page(self, image, draw, page=None) -> tuple[int, int]:
        x, y = self.page_origin()
        panel(draw, (x - 10, y - 10, x + self.page.width + 10, y + self.page.height + 10),
              style.PAPER, style.LINE, 6)
        image.paste(page or self.page, (x, y))
        return x, y

    def closeup(self, image, draw, centre_y: float, boxes, alpha: float = 1.0) -> None:
        """Close-up of the scan around `centre_y` (scan pixels) with `boxes` drawn on it."""
        left, top = 814, 190
        width, height = ZOOM_BOX
        view_h = height / ZOOM
        y0 = min(max(centre_y - view_h / 2, 0), self.scan.height - view_h)
        x0 = max(0, (self.scan.width - width / ZOOM) / 2)
        crop = self.close.crop((round(x0 * ZOOM), round(y0 * ZOOM),
                                round(x0 * ZOOM) + width, round(y0 * ZOOM) + height))
        layer = ImageDraw.Draw(crop, "RGBA")
        for (bx, by, bw, bh), colour, fill, line in boxes:
            if by + bh < y0 or by > y0 + view_h:
                continue
            rect = ((bx - x0) * ZOOM, (by - y0) * ZOOM, (bx + bw - x0) * ZOOM, (by + bh - y0) * ZOOM)
            layer.rectangle(rect, fill=(*rgb(colour), fill), outline=(*rgb(colour), 255), width=line)
        panel(draw, (left - 10, top - 10, left + width + 10, top + height + 10), style.PAPER,
              style.LINE, 6)
        image.paste(crop, (left, top))
        px, py = self.page_origin()
        draw.rectangle((px, py + y0 * self.k, px + self.page.width, py + (y0 + view_h) * self.k),
                       outline=(*rgb(style.MASK), 255), width=4)

    def excerpt(self) -> None:
        """Window of pipeline text around the surname/diagnosis collision, wrapped."""
        full = self.det["text"]
        start = full.index("Cher ")
        start = full.rfind("\n", 0, start) + 1
        end = full.index("Personne de confiance")
        end = full.index("\n", end)
        kinds = [None] * len(full)
        for index, entity in enumerate(self.det["entities"]):
            for i in range(entity["start"], entity["end"]):
                kinds[i] = ("mask", index)
        for index, guard in enumerate(self.det["guards"]):
            for i in range(guard["start"], guard["end"]):
                if kinds[i] is None:
                    kinds[i] = ("keep", index)
        self.window = (start, end)
        self.clear_lines = wrap([(full[i], kinds[i]) for i in range(start, end)])
        tagged, i = [], start
        while i < end:
            kind = kinds[i]
            if kind and kind[0] == "mask":
                entity = self.det["entities"][kind[1]]
                tagged += [(c, kind) for c in entity["tag"]]
                i = entity["end"]
            else:
                tagged.append((full[i], kind))
                i += 1
        self.tag_lines = wrap(tagged)

    def code(self, draw, lines, origin, size: int, reveal: float = 1.0, mask_alpha: float = 1.0,
             keep_alpha: float = 1.0, focus=None) -> None:
        """Monospace text; identifiers on the mask colour, guarded clinical text underlined."""
        x0, y0 = origin
        advance = draw.textlength("M", font=_mono(size))
        height = round(size * 1.62)
        total = sum(len(line) for line in lines)
        shown, count = round(total * reveal), 0
        for row, line in enumerate(lines):
            y = y0 + row * height
            for col, (char, kind) in enumerate(line):
                count += 1
                x = x0 + col * advance
                lit = count <= shown and kind is not None and (focus is None or kind in focus)
                if lit and kind[0] == "mask" and mask_alpha > 0:
                    draw.rectangle((x, y - 3, x + advance + 1, y + size + 9),
                                   fill=(*rgb(style.MASK), round(255 * mask_alpha)))
                    colour = mix(style.TEXT, style.BG, mask_alpha)
                elif lit and kind[0] == "keep" and keep_alpha > 0:
                    draw.rectangle((x, y + size + 6, x + advance + 1, y + size + 10),
                                   fill=(*rgb(style.KEEP), round(255 * keep_alpha)))
                    colour = mix(style.TEXT, style.KEEP, keep_alpha)
                else:
                    colour = rgb(style.TEXT)
                if char.strip():
                    draw.text((x, y), char, font=_mono(size), fill=colour)

    # ------------------------------------------------------------------- scenes

    def title(self, t, d):
        image, draw = canvas()
        a = span(t, 0.2, 0.8)
        text(draw, (W / 2, 400), "MedAnonymize", 120, style.TEXT, "SemiBold", anchor="mm", alpha=a)
        text(draw, (W / 2, 520), "How a scanned French medical letter becomes pseudonymised text,",
             44, style.MUTED, anchor="mm", alpha=span(t, 0.8, 0.8))
        text(draw, (W / 2, 580), "on one machine, with no network connection.", 44, style.MUTED,
             anchor="mm", alpha=span(t, 0.8, 0.8))
        text(draw, (W / 2, 720), "Every document shown is fictitious.", 32, style.MASK, "Medium",
             anchor="mm", alpha=span(t, 1.6, 0.8))
        return image

    def deskew(self, t, d):
        image, draw = canvas()
        header(draw, "1 / 5  SCAN", "The input is a picture of a page")
        turn = span(t, 2.6, 2.0)
        angle = self.ocr["skew"] * (1 - turn)
        page = self.source_page.rotate(-angle, Image.Resampling.BICUBIC, fillcolor=rgb(style.PAPER))
        x, y = self.paste_page(image, draw, page)
        guide = y + 0.262 * self.page.height
        draw.line((x, guide, x + self.page.width, guide), fill=(*rgb(style.BOX), 220), width=3)
        facts = [
            ("profile", f"{self.data['profile']} scan, {self.ocr['source_dpi']} dpi page image"),
            ("skew", f"{self.ocr['skew']:+.1f}° estimated from the row profile"),
            ("prepared", f"{self.ocr['width']} x {self.ocr['height']} px at {self.ocr['dpi']} dpi, rotated back"),
        ]
        for index, (key, value) in enumerate(facts):
            a = span(t, 0.8 + index * 1.5, 0.6)
            top = 300 + index * 150
            panel(draw, (860, top, 1790, top + 116), alpha=a)
            text(draw, (896, top + 22), key, 26, style.MUTED, mono=True, alpha=a)
            text(draw, (896, top + 58), value, 36, style.TEXT, "Medium", alpha=a)
        caption(draw, "The page is straightened before any character is read", span(t, 2.6, 0.6))
        return image

    def boxes(self, t, d):
        image, draw = canvas()
        header(draw, "2 / 5  OCR", "Tesseract returns words with positions, not text")
        progress = span(t, 0.6, d - 2.4)
        shown = round(len(self.words) * progress)
        x, y = self.paste_page(image, draw)
        for word in self.words[:shown]:
            bx, by, bw, bh = word["box"]
            draw.rectangle((x + bx * self.k, y + by * self.k, x + (bx + bw) * self.k,
                            y + (by + bh) * self.k), outline=(*rgb(style.BOX), 255), width=2)
        current = self.words[max(0, shown - 1)]["box"]
        centre = lerp(500, current[1], ease(min(1.0, progress * 6)))
        self.closeup(image, draw, centre, [(w["box"], style.BOX, 40, 3) for w in self.words[:shown]])
        text(draw, (1824, 62), f"{shown} / {len(self.words)} word boxes", 34, style.BOX, "SemiBold",
             mono=True, anchor="ra")
        caption(draw, "Each word keeps its box and a confidence score", span(t, 1.5, 0.6))
        return image

    def layout(self, t, d):
        image, draw = canvas()
        header(draw, "3 / 5  LAYOUT", "Boxes are grouped into columns, rows and table cells")
        progress = span(t, 0.8, d - 2.5)
        active = min(len(self.rows) - 1, int(len(self.rows) * progress))
        x, y = self.paste_page(image, draw)
        rects = []
        for index, row in enumerate(self.rows[:active + 1]):
            boxes = [self.words[i]["box"] for i in row["words"]]
            left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
            right, bottom = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
            colour = style.KEEP if row["table"] else style.BOX
            rects.append(((left - 8, top - 6, right - left + 16, bottom - top + 12), colour,
                          90 if index == active else 28, 4 if index == active else 2))
            draw.rectangle((x + left * self.k, y + top * self.k, x + right * self.k, y + bottom * self.k),
                           outline=(*rgb(colour), 255), width=2)
        # close-up on the left half of the right area, rebuilt text on the right half
        now = rects[-1][0]
        left_px, top_px, width, height = 760, 190, 520, 770
        scale = 0.36
        view_h = height / scale
        y0 = min(max(now[1] - view_h / 2, 0), self.scan.height - view_h)
        crop = self.scan.crop((0, round(y0), self.scan.width, round(y0 + view_h)))
        crop = crop.resize((round(self.scan.width * scale), height), Image.Resampling.BILINEAR)
        crop = crop.crop(((crop.width - width) // 2, 0, (crop.width - width) // 2 + width, height))
        shift = (self.scan.width * scale - width) / 2
        layer = ImageDraw.Draw(crop, "RGBA")
        for (bx, by, bw, bh), colour, fill, line in rects:
            layer.rectangle((bx * scale - shift, (by - y0) * scale, (bx + bw) * scale - shift,
                             (by + bh - y0) * scale), fill=(*rgb(colour), fill),
                            outline=(*rgb(colour), 255), width=line)
        panel(draw, (left_px - 10, top_px - 10, left_px + width + 10, top_px + height + 10),
              style.PAPER, style.LINE, 6)
        image.paste(crop, (left_px, top_px))
        panel(draw, (1320, 180, 1836, 970))
        text(draw, (1344, 198), "rebuilt text", 24, style.MUTED, mono=True)
        first = max(0, active - 14)
        for line, index in enumerate(range(first, active + 1)):
            row = self.rows[index]
            colour = style.KEEP if row["table"] else style.TEXT
            value = row["text"] if len(row["text"]) <= 37 else row["text"][:36] + "…"
            top = 244 + line * 46
            if index == active:
                draw.rounded_rectangle((1334, top - 6, 1822, top + 36), 6,
                                       fill=(*rgb(colour), 40))
            text(draw, (1344, top), value, 21, colour, mono=True)
        tables = sum(1 for row in self.rows[:active + 1] if row["table"])
        text(draw, (1824, 62), f"{active + 1} / {len(self.rows)} rows   {tables} table rows   "
             f"{self.ocr['columns']} columns", 28, style.BOX, "SemiBold", mono=True, anchor="ra")
        caption(draw, "Table rows keep their cells; letterhead columns are read one after the other",
                span(t, 1.5, 0.6))
        return image

    def decide(self, t, d):
        image, draw = canvas()
        header(draw, "4 / 5  RULES AND GUARDS", "Each span is decided on its context")
        panel(draw, (96, 190, 1824, 780))
        reveal = span(t, 0.3, 1.5)
        self.code(draw, self.clear_lines, (136, 226), 34, reveal, span(t, 2.0, 0.8), span(t, 6.0, 0.8))
        full = self.det["text"]
        name = next(e for e in self.det["entities"]
                    if self.window[0] <= e["start"] and "parkinson" in e["text"].lower())
        guard = next(g for g in self.det["guards"] if "maladie" in g["text"])
        cards = [
            (2.6, style.MASK, "identifier", f"« {name['text']} »", "Parkinson after a civility: a person, so it is masked"),
            (6.4, style.KEEP, "kept", f"« {guard['text']} »", "Alzheimer after « maladie d' »: a diagnosis, so it stays"),
        ]
        assert full[guard["start"]:guard["end"]] == guard["text"]
        for index, (start, colour, kind, value, why) in enumerate(cards):
            a = span(t, start, 0.7)
            left = 96 + index * 876
            panel(draw, (left, 806, left + 852, 964), style.PANEL, colour, alpha=a, width=3)
            text(draw, (left + 30, 824), kind, 26, colour, "SemiBold", mono=True, alpha=a)
            text(draw, (left + 30, 860), value, 36, style.TEXT, "SemiBold", alpha=a)
            text(draw, (left + 30, 912), why, 28, style.MUTED, alpha=a)
        counts = f"{len(self.det['entities'])} identifiers    {len(self.det['guards'])} guarded clinical spans"
        text(draw, (1824, 62), counts, 28, style.MASK, "SemiBold", mono=True, anchor="ra",
             alpha=span(t, 2.0, 0.8))
        return image

    def replace(self, t, d):
        image, draw = canvas()
        header(draw, "5 / 5  PSEUDONYMS AND DATES", "The same person gets the same tag; dates move together")
        panel(draw, (96, 190, 1824, 656))
        swap = span(t, 0.8, 1.2)
        lines = self.tag_lines if swap > 0.5 else self.clear_lines
        fade = abs(swap - 0.5) * 2
        repeated = None
        if t > 4.0:
            counts: dict = {}
            for line in self.tag_lines:
                for _, kind in line:
                    if kind and kind[0] == "mask" and self.det["entities"][kind[1]]["label"] == "NOM":
                        counts.setdefault(self.det["entities"][kind[1]]["tag"], set()).add(kind)
            repeated = max(counts.values(), key=len)
        layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        self.code(ImageDraw.Draw(layer, "RGBA"), lines[:8], (136, 218), 30, 1.0, 1.0, 1.0, repeated)
        layer.putalpha(layer.getchannel("A").point(lambda v: round(v * fade)))
        image.paste(layer, (0, 0), layer)
        if repeated:
            tag = self.det["entities"][next(iter(repeated))[1]]["tag"]
            a = span(t, 4.0, 0.6)
            text(draw, (136, 606), f"{tag} appears {len(repeated)} times here: one person, one tag, "
                 "across the document and the batch", 28, style.MASK, "Medium", alpha=a)
        a = span(t, 7.2, 0.7)
        panel(draw, (96, 676, 1824, 960), alpha=a)
        text(draw, (136, 694), f"--date-mode shift    keyed offset for this patient: "
             f"{self.det['offset_days']:+d} days", 28, style.MUTED, mono=True, alpha=a)
        dates = [d for d in self.det["dates"] if len(d["raw"]) <= 18][:4]
        for index, date in enumerate(dates):
            b = span(t, 7.8 + index * 0.5, 0.5)
            left = 136 + (index % 2) * 850
            top = 760 + (index // 2) * 96
            text(draw, (left, top), date["raw"], 34, style.TEXT, mono=True, alpha=b)
            text(draw, (left + 400, top), "→", 34, style.MUTED, alpha=b)
            text(draw, (left + 460, top), date["shifted"], 34, style.MASK, "SemiBold", mono=True, alpha=b)
        caption(draw, "Intervals between dates are preserved; the offset needs the local key",
                span(t, 9.5, 0.6), y=H - 86)
        return image

    def results(self, t, d):
        image, draw = canvas()
        independent = self.data["numbers"]["independent"]
        numbers = independent["systems"]
        header(draw, "MEASURED", "Independent set, held-out part: identifiers found")
        text(draw, (96, 176), f"{independent['snippets']} snippets written and annotated by the eds-pseudo "
             f"authors, {numbers[RULES]['gold']} identifiers, scored once after the freeze",
             28, style.MUTED)
        order = sorted(numbers, key=lambda name: -numbers[name]["caught"])
        for index, name in enumerate(order):
            cell = numbers[name]
            grow = span(t, 0.6 + index * 0.35, 1.0)
            top = 244 + index * 86
            ours = name in (RULES, NER, TAGGER)
            text(draw, (96, top + 14), SHORT.get(name, name), 31, style.TEXT if ours else style.MUTED,
                 "SemiBold" if ours else "Regular")
            width = 640 * cell["caught"] / cell["gold"] * grow
            draw.rounded_rectangle((640, top, 640 + 640, top + 60), 8, fill=(*rgb(style.PANEL), 255))
            draw.rounded_rectangle((640, top, 640 + max(width, 16), top + 60), 8,
                                   fill=(*rgb(style.MASK if ours else style.LINE), 255))
            text(draw, (1304, top + 10), pct(cell["caught"], cell["gold"]), 34,
                 style.MASK if ours else style.TEXT, "SemiBold", mono=True, alpha=grow)
            text(draw, (1824, top + 16),
                 f"char precision {pct(cell['true_chars'], cell['predicted_chars'])}",
                 24, style.KEEP if ours else style.MUTED, mono=True, anchor="ra", alpha=grow)
        text(draw, (96, 960), "The tagger is trained on synthetic text built from the dev part of the "
             "same template file. The held-out part is used for nothing else.", 27, style.MUTED,
             alpha=span(t, 3.5, 0.8))
        return image

    def end(self, t, d):
        image, draw = canvas()
        cell = self.data["numbers"]["independent"]["systems"][TAGGER]
        a = span(t, 0.2, 0.8)
        text(draw, (W / 2, 330), pct(cell["caught"], cell["gold"]), 190, style.MASK, "SemiBold",
             anchor="mm", alpha=a)
        text(draw, (W / 2, 480), "of identifiers masked on held-out text written by others", 46,
             style.TEXT, "Medium", anchor="mm", alpha=a)
        text(draw, (W / 2, 556), f"rules + locally trained tagger, char precision {pct(cell['true_chars'], cell['predicted_chars'])}",
             46, style.KEEP, "Medium", anchor="mm", alpha=span(t, 0.8, 0.8))
        text(draw, (W / 2, 740), "MedAnonymize", 64, style.TEXT, "SemiBold", anchor="mm",
             alpha=span(t, 1.4, 0.8))
        text(draw, (W / 2, 816), REPO, 38, style.MUTED, mono=True, anchor="mm", alpha=span(t, 1.4, 0.8))
        return image


_FONTS: dict = {}


def _mono(size: int):
    if size not in _FONTS:
        _FONTS[size] = style.pil_font(size, style.MONO)
    return _FONTS[size]


def wrap(chars: list, width: int = COLS) -> list[list]:
    """Wrap (char, kind) pairs on spaces, keeping the source line breaks."""
    lines, line, word = [], [], []

    def flush_word() -> None:
        nonlocal line, word
        if line and len(line) + len(word) > width:
            lines.append(line)
            line = []
            while word and word[0][0] == " ":
                word.pop(0)
        line += word
        word = []

    for char, kind in chars:
        if char == "\n":
            flush_word()
            lines.append(line)
            line = []
        elif char == " ":
            flush_word()
            word = [(char, kind)]
        else:
            word.append((char, kind))
    flush_word()
    if line:
        lines.append(line)
    return [line for line in lines if any(c.strip() for c, _ in line)]


def main() -> int:
    s = Scenes()
    scenes = [("title", 4.5, s.title), ("deskew", 7.5, s.deskew), ("boxes", 9.0, s.boxes),
              ("layout", 11.0, s.layout), ("decide", 11.5, s.decide), ("replace", 13.0, s.replace),
              ("results", 9.0, s.results), ("end", 6.0, s.end)]
    if len(sys.argv) > 1:                      # still frames for inspection: explainer.py 3.0 12.5
        elapsed = 0.0
        for name, seconds, scene in scenes:
            for at in map(float, sys.argv[1:]):
                if elapsed <= at < elapsed + seconds:
                    scene(at - elapsed, seconds).save(BUILD / f"explainer_{at:05.1f}.png")
            elapsed += seconds
        return 0
    starts = render(OUT, scenes)
    (BUILD / "explainer.json").write_text(json.dumps(starts, indent=1), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {starts['end']:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
