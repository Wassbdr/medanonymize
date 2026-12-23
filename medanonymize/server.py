#!/usr/bin/env python3
"""
Application Web locale pour l'extraction et la pseudonymisation de comptes rendus PDF.

Le serveur écoute volontairement sur `127.0.0.1` uniquement : le document ne quitte
jamais le poste. La réponse JSON ne contient **que** du texte pseudonymisé — renvoyer
le Markdown brut, comme le faisait la version précédente, exposait le PHI en clair
dans les journaux du navigateur, l'historique et les caches intermédiaires.
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Awaitable, Callable, cast

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from medanonymize import __version__
from medanonymize.dates import DateMode
from medanonymize.errors import (
    CorruptedPdfError,
    EncryptedPdfError,
    ExtractionError,
    ModelUnavailableError,
    ScannedPdfError,
)
from medanonymize.name_tags import DEFAULT_TAG_MODE, TagMode
from medanonymize.pipeline import (
    DEFAULT_AGE_MODE,
    DEFAULT_DATE_MODE,
    DETECTION_MODES,
    PHI_TAGS,
    AgeMode,
    process_pdf_detailed,
    select_detection_mode,
)

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"

#: Taille maximale acceptée : borne le coût mémoire et évite qu'un envoi massif
#: n'immobilise le service.
MAX_UPLOAD_BYTES = int(os.environ.get("MEDANONYMIZE_MAX_UPLOAD_MB", "50")) * 1024 * 1024
CHUNK_SIZE = 1024 * 1024

state: dict[str, object] = {"nlp": None, "model_error": None, "mode": "auto"}
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}
DEFAULT_PORT = "8050"
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
}


def server_mode() -> str:
    mode = os.environ.get("MEDANONYMIZE_MODE", "auto")
    if mode not in DETECTION_MODES:
        raise SystemExit(
            f"MEDANONYMIZE_MODE invalide : « {mode} » (attendu : {', '.join(DETECTION_MODES)})"
        )
    return mode


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Charger le modèle une seule fois : le chargement torch coûte plusieurs secondes."""
    state["mode"] = server_mode()
    state["model_error"] = None
    state["nlp"] = None
    try:
        state["mode"], state["nlp"] = select_detection_mode(server_mode())
    except ModelUnavailableError as exc:
        # On n'interrompt pas le démarrage : /health doit pouvoir expliquer la panne.
        # En revanche /api/anonymize refusera de traiter quoi que ce soit.
        state["model_error"] = str(exc)
        logger.error("Modèle indisponible : %s", exc)
    try:
        yield
    finally:
        state["nlp"] = None


app = FastAPI(
    title="MedAnonymize AI - Traitement de Documents Médicaux",
    description="Pipeline local d'extraction PDF vers Markdown et pseudonymisation d'entités PHI",
    version=__version__,
    lifespan=lifespan,
)


@app.middleware("http")
async def secure_local_response(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    hosts = LOOPBACK_HOSTS.copy()
    if os.environ.get("MEDANONYMIZE_ALLOW_REMOTE") == "1":
        hosts.add(os.environ.get("MEDANONYMIZE_HOST", "127.0.0.1").lower())
    port = int(os.environ.get("MEDANONYMIZE_PORT", DEFAULT_PORT))
    authorities = {f"[{host}]" if ":" in host else host for host in hosts}
    trusted = {f"{host}:{port}" for host in authorities}
    if port == 80:
        trusted.update(authorities)
    supplied = request.headers.getlist("host")
    if len(supplied) != 1 or supplied[0].lower() not in trusted:
        response: Response = JSONResponse(
            status_code=400, content={"detail": "En-tête Host non autorisé."}
        )
    else:
        response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _serve(filename: str, label: str) -> HTMLResponse:
    path = STATIC_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"{label} introuvable")
    return HTMLResponse(path.read_text(encoding="utf-8"))


@app.get("/", response_class=HTMLResponse)
def read_app() -> HTMLResponse:
    """
    L'outil s'ouvre directement sur l'interface de traitement.
    """
    return _serve("index.html", "Page de l'application")


