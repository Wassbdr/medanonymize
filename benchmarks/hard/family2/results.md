# Hard-set comparison

24 fictitious letters per split. CPU only: Intel(R) Xeon(R) Processor (8 logical CPUs; OMP thread limit 1); Linux-6.8.0-1060-aws-x86_64-with-glibc2.35; Python 3.11.18; Tesseract tesseract 4.1.1. Versions: pymupdf 2.2, pymupdf4llm 2.2, pillow 13.0.0, numpy 2.4.6, gliner 0.2.30, torch 2.15.0+cpu.
Text font: DejaVu Sans; note font: Times Italic.

Unaligned identifiers count as missed, even when extraction removed them from output. Document coverage means all gold identifiers are covered by detector spans; it does not test the final replacement policy. Timings exclude rendering, alignment and scoring. All keep phrases are counted, and regex traps are also reported separately.

## Family 2 held-out (seed 9353)

The ASCII referral memos are held out from tuning. Counts are recall, keep phrases touched and fully redacted documents.

Native paged extraction removes common page prefixes and suffixes and filters repeated lines before detection. Removed source identifiers remain in gold and count as unaligned, not detector misses.

| Variant | System | Family 2 held-out |
| --- | --- | --- |
| text/letter | MedAnonymize rules | 240/240 (100.0%); 0/216; 24/24 |
| text/letter | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| text/twocol | MedAnonymize rules | 240/240 (100.0%); 0/216; 24/24 |
| text/twocol | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| text/paged | MedAnonymize rules | 480/480 (100.0%); 0/216; 24/24 |
| text/paged | MedAnonymize rules+NER | 480/480 (100.0%); 0/216; 24/24 |
| scan/letter-clean | MedAnonymize rules | 240/240 (100.0%); 0/216; 24/24 |
| scan/letter-clean | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| scan/letter-office | MedAnonymize rules | 240/240 (100.0%); 0/216; 24/24 |
| scan/letter-office | MedAnonymize rules+NER | 240/240 (100.0%); 5/216; 24/24 |
| scan/letter-noisy | MedAnonymize rules | 240/240 (100.0%); 0/216; 24/24 |
| scan/letter-noisy | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| scan/letter-fax | MedAnonymize rules | 220/240 (91.7%); 0/216; 7/24 |
| scan/letter-fax | MedAnonymize rules+NER | 222/240 (92.5%); 3/216; 8/24 |
| scan/paged-noisy | MedAnonymize rules | 475/480 (99.0%); 0/216; 21/24 |
| scan/paged-noisy | MedAnonymize rules+NER | 478/480 (99.6%); 0/216; 22/24 |

### Detailed scores

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | Detect only (s/doc) | Extract + detect (s/doc) | CPU s/doc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| text/letter | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 0.165 | 0.002 | 0.165 | 0.647 |
| text/letter | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 0.960 | 0.797 | 0.960 | 1.574 |
| text/twocol | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 0.151 | 0.002 | 0.151 | 0.580 |
| text/twocol | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 0.942 | 0.794 | 0.942 | 1.571 |
| text/paged | MedAnonymize rules | 480/480 (100.0%) | 0 | 100.0% | 85.0% | 0/216 | 0/168 | 24/24 | 0 | 0.124 | 0.003 | 0.248 | 1.327 |
| text/paged | MedAnonymize rules+NER | 480/480 (100.0%) | 0 | 100.0% | 79.3% | 0/216 | 0/168 | 24/24 | 0 | 0.599 | 0.953 | 1.199 | 2.440 |
| scan/letter-clean | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 1.146 | 0.002 | 1.146 | 1.147 |
| scan/letter-clean | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 1.988 | 0.845 | 1.988 | 1.990 |
| scan/letter-office | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 1.372 | 0.003 | 1.372 | 1.373 |
| scan/letter-office | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 74.8% | 5/216 | 5/168 | 24/24 | 0 | 2.283 | 0.913 | 2.283 | 2.284 |
| scan/letter-noisy | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 2.183 | 0.003 | 2.183 | 2.190 |
| scan/letter-noisy | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.1% | 4/216 | 4/168 | 24/24 | 0 | 3.048 | 0.868 | 3.048 | 3.055 |
| scan/letter-fax | MedAnonymize rules | 220/240 (91.7%) | 2 | 92.4% | 90.7% | 0/216 | 0/168 | 7/24 | 0 | 1.483 | 0.003 | 1.483 | 1.485 |
| scan/letter-fax | MedAnonymize rules+NER | 222/240 (92.5%) | 2 | 93.3% | 74.3% | 3/216 | 3/168 | 8/24 | 0 | 2.340 | 0.860 | 2.340 | 2.341 |
| scan/paged-noisy | MedAnonymize rules | 475/480 (99.0%) | 0 | 99.0% | 81.4% | 0/216 | 0/168 | 21/24 | 0 | 1.757 | 0.003 | 3.515 | 3.525 |
| scan/paged-noisy | MedAnonymize rules+NER | 478/480 (99.6%) | 0 | 99.6% | 76.7% | 0/216 | 0/168 | 22/24 | 0 | 2.378 | 1.244 | 4.756 | 4.765 |

