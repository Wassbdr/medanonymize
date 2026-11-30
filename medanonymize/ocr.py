"""
OCR pour les comptes rendus scannés, avec Tesseract embarqué dans le binaire Windows.

Tesseract est appelé en sous-processus : embarquer le dossier d'installation complet
(exécutable + DLL + tessdata) est la voie robuste sous PyInstaller, contrairement à
une tentative de liaison des DLL une par une.
"""

from __future__ import annotations

import csv
import io
import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from statistics import median

logger = logging.getLogger(__name__)

OCR_LANG = os.environ.get("MEDANONYMIZE_OCR_LANG", "fra")
OCR_DPI = int(os.environ.get("MEDANONYMIZE_OCR_DPI", "300"))
BUNDLED_SUBPATH = Path("tesseract")


@dataclass(frozen=True)
class OCRWord:
    text: str
    left: int
    top: int
    width: int
    height: int
    confidence: float
    line: tuple[int, int, int]

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height


def _tsv_words(tsv: str) -> list[OCRWord]:
    words = []
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row.get("level") != "5" or not (text := (row.get("text") or "").strip()):
            continue
        try:
            words.append(OCRWord(
                text, int(row["left"]), int(row["top"]), int(row["width"]), int(row["height"]),
                float(row["conf"]), (int(row["block_num"]), int(row["par_num"]), int(row["line_num"])),
            ))
        except (KeyError, TypeError, ValueError):
            continue
    return words


def _tesseract_env() -> dict[str, str]:
    """One OpenMP thread per Tesseract process unless the caller chose otherwise.

    Tesseract 4 and 5 spin several threads per page; with parallel workers they contend
    and a page can take longer than the timeout. The recognised text does not change.
    """
    env = dict(os.environ)
    env.setdefault("OMP_THREAD_LIMIT", "1")
    return env


