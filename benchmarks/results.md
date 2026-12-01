# French clinical PDF benchmark

12 fictitious reports per seed (2026, 2027, 2028), per layout and modality; Intel(R) Xeon(R) Processor (8 physical / 8 logical CPUs), 31.3 GiB RAM, no GPU; Python 3.11.18; Tesseract tesseract 4.1.1; 3 workers, OMP thread limit 1. Versions: pymupdf 2.2, pymupdf4llm 2.2, pillow 13.0.0, numpy 2.4.6, presidio-analyzer 2.2.365, spacy 3.8.18, fr-core-news-lg 3.8.0, philter-ucsf 1.0.3, gliner 0.2.30, torch 2.15.0+cpu, transformers 4.57.6.

Main scans: 180 dpi, JPEG quality 55 and 0.35° skew. Held-out scans: 160 dpi, JPEG quality 42 and -0.65° skew. Tesseract uses French data.

All recognizers receive the same full extracted Markdown, including headers and signatures. Recall requires every alphanumeric character of an annotation to be masked, regardless of its predicted label. Unaligned annotations count as misses, not as leaks or successes. A structured leak is an aligned occurrence not fully masked. Clinical terms count as over-masked when any alphanumeric character is masked. Precision measures alphanumeric character overlap. Timing excludes initialization and PDF generation.

Presidio: French spaCy pipeline, phone region FR, French context and NIR pattern (score threshold 0.35). spaCy: all NER spans. Philter: stock English delta filters, with inline regex flags moved to the start for Python 3.11.

Total run wall time: 567.8 s. Per-document timings are elapsed under concurrent benchmark load.

After `make bench-setup`, CPU NER installation and `medanonymize download-ner`, rerun with:

```sh
OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m scripts.comparison --all-systems --jobs 3
```

