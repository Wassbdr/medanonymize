# Hard-set comparison

24 fictitious letters per split. CPU only: Intel(R) Xeon(R) Processor (8 logical CPUs; OMP thread limit 1); Linux-6.8.0-1060-aws-x86_64-with-glibc2.35; Python 3.11.18; Tesseract tesseract 4.1.1. Versions: pymupdf 2.2, pymupdf4llm 2.2, pillow 13.0.0, numpy 2.4.6, gliner 0.2.30, torch 2.15.0+cpu.
Text font: DejaVu Sans; note font: Times Italic.

Unaligned identifiers count as missed, even when extraction removed them from output. Document coverage means all gold identifiers are covered by detector spans; it does not test the final replacement policy. Timings exclude rendering, alignment and scoring. All keep phrases are counted, and regex traps are also reported separately.

## Family 2 held-out (seed 9353)

The ASCII referral memos are held out from tuning. Counts are recall, keep phrases touched and fully redacted documents.

All 480 native paged identifiers align before extraction cleanup. The native repeated-page cleanup removes common prefixes and suffixes from the extracted text, leaving 144 source annotations unaligned: 48 communes and 24 each of names, birth dates, IPPs and telephone numbers. Disabling only common-prefix/suffix removal still removes the 72 names, birth dates and IPPs through repeated-line filtering; disabling both filters aligns all 480. The scorer uses the cleaned Markdown, so the removed spans are extraction losses, not renderer, alignment or detector errors. The source gold and baseline totals are unchanged.

| Variant | System | Family 2 held-out |
| --- | --- | --- |
| text/letter | MedAnonymize rules | 165/240 (68.8%); 0/216; 0/24 |
| text/letter | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| text/twocol | MedAnonymize rules | 165/240 (68.8%); 0/216; 0/24 |
| text/twocol | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| text/paged | MedAnonymize rules | 243/480 (50.6%); 0/216; 0/24 |
| text/paged | MedAnonymize rules+NER | 336/480 (70.0%); 5/216; 0/24 |
| scan/letter-clean | MedAnonymize rules | 165/240 (68.8%); 0/216; 0/24 |
| scan/letter-clean | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| scan/letter-office | MedAnonymize rules | 165/240 (68.8%); 0/216; 0/24 |
| scan/letter-office | MedAnonymize rules+NER | 240/240 (100.0%); 4/216; 24/24 |
| scan/letter-noisy | MedAnonymize rules | 165/240 (68.8%); 0/216; 0/24 |
| scan/letter-noisy | MedAnonymize rules+NER | 240/240 (100.0%); 3/216; 24/24 |
| scan/letter-fax | MedAnonymize rules | 155/240 (64.6%); 0/216; 0/24 |
| scan/letter-fax | MedAnonymize rules+NER | 228/240 (95.0%); 6/216; 16/24 |
| scan/paged-noisy | MedAnonymize rules | 368/480 (76.7%); 0/216; 0/24 |
| scan/paged-noisy | MedAnonymize rules+NER | 478/480 (99.6%); 0/216; 22/24 |

