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
| text/letter | MedAnonymize rules+tagger | 240/240 (100.0%); 0/216; 24/24 |
| text/twocol | MedAnonymize rules | 240/240 (100.0%); 0/216; 24/24 |
| text/twocol | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| text/twocol | MedAnonymize rules+tagger | 240/240 (100.0%); 0/216; 24/24 |
| text/paged | MedAnonymize rules | 480/480 (100.0%); 0/216; 24/24 |
| text/paged | MedAnonymize rules+NER | 480/480 (100.0%); 0/216; 24/24 |
| text/paged | MedAnonymize rules+tagger | 480/480 (100.0%); 0/216; 24/24 |
| scan/letter-clean | MedAnonymize rules | 240/240 (100.0%); 0/216; 24/24 |
| scan/letter-clean | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| scan/letter-clean | MedAnonymize rules+tagger | 240/240 (100.0%); 0/216; 24/24 |
| scan/letter-office | MedAnonymize rules | 240/240 (100.0%); 0/216; 24/24 |
| scan/letter-office | MedAnonymize rules+NER | 240/240 (100.0%); 5/216; 24/24 |
| scan/letter-office | MedAnonymize rules+tagger | 240/240 (100.0%); 0/216; 24/24 |
| scan/letter-noisy | MedAnonymize rules | 240/240 (100.0%); 0/216; 24/24 |
| scan/letter-noisy | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| scan/letter-noisy | MedAnonymize rules+tagger | 240/240 (100.0%); 0/216; 24/24 |
| scan/letter-fax | MedAnonymize rules | 235/240 (97.9%); 0/216; 19/24 |
| scan/letter-fax | MedAnonymize rules+NER | 237/240 (98.8%); 3/216; 21/24 |
| scan/letter-fax | MedAnonymize rules+tagger | 238/240 (99.2%); 1/216; 22/24 |
| scan/paged-noisy | MedAnonymize rules | 477/480 (99.4%); 0/216; 23/24 |
| scan/paged-noisy | MedAnonymize rules+NER | 480/480 (100.0%); 0/216; 24/24 |
| scan/paged-noisy | MedAnonymize rules+tagger | 480/480 (100.0%); 0/216; 24/24 |

### Detailed scores

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | Detect only (s/doc) | Extract + detect (s/doc) | CPU s/doc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| text/letter | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 0.172 | 0.002 | 0.172 | 0.675 |
| text/letter | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 0.968 | 0.798 | 0.968 | 1.655 |
| text/letter | MedAnonymize rules+tagger | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 0.488 | 0.318 | 0.488 | 0.976 |
| text/twocol | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 0.158 | 0.002 | 0.158 | 0.600 |
| text/twocol | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 0.953 | 0.797 | 0.953 | 1.607 |
| text/twocol | MedAnonymize rules+tagger | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 0.468 | 0.313 | 0.468 | 0.893 |
| text/paged | MedAnonymize rules | 480/480 (100.0%) | 0 | 100.0% | 85.0% | 0/216 | 0/168 | 24/24 | 0 | 0.136 | 0.003 | 0.271 | 1.429 |
| text/paged | MedAnonymize rules+NER | 480/480 (100.0%) | 0 | 100.0% | 79.3% | 0/216 | 0/168 | 24/24 | 0 | 0.664 | 1.059 | 1.327 | 2.660 |
| text/paged | MedAnonymize rules+tagger | 480/480 (100.0%) | 0 | 100.0% | 85.0% | 0/216 | 0/168 | 24/24 | 0 | 0.340 | 0.413 | 0.681 | 1.818 |
| scan/letter-clean | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 1.124 | 0.003 | 1.124 | 1.125 |
| scan/letter-clean | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 1.945 | 0.823 | 1.945 | 1.946 |
| scan/letter-clean | MedAnonymize rules+tagger | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 1.447 | 0.325 | 1.447 | 1.448 |
| scan/letter-office | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 1.303 | 0.003 | 1.303 | 1.305 |
| scan/letter-office | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 74.8% | 5/216 | 5/168 | 24/24 | 0 | 2.151 | 0.851 | 2.151 | 2.153 |
| scan/letter-office | MedAnonymize rules+tagger | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 1.634 | 0.333 | 1.634 | 1.635 |
| scan/letter-noisy | MedAnonymize rules | 240/240 (100.0%) | 0 | 100.0% | 91.2% | 0/216 | 0/168 | 24/24 | 0 | 2.092 | 0.003 | 2.092 | 2.100 |
| scan/letter-noisy | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.1% | 4/216 | 4/168 | 24/24 | 0 | 2.918 | 0.829 | 2.918 | 2.926 |
| scan/letter-noisy | MedAnonymize rules+tagger | 240/240 (100.0%) | 0 | 100.0% | 91.0% | 0/216 | 0/168 | 24/24 | 0 | 2.407 | 0.317 | 2.407 | 2.414 |
| scan/letter-fax | MedAnonymize rules | 235/240 (97.9%) | 2 | 98.7% | 91.0% | 0/216 | 0/168 | 19/24 | 0 | 1.448 | 0.003 | 1.448 | 1.449 |
| scan/letter-fax | MedAnonymize rules+NER | 237/240 (98.8%) | 2 | 99.6% | 75.0% | 3/216 | 3/168 | 21/24 | 0 | 2.294 | 0.849 | 2.294 | 2.295 |
| scan/letter-fax | MedAnonymize rules+tagger | 238/240 (99.2%) | 2 | 100.0% | 90.2% | 1/216 | 1/168 | 22/24 | 0 | 1.778 | 0.334 | 1.778 | 1.780 |
| scan/paged-noisy | MedAnonymize rules | 477/480 (99.4%) | 0 | 99.4% | 81.4% | 0/216 | 0/168 | 23/24 | 0 | 1.674 | 0.004 | 3.347 | 3.356 |
| scan/paged-noisy | MedAnonymize rules+NER | 480/480 (100.0%) | 0 | 100.0% | 76.7% | 0/216 | 0/168 | 24/24 | 0 | 2.254 | 1.165 | 4.509 | 4.518 |
| scan/paged-noisy | MedAnonymize rules+tagger | 480/480 (100.0%) | 0 | 100.0% | 81.3% | 0/216 | 0/168 | 24/24 | 0 | 1.903 | 0.462 | 3.806 | 3.815 |