| External model | Dataset | Micro precision | Micro recall | Micro F1 | Redact | Redact Full |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [eds-pseudo (model card, not run here)](https://huggingface.co/AP-HP/eds-pseudo-public) | AP-HP Pseudo Test Token Scores | 97.0% | 97.8% | 97.4% | 98.8% | 63.1% |

Quoted in the audit; unauthenticated model-card source returned HTTP 401. These are not comparable benchmark measurements.

Presidio + French recognizers replaces the unvalidated NIR pattern with a key check and adds contextual French formats and commune matching. GLiNER alone uses `urchade/gliner_multi_pii-v1` with the full PII prompt set, threshold 0.5 and overlapping chunks, without the production guards. See the hard-set report for the prompt list and chunk diagnostic.

## heldout / text

| Tool | Recall | Unaligned | Char precision | Structured leaks | Clinical terms masked | Fully redacted | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MedAnonymize rules | 1067/1071 (99.6%) | 4 | 90.9% | 0 | 0/324 | 32/36 | 0.009 | 0.242 |
| MedAnonymize rules+NER | 1067/1071 (99.6%) | 4 | 89.6% | 0 | 0/324 | 32/36 | 2.774 | 3.006 |
| MedAnonymize rules+tagger | 1067/1071 (99.6%) | 4 | 90.9% | 0 | 0/324 | 32/36 | 0.741 | 0.974 |
| Presidio repo config | 635/1071 (59.3%) | 4 | 64.1% | 153 | 120/324 | 0/36 | 0.039 | 0.272 |
| Presidio + French recognizers | 979/1071 (91.4%) | 4 | 70.4% | 7 | 120/324 | 0/36 | 0.030 | 0.263 |
| spaCy fr_core_news_lg | 466/1071 (43.5%) | 4 | 57.9% | 225 | 120/324 | 0/36 | 0.025 | 0.257 |
| Philter stock | 616/1071 (57.5%) | 4 | 47.7% | 99 | 272/324 | 0/36 | 0.293 | 0.526 |
| GLiNER alone | 909/1071 (84.9%) | 4 | 90.6% | 90 | 13/324 | 0/36 | 3.022 | 3.254 |

Clinical terms unaligned: 3/324.

| Identifier | Gold | Unaligned | MedAnonymize rules | MedAnonymize rules+NER | MedAnonymize rules+tagger | Presidio repo config | Presidio + French recognizers | spaCy fr_core_news_lg | Philter stock | GLiNER alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADRESSE | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 0.0% | 80.6% |
| DATE | 144 | 2 | 98.6% | 98.6% | 98.6% | 35.4% | 73.6% | 0.0% | 35.4% | 98.6% |
| DATE_NAISSANCE | 72 | 0 | 100.0% | 100.0% | 100.0% | 63.9% | 100.0% | 0.0% | 63.9% | 100.0% |
| HOPITAL | 72 | 0 | 100.0% | 100.0% | 100.0% | 38.9% | 38.9% | 38.9% | 52.8% | 97.2% |
| IBAN | 10 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 10.0% | 0.0% | 100.0% |
| ID_PRO | 36 | 0 | 100.0% | 100.0% | 100.0% | 2.8% | 100.0% | 2.8% | 100.0% | 100.0% |
| IPP | 72 | 0 | 100.0% | 100.0% | 100.0% | 40.3% | 90.3% | 40.3% | 100.0% | 47.2% |
| MAIL | 72 | 0 | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 31.9% | 50.0% | 100.0% |
| NDA | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% |
| NOM | 324 | 2 | 99.4% | 99.4% | 99.4% | 85.2% | 99.1% | 85.2% | 62.0% | 83.0% |
| SECU | 17 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 0.0% | 5.9% |
| TEL | 36 | 0 | 100.0% | 100.0% | 100.0% | 91.7% | 100.0% | 0.0% | 0.0% | 100.0% |
| VILLE | 108 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 59.3% | 99.1% |
| ZIP | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 86.1% |

## heldout / scan

| Tool | Recall | Unaligned | Char precision | Structured leaks | Clinical terms masked | Fully redacted | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MedAnonymize rules | 1031/1071 (96.3%) | 31 | 89.2% | 0 | 0/324 | 3/36 | 0.010 | 1.888 |
| MedAnonymize rules+NER | 1037/1071 (96.8%) | 31 | 87.0% | 0 | 0/324 | 4/36 | 2.821 | 4.699 |
| MedAnonymize rules+tagger | 1040/1071 (97.1%) | 31 | 83.6% | 0 | 0/324 | 5/36 | 0.960 | 2.838 |
| Presidio repo config | 628/1071 (58.6%) | 31 | 50.9% | 148 | 116/324 | 0/36 | 0.039 | 1.917 |
| Presidio + French recognizers | 943/1071 (88.0%) | 31 | 59.0% | 12 | 116/324 | 0/36 | 0.031 | 1.910 |
| spaCy fr_core_news_lg | 453/1071 (42.3%) | 31 | 43.6% | 225 | 116/324 | 0/36 | 0.028 | 1.906 |
| Philter stock | 598/1071 (55.8%) | 31 | 39.7% | 99 | 272/324 | 0/36 | 0.276 | 2.154 |
| GLiNER alone | 889/1071 (83.0%) | 31 | 87.5% | 94 | 14/324 | 0/36 | 3.255 | 5.133 |

Clinical terms unaligned: 3/324.

| Identifier | Gold | Unaligned | MedAnonymize rules | MedAnonymize rules+NER | MedAnonymize rules+tagger | Presidio repo config | Presidio + French recognizers | spaCy fr_core_news_lg | Philter stock | GLiNER alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADRESSE | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 0.0% | 72.2% |
| DATE | 144 | 1 | 99.3% | 99.3% | 99.3% | 36.1% | 74.3% | 0.0% | 36.1% | 99.3% |
| DATE_NAISSANCE | 72 | 0 | 100.0% | 100.0% | 100.0% | 63.9% | 100.0% | 0.0% | 63.9% | 100.0% |
| HOPITAL | 72 | 0 | 98.6% | 100.0% | 100.0% | 40.3% | 40.3% | 40.3% | 52.8% | 97.2% |
| IBAN | 10 | 0 | 100.0% | 100.0% | 100.0% | 80.0% | 80.0% | 10.0% | 0.0% | 100.0% |
| ID_PRO | 36 | 0 | 100.0% | 100.0% | 100.0% | 2.8% | 91.7% | 2.8% | 100.0% | 100.0% |
| IPP | 72 | 0 | 100.0% | 100.0% | 100.0% | 48.6% | 90.3% | 48.6% | 100.0% | 43.1% |
| MAIL | 72 | 0 | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 22.2% | 50.0% | 100.0% |
| NDA | 36 | 0 | 100.0% | 100.0% | 100.0% | 2.8% | 100.0% | 2.8% | 100.0% | 0.0% |
| NOM | 324 | 30 | 88.6% | 89.8% | 90.7% | 80.9% | 88.9% | 80.9% | 56.2% | 80.2% |
| SECU | 17 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| TEL | 36 | 0 | 100.0% | 100.0% | 100.0% | 91.7% | 100.0% | 0.0% | 0.0% | 100.0% |
| VILLE | 108 | 0 | 99.1% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 59.3% | 99.1% |
| ZIP | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 72.2% |

## main / text

| Tool | Recall | Unaligned | Char precision | Structured leaks | Clinical terms masked | Fully redacted | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MedAnonymize rules | 1037/1043 (99.4%) | 6 | 92.5% | 0 | 0/324 | 30/36 | 0.009 | 0.252 |
| MedAnonymize rules+NER | 1037/1043 (99.4%) | 6 | 91.1% | 0 | 0/324 | 30/36 | 2.616 | 2.858 |
| MedAnonymize rules+tagger | 1037/1043 (99.4%) | 6 | 92.5% | 0 | 0/324 | 30/36 | 0.731 | 0.974 |
| Presidio repo config | 656/1043 (62.9%) | 6 | 64.8% | 110 | 138/324 | 0/36 | 0.037 | 0.280 |
| Presidio + French recognizers | 983/1043 (94.2%) | 6 | 69.7% | 0 | 138/324 | 3/36 | 0.031 | 0.274 |
| spaCy fr_core_news_lg | 439/1043 (42.1%) | 6 | 56.8% | 225 | 138/324 | 0/36 | 0.025 | 0.268 |
| Philter stock | 610/1043 (58.5%) | 6 | 47.4% | 107 | 269/324 | 0/36 | 0.281 | 0.523 |
| GLiNER alone | 866/1043 (83.0%) | 6 | 91.4% | 95 | 19/324 | 0/36 | 3.150 | 3.393 |

Clinical terms unaligned: 9/324.

| Identifier | Gold | Unaligned | MedAnonymize rules | MedAnonymize rules+NER | MedAnonymize rules+tagger | Presidio repo config | Presidio + French recognizers | spaCy fr_core_news_lg | Philter stock | GLiNER alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADRESSE | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 0.0% | 63.9% |
| DATE | 144 | 4 | 97.2% | 97.2% | 97.2% | 34.0% | 97.2% | 0.7% | 34.0% | 97.2% |
| DATE_NAISSANCE | 72 | 0 | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 0.0% | 75.0% | 100.0% |
| HOPITAL | 72 | 0 | 100.0% | 100.0% | 100.0% | 26.4% | 26.4% | 26.4% | 50.0% | 98.6% |
| IBAN | 13 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 0.0% | 100.0% |
| ID_PRO | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 97.2% |
| IPP | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% |
| MAIL | 36 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 72.2% | 100.0% | 100.0% |
| NDA | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 0.0% |
| NOM | 324 | 2 | 99.4% | 99.4% | 99.4% | 88.0% | 99.1% | 88.0% | 67.0% | 83.6% |
| SECU | 22 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| TEL | 72 | 0 | 100.0% | 100.0% | 100.0% | 97.2% | 100.0% | 0.0% | 0.0% | 100.0% |
| VILLE | 108 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 68.5% | 100.0% |
| ZIP | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 69.4% |

## main / scan

| Tool | Recall | Unaligned | Char precision | Structured leaks | Clinical terms masked | Fully redacted | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| MedAnonymize rules | 1015/1043 (97.3%) | 20 | 93.2% | 0 | 0/324 | 10/36 | 0.006 | 1.712 |
| MedAnonymize rules+NER | 1016/1043 (97.4%) | 20 | 90.9% | 0 | 0/324 | 11/36 | 2.457 | 4.163 |
| MedAnonymize rules+tagger | 1020/1043 (97.8%) | 20 | 89.5% | 0 | 0/324 | 14/36 | 0.775 | 2.480 |
| Presidio repo config | 645/1043 (61.8%) | 20 | 57.2% | 111 | 139/324 | 0/36 | 0.031 | 1.737 |
| Presidio + French recognizers | 954/1043 (91.5%) | 20 | 63.3% | 6 | 139/324 | 1/36 | 0.029 | 1.735 |
| spaCy fr_core_news_lg | 416/1043 (39.9%) | 20 | 47.4% | 236 | 139/324 | 0/36 | 0.024 | 1.730 |
| Philter stock | 600/1043 (57.5%) | 20 | 43.2% | 107 | 272/324 | 0/36 | 0.241 | 1.946 |
| GLiNER alone | 862/1043 (82.6%) | 20 | 90.1% | 93 | 18/324 | 0/36 | 2.870 | 4.576 |

Clinical terms unaligned: 5/324.

| Identifier | Gold | Unaligned | MedAnonymize rules | MedAnonymize rules+NER | MedAnonymize rules+tagger | Presidio repo config | Presidio + French recognizers | spaCy fr_core_news_lg | Philter stock | GLiNER alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ADRESSE | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 0.0% | 75.0% |
| DATE | 144 | 2 | 98.6% | 98.6% | 98.6% | 35.4% | 98.6% | 0.7% | 35.4% | 98.6% |
| DATE_NAISSANCE | 72 | 0 | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 0.0% | 75.0% | 100.0% |
| HOPITAL | 72 | 0 | 100.0% | 100.0% | 100.0% | 29.2% | 29.2% | 29.2% | 50.0% | 100.0% |
| IBAN | 13 | 0 | 100.0% | 100.0% | 100.0% | 84.6% | 84.6% | 0.0% | 0.0% | 100.0% |
| ID_PRO | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 91.7% | 0.0% | 100.0% | 100.0% |
| IPP | 36 | 0 | 100.0% | 100.0% | 100.0% | 5.6% | 100.0% | 5.6% | 100.0% | 0.0% |
| MAIL | 36 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 36.1% | 100.0% | 100.0% |
| NDA | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 2.8% |
| NOM | 324 | 18 | 92.0% | 92.3% | 93.5% | 83.6% | 90.7% | 83.6% | 63.3% | 79.0% |
| SECU | 22 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| TEL | 72 | 0 | 100.0% | 100.0% | 100.0% | 95.8% | 98.6% | 0.0% | 0.0% | 100.0% |
| VILLE | 108 | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 68.5% | 100.0% |
| ZIP | 36 | 0 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 0.0% | 100.0% | 75.0% |

## Iterations

### Baseline

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Existing rules, full extracted Markdown | Recall: main text / scan | 75.1% / 72.8% | baseline |
| Same rules, alternative layout | Recall: held-out text / scan | 72.6% / 69.5% | baseline |
| Existing rules | Aligned structured leaks: main / held-out (text + scan) | 72 / 146 | baseline |

### 1. Context and contact formats

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| INSEE lookup in location phrases; signature and header cues; date and contact formats | Recall: main text / scan | 92.4% / 90.0% | +17.4 / +17.3 pp |
| Same rules, alternative layout | Recall: held-out text / scan | 92.8% / 89.7% | +20.2 / +20.3 pp |
| Same rules; no extraction change | Aligned structured leaks: main / held-out (text + scan) | 0 / 1 | -72 / -145 |

### 2. Preserve administrative lines and handle OCR noise

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Keep RPPS lines and header markers; match OCR-altered IBANs and name particles | Recall: main text / scan | 99.5% / 95.6% | +7.1 / +5.5 pp |
| Same rules and extraction, alternative layout | Recall: held-out text / scan | 99.4% / 95.9% | +6.6 / +6.2 pp |
| No unmasked aligned identifiers | Aligned structured leaks: main / held-out (text + scan) | 0 / 0 | 0 / -1 |
| Preserve professional IDs for scoring and masking | Unaligned structured annotations: main / held-out (text + scan) | 2 / 0 | -72 / -72 |

### 3. Score IBANs with OCR-altered check digits

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Align changed check digits by the unchanged country code and account digits; no rule change | Recall: main scan | 95.8% | +0.2 pp |
| Score the two previously unaligned IBANs | Unaligned structured annotations: main / held-out (text + scan) | 0 / 0 | -2 / 0 |

### Hard set baseline

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| MedAnonymize rules; dev (7001) / held-out (7919) | text/letter recall; keep touched | 731/1584 (46.1%) / 735/1584 (46.4%); 224/492 / 222/492 | baseline |
| MedAnonymize rules; dev (7001) / held-out (7919) | scan/letter-office recall; keep touched | 669/1584 (42.2%) / 667/1584 (42.1%); 201/492 / 201/492 | baseline |
| MedAnonymize rules; dev (7001) / held-out (7919) | scan/letter-noisy recall; keep touched | 600/1584 (37.9%) / 611/1584 (38.6%); 167/492 / 175/492 | baseline |

### Round 3, item 2: Locality

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Disable ONNX Runtime telemetry and test offline processing (20 fictitious PDFs, rules only) | Non-loopback connect attempts: AF_INET / AF_INET6 | 3 / 0 before; 0 / 0 after | -3 / 0 |
| Same input, CLI and dependencies under strace | All connect attempts: AF_INET / AF_INET6 | 9 / 0 before; 0 / 0 after | -9 / 0 |

### Round 3, item 3: Safe defaults

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| 24 hard dev text/letter PDFs, named for fictitious patients; old CLI defaults returned code 4 without edsnlp, so the before count uses the old rules mode with its unchanged date and naming defaults | birth/full dates in clear in default output: 144 -> 0; names in output file names: 24 -> 0 | birth: 24 -> 0; full: 120 -> 0; output files: 24 -> 24 | -144 dates / -24 filenames |
| Rules detector, quick text/letter; held-out (7919) / dev (7001) | Recall; keep touched | 735/1584 / 731/1584; 222/492 / 224/492 | unchanged |

### Round 3, item 4: Regex bugs

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Tighten identifier rules and surname propagation; add vehicle, Unicode mail and bare URL detection | Hard held-out text/letter: recall; keep touched | 735/1584 -> 775/1584; 222/492 -> 0/492 | +40 identifiers / -222 keep touched |
| Same rules, office scans | Hard held-out scan/letter-office: recall; keep touched | 667/1584 -> 707/1584; 201/492 -> 0/492 | +40 identifiers / -201 keep touched |
| Tune on dev only | Hard dev text/letter: recall; keep touched | 731/1584 -> 769/1584; 224/492 -> 0/492 | +38 identifiers / -224 keep touched |
| Same rules, office scans | Hard dev scan/letter-office: recall; keep touched | 669/1584 -> 707/1584; 201/492 -> 0/492 | +38 identifiers / -201 keep touched |
| Hard dev text/letter | Recall: id_std / id_rare / mail / url | 25/72 -> 25/72; 66/192 -> 71/192; 39/48 -> 48/48; 0/24 -> 24/24 | 0 / +5 / +9 / +24 |
| Hard dev text/letter | Keep touched by category | age_normal 12/12 -> 0; commune_trap 18/24 -> 0; eponym 2/96 -> 0; rule_trap 168/168 -> 0; score_fraction 24/72 -> 0; drug, eponym_bare, relative_date and word_collision unchanged at 0 | -224 total; 21/492 keep annotations unaligned before and after |
| Existing benchmark, rules only | Recall: main text / scan; held-out text / scan; keep touched | 99.5% / 95.8%; 99.4% / 95.9%; 0/324 in each variant | unchanged |

### Round 3, item 5: Table and labelled identifiers

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Normalize adjacent pipe cells with source offsets; add guarded reference, extension and professional ID rules | Hard held-out text/letter: recall; keep touched | 775/1584 -> 1081/1584; 0/492 -> 0/492 | +306 identifiers / 0 keep touched |
| Same rules, office scans | Hard held-out scan/letter-office: recall; keep touched | 707/1584 -> 803/1584; 0/492 -> 0/492 | +96 identifiers / 0 keep touched |
| Tune on dev only | Hard dev text/letter: recall; keep touched | 769/1584 -> 1074/1584; 0/492 -> 0/492 | +305 identifiers / 0 keep touched |
| Same rules, office scans | Hard dev scan/letter-office: recall; keep touched | 707/1584 -> 808/1584; 0/492 -> 0/492 | +101 identifiers / 0 keep touched |
| Hard dev text/letter | Recall: id_rare / id_std / tel_short / all name annotations in table zones | 71/192 -> 192/192; 25/72 -> 72/72; 0/24 -> 24/24; 0/55 -> 52/55 | +121 / +47 / +24 / +52 |
| Existing benchmark, rules only | Recall: main text / scan; held-out text / scan; clinical terms touched; aligned structured leaks | 1038/1043 (99.5%) / 999/1043 (95.8%); 1065/1071 (99.4%) / 1027/1071 (95.9%); 0/324 and 0 aligned structured leaks in each variant | unchanged |

### Round 3, item 6: Partial dates and keyed shifts

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Detect prose dates, day ranges and guarded numeric partials | Hard held-out text/letter: recall; date_prose; keep touched | 1081/1584 -> 1185/1584; 64/168 -> 168/168; 0/492 -> 0/492 | +104 identifiers / 0 keep touched |
| Same rules, office scans | Hard held-out scan/letter-office: recall; date_prose; keep touched | 803/1584 -> 904/1584; 66/168 -> 167/168; 0/492 -> 0/492 | +101 identifiers / 0 keep touched |
| Tune on dev only | Hard dev text/letter: recall; date_prose; keep touched | 1074/1584 -> 1178/1584; 64/168 -> 168/168; 0/492 -> 0/492 | +104 identifiers / 0 keep touched |
| Same rules, office scans | Hard dev scan/letter-office: recall; date_prose; keep touched | 808/1584 -> 912/1584; 64/168 -> 168/168; 0/492 -> 0/492 | +104 identifiers / 0 keep touched |
| Hard text and office scan, both splits | Keep touched: score_fraction / relative_date | 0/72 -> 0/72; 0/48 -> 0/48 in every variant | unchanged |
| Keyed patient shifts on the same 24 hard dev text/letter extracts; case-insensitive date values checked with whitespace normalization | Gold values in clear in shift output: date_prose / date_full / date_birth | 144/168 -> 0/168; 0/120 -> 0/120; 0/24 -> 0/24 | -144 clear date values |
| Existing benchmark, rules only | Recall: main text / scan; held-out text / scan; clinical terms touched; aligned structured leaks | 1038/1043 (99.5%) / 999/1043 (95.8%); 1065/1071 (99.4%) / 1027/1071 (95.9%); 0/324 and 0 aligned structured leaks in each variant | unchanged |

### Round 3, item 7: Optional local NER

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Guarded local GLiNER with rules | Hard held-out text/letter: recall; keep touched | 1185/1584 (74.8%) -> 1437/1584 (90.7%); 0/492 -> 0/492 | +252 identifiers / 0 keep touched |
| Guarded local GLiNER with rules | Hard held-out text/twocol: recall; keep touched | 1100/1584 (69.4%) -> 1368/1584 (86.4%); 0/492 -> 0/492 | +268 identifiers / 0 keep touched |
| Guarded local GLiNER with rules | Hard held-out text/paged: recall; keep touched | 1285/1824 (70.4%) -> 1533/1824 (84.0%); 0/492 -> 0/492 | +248 identifiers / 0 keep touched |
| Guarded local GLiNER with rules | Hard held-out scan/letter-office: recall; keep touched | 904/1584 (57.1%) -> 1116/1584 (70.5%); 0/492 -> 0/492 | +212 identifiers / 0 keep touched |
| Guarded local GLiNER with rules | Hard held-out scan/letter-noisy: recall; keep touched | 854/1584 (53.9%) -> 1086/1584 (68.6%); 0/492 -> 0/492 | +232 identifiers / 0 keep touched |
| Guarded local GLiNER with rules | Hard dev text/letter: recall; keep touched | 1178/1584 (74.4%) -> 1421/1584 (89.7%); 0/492 -> 0/492 | +243 identifiers / 0 keep touched |
| Guarded local GLiNER with rules | Hard dev text/twocol: recall; keep touched | 1102/1584 (69.6%) -> 1364/1584 (86.1%); 0/492 -> 0/492 | +262 identifiers / 0 keep touched |
| Guarded local GLiNER with rules | Hard dev text/paged: recall; keep touched | 1280/1824 (70.2%) -> 1525/1824 (83.6%); 0/492 -> 0/492 | +245 identifiers / 0 keep touched |
| Guarded local GLiNER with rules | Hard dev scan/letter-office: recall; keep touched | 912/1584 (57.6%) -> 1111/1584 (70.1%); 0/492 -> 0/492 | +199 identifiers / 0 keep touched |
| Guarded local GLiNER with rules | Hard dev scan/letter-noisy: recall; keep touched | 848/1584 (53.5%) -> 1070/1584 (67.6%); 0/492 -> 1/492 | +222 identifiers / +1 commune trap touched |
| Existing benchmark, rules vs rules+NER | Recall: main text / scan; held-out text / scan; clinical terms touched; aligned structured leaks | 1038/1043 (99.5%) / 999/1043 (95.8%); 1065/1071 (99.4%) / 1027/1071 (95.9%); 0/324 and 0 aligned structured leaks in each variant | unchanged |

### 8. Cue-less names, cities and quasi-identifiers

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Rules | Hard held-out text/letter: recall; keep touched | 1185/1584 (74.8%) -> 1544/1584 (97.5%); 0/492 -> 0/492 | +359 identifiers / 0 keep touched |
| Rules+NER | Hard held-out text/letter: recall; keep touched | 1437/1584 (90.7%) -> 1568/1584 (99.0%); 0/492 -> 0/492 | +131 identifiers / 0 keep touched |
| Rules | Hard held-out scan/letter-office: recall; keep touched | 904/1584 (57.1%) -> 1205/1584 (76.1%); 0/492 -> 0/492 | +301 identifiers / 0 keep touched |
| Rules+NER | Hard held-out scan/letter-office: recall; keep touched | 1116/1584 (70.5%) -> 1255/1584 (79.2%); 0/492 -> 0/492 | +139 identifiers / 0 keep touched |
| Rules | Hard dev text/letter: recall; keep touched | 1178/1584 (74.4%) -> 1540/1584 (97.2%); 0/492 -> 0/492 | +362 identifiers / 0 keep touched |
| Rules+NER | Hard dev text/letter: recall; keep touched | 1421/1584 (89.7%) -> 1564/1584 (98.7%); 0/492 -> 0/492 | +143 identifiers / 0 keep touched |
| Rules | Hard dev scan/letter-office: recall; keep touched | 912/1584 (57.6%) -> 1224/1584 (77.3%); 0/492 -> 0/492 | +312 identifiers / 0 keep touched |
| Rules+NER | Hard dev scan/letter-office: recall; keep touched | 1111/1584 (70.1%) -> 1272/1584 (80.3%); 0/492 -> 0/492 | +161 identifiers / 0 keep touched |
| Rules and rules+NER | Unaligned hard keep phrases: held-out text / office scan; dev text / office scan | 15 / 33; 21 / 38 | unchanged |
| Existing benchmark, both modes | Recall: main text / scan; held-out text / scan; clinical terms touched; aligned structured leaks | 1038/1043 (99.5%) / 999/1043 (95.8%); 1065/1071 (99.4%) / 1029/1071 (96.1%); 0/324 and 0 aligned structured leaks in each variant | +2 names on held-out scan; other counts unchanged |
| Common-word communes | Tours, Nice, Sens, Vienne, Orange, Gap, Die, Dole | 0/492 matching annotated keep phrases per hard split; 0/324 matching clinical terms per existing split; 8/8 detected with a residence cue and 0/8 touched in unrelated contexts | no measured collisions; benchmarks contain no exact keep examples of these eight spellings |
| Rules, hard dev text/letter | Leave-one-family-out ablation: extra identifiers / extra keep touched | Name contexts 69/0; title initials 3/0; city contexts 80/0; older ages 12/0; former professions 25/0; partial addresses 38/0; care-site cues 16/0; long facilities 34/0; case-insensitive propagation 44/0; obfuscated mail 7/0 | none rejected; ablation deltas are not additive |

### 9. Scan layout and OCR guards

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Layout | Engine selection | French Tesseract word boxes at 300 dpi; use the earlier Markdown OCR when a 1-bit image covers at least 90% of the page and is at most 120 dpi on either axis | dev fax: 869 direct -> 999 with fallback; earlier path 994/1584 |
| Rules, hard held-out scan/letter-office | Recall: earlier path -> layout -> layout + guards; unaligned; keep touched; s/page | 1205 -> 1507 -> 1508/1584; 213 -> 30; 0 -> 0/492; 2.14 -> 2.87 | +303 detections; aligned structured leaks 62 -> 2 |
| Rules, hard held-out scan/letter-noisy | Recall: earlier path -> layout -> layout + guards; unaligned; keep touched; s/page | 1143 -> 1424 -> 1429/1584; 193 -> 42; 1 -> 0/492; 2.56 -> 3.95 | +286 detections; aligned structured leaks 80 -> 35 |
| Rules, hard held-out scan/letter-fax | Recall: earlier path -> layout -> layout + guards; unaligned; keep touched; s/page | 999 -> 999 -> 1000/1584; 322 -> 322; 2 -> 2/492; 2.18 -> 4.56 | +1 detection; aligned structured leaks 85 -> 85 |
| Rules, hard held-out scan/paged-noisy | Recall: earlier path -> layout -> layout + guards; unaligned; keep touched; s/page | 1338 -> 1581 -> 1586/1824; 259 -> 96; 0 -> 0/492; 1.57 -> 2.11 | +248 detections; aligned structured leaks 76 -> 44 |
| Rules, existing held-out scan | Recall; unaligned; keep touched; s/page | 1029 -> 1039/1071; 42 -> 21; 0 -> 0/324; 1.28 -> 1.22 | +10 detections; aligned structured leaks 0 -> 0 |
| Rules, existing main scan | Recall; unaligned; keep touched; s/page | 999 -> 1011/1043; 44 -> 18; 0 -> 0/324; 1.27 -> 1.43 | +12 detections; aligned structured leaks 0 -> 0 |
| Rules, hard dev scan/letter-office | Recall: earlier path -> layout -> layout + guards; unaligned; keep touched; s/page | 1224 -> 1509 -> 1512/1584; 223 -> 29; 0 -> 0/492; 1.96 -> 2.76 | +288 detections; aligned structured leaks 45 -> 2 |
| Rules, hard dev scan/letter-noisy | Recall: earlier path -> layout -> layout + guards; unaligned; keep touched; s/page | 1123 -> 1419 -> 1422/1584; 203 -> 47; 1 -> 1/492; 2.63 -> 3.67 | +299 detections; aligned structured leaks 69 -> 37 |
| Rules, hard dev scan/letter-fax | Recall: earlier path -> layout -> layout + guards; unaligned; keep touched; s/page | 994 -> 999 -> 1000/1584; 314 -> 308; 1 -> 1/492; 2.25 -> 3.02 | +6 detections; aligned structured leaks 87 -> 87 |
| Rules, hard dev scan/paged-noisy | Recall: earlier path -> layout -> layout + guards; unaligned; keep touched; s/page | 1295 -> 1582 -> 1590/1824; 284 -> 95; 1 -> 0/492; 2.25 -> 2.82 | +295 detections; aligned structured leaks 83 -> 32 |
| Rules, unaligned by zone | Hard held-out, earlier path -> final; zone order banner, letterhead, table, body, signature, handnote | Office: 0,115,77,12,9,0 -> 0,0,0,24,6,0; noisy: 0,124,55,6,7,1 -> 0,6,3,26,6,1; fax: 0,231,21,3,18,49 -> unchanged; paged noisy: 135,21,88,12,3,0 -> 3,0,65,21,6,1 | Final illegible lines in profile order: 41,49,6,61 |
| Rules, unaligned by zone | Hard dev, earlier path -> final; same zone order | Office: 0,115,90,13,5,0 -> 0,0,0,27,2,0; noisy: 0,116,66,16,4,1 -> 0,6,5,32,4,0; fax: 0,225,22,10,6,51 -> 0,225,17,10,6,50; paged noisy: 153,30,93,7,1,0 -> 5,0,69,19,2,0 | Final illegible lines in profile order: 43,57,6,62 |
| OCR guards | Aligned missed identifiers at normalized edit distance at most 2: layout -> layout + guards | Held-out office/noisy/fax/paged: 47 -> 46, 117 -> 112, 259 -> 258, 144 -> 139; dev: 46 -> 43, 116 -> 113, 273 -> 272, 144 -> 136 | No extra keep touches; includes zero-edit misses; OCR-spaced email repair removes the sole aligned structured leak from the existing held-out scan candidate |
| Timing | Elapsed extraction and detection seconds per page | Earlier and final runs had different machine contention; results are descriptive, not a paired speed test | RapidOCR timings below instead compare engine stages on the same page in the same run |
| RapidOCR rejected | Hard dev scan/letter-office: final Tesseract layout and RapidOCR pilot recall; paired engine-stage s/page Tesseract -> RapidOCR | 1509 vs 1284/1584; 2.17 -> 13.64 | 225 fewer detections than the final Tesseract layout; no RapidOCR dependency or CLI integration |
| RapidOCR rejected | Hard dev scan/letter-noisy: same measures | 1419 vs 838/1584; 2.65 -> 13.26 | 581 fewer detections |
| RapidOCR rejected | Hard dev scan/letter-fax: same measures | 999 vs 813/1584; 2.21 -> 13.40 | 186 fewer detections |
| RapidOCR rejected | Hard dev scan/paged-noisy: same measures | 1582 vs 1001/1824; 1.73 -> 9.39 | 581 fewer detections |
| RapidOCR pilot scope | Prototype with Latin recognition and the package detector; compare accuracy with final Tesseract layout, not a matched post-processing ablation | rapidocr-onnxruntime 1.4.4: Apache-2.0 (https://pypi.org/pypi/rapidocr-onnxruntime/1.4.4/) | No AF_INET/AF_INET6 connect calls in one traced pilot; no held-out RapidOCR run |

### 10. Consistent keyed pseudonyms

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Rules, hard held-out text/letter | Distinct representative person tags per document, summed across 24 letters; identifier recall; keep touched | 24/168 (14.3%) -> 160/168 (95.2%); 1544/1584 -> 1544/1584; 0/492 -> 0/492 | +136 person distinctions; 111/118 persons with at least two fully name-tagged mentions received exactly one index |
| Rules, hard dev text/letter | Same measures; tuning on dev only | 24/168 (14.3%) -> 156/168 (92.9%); 1540/1584 -> 1540/1584; 0/492 -> 0/492 | +132 person distinctions; 113/117 persons with at least two fully name-tagged mentions received exactly one index |
| Rules, two fictitious PDFs in a CLI batch | Same patient tag across files; distinguish doctor and patient in one file | plain: 1 collapsed name tag; numbered: patient <NOM_1> in both files, doctor <NOM_2> | Distinct people distinguished in this fixture; 1/1 repeated patient keeps the index across files |
| Existing benchmark, rules only | Recall: held-out text / scan; main text / scan; clinical terms touched; aligned structured leaks | 99.4% / 97.0%; 99.5% / 96.9%; 0/324 and 0 aligned structured leaks in each variant | unchanged |

### 11. Parallel CLI batches and portable distributions

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Rules, 100 fictitious hard text letters (generator seed 7001) | Wall seconds, jobs 1 -> 8 | 32.505 -> 30.374 | 1.07x; outputs and index byte-identical |
| Rules, office scans of the first 24 of the same letters | Wall seconds, jobs 1 -> 8 | 46.863 -> 6.913 | 6.78x; outputs and index byte-identical |
| Measurement setup | Linux x86-64, 8 logical Intel Xeon CPUs, Python 3.11.18, single OCR thread per process | CLI --full --mode rules; PDF generation excluded; one run per setting | Totals for both batches: 79.368 -> 37.287 seconds |

### 12a. Final comparison

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Guarded NER vs rules, hard held-out | Recall on text/letter, scan/letter-office, scan/letter-noisy, scan/letter-fax, and scan/paged-noisy | 1544 -> 1568/1584; 1508 -> 1535/1584; 1429 -> 1476/1584; 1000 -> 1083/1584; 1586 -> 1647/1824 | +24, +27, +47, +83, +61 detections respectively; no additional keep touches |
| Presidio repository config vs French recognizers, hard held-out | Recall and keep touches on text/letter and scan/letter-office | 791 -> 1339/1584 and 794 -> 1333/1584; 333/492 and 349/492 keeps touched unchanged | +548 and +539 detections; about 4 minutes elapsed to implement and validate |
| GLiNER alone, hard dev text/letter | Old prompts vs full PII prompts, then full PII with shorter windows | 685 -> 952 -> 1052/1584; 7 -> 17 -> 21/492 keep touches | +267 detections with full prompts, +100 with shorter windows; published comparison uses preset windows |
| Guarded NER vs rules, existing held-out scan | Recall, clinical terms touched, and aligned structured leaks | 1039 -> 1041/1071; 0/324 clinical terms and 0 aligned structured leaks for both | +2 detections; other existing rows unchanged |
| Runtime | Wall time for all seven systems | Hard set: 1645.8 s with five workers; existing set: 674.2 s with three workers | Runs overlapped; about 1662 s elapsed in total |

### 12b. Docs and showcase

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Existing-set fixture refresh | Identifier recall after replacing facility names in the fictitious generator; held-out text / held-out scan / main text / main scan | Rules: +2 / +2 / -1 / -2; rules+NER: +2 / +2 / -1 / 0 | 0/324 clinical terms touched and 0 aligned structured leaks for both modes in every variant; 501.3 s with three workers |

### Round 3. Family 2 held-out baseline

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Original rules vs guarded NER on 24 ASCII memos, seed 9353 | Text/letter recall, keep phrases touched and fully redacted | 165 -> 240/240; 0 -> 4/216; 0 -> 24/24 | Held out from tuning. All 480 native paged identifiers align before cleanup. Common prefixes and suffixes account for the 144 unaligned source spans; repeated-line filtering independently removes 72 of them. Gold and baseline unchanged. All layouts and scan profiles in hard/family2-baseline.md. |

### Round 3. General rules for ASCII and memo-style letters

| Change | Metric | Value | Delta |
| --- | --- | --- | --- |
| Family 1 dev text/letter, rules | Identifier recall; keep touched; fully redacted | 1540 -> 1542/1584; 0 -> 0/492; 5 -> 7/24 | Removing the title extension loses both additional identifiers. Removing the prose commune rule loses eight true-positive characters without changing entity recall. |
| Independent owner-style unit cases | Exact matches by label: title, numbered street, prose commune, header commune, accent forms | 0 -> 2/2; 1 -> 4/4; 1 -> 4/4; 0 -> 2/2; 2 -> 3/3 | No requested sub-rule rejected: suffix addresses, header communes and accent folding had no family 1 dev coverage gain, but each improved the targeted fixture metric. |
| Family 1 held-out text/letter, rules / rules+NER | Identifier recall; keep touched; fully redacted | 1544/1584 (97.5%) / 1568/1584 (99.0%); 0/492 both; 6/24 / 10/24 | All unchanged at the report's precision. |
| Existing held-out, rules / rules+NER | Text recall; scan recall; clinical terms touched; aligned structured leaks | 1067/1071 both; 1041/1071 / 1043/1071; 0/324; 0 leaks | Unchanged in both modes. |
| Family 2 measurement | One held-out pass after the gates, 24 memos per variant, shared extracted text per pair of systems | 122.2 s; six variant workers; frozen manifest matched | Rows below give before -> after for rules / rules+NER: identifiers caught; keep phrases touched; fully redacted documents. |
| Family 2 text/letter | Rules / rules+NER: recall; keep; full | 165 -> 240/240; 0 -> 0/216; 0 -> 24/24 / 240 -> 240/240; 4 -> 4/216; 24 -> 24/24 | +75 / +0 identifiers; 0 unaligned in both modes |
| Family 2 text/twocol | Rules / rules+NER: recall; keep; full | 165 -> 240/240; 0 -> 0/216; 0 -> 24/24 / 240 -> 240/240; 4 -> 4/216; 24 -> 24/24 | +75 / +0 identifiers; 0 unaligned in both modes |
| Family 2 text/paged | Rules / rules+NER: recall; keep; full | 243 -> 336/480; 0 -> 0/216; 0 -> 0/24 / 336 -> 336/480; 5 -> 5/216; 0 -> 0/24 | +93 / +0 identifiers; 144 unaligned in both modes |
| Family 2 scan/letter-clean | Rules / rules+NER: recall; keep; full | 165 -> 240/240; 0 -> 0/216; 0 -> 24/24 / 240 -> 240/240; 4 -> 4/216; 24 -> 24/24 | +75 / +0 identifiers; 0 unaligned in both modes |
| Family 2 scan/letter-office | Rules / rules+NER: recall; keep; full | 165 -> 240/240; 0 -> 0/216; 0 -> 24/24 / 240 -> 240/240; 4 -> 4/216; 24 -> 24/24 | +75 / +0 identifiers; 0 unaligned in both modes |
| Family 2 scan/letter-noisy | Rules / rules+NER: recall; keep; full | 165 -> 240/240; 0 -> 0/216; 0 -> 24/24 / 240 -> 240/240; 3 -> 3/216; 24 -> 24/24 | +75 / +0 identifiers; 0 unaligned in both modes |
| Family 2 scan/letter-fax | Rules / rules+NER: recall; keep; full | 155 -> 224/240; 0 -> 0/216; 0 -> 16/24 / 228 -> 228/240; 6 -> 6/216; 16 -> 16/24 | +69 / +0 identifiers; 6 unaligned in both modes |
| Family 2 scan/paged-noisy | Rules / rules+NER: recall; keep; full | 368 -> 479/480; 0 -> 0/216; 0 -> 23/24 / 478 -> 479/480; 0 -> 0/216; 22 -> 23/24 | +111 / +1 identifiers; 0 unaligned in both modes |
