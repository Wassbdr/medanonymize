"""
Chargement du modèle de pseudonymisation eds-pseudo (AP-HP) et extraction des empans.

Le package `eds-pseudo` n'est pas nécessaire au runtime — c'est le pipeline
d'entraînement. Charger le modèle publié suffit :

    nlp = edsnlp.load("AP-HP/eds-pseudo-public")

ce qui requiert `edsnlp[ml]`, `transformers`, `sentencepiece` et `torch` (build CPU).

Le modèle est distribué sous BSD-3-Clause mais son accès HuggingFace est protégé par
un mur d'acceptation : la CI le télécharge au build avec un `HF_TOKEN` et l'embarque
dans le binaire, pour que l'outil installé fonctionne réseau coupé.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from medanonymize.errors import ModelUnavailableError
from medanonymize.spans import PhiSpan

logger = logging.getLogger(__name__)

MODEL_ID = "AP-HP/eds-pseudo-public"
BUNDLED_SUBPATH = Path("models") / "eds-pseudo"

# Labels produits par eds-pseudo, ramenés au vocabulaire de balises de l'outil.
MODEL_LABEL_MAP = {
    "ADRESSE": "ADRESSE",
    "DATE": "DATE",
    "DATE_NAISSANCE": "DATE_NAISSANCE",
    "HOPITAL": "HOPITAL",
    "IPP": "IPP",
    "MAIL": "MAIL",
    "NDA": "NDA",
    "NOM": "NOM",
    "PRENOM": "NOM",
    "SECU": "SECU",
    "TEL": "TEL",
    "VILLE": "VILLE",
    "ZIP": "ZIP",
}

_cached_nlp = None


def _bundle_root() -> Path | None:
    """Racine des ressources embarquées par PyInstaller, si on tourne dans le binaire."""
    meipass = getattr(sys, "_MEIPASS", None)
    return Path(meipass) if meipass else None


def resolve_model_source() -> str:
    """
    Déterminer d'où charger le modèle.

    Ordre : `MEDANONYMIZE_MODEL_DIR` -> modèle embarqué dans le binaire -> cache
    HuggingFace local -> identifiant distant (téléchargement).
    """
    override = os.environ.get("MEDANONYMIZE_MODEL_DIR")
    if override:
        path = Path(override).expanduser()
        if not path.is_dir():
            raise ModelUnavailableError(
                f"MEDANONYMIZE_MODEL_DIR pointe vers un dossier inexistant : {path}"
            )
        return str(path)

    bundle = _bundle_root()
    if bundle:
        bundled = bundle / BUNDLED_SUBPATH
        if bundled.is_dir():
            return str(bundled)

    local = Path(__file__).resolve().parent.parent / BUNDLED_SUBPATH
    if local.is_dir():
        return str(local)

    return MODEL_ID


def _prepare_local_model(path: Path) -> str:
    """
    Rendre un modèle téléchargé chargeable, et retourner le chemin à passer à edsnlp.

    Le dépôt publié n'est pas un simple dossier de poids : sa configuration référence
    des fabriques `eds_pseudo.*` définies par du code Python livré avec le modèle et
    déclarées par points d'entrée dans son `dist-info`. Charger `artifacts/` sans
    avoir rendu ce dossier visible échoue sur
    `Can't find 'eds_pseudo.simple_rules' in registry`.

    Ajouter la racine du dépôt au `sys.path` résout les deux à la fois : le paquet
    devient importable, et `importlib.metadata` découvre ses points d'entrée.
    C'est ce que fait `edsnlp.load("AP-HP/eds-pseudo-public")` en coulisses, et qu'il
    faut reproduire pour un modèle embarqué.
    """
    artifacts = path / "artifacts"
    if (artifacts / "config.cfg").is_file():
        racine = str(path.resolve())
        if racine not in sys.path:
            sys.path.insert(0, racine)
            logger.debug("Dépôt du modèle ajouté au sys.path : %s", racine)
        return str(artifacts)

    if (path / "config.cfg").is_file():
        return str(path)

    raise ModelUnavailableError(
        f"Aucune configuration de modèle dans « {path} » : ni « config.cfg » ni "
        "« artifacts/config.cfg ». Le téléchargement est probablement incomplet."
    )


def load_model(source: str | None = None, *, cache: bool = True):
    """
    Charger le modèle eds-pseudo.

    Échoue explicitement plutôt que de retomber en silence sur les seules règles :
    une baisse muette du rappel est exactement le mode de défaillance dangereux
    pour un outil de pseudonymisation.
    """
    global _cached_nlp
    if cache and _cached_nlp is not None:
        return _cached_nlp

    src = source or resolve_model_source()
    offline = src != MODEL_ID
    if offline:
        src = _prepare_local_model(Path(src))
    logger.info("Chargement du modèle de pseudonymisation (%s)", "embarqué" if offline else "distant")

    try:
        import edsnlp
    except ImportError as exc:  # pragma: no cover - dépendance déclarée
        raise ModelUnavailableError(
            "edsnlp est introuvable. Installez les dépendances : pip install -r requirements.txt"
        ) from exc

    try:
        nlp = edsnlp.load(src)
    except Exception as exc:
        raise ModelUnavailableError(
            f"Impossible de charger le modèle de pseudonymisation depuis « {src} ».\n"
            "Causes probables :\n"
            f"  - modèle non téléchargé : acceptez les conditions sur "
            f"https://huggingface.co/{MODEL_ID} puis `huggingface-cli login`\n"
            "  - installation incomplète : pip install 'edsnlp[ml]' transformers sentencepiece torch\n"
            "  - variable MEDANONYMIZE_MODEL_DIR mal renseignée\n"
            f"Détail : {exc}"
        ) from exc

    _add_date_component(nlp)

    if cache:
        _cached_nlp = nlp
    return nlp


def _add_date_component(nlp) -> None:
    """
    Ajouter `eds.dates` s'il est absent, pour rattraper les dates partielles.

    Attention : `eds.dates` écrit dans `doc.spans["dates"]`, pas dans `doc.ents`.
    L'ancien pipeline le branchait sans jamais relire ce conteneur, donc le
    composant ne servait à rien et « 3 mai » fuyait.
    """
    try:
        if "eds.dates" not in getattr(nlp, "pipe_names", []):
            nlp.add_pipe("eds.dates")
    except Exception as exc:  # pragma: no cover - composant optionnel
        logger.warning("Composant eds.dates indisponible : %s", exc)


def find_phi_model(text: str, nlp) -> list[PhiSpan]:
    """Extraire les empans PHI détectés par le modèle, en offsets caractères."""
    if nlp is None or not text.strip():
        return []

    doc = nlp(text)
    spans: list[PhiSpan] = []

    for ent in doc.ents:
        label = MODEL_LABEL_MAP.get(ent.label_, ent.label_.upper())
        spans.append(PhiSpan(ent.start_char, ent.end_char, label, source="model"))

    # Les conteneurs nommés : `dates` en particulier, ignoré par l'ancien code.
    for key, group in getattr(doc, "spans", {}).items():
        label = "DATE" if key in ("dates", "date") else MODEL_LABEL_MAP.get(key.upper())
        if not label:
            continue
        for span in group:
            spans.append(PhiSpan(span.start_char, span.end_char, label, source="model"))

    return spans
