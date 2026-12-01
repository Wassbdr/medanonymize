"""Render hard-set layouts and deterministic image-only scan profiles."""

from __future__ import annotations

import io
from pathlib import Path
from typing import NamedTuple

import pymupdf as fitz

from .generator import Builder, Report

LAYOUTS = ("letter", "twocol", "paged")
PAGE_WIDTH = 595
PAGE_HEIGHT = 842
SHORT_PAGE_HEIGHT = 620
FONT_PATHS = (
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/local/share/fonts/DejaVuSans.ttf"),
)


class Profile(NamedTuple):
    dpi: int
    quality: int
    skew: float
    blur: float
    noise: float
    contrast: float
    bilevel: bool = False


PROFILES = {
    "clean": Profile(200, 75, 0, 0, 0, 1),
    "office": Profile(180, 55, 0.4, 0, 0, 1),
    "noisy": Profile(150, 35, 1.6, 0.7, 14, 0.75),
    "fax": Profile(110, 60, -1.0, 0.4, 6, 1, True),
}


def font_path() -> Path | None:
    return next((path for path in FONT_PATHS if path.is_file()), None)


def _copy_block(b: Builder, report: Report, block: dict) -> None:
    start, end = block["start"], block["end"]
    delta = b.size - start
    b.block(block["kind"])
    b.t(report.text[start:end])
    for source, dest in ((report.entities, b.entities), (report.keep, b.keep)):
        dest.extend({**span, "start": span["start"] + delta, "end": span["end"] + delta}
                    for span in source if start <= span["start"] < end)
    b.person_at.update({pos + delta: person for pos, person in report.person_at.items() if start <= pos < end})


def _paged(report: Report) -> Report:
    b = Builder()
    meta = report.meta
    memo = meta.get("style") == "memo"
    for i, blocks in enumerate((report.blocks[:3], report.blocks[3:]), start=1):
        b.block("banner")
        b.person_at[b.size] = meta["patient"]
        b.e("NOM", meta["patient"], "name_nocue").t(" - ne(e) le " if memo else " - né(e) le ")
        b.e("DATE", meta["birth_date"], "date_birth").t(" - IPP ")
        b.e("IPP", meta["ipp"], "id_std").t("\n")
        for block in blocks:
            _copy_block(b, report, block)
        b.block("banner")
        b.t("Centre hospitalier de ").e("VILLE", meta["city"], "city_cue")
        b.t(" - Tel. " if memo else " - Tél. ")
        b.e("TEL", meta["phone"], "tel").t(f" - Page {i}\n")
    return b.report(report.doc_id, dict(meta))


def _lines(line: str, font: fitz.Font, size: float, width: float) -> list[str]:
    lines = [""]
    for word in line.split():
        combined = f"{lines[-1]} {word}".lstrip()
        if lines[-1] and font.text_length(combined, fontsize=size) > width:
            lines.append(word)
        else:
            lines[-1] = combined
    return lines


class _Page:
    def __init__(self, page: fitz.Page, path: Path | None) -> None:
        self.page = page
        self.font = fitz.Font(fontfile=str(path)) if path else fitz.Font("helv")
        self.font_name = "DejaVu" if path else "helv"
        if path:
            page.insert_font(fontname=self.font_name, fontfile=str(path))

    def paragraph(self, text: str, x: float, y: float, width: float, size: float, *,
                  script: bool = False) -> float:
        font = fitz.Font("tiit") if script else self.font
        for line in text.splitlines():
            for wrapped in _lines(line, font, size, width):
                if script and wrapped:
                    # Skew the line without manufacturing token boundaries in native PDFs.
                    self.page.insert_text((x, y), wrapped, fontsize=size,
                                          fontname="tiit", color=(0.12, 0.18, 0.32),
                                          morph=(fitz.Point(x, y), fitz.Matrix(0.45)))
                elif wrapped:
                    self.page.insert_text((x, y), wrapped, fontsize=size, fontname=self.font_name)
                y += size * 1.23
        return y

    def table(self, text: str, x: float, y: float, width: float, size: float) -> float:
        rows = [[cell.strip() for cell in row.split("|")] for row in text.splitlines()]
        ncols = max(map(len, rows))
        min_widths = [max(
            self.font.text_length(cell, fontsize=size) + 10
            for row in rows if len(row) == ncols for j, cell in enumerate(row) if j == i
        ) for i in range(ncols)]
        spare = (width - sum(min_widths)) / ncols
        widths = [max(14, minimum + spare) for minimum in min_widths]
        for row in rows:
            spans = widths[:len(row) - 1] + [sum(widths[len(row) - 1:])]
            cells = [_lines(cell, self.font, size, cell_width - 8)
                     for cell, cell_width in zip(row, spans, strict=True)]
            height = max(map(len, cells)) * size * 1.23 + 5
            start = x
            for lines, cell_width in zip(cells, spans, strict=True):
                self.page.draw_rect(fitz.Rect(start, y, start + cell_width, y + height),
                                    color=(0.25, 0.25, 0.25), width=0.45)
                self.paragraph("\n".join(lines), start + 4, y + size + 2, cell_width - 8, size)
                start += cell_width
            y += height
        return y + size * 1.6

    def blocks(self, report: Report, blocks: list[dict], x: float, y: float, width: float,
               size: float) -> float:
        for block in blocks:
            text = report.text[block["start"]:block["end"]]
            if block["kind"] == "table":
                y = self.table(text, x, y - size + 1, width, size) + size
            else:
                y = self.paragraph(text, x, y, width, size, script=block["kind"] == "handnote")
                y += size * 0.45
        return y


