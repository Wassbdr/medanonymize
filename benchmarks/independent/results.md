# Independent held-out set

225 annotated snippets (54965 characters) from [`data/templates.txt`](https://github.com/aphp/eds-pseudo/blob/844a6cbb3280c53d008559733e2fccc986d5e1f5/data/templates.txt) of aphp/eds-pseudo, BSD-3-Clause, commit `844a6cb`, vendored unchanged. Its authors describe the text as entirely fictitious. They wrote the snippets and the annotations; nobody who wrote the MedAnonymize rules did.

Reporting only: no rule, guard or threshold was tuned on this set, and it was scored once the rules were frozen. Each system receives the snippet text directly, without PDF rendering. The set has no keep phrases, so over-masking is reported as character precision. The source generator, which substitutes names drawn from public civil registers, is not used. No model weights from that project are involved.

Regenerate: `python -m benchmarks.independent --all-systems`

| System | Recall | Fully redacted snippets | Char precision | ms/snippet |
| --- | --- | --- | --- | ---: |
| MedAnonymize rules | 1187/1925 (61.7%) | 76/225 | 91.2% | 1.6 |
| MedAnonymize rules+NER | 1651/1925 (85.8%) | 128/225 | 80.7% | 573.5 |
| Presidio repo config | 1275/1925 (66.2%) | 57/225 | 65.9% | 11.4 |
| Presidio + French recognizers | 1514/1925 (78.6%) | 93/225 | 66.9% | 7.4 |
| spaCy fr_core_news_lg | 852/1925 (44.3%) | 16/225 | 54.0% | 6.5 |
| Philter stock | 1339/1925 (69.6%) | 57/225 | 50.1% | 137.1 |
| GLiNER alone | 1588/1925 (82.5%) | 120/225 | 79.7% | 687.1 |

## Recall by annotated label

| Label | Count | MedAnonymize rules | MedAnonymize rules+NER | Presidio repo config | Presidio + French recognizers | spaCy fr_core_news_lg | Philter stock | GLiNER alone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NOM | 435 | 53.3% | 97.7% | 79.3% | 88.5% | 79.3% | 93.8% | 97.5% |
| PRENOM | 423 | 48.7% | 96.0% | 80.9% | 89.4% | 80.9% | 86.5% | 95.7% |
| DATE | 351 | 67.5% | 75.2% | 58.4% | 69.2% | 9.7% | 61.8% | 78.6% |
| TEL | 191 | 91.1% | 91.1% | 88.0% | 91.1% | 2.6% | 9.4% | 60.7% |
| VILLE | 87 | 58.6% | 73.6% | 67.8% | 75.9% | 67.8% | 78.2% | 83.9% |
| DATE_NAISSANCE | 82 | 62.2% | 67.1% | 45.1% | 57.3% | 0.0% | 46.3% | 68.3% |
| HOPITAL | 65 | 67.7% | 90.8% | 72.3% | 72.3% | 72.3% | 44.6% | 86.2% |
| ADRESSE | 62 | 66.1% | 75.8% | 3.2% | 85.5% | 3.2% | 21.0% | 74.2% |
| ZIP | 61 | 91.8% | 96.7% | 3.3% | 54.1% | 3.3% | 91.8% | 78.7% |
| MAIL | 60 | 96.7% | 98.3% | 91.7% | 98.3% | 13.3% | 95.0% | 93.3% |
| SECU | 42 | 28.6% | 28.6% | 14.3% | 2.4% | 2.4% | 11.9% | 14.3% |
| IPP | 39 | 33.3% | 38.5% | 10.3% | 35.9% | 10.3% | 97.4% | 48.7% |
| NDA | 27 | 44.4% | 44.4% | 11.1% | 51.9% | 11.1% | 96.3% | 25.9% |
