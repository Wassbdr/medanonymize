# Hard-set comparison

24 fictitious letters per split. Intel(R) Xeon(R) Processor (8 physical / 8 logical CPUs), 31.3 GiB RAM, no GPU; Python 3.11.18; Tesseract tesseract 4.1.1; 5 workers, OMP thread limit 1. Versions: pymupdf 2.2, pymupdf4llm 2.2, pillow 13.0.0, numpy 2.4.6, presidio-analyzer 2.2.365, spacy 3.8.18, fr-core-news-lg 3.8.0, philter-ucsf 1.0.3, gliner 0.2.30, torch 2.15.0+cpu, transformers 4.57.6.
Text font: DejaVu Sans; note font: Times Italic.

Unaligned identifiers count as missed, even when extraction removed them from output. Document coverage means all gold identifiers are covered by detector spans; it does not test the final replacement policy. Timings exclude rendering, alignment and scoring. All keep phrases are counted, and regex traps are also reported separately.

Total run wall time: 1641.0 s. Per-document timings are elapsed under concurrent benchmark load.

To rerun, use `make bench-setup`, install the CPU NER extra, run `medanonymize download-ner`, and then run:

```sh
OMP_THREAD_LIMIT=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m benchmarks.hard --all-systems --jobs 5
```

| External model | Dataset | Micro precision | Micro recall | Micro F1 | Redact | Redact Full |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [eds-pseudo (model card, not run here)](https://huggingface.co/AP-HP/eds-pseudo-public) | AP-HP Pseudo Test Token Scores | 97.0% | 97.8% | 97.4% | 98.8% | 63.1% |

Quoted in the audit; unauthenticated model-card source returned HTTP 401. These are not comparable benchmark measurements.

Presidio uses French spaCy NER and the repository configuration at threshold 0.35; the augmented variant adds contextual identifiers, format rules and commune matching. Philter uses the stock English delta profile with compatibility fixes for inline regex flags and UTF-8. The eight systems receive identical extracted text.

GLiNER alone uses `urchade/gliner_multi_pii-v1` at threshold 0.5, 1024-character windows with 150 characters of overlap, and no clinical or numeric guards. Prompts: person, first name, last name, city, address, date, hospital, organization, profession, url, email, phone number, date of birth, medical record number, ID number, passport number, Social Security Number, postal code, license plate, full address, account number, IBAN.

## Held-out (seed 7919)

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| text/letter | MedAnonymize rules | 1550/1584 (97.9%) | 9 | 98.4% | 93.0% | 0/492 | 0/324 | 7/24 | 0 | 0.503 | 0.012 | 0.503 |
| text/letter | MedAnonymize rules+NER | 1569/1584 (99.1%) | 9 | 99.6% | 87.3% | 0/492 | 0/324 | 11/24 | 0 | 6.643 | 6.152 | 6.643 |
| text/letter | MedAnonymize rules+tagger | 1572/1584 (99.2%) | 9 | 99.8% | 92.1% | 0/492 | 0/324 | 12/24 | 0 | 2.860 | 2.369 | 2.860 |
| text/letter | Presidio repo config | 791/1584 (49.9%) | 9 | 50.2% | 61.7% | 333/492 | 237/324 | 0/24 | 0 | 0.551 | 0.061 | 0.551 |
| text/letter | Presidio + French recognizers | 1342/1584 (84.7%) | 9 | 85.2% | 71.2% | 333/492 | 237/324 | 0/24 | 0 | 0.538 | 0.047 | 0.538 |
| text/letter | spaCy fr_core_news_lg | 530/1584 (33.5%) | 9 | 33.7% | 54.5% | 333/492 | 237/324 | 0/24 | 0 | 0.530 | 0.039 | 0.530 |
| text/letter | Philter stock | 800/1584 (50.5%) | 9 | 50.8% | 54.7% | 340/492 | 220/324 | 0/24 | 0 | 0.895 | 0.404 | 0.895 |
| text/letter | GLiNER alone | 976/1584 (61.6%) | 9 | 62.0% | 84.9% | 11/492 | 11/324 | 0/24 | 0 | 8.054 | 7.563 | 8.054 |
| text/twocol | MedAnonymize rules | 1465/1584 (92.5%) | 4 | 92.7% | 92.3% | 0/492 | 0/324 | 0/24 | 0 | 0.490 | 0.012 | 0.490 |
| text/twocol | MedAnonymize rules+NER | 1504/1584 (94.9%) | 4 | 95.2% | 86.0% | 0/492 | 0/324 | 0/24 | 0 | 6.922 | 6.444 | 6.922 |
| text/twocol | MedAnonymize rules+tagger | 1539/1584 (97.2%) | 4 | 97.4% | 90.9% | 0/492 | 0/324 | 0/24 | 0 | 2.783 | 2.305 | 2.783 |
| text/twocol | Presidio repo config | 788/1584 (49.7%) | 4 | 49.9% | 59.2% | 343/492 | 246/324 | 0/24 | 0 | 0.538 | 0.060 | 0.538 |
| text/twocol | Presidio + French recognizers | 1294/1584 (81.7%) | 4 | 81.9% | 68.4% | 343/492 | 246/324 | 0/24 | 0 | 0.531 | 0.054 | 0.531 |
| text/twocol | spaCy fr_core_news_lg | 565/1584 (35.7%) | 4 | 35.8% | 53.0% | 343/492 | 246/324 | 0/24 | 0 | 0.520 | 0.043 | 0.520 |
| text/twocol | Philter stock | 763/1584 (48.2%) | 4 | 48.3% | 53.1% | 352/492 | 232/324 | 0/24 | 0 | 0.900 | 0.422 | 0.900 |
| text/twocol | GLiNER alone | 952/1584 (60.1%) | 4 | 60.3% | 83.7% | 13/492 | 13/324 | 0/24 | 0 | 7.854 | 7.376 | 7.854 |
| text/paged | MedAnonymize rules | 1798/1824 (98.6%) | 1 | 98.6% | 91.1% | 0/492 | 0/324 | 9/24 | 0 | 0.333 | 0.013 | 0.666 |
| text/paged | MedAnonymize rules+NER | 1820/1824 (99.8%) | 1 | 99.8% | 85.5% | 0/492 | 0/324 | 20/24 | 0 | 2.830 | 5.007 | 5.660 |
| text/paged | MedAnonymize rules+tagger | 1823/1824 (99.9%) | 1 | 100.0% | 90.3% | 0/492 | 0/324 | 23/24 | 0 | 1.409 | 2.165 | 2.818 |
| text/paged | Presidio repo config | 983/1824 (53.9%) | 1 | 53.9% | 62.1% | 341/492 | 245/324 | 0/24 | 0 | 0.355 | 0.057 | 0.709 |
| text/paged | Presidio + French recognizers | 1543/1824 (84.6%) | 1 | 84.6% | 70.8% | 341/492 | 245/324 | 0/24 | 0 | 0.351 | 0.049 | 0.702 |
| text/paged | spaCy fr_core_news_lg | 652/1824 (35.7%) | 1 | 35.8% | 55.2% | 341/492 | 245/324 | 0/24 | 0 | 0.347 | 0.042 | 0.695 |
| text/paged | Philter stock | 947/1824 (51.9%) | 1 | 51.9% | 55.3% | 350/492 | 230/324 | 0/24 | 0 | 0.533 | 0.413 | 1.066 |
| text/paged | GLiNER alone | 1217/1824 (66.7%) | 1 | 66.8% | 85.0% | 14/492 | 14/324 | 0/24 | 0 | 3.756 | 6.858 | 7.511 |
| scan/letter-clean | MedAnonymize rules | 1521/1584 (96.0%) | 27 | 97.7% | 92.4% | 0/492 | 0/324 | 3/24 | 41 | 2.344 | 0.014 | 2.344 |
| scan/letter-clean | MedAnonymize rules+NER | 1540/1584 (97.2%) | 27 | 98.9% | 86.9% | 0/492 | 0/324 | 4/24 | 41 | 8.396 | 6.066 | 8.396 |
| scan/letter-clean | MedAnonymize rules+tagger | 1550/1584 (97.9%) | 27 | 99.6% | 91.2% | 0/492 | 0/324 | 6/24 | 41 | 4.558 | 2.228 | 4.558 |
| scan/letter-clean | Presidio repo config | 787/1584 (49.7%) | 27 | 50.5% | 58.0% | 352/492 | 208/324 | 0/24 | 41 | 2.382 | 0.052 | 2.382 |
| scan/letter-clean | Presidio + French recognizers | 1332/1584 (84.1%) | 27 | 85.5% | 68.5% | 352/492 | 208/324 | 0/24 | 41 | 2.380 | 0.050 | 2.380 |
| scan/letter-clean | spaCy fr_core_news_lg | 529/1584 (33.4%) | 27 | 34.0% | 50.5% | 352/492 | 208/324 | 0/24 | 41 | 2.372 | 0.042 | 2.372 |
| scan/letter-clean | Philter stock | 789/1584 (49.8%) | 27 | 50.7% | 54.0% | 323/492 | 203/324 | 0/24 | 41 | 2.733 | 0.403 | 2.733 |
| scan/letter-clean | GLiNER alone | 966/1584 (61.0%) | 27 | 62.0% | 82.8% | 11/492 | 11/324 | 0/24 | 41 | 9.683 | 7.353 | 9.683 |
| scan/letter-office | MedAnonymize rules | 1524/1584 (96.2%) | 28 | 97.9% | 92.4% | 0/492 | 0/324 | 3/24 | 41 | 2.603 | 0.014 | 2.603 |
| scan/letter-office | MedAnonymize rules+NER | 1539/1584 (97.2%) | 28 | 98.9% | 87.0% | 0/492 | 0/324 | 3/24 | 41 | 8.393 | 5.803 | 8.393 |
| scan/letter-office | MedAnonymize rules+tagger | 1548/1584 (97.7%) | 28 | 99.5% | 91.1% | 0/492 | 0/324 | 5/24 | 41 | 4.834 | 2.244 | 4.834 |
| scan/letter-office | Presidio repo config | 787/1584 (49.7%) | 28 | 50.6% | 58.0% | 352/492 | 208/324 | 0/24 | 41 | 2.641 | 0.051 | 2.641 |
| scan/letter-office | Presidio + French recognizers | 1335/1584 (84.3%) | 28 | 85.8% | 68.6% | 352/492 | 208/324 | 0/24 | 41 | 2.636 | 0.046 | 2.636 |
| scan/letter-office | spaCy fr_core_news_lg | 529/1584 (33.4%) | 28 | 34.0% | 50.5% | 352/492 | 208/324 | 0/24 | 41 | 2.628 | 0.039 | 2.628 |
| scan/letter-office | Philter stock | 789/1584 (49.8%) | 28 | 50.7% | 54.0% | 323/492 | 203/324 | 0/24 | 41 | 2.987 | 0.397 | 2.987 |
| scan/letter-office | GLiNER alone | 958/1584 (60.5%) | 28 | 61.6% | 83.1% | 11/492 | 11/324 | 0/24 | 41 | 9.751 | 7.161 | 9.751 |
| scan/letter-noisy | MedAnonymize rules | 1430/1584 (90.3%) | 54 | 93.5% | 91.7% | 0/492 | 0/324 | 0/24 | 44 | 3.435 | 0.014 | 3.435 |
| scan/letter-noisy | MedAnonymize rules+NER | 1464/1584 (92.4%) | 54 | 95.7% | 86.2% | 0/492 | 0/324 | 1/24 | 44 | 9.254 | 5.833 | 9.254 |
| scan/letter-noisy | MedAnonymize rules+tagger | 1508/1584 (95.2%) | 54 | 98.6% | 90.7% | 0/492 | 0/324 | 4/24 | 44 | 5.552 | 2.131 | 5.552 |
| scan/letter-noisy | Presidio repo config | 779/1584 (49.2%) | 54 | 50.9% | 56.7% | 344/492 | 200/324 | 0/24 | 44 | 3.482 | 0.061 | 3.482 |
| scan/letter-noisy | Presidio + French recognizers | 1285/1584 (81.1%) | 54 | 84.0% | 67.1% | 344/492 | 200/324 | 0/24 | 44 | 3.474 | 0.053 | 3.474 |
| scan/letter-noisy | spaCy fr_core_news_lg | 531/1584 (33.5%) | 54 | 34.7% | 49.5% | 344/492 | 200/324 | 0/24 | 44 | 3.462 | 0.041 | 3.462 |
| scan/letter-noisy | Philter stock | 758/1584 (47.9%) | 54 | 49.5% | 53.1% | 323/492 | 203/324 | 0/24 | 44 | 3.802 | 0.381 | 3.802 |
| scan/letter-noisy | GLiNER alone | 921/1584 (58.1%) | 54 | 60.2% | 83.1% | 10/492 | 10/324 | 0/24 | 44 | 10.329 | 6.908 | 10.329 |
| scan/letter-fax | MedAnonymize rules | 1151/1584 (72.7%) | 259 | 86.9% | 88.2% | 0/492 | 0/324 | 0/24 | 46 | 2.959 | 0.013 | 2.959 |
| scan/letter-fax | MedAnonymize rules+NER | 1190/1584 (75.1%) | 259 | 89.8% | 82.2% | 0/492 | 0/324 | 0/24 | 46 | 8.239 | 5.293 | 8.239 |
| scan/letter-fax | MedAnonymize rules+tagger | 1277/1584 (80.6%) | 259 | 96.4% | 78.7% | 2/492 | 0/324 | 0/24 | 46 | 5.131 | 2.185 | 5.131 |
| scan/letter-fax | Presidio repo config | 686/1584 (43.3%) | 259 | 51.8% | 46.9% | 327/492 | 194/324 | 0/24 | 46 | 3.019 | 0.072 | 3.019 |
| scan/letter-fax | Presidio + French recognizers | 990/1584 (62.5%) | 259 | 74.7% | 55.7% | 332/492 | 194/324 | 0/24 | 46 | 2.994 | 0.048 | 2.994 |
| scan/letter-fax | spaCy fr_core_news_lg | 477/1584 (30.1%) | 259 | 36.0% | 40.2% | 327/492 | 194/324 | 0/24 | 46 | 2.987 | 0.040 | 2.987 |
| scan/letter-fax | Philter stock | 674/1584 (42.6%) | 259 | 50.9% | 44.8% | 329/492 | 204/324 | 0/24 | 46 | 3.322 | 0.375 | 3.322 |
| scan/letter-fax | GLiNER alone | 774/1584 (48.9%) | 259 | 58.4% | 78.9% | 9/492 | 9/324 | 0/24 | 46 | 10.094 | 7.147 | 10.094 |
| scan/paged-noisy | MedAnonymize rules | 1744/1824 (95.6%) | 24 | 96.9% | 89.0% | 0/492 | 0/324 | 1/24 | 40 | 2.405 | 0.015 | 4.809 |
| scan/paged-noisy | MedAnonymize rules+NER | 1766/1824 (96.8%) | 24 | 98.1% | 83.9% | 0/492 | 0/324 | 2/24 | 40 | 4.629 | 4.463 | 9.258 |
| scan/paged-noisy | MedAnonymize rules+tagger | 1784/1824 (97.8%) | 24 | 99.1% | 88.0% | 0/492 | 0/324 | 4/24 | 40 | 3.439 | 2.083 | 6.878 |
| scan/paged-noisy | Presidio repo config | 985/1824 (54.0%) | 24 | 54.7% | 59.6% | 353/492 | 210/324 | 0/24 | 40 | 2.426 | 0.057 | 4.852 |
| scan/paged-noisy | Presidio + French recognizers | 1516/1824 (83.1%) | 24 | 84.2% | 68.4% | 353/492 | 210/324 | 0/24 | 40 | 2.423 | 0.051 | 4.846 |
| scan/paged-noisy | spaCy fr_core_news_lg | 631/1824 (34.6%) | 24 | 35.1% | 51.6% | 353/492 | 210/324 | 0/24 | 40 | 2.420 | 0.045 | 4.839 |
| scan/paged-noisy | Philter stock | 933/1824 (51.2%) | 24 | 51.8% | 55.5% | 323/492 | 203/324 | 0/24 | 40 | 2.591 | 0.387 | 5.181 |
| scan/paged-noisy | GLiNER alone | 1150/1824 (63.0%) | 24 | 63.9% | 83.4% | 6/492 | 6/324 | 0/24 | 40 | 5.034 | 5.274 | 10.069 |

### Identifier recall by category: text/letter

| Category | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/letter: MedAnonymize rules+tagger | text/letter: Presidio repo config | text/letter: Presidio + French recognizers | text/letter: spaCy fr_core_news_lg | text/letter: Philter stock | text/letter: GLiNER alone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| addr_full | 29/29 | 29/29 | 29/29 | 3/29 | 29/29 | 3/29 | 10/29 | 10/29 |
| addr_partial | 43/43 | 43/43 | 43/43 | 12/43 | 12/43 | 12/43 | 3/43 | 29/43 |
| age89 | 12/12 | 12/12 | 12/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 |
| city_cue | 35/36 | 36/36 | 36/36 | 28/36 | 36/36 | 28/36 | 13/36 | 36/36 |
| city_nocue | 60/60 | 60/60 | 60/60 | 58/60 | 58/60 | 58/60 | 29/60 | 55/60 |
| city_word | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 15/24 | 24/24 |
| date_birth | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 1/24 | 24/24 | 24/24 |
| date_full | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 10/120 | 120/120 | 74/120 |
| date_prose | 168/168 | 168/168 | 168/168 | 0/168 | 168/168 | 0/168 | 53/168 | 39/168 |
| hospital | 48/48 | 48/48 | 48/48 | 15/48 | 15/48 | 15/48 | 2/48 | 37/48 |
| hospital_nocue | 24/24 | 24/24 | 24/24 | 8/24 | 8/24 | 8/24 | 8/24 | 15/24 |
| id_rare | 192/192 | 192/192 | 192/192 | 47/192 | 192/192 | 47/192 | 138/192 | 114/192 |
| id_std | 72/72 | 72/72 | 72/72 | 25/72 | 72/72 | 0/72 | 48/72 | 8/72 |
| mail | 48/48 | 48/48 | 48/48 | 2/48 | 48/48 | 2/48 | 37/48 | 47/48 |
| mail_obfuscated | 7/7 | 7/7 | 7/7 | 0/7 | 7/7 | 0/7 | 0/7 | 7/7 |
| name_common_word | 26/26 | 26/26 | 26/26 | 21/26 | 25/26 | 21/26 | 21/26 | 21/26 |
| name_compound | 19/26 | 25/26 | 26/26 | 14/26 | 20/26 | 14/26 | 12/26 | 23/26 |
| name_cue | 54/55 | 55/55 | 55/55 | 43/55 | 52/55 | 43/55 | 34/55 | 54/55 |
| name_disease | 26/26 | 26/26 | 26/26 | 23/26 | 26/26 | 23/26 | 20/26 | 21/26 |
| name_initials | 83/96 (9 unaligned) | 84/96 (9 unaligned) | 84/96 (9 unaligned) | 61/96 (9 unaligned) | 61/96 (9 unaligned) | 61/96 (9 unaligned) | 26/96 (9 unaligned) | 46/96 (9 unaligned) |
| name_lower | 14/14 | 14/14 | 14/14 | 3/14 | 3/14 | 3/14 | 4/14 | 5/14 |
| name_nocue | 170/182 | 180/182 | 182/182 | 121/182 | 121/182 | 121/182 | 105/182 | 147/182 |
| name_rare | 25/25 | 25/25 | 25/25 | 23/25 | 25/25 | 23/25 | 18/25 | 19/25 |
| name_upper | 13/13 | 13/13 | 13/13 | 0/13 | 11/13 | 0/13 | 2/13 | 13/13 |
| profession | 24/24 | 24/24 | 24/24 | 0/24 | 0/24 | 0/24 | 0/24 | 6/24 |
| tel | 113/113 | 113/113 | 113/113 | 105/113 | 113/113 | 2/113 | 29/113 | 71/113 |
| tel_short | 24/24 | 24/24 | 24/24 | 0/24 | 24/24 | 0/24 | 0/24 | 2/24 |
| url | 24/24 | 24/24 | 24/24 | 6/24 | 24/24 | 6/24 | 0/24 | 19/24 |
| zip | 29/29 | 29/29 | 29/29 | 5/29 | 24/29 | 5/29 | 29/29 | 10/29 |

### Identifier recall by category: scan/letter-office

| Category | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules+tagger | scan/letter-office: Presidio repo config | scan/letter-office: Presidio + French recognizers | scan/letter-office: spaCy fr_core_news_lg | scan/letter-office: Philter stock | scan/letter-office: GLiNER alone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| addr_full | 29/29 | 29/29 | 29/29 | 3/29 | 29/29 | 3/29 | 10/29 | 12/29 |
| addr_partial | 43/43 | 43/43 | 43/43 | 11/43 | 11/43 | 11/43 | 3/43 | 30/43 |
| age89 | 10/12 | 10/12 | 12/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 |
| city_cue | 36/36 | 36/36 | 36/36 | 28/36 | 35/36 | 28/36 | 13/36 | 36/36 |
| city_nocue | 60/60 | 60/60 | 60/60 | 58/60 | 58/60 | 58/60 | 29/60 | 54/60 |
| city_word | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 15/24 | 24/24 |
| date_birth | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 0/24 | 24/24 | 24/24 |
| date_full | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 0/120 (14 unaligned) | 106/120 (14 unaligned) | 73/120 (14 unaligned) |
| date_prose | 168/168 | 168/168 | 168/168 | 0/168 | 168/168 | 0/168 | 53/168 | 40/168 |
| hospital | 48/48 | 48/48 | 48/48 | 15/48 | 15/48 | 15/48 | 2/48 | 37/48 |
| hospital_nocue | 24/24 | 24/24 | 24/24 | 8/24 | 8/24 | 8/24 | 8/24 | 14/24 |
| id_rare | 191/192 | 191/192 | 191/192 | 48/192 | 190/192 | 48/192 | 141/192 | 104/192 |
| id_std | 72/72 | 72/72 | 72/72 | 25/72 | 72/72 | 0/72 | 48/72 | 9/72 |
| mail | 48/48 | 48/48 | 48/48 | 0/48 | 48/48 | 0/48 | 37/48 | 47/48 |
| mail_obfuscated | 7/7 | 7/7 | 7/7 | 0/7 | 7/7 | 0/7 | 0/7 | 7/7 |
| name_common_word | 26/26 | 26/26 | 26/26 | 22/26 | 26/26 | 22/26 | 21/26 | 24/26 |
| name_compound | 21/26 | 25/26 | 26/26 | 15/26 | 20/26 | 15/26 | 11/26 | 23/26 |
| name_cue | 54/55 | 55/55 | 55/55 | 46/55 | 52/55 | 46/55 | 34/55 | 54/55 |
| name_disease | 26/26 | 26/26 | 26/26 | 24/26 | 26/26 | 24/26 | 19/26 | 24/26 |
| name_initials | 73/96 (14 unaligned) | 74/96 (14 unaligned) | 75/96 (14 unaligned) | 55/96 (14 unaligned) | 55/96 (14 unaligned) | 55/96 (14 unaligned) | 26/96 (14 unaligned) | 39/96 (14 unaligned) |
| name_lower | 14/14 | 14/14 | 14/14 | 3/14 | 3/14 | 3/14 | 4/14 | 5/14 |
| name_nocue | 168/182 | 177/182 | 182/182 | 139/182 | 139/182 | 139/182 | 106/182 | 136/182 |
| name_rare | 25/25 | 25/25 | 25/25 | 23/25 | 25/25 | 23/25 | 19/25 | 22/25 |
| name_upper | 13/13 | 13/13 | 13/13 | 0/13 | 11/13 | 0/13 | 2/13 | 13/13 |
| profession | 24/24 | 24/24 | 24/24 | 0/24 | 0/24 | 0/24 | 0/24 | 6/24 |
| tel | 113/113 | 113/113 | 113/113 | 105/113 | 112/113 | 2/113 | 29/113 | 70/113 |
| tel_short | 24/24 | 24/24 | 24/24 | 0/24 | 24/24 | 0/24 | 0/24 | 2/24 |
| url | 24/24 | 24/24 | 24/24 | 0/24 | 24/24 | 0/24 | 0/24 | 17/24 |
| zip | 29/29 | 29/29 | 29/29 | 5/29 | 23/29 | 5/29 | 29/29 | 12/29 |

### Persons distinguished (rules, text/letter)

Use each gold person's most frequent identifier among fully masked name mentions. Count distinct identifiers per letter, summed over letters; unmatched persons remain in the denominator. NOM and PRENOM with the same index count as one.

Plain: 24/168 (14.3%); numbered: 161/168 (95.8%). Repeated persons with exactly one index: 90/121.

## Dev (seed 7001)

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| text/letter | MedAnonymize rules | 1546/1584 (97.6%) | 9 | 98.2% | 93.4% | 0/492 | 0/324 | 7/24 | 0 | 0.509 | 0.012 | 0.509 |
| text/letter | MedAnonymize rules+NER | 1563/1584 (98.7%) | 9 | 99.2% | 87.2% | 0/492 | 0/324 | 9/24 | 0 | 6.315 | 5.819 | 6.315 |
| text/letter | MedAnonymize rules+tagger | 1570/1584 (99.1%) | 9 | 99.7% | 92.5% | 0/492 | 0/324 | 10/24 | 0 | 2.692 | 2.195 | 2.692 |
| text/letter | Presidio repo config | 802/1584 (50.6%) | 9 | 50.9% | 61.9% | 322/492 | 226/324 | 0/24 | 0 | 0.558 | 0.062 | 0.558 |
| text/letter | Presidio + French recognizers | 1341/1584 (84.7%) | 9 | 85.1% | 71.2% | 322/492 | 226/324 | 0/24 | 0 | 0.545 | 0.049 | 0.545 |
| text/letter | spaCy fr_core_news_lg | 536/1584 (33.8%) | 9 | 34.0% | 54.8% | 322/492 | 226/324 | 0/24 | 0 | 0.535 | 0.039 | 0.535 |
| text/letter | Philter stock | 808/1584 (51.0%) | 9 | 51.3% | 55.5% | 334/492 | 214/324 | 0/24 | 0 | 0.918 | 0.422 | 0.918 |
| text/letter | GLiNER alone | 952/1584 (60.1%) | 9 | 60.4% | 84.0% | 17/492 | 17/324 | 0/24 | 0 | 7.711 | 7.215 | 7.711 |
| text/twocol | MedAnonymize rules | 1468/1584 (92.7%) | 7 | 93.1% | 92.8% | 0/492 | 0/324 | 0/24 | 0 | 0.514 | 0.017 | 0.514 |
| text/twocol | MedAnonymize rules+NER | 1502/1584 (94.8%) | 7 | 95.2% | 86.8% | 0/492 | 0/324 | 0/24 | 0 | 6.821 | 6.324 | 6.821 |
| text/twocol | MedAnonymize rules+tagger | 1532/1584 (96.7%) | 7 | 97.1% | 91.6% | 0/492 | 0/324 | 0/24 | 0 | 2.842 | 2.345 | 2.842 |
| text/twocol | Presidio repo config | 826/1584 (52.1%) | 7 | 52.4% | 60.2% | 343/492 | 245/324 | 0/24 | 0 | 0.568 | 0.071 | 0.568 |
| text/twocol | Presidio + French recognizers | 1314/1584 (83.0%) | 7 | 83.3% | 68.8% | 343/492 | 245/324 | 0/24 | 0 | 0.551 | 0.054 | 0.551 |
| text/twocol | spaCy fr_core_news_lg | 592/1584 (37.4%) | 7 | 37.5% | 54.2% | 343/492 | 245/324 | 0/24 | 0 | 0.544 | 0.047 | 0.544 |
| text/twocol | Philter stock | 775/1584 (48.9%) | 7 | 49.1% | 54.0% | 349/492 | 229/324 | 0/24 | 0 | 0.916 | 0.419 | 0.916 |
| text/twocol | GLiNER alone | 938/1584 (59.2%) | 7 | 59.5% | 83.4% | 16/492 | 16/324 | 0/24 | 0 | 8.051 | 7.554 | 8.051 |
| text/paged | MedAnonymize rules | 1791/1824 (98.2%) | 4 | 98.4% | 91.4% | 0/492 | 0/324 | 10/24 | 0 | 0.356 | 0.020 | 0.711 |
| text/paged | MedAnonymize rules+NER | 1812/1824 (99.3%) | 4 | 99.6% | 85.8% | 0/492 | 0/324 | 14/24 | 0 | 3.013 | 5.335 | 6.026 |
| text/paged | MedAnonymize rules+tagger | 1818/1824 (99.7%) | 4 | 99.9% | 90.5% | 0/492 | 0/324 | 18/24 | 0 | 1.481 | 2.270 | 2.961 |
| text/paged | Presidio repo config | 986/1824 (54.1%) | 4 | 54.2% | 62.8% | 328/492 | 232/324 | 0/24 | 0 | 0.381 | 0.070 | 0.762 |
| text/paged | Presidio + French recognizers | 1550/1824 (85.0%) | 4 | 85.2% | 71.4% | 328/492 | 232/324 | 0/24 | 0 | 0.372 | 0.052 | 0.743 |
| text/paged | spaCy fr_core_news_lg | 650/1824 (35.6%) | 4 | 35.7% | 55.9% | 328/492 | 232/324 | 0/24 | 0 | 0.368 | 0.044 | 0.735 |
| text/paged | Philter stock | 956/1824 (52.4%) | 4 | 52.5% | 56.3% | 338/492 | 218/324 | 0/24 | 0 | 0.562 | 0.433 | 1.125 |
| text/paged | GLiNER alone | 1187/1824 (65.1%) | 4 | 65.2% | 84.0% | 15/492 | 15/324 | 0/24 | 0 | 3.872 | 7.053 | 7.745 |
| scan/letter-clean | MedAnonymize rules | 1517/1584 (95.8%) | 28 | 97.5% | 92.6% | 0/492 | 0/324 | 0/24 | 43 | 2.415 | 0.019 | 2.415 |
| scan/letter-clean | MedAnonymize rules+NER | 1533/1584 (96.8%) | 28 | 98.5% | 87.6% | 0/492 | 0/324 | 3/24 | 43 | 7.850 | 5.455 | 7.850 |
| scan/letter-clean | MedAnonymize rules+tagger | 1547/1584 (97.7%) | 28 | 99.4% | 91.7% | 0/492 | 0/324 | 3/24 | 43 | 4.664 | 2.269 | 4.664 |
| scan/letter-clean | Presidio repo config | 802/1584 (50.6%) | 28 | 51.5% | 58.5% | 346/492 | 203/324 | 0/24 | 43 | 2.467 | 0.071 | 2.467 |
| scan/letter-clean | Presidio + French recognizers | 1329/1584 (83.9%) | 28 | 85.4% | 68.5% | 346/492 | 203/324 | 0/24 | 43 | 2.449 | 0.053 | 2.449 |
| scan/letter-clean | spaCy fr_core_news_lg | 548/1584 (34.6%) | 28 | 35.2% | 51.5% | 346/492 | 203/324 | 0/24 | 43 | 2.439 | 0.044 | 2.439 |
| scan/letter-clean | Philter stock | 792/1584 (50.0%) | 28 | 50.9% | 54.5% | 324/492 | 204/324 | 0/24 | 43 | 2.842 | 0.447 | 2.842 |
| scan/letter-clean | GLiNER alone | 943/1584 (59.5%) | 28 | 60.6% | 83.2% | 15/492 | 15/324 | 0/24 | 43 | 9.365 | 6.969 | 9.365 |
| scan/letter-office | MedAnonymize rules | 1516/1584 (95.7%) | 28 | 97.4% | 92.6% | 0/492 | 0/324 | 0/24 | 43 | 2.609 | 0.020 | 2.609 |
| scan/letter-office | MedAnonymize rules+NER | 1533/1584 (96.8%) | 28 | 98.5% | 87.4% | 0/492 | 0/324 | 2/24 | 43 | 7.967 | 5.379 | 7.967 |
| scan/letter-office | MedAnonymize rules+tagger | 1547/1584 (97.7%) | 28 | 99.4% | 91.9% | 0/492 | 0/324 | 3/24 | 43 | 4.910 | 2.321 | 4.910 |
| scan/letter-office | Presidio repo config | 805/1584 (50.8%) | 28 | 51.7% | 58.6% | 347/492 | 203/324 | 0/24 | 43 | 2.657 | 0.069 | 2.657 |
| scan/letter-office | Presidio + French recognizers | 1333/1584 (84.2%) | 28 | 85.7% | 68.7% | 347/492 | 203/324 | 0/24 | 43 | 2.644 | 0.056 | 2.644 |
| scan/letter-office | spaCy fr_core_news_lg | 549/1584 (34.7%) | 28 | 35.3% | 51.5% | 347/492 | 203/324 | 0/24 | 43 | 2.633 | 0.045 | 2.633 |
| scan/letter-office | Philter stock | 792/1584 (50.0%) | 28 | 50.9% | 54.7% | 324/492 | 204/324 | 0/24 | 43 | 3.001 | 0.412 | 3.001 |
| scan/letter-office | GLiNER alone | 937/1584 (59.2%) | 28 | 60.2% | 83.6% | 15/492 | 15/324 | 0/24 | 43 | 8.939 | 6.350 | 8.939 |
| scan/letter-noisy | MedAnonymize rules | 1467/1584 (92.6%) | 37 | 94.8% | 92.4% | 0/492 | 0/324 | 0/24 | 43 | 3.467 | 0.014 | 3.467 |
| scan/letter-noisy | MedAnonymize rules+NER | 1495/1584 (94.4%) | 37 | 96.6% | 87.4% | 0/492 | 0/324 | 0/24 | 43 | 9.529 | 6.075 | 9.529 |
| scan/letter-noisy | MedAnonymize rules+tagger | 1531/1584 (96.7%) | 37 | 99.0% | 91.8% | 0/492 | 0/324 | 0/24 | 43 | 5.669 | 2.215 | 5.669 |
| scan/letter-noisy | Presidio repo config | 796/1584 (50.3%) | 37 | 51.5% | 58.3% | 338/492 | 194/324 | 0/24 | 43 | 3.503 | 0.050 | 3.503 |
| scan/letter-noisy | Presidio + French recognizers | 1299/1584 (82.0%) | 37 | 84.0% | 68.0% | 338/492 | 194/324 | 0/24 | 43 | 3.503 | 0.049 | 3.503 |
| scan/letter-noisy | spaCy fr_core_news_lg | 547/1584 (34.5%) | 37 | 35.4% | 51.4% | 338/492 | 194/324 | 0/24 | 43 | 3.494 | 0.041 | 3.494 |
| scan/letter-noisy | Philter stock | 780/1584 (49.2%) | 37 | 50.4% | 54.2% | 321/492 | 201/324 | 0/24 | 43 | 3.821 | 0.368 | 3.821 |
| scan/letter-noisy | GLiNER alone | 900/1584 (56.8%) | 37 | 58.2% | 83.4% | 15/492 | 15/324 | 0/24 | 43 | 10.979 | 7.526 | 10.979 |
| scan/letter-fax | MedAnonymize rules | 1160/1584 (73.2%) | 232 | 85.8% | 89.5% | 0/492 | 0/324 | 0/24 | 40 | 3.087 | 0.015 | 3.087 |
| scan/letter-fax | MedAnonymize rules+NER | 1218/1584 (76.9%) | 232 | 90.1% | 83.7% | 0/492 | 0/324 | 0/24 | 40 | 8.422 | 5.349 | 8.422 |
| scan/letter-fax | MedAnonymize rules+tagger | 1308/1584 (82.6%) | 232 | 96.7% | 79.4% | 0/492 | 0/324 | 0/24 | 40 | 5.317 | 2.244 | 5.317 |
| scan/letter-fax | Presidio repo config | 678/1584 (42.8%) | 232 | 50.1% | 47.8% | 322/492 | 193/324 | 0/24 | 40 | 3.144 | 0.071 | 3.144 |
| scan/letter-fax | Presidio + French recognizers | 995/1584 (62.8%) | 232 | 73.6% | 56.3% | 328/492 | 193/324 | 0/24 | 40 | 3.123 | 0.051 | 3.123 |
| scan/letter-fax | spaCy fr_core_news_lg | 461/1584 (29.1%) | 232 | 34.1% | 40.8% | 322/492 | 193/324 | 0/24 | 40 | 3.115 | 0.042 | 3.115 |
| scan/letter-fax | Philter stock | 672/1584 (42.4%) | 232 | 49.7% | 45.6% | 334/492 | 209/324 | 0/24 | 40 | 3.466 | 0.394 | 3.466 |
| scan/letter-fax | GLiNER alone | 737/1584 (46.5%) | 232 | 54.5% | 80.2% | 15/492 | 15/324 | 0/24 | 40 | 9.754 | 6.682 | 9.754 |
| scan/paged-noisy | MedAnonymize rules | 1736/1824 (95.2%) | 26 | 96.6% | 89.2% | 0/492 | 0/324 | 0/24 | 43 | 2.612 | 0.016 | 5.224 |
| scan/paged-noisy | MedAnonymize rules+NER | 1763/1824 (96.7%) | 26 | 98.1% | 84.2% | 0/492 | 0/324 | 1/24 | 43 | 5.285 | 5.362 | 10.570 |
| scan/paged-noisy | MedAnonymize rules+tagger | 1785/1824 (97.9%) | 26 | 99.3% | 88.1% | 0/492 | 0/324 | 2/24 | 43 | 3.765 | 2.322 | 7.530 |
| scan/paged-noisy | Presidio repo config | 974/1824 (53.4%) | 26 | 54.2% | 59.2% | 352/492 | 208/324 | 0/24 | 43 | 2.637 | 0.066 | 5.273 |
| scan/paged-noisy | Presidio + French recognizers | 1510/1824 (82.8%) | 26 | 84.0% | 68.2% | 352/492 | 208/324 | 0/24 | 43 | 2.634 | 0.060 | 5.267 |
| scan/paged-noisy | spaCy fr_core_news_lg | 625/1824 (34.3%) | 26 | 34.8% | 51.3% | 352/492 | 208/324 | 0/24 | 43 | 2.629 | 0.051 | 5.259 |
| scan/paged-noisy | Philter stock | 940/1824 (51.5%) | 26 | 52.3% | 55.8% | 325/492 | 205/324 | 0/24 | 43 | 2.834 | 0.460 | 5.667 |
| scan/paged-noisy | GLiNER alone | 1101/1824 (60.4%) | 26 | 61.2% | 82.5% | 10/492 | 10/324 | 0/24 | 43 | 6.291 | 7.374 | 12.581 |

### Persons distinguished (rules, text/letter)

Use each gold person's most frequent identifier among fully masked name mentions. Count distinct identifiers per letter, summed over letters; unmatched persons remain in the denominator. NOM and PRENOM with the same index count as one.

Plain: 24/168 (14.3%); numbered: 156/168 (92.9%). Repeated persons with exactly one index: 94/118.