def render_pdf(report: Report, layout: str, path: str | Path) -> Report:
    """Write a PDF and return its gold (including repeated furniture for paged)."""
    if layout not in LAYOUTS:
        raise ValueError(f"unknown hard-set layout: {layout}")
    font = font_path()
    with fitz.open() as doc:
        if layout == "paged":
            gold = _paged(report)
            page_groups = (gold.blocks[:5], gold.blocks[5:])
            for blocks in page_groups:
                page = _Page(doc.new_page(width=PAGE_WIDTH, height=SHORT_PAGE_HEIGHT), font)
                page.blocks(gold, blocks[:1], 42, 31, 511, 9)
                end = page.blocks(gold, blocks[1:-1], 42, 56, 511, 11)
                if end > 580:
                    raise ValueError(f"paged layout overflow: {report.doc_id}")
                page.blocks(gold, blocks[-1:], 42, 595, 511, 9)
        else:
            gold = report
            page = _Page(doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT), font)
            if layout == "letter" and report.meta.get("style") == "memo":
                end = page.blocks(gold, gold.blocks, 64, 58, 467, 11)
            elif layout == "letter":
                page.blocks(gold, gold.blocks[:1], 25, 49, 128, 6)
                end = page.blocks(gold, gold.blocks[1:], 170, 49, 395, 9.5)
            else:
                left = page.blocks(gold, gold.blocks[:3], 42, 48, 243, 9.5)
                right = page.blocks(gold, gold.blocks[3:], 310, 48, 243, 9.5)
                end = max(left, right)
            if end > 817:
                raise ValueError(f"{layout} layout overflow: {report.doc_id}")
        doc.save(str(path), deflate=True)
    return gold


def scan(pdf: str | Path, out: str | Path, profile: str, seed: int) -> Path:
    """Rasterize a PDF, apply the specified scan degradation, and write image-only pages."""
    if profile not in PROFILES:
        raise ValueError(f"unknown hard-set scan profile: {profile}")
    import numpy as np
    from PIL import Image, ImageEnhance, ImageFilter

    settings = PROFILES[profile]
    rng = np.random.default_rng(seed)
    out = Path(out)
    with fitz.open(pdf) as source, fitz.open() as dest:
        for page in source:
            pix = page.get_pixmap(dpi=settings.dpi, colorspace=fitz.csGRAY)
            im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            if settings.skew:
                im = im.rotate(settings.skew, Image.Resampling.BICUBIC, fillcolor=255, expand=True)
            if settings.blur:
                im = im.filter(ImageFilter.GaussianBlur(settings.blur))
            if settings.noise:
                array = np.asarray(im, dtype=np.float32)
                array = np.clip(array + rng.normal(0, settings.noise, array.shape), 0, 255)
                im = Image.fromarray(array.astype(np.uint8))
            if settings.contrast != 1:
                im = ImageEnhance.Contrast(im).enhance(settings.contrast)
            encoded = io.BytesIO()
            if settings.bilevel:
                im.convert("1", dither=Image.Dither.NONE).save(encoded, format="PNG")
            else:
                im.save(encoded, format="JPEG", quality=settings.quality)
            scanned = dest.new_page(width=im.width * 72 / settings.dpi,
                                    height=im.height * 72 / settings.dpi)
            scanned.insert_image(scanned.rect, stream=encoded.getvalue())
        dest.save(out, deflate=True)
    return out
