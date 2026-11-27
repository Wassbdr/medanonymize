# Hard-set comparison

24 fictitious letters per split. Intel(R) Xeon(R) Processor (8 physical / 8 logical CPUs), 31.3 GiB RAM, no GPU; Python 3.11.18; Tesseract tesseract 4.1.1; 5 workers, OMP thread limit 1. Versions: pymupdf 2.2, pymupdf4llm 2.2, pillow 13.0.0, numpy 2.4.6, presidio-analyzer 2.2.365, spacy 3.8.18, fr-core-news-lg 3.8.0, philter-ucsf 1.0.3, gliner 0.2.30, torch 2.15.0+cpu, transformers 4.57.6.
Text font: DejaVu Sans; note font: Times Italic.

Unaligned identifiers count as missed, even when extraction removed them from output. Document coverage means all gold identifiers are covered by detector spans; it does not test the final replacement policy. Timings exclude rendering, alignment and scoring. All keep phrases are counted, and regex traps are also reported separately.

Total run wall time: 1645.8 s. Per-document timings are elapsed under concurrent benchmark load.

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

Dev text/letter prompt and chunk check: the old 11-prompt set scored 685/1584 (43.2%; 7/492 keep touched); the full set scored 952/1584 (60.1%; 17/492 keep touched); the full set with 640-character windows and 100 characters of overlap scored 1052/1584 (66.4%; 21/492 keep touched). Standard windows had at most 262 GLiNER splitter tokens, below the checkpoint's 384-token input limit. Broader prompts and shorter context both recovered identifiers, with more keep touches. Broader prompts recovered ordinary phone numbers (4 to 77/113), rare IDs (6 to 109/192) and birth dates (0 to 24/24), while standard IDs (3/72) and prose dates (40/168) remained weak. The published comparison retains the preset windows for parity with the guarded pipeline. Processor truncation cannot explain the dev letter result. The audit's 81.3% came from a different benchmark; without rerunning its original test set, the remaining gap cannot be attributed to one cause.

Presidio-FR took about 4 minutes of elapsed implementation and validation time, including its dev pilot, within the two-hour cap.

