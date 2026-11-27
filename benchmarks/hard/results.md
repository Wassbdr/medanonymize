# Hard-set comparison

24 fictitious letters per split. CPU only: Intel(R) Xeon(R) Processor (8 logical CPUs; OMP thread limit 1); Linux-6.8.0-1060-aws-x86_64-with-glibc2.35; Python 3.11.18; Tesseract tesseract 4.1.1; pymupdf 2.2, pymupdf4llm 2.2, pillow 13.0.0, numpy 2.4.6.
Text font: DejaVu Sans; note font: Times Italic.

Unaligned identifiers count as missed, even when extraction removed them from output. Document coverage means all gold identifiers are covered by detector spans; it does not test the final replacement policy. Time includes extraction and detection, not rendering, alignment or scoring. All keep phrases are counted, and regex traps are also reported separately.

## Held-out (seed 7919)

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | s/doc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: |
| text/letter | MedAnonymize rules | 735/1584 (46.4%) | 9 | 46.7% | 79.0% | 222/492 | 54/324 | 0/24 | 0.736 |
| text/twocol | MedAnonymize rules | 733/1584 (46.3%) | 4 | 46.4% | 78.2% | 223/492 | 55/324 | 0/24 | 0.286 |
| text/paged | MedAnonymize rules | 815/1824 (44.7%) | 146 | 48.6% | 79.0% | 223/492 | 55/324 | 0/24 | 0.338 |
| scan/letter-clean | MedAnonymize rules | 641/1584 (40.5%) | 245 | 47.9% | 77.6% | 201/492 | 54/324 | 0/24 | 1.841 |
| scan/letter-office | MedAnonymize rules | 667/1584 (42.1%) | 213 | 48.7% | 76.9% | 201/492 | 55/324 | 0/24 | 1.796 |
| scan/letter-noisy | MedAnonymize rules | 611/1584 (38.6%) | 193 | 43.9% | 73.9% | 175/492 | 44/324 | 0/24 | 2.502 |
| scan/letter-fax | MedAnonymize rules | 533/1584 (33.6%) | 322 | 42.2% | 74.4% | 170/492 | 45/324 | 0/24 | 2.050 |
| scan/paged-noisy | MedAnonymize rules | 774/1824 (42.4%) | 259 | 49.5% | 78.0% | 178/492 | 49/324 | 0/24 | 3.128 |

### Identifier recall by category