@app.get("/app", response_class=HTMLResponse)
def read_app_alias() -> HTMLResponse:
    return _serve("index.html", "Page de l'application")


@app.get("/health")
def health() -> JSONResponse:
    """État des composants : indispensable pour diagnostiquer une installation."""
    from medanonymize.ocr import ocr_language_available, ocr_version

    return JSONResponse(
        {
            "version": __version__,
            "mode": state["mode"],
            "model_loaded": state["nlp"] is not None,
            "model_error": state["model_error"],
            "ocr_available": ocr_version() is not None,
            "ocr_version": ocr_version(),
            "ocr_french": ocr_language_available(),
            "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024),
        }
    )


async def _save_upload(file: UploadFile) -> Path:
    """
    Écrire l'envoi sur disque en flux, en vérifiant taille et signature.

    La validation par extension seule (version précédente) laissait passer n'importe
    quel contenu renommé en `.pdf`.
    """
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Le fichier fourni doit être un PDF.")

    total = 0
    first_chunk = True
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp_path = Path(handle.name)

    try:
        with handle:
            while chunk := await file.read(CHUNK_SIZE):
                if first_chunk:
                    if not chunk.startswith(b"%PDF"):
                        raise HTTPException(
                            status_code=400,
                            detail="Le contenu du fichier n'est pas un PDF valide "
                            "(signature %PDF absente).",
                        )
                    first_chunk = False
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Fichier trop volumineux (maximum "
                        f"{MAX_UPLOAD_BYTES // (1024 * 1024)} Mo).",
                    )
                handle.write(chunk)
        if total == 0:
            raise HTTPException(status_code=400, detail="Le fichier fourni est vide.")
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return tmp_path


def _is_local(request: Request) -> bool:
    """L'appelant est-il sur la machine elle-même ?"""
    host = (request.client.host if request.client else "") or ""
    return host in ("127.0.0.1", "::1", "localhost", "testclient")


@app.post("/api/anonymize")
async def api_anonymize(
    request: Request,
    file: UploadFile = File(...),
    anonymize: bool = Form(True),
    date_mode: str = Form(DEFAULT_DATE_MODE),
    age_mode: str = Form(DEFAULT_AGE_MODE),
    generalise: bool = Form(False),
    tags: str = Form(DEFAULT_TAG_MODE),
    show_removed: bool = Form(False),
) -> JSONResponse:
    """
    Extraire le corps du compte rendu, et le pseudonymiser sauf demande contraire.

    Avec `anonymize=false`, la réponse contient le texte **en clair** accompagné des
    entités détectées, pour une revue ou un balisage manuel. Ce mode est réservé aux
    appels locaux : exposer du PHI brut hors de la machine annulerait tout l'intérêt
    de l'outil.

    Avec `show_removed=true`, un appelant local reçoit aussi, en clair, les lignes
    absentes de la sortie (`removed_text`), pour les comparer avec le PDF.
    """
    if not anonymize and not _is_local(request):
        raise HTTPException(
            status_code=403,
            detail="Le mode extraction seule renvoie du texte non anonymisé et n'est "
            "autorisé que depuis la machine locale.",
        )

    if date_mode not in ("keep", "tag", "shift"):
        raise HTTPException(status_code=400, detail="Politique de dates inconnue.")

    if age_mode not in ("keep", "tag", "generalise"):
        raise HTTPException(status_code=400, detail="Politique d'age inconnue.")

    if tags not in ("numbered", "plain"):
        raise HTTPException(status_code=400, detail="Mode de balises inconnu.")

    if state["nlp"] is None and state["mode"] in ("model", "rules+ner", "rules+tagger"):
        raise HTTPException(
            status_code=503,
            detail="Le modèle de pseudonymisation n'est pas chargé, le traitement est "
            f"refusé pour ne pas produire un résultat sous-anonymisé. {state['model_error'] or ''}",
        )

    tmp_path = await _save_upload(file)
    try:
        detailed = process_pdf_detailed(
            tmp_path,
            nlp=state["nlp"],
            require_model=state["mode"] == "model",
            body_only=True,
            anonymize=anonymize,
            date_mode=cast(DateMode, date_mode),
            age_mode=cast(AgeMode, age_mode),
            generalise_mode=generalise,
            tags=cast(TagMode, tags),
        )
    except EncryptedPdfError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ScannedPdfError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except CorruptedPdfError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        # Ne jamais renvoyer ni journaliser le contenu du document.
        logger.exception("Échec du traitement de l'envoi")
        raise HTTPException(
            status_code=500, detail=f"Erreur lors du traitement du fichier : {type(exc).__name__}"
        ) from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    removed = (
        {"removed_text": detailed["removed_text"]}
        if show_removed and _is_local(request) else {}
    )
    return JSONResponse(
        {
            **removed,
            "status": "success",
            "anonymized_markdown": detailed["anonymized"],
            "sections": detailed["sections"],
            "pages": detailed["pages"],
            "ocr_used": detailed["ocr_used"],
            "removed_lines": detailed["removed_lines"],
            "illegible_lines": detailed["illegible_lines"],
            "total_phi": detailed["total_phi"],
            "stats": detailed["stats"],
            "metadata_phi": detailed["metadata_phi"],
            "annotations": detailed["annotations"],
            "discarded_phi": detailed["discarded_phi"],
            "suspicions": detailed["suspicions"],
            "anonymized_mode": detailed["anonymized_mode"],
            "detected": detailed["detected"],
            "tags": sorted(set(PHI_TAGS.values()) | detailed["stats"].keys()
                           | {entity["tag"] for entity in detailed["detected"]}),
            "mode": state["mode"],
        }
    )