## Held-out (seed 7919)

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| text/letter | MedAnonymize rules | 1544/1584 (97.5%) | 9 | 98.0% | 94.3% | 0/492 | 0/324 | 6/24 | 0 | 0.486 | 0.006 | 0.486 |
| text/letter | MedAnonymize rules+NER | 1568/1584 (99.0%) | 9 | 99.6% | 88.5% | 0/492 | 0/324 | 10/24 | 0 | 6.730 | 6.250 | 6.730 |
| text/letter | Presidio repo config | 791/1584 (49.9%) | 9 | 50.2% | 61.7% | 333/492 | 237/324 | 0/24 | 0 | 0.537 | 0.057 | 0.537 |
| text/letter | Presidio + French recognizers | 1339/1584 (84.5%) | 9 | 85.0% | 71.3% | 333/492 | 237/324 | 0/24 | 0 | 0.530 | 0.049 | 0.530 |
| text/letter | spaCy fr_core_news_lg | 530/1584 (33.5%) | 9 | 33.7% | 54.5% | 333/492 | 237/324 | 0/24 | 0 | 0.522 | 0.042 | 0.522 |
| text/letter | Philter stock | 800/1584 (50.5%) | 9 | 50.8% | 54.7% | 340/492 | 220/324 | 0/24 | 0 | 0.822 | 0.341 | 0.822 |
| text/letter | GLiNER alone | 976/1584 (61.6%) | 9 | 62.0% | 84.9% | 11/492 | 11/324 | 0/24 | 0 | 8.647 | 8.166 | 8.647 |
| text/twocol | MedAnonymize rules | 1450/1584 (91.5%) | 4 | 91.8% | 93.7% | 0/492 | 0/324 | 0/24 | 0 | 0.510 | 0.007 | 0.510 |
| text/twocol | MedAnonymize rules+NER | 1501/1584 (94.8%) | 4 | 95.0% | 87.2% | 0/492 | 0/324 | 0/24 | 0 | 7.427 | 6.924 | 7.427 |
| text/twocol | Presidio repo config | 788/1584 (49.7%) | 4 | 49.9% | 59.2% | 343/492 | 246/324 | 0/24 | 0 | 0.558 | 0.055 | 0.558 |
| text/twocol | Presidio + French recognizers | 1292/1584 (81.6%) | 4 | 81.8% | 68.6% | 343/492 | 246/324 | 0/24 | 0 | 0.550 | 0.048 | 0.550 |
| text/twocol | spaCy fr_core_news_lg | 565/1584 (35.7%) | 4 | 35.8% | 53.0% | 343/492 | 246/324 | 0/24 | 0 | 0.543 | 0.040 | 0.543 |
| text/twocol | Philter stock | 763/1584 (48.2%) | 4 | 48.3% | 53.1% | 352/492 | 232/324 | 0/24 | 0 | 0.833 | 0.331 | 0.833 |
| text/twocol | GLiNER alone | 952/1584 (60.1%) | 4 | 60.3% | 83.7% | 13/492 | 13/324 | 0/24 | 0 | 8.398 | 7.895 | 8.398 |
| text/paged | MedAnonymize rules | 1648/1824 (90.4%) | 146 | 98.2% | 94.0% | 0/492 | 0/324 | 0/24 | 0 | 0.340 | 0.006 | 0.679 |
| text/paged | MedAnonymize rules+NER | 1673/1824 (91.7%) | 146 | 99.7% | 88.1% | 0/492 | 0/324 | 0/24 | 0 | 3.237 | 5.801 | 6.475 |
| text/paged | Presidio repo config | 842/1824 (46.2%) | 146 | 50.2% | 60.4% | 341/492 | 245/324 | 0/24 | 0 | 0.364 | 0.055 | 0.728 |
| text/paged | Presidio + French recognizers | 1413/1824 (77.5%) | 146 | 84.2% | 70.2% | 341/492 | 245/324 | 0/24 | 0 | 0.360 | 0.047 | 0.721 |
| text/paged | spaCy fr_core_news_lg | 581/1824 (31.9%) | 146 | 34.6% | 54.0% | 341/492 | 245/324 | 0/24 | 0 | 0.358 | 0.042 | 0.715 |
| text/paged | Philter stock | 877/1824 (48.1%) | 146 | 52.3% | 54.2% | 350/492 | 230/324 | 0/24 | 0 | 0.497 | 0.321 | 0.995 |
| text/paged | GLiNER alone | 1064/1824 (58.3%) | 146 | 63.4% | 84.4% | 13/492 | 13/324 | 0/24 | 0 | 4.152 | 7.630 | 8.303 |
| scan/letter-clean | MedAnonymize rules | 1513/1584 (95.5%) | 29 | 97.3% | 93.6% | 0/492 | 0/324 | 2/24 | 41 | 1.993 | 0.008 | 1.993 |
| scan/letter-clean | MedAnonymize rules+NER | 1538/1584 (97.1%) | 29 | 98.9% | 88.1% | 0/492 | 0/324 | 3/24 | 41 | 7.738 | 5.753 | 7.738 |
| scan/letter-clean | Presidio repo config | 785/1584 (49.6%) | 29 | 50.5% | 57.8% | 351/492 | 208/324 | 0/24 | 41 | 2.033 | 0.048 | 2.033 |
| scan/letter-clean | Presidio + French recognizers | 1333/1584 (84.2%) | 29 | 85.7% | 68.6% | 351/492 | 208/324 | 0/24 | 41 | 2.031 | 0.046 | 2.031 |
| scan/letter-clean | spaCy fr_core_news_lg | 527/1584 (33.3%) | 29 | 33.9% | 50.3% | 351/492 | 208/324 | 0/24 | 41 | 2.024 | 0.039 | 2.024 |
| scan/letter-clean | Philter stock | 788/1584 (49.7%) | 29 | 50.7% | 54.0% | 323/492 | 203/324 | 0/24 | 41 | 2.323 | 0.338 | 2.323 |
| scan/letter-clean | GLiNER alone | 964/1584 (60.9%) | 29 | 62.0% | 82.8% | 11/492 | 11/324 | 0/24 | 41 | 9.524 | 7.539 | 9.524 |
| scan/letter-office | MedAnonymize rules | 1508/1584 (95.2%) | 30 | 97.0% | 93.8% | 0/492 | 0/324 | 1/24 | 41 | 1.978 | 0.010 | 1.978 |
| scan/letter-office | MedAnonymize rules+NER | 1535/1584 (96.9%) | 30 | 98.8% | 88.3% | 0/492 | 0/324 | 3/24 | 41 | 7.807 | 5.839 | 7.807 |
| scan/letter-office | Presidio repo config | 794/1584 (50.1%) | 30 | 51.1% | 58.2% | 349/492 | 208/324 | 0/24 | 41 | 2.016 | 0.048 | 2.016 |
| scan/letter-office | Presidio + French recognizers | 1333/1584 (84.2%) | 30 | 85.8% | 68.5% | 349/492 | 208/324 | 0/24 | 41 | 2.015 | 0.047 | 2.015 |
| scan/letter-office | spaCy fr_core_news_lg | 535/1584 (33.8%) | 30 | 34.4% | 50.9% | 349/492 | 208/324 | 0/24 | 41 | 2.007 | 0.038 | 2.007 |
| scan/letter-office | Philter stock | 784/1584 (49.5%) | 30 | 50.5% | 54.1% | 323/492 | 203/324 | 0/24 | 41 | 2.293 | 0.324 | 2.293 |
| scan/letter-office | GLiNER alone | 957/1584 (60.4%) | 30 | 61.6% | 83.2% | 11/492 | 11/324 | 0/24 | 41 | 9.192 | 7.224 | 9.192 |
| scan/letter-noisy | MedAnonymize rules | 1429/1584 (90.2%) | 42 | 92.7% | 92.9% | 0/492 | 0/324 | 2/24 | 49 | 2.491 | 0.008 | 2.491 |
| scan/letter-noisy | MedAnonymize rules+NER | 1476/1584 (93.2%) | 42 | 95.7% | 87.3% | 0/492 | 0/324 | 2/24 | 49 | 8.825 | 6.342 | 8.825 |
| scan/letter-noisy | Presidio repo config | 785/1584 (49.6%) | 42 | 50.9% | 57.1% | 339/492 | 196/324 | 0/24 | 49 | 2.539 | 0.056 | 2.539 |
| scan/letter-noisy | Presidio + French recognizers | 1277/1584 (80.6%) | 42 | 82.8% | 67.0% | 339/492 | 196/324 | 0/24 | 49 | 2.531 | 0.048 | 2.531 |
| scan/letter-noisy | spaCy fr_core_news_lg | 541/1584 (34.2%) | 42 | 35.1% | 50.1% | 339/492 | 196/324 | 0/24 | 49 | 2.523 | 0.040 | 2.523 |
| scan/letter-noisy | Philter stock | 768/1584 (48.5%) | 42 | 49.8% | 53.1% | 324/492 | 204/324 | 0/24 | 49 | 2.819 | 0.336 | 2.819 |
| scan/letter-noisy | GLiNER alone | 934/1584 (59.0%) | 42 | 60.6% | 82.4% | 12/492 | 12/324 | 0/24 | 49 | 10.107 | 7.624 | 10.107 |
| scan/letter-fax | MedAnonymize rules | 1000/1584 (63.1%) | 322 | 79.2% | 90.4% | 2/492 | 2/324 | 0/24 | 6 | 2.320 | 0.007 | 2.320 |
| scan/letter-fax | MedAnonymize rules+NER | 1083/1584 (68.4%) | 322 | 85.8% | 84.2% | 2/492 | 2/324 | 0/24 | 6 | 7.399 | 5.086 | 7.399 |
| scan/letter-fax | Presidio repo config | 699/1584 (44.1%) | 322 | 55.4% | 45.2% | 322/492 | 227/324 | 0/24 | 6 | 2.374 | 0.061 | 2.374 |
| scan/letter-fax | Presidio + French recognizers | 979/1584 (61.8%) | 322 | 77.6% | 53.8% | 335/492 | 227/324 | 0/24 | 6 | 2.360 | 0.047 | 2.360 |
| scan/letter-fax | spaCy fr_core_news_lg | 504/1584 (31.8%) | 322 | 39.9% | 38.6% | 322/492 | 227/324 | 0/24 | 6 | 2.353 | 0.040 | 2.353 |
| scan/letter-fax | Philter stock | 666/1584 (42.0%) | 322 | 52.8% | 42.4% | 328/492 | 224/324 | 0/24 | 6 | 2.633 | 0.320 | 2.633 |
| scan/letter-fax | GLiNER alone | 707/1584 (44.6%) | 322 | 56.0% | 78.9% | 12/492 | 12/324 | 0/24 | 6 | 9.315 | 7.001 | 9.315 |
| scan/paged-noisy | MedAnonymize rules | 1586/1824 (87.0%) | 96 | 91.8% | 89.5% | 0/492 | 0/324 | 0/24 | 61 | 1.626 | 0.008 | 3.251 |
| scan/paged-noisy | MedAnonymize rules+NER | 1647/1824 (90.3%) | 96 | 95.3% | 84.5% | 0/492 | 0/324 | 0/24 | 61 | 4.244 | 5.245 | 8.488 |
| scan/paged-noisy | Presidio repo config | 936/1824 (51.3%) | 96 | 54.2% | 56.5% | 339/492 | 196/324 | 0/24 | 61 | 1.651 | 0.058 | 3.302 |
| scan/paged-noisy | Presidio + French recognizers | 1413/1824 (77.5%) | 96 | 81.8% | 65.4% | 339/492 | 196/324 | 0/24 | 61 | 1.647 | 0.051 | 3.295 |
| scan/paged-noisy | spaCy fr_core_news_lg | 629/1824 (34.5%) | 96 | 36.4% | 49.6% | 339/492 | 196/324 | 0/24 | 61 | 1.644 | 0.044 | 3.287 |
| scan/paged-noisy | Philter stock | 900/1824 (49.3%) | 96 | 52.1% | 53.7% | 322/492 | 202/324 | 0/24 | 61 | 1.803 | 0.363 | 3.607 |
| scan/paged-noisy | GLiNER alone | 1073/1824 (58.8%) | 96 | 62.1% | 83.0% | 5/492 | 5/324 | 0/24 | 61 | 5.246 | 7.249 | 10.492 |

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
| name_compound | 18/26 | 25/26 | 14/26 | 19/26 | 14/26 | 12/26 | 23/26 |
| name_cue | 54/55 | 55/55 | 43/55 | 51/55 | 43/55 | 34/55 | 54/55 |
| name_disease | 26/26 | 26/26 | 23/26 | 26/26 | 23/26 | 20/26 | 21/26 |
| name_initials | 83/96 (9 unaligned) | 84/96 (9 unaligned) | 61/96 (9 unaligned) | 61/96 (9 unaligned) | 61/96 (9 unaligned) | 26/96 (9 unaligned) | 46/96 (9 unaligned) |
| name_lower | 14/14 | 14/14 | 3/14 | 3/14 | 3/14 | 4/14 | 5/14 |
| name_nocue | 165/182 | 179/182 | 121/182 | 121/182 | 121/182 | 105/182 | 147/182 |
| name_rare | 25/25 | 25/25 | 23/25 | 25/25 | 23/25 | 18/25 | 19/25 |
| name_upper | 13/13 | 13/13 | 0/13 | 10/13 | 0/13 | 2/13 | 13/13 |
| profession | 24/24 | 24/24 | 0/24 | 0/24 | 0/24 | 0/24 | 6/24 |
| tel | 113/113 | 113/113 | 105/113 | 113/113 | 2/113 | 29/113 | 71/113 |
| tel_short | 24/24 | 24/24 | 0/24 | 24/24 | 0/24 | 0/24 | 2/24 |
| url | 24/24 | 24/24 | 6/24 | 24/24 | 6/24 | 0/24 | 19/24 |
| zip | 29/29 | 29/29 | 5/29 | 24/29 | 5/29 | 29/29 | 10/29 |

