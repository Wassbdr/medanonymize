#!/usr/bin/env python3
"""
Application Web FastAPI pour l'extraction et la pseudonymisation locale de documents médicaux (PDF).
"""

import os
import shutil
import tempfile
from pathlib import Path
import re
from typing import Dict

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from pipeline import extract_text, anonymize_text, build_nlp_pipeline

app = FastAPI(
    title="MedAnonymize AI - Traitement de Documents Médicaux",
    description="Pipeline local d'extraction PDF vers Markdown et pseudonymisation d'entités PHI",
)

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    global nlp_model
    nlp_model = build_nlp_pipeline()
    yield

app = FastAPI(
    title="MedAnonymize AI - Traitement de Documents Médicaux",
    description="Pipeline local d'extraction PDF vers Markdown et pseudonymisation d'entités PHI",
    lifespan=lifespan
)

from fastapi.responses import HTMLResponse, JSONResponse, FileResponse

# Dossier statique pour le Frontend
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/", response_class=HTMLResponse)
def read_landing():
    landing_path = static_dir / "landing.html"
    if not landing_path.exists():
        raise HTTPException(status_code=404, detail="Landing page introuvable")
    return landing_path.read_text(encoding="utf-8")


@app.get("/app", response_class=HTMLResponse)
def read_app():
    index_path = static_dir / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Page de l'application introuvable")
    return index_path.read_text(encoding="utf-8")


@app.get("/download/win")
def download_windows_exe():
    dist_exe = Path(__file__).parent / "dist" / "MedAnonymize-Setup.exe"
    if dist_exe.exists():
        return FileResponse(
            path=dist_exe,
            filename="MedAnonymize-Setup.exe",
            media_type="application/octet-stream"
        )
    # Redirection automatique vers le binaire hébergé sur les Releases GitHub en production Vercel
    return RedirectResponse(
        url="https://github.com/Wassbdr/classify_extract/releases/latest/download/MedAnonymize-Setup.exe"
    )


@app.post("/api/anonymize")
async def api_anonymize(file: UploadFile = File(...)):
    """
    Endpoint d'anonymisation de document PDF.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Le fichier fourni doit être un PDF.")

    # Création d'un fichier temporaire
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
        shutil.copyfileobj(file.file, tmp_file)
        tmp_path = Path(tmp_file.name)

    try:
        # Étape 1 : Extraction
        raw_markdown = extract_text(tmp_path)

        # Étape 2 : Pseudonymisation
        anonymized_markdown = anonymize_text(raw_markdown, nlp=nlp_model)

        # Comptage des entités PHI détectées
        phi_tags = [
            "<NOM>", "<DATE>", "<NIR>", "<HOPITAL>", 
            "<ADRESSE>", "<VILLE>", "<CODE_POSTAL>", 
            "<TELEPHONE>", "<EMAIL>"
        ]
        stats: Dict[str, int] = {}
        total_phi = 0
        for tag in phi_tags:
            count = len(re.findall(re.escape(tag), anonymized_markdown))
            if count > 0:
                stats[tag] = count
                total_phi += count

        return JSONResponse({
            "status": "success",
            "filename": file.filename,
            "raw_markdown": raw_markdown,
            "anonymized_markdown": anonymized_markdown,
            "total_phi": total_phi,
            "stats": stats
        })

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors du traitement du fichier : {str(e)}")

    finally:
        if tmp_path.exists():
            os.remove(tmp_path)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8050, reload=True)