| Category | text/letter | text/twocol | text/paged | scan/letter-clean | scan/letter-office | scan/letter-noisy | scan/letter-fax | scan/paged-noisy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| addr_full | 29/29 | 29/29 | 29/29 | 24/29 (4 unaligned) | 23/29 (6 unaligned) | 9/29 (13 unaligned) | 5/29 (24 unaligned) | 24/29 (5 unaligned) |
| addr_partial | 0/43 | 0/43 | 0/43 | 0/43 | 0/43 | 0/43 | 0/43 | 0/43 |
| age89 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 | 1/12 | 0/12 |
| city_cue | 23/36 | 23/36 | 49/84 (22 unaligned) | 22/36 | 23/36 | 13/36 | 0/36 (4 unaligned) | 43/84 (25 unaligned) |
| city_nocue | 0/60 | 0/60 | 0/60 | 0/60 | 0/60 | 0/60 | 2/60 | 0/60 |
| city_word | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 22/24 | 23/24 | 22/24 (1 unaligned) |
| date_birth | 24/24 | 24/24 | 48/72 (24 unaligned) | 10/24 (14 unaligned) | 5/24 (18 unaligned) | 14/24 (10 unaligned) | 16/24 (3 unaligned) | 46/72 (24 unaligned) |
| date_full | 120/120 | 87/120 | 120/120 | 115/120 (5 unaligned) | 120/120 | 99/120 (16 unaligned) | 108/120 (11 unaligned) | 97/120 (21 unaligned) |
| date_prose | 64/168 | 64/168 | 64/168 | 64/168 | 66/168 | 63/168 (1 unaligned) | 66/168 (19 unaligned) | 64/168 |
| hospital | 14/48 | 14/48 (1 unaligned) | 14/48 | 18/48 (16 unaligned) | 14/48 (24 unaligned) | 14/48 (24 unaligned) | 13/48 (24 unaligned) | 14/48 (4 unaligned) |
| hospital_nocue | 8/24 | 8/24 | 8/24 | 8/24 | 8/24 | 8/24 | 7/24 | 8/24 |
| id_rare | 66/192 | 66/192 | 66/192 | 65/192 (47 unaligned) | 74/192 (31 unaligned) | 73/192 (18 unaligned) | 65/192 (25 unaligned) | 66/192 (24 unaligned) |
| id_std | 25/72 | 25/72 | 26/120 (24 unaligned) | 7/72 (41 unaligned) | 17/72 (16 unaligned) | 17/72 (14 unaligned) | 22/72 (10 unaligned) | 32/120 (52 unaligned) |
| mail | 37/48 | 37/48 | 37/48 | 37/48 | 37/48 | 26/48 (4 unaligned) | 6/48 (24 unaligned) | 31/48 (6 unaligned) |
| mail_obfuscated | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 |
| name_common_word | 18/26 | 18/26 | 18/26 | 11/26 (7 unaligned) | 12/26 (7 unaligned) | 12/26 (6 unaligned) | 7/26 (6 unaligned) | 19/26 (1 unaligned) |
| name_compound | 13/26 | 13/26 | 13/26 | 9/26 (7 unaligned) | 8/26 (7 unaligned) | 9/26 (7 unaligned) | 4/26 (7 unaligned) | 13/26 (1 unaligned) |
| name_cue | 44/55 | 44/55 | 44/55 | 22/55 (24 unaligned) | 22/55 (24 unaligned) | 23/55 (23 unaligned) | 22/55 (24 unaligned) | 45/55 |
| name_disease | 19/26 | 18/26 | 18/26 | 11/26 (7 unaligned) | 9/26 (7 unaligned) | 11/26 (6 unaligned) | 6/26 (6 unaligned) | 18/26 |
| name_initials | 13/96 (9 unaligned) | 46/96 | 38/96 (1 unaligned) | 14/96 (21 unaligned) | 21/96 (18 unaligned) | 24/96 (10 unaligned) | 45/96 (6 unaligned) | 28/96 (3 unaligned) |
| name_lower | 0/14 | 0/14 | 0/14 | 0/14 (6 unaligned) | 0/14 (8 unaligned) | 0/14 | 0/14 (4 unaligned) | 1/14 (6 unaligned) |
| name_nocue | 33/182 | 33/182 (3 unaligned) | 39/230 (27 unaligned) | 30/182 (31 unaligned) | 32/182 (41 unaligned) | 29/182 (30 unaligned) | 39/182 (34 unaligned) | 51/230 (32 unaligned) |
| name_rare | 19/25 | 18/25 | 18/25 | 11/25 (7 unaligned) | 11/25 (6 unaligned) | 11/25 (6 unaligned) | 10/25 (6 unaligned) | 18/25 |
| name_upper | 0/13 | 0/13 | 0/13 | 1/13 | 1/13 | 1/13 (1 unaligned) | 0/13 | 0/13 (2 unaligned) |
| profession | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 |
| tel | 113/113 | 113/113 | 113/161 (48 unaligned) | 109/113 (3 unaligned) | 111/113 | 106/113 (2 unaligned) | 61/113 (47 unaligned) | 105/161 (51 unaligned) |
| tel_short | 0/24 | 0/24 | 0/24 | 0/24 (3 unaligned) | 0/24 | 0/24 | 0/24 (14 unaligned) | 0/24 |
| url | 0/24 | 0/24 | 0/24 | 0/24 (2 unaligned) | 0/24 | 0/24 (1 unaligned) | 0/24 | 0/24 (1 unaligned) |
| zip | 29/29 | 29/29 | 29/29 | 29/29 | 29/29 | 27/29 (1 unaligned) | 5/29 (24 unaligned) | 29/29 |

### Identifier recall by zone

| Zone | text/letter | text/twocol | text/paged | scan/letter-clean | scan/letter-office | scan/letter-noisy | scan/letter-fax | scan/paged-noisy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| banner | n/a | n/a | 57/240 (145 unaligned) | n/a | n/a | n/a | n/a | 79/240 (135 unaligned) |
| body | 334/785 (9 unaligned) | 365/785 | 357/785 (1 unaligned) | 331/785 (18 unaligned) | 342/785 (12 unaligned) | 334/785 (6 unaligned) | 347/785 (3 unaligned) | 342/785 (12 unaligned) |
| handnote | 45/96 | 45/96 | 45/96 | 44/96 | 42/96 | 43/96 (1 unaligned) | 17/96 (49 unaligned) | 51/96 |
| letterhead | 164/264 | 164/264 (1 unaligned) | 164/264 | 114/264 (117 unaligned) | 117/264 (115 unaligned) | 74/264 (124 unaligned) | 0/264 (231 unaligned) | 141/264 (21 unaligned) |
| signature | 95/192 | 95/192 | 95/192 | 91/192 (9 unaligned) | 91/192 (9 unaligned) | 95/192 (7 unaligned) | 71/192 (18 unaligned) | 94/192 (3 unaligned) |
| table | 97/247 | 64/247 (3 unaligned) | 97/247 | 61/247 (101 unaligned) | 75/247 (77 unaligned) | 65/247 (55 unaligned) | 98/247 (21 unaligned) | 67/247 (88 unaligned) |

