#!/usr/bin/env bash
# Reconstruit tout le dossier showcase/ depuis un clone propre, graines fixes.
#
# Outils requis :
#   - Python >= 3.11 (avec venv)
#   - Tesseract OCR + langue française  (apt install tesseract-ocr tesseract-ocr-fra)
#   - ffmpeg avec libx264               (apt install ffmpeg)
#   - Chromium pour Playwright           (installé ci-dessous : playwright install chromium)
# Aucun GPU ni réseau pendant le traitement. La démo utilise les règles seules
# sur un compte rendu fictif. Pour remesurer, installer le NER CPU et ses poids
# locaux à l'avance ; SKIP_BENCH=1 réutilise les mesures versionnées.
#
# Produit : les rapports de mesure (sauf SKIP_BENCH=1), showcase/poster.png, showcase/demo.mp4,
#           showcase/demo.gif, showcase/showcase.json
set -euo pipefail

cd "$(dirname "$0")/.."
PY=${PYTHON:-}
if [ -z "$PY" ]; then
  for candidate in python3.13 python3.12 python3.11 python3; do
    command -v "$candidate" >/dev/null && PY=$candidate && break
  done
fi
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 11))' \
  || { echo "Python >= 3.11 requis (variable PYTHON=...)" >&2; exit 1; }

if [ -z "${VIRTUAL_ENV:-}" ] && [ -z "${SKIP_INSTALL:-}" ]; then
  [ -d .venv ] || "$PY" -m venv .venv
  # shellcheck disable=SC1091
  source .venv/bin/activate
  PY=python
fi
if [ -z "${SKIP_INSTALL:-}" ]; then
  "$PY" -m pip install -q -e ".[showcase]"
  "$PY" -m playwright install chromium
  if [ -z "${SKIP_BENCH:-}" ]; then
    make bench-setup PYTHON="$PY"
  fi
fi

for tool in tesseract ffmpeg; do
  command -v "$tool" >/dev/null || { echo "outil manquant : $tool" >&2; exit 1; }
done

echo "== 1/5 comparaison sur PDF fictifs"
if [ -z "${SKIP_BENCH:-}" ]; then
  export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
  make bench-hard PYTHON="$PY" BENCH_HARD_FLAGS="--all-systems --jobs 5"
  make bench PYTHON="$PY" BENCH_FLAGS="--all-systems --jobs 3"
else
  test -s benchmarks/results.json
  test -s benchmarks/hard/results.json
fi

echo "== 2/5 affiche"
"$PY" showcase/poster.py

echo "== 3/5 démo Playwright (interface locale, mode règles)"
"$PY" showcase/record_demo.py

echo "== 4/5 conversions vidéo"
ffmpeg -loglevel error -y -i showcase/demo.webm -an -c:v libx264 -pix_fmt yuv420p \
  -crf 26 -preset slow -movflags +faststart showcase/demo.mp4
ffmpeg -loglevel error -y -i showcase/demo.mp4 -vf \
  "fps=8,scale=1280:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" \
  showcase/demo.gif
rm -f showcase/demo.webm

echo "== 5/5 showcase.json"
"$PY" showcase/build_json.py

ls -la showcase/demo.gif showcase/demo.mp4 showcase/poster.png showcase/showcase.json
