# MedAnonymize

MedAnonymize extracts and pseudonymizes French clinical PDFs, including scans, on a local workstation for developers and data teams.

![Local review and export of a fictitious report](showcase/demo.gif)

From a clean clone with Python 3.11 or 3.12:

```sh
pip install .
python scripts/benchmark.py --make-sample sample.pdf
medanonymize sample.pdf -o review.txt --mode rules --full --date-mode tag
```

| Tool | Main recall, text / scan | Held-out recall, text / scan | Structured leaks, all | Clinical terms masked, all |
| --- | ---: | ---: | ---: | ---: |
| **MedAnonymize (rules only)** | **99.5% / 95.8%** | **99.4% / 95.9%** | **0** | **0 / 1,296** |
| Presidio (French) | 64.5% / 62.3% | 60.6% / 61.6% | 496 | 508 / 1,296 |
| spaCy `fr_core_news_lg` | 43.6% / 41.8% | 44.8% / 45.9% | 865 | 508 / 1,296 |
| Philter (English default) | 59.2% / 56.8% | 58.0% / 55.5% | 412 | 1,080 / 1,296 |

`make bench`: 36 fictitious reports per layout and modality, seeds 2026, 2027 and
2028, Tesseract 4.1.1, Intel Xeon Processor (8 vCPU, no GPU). The rules run takes
0.195 s per text report and 1.233 s per scan on the main layout. All 1,060
structured annotations aligned. A leak counts an aligned occurrence left wholly
or partly visible. See the [per-type results and iterations](benchmarks/results.md).

**Private by design:** Documents, text and tags stay on the workstation. The
output is pseudonymized text, not an anonymized PDF. Review it before sharing.

```mermaid
flowchart LR
    A[PDF] --> B[Extract text or run French OCR]
    B --> C[Apply rules and optional local model]
    C --> D[Review and export text]
```

## Install

Use Python 3.11 or newer. Once a release is available on PyPI, install it
with `python -m pip install medanonymize`. Until then, install from source:

```sh
git clone https://github.com/Wassbdr/classify_extract.git
cd classify_extract
python -m pip install .
```

For a pinned source install, first run
`python -m pip install -r requirements.lock`, then
`python -m pip install --no-deps .`. Contributors can also install
`requirements-dev.lock`.

Native PDFs do not require OCR. For scans, install Tesseract and its French
language data:

