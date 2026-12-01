# Independent set, held-out part

95 annotated snippets (27519 characters) from [`data/templates.txt`](https://github.com/aphp/eds-pseudo/blob/844a6cbb3280c53d008559733e2fccc986d5e1f5/data/templates.txt) of aphp/eds-pseudo, BSD-3-Clause, commit `844a6cb`, vendored unchanged. Its authors describe the text as entirely fictitious. They wrote the snippets and the annotations; nobody who wrote the MedAnonymize rules did.

Held-out part of the seeded split in `split.json`: no rule, guard, threshold or training example comes from these snippets, and they were scored once everything else was frozen. Each system receives the snippet text directly, without PDF rendering. The set has no keep phrases, so over-masking is reported as character precision. No model weights from that project are involved.

Regenerate: `python -m benchmarks.independent --all-systems --split heldout`

| System | Recall | Fully redacted snippets | Char precision | ms/snippet |
| --- | --- | --- | --- | ---: |
| MedAnonymize rules | 768/890 (86.3%) | 56/95 | 92.8% | 3.1 |
| MedAnonymize rules+NER | 835/890 (93.8%) | 69/95 | 81.0% | 1596.8 |
| MedAnonymize rules+tagger | 877/890 (98.5%) | 85/95 | 87.4% | 63.6 |
| Presidio repo config | 627/890 (70.4%) | 29/95 | 64.7% | 13.6 |
| Presidio + French recognizers | 744/890 (83.6%) | 46/95 | 66.0% | 8.3 |
| spaCy fr_core_news_lg | 394/890 (44.3%) | 8/95 | 51.1% | 7.7 |
| Philter stock | 612/890 (68.8%) | 24/95 | 46.7% | 143.1 |
| GLiNER alone | 774/890 (87.0%) | 54/95 | 79.5% | 219.6 |

## Recall by annotated label

| Label | Count | MedAnonymize rules | MedAnonymize rules+NER | MedAnonymize rules+tagger | Presidio repo config | Presidio + French recognizers | spaCy fr_core_news_lg | Philter stock | GLiNER alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NOM | 182 | 91.8% | 99.5% | 100.0% | 85.2% | 95.1% | 85.2% | 91.8% | 96.7% |
| PRENOM | 178 | 86.0% | 98.9% | 98.9% | 84.8% | 93.8% | 84.8% | 84.8% | 98.9% |
| DATE | 170 | 80.6% | 87.1% | 98.2% | 59.4% | 72.9% | 9.4% | 63.5% | 86.5% |
| TEL | 108 | 92.6% | 92.6% | 97.2% | 92.6% | 93.5% | 4.6% | 9.3% | 63.0% |
| VILLE | 44 | 59.1% | 75.0% | 100.0% | 72.7% | 81.8% | 72.7% | 79.5% | 86.4% |
| MAIL | 42 | 97.6% | 100.0% | 100.0% | 90.5% | 100.0% | 16.7% | 92.9% | 97.6% |
| HOPITAL | 33 | 75.8% | 97.0% | 90.9% | 66.7% | 66.7% | 66.7% | 45.5% | 90.9% |
| DATE_NAISSANCE | 31 | 96.8% | 96.8% | 96.8% | 58.1% | 77.4% | 0.0% | 61.3% | 83.9% |
| ADRESSE | 30 | 73.3% | 83.3% | 100.0% | 3.3% | 90.0% | 3.3% | 20.0% | 96.7% |
| ZIP | 29 | 96.6% | 100.0% | 100.0% | 3.4% | 44.8% | 3.4% | 96.6% | 86.2% |
| IPP | 19 | 94.7% | 94.7% | 94.7% | 10.5% | 42.1% | 10.5% | 94.7% | 52.6% |
| NDA | 13 | 92.3% | 92.3% | 100.0% | 7.7% | 46.2% | 7.7% | 92.3% | 23.1% |
| SECU | 11 | 81.8% | 81.8% | 100.0% | 45.5% | 9.1% | 9.1% | 36.4% | 45.5% |