### Identifier recall by category

| Category | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/twocol: MedAnonymize rules | text/twocol: MedAnonymize rules+NER | text/paged: MedAnonymize rules | text/paged: MedAnonymize rules+NER | scan/letter-clean: MedAnonymize rules | scan/letter-clean: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-noisy: MedAnonymize rules | scan/letter-noisy: MedAnonymize rules+NER | scan/letter-fax: MedAnonymize rules | scan/letter-fax: MedAnonymize rules+NER | scan/paged-noisy: MedAnonymize rules | scan/paged-noisy: MedAnonymize rules+NER |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| addr_partial | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| city_cue | n/a | n/a | n/a | n/a | 48/48 | 48/48 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 48/48 | 48/48 |
| city_nocue | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 |
| date_birth | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 |
| hospital | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| id_std | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 9/24 | 9/24 | 70/72 | 70/72 |
| mail | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 22/24 | 24/24 | 24/24 | 24/24 |
| name_lower | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 47/48 | 48/48 |
| name_nocue | n/a | n/a | n/a | n/a | 48/48 | 48/48 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 46/48 | 48/48 |
| tel | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 21/24 (2 unaligned) | 21/24 (2 unaligned) | 72/72 | 72/72 |

### Identifier recall by zone

| Zone | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/twocol: MedAnonymize rules | text/twocol: MedAnonymize rules+NER | text/paged: MedAnonymize rules | text/paged: MedAnonymize rules+NER | scan/letter-clean: MedAnonymize rules | scan/letter-clean: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-noisy: MedAnonymize rules | scan/letter-noisy: MedAnonymize rules+NER | scan/letter-fax: MedAnonymize rules | scan/letter-fax: MedAnonymize rules+NER | scan/paged-noisy: MedAnonymize rules | scan/paged-noisy: MedAnonymize rules+NER |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| banner | n/a | n/a | n/a | n/a | 240/240 | 240/240 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 236/240 | 238/240 |
| body | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 105/120 | 105/120 | 119/120 | 120/120 |
| letterhead | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 |
| signature | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 67/72 (2 unaligned) | 69/72 (2 unaligned) | 72/72 | 72/72 |

### Keep phrases touched by category

| Category | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/twocol: MedAnonymize rules | text/twocol: MedAnonymize rules+NER | text/paged: MedAnonymize rules | text/paged: MedAnonymize rules+NER | scan/letter-clean: MedAnonymize rules | scan/letter-clean: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-noisy: MedAnonymize rules | scan/letter-noisy: MedAnonymize rules+NER | scan/letter-fax: MedAnonymize rules | scan/letter-fax: MedAnonymize rules+NER | scan/paged-noisy: MedAnonymize rules | scan/paged-noisy: MedAnonymize rules+NER |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| drug | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 |
| eponym | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 |
| relative_date | 0/48 | 4/48 | 0/48 | 4/48 | 0/48 | 0/48 | 0/48 | 4/48 | 0/48 | 5/48 | 0/48 | 4/48 | 0/48 | 3/48 | 0/48 | 0/48 |
| rule_trap | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 |
| score_fraction | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 |

### Persons distinguished (rules, text/letter)

Use each gold person's most frequent identifier among fully masked name mentions. Count distinct identifiers per letter, summed over letters; unmatched persons remain in the denominator. NOM and PRENOM with the same index count as one.

Plain: 24/48 (50.0%); numbered: 48/48 (100.0%). Repeated persons with exactly one index: 0/0.
