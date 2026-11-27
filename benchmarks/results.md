# French clinical PDF benchmark

Run with `make bench`. 12 fictitious reports per seed (2026, 2027, 2028), per layout and modality; Intel(R) Xeon(R) Processor (8 vCPU), Python 3.11.18, tesseract 4.1.1; no GPU. Versions: pymupdf 2.2, pymupdf4llm 2.2, presidio-analyzer 2.2.365, fr-core-news-lg 3.8.0, philter-ucsf 1.0.3.

Main scans: 180 dpi, JPEG quality 55 and 0.35° skew. Held-out scans: 160 dpi, JPEG quality 42 and -0.65° skew. Tesseract uses French data.

All recognizers receive the same full extracted Markdown, including headers and signatures. Recall requires every alphanumeric character of an annotation to be masked, regardless of its predicted label. Unaligned annotations count as misses, not as leaks or successes. A structured leak is an aligned occurrence not fully masked. Clinical terms count as over-masked when any alphanumeric character is masked. Precision measures alphanumeric character overlap. Timing excludes initialization and PDF generation.

Presidio: French spaCy pipeline, phone region FR, French context and NIR pattern (score threshold 0.35). spaCy: all NER spans. Philter: stock English delta filters, with inline regex flags moved to the start for Python 3.11. eds-pseudo: model alone, only when `HF_TOKEN` is set and the weights are local.

## main / text

| Tool | Recall | Precision | Structured leaks | Clinical terms masked | Extract + detect (s/document) |
| --- | ---: | ---: | ---: | ---: | ---: |
| MedAnonymize | 99.5% | 94.9% | 0 | 0/324 | 0.195 |
| Presidio | 64.5% | 65.5% | 110 | 137/324 | 0.223 |
| spaCy | 43.6% | 57.3% | 225 | 137/324 | 0.220 |
| Philter | 59.2% | 47.4% | 107 | 269/324 | 0.416 |

Clinical terms unaligned: 8/324.

| Identifier | Gold | Unaligned | MedAnonymize | Presidio | spaCy | Philter |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ADRESSE | 36 | 0 | 100.0% | 0.0% | 0.0% | 0.0% |
| DATE | 144 | 3 | 97.9% | 34.7% | 0.7% | 34.7% |
| DATE_NAISSANCE | 72 | 0 | 100.0% | 75.0% | 0.0% | 75.0% |
| HOPITAL | 72 | 0 | 100.0% | 48.6% | 48.6% | 58.3% |
| IBAN | 13 | 0 | 100.0% | 100.0% | 0.0% | 0.0% |
| ID_PRO | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |
| IPP | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |
| MAIL | 36 | 0 | 100.0% | 100.0% | 72.2% | 100.0% |
| NDA | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |
| NOM | 324 | 2 | 99.4% | 88.0% | 88.0% | 67.0% |
| SECU | 22 | 0 | 100.0% | 100.0% | 0.0% | 0.0% |
| TEL | 72 | 0 | 100.0% | 97.2% | 0.0% | 0.0% |
| VILLE | 108 | 0 | 100.0% | 100.0% | 100.0% | 68.5% |
| ZIP | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |

## main / scan

| Tool | Recall | Precision | Structured leaks | Clinical terms masked | Extract + detect (s/document) |
| --- | ---: | ---: | ---: | ---: | ---: |
| MedAnonymize | 95.8% | 94.0% | 0 | 0/324 | 1.233 |
| Presidio | 62.3% | 62.7% | 108 | 136/324 | 1.259 |
| spaCy | 41.8% | 54.0% | 220 | 136/324 | 1.255 |
| Philter | 56.8% | 44.0% | 107 | 269/324 | 1.428 |

Clinical terms unaligned: 8/324.

| Identifier | Gold | Unaligned | MedAnonymize | Presidio | spaCy | Philter |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ADRESSE | 36 | 0 | 100.0% | 0.0% | 0.0% | 0.0% |
| DATE | 144 | 4 | 97.2% | 34.0% | 0.7% | 34.0% |
| DATE_NAISSANCE | 72 | 0 | 100.0% | 75.0% | 0.0% | 75.0% |
| HOPITAL | 72 | 0 | 100.0% | 48.6% | 48.6% | 58.3% |
| IBAN | 13 | 0 | 100.0% | 84.6% | 0.0% | 0.0% |
| ID_PRO | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |
| IPP | 36 | 0 | 100.0% | 11.1% | 11.1% | 100.0% |
| MAIL | 36 | 0 | 100.0% | 100.0% | 75.0% | 100.0% |
| NDA | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |
| NOM | 324 | 40 | 87.7% | 80.6% | 80.6% | 59.6% |
| SECU | 22 | 0 | 100.0% | 100.0% | 0.0% | 0.0% |
| TEL | 72 | 0 | 100.0% | 97.2% | 0.0% | 0.0% |
| VILLE | 108 | 0 | 100.0% | 100.0% | 100.0% | 68.5% |
| ZIP | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |

