# Process your own PDFs

Use a workstation approved for the data. Keep inputs and outputs in separate
local directories, outside this repository. If the documents are real, use a
small authorized sample first and follow the [validation checklist](PRIVACY.md).

## Rules-only batch

Install Python 3.11 or 3.12 and French Tesseract data. On Debian or Ubuntu:

```sh
sudo apt-get install tesseract-ocr tesseract-ocr-fra
pip install .
medanonymize /local/input -o /local/review --mode rules --full --date-mode tag
```

The command writes a `.txt` file per PDF. File processing is non-recursive and
continues after an individual failure; check the exit status before using the
outputs. Open the local review interface with `medanonymize serve --mode rules`
for document-by-document annotation. Review headers and signatures when you
use `--full`, and check OCR against the original.

`--entities NOM,PRENOM,IPP,MAIL` limits the selection. Do not use it in a
sharing workflow unless leaving the unselected categories visible is intended.
Date selection and date policy are separate: `--date-mode keep` leaves dates
visible even if their types are selected.

## Container

```sh
docker build -t medanonymize .
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/input:/in:ro" -v "$PWD/review:/out" \
  medanonymize /in -o /out --full --date-mode tag
```

Create `input` and `review` first. The image defaults to rules and includes
French OCR, not the optional model.

## Python

```python
from medanonymize import process_pdf_pipeline

text = process_pdf_pipeline(
    "/local/input/note.pdf",
    "/local/review/note.txt",
    require_model=False,
    body_only=False,
    date_mode="tag",
)
```

`anonymize_text(text, require_model=False, date_mode="tag")` runs rules on
already extracted text. The output is pseudonymized text, not a redacted PDF.

## Optional model

Accept the access conditions on [AP-HP/eds-pseudo-public](https://huggingface.co/AP-HP/eds-pseudo-public).
Install the CPU Torch wheel with `pip install torch --index-url https://download.pytorch.org/whl/cpu`,
then run `pip install '.[model]'`. Authenticate with `hf auth login` or set
`HF_TOKEN` in your shell environment. Run `medanonymize download-model` and
then use `--mode model`. The download step is explicit, and weights are not
bundled in the package or Docker image.
