# MedAnonymize

MedAnonymize extracts the clinical body of French medical report PDFs, scans included, and pseudonymises the identifying data on a local workstation, for developers and data teams who cannot send the documents anywhere.

![Review UI on a fictitious scanned letter: identifiers replaced by tags, one span corrected by hand](showcase/hero.gif)

Scanned pages are straightened, read as Tesseract word boxes and rebuilt into columns, table rows and letterhead blocks before any detection runs. Rules for French identifier formats and names in context decide first; a CamemBERT token classifier trained on this machine from synthetic text adds the names, dates and places that have no cue. Clinical guards then refuse whatever only looks like an identifier: a disease named after a person, a dose, a score, an age.

Identifier recall on text nobody here wrote: the held-out part of the annotated templates published by the eds-pseudo authors (95 snippets, 890 identifiers), scored once after everything was frozen on the dev part.

| System | Recall | Char precision | Fully redacted snippets |
| --- | --- | ---: | ---: |
| **MedAnonymize rules+tagger** | **877/890 (98.5%)** | 87.4% | **85/95** |
| MedAnonymize rules+NER | 835/890 (93.8%) | 81.0% | 69/95 |
| GLiNER alone | 774/890 (87.0%) | 79.5% | 54/95 |
| MedAnonymize rules | 768/890 (86.3%) | **92.8%** | 56/95 |
| Presidio + French recognizers | 744/890 (83.6%) | 66.0% | 46/95 |
| Presidio repo config | 627/890 (70.4%) | 64.7% | 29/95 |
| Philter stock | 612/890 (68.8%) | 46.7% | 24/95 |
| spaCy fr_core_news_lg | 394/890 (44.3%) | 51.1% | 8/95 |

Regenerate: `python -m benchmarks.independent --all-systems --split heldout`. The tagger is trained on synthetic text built from the dev part of the same template file, so held-out snippets share authors and style with its training data: this measures new templates, not a new hospital. Rules alone are 0.7 point below GLiNER alone.

Sets written by the author of the rules (held-out seeds; they measure generalisation across seeds, not across writers). Hard-set cells give recall; keep phrases touched / 492; fully redacted documents / 24.

| System | Hard set, text letters | Hard set, noisy scans | Hard set, fax scans | Existing set, text / scan |
| --- | --- | --- | --- | ---: |
| MedAnonymize rules+tagger | 99.2%; 0/492; 12/24 | 95.2%; 0/492; 4/24 | 80.6%; 2/492; 0/24 | 99.6% / 97.1% |
| MedAnonymize rules+NER | 99.1%; 0/492; 11/24 | 92.4%; 0/492; 1/24 | 75.1%; 0/492; 0/24 | 99.6% / 96.8% |
| MedAnonymize rules | 97.9%; 0/492; 7/24 | 90.3%; 0/492; 0/24 | 72.7%; 0/492; 0/24 | 99.6% / 96.3% |
| Presidio + French recognizers | 84.7% | 81.1% | 62.5% | 91.4% / 88.0% |
| GLiNER alone | 61.6% | 58.1% | 48.9% | 84.9% / 83.0% |

| Columns | Command |
| --- | --- |
| Hard set (seed 7919) | `OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m benchmarks.hard --all-systems --jobs 5` |
| Existing set | `OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m scripts.comparison --all-systems --jobs 3` |