### Identifier recall by category

| Category | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/letter: MedAnonymize rules+tagger | text/twocol: MedAnonymize rules | text/twocol: MedAnonymize rules+NER | text/twocol: MedAnonymize rules+tagger | text/paged: MedAnonymize rules | text/paged: MedAnonymize rules+NER | text/paged: MedAnonymize rules+tagger | scan/letter-clean: MedAnonymize rules | scan/letter-clean: MedAnonymize rules+NER | scan/letter-clean: MedAnonymize rules+tagger | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules+tagger | scan/letter-noisy: MedAnonymize rules | scan/letter-noisy: MedAnonymize rules+NER | scan/letter-noisy: MedAnonymize rules+tagger | scan/letter-fax: MedAnonymize rules | scan/letter-fax: MedAnonymize rules+NER | scan/letter-fax: MedAnonymize rules+tagger | scan/paged-noisy: MedAnonymize rules | scan/paged-noisy: MedAnonymize rules+NER | scan/paged-noisy: MedAnonymize rules+tagger |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| addr_partial | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| city_cue | n/a | n/a | n/a | n/a | n/a | n/a | 48/48 | 48/48 | 48/48 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 48/48 | 48/48 | 48/48 |
| city_nocue | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 |
| date_birth | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 | 72/72 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 | 72/72 |
| hospital | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| id_std | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 | 72/72 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 | 72/72 |
| mail | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 22/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| name_lower | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 47/48 | 48/48 | 48/48 |
| name_nocue | n/a | n/a | n/a | n/a | n/a | n/a | 48/48 | 48/48 | 48/48 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 46/48 | 48/48 | 48/48 |
| tel | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 | 72/72 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 21/24 (2 unaligned) | 21/24 (2 unaligned) | 22/24 (2 unaligned) | 72/72 | 72/72 | 72/72 |

### Identifier recall by zone

| Zone | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/letter: MedAnonymize rules+tagger | text/twocol: MedAnonymize rules | text/twocol: MedAnonymize rules+NER | text/twocol: MedAnonymize rules+tagger | text/paged: MedAnonymize rules | text/paged: MedAnonymize rules+NER | text/paged: MedAnonymize rules+tagger | scan/letter-clean: MedAnonymize rules | scan/letter-clean: MedAnonymize rules+NER | scan/letter-clean: MedAnonymize rules+tagger | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules+tagger | scan/letter-noisy: MedAnonymize rules | scan/letter-noisy: MedAnonymize rules+NER | scan/letter-noisy: MedAnonymize rules+tagger | scan/letter-fax: MedAnonymize rules | scan/letter-fax: MedAnonymize rules+NER | scan/letter-fax: MedAnonymize rules+tagger | scan/paged-noisy: MedAnonymize rules | scan/paged-noisy: MedAnonymize rules+NER | scan/paged-noisy: MedAnonymize rules+tagger |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| banner | n/a | n/a | n/a | n/a | n/a | n/a | 240/240 | 240/240 | 240/240 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 238/240 | 240/240 | 240/240 |
| body | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 120/120 | 119/120 | 120/120 | 120/120 |
| letterhead | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 |
| signature | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 72/72 | 67/72 (2 unaligned) | 69/72 (2 unaligned) | 70/72 (2 unaligned) | 72/72 | 72/72 | 72/72 |

### Keep phrases touched by category

| Category | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/letter: MedAnonymize rules+tagger | text/twocol: MedAnonymize rules | text/twocol: MedAnonymize rules+NER | text/twocol: MedAnonymize rules+tagger | text/paged: MedAnonymize rules | text/paged: MedAnonymize rules+NER | text/paged: MedAnonymize rules+tagger | scan/letter-clean: MedAnonymize rules | scan/letter-clean: MedAnonymize rules+NER | scan/letter-clean: MedAnonymize rules+tagger | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules+tagger | scan/letter-noisy: MedAnonymize rules | scan/letter-noisy: MedAnonymize rules+NER | scan/letter-noisy: MedAnonymize rules+tagger | scan/letter-fax: MedAnonymize rules | scan/letter-fax: MedAnonymize rules+NER | scan/letter-fax: MedAnonymize rules+tagger | scan/paged-noisy: MedAnonymize rules | scan/paged-noisy: MedAnonymize rules+NER | scan/paged-noisy: MedAnonymize rules+tagger |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| drug | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 |
| eponym | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 |
| relative_date | 0/48 | 4/48 | 0/48 | 0/48 | 4/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 4/48 | 0/48 | 0/48 | 5/48 | 0/48 | 0/48 | 4/48 | 0/48 | 0/48 | 3/48 | 1/48 | 0/48 | 0/48 | 0/48 |
| rule_trap | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 |
| score_fraction | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 |

### Persons distinguished (rules, text/letter)

Use each gold person's most frequent identifier among fully masked name mentions. Count distinct identifiers per letter, summed over letters; unmatched persons remain in the denominator. NOM and PRENOM with the same index count as one.

Plain: 24/48 (50.0%); numbered: 48/48 (100.0%). Repeated persons with exactly one index: 0/0.
