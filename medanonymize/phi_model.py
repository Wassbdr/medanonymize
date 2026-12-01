"""
Chargement du modèle de pseudonymisation eds-pseudo (AP-HP) et extraction des empans.

Le package `eds-pseudo` n'est pas nécessaire au runtime — c'est le pipeline
d'entraînement. Charger le modèle publié suffit :

    nlp = edsnlp.load("AP-HP/eds-pseudo-public")

ce qui requiert `edsnlp[ml]`, `transformers`, `sentencepiece` et `torch` (build CPU).

Le modèle est distribué sous BSD-3-Clause mais son accès HuggingFace est protégé par
un mur d'acceptation : il n'est **jamais** embarqué dans un artefact public. Chaque
utilisateur le télécharge une fois avec son propre accès (`medanonymize download-model`),
dans un dossier utilisateur ; l'outil fonctionne ensuite réseau coupé.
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


def user_model_dir() -> Path:
    """
    Dossier utilisateur où `download_model` dépose le modèle.

    Hors du dossier d'installation : l'installeur ne contient pas le modèle, et une
    mise à jour de l'outil ne doit pas obliger à le retélécharger.
    """
    home = os.environ.get("MEDANONYMIZE_HOME")
    if home:
        base = Path(home).expanduser()
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "MedAnonymize"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "medanonymize"
    return base / BUNDLED_SUBPATH


def model_is_installed() -> bool:
    """Vrai si un modèle local est disponible sans réseau."""
    source = resolve_model_source()
    return source != MODEL_ID


def _write_dist_info(model_dir: Path) -> None:
    """
    Déclarer les fabriques `eds_pseudo.*` du modèle téléchargé.

    `edsnlp.load("AP-HP/eds-pseudo-public")` installe le dépôt avec pip, ce qui crée un
    `dist-info` porteur des points d'entrée `spacy_factories`. Dans le binaire Windows,
    pip n'existe pas : on écrit ce `dist-info` à partir du `pyproject.toml` du dépôt.
    """
    if any(model_dir.glob("*.dist-info")):
        return
    import tomllib

    pyproject = model_dir / "pyproject.toml"
    if not pyproject.is_file():
        raise ModelUnavailableError(
            f"Téléchargement incomplet : « {pyproject} » introuvable, impossible "
            "d'enregistrer les composants du modèle."
        )
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    project = data.get("project") or {}
    poetry = data.get("tool", {}).get("poetry", {})
    name = (project.get("name") or poetry.get("name") or "eds-pseudo-public").replace("-", "_")
    version = project.get("version") or poetry.get("version") or "0.0.0"
    groups = project.get("entry-points") or poetry.get("plugins") or {}

    dist_info = model_dir / f"{name}-{version}.dist-info"
    dist_info.mkdir(exist_ok=True)
    (dist_info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n", encoding="utf-8"
    )
    lines = []
    for group, entries in groups.items():
        lines.append(f"[{group}]")
        lines += [f"{key} = {value}" for key, value in entries.items()]
        lines.append("")
    (dist_info / "entry_points.txt").write_text("\n".join(lines), encoding="utf-8")


def download_model(token: str | None = None, target: Path | None = None) -> Path:
    """
    Télécharger le modèle avec l'accès HuggingFace de l'utilisateur.

    Prérequis : avoir accepté les conditions sur https://huggingface.co/AP-HP/eds-pseudo-public
    et fournir un jeton (`HF_TOKEN`, `huggingface-cli login`, ou l'argument `token`).
    """
    try:
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        raise ModelUnavailableError(
            "huggingface_hub est introuvable : pip install 'medanonymize[model]'"
        ) from exc

    target = target or user_model_dir()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        snapshot_download(MODEL_ID, token=token or None, local_dir=str(target))
    except Exception as exc:
        raise ModelUnavailableError(
            f"Téléchargement de {MODEL_ID} impossible. Vérifiez que vous avez accepté "
            f"les conditions sur https://huggingface.co/{MODEL_ID} et que votre jeton "
            f"est valide. Détail : {exc}"
        ) from exc
    _write_dist_info(target)
    _prepare_local_model(target)
    logger.info("Modèle installé dans %s", target)
    return target


def resolve_model_source() -> str:
    """
    Déterminer d'où charger le modèle.

    Ordre : `MEDANONYMIZE_MODEL_DIR` -> dossier utilisateur (`download_model`) ->
    `models/eds-pseudo` à la racine du dépôt -> identifiant distant (edsnlp télécharge
    alors lui-même, avec l'accès HuggingFace de l'utilisateur).
    """
    override = os.environ.get("MEDANONYMIZE_MODEL_DIR")
    if override:
        path = Path(override).expanduser()
        if not path.is_dir():
            raise ModelUnavailableError(
                f"MEDANONYMIZE_MODEL_DIR pointe vers un dossier inexistant : {path}"
            )
        return str(path)

    user_dir = user_model_dir()
    if (user_dir / "artifacts" / "config.cfg").is_file() or (user_dir / "config.cfg").is_file():
        return str(user_dir)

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
    logger.info("Chargement du modèle de pseudonymisation (%s)", "local" if offline else "distant")

    try:
        import edsnlp
    except ImportError as exc:  # pragma: no cover - dépendance déclarée
        raise ModelUnavailableError(
            "edsnlp est introuvable. Installez le mode modèle : pip install '.[model]'"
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
            "  - ou bien lancez `medanonymize download-model`, ou `--mode rules`\n"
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
