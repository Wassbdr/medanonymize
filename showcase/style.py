"""Visual identity shared by the README diagram, poster, GIF and videos."""

from __future__ import annotations

from pathlib import Path

FONTS = Path(__file__).resolve().parent / "fonts"
SANS = "IBM Plex Sans"
MONO = "IBM Plex Mono"

BG = "#0e1420"
PANEL = "#172033"
LINE = "#2c3a55"
TEXT = "#e8edf5"
MUTED = "#93a1b8"
PAPER = "#f4f1ea"
INK = "#1b2230"
MASK = "#f2b84b"   # identifier found, replaced by a tag
KEEP = "#3ecfb2"   # clinical term kept
BOX = "#6ea8fe"    # OCR structure
MISS = "#ef6f6c"   # miss or reference tool


def font_file(family: str = SANS, weight: str = "Regular") -> Path:
    return FONTS / f"{family.replace(' ', '')}-{weight}.ttf"


def pil_font(size: int, family: str = SANS, weight: str = "Regular"):
    from PIL import ImageFont

    return ImageFont.truetype(str(font_file(family, weight)), size)
