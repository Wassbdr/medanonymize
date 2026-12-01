"""
Cohérence du spec PyInstaller avec ce que le programme charge réellement.

Ces vérifications existent parce que trois cycles de build consécutifs ont été perdus
sur des erreurs qui ne se voyaient qu'après ~20 minutes de compilation Windows :

* des ressources chargées par chemin et non collectées (`pymupdf.layout`) ;
* un sous-module exclu « parce qu'inutile » mais importé par le cœur de torch
  (`torch.testing._internal`, importé par `torch/library.py`).

Un spec est du code : il se teste.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

from tests.conftest import requires_model

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "MedAnonymize.spec"


def _spec_source() -> str:
    return SPEC.read_text(encoding="utf-8")


def _spec_list(nom: str) -> list[str]:
    """Extraire une liste littérale du spec, sans l'exécuter."""
    source = _spec_source()
    debut = source.index(f"{nom}=[")
    extrait = source[debut + len(nom) + 1 :]
    profondeur = 0
    for index, caractere in enumerate(extrait):
        if caractere == "[":
            profondeur += 1
        elif caractere == "]":
            profondeur -= 1
            if profondeur == 0:
                return ast.literal_eval(extrait[: index + 1])
    raise AssertionError(f"liste « {nom} » introuvable dans le spec")


def test_spec_est_valide():
    ast.parse(_spec_source())


def test_mode_onedir():
    """
    `--onefile` se décompresserait dans %TEMP% à chaque lancement.

    Avec torch et le modèle, cela représente plus d'une minute de démarrage et un
    risque de dépasser la limite de 2 Go par fichier des GitHub Releases.
    """
    source = _spec_source()
    assert "COLLECT(" in source
    assert "exclude_binaries=True" in source


def test_pymupdf_collecte():
    """Ses ressources ONNX sont chargées par chemin, invisibles à l'analyse statique."""
    assert '"pymupdf"' in _spec_source()


def test_upx_desactive():
    """UPX corrompt régulièrement les DLL de torch."""
    assert "upx=False" in _spec_source()


@pytest.mark.parametrize("module", ["torch", "transformers"])
def test_pas_de_collect_all_sur_les_gros_paquets(module):
    """
    `collect_all` sur torch ou transformers tire tout l'arbre.

    Pour transformers, cela représente les ~300 architectures (Qwen, Gemma, Llama…)
    alors que le modèle n'utilise qu'un encodeur CamemBERT.
    """
    source = _spec_source()
    boucle = re.search(r"for package in \(([^)]*)\)", source, re.S)
    assert boucle, "boucle de collecte introuvable"
    assert f'"{module}"' not in boucle.group(1)


def test_aucune_exclusion_de_sous_module():
    """
    N'exclure que des paquets entiers.

    Exclure un sous-module d'une dépendance dont on ne maîtrise pas les imports
    internes produit un binaire qui compile puis échoue à l'exécution.
    """
    for exclu in _spec_list("excludes"):
        assert "." not in exclu, (
            f"« {exclu} » est un sous-module : son exclusion peut casser le binaire "
            "sans que la compilation échoue"
        )


@pytest.fixture(scope="module")
def modules_charges() -> list[str]:
    """
    Modules importés par un chargement réel du modèle, dans un processus neuf.

    La mesure se fait en sous-processus : sous pytest, `sys.modules` contient le
    lanceur et ses dépendances, ce qui produirait de faux positifs (`pytest` figure
    légitimement dans les exclusions du bundle).
    """
    import json
    import subprocess

    programme = (
        "import sys, json;"
        "from medanonymize.phi_model import load_model;"
        "load_model();"
        "print(json.dumps(sorted(sys.modules)))"
    )
    resultat = subprocess.run(
        [sys.executable, "-c", programme],
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=900,
    )
    if resultat.returncode != 0:
        pytest.skip(f"chargement du modèle impossible : {resultat.stderr[-300:]}")
    return json.loads(resultat.stdout.strip().splitlines()[-1])


@requires_model
def test_aucun_module_charge_n_est_exclu(modules_charges):
    """
    Le filet qui aurait évité le cycle perdu sur `torch.testing._internal`.

    `torch/library.py`, au cœur de torch, importe ce module : l'exclure produisait un
    binaire qui compilait puis échouait au chargement du modèle.
    """
    exclus = set(_spec_list("excludes"))
    fautifs = sorted(
        module
        for module in modules_charges
        if module in exclus or any(module.startswith(f"{e}.") for e in exclus)
    )
    assert not fautifs, f"modules exclus du bundle alors qu'ils sont chargés : {fautifs[:10]}"


@requires_model
def test_architecture_du_modele_declaree(modules_charges):
    """
    Les imports ciblés doivent couvrir les architectures réellement utilisées.

    `AutoModel` résout les classes par nom : PyInstaller ne peut pas le deviner. Ce
    test a révélé `transformers.models.encoder_decoder`, absent de la liste initiale.
    """
    familles = {
        module.split(".")[2]
        for module in modules_charges
        if module.startswith("transformers.models.") and module.count(".") >= 2
    }
    source = _spec_source()
    non_declarees = sorted(f for f in familles if f'transformers.models.{f}"' not in source)
    assert not non_declarees, (
        f"architectures chargées mais absentes des hiddenimports : {non_declarees}"
    )


def test_le_modele_n_est_jamais_embarque():
    """Le modèle eds-pseudo est sous accès protégé : aucun artefact public ne l'inclut."""
    source = _spec_source()
    assert "build/models" not in source and '"models/eds-pseudo"' not in source
    workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "snapshot_download" not in workflow
    assert "HF_TOKEN" not in workflow