def smoke(pdf_path: str) -> int:
    """
    Traiter un PDF et écrire le résultat sur la sortie standard.

    Utilisé par la CI pour vérifier, avant publication, que le binaire compilé sait
    réellement charger son modèle et masquer les identifiants — un installeur dont
    le modèle est cassé produirait des documents non anonymisés en silence.
    """
    from medanonymize.pipeline import process_pdf_detailed as run_pipeline

    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
    try:
        mode, nlp = select_detection_mode(server_mode())
        detailed = run_pipeline(pdf_path, nlp=nlp, body_only=False, require_model=mode == "model")
    except Exception as exc:
        print(f"SMOKE FAIL: {type(exc).__name__}: {exc}")
        return 1

    print(detailed["anonymized"])
    print(f"\nSMOKE OK: {detailed['total_phi']} entités masquées")
    return 0


def check_bind_address(host: str, *, allow_remote: bool) -> None:
    """
    Refuser d'écouter ailleurs que sur la machine, sauf demande explicite.

    L'application n'a aucune authentification : c'est acceptable tant qu'elle n'est
    joignable que depuis le poste. Écouter sur `0.0.0.0` la rendrait accessible à tout
    le réseau, où n'importe qui pourrait y déposer — et donc y transmettre — des
    comptes rendus. Cela viderait de son sens la promesse « aucune donnée ne quitte
    votre poste », et ce n'est presque jamais ce qu'on veut réellement.
    """
    if host in LOOPBACK_HOSTS or allow_remote:
        return
    raise SystemExit(
        f"Refus d'écouter sur « {host} » : l'interface serait exposée au réseau sans\n"
        "aucune authentification, et n'importe qui pourrait y soumettre un document.\n"
        "\n"
        "Laissez MEDANONYMIZE_HOST vide pour un usage normal (127.0.0.1).\n"
        "Si l'exposition est délibérée et le réseau maîtrisé, confirmez-le avec :\n"
        "    MEDANONYMIZE_ALLOW_REMOTE=1"
    )