def _tesseract_words(image: bytes, lang: str, dpi: int) -> list[OCRWord]:
    found = find_tesseract()
    if not found:
        logger.warning("Tesseract introuvable : OCR impossible")
        return []
    executable, tessdata = found
    if not (tessdata / f"{lang}.traineddata").is_file():
        logger.warning("Données de langue « %s » absentes, repli sur « eng »", lang)
        lang = "eng"
    try:
        output = subprocess.run(
            [str(executable), "stdin", "stdout", "--tessdata-dir", str(tessdata),
             "-l", lang, "--psm", "3", "--dpi", str(dpi), "tsv"],
            input=image, capture_output=True, timeout=90, check=True, env=_tesseract_env(),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Échec de l'OCR sur une page : %s", type(exc).__name__)
        return []
    return _tsv_words(output.stdout.decode("utf-8", errors="replace"))


def _columns(words: list[OCRWord], width: int) -> list[list[OCRWord]]:
    ordered = sorted(words, key=lambda word: word.left)
    right = ordered[0].right
    gutter, index = width * 0.025, 0
    for i, word in enumerate(ordered[1:], 1):
        gap = word.left - right
        if gap > gutter and min(i, len(ordered) - i) >= 5:
            gutter, index = gap, i
        right = max(right, word.right)
    return [ordered[:index], ordered[index:]] if index else [ordered]


def _ocr_rows(words: list[OCRWord], height: float) -> list[list[OCRWord]]:
    lines: dict[tuple[int, int, int], list[OCRWord]] = {}
    for word in words:
        lines.setdefault(word.line, []).append(word)
    for line in lines.values():
        line.sort(key=lambda word: word.left)
    slopes = [(line[-1].bottom - line[0].bottom) / (line[-1].left - line[0].left)
              for line in lines.values() if len(line) >= 3 and line[-1].left - line[0].left > 12 * height]
    slope = median(slopes) if slopes else 0
    baselines = [(median(word.bottom - slope * word.left for word in line), line)
                 for line in lines.values()]
    baselines.sort(key=lambda item: item[0])
    rows: list[list[OCRWord]] = []
    baseline = float("-inf")
    for y, line in baselines:
        if rows and y - baseline <= height * 0.55:
            rows[-1].extend(line)
        else:
            rows.append(line.copy())
            baseline = y
    return [sorted(row, key=lambda word: word.left) for row in rows]


def _column_text(words: list[OCRWord], height: float) -> str:
    rows = _ocr_rows(words, height)
    gaps = [[(i, previous.right, current.left) for i, (previous, current)
             in enumerate(zip(row, row[1:]), 1) if current.left - previous.right > height * 2.4]
            for row in rows]
    output = []
    for idx, row in enumerate(rows):
        if idx:
            baseline = median(word.bottom for word in row)
            previous = median(word.bottom for word in rows[idx - 1])
            if baseline - previous > height * 2:
                output.append("")
        aligned = {
            i for i, left, right in gaps[idx]
            if any(
                abs(right - other_right) < height and min(right, other_right) > max(left, other_left)
                for other in range(max(0, idx - 1), min(len(rows), idx + 2)) if idx != other
                for _, other_left, other_right in gaps[other]
            )
        }
        if aligned:
            boundaries = [0, *sorted(aligned), len(row)]
            cells = [" ".join(word.text for word in row[first:last] if word.text != "|")
                     for first, last in zip(boundaries, boundaries[1:])]
            output.append("|" + "|".join(cells) + "|")
        else:
            output.append(" ".join(word.text for word in row))
    return "\n".join(output)


def _layout(words: list[OCRWord], width: int) -> str:
    if not words:
        return ""
    height = max(1, median(word.height for word in words))
    return "\n\n".join(_column_text(column, height) for column in _columns(words, width))


#: En deçà, la rotation n'apporte rien et ne ferait que rééchantillonner la page.
MIN_SKEW_DEGREES = 0.15
MAX_SKEW_DEGREES = 5.0
#: Flou appliqué à une image 1 bit avant agrandissement : il rend aux traits les
#: niveaux de gris que la binarisation du fax a supprimés.
BILEVEL_BLUR = 0.6
BILEVEL_UPSCALE = 1.1


def _scan_image(page, dpi: int):
    """
    Retourner `(image, résolution, 1 bit)` pour une page numérisée.

    Quand la page est une seule image pleine page non tournée, on reprend ses pixels
    d'origine : le rendu de PyMuPDF agrandit sans interpolation, ce qui dégrade
    surtout les fax à basse résolution.
    """
    import pymupdf
    from PIL import Image

    try:
        infos = page.get_image_info(xrefs=True)
        if len(infos) == 1 and not page.rotation and infos[0]["xref"]:
            info = infos[0]
            a, b, c, d, _, _ = info["transform"]
            covers = pymupdf.Rect(info["bbox"]).get_area() >= 0.9 * page.rect.get_area()
            if covers and a > 0 and d > 0 and abs(b) < 1e-3 and abs(c) < 1e-3:
                pixmap = pymupdf.Pixmap(page.parent, info["xref"])
                if pixmap.alpha or pixmap.colorspace is None or pixmap.n != 1:
                    pixmap = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.Pixmap(pixmap, 0)
                                            if pixmap.alpha else pixmap)
                image = Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples)
                return image, min(pixmap.width * 72 / a, pixmap.height * 72 / d), info["bpc"] == 1
    except Exception as exc:  # image exotique : le rendu de page reste correct
        logger.debug("Image de page illisible directement : %s", type(exc).__name__)
    pixmap = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    return Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples), float(dpi), False


def estimate_skew(image) -> float:
    """
    Angle (degrés) qui redresse les lignes de texte, par profil de projection.

    Une page droite alterne lignes sombres et interlignes clairs : la somme des
    écarts entre rangées voisines est alors maximale. On la mesure sur une vignette,
    par pas de 0,25° puis de 0,05°.
    """
    from PIL import Image, ImageChops, ImageStat

    small = image.copy()
    small.thumbnail((900, 900))

    def contrast(angle: float) -> float:
        rotated = small.rotate(angle, Image.Resampling.BILINEAR, fillcolor=255) if angle else small
        rows = rotated.resize((1, rotated.height), Image.Resampling.BOX)
        shifted = rows.transform(rows.size, Image.Transform.AFFINE, (1, 0, 0, 0, 1, 1))
        return ImageStat.Stat(ImageChops.difference(rows, shifted)).sum2[0]

    steps = int(MAX_SKEW_DEGREES * 4)
    coarse = max((contrast(step / 4), -abs(step), step / 4) for step in range(-steps, steps + 1))[2]
    return max((contrast(coarse + step / 20), -abs(step), coarse + step / 20)
               for step in range(-5, 6))[2]


def prepare_scan(image, source_dpi: float, bilevel: bool, dpi: int = OCR_DPI):
    """Redresser la page et l'amener à la résolution attendue par Tesseract."""
    from PIL import Image, ImageFilter

    angle = estimate_skew(image)
    if bilevel:
        image = image.filter(ImageFilter.GaussianBlur(BILEVEL_BLUR))
    scale = dpi * (BILEVEL_UPSCALE if bilevel else 1) / source_dpi
    if scale > 1.02:
        image = image.resize((round(image.width * scale), round(image.height * scale)),
                             Image.Resampling.BICUBIC)
    if abs(angle) >= MIN_SKEW_DEGREES:
        image = image.rotate(angle, Image.Resampling.BICUBIC, fillcolor=255)
    return image


