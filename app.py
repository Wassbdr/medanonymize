#!/usr/bin/env python3
"""
Lanceur de l'interface locale (et point d'entrée du binaire Windows).

    python app.py              # = medanonymize serve
"""

import sys

from medanonymize.cli import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["serve"]))
