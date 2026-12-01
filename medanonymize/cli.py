"""
Point d'entrée `medanonymize`.

    medanonymize compte_rendu.pdf -o sortie.txt --mode rules|rules+tagger|rules+ner|model
    medanonymize serve                      # interface locale http://127.0.0.1:8050
    medanonymize download-model             # télécharge eds-pseudo (accès HF requis)
    medanonymize download-ner               # télécharge GLiNER et son tokenizer publics
"""

from __future__ import annotations

import argparse
import logging
import os
import sys


def _download_model(argv: list[str]) -> int:
    from medanonymize.errors import ModelUnavailableError
    from medanonymize.phi_model import MODEL_ID, download_model, user_model_dir

    parser = argparse.ArgumentParser(
        prog="medanonymize download-model",
        description=(
            f"Télécharger {MODEL_ID} avec votre accès HuggingFace. Acceptez d'abord les "
            f"conditions sur https://huggingface.co/{MODEL_ID}."
        ),
    )
    parser.add_argument("--token", help="Jeton HuggingFace (défaut : HF_TOKEN ou huggingface-cli login)")
    parser.add_argument("--target", help=f"Dossier de destination (défaut : {user_model_dir()})")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")

    from pathlib import Path

    try:
        target = download_model(
            token=args.token or os.environ.get("HF_TOKEN"),
            target=Path(args.target) if args.target else None,
        )
    except ModelUnavailableError as exc:
        print(exc, file=sys.stderr)
        return 4
    print(f"Modèle installé : {target}")
    return 0


def _download_ner(argv: list[str]) -> int:
    from medanonymize.errors import ModelUnavailableError
    from medanonymize.phi_ner import download_ner, user_ner_dir

    parser = argparse.ArgumentParser(
        prog="medanonymize download-ner",
        description=f"Télécharger le modèle NER public dans {user_ner_dir()}.",
    )
    parser.parse_args(argv)
    try:
        path = download_ner()
    except ModelUnavailableError as exc:
        print(exc, file=sys.stderr)
        return 4
    print(f"Modèle NER installé : {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--version"]:
        from medanonymize import __version__

        print(f"medanonymize {__version__}")
        return 0
    if argv[:1] == ["serve"]:
        from medanonymize.pipeline import DETECTION_MODES
        from medanonymize.server import run

        parser = argparse.ArgumentParser(prog="medanonymize serve")
        parser.add_argument("legacy_mode", nargs="?", choices=("rules",), help=argparse.SUPPRESS)
        parser.add_argument("--mode", choices=DETECTION_MODES)
        args = parser.parse_args(argv[1:])
        if mode := args.mode or args.legacy_mode:
            os.environ["MEDANONYMIZE_MODE"] = mode
        run()
        return 0
    if argv[:1] == ["download-model"]:
        return _download_model(argv[1:])
    if argv[:1] == ["download-ner"]:
        return _download_ner(argv[1:])
    if argv[:1] == ["--smoke"] and len(argv) >= 2:
        from medanonymize.server import smoke

        return smoke(argv[1])

    from medanonymize.pipeline import main as pipeline_main

    return pipeline_main(argv)


if __name__ == "__main__":
    sys.exit(main())