### Keep phrases touched by category

| Category | text/letter | text/twocol | text/paged | scan/letter-clean | scan/letter-office | scan/letter-noisy | scan/letter-fax | scan/paged-noisy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| age_normal | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 7/12 | 12/12 |
| commune_trap | 18/24 | 18/24 | 18/24 | 18/24 | 18/24 | 14/24 (8 unaligned) | 15/24 | 13/24 (5 unaligned) |
| drug | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 (8 unaligned) | 0/48 (12 unaligned) | 0/48 (13 unaligned) |
| eponym | 0/96 | 0/96 (3 unaligned) | 0/96 (1 unaligned) | 0/96 | 0/96 | 0/96 (15 unaligned) | 1/96 (2 unaligned) | 0/96 (13 unaligned) |
| eponym_bare | 0/16 (8 unaligned) | 0/16 | 0/16 (1 unaligned) | 0/16 (11 unaligned) | 0/16 (9 unaligned) | 0/16 (3 unaligned) | 0/16 (1 unaligned) | 0/16 |
| relative_date | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 (2 unaligned) | 0/48 (2 unaligned) | 0/48 |
| rule_trap | 168/168 | 168/168 | 168/168 | 147/168 (19 unaligned) | 146/168 (22 unaligned) | 131/168 (34 unaligned) | 125/168 (21 unaligned) | 129/168 (35 unaligned) |
| score_fraction | 24/72 | 24/72 | 24/72 | 23/72 | 24/72 | 18/72 (16 unaligned) | 21/72 (2 unaligned) | 24/72 (9 unaligned) |
| word_collision | 0/8 (7 unaligned) | 1/8 | 1/8 (3 unaligned) | 1/8 (3 unaligned) | 1/8 (2 unaligned) | 0/8 (3 unaligned) | 1/8 | 0/8 (4 unaligned) |

## Dev (seed 7001)

| Variant | System | Recall | Unaligned | Recall on aligned | Char precision | Keep touched | Non-trap keep touched | Fully redacted | s/doc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ---: |
| text/letter | MedAnonymize rules | 731/1584 (46.1%) | 9 | 46.4% | 79.2% | 224/492 | 56/324 | 0/24 | 0.313 |
| text/twocol | MedAnonymize rules | 734/1584 (46.3%) | 7 | 46.5% | 78.5% | 224/492 | 56/324 | 0/24 | 0.335 |
| text/paged | MedAnonymize rules | 809/1824 (44.4%) | 149 | 48.3% | 79.3% | 224/492 | 56/324 | 0/24 | 0.378 |
| scan/letter-clean | MedAnonymize rules | 644/1584 (40.7%) | 235 | 47.7% | 77.9% | 204/492 | 56/324 | 0/24 | 1.870 |
| scan/letter-office | MedAnonymize rules | 669/1584 (42.2%) | 223 | 49.2% | 77.4% | 201/492 | 56/324 | 0/24 | 1.922 |
| scan/letter-noisy | MedAnonymize rules | 600/1584 (37.9%) | 203 | 43.4% | 74.4% | 167/492 | 37/324 | 0/24 | 2.468 |
| scan/letter-fax | MedAnonymize rules | 533/1584 (33.6%) | 314 | 42.0% | 70.9% | 188/492 | 50/324 | 0/24 | 2.142 |
| scan/paged-noisy | MedAnonymize rules | 749/1824 (41.1%) | 284 | 48.6% | 76.9% | 182/492 | 51/324 | 0/24 | 3.269 |

### Identifier recall by category

