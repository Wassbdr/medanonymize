"""
OCR pour les comptes rendus scannés, avec Tesseract embarqué dans le binaire Windows.

Tesseract est appelé en sous-processus : embarquer le dossier d'installation complet
(exécutable + DLL + tessdata) est la voie robuste sous PyInstaller, contrairement à
une tentative de liaison des DLL une par une.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

OCR_LANG = os.environ.get("MEDANONYMIZE_OCR_LANG", "fra")
OCR_DPI = int(os.environ.get("MEDANONYMIZE_OCR_DPI", "300"))
BUNDLED_SUBPATH = Path("tesseract")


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