- Debian or Ubuntu: `sudo apt install tesseract-ocr tesseract-ocr-fra`.
- macOS: `brew install tesseract tesseract-lang`.
- Windows: use the source install commands above and install Tesseract with
  `fra.traineddata` in its `tessdata` directory, or use the prebuilt
  [Windows installer](https://github.com/Wassbdr/classify_extract/releases),
  which includes French OCR. For a nonstandard Tesseract install, point
  `MEDANONYMIZE_TESSERACT_DIR` at the directory containing the executable and
  `tessdata`.

Optional extras are `.[ner]` for [local GLiNER](docs/NER.md) and `.[model]`
for the [optional local model](#optional-model). Use `medanonymize[ner]` or
`medanonymize[model]` once the package is published. Follow the linked guides
for the CPU PyTorch install and the one-time model download.

## Use it

- [English tutorial with Docker and Python examples](docs/tutorial.md)
- [Guide en français](docs/utilisation.md)
- [Privacy and validation checklist](docs/PRIVACY.md) · [Architecture](docs/architecture.md)

To review a single file in the browser, run
`medanonymize serve` and open [127.0.0.1:8050](http://127.0.0.1:8050).

For batch processing, give the CLI a directory and a separate output directory:

```sh
medanonymize input/ -o review/ --full --recursive --jobs 4 --report review/report.json
```

By default, the CLI returns the clinical body and replaces detected dates,
including dates of birth, with tags. Pass `--full` to include extractable headers
and signatures. `--date-mode shift` shifts dates by a secret, stable offset per
patient. It uses the IPP, then NIR/INS, then birth date and patient surname, or
a pseudorandom offset specific to the PDF contents if none is available. The key
stays local at `~/.config/medanonymize/key` (POSIX mode 0600); override the path
with `MEDANONYMIZE_KEY_FILE`. Partial dates use the letter date or the nearest
full care date to infer a year; if that is not possible, they are tagged.
`--date-mode keep` leaves dates visible and logs a warning.
`--entities NOM,PRENOM,IPP` restricts which types are masked; unselected types
remain visible.

Names use neutral numbered tags such as `<NOM_1>` and `<PRENOM_1>` by
default. Numbers follow first appearance within a CLI batch, and unambiguous
variants of a name share a number across its files. The same local key is used
for an HMAC of the normalized name, with a separate purpose from date shifting.
The lookup stays in memory and is reset for each run or API upload. Use
`--tags plain` to restore unnumbered tags. Review homonyms and incomplete names
manually; numbering is not proof of identity.

For opt-in CPU named entity recognition without gated weights, see the
[local GLiNER setup](docs/NER.md) for `--mode rules+ner`.

Batch outputs use neutral names (`doc_0001.txt`, etc.). `--jobs N` runs PDF
extraction and detection in up to N worker processes, each with its own model
instance if applicable. It preserves output order and pseudonyms. The local
`index.csv` maps original paths to output names and is sensitive: do not share
it. With `--recursive`, paths in the index are relative to the input directory.
A single-file output keeps the name passed to `-o`.

`--format json` outputs pseudonymized text and replacement spans as
`{start, end, label}` objects. Offsets are zero-based Unicode character
positions in the output text, with an exclusive end. `--report FILE` writes
per-file output names, page and OCR information, counts by label, warning
codes, and processing time, without input paths or identifier values. On
POSIX, output files and reports have mode 0600 and new output directories
have mode 0700.

## Optional model

Accept the access conditions on [AP-HP/eds-pseudo-public](https://huggingface.co/AP-HP/eds-pseudo-public).
Install the CPU build of Torch, then the model extra:

```sh
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install '.[model]'
medanonymize download-model
```

Authenticate with `hf auth login` or set `HF_TOKEN` in the shell before the
download. The CLI and local server default to `auto`: they use the model when
edsnlp and local weights are available, otherwise they warn and continue with
rules. Use `--mode model` to require the model, or `--mode rules` to run only
rules. Weights are not distributed in the package, container or Windows installer.

## Reproduce

```sh
make bench-setup
make bench
bash showcase/make_showcase.sh
```

Install French Tesseract for the benchmark and FFmpeg for the recording. The
main and held-out layouts use different wording, scan skew and image quality.
The comparison runs the same text through each tool. It reports complete
identifier masking and clinical term preservation, not re-identification risk.
Use `make test` and `make lint` for local checks.

`make bench` also runs the [hard-set comparison](benchmarks/hard/results.md).
Run only that comparison with `make bench-hard`, or use
`OMP_THREAD_LIMIT=1 python -m benchmarks.hard --quick --split dev` for text-only
development checks. The development seed is 7001; the held-out seed is 7919 and
its 24 letters were frozen before detector changes.

The hard set reconstructs the audit's template from its written specification,
not the original PDFs or generator code. The audit hard-set author read the
rules and chose some phrases to trigger them. The held-out split uses new
values with the same template family, so it is not an independent clinical or
template-family validation. The report separates regex traps from other keep
phrases. On systems without DejaVu Sans, text uses Helvetica; the note uses
Times Italic with a slanted baseline instead of a handwriting font.

## Roadmap and known limitations

- Improve names degraded by OCR and names without a signature, title or other cue.
- Add more PDF layouts and test more scan conditions. These fictitious results do
  not predict performance on your documents.
- OCR uses Tesseract. A RapidOCR pilot with a Latin recognizer was slower and
  caught fewer identifiers on the dev scan profiles, so it is not included.
- Presidio and spaCy match the rules for some types, notably commune names.
  The benchmark does not show strictly higher recall for every identifier type.
- The text output does not redact metadata, images or handwriting in the source
  file. Keep the source file protected.
- The optional model was not benchmarked because gated weights were unavailable.

[MIT license](LICENSE) for this repository. PyMuPDF and PyMuPDF4LLM are separate
AGPL/commercial dependencies; review their licenses before redistribution.
