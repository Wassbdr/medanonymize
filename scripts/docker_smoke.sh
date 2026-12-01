#!/usr/bin/env bash
# Build-time check of the Docker image: one text PDF and one scanned PDF, no network.
set -euo pipefail

image=${1:-medanonymize:ci}
work=$(mktemp -d)
trap 'docker run --rm --entrypoint sh -v "$work:/work" "$image" -c "rm -f /work/*" || true; rm -rf "$work"' EXIT
chmod 777 "$work"

docker run --rm -i --network none --entrypoint python -v "$work:/work" "$image" - <<'PY'
import pymupdf

text = ("Compte rendu de consultation\n"
        "Motif de consultation :\n"
        "Mme DUPONT Marie (IPP : 08812345) est suivie pour une maladie de Huntington.\n"
        "Examen clinique :\n"
        "Chorée des membres supérieurs, marche ataxique.\n")
with pymupdf.open() as doc:
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 545, 780), text, fontname="helv", fontsize=12)
    doc.save("/work/text.pdf")
    pixmap = page.get_pixmap(dpi=200)
with pymupdf.open() as scan:
    page = scan.new_page()
    page.insert_image(page.rect, pixmap=pixmap)
    scan.save("/work/scan.pdf")
PY

for name in text scan; do
    docker run --rm --network none -v "$work:/work" "$image" "$name.pdf" -o "$name.txt" --mode rules
    # Output files are 0600 and owned by the container user.
    out=$(docker run --rm --network none --entrypoint cat -v "$work:/work" "$image" "$name.txt")
    grep -Eq "<NOM_[0-9]+>" <<<"$out"
    grep -q "<IPP>" <<<"$out"
    grep -q "Huntington" <<<"$out"
    ! grep -q "DUPONT" <<<"$out"
    echo "OK $name.pdf"
done
test "$(docker run --rm --entrypoint id "$image" -u)" = 10001
