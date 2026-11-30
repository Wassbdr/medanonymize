# MedAnonymize

MedAnonymize extracts the clinical body of French medical report PDFs, scans included, and pseudonymises the identifying data on a local workstation, for developers and data teams who cannot send the documents anywhere.

![Review UI on a fictitious scanned letter: identifiers replaced by tags, one span corrected by hand](showcase/hero.gif)

Scanned pages are straightened, read as Tesseract word boxes and rebuilt into columns, table rows and letterhead blocks before any detection runs. Rules for French identifier formats and names in context then decide span by span, and clinical guards keep text that only looks like an identifier: a disease named after a person, a dose, a score, an age. Names get numbered tags that stay the same across a batch, and dates can be shifted by a keyed offset per patient.

Identifier recall on held-out fictitious documents. In the MedAnonymize rows, the hard-set cells also give keep phrases touched / 492 and fully redacted documents / 24.

| System | Hard set, text letters | Hard set, noisy scans | Hard set, fax scans | Existing set, text / scan | Independent set |
| --- | --- | --- | --- | ---: | ---: |
| MedAnonymize rules | 97.5%; 0/492; 6/24 | 89.3%; 0/492; 0/24 | 69.4%; 0/492; 0/24 | 99.6% / 95.9% | 61.7% |
| MedAnonymize rules+NER | **99.0%**; 0/492; 10/24 | **91.8%**; 0/492; 0/24 | **72.8%**; 0/492; 0/24 | 99.6% / 96.5% | **85.8%** |
| Presidio + French recognizers | 84.7% | 81.1% | 62.5% | 91.4% / 88.0% | 78.6% |
| GLiNER alone | 61.6% | 58.1% | 48.9% | 84.9% / 83.0% | 82.5% |
| Philter stock | 50.5% | 47.9% | 42.6% | 57.5% / 55.8% | 69.6% |
| Presidio repo config | 49.9% | 49.2% | 43.3% | 59.3% / 58.6% | 66.2% |
| spaCy fr_core_news_lg | 33.5% | 33.5% | 30.1% | 43.5% / 42.3% | 44.3% |

| Columns | Command |
| --- | --- |
| Hard set (seed 7919) | `OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m benchmarks.hard --all-systems --jobs 5` |
| Existing set | `OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m scripts.comparison --all-systems --jobs 3` |
| Independent set | `python -m benchmarks.independent --all-systems` |