def run() -> None:

    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

    host = os.environ.get("MEDANONYMIZE_HOST", "127.0.0.1")
    port = int(os.environ.get("MEDANONYMIZE_PORT", DEFAULT_PORT))
    allow_remote = os.environ.get("MEDANONYMIZE_ALLOW_REMOTE") == "1"

    check_bind_address(host, allow_remote=allow_remote)
    if host not in LOOPBACK_HOSTS:
        logger.warning(
            "Écoute sur %s : l'interface est accessible depuis le réseau, sans "
            "authentification. Les documents déposés par des tiers transiteront par "
            "cette machine.",
            host,
        )

    # Installé via l'exécutable Windows, l'utilisateur clique un raccourci : sans
    # ouverture automatique il ne verrait qu'une fenêtre de console, sans savoir quoi
    # en faire. Lancé depuis les sources, on n'impose rien.
    frozen = getattr(sys, "frozen", False)
    if frozen and server_mode() == "model":
        _first_run_model_setup()
    default_open = "1" if frozen else "0"
    if os.environ.get("MEDANONYMIZE_OPEN_BROWSER", default_open) == "1":
        _open_browser_when_ready(host, port)

    if frozen:
        # Ne PAS annoncer « prêt » ici : uvicorn n'écoute pas encore, et le chargement
        # du modèle prend une dizaine de secondes. L'utilisateur qui ouvrait l'adresse
        # aussitôt recevait ERR_CONNECTION_REFUSED et croyait l'installation ratée.
        print("\n  Démarrage de MedAnonymize — chargement du modèle, patientez…")
        print("  Votre navigateur s'ouvrira automatiquement une fois le service prêt.")
        print("  Gardez cette fenêtre ouverte pendant l'utilisation.\n")

    uvicorn.run(app, host=host, port=port)


def _first_run_model_setup() -> None:
    """
    Premier lancement du binaire : le modèle n'est pas fourni, le télécharger.

    L'installeur public n'embarque pas eds-pseudo (accès HuggingFace protégé). On
    propose de le télécharger avec le jeton de l'utilisateur ; à défaut, le mode
    règles seules est choisi explicitement et affiché dans l'interface.
    """
    from medanonymize.errors import ModelUnavailableError
    from medanonymize.phi_model import MODEL_ID, download_model, model_is_installed

    if model_is_installed():
        return
    print(
        "\n  Premier lancement : le modèle eds-pseudo (AP-HP) n'est pas installé.\n"
        f"  1. Acceptez ses conditions sur https://huggingface.co/{MODEL_ID}\n"
        "  2. Collez votre jeton HuggingFace ci-dessous (téléchargement unique, ~500 Mo).\n"
        "  Entrée sans jeton : mode règles seules (rappel réduit, relecture obligatoire).\n"
    )
    token = os.environ.get("HF_TOKEN")
    if not token:
        import getpass

        token = getpass.getpass("  Jeton HuggingFace : ").strip()
    if not token:
        os.environ["MEDANONYMIZE_MODE"] = "rules"
        return
    try:
        download_model(token=token)
    except ModelUnavailableError as exc:
        print(f"\n  Échec du téléchargement : {exc}\n  Passage en mode règles seules.\n")
        os.environ["MEDANONYMIZE_MODE"] = "rules"


def _open_browser_when_ready(host: str, port: int, timeout: float = 180.0) -> None:
    """
    Ouvrir le navigateur une fois le service joignable.

    Le chargement du modèle prend une dizaine de secondes : ouvrir immédiatement
    afficherait une page d'erreur de connexion, et l'utilisateur en conclurait que
    l'installation a échoué.
    """
    import socket
    import threading
    import time
    import webbrowser

    def attendre() -> None:
        limite = time.monotonic() + timeout
        cible = "127.0.0.1" if host in ("0.0.0.0", "::") else host
        while time.monotonic() < limite:
            with socket.socket() as sonde:
                sonde.settimeout(1)
                if sonde.connect_ex((cible, port)) == 0:
                    print(f"\n  MedAnonymize est prêt sur http://{cible}:{port}\n")
                    webbrowser.open(f"http://{cible}:{port}/")
                    return
            time.sleep(0.5)
        logger.warning("Service non joignable après %.0f s : ouvrez la page manuellement", timeout)

    threading.Thread(target=attendre, daemon=True).start()


# Monté en dernier pour servir les feuilles de style et le script à la racine, sans
# masquer les routes déclarées plus haut (Starlette les évalue dans l'ordre).
#
# Les pages référencent leurs ressources en relatif (`base.css` et non
# `/static/base.css`) : la page fonctionne ainsi servie ici comme ouverte directement.
app.mount("/", StaticFiles(directory=str(STATIC_DIR)), name="root")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--smoke":
        sys.exit(smoke(sys.argv[2]))
    run()