### Detailed scores

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | Illegible lines | s/page | Detect only (s/doc) | Extract + detect (s/doc) | CPU s/doc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| text/letter | MedAnonymize rules | 165/240 (68.8%) | 0 | 68.8% | 88.3% | 0/216 | 0/168 | 0/24 | 0 | 0.153 | 0.001 | 0.153 | 0.567 |
| text/letter | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 0.949 | 0.797 | 0.949 | 1.545 |
| text/twocol | MedAnonymize rules | 165/240 (68.8%) | 0 | 68.8% | 88.3% | 0/216 | 0/168 | 0/24 | 0 | 0.198 | 0.001 | 0.198 | 0.671 |
| text/twocol | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 1.034 | 0.837 | 1.034 | 1.639 |
| text/paged | MedAnonymize rules | 243/480 (50.6%) | 144 | 72.3% | 88.3% | 0/216 | 0/168 | 0/24 | 0 | 0.126 | 0.001 | 0.252 | 1.213 |
| text/paged | MedAnonymize rules+NER | 336/480 (70.0%) | 144 | 100.0% | 75.1% | 5/216 | 5/168 | 0/24 | 0 | 0.528 | 0.804 | 1.055 | 2.142 |
| scan/letter-clean | MedAnonymize rules | 165/240 (68.8%) | 0 | 68.8% | 88.3% | 0/216 | 0/168 | 0/24 | 0 | 0.823 | 0.001 | 0.823 | 0.824 |
| scan/letter-clean | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 1.623 | 0.801 | 1.623 | 1.623 |
| scan/letter-office | MedAnonymize rules | 165/240 (68.8%) | 0 | 68.8% | 88.3% | 0/216 | 0/168 | 0/24 | 0 | 0.821 | 0.001 | 0.821 | 0.822 |
| scan/letter-office | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.8% | 4/216 | 4/168 | 24/24 | 0 | 1.642 | 0.822 | 1.642 | 1.643 |
| scan/letter-noisy | MedAnonymize rules | 165/240 (68.8%) | 0 | 68.8% | 88.3% | 0/216 | 0/168 | 0/24 | 0 | 1.190 | 0.001 | 1.190 | 1.195 |
| scan/letter-noisy | MedAnonymize rules+NER | 240/240 (100.0%) | 0 | 100.0% | 75.2% | 3/216 | 3/168 | 24/24 | 0 | 1.988 | 0.799 | 1.988 | 1.993 |
| scan/letter-fax | MedAnonymize rules | 155/240 (64.6%) | 6 | 66.2% | 87.5% | 0/216 | 0/168 | 0/24 | 0 | 0.805 | 0.001 | 0.805 | 1.160 |
| scan/letter-fax | MedAnonymize rules+NER | 228/240 (95.0%) | 6 | 97.4% | 71.0% | 6/216 | 6/168 | 16/24 | 0 | 1.593 | 0.789 | 1.593 | 2.149 |
| scan/paged-noisy | MedAnonymize rules | 368/480 (76.7%) | 0 | 76.7% | 77.3% | 0/216 | 0/168 | 0/24 | 0 | 0.855 | 0.002 | 1.709 | 1.717 |
| scan/paged-noisy | MedAnonymize rules+NER | 478/480 (99.6%) | 0 | 99.6% | 76.2% | 0/216 | 0/168 | 22/24 | 0 | 1.392 | 1.075 | 2.783 | 2.790 |

### Identifier recall by category

| Category | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/twocol: MedAnonymize rules | text/twocol: MedAnonymize rules+NER | text/paged: MedAnonymize rules | text/paged: MedAnonymize rules+NER | scan/letter-clean: MedAnonymize rules | scan/letter-clean: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-noisy: MedAnonymize rules | scan/letter-noisy: MedAnonymize rules+NER | scan/letter-fax: MedAnonymize rules | scan/letter-fax: MedAnonymize rules+NER | scan/paged-noisy: MedAnonymize rules | scan/paged-noisy: MedAnonymize rules+NER |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| addr_partial | 9/24 | 24/24 | 9/24 | 24/24 | 9/24 | 24/24 | 9/24 | 24/24 | 9/24 | 24/24 | 9/24 | 24/24 | 9/24 | 24/24 | 9/24 | 24/24 |
| city_cue | n/a | n/a | n/a | n/a | 0/48 (48 unaligned) | 0/48 (48 unaligned) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 48/48 | 48/48 |
| city_nocue | 24/48 | 48/48 | 24/48 | 48/48 | 24/48 | 48/48 | 24/48 | 48/48 | 24/48 | 48/48 | 24/48 | 48/48 | 24/48 | 48/48 | 24/48 | 48/48 |
| date_birth | 24/24 | 24/24 | 24/24 | 24/24 | 48/72 (24 unaligned) | 48/72 (24 unaligned) | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 |
| hospital | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 |
| id_std | 24/24 | 24/24 | 24/24 | 24/24 | 48/72 (24 unaligned) | 48/72 (24 unaligned) | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 16/24 (3 unaligned) | 16/24 (3 unaligned) | 71/72 | 71/72 |
| mail | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 23/24 | 24/24 | 24/24 | 24/24 |
| name_lower | 12/48 | 48/48 | 12/48 | 48/48 | 12/48 | 48/48 | 12/48 | 48/48 | 12/48 | 48/48 | 12/48 | 48/48 | 11/48 (3 unaligned) | 44/48 (3 unaligned) | 12/48 | 47/48 |
| name_nocue | n/a | n/a | n/a | n/a | 6/48 (24 unaligned) | 24/48 (24 unaligned) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 12/48 | 48/48 |
| tel | 24/24 | 24/24 | 24/24 | 24/24 | 48/72 (24 unaligned) | 48/72 (24 unaligned) | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 72/72 | 72/72 |