### Identifier recall by category: scan/letter-office

| Category | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-office: Presidio repo config | scan/letter-office: Presidio + French recognizers | scan/letter-office: spaCy fr_core_news_lg | scan/letter-office: Philter stock | scan/letter-office: GLiNER alone |
| --- | --- | --- | --- | --- | --- | --- | --- |
| addr_full | 29/29 | 29/29 | 3/29 | 29/29 | 3/29 | 9/29 | 11/29 |
| addr_partial | 43/43 | 43/43 | 11/43 | 11/43 | 11/43 | 3/43 | 29/43 |
| age89 | 10/12 | 10/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 |
| city_cue | 35/36 | 36/36 | 28/36 | 36/36 | 28/36 | 13/36 | 36/36 |
| city_nocue | 60/60 | 60/60 | 58/60 | 58/60 | 58/60 | 29/60 | 54/60 |
| city_word | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 15/24 | 24/24 |
| date_birth | 24/24 | 24/24 | 24/24 | 24/24 | 0/24 | 24/24 | 24/24 |
| date_full | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 106/120 (14 unaligned) | 0/120 (14 unaligned) | 106/120 (14 unaligned) | 73/120 (14 unaligned) |
| date_prose | 167/168 | 167/168 | 0/168 | 167/168 | 0/168 | 52/168 | 42/168 |
| hospital | 48/48 | 48/48 | 15/48 | 15/48 | 15/48 | 2/48 | 37/48 |
| hospital_nocue | 24/24 | 24/24 | 8/24 | 8/24 | 8/24 | 8/24 | 13/24 |
| id_rare | 192/192 | 192/192 | 50/192 | 192/192 | 49/192 | 139/192 | 108/192 |
| id_std | 72/72 | 72/72 | 25/72 | 72/72 | 0/72 | 48/72 | 9/72 |
| mail | 48/48 | 48/48 | 1/48 | 48/48 | 1/48 | 37/48 | 47/48 |
| mail_obfuscated | 5/7 | 6/7 | 1/7 | 6/7 | 1/7 | 0/7 | 6/7 |
| name_common_word | 26/26 | 26/26 | 21/26 | 26/26 | 21/26 | 21/26 | 24/26 |
| name_compound | 18/26 | 25/26 | 15/26 | 19/26 | 15/26 | 11/26 | 23/26 |
| name_cue | 54/55 | 55/55 | 46/55 | 51/55 | 46/55 | 34/55 | 54/55 |
| name_disease | 26/26 | 26/26 | 24/26 | 26/26 | 24/26 | 19/26 | 24/26 |
| name_initials | 70/96 (16 unaligned) | 71/96 (16 unaligned) | 54/96 (16 unaligned) | 54/96 (16 unaligned) | 54/96 (16 unaligned) | 25/96 (16 unaligned) | 39/96 (16 unaligned) |
| name_lower | 14/14 | 14/14 | 3/14 | 3/14 | 3/14 | 4/14 | 5/14 |
| name_nocue | 161/182 | 177/182 | 139/182 | 139/182 | 139/182 | 107/182 | 136/182 |
| name_rare | 25/25 | 25/25 | 23/25 | 25/25 | 23/25 | 18/25 | 20/25 |
| name_upper | 13/13 | 13/13 | 0/13 | 10/13 | 0/13 | 2/13 | 13/13 |
| profession | 24/24 | 24/24 | 0/24 | 0/24 | 0/24 | 0/24 | 6/24 |
| tel | 113/113 | 113/113 | 105/113 | 112/113 | 2/113 | 29/113 | 70/113 |
| tel_short | 24/24 | 24/24 | 0/24 | 24/24 | 0/24 | 0/24 | 2/24 |
| url | 24/24 | 24/24 | 5/24 | 24/24 | 5/24 | 0/24 | 17/24 |
| zip | 29/29 | 29/29 | 5/29 | 24/29 | 5/29 | 29/29 | 11/29 |

