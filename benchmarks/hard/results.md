# Hard-set comparison

24 fictitious letters per split. Intel(R) Xeon(R) Processor (8 physical / 8 logical CPUs), 31.3 GiB RAM, no GPU; Python 3.11.18; Tesseract tesseract 4.1.1; 5 workers, OMP thread limit 1. Versions: pymupdf 2.2, pymupdf4llm 2.2, pillow 13.0.0, numpy 2.4.6, presidio-analyzer 2.2.365, spacy 3.8.18, fr-core-news-lg 3.8.0, philter-ucsf 1.0.3, gliner 0.2.30, torch 2.15.0+cpu, transformers 4.57.6.
Text font: DejaVu Sans; note font: Times Italic.

Unaligned identifiers count as missed, even when extraction removed them from output. Document coverage means all gold identifiers are covered by detector spans; it does not test the final replacement policy. Timings exclude rendering, alignment and scoring. All keep phrases are counted, and regex traps are also reported separately.

Total run wall time: 1781.8 s. Per-document timings are elapsed under concurrent benchmark load.

To rerun, use `make bench-setup`, install the CPU NER extra, run `medanonymize download-ner`, and then run:

```sh
OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m benchmarks.hard --all-systems --jobs 5
```

| External model | Dataset | Micro precision | Micro recall | Micro F1 | Redact | Redact Full |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [eds-pseudo (model card, not run here)](https://huggingface.co/AP-HP/eds-pseudo-public) | AP-HP Pseudo Test Token Scores | 97.0% | 97.8% | 97.4% | 98.8% | 63.1% |

Quoted in the audit; unauthenticated model-card source returned HTTP 401. These are not comparable benchmark measurements.

Presidio uses French spaCy NER and the repository configuration at threshold 0.35; the augmented variant adds contextual identifiers, format rules and commune matching. Philter uses the stock English delta profile with compatibility fixes for inline regex flags and UTF-8. The seven systems receive identical extracted text.

GLiNER alone uses `urchade/gliner_multi_pii-v1` at threshold 0.5, 1024-character windows with 150 characters of overlap, and no clinical or numeric guards. Prompts: person, first name, last name, city, address, date, hospital, organization, profession, url, email, phone number, date of birth, medical record number, ID number, passport number, Social Security Number, postal code, license plate, full address, account number, IBAN.

## Held-out (seed 7919)

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| text/letter | MedAnonymize rules | 1544/1584 (97.5%) | 9 | 98.0% | 94.3% | 0/492 | 0/324 | 6/24 | 0 | 0.599 | 0.011 | 0.599 |
| text/letter | MedAnonymize rules+NER | 1568/1584 (99.0%) | 9 | 99.6% | 88.5% | 0/492 | 0/324 | 10/24 | 0 | 8.075 | 7.486 | 8.075 |
| text/letter | Presidio repo config | 791/1584 (49.9%) | 9 | 50.2% | 61.7% | 333/492 | 237/324 | 0/24 | 0 | 0.658 | 0.070 | 0.658 |
| text/letter | Presidio + French recognizers | 1342/1584 (84.7%) | 9 | 85.2% | 71.2% | 333/492 | 237/324 | 0/24 | 0 | 0.649 | 0.061 | 0.649 |
| text/letter | spaCy fr_core_news_lg | 530/1584 (33.5%) | 9 | 33.7% | 54.5% | 333/492 | 237/324 | 0/24 | 0 | 0.641 | 0.053 | 0.641 |
| text/letter | Philter stock | 800/1584 (50.5%) | 9 | 50.8% | 54.7% | 340/492 | 220/324 | 0/24 | 0 | 1.129 | 0.540 | 1.129 |
| text/letter | GLiNER alone | 976/1584 (61.6%) | 9 | 62.0% | 84.9% | 11/492 | 11/324 | 0/24 | 0 | 9.906 | 9.318 | 9.906 |
| text/twocol | MedAnonymize rules | 1450/1584 (91.5%) | 4 | 91.8% | 93.7% | 0/492 | 0/324 | 0/24 | 0 | 0.599 | 0.014 | 0.599 |
| text/twocol | MedAnonymize rules+NER | 1501/1584 (94.8%) | 4 | 95.0% | 87.2% | 0/492 | 0/324 | 0/24 | 0 | 8.350 | 7.764 | 8.350 |
| text/twocol | Presidio repo config | 788/1584 (49.7%) | 4 | 49.9% | 59.2% | 343/492 | 246/324 | 0/24 | 0 | 0.651 | 0.066 | 0.651 |
| text/twocol | Presidio + French recognizers | 1294/1584 (81.7%) | 4 | 81.9% | 68.4% | 343/492 | 246/324 | 0/24 | 0 | 0.642 | 0.057 | 0.642 |
| text/twocol | spaCy fr_core_news_lg | 565/1584 (35.7%) | 4 | 35.8% | 53.0% | 343/492 | 246/324 | 0/24 | 0 | 0.632 | 0.047 | 0.632 |
| text/twocol | Philter stock | 763/1584 (48.2%) | 4 | 48.3% | 53.1% | 352/492 | 232/324 | 0/24 | 0 | 1.015 | 0.430 | 1.015 |
| text/twocol | GLiNER alone | 952/1584 (60.1%) | 4 | 60.3% | 83.7% | 13/492 | 13/324 | 0/24 | 0 | 9.915 | 9.330 | 9.915 |
| text/paged | MedAnonymize rules | 1788/1824 (98.0%) | 1 | 98.1% | 92.3% | 0/492 | 0/324 | 8/24 | 0 | 0.350 | 0.012 | 0.700 |
| text/paged | MedAnonymize rules+NER | 1820/1824 (99.8%) | 1 | 99.8% | 86.6% | 0/492 | 0/324 | 20/24 | 0 | 3.554 | 6.421 | 7.109 |
| text/paged | Presidio repo config | 983/1824 (53.9%) | 1 | 53.9% | 62.1% | 341/492 | 245/324 | 0/24 | 0 | 0.371 | 0.055 | 0.743 |
| text/paged | Presidio + French recognizers | 1543/1824 (84.6%) | 1 | 84.6% | 70.8% | 341/492 | 245/324 | 0/24 | 0 | 0.371 | 0.054 | 0.742 |
| text/paged | spaCy fr_core_news_lg | 652/1824 (35.7%) | 1 | 35.8% | 55.2% | 341/492 | 245/324 | 0/24 | 0 | 0.367 | 0.046 | 0.733 |
| text/paged | Philter stock | 947/1824 (51.9%) | 1 | 51.9% | 55.3% | 350/492 | 230/324 | 0/24 | 0 | 0.569 | 0.451 | 1.139 |
| text/paged | GLiNER alone | 1217/1824 (66.7%) | 1 | 66.8% | 85.0% | 14/492 | 14/324 | 0/24 | 0 | 4.304 | 7.921 | 8.608 |
| scan/letter-clean | MedAnonymize rules | 1512/1584 (95.5%) | 27 | 97.1% | 93.7% | 0/492 | 0/324 | 2/24 | 41 | 2.476 | 0.014 | 2.476 |
| scan/letter-clean | MedAnonymize rules+NER | 1539/1584 (97.2%) | 27 | 98.8% | 88.1% | 0/492 | 0/324 | 4/24 | 41 | 8.610 | 6.148 | 8.610 |
| scan/letter-clean | Presidio repo config | 787/1584 (49.7%) | 27 | 50.5% | 58.0% | 352/492 | 208/324 | 0/24 | 41 | 2.520 | 0.058 | 2.520 |
| scan/letter-clean | Presidio + French recognizers | 1332/1584 (84.1%) | 27 | 85.5% | 68.5% | 352/492 | 208/324 | 0/24 | 41 | 2.513 | 0.050 | 2.513 |
| scan/letter-clean | spaCy fr_core_news_lg | 529/1584 (33.4%) | 27 | 34.0% | 50.5% | 352/492 | 208/324 | 0/24 | 41 | 2.504 | 0.042 | 2.504 |
| scan/letter-clean | Philter stock | 789/1584 (49.8%) | 27 | 50.7% | 54.0% | 323/492 | 203/324 | 0/24 | 41 | 2.887 | 0.425 | 2.887 |
| scan/letter-clean | GLiNER alone | 966/1584 (61.0%) | 27 | 62.0% | 82.8% | 11/492 | 11/324 | 0/24 | 41 | 10.101 | 7.639 | 10.101 |
| scan/letter-office | MedAnonymize rules | 1516/1584 (95.7%) | 28 | 97.4% | 93.7% | 0/492 | 0/324 | 2/24 | 41 | 2.790 | 0.013 | 2.790 |
| scan/letter-office | MedAnonymize rules+NER | 1539/1584 (97.2%) | 28 | 98.9% | 88.1% | 0/492 | 0/324 | 3/24 | 41 | 9.428 | 6.651 | 9.428 |
| scan/letter-office | Presidio repo config | 787/1584 (49.7%) | 28 | 50.6% | 58.0% | 352/492 | 208/324 | 0/24 | 41 | 2.830 | 0.053 | 2.830 |
| scan/letter-office | Presidio + French recognizers | 1335/1584 (84.3%) | 28 | 85.8% | 68.6% | 352/492 | 208/324 | 0/24 | 41 | 2.826 | 0.049 | 2.826 |
| scan/letter-office | spaCy fr_core_news_lg | 529/1584 (33.4%) | 28 | 34.0% | 50.5% | 352/492 | 208/324 | 0/24 | 41 | 2.817 | 0.041 | 2.817 |
| scan/letter-office | Philter stock | 789/1584 (49.8%) | 28 | 50.7% | 54.0% | 323/492 | 203/324 | 0/24 | 41 | 3.205 | 0.429 | 3.205 |
| scan/letter-office | GLiNER alone | 958/1584 (60.5%) | 28 | 61.6% | 83.1% | 11/492 | 11/324 | 0/24 | 41 | 10.272 | 7.496 | 10.272 |
| scan/letter-noisy | MedAnonymize rules | 1414/1584 (89.3%) | 54 | 92.4% | 93.1% | 0/492 | 0/324 | 0/24 | 44 | 3.597 | 0.013 | 3.597 |
| scan/letter-noisy | MedAnonymize rules+NER | 1454/1584 (91.8%) | 54 | 95.0% | 87.4% | 0/492 | 0/324 | 0/24 | 44 | 10.003 | 6.418 | 10.003 |
| scan/letter-noisy | Presidio repo config | 779/1584 (49.2%) | 54 | 50.9% | 56.7% | 344/492 | 200/324 | 0/24 | 44 | 3.644 | 0.060 | 3.644 |
| scan/letter-noisy | Presidio + French recognizers | 1285/1584 (81.1%) | 54 | 84.0% | 67.1% | 344/492 | 200/324 | 0/24 | 44 | 3.633 | 0.049 | 3.633 |
| scan/letter-noisy | spaCy fr_core_news_lg | 531/1584 (33.5%) | 54 | 34.7% | 49.5% | 344/492 | 200/324 | 0/24 | 44 | 3.625 | 0.041 | 3.625 |
| scan/letter-noisy | Philter stock | 758/1584 (47.9%) | 54 | 49.5% | 53.1% | 323/492 | 203/324 | 0/24 | 44 | 3.986 | 0.402 | 3.986 |
| scan/letter-noisy | GLiNER alone | 921/1584 (58.1%) | 54 | 60.2% | 83.1% | 10/492 | 10/324 | 0/24 | 44 | 11.172 | 7.588 | 11.172 |
| scan/letter-fax | MedAnonymize rules | 1100/1584 (69.4%) | 259 | 83.0% | 89.8% | 0/492 | 0/324 | 0/24 | 46 | 3.064 | 0.011 | 3.064 |
| scan/letter-fax | MedAnonymize rules+NER | 1153/1584 (72.8%) | 259 | 87.0% | 83.3% | 0/492 | 0/324 | 0/24 | 46 | 9.192 | 6.139 | 9.192 |
| scan/letter-fax | Presidio repo config | 686/1584 (43.3%) | 259 | 51.8% | 46.9% | 327/492 | 194/324 | 0/24 | 46 | 3.133 | 0.080 | 3.133 |
| scan/letter-fax | Presidio + French recognizers | 990/1584 (62.5%) | 259 | 74.7% | 55.7% | 332/492 | 194/324 | 0/24 | 46 | 3.106 | 0.053 | 3.106 |
| scan/letter-fax | spaCy fr_core_news_lg | 477/1584 (30.1%) | 259 | 36.0% | 40.2% | 327/492 | 194/324 | 0/24 | 46 | 3.098 | 0.045 | 3.098 |
| scan/letter-fax | Philter stock | 674/1584 (42.6%) | 259 | 50.9% | 44.8% | 329/492 | 204/324 | 0/24 | 46 | 3.462 | 0.409 | 3.462 |
| scan/letter-fax | GLiNER alone | 774/1584 (48.9%) | 259 | 58.4% | 78.9% | 9/492 | 9/324 | 0/24 | 46 | 10.902 | 7.849 | 10.902 |
| scan/paged-noisy | MedAnonymize rules | 1720/1824 (94.3%) | 24 | 95.6% | 90.2% | 0/492 | 0/324 | 1/24 | 40 | 2.360 | 0.012 | 4.721 |
| scan/paged-noisy | MedAnonymize rules+NER | 1765/1824 (96.8%) | 24 | 98.1% | 84.9% | 0/492 | 0/324 | 2/24 | 40 | 5.222 | 5.737 | 10.445 |
| scan/paged-noisy | Presidio repo config | 985/1824 (54.0%) | 24 | 54.7% | 59.6% | 353/492 | 210/324 | 0/24 | 40 | 2.381 | 0.054 | 4.762 |
| scan/paged-noisy | Presidio + French recognizers | 1516/1824 (83.1%) | 24 | 84.2% | 68.4% | 353/492 | 210/324 | 0/24 | 40 | 2.379 | 0.050 | 4.758 |
| scan/paged-noisy | spaCy fr_core_news_lg | 631/1824 (34.6%) | 24 | 35.1% | 51.6% | 353/492 | 210/324 | 0/24 | 40 | 2.375 | 0.042 | 4.750 |
| scan/paged-noisy | Philter stock | 933/1824 (51.2%) | 24 | 51.8% | 55.5% | 323/492 | 203/324 | 0/24 | 40 | 2.560 | 0.411 | 5.119 |
| scan/paged-noisy | GLiNER alone | 1150/1824 (63.0%) | 24 | 63.9% | 83.4% | 6/492 | 6/324 | 0/24 | 40 | 5.697 | 6.685 | 11.394 |

### Identifier recall by category: text/letter

| Category | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/letter: Presidio repo config | text/letter: Presidio + French recognizers | text/letter: spaCy fr_core_news_lg | text/letter: Philter stock | text/letter: GLiNER alone |
| --- | --- | --- | --- | --- | --- | --- | --- |
| addr_full | 29/29 | 29/29 | 3/29 | 29/29 | 3/29 | 10/29 | 10/29 |
| addr_partial | 43/43 | 43/43 | 12/43 | 12/43 | 12/43 | 3/43 | 29/43 |
| age89 | 12/12 | 12/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 |
| city_cue | 35/36 | 36/36 | 28/36 | 36/36 | 28/36 | 13/36 | 36/36 |
| city_nocue | 60/60 | 60/60 | 58/60 | 58/60 | 58/60 | 29/60 | 55/60 |
| city_word | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 15/24 | 24/24 |
| date_birth | 24/24 | 24/24 | 24/24 | 24/24 | 1/24 | 24/24 | 24/24 |
| date_full | 120/120 | 120/120 | 120/120 | 120/120 | 10/120 | 120/120 | 74/120 |
| date_prose | 168/168 | 168/168 | 0/168 | 168/168 | 0/168 | 53/168 | 39/168 |
| hospital | 48/48 | 48/48 | 15/48 | 15/48 | 15/48 | 2/48 | 37/48 |
| hospital_nocue | 24/24 | 24/24 | 8/24 | 8/24 | 8/24 | 8/24 | 15/24 |
| id_rare | 192/192 | 192/192 | 47/192 | 192/192 | 47/192 | 138/192 | 114/192 |
| id_std | 72/72 | 72/72 | 25/72 | 72/72 | 0/72 | 48/72 | 8/72 |
| mail | 48/48 | 48/48 | 2/48 | 48/48 | 2/48 | 37/48 | 47/48 |
| mail_obfuscated | 7/7 | 7/7 | 0/7 | 7/7 | 0/7 | 0/7 | 7/7 |
| name_common_word | 26/26 | 26/26 | 21/26 | 25/26 | 21/26 | 21/26 | 21/26 |
| name_compound | 18/26 | 25/26 | 14/26 | 20/26 | 14/26 | 12/26 | 23/26 |
| name_cue | 54/55 | 55/55 | 43/55 | 52/55 | 43/55 | 34/55 | 54/55 |
| name_disease | 26/26 | 26/26 | 23/26 | 26/26 | 23/26 | 20/26 | 21/26 |
| name_initials | 83/96 (9 unaligned) | 84/96 (9 unaligned) | 61/96 (9 unaligned) | 61/96 (9 unaligned) | 61/96 (9 unaligned) | 26/96 (9 unaligned) | 46/96 (9 unaligned) |
| name_lower | 14/14 | 14/14 | 3/14 | 3/14 | 3/14 | 4/14 | 5/14 |
| name_nocue | 165/182 | 179/182 | 121/182 | 121/182 | 121/182 | 105/182 | 147/182 |
| name_rare | 25/25 | 25/25 | 23/25 | 25/25 | 23/25 | 18/25 | 19/25 |
| name_upper | 13/13 | 13/13 | 0/13 | 11/13 | 0/13 | 2/13 | 13/13 |
| profession | 24/24 | 24/24 | 0/24 | 0/24 | 0/24 | 0/24 | 6/24 |
| tel | 113/113 | 113/113 | 105/113 | 113/113 | 2/113 | 29/113 | 71/113 |
| tel_short | 24/24 | 24/24 | 0/24 | 24/24 | 0/24 | 0/24 | 2/24 |
| url | 24/24 | 24/24 | 6/24 | 24/24 | 6/24 | 0/24 | 19/24 |
| zip | 29/29 | 29/29 | 5/29 | 24/29 | 5/29 | 29/29 | 10/29 |

### Identifier recall by category: scan/letter-office

| Category | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-office: Presidio repo config | scan/letter-office: Presidio + French recognizers | scan/letter-office: spaCy fr_core_news_lg | scan/letter-office: Philter stock | scan/letter-office: GLiNER alone |
| --- | --- | --- | --- | --- | --- | --- | --- |
| addr_full | 29/29 | 29/29 | 3/29 | 29/29 | 3/29 | 10/29 | 12/29 |
| addr_partial | 43/43 | 43/43 | 11/43 | 11/43 | 11/43 | 3/43 | 30/43 |
| age89 | 10/12 | 10/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 |
| city_cue | 36/36 | 36/36 | 28/36 | 35/36 | 28/36 | 13/36 | 36/36 |
| city_nocue | 60/60 | 60/60 | 58/60 | 58/60 | 58/60 | 29/60 | 54/60 |
| city_word | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 15/24 | 24/24 |
| date_birth | 24/24 | 24/24 | 24/24 | 24/24 | 0/24 | 24/24 | 24/24 |
| date_full | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 0/120 (14 unaligned) | 106/120 (14 unaligned) | 73/120 (14 unaligned) |
| date_prose | 168/168 | 168/168 | 0/168 | 168/168 | 0/168 | 53/168 | 40/168 |
| hospital | 48/48 | 48/48 | 15/48 | 15/48 | 15/48 | 2/48 | 37/48 |
| hospital_nocue | 24/24 | 24/24 | 8/24 | 8/24 | 8/24 | 8/24 | 14/24 |
| id_rare | 191/192 | 191/192 | 48/192 | 190/192 | 48/192 | 141/192 | 104/192 |
| id_std | 72/72 | 72/72 | 25/72 | 72/72 | 0/72 | 48/72 | 9/72 |
| mail | 48/48 | 48/48 | 0/48 | 48/48 | 0/48 | 37/48 | 47/48 |
| mail_obfuscated | 7/7 | 7/7 | 0/7 | 7/7 | 0/7 | 0/7 | 7/7 |
| name_common_word | 26/26 | 26/26 | 22/26 | 26/26 | 22/26 | 21/26 | 24/26 |
| name_compound | 19/26 | 25/26 | 15/26 | 20/26 | 15/26 | 11/26 | 23/26 |
| name_cue | 54/55 | 55/55 | 46/55 | 52/55 | 46/55 | 34/55 | 54/55 |
| name_disease | 26/26 | 26/26 | 24/26 | 26/26 | 24/26 | 19/26 | 24/26 |
| name_initials | 73/96 (14 unaligned) | 74/96 (14 unaligned) | 55/96 (14 unaligned) | 55/96 (14 unaligned) | 55/96 (14 unaligned) | 26/96 (14 unaligned) | 39/96 (14 unaligned) |
| name_lower | 14/14 | 14/14 | 3/14 | 3/14 | 3/14 | 4/14 | 5/14 |
| name_nocue | 162/182 | 177/182 | 139/182 | 139/182 | 139/182 | 106/182 | 136/182 |
| name_rare | 25/25 | 25/25 | 23/25 | 25/25 | 23/25 | 19/25 | 22/25 |
| name_upper | 13/13 | 13/13 | 0/13 | 11/13 | 0/13 | 2/13 | 13/13 |
| profession | 24/24 | 24/24 | 0/24 | 0/24 | 0/24 | 0/24 | 6/24 |
| tel | 113/113 | 113/113 | 105/113 | 112/113 | 2/113 | 29/113 | 70/113 |
| tel_short | 24/24 | 24/24 | 0/24 | 24/24 | 0/24 | 0/24 | 2/24 |
| url | 24/24 | 24/24 | 0/24 | 24/24 | 0/24 | 0/24 | 17/24 |
| zip | 29/29 | 29/29 | 5/29 | 23/29 | 5/29 | 29/29 | 12/29 |

### Persons distinguished (rules, text/letter)

Use each gold person's most frequent identifier among fully masked name mentions. Count distinct identifiers per letter, summed over letters; unmatched persons remain in the denominator. NOM and PRENOM with the same index count as one.

Plain: 24/168 (14.3%); numbered: 160/168 (95.2%). Repeated persons with exactly one index: 111/118.

## Dev (seed 7001)

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| text/letter | MedAnonymize rules | 1542/1584 (97.3%) | 9 | 97.9% | 94.4% | 0/492 | 0/324 | 7/24 | 0 | 0.739 | 0.013 | 0.739 |
| text/letter | MedAnonymize rules+NER | 1564/1584 (98.7%) | 9 | 99.3% | 88.2% | 0/492 | 0/324 | 9/24 | 0 | 8.654 | 7.928 | 8.654 |
| text/letter | Presidio repo config | 802/1584 (50.6%) | 9 | 50.9% | 61.9% | 322/492 | 226/324 | 0/24 | 0 | 0.803 | 0.077 | 0.803 |
| text/letter | Presidio + French recognizers | 1341/1584 (84.7%) | 9 | 85.1% | 71.2% | 322/492 | 226/324 | 0/24 | 0 | 0.789 | 0.063 | 0.789 |
| text/letter | spaCy fr_core_news_lg | 536/1584 (33.8%) | 9 | 34.0% | 54.8% | 322/492 | 226/324 | 0/24 | 0 | 0.775 | 0.049 | 0.775 |
| text/letter | Philter stock | 808/1584 (51.0%) | 9 | 51.3% | 55.5% | 334/492 | 214/324 | 0/24 | 0 | 1.267 | 0.542 | 1.267 |
| text/letter | GLiNER alone | 952/1584 (60.1%) | 9 | 60.4% | 84.0% | 17/492 | 17/324 | 0/24 | 0 | 10.569 | 9.844 | 10.569 |
| text/twocol | MedAnonymize rules | 1458/1584 (92.0%) | 7 | 92.5% | 93.9% | 0/492 | 0/324 | 0/24 | 0 | 0.691 | 0.020 | 0.691 |
| text/twocol | MedAnonymize rules+NER | 1500/1584 (94.7%) | 7 | 95.1% | 87.7% | 0/492 | 0/324 | 0/24 | 0 | 9.382 | 8.711 | 9.382 |
| text/twocol | Presidio repo config | 826/1584 (52.1%) | 7 | 52.4% | 60.2% | 343/492 | 245/324 | 0/24 | 0 | 0.763 | 0.092 | 0.763 |
| text/twocol | Presidio + French recognizers | 1314/1584 (83.0%) | 7 | 83.3% | 68.8% | 343/492 | 245/324 | 0/24 | 0 | 0.742 | 0.071 | 0.742 |
| text/twocol | spaCy fr_core_news_lg | 592/1584 (37.4%) | 7 | 37.5% | 54.2% | 343/492 | 245/324 | 0/24 | 0 | 0.730 | 0.059 | 0.730 |
| text/twocol | Philter stock | 775/1584 (48.9%) | 7 | 49.1% | 54.0% | 349/492 | 229/324 | 0/24 | 0 | 1.238 | 0.566 | 1.238 |
| text/twocol | GLiNER alone | 938/1584 (59.2%) | 7 | 59.5% | 83.4% | 16/492 | 16/324 | 0/24 | 0 | 10.518 | 9.847 | 10.518 |
| text/paged | MedAnonymize rules | 1788/1824 (98.0%) | 4 | 98.2% | 92.3% | 0/492 | 0/324 | 9/24 | 0 | 0.468 | 0.020 | 0.937 |
| text/paged | MedAnonymize rules+NER | 1813/1824 (99.4%) | 4 | 99.6% | 86.7% | 0/492 | 0/324 | 16/24 | 0 | 4.350 | 7.784 | 8.700 |
| text/paged | Presidio repo config | 986/1824 (54.1%) | 4 | 54.2% | 62.8% | 328/492 | 232/324 | 0/24 | 0 | 0.503 | 0.090 | 1.006 |
| text/paged | Presidio + French recognizers | 1550/1824 (85.0%) | 4 | 85.2% | 71.4% | 328/492 | 232/324 | 0/24 | 0 | 0.491 | 0.066 | 0.983 |
| text/paged | spaCy fr_core_news_lg | 650/1824 (35.6%) | 4 | 35.7% | 55.9% | 328/492 | 232/324 | 0/24 | 0 | 0.484 | 0.052 | 0.968 |
| text/paged | Philter stock | 956/1824 (52.4%) | 4 | 52.5% | 56.3% | 338/492 | 218/324 | 0/24 | 0 | 0.726 | 0.537 | 1.453 |
| text/paged | GLiNER alone | 1187/1824 (65.1%) | 4 | 65.2% | 84.0% | 15/492 | 15/324 | 0/24 | 0 | 5.267 | 9.618 | 10.534 |
| scan/letter-clean | MedAnonymize rules | 1515/1584 (95.6%) | 28 | 97.4% | 93.7% | 0/492 | 0/324 | 0/24 | 43 | 3.010 | 0.020 | 3.010 |
| scan/letter-clean | MedAnonymize rules+NER | 1535/1584 (96.9%) | 28 | 98.7% | 88.5% | 0/492 | 0/324 | 3/24 | 43 | 10.603 | 7.613 | 10.603 |
| scan/letter-clean | Presidio repo config | 802/1584 (50.6%) | 28 | 51.5% | 58.5% | 346/492 | 203/324 | 0/24 | 43 | 3.073 | 0.083 | 3.073 |
| scan/letter-clean | Presidio + French recognizers | 1329/1584 (83.9%) | 28 | 85.4% | 68.5% | 346/492 | 203/324 | 0/24 | 43 | 3.059 | 0.069 | 3.059 |
| scan/letter-clean | spaCy fr_core_news_lg | 548/1584 (34.6%) | 28 | 35.2% | 51.5% | 346/492 | 203/324 | 0/24 | 43 | 3.046 | 0.056 | 3.046 |
| scan/letter-clean | Philter stock | 792/1584 (50.0%) | 28 | 50.9% | 54.5% | 324/492 | 204/324 | 0/24 | 43 | 3.541 | 0.551 | 3.541 |
| scan/letter-clean | GLiNER alone | 943/1584 (59.5%) | 28 | 60.6% | 83.2% | 15/492 | 15/324 | 0/24 | 43 | 12.631 | 9.641 | 12.631 |
| scan/letter-office | MedAnonymize rules | 1514/1584 (95.6%) | 28 | 97.3% | 93.6% | 0/492 | 0/324 | 0/24 | 43 | 3.566 | 0.022 | 3.566 |
| scan/letter-office | MedAnonymize rules+NER | 1535/1584 (96.9%) | 28 | 98.7% | 88.3% | 0/492 | 0/324 | 2/24 | 43 | 11.410 | 7.866 | 11.410 |
| scan/letter-office | Presidio repo config | 805/1584 (50.8%) | 28 | 51.7% | 58.6% | 347/492 | 203/324 | 0/24 | 43 | 3.621 | 0.077 | 3.621 |
| scan/letter-office | Presidio + French recognizers | 1333/1584 (84.2%) | 28 | 85.7% | 68.7% | 347/492 | 203/324 | 0/24 | 43 | 3.604 | 0.060 | 3.604 |
| scan/letter-office | spaCy fr_core_news_lg | 549/1584 (34.7%) | 28 | 35.3% | 51.5% | 347/492 | 203/324 | 0/24 | 43 | 3.595 | 0.051 | 3.595 |
| scan/letter-office | Philter stock | 792/1584 (50.0%) | 28 | 50.9% | 54.7% | 324/492 | 204/324 | 0/24 | 43 | 4.055 | 0.511 | 4.055 |
| scan/letter-office | GLiNER alone | 937/1584 (59.2%) | 28 | 60.2% | 83.6% | 15/492 | 15/324 | 0/24 | 43 | 12.807 | 9.263 | 12.807 |
| scan/letter-noisy | MedAnonymize rules | 1454/1584 (91.8%) | 37 | 94.0% | 93.4% | 0/492 | 0/324 | 0/24 | 43 | 4.158 | 0.015 | 4.158 |
| scan/letter-noisy | MedAnonymize rules+NER | 1489/1584 (94.0%) | 37 | 96.3% | 88.3% | 0/492 | 0/324 | 0/24 | 43 | 11.386 | 7.243 | 11.386 |
| scan/letter-noisy | Presidio repo config | 796/1584 (50.3%) | 37 | 51.5% | 58.3% | 338/492 | 194/324 | 0/24 | 43 | 4.205 | 0.062 | 4.205 |
| scan/letter-noisy | Presidio + French recognizers | 1299/1584 (82.0%) | 37 | 84.0% | 68.0% | 338/492 | 194/324 | 0/24 | 43 | 4.201 | 0.058 | 4.201 |
| scan/letter-noisy | spaCy fr_core_news_lg | 547/1584 (34.5%) | 37 | 35.4% | 51.4% | 338/492 | 194/324 | 0/24 | 43 | 4.192 | 0.049 | 4.192 |
| scan/letter-noisy | Philter stock | 780/1584 (49.2%) | 37 | 50.4% | 54.2% | 321/492 | 201/324 | 0/24 | 43 | 4.617 | 0.474 | 4.617 |
| scan/letter-noisy | GLiNER alone | 900/1584 (56.8%) | 37 | 58.2% | 83.4% | 15/492 | 15/324 | 0/24 | 43 | 12.988 | 8.845 | 12.988 |
| scan/letter-fax | MedAnonymize rules | 1101/1584 (69.5%) | 232 | 81.4% | 90.8% | 1/492 | 1/324 | 0/24 | 40 | 3.712 | 0.013 | 3.712 |
| scan/letter-fax | MedAnonymize rules+NER | 1172/1584 (74.0%) | 232 | 86.7% | 84.4% | 1/492 | 1/324 | 0/24 | 40 | 10.510 | 6.812 | 10.510 |
| scan/letter-fax | Presidio repo config | 678/1584 (42.8%) | 232 | 50.1% | 47.8% | 322/492 | 193/324 | 0/24 | 40 | 3.786 | 0.087 | 3.786 |
| scan/letter-fax | Presidio + French recognizers | 995/1584 (62.8%) | 232 | 73.6% | 56.3% | 328/492 | 193/324 | 0/24 | 40 | 3.762 | 0.063 | 3.762 |
| scan/letter-fax | spaCy fr_core_news_lg | 461/1584 (29.1%) | 232 | 34.1% | 40.8% | 322/492 | 193/324 | 0/24 | 40 | 3.752 | 0.053 | 3.752 |
| scan/letter-fax | Philter stock | 672/1584 (42.4%) | 232 | 49.7% | 45.6% | 334/492 | 209/324 | 0/24 | 40 | 4.179 | 0.480 | 4.179 |
| scan/letter-fax | GLiNER alone | 737/1584 (46.5%) | 232 | 54.5% | 80.2% | 15/492 | 15/324 | 0/24 | 40 | 12.663 | 8.964 | 12.663 |
| scan/paged-noisy | MedAnonymize rules | 1728/1824 (94.7%) | 26 | 96.1% | 90.1% | 0/492 | 0/324 | 0/24 | 43 | 2.979 | 0.018 | 5.958 |
| scan/paged-noisy | MedAnonymize rules+NER | 1761/1824 (96.5%) | 26 | 97.9% | 84.9% | 0/492 | 0/324 | 1/24 | 43 | 6.494 | 7.048 | 12.988 |
| scan/paged-noisy | Presidio repo config | 974/1824 (53.4%) | 26 | 54.2% | 59.2% | 352/492 | 208/324 | 0/24 | 43 | 3.008 | 0.076 | 6.016 |
| scan/paged-noisy | Presidio + French recognizers | 1510/1824 (82.8%) | 26 | 84.0% | 68.2% | 352/492 | 208/324 | 0/24 | 43 | 3.003 | 0.067 | 6.007 |
| scan/paged-noisy | spaCy fr_core_news_lg | 625/1824 (34.3%) | 26 | 34.8% | 51.3% | 352/492 | 208/324 | 0/24 | 43 | 2.997 | 0.055 | 5.995 |
| scan/paged-noisy | Philter stock | 940/1824 (51.5%) | 26 | 52.3% | 55.8% | 325/492 | 205/324 | 0/24 | 43 | 3.223 | 0.506 | 6.446 |
| scan/paged-noisy | GLiNER alone | 1101/1824 (60.4%) | 26 | 61.2% | 82.5% | 10/492 | 10/324 | 0/24 | 43 | 7.347 | 8.754 | 14.694 |

### Persons distinguished (rules, text/letter)

Use each gold person's most frequent identifier among fully masked name mentions. Count distinct identifiers per letter, summed over letters; unmatched persons remain in the denominator. NOM and PRENOM with the same index count as one.

Plain: 24/168 (14.3%); numbered: 156/168 (92.9%). Repeated persons with exactly one index: 114/119.
