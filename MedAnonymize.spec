# -*- mode: python ; coding: utf-8 -*-
"""
Empaquetage PyInstaller de MedAnonymize (Windows).

Mode `onedir` et non `onefile` : avec torch (~750 Mo) et Tesseract, un binaire
autoextractible se décompresserait dans `%TEMP%` à *chaque* lancement — plusieurs
dizaines de secondes de démarrage, et un risque de dépasser la limite de 2 Go par
fichier des GitHub Releases. Le dossier produit est ensuite empaqueté par Inno Setup
(`installer.iss`) en un vrai installeur `MedAnonymize-Setup.exe`.

Ressources embarquées, pour un fonctionnement hors ligne complet :
  * `models/eds-pseudo`  — modèle de pseudonymisation AP-HP (BSD-3-Clause) ;
  * `tesseract/`         — moteur OCR + données de langue françaises ;
  * `static/`            — interface web locale.
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

ROOT = Path(SPECPATH)

datas = [("static", "static")]
binaries = []
hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "medanonymize",
]

# `collect_all` est réservé aux paquets qui résolvent leurs composants par registre à
# l'exécution, donc invisibles à l'analyse statique — et qui restent petits.
#
# `pymupdf` est indispensable : son sous-paquet `layout` embarque ~49 Mo de modèles
# ONNX chargés par chemin. Les omettre produit un binaire qui échoue dès la première
# extraction.
#
# `torch` et `transformers` en sont volontairement absents : `collect_all` y tire tout
# l'arbre — les ~300 architectures de transformers (Qwen, Gemma, Llama…) et
# `torch.testing._internal` en entier — soit plusieurs gigaoctets inutiles qui font
# dépasser la limite de 2 Go par fichier des GitHub Releases. Les hooks intégrés de
# PyInstaller les traitent correctement et de façon conservatrice.
for package in ("edsnlp", "spacy", "thinc", "pymupdf", "pymupdf4llm"):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
        datas += pkg_datas
        binaries += pkg_binaries
        hiddenimports += pkg_hidden
    except Exception as exc:  # pragma: no cover - dépendance absente au build
        print(f"[spec] collect_all({package}) ignoré : {exc}")

# eds-pseudo repose sur un encodeur CamemBERT (`model_type: camembert`, classe
# `CamembertModel`) : seules ces architectures sont nécessaires, et elles doivent être
# déclarées explicitement car `AutoModel` les résout dynamiquement par nom.
hiddenimports += [
    "transformers.models.camembert",
    "transformers.models.camembert.configuration_camembert",
    "transformers.models.camembert.modeling_camembert",
    "transformers.models.camembert.tokenization_camembert",
    "transformers.models.camembert.tokenization_camembert_fast",
    "transformers.models.roberta",
    "transformers.models.roberta.configuration_roberta",
    "transformers.models.roberta.modeling_roberta",
    "transformers.models.auto",
    "transformers.models.auto.configuration_auto",
    "transformers.models.auto.modeling_auto",
    "transformers.models.auto.tokenization_auto",
    # Tiré par `AutoModel` lors de la résolution de l'encodeur : absent de la liste
    # initiale, et repéré par `tests/test_bundle.py` en comparant les modules
    # réellement chargés aux imports déclarés.
    "transformers.models.encoder_decoder",
    "transformers.models.encoder_decoder.configuration_encoder_decoder",
    "sentencepiece",
    "tokenizers",
    "safetensors",
    "safetensors.torch",
]

try:
    datas += collect_data_files("transformers", includes=["**/*.json", "**/*.txt"])
except Exception as exc:  # pragma: no cover
    print(f"[spec] données transformers ignorées : {exc}")

for package in ("sentencepiece", "tokenizers", "safetensors"):
    try:
        datas += collect_data_files(package)
    except Exception:  # pragma: no cover
        pass

# Modèle de pseudonymisation : embarqué pour que l'outil fonctionne réseau coupé.
model_dir = ROOT / "build" / "models" / "eds-pseudo"
if model_dir.is_dir():
    datas.append((str(model_dir), "models/eds-pseudo"))
    print(f"[spec] modèle embarqué depuis {model_dir}")
else:
    print(
        "[spec] AVERTISSEMENT : aucun modèle dans build/models/eds-pseudo — "
        "le binaire tentera un téléchargement au premier lancement."
    )

# Tesseract : le dossier d'installation est copié en entier. Le moteur est invoqué
# en sous-processus, donc regrouper l'exécutable et ses DLL est plus robuste que
# de déclarer chaque bibliothèque une par une.
tesseract_dir = ROOT / "build" / "tesseract"
if tesseract_dir.is_dir():
    datas.append((str(tesseract_dir), "tesseract"))
    print(f"[spec] Tesseract embarqué depuis {tesseract_dir}")
else:
    print("[spec] AVERTISSEMENT : Tesseract absent — les PDF scannés seront refusés.")

a = Analysis(
    ["app.py"],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Allègement, limité aux paquets ENTIERS dont on maîtrise l'absence.
    #
    # Ne jamais exclure un sous-module de torch : `torch.testing._internal` avait été
    # retiré comme « arbre de test inutile à l'inférence », alors que `torch/library.py`
    # — du cœur de torch — l'importe. Le binaire compilait puis échouait au chargement
    # du modèle sur « No module named 'torch.testing._internal' ».
    # `tests/test_bundle.py` vérifie désormais qu'aucun module réellement chargé ne
    # figure dans cette liste.
    excludes=[
        "tkinter",
        "matplotlib",
        "PyQt5",
        "PySide2",
        "IPython",
        "notebook",
        "pytest",
        "torchvision",
        "torchaudio",
        "tensorflow",
        "jax",
        "flax",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MedAnonymize",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    # UPX corrompt régulièrement les DLL de torch : compression laissée à Inno Setup.
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="MedAnonymize",
)
