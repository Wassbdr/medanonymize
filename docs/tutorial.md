# Process your own PDFs

Use a workstation approved for the data. Keep inputs and outputs in separate
local directories, outside this repository. If the documents are real, use a
small authorized sample first and follow the [validation checklist](PRIVACY.md).

## Local batch

Install Python 3.11 or newer and French Tesseract data. On Debian or Ubuntu:

```sh
sudo apt-get install tesseract-ocr tesseract-ocr-fra
pip install .
medanonymize /local/input -o /local/review --full
```

The command writes neutral names (`doc_0001.txt`, etc.). Do not share the
sensitive `index.csv`, which maps original paths to output names. On POSIX
systems, files use mode 0600 and newly created output directories use 0700.
File processing is non-recursive unless you pass `--recursive`. It continues
after an individual failure; check the exit status before using the outputs.
`--jobs N` runs a batch in parallel without changing its output names or tag
numbers. Open the local review interface with `medanonymize serve`
for document-by-document annotation. Review headers and signatures when you
use `--full`, and check OCR against the original.

`--entities NOM,PRENOM,IPP,MAIL` limits the selection. Do not use it in a
sharing workflow unless leaving the unselected categories visible is intended.
Dates of birth and other detected dates are tagged by default. Date selection
and date policy are separate: `--date-mode keep` leaves dates visible even if
their types are selected, and logs a warning.
Name tags are numbered within each batch (for example, `<NOM_1>`).
Pass `--tags plain` if you do not want the numbers.

Check every output against its source, especially fax scans. The
[hard-set report](../benchmarks/hard/results.md) measures recall on fictitious
letters, not a guarantee of complete redaction on new documents.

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
then use `--mode model` if the model must be present. The CLI and server default
to `auto`: they use the model if edsnlp and local weights are available, or warn
and continue with rules. The download step is explicit, and weights are not
bundled in the package or Docker image.

The optional [local NER mode](NER.md) is separate: install the `ner` extra,
run `medanonymize download-ner` once, then select `--mode rules+ner`.
`auto` never enables it.