### Identifier recall by zone

| Zone | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/twocol: MedAnonymize rules | text/twocol: MedAnonymize rules+NER | text/paged: MedAnonymize rules | text/paged: MedAnonymize rules+NER | scan/letter-clean: MedAnonymize rules | scan/letter-clean: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-noisy: MedAnonymize rules | scan/letter-noisy: MedAnonymize rules+NER | scan/letter-fax: MedAnonymize rules | scan/letter-fax: MedAnonymize rules+NER | scan/paged-noisy: MedAnonymize rules | scan/paged-noisy: MedAnonymize rules+NER |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| banner | n/a | n/a | n/a | n/a | 78/240 (144 unaligned) | 96/240 (144 unaligned) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 203/240 | 239/240 |
| body | 63/120 | 120/120 | 63/120 | 120/120 | 63/120 | 120/120 | 63/120 | 120/120 | 63/120 | 120/120 | 63/120 | 120/120 | 55/120 (6 unaligned) | 108/120 (6 unaligned) | 63/120 | 119/120 |
| letterhead | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 | 48/48 |
| signature | 54/72 | 72/72 | 54/72 | 72/72 | 54/72 | 72/72 | 54/72 | 72/72 | 54/72 | 72/72 | 54/72 | 72/72 | 52/72 | 72/72 | 54/72 | 72/72 |

### Keep phrases touched by category

| Category | text/letter: MedAnonymize rules | text/letter: MedAnonymize rules+NER | text/twocol: MedAnonymize rules | text/twocol: MedAnonymize rules+NER | text/paged: MedAnonymize rules | text/paged: MedAnonymize rules+NER | scan/letter-clean: MedAnonymize rules | scan/letter-clean: MedAnonymize rules+NER | scan/letter-office: MedAnonymize rules | scan/letter-office: MedAnonymize rules+NER | scan/letter-noisy: MedAnonymize rules | scan/letter-noisy: MedAnonymize rules+NER | scan/letter-fax: MedAnonymize rules | scan/letter-fax: MedAnonymize rules+NER | scan/paged-noisy: MedAnonymize rules | scan/paged-noisy: MedAnonymize rules+NER |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| drug | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 |
| eponym | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 |
| relative_date | 0/48 | 4/48 | 0/48 | 4/48 | 0/48 | 5/48 | 0/48 | 4/48 | 0/48 | 4/48 | 0/48 | 3/48 | 0/48 | 6/48 | 0/48 | 0/48 |
| rule_trap | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 |
| score_fraction | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 |

### Persons distinguished (rules, text/letter)

Use each gold person's most frequent identifier among fully masked name mentions. Count distinct identifiers per letter, summed over letters; unmatched persons remain in the denominator. NOM and PRENOM with the same index count as one.

Plain: 12/48 (25.0%); numbered: 12/48 (25.0%). Repeated persons with exactly one index: 0/0.
