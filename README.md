# MedAnonymize

Before you share a French medical report, the patient's identity has to come out of it. MedAnonymize reads the PDF (scans included), replaces the identifiers it finds with tags such as `<NOM_1>`, and hands you the text to review. It runs on your machine and makes no network call while it processes documents.

On 890 identifiers from fictitious text written by other authors, the built-in rules masked 86.3%, and 98.5% with a local model that you have to train yourself ([how this was measured](#evaluation-on-independent-ap-hp-templates)). This is pseudonymisation, not anonymisation: a person must read every output before it leaves the machine.

![Review UI on a fictitious scanned letter: identifiers replaced by tags, one span corrected by hand](showcase/demo.gif)

## Quickstart

Requires Python 3.11 or newer. Tesseract is only needed for scanned PDFs (`tesseract-ocr` and `tesseract-ocr-fra`); the sample below has a text layer.

```sh
git clone https://github.com/Wassbdr/medanonymize.git
cd medanonymize
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install .
python scripts/benchmark.py --make-sample sample.pdf
medanonymize sample.pdf -o review.txt --mode rules --full --date-mode tag
cat review.txt
```

`review.txt` contains the pseudonymised letter. It starts like this:

```text
<HOPITAL> de cardiologie Patient : <NOM_1> Né(e) le : <DATE_NAISSANCE> IPP : <IPP>    NDA : <NDA> Date de consultation : <DATE>
```

This runs `rules` mode (86.3% in the table below, not 98.5%). PyMuPDF may print `Warning: RapidOCR is missing`; the sample is processed anyway.

To review in the browser, run `medanonymize serve` and open [127.0.0.1:8050](http://127.0.0.1:8050).

## Evaluation on independent AP-HP templates

Identifier recall on text written outside this project: the held-out split of the fictitious annotated templates published by the [`aphp/eds-pseudo`](https://github.com/aphp/eds-pseudo) authors (95 snippets, 890 identifiers, BSD-3-Clause, verified by SHA-256 in [`split.json`](benchmarks/independent/split.json)), scored once on CPU (Intel Xeon 8 vCPU, no GPU) after rules, guards and synthetic training were frozen on the dev split:

| System | Recall | Char precision | Fully redacted snippets | ms / snippet |
| --- | --- | ---: | ---: | ---: |
| **MedAnonymize `rules+tagger`** | **877/890 (98.5%)** | 87.4% | **85/95** | **63.6** |
| MedAnonymize `rules+ner` (GLiNER) | 835/890 (93.8%) | 81.0% | 69/95 | 1596.8 |
| GLiNER alone | 774/890 (87.0%) | 79.5% | 54/95 | 219.6 |
| MedAnonymize `rules` | 768/890 (86.3%) | **92.8%** | 56/95 | **3.1** |
| Presidio + French recognizers | 744/890 (83.6%) | 66.0% | 46/95 | 8.3 |
| Presidio, French base setup | 627/890 (70.4%) | 64.7% | 29/95 | 13.6 |
| Philter stock | 612/890 (68.8%) | 46.7% | 24/95 | 143.1 |
| spaCy `fr_core_news_lg` | 394/890 (44.3%) | 51.1% | 8/95 | 7.7 |

`pip install .` gives you `rules` (86.3%). The 98.5% row is `rules+tagger`, whose weights are not distributed: you train them yourself in about 45 minutes. Both Presidio setups were written by this project's author ([`scripts/comparison.py`](scripts/comparison.py)): French spaCy with date, phone, e-mail, IBAN and NIR recognizers, then the same with more French formats and commune matching.

Regenerate with `python -m benchmarks.independent --all-systems --split heldout` (full breakdown by label in [`benchmarks/independent/results.md`](benchmarks/independent/results.md); frozen pre-tuning baseline in [`benchmarks/independent/baseline/results.md`](benchmarks/independent/baseline/results.md)).

**Methodological scope:** the CamemBERT tagger (`almanach/camembert-base`, MIT) is fine-tuned locally from synthetic text built with INSEE open-licence name lists and the `dev` templates of `eds-pseudo`. Held-out snippets never appear in training, though they share authors and template style with `dev`: the 98.5% figure measures unseen templates of that style, not clinical notes from a new hospital. On scanned PDFs and degraded faxes from our synthetic stress suite ([`benchmarks/hard/results.md`](benchmarks/hard/results.md)), `rules+tagger` reaches **95.2%** recall on noisy scans (`rules`: 90.3%, `rules+ner`: 92.4%) and **80.6%** on bilevel fax scans (`rules`: 72.7%), with `0/324` clinical keep-phrases over-masked on the standard PDF suite ([`benchmarks/results.md`](benchmarks/results.md), [timing](benchmarks/timing.md)).

## Detection modes

MedAnonymize runs offline in four selectable modes (`--mode`, defaulting to `auto`):

1. **`rules`** (`pip install .`): deterministic French format rules (NIR with modulo-97 key check, IPP, NDA, RPPS, phone, email, IBAN, postal addresses, dates, titles, signatures, INSEE first-name and commune gazetteers) filtered by clinical context guards. Runs in ~3 ms per snippet.
2. **`rules+tagger`** (`pip install '.[tagger]'`): adds the local CamemBERT token classifier (faster on CPU than `rules+ner`: 63.6 against 1596.8 ms on short snippets, 615.7 against 1566.9 ms of detection on a [full text page](benchmarks/timing.md)) to catch un-cued names, places and dates, then filters predictions through the same clinical guards. Weights (~420 MB) are not distributed; rebuild them locally in ~45 min on 8 CPU threads with zero real patient data via `python -m training.train` ([`training/README.md`](training/README.md)).
3. **`rules+ner`** (`pip install '.[ner]'` + `medanonymize download-ner`): combines the rule layer with public zero-shot GLiNER weights ([`docs/NER.md`](docs/NER.md)).
4. **`model`** (`pip install '.[model]'` + `medanonymize download-model`): uses the gated [`AP-HP/eds-pseudo-public`](https://huggingface.co/AP-HP/eds-pseudo-public) model, trained and published by AP-HP (not by this project), once access is granted on HuggingFace. It is not part of the table above.

## Pipeline, CLI, UI and API

![Pipeline: PDF, scan OCR, layout, clinical body, rules and guards, replacement, review](showcase/pipeline.png)

1. **PDF & Scan OCR.** Native text layers are extracted directly. Image-only pages are deskewed, upscaled (with light blur on bilevel faxes) and read by Tesseract (`OMP_THREAD_LIMIT=1` per worker) into positioned word boxes.
2. **Layout & clinical body.** Word boxes are reconstructed into columns, rows and tables; repeated page banners are kept once, and administrative headers/footers are separated unless `--full` is passed ([`docs/architecture.md`](docs/architecture.md)).
3. **Guards & replacement.** Clinical guards protect medical eponyms (*maladie de Crohn*, *chorée de Huntington*), scores, vitals and dosages. Identifiers become consistent per-batch tags (`<NOM_1>`, `<IPP>`); dates are masked by default (`--date-mode tag`) or shifted by a per-patient HMAC offset (`--date-mode shift`, local `0600` key).

```sh
# Parallel folder batch (writes 0600 files, neutral doc_0001.txt names, and a metrics-only report)
medanonymize input/ -o review/ --full --recursive --jobs 4 --report review/report.json

# Local HTTP API (from a second terminal while `medanonymize serve` is running)
curl -F file=@sample.pdf http://127.0.0.1:8050/api/anonymize
```

```python
from medanonymize.pipeline import process_pdf_detailed

result = process_pdf_detailed("sample.pdf", require_model=False)
print(result["anonymized"])
```

See the [English tutorial & Docker guide](docs/tutorial.md), the [French user guide](docs/utilisation.md), the [demo video](showcase/videos/demo.mp4) and the [explainer video](showcase/videos/explainer.mp4). No Windows installer or release is published yet. [`release.yml`](.github/workflows/release.yml) and [`installer.iss`](installer.iss) can build one; read [License](#license) first.

## Privacy, GDPR and known limits

> **Pseudonymisation is not anonymisation.** Under GDPR and Article 29 Working Party Opinion 05/2014 (as well as CNIL reference methodology MR-004), pseudonymised clinical text remains personal health data. Always inspect outputs in the review UI before sharing, protect the local `index.csv` mapping and HMAC key (`~/.config/medanonymize/key`), and read [`docs/PRIVACY.md`](docs/PRIVACY.md).

- Source PDF metadata, embedded bitmaps, stamps and handwritten annotations are not redacted; distribute only reviewed text exports.
- Degraded bilevel fax scans still lose identifiers when OCR drops characters (0/24 faxes are 100% redacted automatically without human review).
- In `rules` mode alone, bare names or cities without structural cues can slip through; prefer `rules+tagger` or `rules+ner` before manual review.

## License

The code of this repository is under the [MIT License](LICENSE). That license does not cover the dependencies: PyMuPDF and PyMuPDF4LLM, which the tool uses to read PDFs, are under AGPL-3.0 or a commercial license from Artifex. If you distribute a binary or a Docker image, or run a service built on this tool, you need to meet the AGPL-3.0 terms for the combined work (including offering its source) or hold that commercial license. Independent evaluation templates retain their [BSD-3-Clause license](benchmarks/independent/LICENSE.eds-pseudo).