The hard set and the existing set were written by the author of the rules, so they measure generalisation across seeds, not across writers. The independent set was written and annotated by the eds-pseudo authors and nothing was tuned on it: there, rules alone reach 61.7% and sit below three reference tools, and the NER layer is what brings recall to 85.8%. Details and limits are in [Benchmarks](#benchmarks).

From a clean clone with Python 3.11 or newer:

```sh
pip install .
python scripts/benchmark.py --make-sample sample.pdf
medanonymize sample.pdf -o review.txt --mode rules --full --date-mode tag
```

## How it works

![Pipeline: PDF, scan OCR, layout, clinical body, rules and guards, replacement, review](showcase/pipeline.png)

1. **PDF.** Pages with a text layer are read directly. Pages without one are treated as scans.
2. **Scan OCR.** The page image is straightened by an estimated skew angle and upscaled; bilevel fax pages are lightly blurred first. Tesseract returns word boxes, not a text stream.
3. **Layout.** Word boxes are grouped into columns and rows, so a letterhead next to an address block or a table of results keeps its reading order. A banner repeated on every page is kept once.
4. **Clinical body.** Letterhead, administrative header and footer are set apart from the body. `--full` keeps them in the output.
5. **Rules and guards.** Format rules cover NIR with key check, IPP, NDA, RPPS, phone, email, IBAN, postcode, address and dates. Names are found from titles, signatures, cues and a commune gazetteer, then propagated in the document. Guards refuse a span that is a clinical term in its context.
6. **Replacement.** Identifiers become tags such as `<NOM_1>`; dates become tags or are shifted by a stable offset derived from a local key and the patient identifier.
7. **Review.** The local UI shows every tagged span next to the source and lets the reviewer add or remove one before export.

[Architecture notes](docs/architecture.md) describe the modules.

[![Demo video: review UI, batch run and no-network run](showcase/videos/demo.png)](showcase/videos/demo.mp4)

[![Explainer video: from scan to word boxes, layout, span decisions and tags](showcase/videos/explainer.png)](showcase/videos/explainer.mp4)

Both videos and the GIF are recorded from the product running on fictitious letters and are rebuilt by `bash showcase/make_showcase.sh --video`.

## Use it on your own data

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


### CLI, UI and API

- [English tutorial with Docker and Python examples](docs/tutorial.md)
- [Guide en français](docs/utilisation.md)
- [Privacy and validation checklist](docs/PRIVACY.md)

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

From Python, `process_pdf_detailed` returns the extracted text, the detected spans and the pseudonymised text:

```python
from medanonymize.pipeline import process_pdf_detailed

result = process_pdf_detailed("report.pdf", require_model=False)  # rules only
print(result["anonymized"])
```

With `medanonymize serve` running, the same processing is available over HTTP on the local machine:

```sh
curl -F file=@report.pdf http://127.0.0.1:8050/api/anonymize
```

To use only the French recognizers inside an existing Presidio setup, install the separate [`presidio-fr-recognizers`](presidio-fr-recognizers/README.md) package from this repository.

### Optional gated model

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

## Benchmarks

All documents are fictitious. Every figure below is copied from a results file in the repository: [hard set](benchmarks/hard/results.md), [Family 2](benchmarks/hard/family2/results.md), [existing set](benchmarks/results.md), [independent set](benchmarks/independent/results.md). Runs used an Intel Xeon (8 cores), 31.3 GiB RAM, no GPU, Python 3.11.18, Tesseract 4.1.1.

### Held-out hard set: Family 1

Recall for all systems. The two MedAnonymize columns also give **keep phrases touched / 492** and **fully redacted documents / 24**. Time is extract + detect in seconds per document, rules / rules+NER.

| Variant | Rules | Rules+NER | Presidio repo | Presidio-FR | spaCy | Philter | GLiNER alone | s/doc |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Text / letter | 97.5%; 0/492; 6/24 | **99.0%**; 0/492; 10/24 | 49.9% | 84.7% | 33.5% | 50.5% | 61.6% | 0.599 / 8.075 |
| Text / paged | 98.0%; 0/492; 8/24 | **99.8%**; 0/492; 20/24 | 53.9% | 84.6% | 35.7% | 51.9% | 66.7% | 0.700 / 7.109 |
| Scan / office | 95.7%; 0/492; 2/24 | **97.2%**; 0/492; 3/24 | 49.7% | 84.3% | 33.4% | 49.8% | 60.5% | 2.790 / 9.428 |
| Scan / noisy | 89.3%; 0/492; 0/24 | **91.8%**; 0/492; 0/24 | 49.2% | 81.1% | 33.5% | 47.9% | 58.1% | 3.597 / 10.003 |
| Scan / fax | 69.4%; 0/492; 0/24 | **72.8%**; 0/492; 0/24 | 43.3% | 62.5% | 30.1% | 42.6% | 48.9% | 3.064 / 9.192 |
| Scan / paged noisy | 94.3%; 0/492; 1/24 | **96.8%**; 0/492; 2/24 | 54.0% | 83.1% | 34.6% | 51.2% | 63.0% | 4.721 / 10.445 |

The [hard-set report](benchmarks/hard/results.md) includes dev results, all variants and detect-only times. Presidio-FR is the [`presidio-fr-recognizers`](presidio-fr-recognizers/README.md) pack, first written within a 2-hour budget from French ID formats, not from `phi_rules.py`.

**Family 1 limits:** The hard-set generator was written after reading the rules, and its author tuned the rules on the dev split. Held-out uses different seeds from the same generator and template family: it measures generalisation across seeds, not across writers. Treat these numbers as an optimistic upper bound for field performance, not a guarantee. Even at 99.0% recall, only 10/24 held-out text letters were fully redacted with rules+NER. Fax is weak: neither MedAnonymize mode fully redacted any of the 24 fax scans.

### Held-out hard set: Family 2

Each cell gives **identifier recall; keep phrases touched / 216; fully redacted documents / 24** on 24 fictitious ASCII memos.

| Variant | Rules | Rules+NER |
| --- | ---: | ---: |
| Text / letter | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Text / two-column | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Text / paged | 480/480 (100.0%); 0/216; 24/24 | 480/480 (100.0%); 0/216; 24/24 |
| Scan / clean | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Scan / office | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 5/216; 24/24 |
| Scan / noisy | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Scan / fax | 220/240 (91.7%); 0/216; 7/24 | 222/240 (92.5%); 3/216; 8/24 |
| Scan / paged noisy | 475/480 (99.0%); 0/216; 21/24 | 478/480 (99.6%); 0/216; 22/24 |

```sh
OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  python -m benchmarks.hard --split family2-heldout --with-ner --out benchmarks/hard/family2
```

**Family 2 limits:** The same author wrote Family 2 and the rules. Family 2 was written after the owner's miss classes were known, and the rules that now reach 100% on several of its variants were written next. It is not independent: it is a regression check for those classes. 100% on Family 2 does not mean 100% out of distribution.

Rules+NER touches 3 to 5 keep phrases on six variants where rules alone touch none.

### Independent set

225 annotated snippets from the `data/templates.txt` file of [aphp/eds-pseudo](https://github.com/aphp/eds-pseudo) (BSD-3-Clause, vendored unchanged with commit and checksum), 1925 annotated identifiers. Its authors wrote the text and the annotations and describe the text as entirely fictitious. Nothing was tuned on it. Systems receive the snippet text directly, without PDF rendering. No model weights from that project are downloaded or used.

| System | Recall | Fully redacted snippets | Char precision |
| --- | --- | --- | ---: |
| MedAnonymize rules | 1187/1925 (61.7%) | 76/225 | 91.2% |
| MedAnonymize rules+NER | 1651/1925 (85.8%) | 128/225 | 80.7% |
| Presidio repo config | 1275/1925 (66.2%) | 57/225 | 65.9% |
| Presidio + French recognizers | 1514/1925 (78.6%) | 93/225 | 66.9% |
| spaCy fr_core_news_lg | 852/1925 (44.3%) | 16/225 | 54.0% |
| Philter stock | 1339/1925 (69.6%) | 57/225 | 50.1% |
| GLiNER alone | 1588/1925 (82.5%) | 120/225 | 79.7% |

Rules alone miss about half of the names here (NOM 53.3%, PRENOM 48.7%): many snippets are short fragments where a name has no title, signature or cue. Social security numbers in these templates are mostly placeholders that fail the key check (SECU 28.6%). The [report](benchmarks/independent/results.md) gives recall per label.

### Existing set

| System | Held-out recall, text / scan | Main recall, text / scan | Clinical terms touched and aligned structured leaks | Held-out s/doc, text / scan |
| --- | ---: | ---: | --- | ---: |
| Rules | 99.6% / 95.9% | 99.4% / 96.9% | 0/324 terms and 0 leaks per variant | 0.282 / 2.010 |
| Rules+NER | 99.6% / 96.5% | 99.4% / 97.0% | 0/324 terms and 0 leaks per variant | 2.961 / 4.810 |

See the [existing-set report](benchmarks/results.md) for all systems and timings.

| External model | Micro precision | Micro recall | Micro F1 | Redact | Redact Full |
| --- | ---: | ---: | ---: | ---: | ---: |
| [eds-pseudo](https://huggingface.co/AP-HP/eds-pseudo-public) (model card, not run here) | 97.0% | 97.8% | 97.4% | 98.8% | 63.1% |

These model-card scores come from a different test set. They are not comparable to the measurements above.

### Owner check outside the generators

On three unaccented ASCII letters written by hand by the owner in a different layout, rules mode found 39/39 identifiers and over-masked 0/11 keep phrases. This was run by the owner before version 3.1.0; the letters are not in the repository, so the figure cannot be regenerated from it.

## Limits and failure cases

- The output is pseudonymised text, not an anonymised PDF. Review it before sharing. Metadata, images and handwriting in the source file are not redacted; keep the source protected.
- Fully redacted documents are the minority on every hard-set scan variant: 0/24 on fax and on noisy scans, with or without NER. One missed identifier is enough to fail a document.
- Fax scans: 69.4% recall with rules, 72.8% with NER. 259 of 1584 identifiers are not readable in the OCR output at all.
- Version 3.1.0 changed scan preparation. It was selected on dev splits, frozen, then run once on held-out. Held-out moved up on fax (63.1% to 69.4%), paged text (90.4% to 98.0%) and paged noisy scans (87.0% to 94.3%), and down on noisy letter scans (90.2% to 89.3%), on the existing-set scans (97.2% to 95.9%) and on Family 2 fax (93.3% to 91.7%). The earlier values are in the [changelog](CHANGELOG.md).
- Names without a title, signature or other cue are missed by rules alone, as the independent set shows. Use `--mode rules+ner` when free-text names matter, and expect it to touch a few more clinical phrases.
- Two-column text letters reach 91.5% (rules) on the hard set, below single-column letters.
- OCR uses Tesseract. A RapidOCR pilot with a Latin recognizer was slower and caught fewer identifiers on the dev scan profiles, so it is not included.
- Presidio and spaCy match the rules for some types, notably commune names. The benchmark does not show strictly higher recall for every identifier type.
- The optional gated model was not benchmarked because its weights were not downloaded.
- These fictitious results do not predict performance on your documents. Measure on a reviewed sample of your own before relying on any mode.

## Reproduce

```sh
make bench-setup
SKIP_BENCH=1 bash showcase/make_showcase.sh --video
```

Install French Tesseract for the benchmark commands and FFmpeg plus Playwright Chromium for the recordings. Install the [CPU NER extra and local weights](docs/NER.md) for the seven-system runs. `SKIP_BENCH=1` reuses the saved measurements; without it the benchmarks run again first. Use `make test` and `make lint` for local checks. CI runs the test suite with network access removed.

## Licence

[MIT license](LICENSE) for this repository. PyMuPDF and PyMuPDF4LLM are separate AGPL/commercial dependencies; review their licenses before redistribution. The independent set templates keep their [BSD-3-Clause licence](benchmarks/independent/LICENSE.eds-pseudo). Fonts in `showcase/fonts` are IBM Plex under the SIL Open Font License.