The tagger weights are not distributed: `python -m training.train` rebuilds them in about 45 minutes on 8 CPU threads ([training/README.md](training/README.md)). Without them the default mode falls back to rules. Details and limits are in [Benchmarks](#benchmarks).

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

For CPU named entity recognition with public GLiNER weights instead, see the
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

### Local tagger

```sh
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install '.[tagger]'
python -m training.train --names DIR_WITH_INSEE_FILES --out ~/.local/share/medanonymize/models/medanonymize-tagger
```

[training/README.md](training/README.md) lists the two INSEE files to download, the sources and their licences. Once the weights are in place, the default `auto` mode uses `rules+tagger`; `--mode rules+tagger` requires it and `--mode rules` ignores it. `MEDANONYMIZE_TAGGER` points to another directory. Nothing is downloaded at run time.

### Optional gated model

Accept the access conditions on [AP-HP/eds-pseudo-public](https://huggingface.co/AP-HP/eds-pseudo-public).
Install the CPU build of Torch, then the model extra:

```sh
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install '.[model]'
medanonymize download-model
```

Authenticate with `hf auth login` or set `HF_TOKEN` in the shell before the
download. The CLI and local server default to `auto`: they use the local tagger
when its weights are installed, else this model when edsnlp and its weights are
available, otherwise they warn and continue with rules. Use `--mode model` to require the model, or `--mode rules` to run only
rules. Weights are not distributed in the package, container or Windows installer.

## Benchmarks

All documents are fictitious. Every figure below is copied from a results file in the repository: [independent set](benchmarks/independent/results.md), [hard set](benchmarks/hard/results.md), [Family 2](benchmarks/hard/family2/results.md), [existing set](benchmarks/results.md), [timing](benchmarks/timing.md). Runs used an Intel Xeon (8 logical CPUs), 31.3 GiB RAM, no GPU, Python 3.11.18, Tesseract 4.1.1.

### Independent set, held-out part

The `data/templates.txt` file of [aphp/eds-pseudo](https://github.com/aphp/eds-pseudo) (BSD-3-Clause, vendored unchanged with commit and checksum) holds 225 annotated snippets. Its authors wrote the text and the annotations and describe the text as entirely fictitious. Each snippet is one template. They are split by a fixed seed into a dev part (130 snippets, 1035 identifiers) and a held-out part (95 snippets, 890 identifiers); snippets that share most of their wording once identifiers are removed always go to the same part. The identifiers and the SHA-256 of both parts are in [`split.json`](benchmarks/independent/split.json) and checked at load time.

Rules, guards, thresholds and tagger training data were worked on with the dev part only. The held-out part was scored once, after the code was frozen in a commit. Systems receive the snippet text directly, without PDF rendering. The set has no keep phrases, so over-masking is reported as character precision. No model weights from that project are involved.

| System | Recall | Fully redacted snippets | Char precision | ms/snippet |
| --- | --- | --- | --- | ---: |
| MedAnonymize rules | 768/890 (86.3%) | 56/95 | 92.8% | 3.1 |
| MedAnonymize rules+NER | 835/890 (93.8%) | 69/95 | 81.0% | 1596.8 |
| MedAnonymize rules+tagger | 877/890 (98.5%) | 85/95 | 87.4% | 63.6 |
| Presidio repo config | 627/890 (70.4%) | 29/95 | 64.7% | 13.6 |
| Presidio + French recognizers | 744/890 (83.6%) | 46/95 | 66.0% | 8.3 |
| spaCy fr_core_news_lg | 394/890 (44.3%) | 8/95 | 51.1% | 7.7 |
| Philter stock | 612/890 (68.8%) | 24/95 | 46.7% | 143.1 |
| GLiNER alone | 774/890 (87.0%) | 54/95 | 79.5% | 219.6 |

Recall of rules+tagger by label: NOM 100.0%, PRENOM 98.9%, DATE 98.2%, TEL 97.2%, VILLE 100.0%, HOPITAL 90.9%, DATE_NAISSANCE 96.8%, SECU 100.0%, IPP 94.7%, NDA 100.0%. Rules alone: NOM 91.8%, PRENOM 86.0%, DATE 80.6%, VILLE 59.1%, SECU 81.8%, IPP 94.7%, NDA 92.3%, DATE_NAISSANCE 96.8%. The [report](benchmarks/independent/results.md) has every label and system.

**Limits of this result:** the tagger was trained on the dev templates with substituted names, dates and numbers, plus letters from the two generators of this repository. Held-out templates come from the same authors and the same file, so the 98.5% measures unseen templates of a known style. It says nothing about real hospital documents. On the dev part the same mode reaches 98.6%, which is not evidence since those templates were used for training.

Before this round, on all 225 snippets and with nothing tuned on them, rules reached 1187/1925 (61.7%), below four of the reference tools, and rules+NER 1651/1925 (85.8%). That frozen baseline is kept in [`baseline/results.md`](benchmarks/independent/baseline/results.md).

### CPU time per page

12 fictitious one-page letters, 8 torch threads, no GPU, model loading not counted. `python -m benchmarks.timing` regenerates the table.

| Input | Mode | Detection (ms/page) | Slowest page (ms) | Extraction (ms/page) | Total (ms/page) |
| --- | --- | ---: | ---: | ---: | ---: |
| text | rules | 10.8 | 11.9 | 317.8 | 328.6 |
| text | rules+ner | 1566.9 | 1713.0 | 317.8 | 1884.7 |
| text | rules+tagger | 615.7 | 698.8 | 317.8 | 933.5 |
| scan | rules | 14.9 | 21.4 | 2495.0 | 2509.9 |
| scan | rules+ner | 1676.7 | 1974.0 | 2495.0 | 4171.7 |
| scan | rules+tagger | 603.3 | 689.8 | 2495.0 | 3098.3 |

### Held-out hard set: Family 1 (written by the author of the rules)

Recall for all systems. The three MedAnonymize columns also give **keep phrases touched / 492** and **fully redacted documents / 24**. Time is extract + detect in seconds per document, rules / rules+tagger / rules+NER, with one thread per worker.

| Variant | Rules | Rules+tagger | Rules+NER | Presidio repo | Presidio-FR | spaCy | Philter | GLiNER alone | s/doc |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Text / letter | 97.9%; 0/492; 7/24 | 99.2%; 0/492; 12/24 | 99.1%; 0/492; 11/24 | 49.9% | 84.7% | 33.5% | 50.5% | 61.6% | 0.503 / 2.860 / 6.643 |
| Text / two-column | 92.5%; 0/492; 0/24 | 97.2%; 0/492; 0/24 | 94.9%; 0/492; 0/24 | 49.7% | 81.7% | 35.7% | 48.2% | 60.1% | 0.490 / 2.783 / 6.922 |
| Text / paged | 98.6%; 0/492; 9/24 | 99.9%; 0/492; 23/24 | 99.8%; 0/492; 20/24 | 53.9% | 84.6% | 35.7% | 51.9% | 66.7% | 0.666 / 2.818 / 5.660 |
| Scan / clean | 96.0%; 0/492; 3/24 | 97.9%; 0/492; 6/24 | 97.2%; 0/492; 4/24 | 49.7% | 84.1% | 33.4% | 49.8% | 61.0% | 2.344 / 4.558 / 8.396 |
| Scan / office | 96.2%; 0/492; 3/24 | 97.7%; 0/492; 5/24 | 97.2%; 0/492; 3/24 | 49.7% | 84.3% | 33.4% | 49.8% | 60.5% | 2.603 / 4.834 / 8.393 |
| Scan / noisy | 90.3%; 0/492; 0/24 | 95.2%; 0/492; 4/24 | 92.4%; 0/492; 1/24 | 49.2% | 81.1% | 33.5% | 47.9% | 58.1% | 3.435 / 5.552 / 9.254 |
| Scan / fax | 72.7%; 0/492; 0/24 | 80.6%; 2/492; 0/24 | 75.1%; 0/492; 0/24 | 43.3% | 62.5% | 30.1% | 42.6% | 48.9% | 2.959 / 5.131 / 8.239 |
| Scan / paged noisy | 95.6%; 0/492; 1/24 | 97.8%; 0/492; 4/24 | 96.8%; 0/492; 2/24 | 54.0% | 83.1% | 34.6% | 51.2% | 63.0% | 4.809 / 6.878 / 9.258 |

The [hard-set report](benchmarks/hard/results.md) includes dev results and detect-only times. Presidio-FR is the [`presidio-fr-recognizers`](presidio-fr-recognizers/README.md) pack, first written within a 2-hour budget from French ID formats, not from `phi_rules.py`.

**Family 1 limits:** The hard-set generator was written after reading the rules, and its author tuned the rules on the dev split. Held-out uses different seeds from the same generator and template family: it measures generalisation across seeds, not across writers. The tagger was trained on letters from this generator with other seeds (8100 to 8103), so its Family 1 numbers are in-distribution. Treat these numbers as an optimistic upper bound for field performance, not a guarantee. Even at 99.2% recall, only 12/24 held-out text letters were fully redacted with rules+tagger. Fax is weak: no mode fully redacted any of the 24 fax scans, and rules+tagger touched 2/492 keep phrases there (0/492 on the dev fax scans).

### Held-out hard set: Family 2 (written by the author of the rules)

Each cell gives **identifier recall; keep phrases touched / 216; fully redacted documents / 24** on 24 fictitious ASCII memos.

| Variant | Rules | Rules+tagger | Rules+NER |
| --- | ---: | ---: | ---: |
| Text / letter | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Text / two-column | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Text / paged | 480/480 (100.0%); 0/216; 24/24 | 480/480 (100.0%); 0/216; 24/24 | 480/480 (100.0%); 0/216; 24/24 |
| Scan / clean | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Scan / office | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 5/216; 24/24 |
| Scan / noisy | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 0/216; 24/24 | 240/240 (100.0%); 4/216; 24/24 |
| Scan / fax | 235/240 (97.9%); 0/216; 19/24 | 238/240 (99.2%); 1/216; 22/24 | 237/240 (98.8%); 3/216; 21/24 |
| Scan / paged noisy | 477/480 (99.4%); 0/216; 23/24 | 480/480 (100.0%); 0/216; 24/24 | 480/480 (100.0%); 0/216; 24/24 |

```sh
OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  python -m benchmarks.hard --split family2-heldout --with-ner --out benchmarks/hard/family2
```

**Family 2 limits:** The same author wrote Family 2 and the rules. Family 2 was written after the owner's miss classes were known, and the rules that now reach 100% on several of its variants were written next. It is not independent: it is a regression check for those classes. 100% on Family 2 does not mean 100% out of distribution. The tagger was trained on memos from this generator with another seed.

Rules+NER touches 3 to 5 keep phrases on six variants where rules alone touch none. Rules+tagger touches 1/216 on fax scans and none elsewhere.

### Existing set (written by the author of the rules)

| System | Held-out recall, text / scan | Main recall, text / scan | Clinical terms touched and aligned structured leaks | Held-out s/doc, text / scan |
| --- | ---: | ---: | --- | ---: |
| Rules | 99.6% / 96.3% | 99.4% / 97.3% | 0/324 terms and 0 leaks per variant | 0.242 / 1.888 |
| Rules+tagger | 99.6% / 97.1% | 99.4% / 97.8% | 0/324 terms and 0 leaks per variant | 0.974 / 2.838 |
| Rules+NER | 99.6% / 96.8% | 99.4% / 97.4% | 0/324 terms and 0 leaks per variant | 3.006 / 4.699 |

See the [existing-set report](benchmarks/results.md) for all systems and timings.

| External model | Micro precision | Micro recall | Micro F1 | Redact | Redact Full |
| --- | ---: | ---: | ---: | ---: | ---: |
| [eds-pseudo](https://huggingface.co/AP-HP/eds-pseudo-public) (model card, not run here) | 97.0% | 97.8% | 97.4% | 98.8% | 63.1% |

These model-card scores come from a different test set. They are not comparable to the measurements above.

### Owner check outside the generators

On three unaccented ASCII letters written by hand by the owner in a different layout, rules mode found 39/39 identifiers and over-masked 0/11 keep phrases. This was run by the owner before version 3.1.0; the letters are not in the repository, so the figure cannot be regenerated from it.

## Limits and failure cases

- The output is pseudonymised text, not an anonymised PDF. Review it before sharing. Metadata, images and handwriting in the source file are not redacted; keep the source protected.
- Fully redacted documents are the minority on every hard-set scan variant: 0/24 on fax in every mode, at most 6/24 on other letter scans. One missed identifier is enough to fail a document.
- Fax scans: 72.7% recall with rules, 80.6% with the tagger, 75.1% with NER. 259 of 1584 identifiers are not readable in the OCR output at all. On these scans the tagger touched 2/492 keep phrases on Family 1 and 1/216 on Family 2; rules alone touched none.
- Version 3.1.0 changed scan preparation and three held-out scan results went down. Version 3.2.0 did not change scan preparation: deskew restricted to fax pages and OCR on a grey raster both lost identifiers on the dev scans and were dropped. The rule changes moved rules mode to 90.3% on noisy letter scans (90.2% before 3.1.0, 89.3% in 3.1.0) and 97.9% on Family 2 fax (93.3%, 91.7%). Existing-set held-out scans are at 96.3%, still below the 97.2% measured before 3.1.0 (95.9% in 3.1.0); with the tagger they reach 97.1%.
- Names without a title, signature or other cue are where rules alone lose most on the independent set (PRENOM 86.0%, VILLE 59.1%). The tagger covers them; without its weights, `--mode rules+ner` is the alternative and touches a few more clinical phrases.
- Two-column text letters reach 92.5% (rules) and 97.2% (rules+tagger) on the hard set, below single-column letters.
- OCR uses Tesseract. A RapidOCR pilot with a Latin recognizer was slower and caught fewer identifiers on the dev scan profiles, so it is not included.
- Presidio and spaCy match the rules for some types, notably commune names. The benchmark does not show strictly higher recall for every identifier type.
- The tagger weights (about 420 MB) are not distributed. They are rebuilt locally in about 45 minutes; a different machine or library version can give slightly different weights and scores.
- The optional gated model was not benchmarked because its weights were not downloaded.
- These fictitious results do not predict performance on your documents. Measure on a reviewed sample of your own before relying on any mode.

## Reproduce

```sh
make bench-setup
SKIP_BENCH=1 bash showcase/make_showcase.sh --video
```

Install French Tesseract for the benchmark commands and FFmpeg plus Playwright Chromium for the recordings. Install the [CPU NER extra and local weights](docs/NER.md) and train the [local tagger](training/README.md) for the eight-system runs. `SKIP_BENCH=1` reuses the saved measurements; without it the benchmarks run again first. Use `make test` and `make lint` for local checks. CI runs the test suite with network access removed.

## Licence

[MIT license](LICENSE) for this repository. PyMuPDF and PyMuPDF4LLM are separate AGPL/commercial dependencies; review their licenses before redistribution. The independent set templates keep their [BSD-3-Clause licence](benchmarks/independent/LICENSE.eds-pseudo). Fonts in `showcase/fonts` are IBM Plex under the SIL Open Font License.