| Category | text/letter | text/twocol | text/paged | scan/letter-clean | scan/letter-office | scan/letter-noisy | scan/letter-fax | scan/paged-noisy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| addr_full | 29/29 | 29/29 | 29/29 | 28/29 (1 unaligned) | 23/29 (5 unaligned) | 13/29 (10 unaligned) | 5/29 (24 unaligned) | 24/29 (5 unaligned) |
| addr_partial | 0/43 | 0/43 | 0/43 | 0/43 | 0/43 | 0/43 | 0/43 | 0/43 |
| age89 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 | 0/12 |
| city_cue | 23/36 | 23/36 | 49/84 (22 unaligned) | 22/36 | 22/36 | 15/36 (1 unaligned) | 1/36 (3 unaligned) | 41/84 (27 unaligned) |
| city_nocue | 0/60 | 0/60 | 0/60 | 1/60 | 0/60 | 1/60 (1 unaligned) | 1/60 | 1/60 |
| city_word | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 20/24 | 22/24 | 19/24 (3 unaligned) |
| date_birth | 24/24 | 24/24 | 48/72 (24 unaligned) | 8/24 (14 unaligned) | 4/24 (19 unaligned) | 9/24 (14 unaligned) | 14/24 (4 unaligned) | 32/72 (40 unaligned) |
| date_full | 120/120 | 89/120 (1 unaligned) | 120/120 | 118/120 (2 unaligned) | 120/120 | 96/120 (16 unaligned) | 109/120 (8 unaligned) | 98/120 (22 unaligned) |
| date_prose | 64/168 | 64/168 | 64/168 | 64/168 | 64/168 | 61/168 (1 unaligned) | 70/168 (22 unaligned) | 64/168 |
| hospital | 14/48 | 14/48 | 14/48 | 16/48 (17 unaligned) | 14/48 (24 unaligned) | 14/48 (25 unaligned) | 14/48 (24 unaligned) | 15/48 (6 unaligned) |
| hospital_nocue | 8/24 | 8/24 | 8/24 | 8/24 | 8/24 | 8/24 | 8/24 | 8/24 |
| id_rare | 66/192 | 66/192 | 66/192 | 66/192 (45 unaligned) | 75/192 (35 unaligned) | 75/192 (17 unaligned) | 76/192 (24 unaligned) | 67/192 (25 unaligned) |
| id_std | 25/72 | 25/72 | 26/120 (24 unaligned) | 8/72 (47 unaligned) | 21/72 (25 unaligned) | 20/72 (14 unaligned) | 21/72 (12 unaligned) | 29/120 (55 unaligned) |
| mail | 39/48 | 39/48 | 39/48 | 39/48 | 39/48 | 28/48 (3 unaligned) | 7/48 (25 unaligned) | 32/48 (7 unaligned) |
| mail_obfuscated | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 | 0/7 |
| name_common_word | 18/26 | 18/26 | 18/26 | 12/26 (7 unaligned) | 12/26 (7 unaligned) | 12/26 (6 unaligned) | 8/26 (6 unaligned) | 17/26 |
| name_compound | 15/26 | 14/26 | 14/26 | 10/26 (9 unaligned) | 10/26 (9 unaligned) | 10/26 (6 unaligned) | 5/26 (6 unaligned) | 14/26 (1 unaligned) |
| name_cue | 45/55 | 45/55 | 45/55 | 21/55 (23 unaligned) | 24/55 (23 unaligned) | 23/55 (23 unaligned) | 20/55 (24 unaligned) | 46/55 (2 unaligned) |
| name_disease | 19/26 | 18/26 | 18/26 | 12/26 (6 unaligned) | 12/26 (6 unaligned) | 12/26 (8 unaligned) | 5/26 (6 unaligned) | 18/26 (1 unaligned) |
| name_initials | 8/96 (9 unaligned) | 44/96 | 33/96 (4 unaligned) | 8/96 (17 unaligned) | 15/96 (14 unaligned) | 15/96 (10 unaligned) | 37/96 (4 unaligned) | 19/96 (1 unaligned) |
| name_lower | 0/14 | 0/14 | 0/14 | 0/14 (7 unaligned) | 0/14 (8 unaligned) | 0/14 (1 unaligned) | 0/14 | 3/14 (2 unaligned) |
| name_nocue | 30/182 | 30/182 (4 unaligned) | 34/230 (27 unaligned) | 31/182 (23 unaligned) | 31/182 (41 unaligned) | 20/182 (34 unaligned) | 32/182 (32 unaligned) | 53/230 (37 unaligned) |
| name_rare | 18/25 | 18/25 | 18/25 | 10/25 (7 unaligned) | 12/25 (6 unaligned) | 12/25 (7 unaligned) | 9/25 (6 unaligned) | 17/25 |
| name_upper | 0/13 | 0/13 (2 unaligned) | 0/13 | 1/13 (1 unaligned) | 1/13 | 0/13 (1 unaligned) | 0/13 (2 unaligned) | 0/13 (2 unaligned) |
| profession | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 |
| tel | 113/113 | 113/113 | 113/161 (48 unaligned) | 109/113 (4 unaligned) | 110/113 | 107/113 (1 unaligned) | 59/113 (46 unaligned) | 103/161 (48 unaligned) |
| tel_short | 0/24 | 0/24 | 0/24 | 0/24 (4 unaligned) | 0/24 | 1/24 (1 unaligned) | 1/24 (16 unaligned) | 0/24 |
| url | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 (2 unaligned) | 0/24 (1 unaligned) | 0/24 |
| zip | 29/29 | 29/29 | 29/29 | 28/29 (1 unaligned) | 28/29 (1 unaligned) | 28/29 (1 unaligned) | 9/29 (19 unaligned) | 29/29 |