## heldout / text

| Tool | Recall | Precision | Structured leaks | Clinical terms masked | Extract + detect (s/document) |
| --- | ---: | ---: | ---: | ---: | ---: |
| MedAnonymize | 99.4% | 94.1% | 0 | 0/324 | 0.168 |
| Presidio | 60.6% | 65.4% | 153 | 119/324 | 0.195 |
| spaCy | 44.8% | 59.1% | 225 | 119/324 | 0.191 |
| Philter | 58.0% | 48.1% | 99 | 271/324 | 0.372 |

Clinical terms unaligned: 4/324.

| Identifier | Gold | Unaligned | MedAnonymize | Presidio | spaCy | Philter |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ADRESSE | 36 | 0 | 100.0% | 0.0% | 0.0% | 0.0% |
| DATE | 144 | 2 | 98.6% | 35.4% | 0.0% | 35.4% |
| DATE_NAISSANCE | 72 | 0 | 100.0% | 63.9% | 0.0% | 63.9% |
| HOPITAL | 72 | 0 | 100.0% | 58.3% | 58.3% | 58.3% |
| IBAN | 10 | 0 | 100.0% | 100.0% | 10.0% | 0.0% |
| ID_PRO | 36 | 0 | 100.0% | 2.8% | 2.8% | 100.0% |
| IPP | 72 | 0 | 100.0% | 40.3% | 40.3% | 100.0% |
| MAIL | 72 | 0 | 100.0% | 50.0% | 31.9% | 50.0% |
| NDA | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |
| NOM | 324 | 4 | 98.8% | 85.2% | 85.2% | 62.3% |
| SECU | 17 | 0 | 100.0% | 100.0% | 0.0% | 0.0% |
| TEL | 36 | 0 | 100.0% | 91.7% | 0.0% | 0.0% |
| VILLE | 108 | 0 | 100.0% | 100.0% | 100.0% | 59.3% |
| ZIP | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |

## heldout / scan

| Tool | Recall | Precision | Structured leaks | Clinical terms masked | Extract + detect (s/document) |
| --- | ---: | ---: | ---: | ---: | ---: |
| MedAnonymize | 95.9% | 93.1% | 0 | 0/324 | 1.214 |
| Presidio | 61.6% | 63.7% | 125 | 116/324 | 1.239 |
| spaCy | 45.9% | 57.7% | 195 | 116/324 | 1.236 |
| Philter | 55.5% | 44.9% | 99 | 271/324 | 1.408 |

Clinical terms unaligned: 4/324.

| Identifier | Gold | Unaligned | MedAnonymize | Presidio | spaCy | Philter |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ADRESSE | 36 | 0 | 100.0% | 0.0% | 0.0% | 0.0% |
| DATE | 144 | 2 | 98.6% | 36.1% | 0.0% | 36.1% |
| DATE_NAISSANCE | 72 | 0 | 100.0% | 63.9% | 0.0% | 63.9% |
| HOPITAL | 72 | 0 | 100.0% | 58.3% | 58.3% | 58.3% |
| IBAN | 10 | 0 | 100.0% | 90.0% | 10.0% | 0.0% |
| ID_PRO | 36 | 0 | 100.0% | 2.8% | 2.8% | 100.0% |
| IPP | 72 | 0 | 100.0% | 81.9% | 81.9% | 100.0% |
| MAIL | 72 | 0 | 100.0% | 48.6% | 31.9% | 50.0% |
| NDA | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |
| NOM | 324 | 40 | 87.0% | 79.6% | 79.6% | 53.7% |
| SECU | 17 | 0 | 100.0% | 100.0% | 0.0% | 0.0% |
| TEL | 36 | 0 | 100.0% | 91.7% | 0.0% | 0.0% |
| VILLE | 108 | 0 | 100.0% | 100.0% | 100.0% | 59.3% |
| ZIP | 36 | 0 | 100.0% | 0.0% | 0.0% | 100.0% |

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