def ocr_scan_page(page, lang: str = OCR_LANG, dpi: int = OCR_DPI) -> str:
    source, source_dpi, bilevel = _scan_image(page, dpi)
    image = prepare_scan(source, source_dpi, bilevel, dpi)
    encoded = io.BytesIO()
    image.save(encoded, format="PNG")
    words = _tesseract_words(encoded.getvalue(), lang, dpi)
    return _layout(words, image.width)


def _candidate_roots() -> list[Path]:
    roots: list[Path] = []
    override = os.environ.get("MEDANONYMIZE_TESSERACT_DIR")
    if override:
        roots.append(Path(override).expanduser())
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots.append(Path(meipass) / BUNDLED_SUBPATH)
    roots.append(Path(__file__).resolve().parent.parent / BUNDLED_SUBPATH)
    roots += [
        Path(r"C:/Program Files/Tesseract-OCR"),
        Path(r"C:/Program Files (x86)/Tesseract-OCR"),
        Path("/usr/share/tesseract-ocr"),
    ]
    return roots


def find_tesseract() -> tuple[Path, Path] | None:
    """Retourner `(exécutable, dossier tessdata)` si Tesseract est disponible."""
    for root in _candidate_roots():
        if not root.is_dir():
            continue
        for name in ("tesseract.exe", "tesseract"):
            exe = root / name
            if exe.is_file():
                tessdata = root / "tessdata"
                if tessdata.is_dir():
                    return exe, tessdata

    on_path = shutil.which("tesseract")
    if on_path:
        exe = Path(on_path)
        env_prefix = os.environ.get("TESSDATA_PREFIX")
        for candidate in (
            Path(env_prefix) if env_prefix else None,
            exe.parent / "tessdata",
            exe.parent.parent / "share" / "tessdata",
            Path("/usr/share/tesseract-ocr/5/tessdata"),
            Path("/usr/share/tesseract-ocr/4.00/tessdata"),
            Path("/usr/share/tessdata"),
        ):
            if candidate and candidate.is_dir():
                return exe, candidate
    return None


def ocr_available() -> bool:
    return find_tesseract() is not None


def ocr_language_available(lang: str = OCR_LANG) -> bool:
    found = find_tesseract()
    if not found:
        return False
    _, tessdata = found
    return (tessdata / f"{lang}.traineddata").is_file()


def _prepare_env() -> dict[str, str]:
    """Exporter `TESSDATA_PREFIX` pour que PyMuPDF trouve les données de langue."""
    found = find_tesseract()
    env = dict(os.environ)
    if found:
        exe, tessdata = found
        env["TESSDATA_PREFIX"] = str(tessdata)
        os.environ["TESSDATA_PREFIX"] = str(tessdata)
        # PyMuPDF invoque `tesseract` depuis le PATH.
        path_sep = os.pathsep
        if str(exe.parent) not in env.get("PATH", ""):
            env["PATH"] = f"{exe.parent}{path_sep}{env.get('PATH', '')}"
            os.environ["PATH"] = env["PATH"]
    return env


def ocr_version() -> str | None:
    found = find_tesseract()
    if not found:
        return None
    exe, _ = found
    try:
        out = subprocess.run(
            [str(exe), "--version"], capture_output=True, text=True, timeout=30, check=False
        )
        return out.stdout.splitlines()[0].strip() if out.stdout else None
    except Exception:  # pragma: no cover - diagnostic seulement
        return None


def ocr_page(page, lang: str = OCR_LANG, dpi: int = OCR_DPI) -> str:
    """
    OCRiser une page PyMuPDF.

    Retourne une chaîne vide en cas d'échec ; l'appelant décide d'échouer
    explicitement (voir `ScannedPdfError`).
    """
    found = find_tesseract()
    if not found:
        logger.warning("Tesseract introuvable : OCR impossible")
        return ""

    _prepare_env()
    _, tessdata = found
    effective_lang = lang if (tessdata / f"{lang}.traineddata").is_file() else "eng"
    if effective_lang != lang:
        logger.warning(
            "Données de langue « %s » absentes, repli sur « %s » (qualité dégradée)",
            lang,
            effective_lang,
        )

    try:
        textpage = page.get_textpage_ocr(
            flags=0, language=effective_lang, dpi=dpi, full=True, tessdata=str(tessdata)
        )
        return page.get_text("text", textpage=textpage) or ""
    except Exception as exc:
        logger.warning("Échec de l'OCR sur une page : %s", exc)
        return ""