### Persons distinguished (rules, text/letter)

Use each gold person's most frequent identifier among fully masked name mentions. Count distinct identifiers per letter, summed over letters; unmatched persons remain in the denominator. NOM and PRENOM with the same index count as one.

Plain: 24/168 (14.3%); numbered: 160/168 (95.2%). Repeated persons with exactly one index: 111/118.

## Dev (seed 7001)

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | Detect only (s/doc) | Extract + detect (s/doc) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| text/letter | MedAnonymize rules | 1540/1584 (97.2%) | 9 | 97.8% | 94.4% | 0/492 | 0/324 | 5/24 | 0 | 0.730 | 0.008 | 0.730 |
| text/letter | MedAnonymize rules+NER | 1564/1584 (98.7%) | 9 | 99.3% | 88.2% | 0/492 | 0/324 | 9/24 | 0 | 9.198 | 8.476 | 9.198 |
| text/letter | Presidio repo config | 802/1584 (50.6%) | 9 | 50.9% | 61.9% | 322/492 | 226/324 | 0/24 | 0 | 0.809 | 0.087 | 0.809 |
| text/letter | Presidio + French recognizers | 1339/1584 (84.5%) | 9 | 85.0% | 71.2% | 322/492 | 226/324 | 0/24 | 0 | 0.794 | 0.072 | 0.794 |
| text/letter | spaCy fr_core_news_lg | 536/1584 (33.8%) | 9 | 34.0% | 54.8% | 322/492 | 226/324 | 0/24 | 0 | 0.777 | 0.054 | 0.777 |
| text/letter | Philter stock | 808/1584 (51.0%) | 9 | 51.3% | 55.5% | 334/492 | 214/324 | 0/24 | 0 | 1.187 | 0.465 | 1.187 |
| text/letter | GLiNER alone | 952/1584 (60.1%) | 9 | 60.4% | 84.0% | 17/492 | 17/324 | 0/24 | 0 | 10.874 | 10.152 | 10.874 |
| text/twocol | MedAnonymize rules | 1457/1584 (92.0%) | 7 | 92.4% | 93.9% | 0/492 | 0/324 | 0/24 | 0 | 0.750 | 0.017 | 0.750 |
| text/twocol | MedAnonymize rules+NER | 1500/1584 (94.7%) | 7 | 95.1% | 87.7% | 0/492 | 0/324 | 0/24 | 0 | 9.516 | 8.784 | 9.516 |
| text/twocol | Presidio repo config | 826/1584 (52.1%) | 7 | 52.4% | 60.2% | 343/492 | 245/324 | 0/24 | 0 | 0.825 | 0.093 | 0.825 |
| text/twocol | Presidio + French recognizers | 1312/1584 (82.8%) | 7 | 83.2% | 68.8% | 343/492 | 245/324 | 0/24 | 0 | 0.806 | 0.074 | 0.806 |
| text/twocol | spaCy fr_core_news_lg | 592/1584 (37.4%) | 7 | 37.5% | 54.2% | 343/492 | 245/324 | 0/24 | 0 | 0.794 | 0.062 | 0.794 |
| text/twocol | Philter stock | 775/1584 (48.9%) | 7 | 49.1% | 54.0% | 349/492 | 229/324 | 0/24 | 0 | 1.183 | 0.450 | 1.183 |
| text/twocol | GLiNER alone | 938/1584 (59.2%) | 7 | 59.5% | 83.4% | 16/492 | 16/324 | 0/24 | 0 | 11.118 | 10.386 | 11.118 |
| text/paged | MedAnonymize rules | 1643/1824 (90.1%) | 149 | 98.1% | 94.0% | 0/492 | 0/324 | 0/24 | 0 | 0.503 | 0.022 | 1.005 |
| text/paged | MedAnonymize rules+NER | 1667/1824 (91.4%) | 149 | 99.5% | 87.9% | 0/492 | 0/324 | 0/24 | 0 | 4.597 | 8.210 | 9.194 |
| text/paged | Presidio repo config | 857/1824 (47.0%) | 149 | 51.2% | 61.3% | 328/492 | 232/324 | 0/24 | 0 | 0.532 | 0.082 | 1.065 |
| text/paged | Presidio + French recognizers | 1422/1824 (78.0%) | 149 | 84.9% | 70.6% | 328/492 | 232/324 | 0/24 | 0 | 0.521 | 0.059 | 1.043 |
| text/paged | spaCy fr_core_news_lg | 586/1824 (32.1%) | 149 | 35.0% | 54.8% | 328/492 | 232/324 | 0/24 | 0 | 0.515 | 0.048 | 1.031 |
| text/paged | Philter stock | 886/1824 (48.6%) | 149 | 52.9% | 55.3% | 338/492 | 218/324 | 0/24 | 0 | 0.713 | 0.443 | 1.426 |
| text/paged | GLiNER alone | 1040/1824 (57.0%) | 149 | 62.1% | 83.8% | 18/492 | 18/324 | 0/24 | 0 | 5.627 | 10.272 | 11.255 |
| scan/letter-clean | MedAnonymize rules | 1513/1584 (95.5%) | 28 | 97.2% | 93.7% | 0/492 | 0/324 | 0/24 | 43 | 2.728 | 0.014 | 2.728 |
| scan/letter-clean | MedAnonymize rules+NER | 1534/1584 (96.8%) | 28 | 98.6% | 88.5% | 0/492 | 0/324 | 3/24 | 43 | 11.298 | 8.583 | 11.298 |
| scan/letter-clean | Presidio repo config | 802/1584 (50.6%) | 28 | 51.5% | 58.6% | 346/492 | 203/324 | 0/24 | 43 | 2.794 | 0.080 | 2.794 |
| scan/letter-clean | Presidio + French recognizers | 1330/1584 (84.0%) | 28 | 85.5% | 68.7% | 346/492 | 203/324 | 0/24 | 43 | 2.778 | 0.064 | 2.778 |
| scan/letter-clean | spaCy fr_core_news_lg | 547/1584 (34.5%) | 28 | 35.2% | 51.5% | 346/492 | 203/324 | 0/24 | 43 | 2.772 | 0.058 | 2.772 |
| scan/letter-clean | Philter stock | 793/1584 (50.1%) | 28 | 51.0% | 54.6% | 324/492 | 204/324 | 0/24 | 43 | 3.195 | 0.480 | 3.195 |
| scan/letter-clean | GLiNER alone | 943/1584 (59.5%) | 28 | 60.6% | 83.3% | 15/492 | 15/324 | 0/24 | 43 | 12.465 | 9.751 | 12.465 |
| scan/letter-office | MedAnonymize rules | 1512/1584 (95.5%) | 29 | 97.2% | 93.8% | 0/492 | 0/324 | 0/24 | 43 | 2.692 | 0.015 | 2.692 |
| scan/letter-office | MedAnonymize rules+NER | 1533/1584 (96.8%) | 29 | 98.6% | 88.3% | 0/492 | 0/324 | 3/24 | 43 | 10.861 | 8.184 | 10.861 |
| scan/letter-office | Presidio repo config | 810/1584 (51.1%) | 29 | 52.1% | 58.8% | 347/492 | 203/324 | 0/24 | 43 | 2.757 | 0.080 | 2.757 |
| scan/letter-office | Presidio + French recognizers | 1333/1584 (84.2%) | 29 | 85.7% | 68.5% | 347/492 | 203/324 | 0/24 | 43 | 2.741 | 0.064 | 2.741 |
| scan/letter-office | spaCy fr_core_news_lg | 557/1584 (35.2%) | 29 | 35.8% | 52.0% | 347/492 | 203/324 | 0/24 | 43 | 2.730 | 0.053 | 2.730 |
| scan/letter-office | Philter stock | 790/1584 (49.9%) | 29 | 50.8% | 54.7% | 324/492 | 204/324 | 0/24 | 43 | 3.158 | 0.481 | 3.158 |
| scan/letter-office | GLiNER alone | 942/1584 (59.5%) | 29 | 60.6% | 83.7% | 15/492 | 15/324 | 0/24 | 43 | 12.508 | 9.831 | 12.508 |
| scan/letter-noisy | MedAnonymize rules | 1422/1584 (89.8%) | 47 | 92.5% | 92.7% | 1/492 | 1/324 | 0/24 | 57 | 2.461 | 0.008 | 2.461 |
| scan/letter-noisy | MedAnonymize rules+NER | 1471/1584 (92.9%) | 47 | 95.7% | 87.4% | 1/492 | 1/324 | 0/24 | 57 | 9.264 | 6.811 | 9.264 |
| scan/letter-noisy | Presidio repo config | 776/1584 (49.0%) | 47 | 50.5% | 57.1% | 332/492 | 189/324 | 0/24 | 57 | 2.504 | 0.051 | 2.504 |
| scan/letter-noisy | Presidio + French recognizers | 1277/1584 (80.6%) | 47 | 83.1% | 67.0% | 332/492 | 189/324 | 0/24 | 57 | 2.502 | 0.050 | 2.502 |
| scan/letter-noisy | spaCy fr_core_news_lg | 536/1584 (33.8%) | 47 | 34.9% | 50.3% | 332/492 | 189/324 | 0/24 | 57 | 2.497 | 0.044 | 2.497 |
| scan/letter-noisy | Philter stock | 773/1584 (48.8%) | 47 | 50.3% | 53.6% | 321/492 | 201/324 | 0/24 | 57 | 2.774 | 0.321 | 2.774 |
| scan/letter-noisy | GLiNER alone | 899/1584 (56.8%) | 47 | 58.5% | 83.8% | 15/492 | 15/324 | 0/24 | 57 | 10.466 | 8.014 | 10.466 |
| scan/letter-fax | MedAnonymize rules | 1000/1584 (63.1%) | 308 | 78.4% | 89.2% | 1/492 | 1/324 | 0/24 | 6 | 2.484 | 0.007 | 2.484 |
| scan/letter-fax | MedAnonymize rules+NER | 1085/1584 (68.5%) | 308 | 85.0% | 82.3% | 1/492 | 1/324 | 0/24 | 6 | 8.099 | 5.622 | 8.099 |
| scan/letter-fax | Presidio repo config | 724/1584 (45.7%) | 308 | 56.7% | 45.8% | 311/492 | 228/324 | 0/24 | 6 | 2.537 | 0.060 | 2.537 |
| scan/letter-fax | Presidio + French recognizers | 997/1584 (62.9%) | 308 | 78.1% | 54.1% | 328/492 | 228/324 | 0/24 | 6 | 2.526 | 0.049 | 2.526 |
| scan/letter-fax | spaCy fr_core_news_lg | 524/1584 (33.1%) | 308 | 41.1% | 39.4% | 311/492 | 228/324 | 0/24 | 6 | 2.520 | 0.043 | 2.520 |
| scan/letter-fax | Philter stock | 661/1584 (41.7%) | 308 | 51.8% | 42.2% | 331/492 | 218/324 | 0/24 | 6 | 2.823 | 0.345 | 2.823 |
| scan/letter-fax | GLiNER alone | 717/1584 (45.3%) | 308 | 56.2% | 76.6% | 15/492 | 15/324 | 0/24 | 6 | 9.772 | 7.295 | 9.772 |
| scan/paged-noisy | MedAnonymize rules | 1590/1824 (87.2%) | 95 | 92.0% | 89.3% | 0/492 | 0/324 | 0/24 | 62 | 1.780 | 0.008 | 3.561 |
| scan/paged-noisy | MedAnonymize rules+NER | 1649/1824 (90.4%) | 95 | 95.4% | 84.5% | 0/492 | 0/324 | 0/24 | 62 | 4.773 | 5.994 | 9.546 |
| scan/paged-noisy | Presidio repo config | 939/1824 (51.5%) | 95 | 54.3% | 56.3% | 336/492 | 192/324 | 0/24 | 62 | 1.808 | 0.064 | 3.617 |
| scan/paged-noisy | Presidio + French recognizers | 1416/1824 (77.6%) | 95 | 81.9% | 65.2% | 336/492 | 192/324 | 0/24 | 62 | 1.805 | 0.058 | 3.611 |
| scan/paged-noisy | spaCy fr_core_news_lg | 624/1824 (34.2%) | 95 | 36.1% | 49.4% | 336/492 | 192/324 | 0/24 | 62 | 1.801 | 0.050 | 3.602 |
| scan/paged-noisy | Philter stock | 904/1824 (49.6%) | 95 | 52.3% | 54.3% | 322/492 | 202/324 | 0/24 | 62 | 1.951 | 0.350 | 3.902 |
| scan/paged-noisy | GLiNER alone | 1065/1824 (58.4%) | 95 | 61.6% | 82.4% | 8/492 | 8/324 | 0/24 | 62 | 5.634 | 7.716 | 11.268 |

### Persons distinguished (rules, text/letter)

Use each gold person's most frequent identifier among fully masked name mentions. Count distinct identifiers per letter, summed over letters; unmatched persons remain in the denominator. NOM and PRENOM with the same index count as one.

Plain: 24/168 (14.3%); numbered: 156/168 (92.9%). Repeated persons with exactly one index: 113/117.