### Identifier recall by zone

| Zone | text/letter | text/twocol | text/paged | scan/letter-clean | scan/letter-office | scan/letter-noisy | scan/letter-fax | scan/paged-noisy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| banner | n/a | n/a | 55/240 (145 unaligned) | n/a | n/a | n/a | n/a | 71/240 (153 unaligned) |
| body | 329/785 (9 unaligned) | 363/785 | 352/785 (4 unaligned) | 327/785 (16 unaligned) | 335/785 (13 unaligned) | 317/785 (16 unaligned) | 332/785 (10 unaligned) | 334/785 (7 unaligned) |
| handnote | 47/96 | 47/96 | 47/96 | 48/96 | 45/96 | 45/96 (1 unaligned) | 15/96 (51 unaligned) | 51/96 |
| letterhead | 164/264 | 164/264 | 164/264 | 114/264 (112 unaligned) | 117/264 (115 unaligned) | 85/264 (116 unaligned) | 8/264 (225 unaligned) | 139/264 (30 unaligned) |
| signature | 94/192 | 94/192 | 94/192 | 92/192 (6 unaligned) | 94/192 (5 unaligned) | 95/192 (4 unaligned) | 84/192 (6 unaligned) | 93/192 (1 unaligned) |
| table | 97/247 | 66/247 (7 unaligned) | 97/247 | 63/247 (101 unaligned) | 78/247 (90 unaligned) | 58/247 (66 unaligned) | 94/247 (22 unaligned) | 61/247 (93 unaligned) |

### Keep phrases touched by category

| Category | text/letter | text/twocol | text/paged | scan/letter-clean | scan/letter-office | scan/letter-noisy | scan/letter-fax | scan/paged-noisy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| age_normal | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 11/12 | 10/12 (1 unaligned) | 12/12 |
| commune_trap | 18/24 | 18/24 | 18/24 | 18/24 | 18/24 | 10/24 (10 unaligned) | 14/24 (4 unaligned) | 14/24 (5 unaligned) |
| drug | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 (7 unaligned) | 0/48 (16 unaligned) | 0/48 (9 unaligned) |
| eponym | 2/96 (2 unaligned) | 2/96 (1 unaligned) | 2/96 (8 unaligned) | 2/96 | 2/96 | 2/96 (30 unaligned) | 2/96 (2 unaligned) | 2/96 (13 unaligned) |
| eponym_bare | 0/20 (16 unaligned) | 0/20 | 0/20 (5 unaligned) | 0/20 (16 unaligned) | 0/20 (13 unaligned) | 0/20 (8 unaligned) | 0/20 (1 unaligned) | 0/20 (2 unaligned) |
| relative_date | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 | 0/48 (3 unaligned) | 0/48 |
| rule_trap | 168/168 | 168/168 | 168/168 | 148/168 (19 unaligned) | 145/168 (23 unaligned) | 130/168 (34 unaligned) | 138/168 (9 unaligned) | 131/168 (34 unaligned) |
| score_fraction | 24/72 | 24/72 | 24/72 | 24/72 | 24/72 | 14/72 (31 unaligned) | 24/72 | 23/72 (18 unaligned) |
| word_collision | 0/4 (3 unaligned) | 0/4 | 0/4 (2 unaligned) | 0/4 (1 unaligned) | 0/4 (2 unaligned) | 0/4 (2 unaligned) | 0/4 | 0/4 (2 unaligned) |
