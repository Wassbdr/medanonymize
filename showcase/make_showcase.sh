#!/usr/bin/env bash
# Rebuild showcase/ from a clean clone with fixed seeds.
#
#   bash showcase/make_showcase.sh            stills, media.json and showcase.json
#   bash showcase/make_showcase.sh --video    also re-capture and re-render the GIF and videos
#   SKIP_BENCH=1 reuses the saved benchmark results instead of measuring again.
#
# Required tools (versions used for the committed media):
#   Python >= 3.11, Tesseract 4.1.1 with French data, ffmpeg 4.4 with libx264,
#   Playwright 1.65.2 with its Chromium, Pillow 13.0.0, IBM Plex 6.4 (showcase/fonts, OFL).
#   The no-network shot also needs unshare and strace; it is skipped without them.
# Nothing is sent to a network while documents are processed. All inputs are fictitious.
set -euo pipefail

VIDEO=0
for arg in "$@"; do
  case "$arg" in
    --video) VIDEO=1 ;;
    *) echo "usage: make_showcase.sh [--video]" >&2; exit 2 ;;
  esac
done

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

echo "== 1/4 benchmarks on fictitious PDFs"
if [ -z "${SKIP_BENCH:-}" ]; then
  export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
  make bench-hard PYTHON="$PY" BENCH_HARD_FLAGS="--all-systems --jobs 5"
  make bench PYTHON="$PY" BENCH_FLAGS="--all-systems --jobs 3"
else
  test -s benchmarks/results.json
  test -s benchmarks/hard/results.json
fi

if [ "$VIDEO" = 1 ]; then
  echo "== 2/4 structures and captures (fictitious letter, real OCR, UI and CLI runs)"
  "$PY" showcase/video/data.py
  "$PY" showcase/video/capture.py
  echo "== 3/4 videos and hero GIF"
  "$PY" showcase/video/demo.py
  "$PY" showcase/video/explainer.py
else
  echo "== 2/4 structures (fictitious letter, real OCR)"
  "$PY" showcase/video/data.py
fi

echo "== 4/4 stills, media.json, showcase.json"
"$PY" showcase/video/stills.py
"$PY" showcase/video/media.py
"$PY" showcase/build_json.py
