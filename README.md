# MedAnonymize

MedAnonymize extracts and pseudonymizes French clinical PDFs, including scans, on a local workstation for developers and data teams.

![Local review and export of a fictitious report](showcase/demo.gif)

From a clean clone with Python 3.11 or 3.12:

```sh
pip install .
python scripts/benchmark.py --make-sample sample.pdf
medanonymize sample.pdf -o review.txt --mode rules --full --date-mode tag
```

### Held-out hard set: Family 1

Recall for all systems. The two MedAnonymize columns also give **keep phrases touched / 492** and **fully redacted documents / 24**. Time is extract + detect in seconds per document, rules / rules+NER.

| Variant | Rules | Rules+NER | Presidio repo | Presidio-FR | spaCy | Philter | GLiNER alone | s/doc |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Text / letter | 97.5%; 0/492; 6/24 | **99.0%**; 0/492; 10/24 | 49.9% | 84.5% | 33.5% | 50.5% | 61.6% | 0.486 / 6.730 |
| Scan / office | 95.2%; 0/492; 1/24 | **96.9%**; 0/492; 3/24 | 50.1% | 84.2% | 33.8% | 49.5% | 60.4% | 1.978 / 7.807 |
| Scan / noisy | 90.2%; 0/492; 2/24 | **93.2%**; 0/492; 2/24 | 49.6% | 80.6% | 34.2% | 48.5% | 59.0% | 2.491 / 8.825 |
| Scan / fax | 63.1%; 2/492; 0/24 | **68.4%**; 2/492; 0/24 | 44.1% | 61.8% | 31.8% | 42.0% | 44.6% | 2.320 / 7.399 |
| Text / paged | 90.4%; 0/492; 0/24 | **91.7%**; 0/492; 0/24 | 46.2% | 77.5% | 31.9% | 48.1% | 58.3% | 0.679 / 6.475 |
| Scan / paged noisy | 87.0%; 0/492; 0/24 | **90.3%**; 0/492; 0/24 | 51.3% | 77.5% | 34.5% | 49.3% | 58.8% | 3.251 / 8.488 |

`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 make bench-hard BENCH_HARD_FLAGS="--all-systems --jobs 5"`. Both runs used an Intel Xeon (8 cores), 31.3 GiB RAM, no GPU, Python 3.11.18, Tesseract 4.1.1. The [hard-set report](benchmarks/hard/results.md) includes dev results, all variants and detect-only times. Presidio-FR was written within a 2-hour budget from French ID formats, not from `phi_rules.py`.

**Family 1 limits:** The hard-set generator was written after reading the rules, and its author tuned the rules on the dev split. Held-out uses different seeds from the same generator and template family: it measures generalisation across seeds, not across writers. Treat these numbers as an optimistic upper bound for field performance, not a guarantee. Even at 99.0% recall, only 10/24 held-out text letters were fully redacted with rules+NER. Fax is weak: neither MedAnonymize mode fully redacted any of the 24 fax scans.

### Held-out hard set: Family 2

Each cell gives **identifier recall; keep phrases touched / 216; fully redacted documents / 24** on 24 fictitious ASCII memos.

| Variant | Rules | Rules+NER |
| --- | ---: | ---: |
| Text / letter | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Text / two-column | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Text / paged | 336/480 (70.0%); 0/216; 0/24 | 336/480 (70.0%); 5/216; 0/24 |
| Scan / clean | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Scan / office | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Scan / noisy | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 3/216; 24/24 |
| Scan / fax | 224/240 (93.3%); 0/216; 16/24 | 228/240 (95.0%); 6/216; 16/24 |
| Scan / paged noisy | 479/480 (99.8%); 0/216; 23/24 | 479/480 (99.8%); 0/216; 23/24 |

Reproduce with French Tesseract and the local NER weights installed:

```sh
OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  python -m benchmarks.hard --split family2-heldout --with-ner
```

**Family 2 limits:** The same author wrote Family 2 and the rules. Family 2 was written after the owner's miss classes were known, and the rules that now reach 100% on several of its variants were written next. It is not independent: it is a regression check for those classes. 100% on Family 2 does not mean 100% out of distribution.

Rules+NER adds no detections except four identifiers on fax. It touches 3 to 6 more keep phrases than rules alone on seven variants; neither mode touches any on the paged noisy scan.

In native paged PDFs, 144 identifiers sit in repeated page banners. Extraction removes those banners, so the identifiers are absent from the output but count as misses.

**Out-of-distribution:** On three unaccented ASCII letters written by hand outside the generator in a different layout, rules mode with default flags found 33/39 identifiers (85%) and over-masked 0/11 keep phrases. Misses included lowercase names after `Mr.` or `docteur`, a street type after the street name with no postcode on the same line, communes present in the gazetteer in prose and letterheads, and unaccented cues. This check predates the fixes above and has not been rerun because the letters are not in the repository.

### Existing set

| System | Held-out recall, text / scan | Main recall, text / scan | Clinical terms touched and aligned structured leaks | Held-out s/doc, text / scan |
| --- | ---: | ---: | --- | ---: |
| Rules | 99.6% / 97.2% | 99.4% / 96.7% | 0/324 terms and 0 leaks per variant | 0.247 / 1.292 |
| Rules+NER | 99.6% / 97.4% | 99.4% / 96.9% | 0/324 terms and 0 leaks per variant | 2.940 / 4.044 |

`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 make bench BENCH_FLAGS="--all-systems --jobs 3"`. See the [existing-set report](benchmarks/results.md) for all systems and timings.

| External model | Micro precision | Micro recall | Micro F1 | Redact | Redact Full |
| --- | ---: | ---: | ---: | ---: | ---: |
| [eds-pseudo](https://huggingface.co/AP-HP/eds-pseudo-public) (model card, not run here) | 97.0% | 97.8% | 97.4% | 98.8% | 63.1% |

The audit quotes these model-card scores on a different test set. They are not comparable to the measurements above.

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
SKIP_BENCH=1 bash showcase/make_showcase.sh
```

Install French Tesseract for the two benchmark commands above and FFmpeg for the
recording. Install the [CPU NER extra and local weights](docs/NER.md) for the
seven-system runs. The showcase command above reuses the saved measurements.
Use `make test` and `make lint` for local checks.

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
