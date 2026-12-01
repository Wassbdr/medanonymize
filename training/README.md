# Local tagger

`python -m training.train --names DIR --out DIR` fine-tunes a French encoder for token
classification on synthetic text and writes the model to `--out`. Nothing is uploaded and
the weights (about 420 MB) are not in the repository: they are rebuilt by this script, in
about 45 minutes (2,600 s measured) on 8 CPU threads.

MedAnonymize loads the model from `MEDANONYMIZE_TAGGER`, or from `medanonymize-tagger` next
to the user model directory, with `--mode rules+tagger`. The rules run first and the
clinical guards filter what the model adds.

## Sources and licences, checked at source

| Source | Use | Licence |
| --- | --- | --- |
| `almanach/camembert-base`, revision `a75967561c78f2aa81cc41045378d3b4ee25af9e` | encoder | MIT (model card on the Hugging Face Hub) |
| eds-pseudo `data/templates.txt`, commit `844a6cbb` | dev templates only (`benchmarks/independent/split.json`) | BSD-3-Clause (`benchmarks/independent/LICENSE.eds-pseudo`) |
| INSEE, first names since 1900 (`nat2022.csv`) | replacement first names | Licence Ouverte 2.0. Source : Insee |
| INSEE, surnames 1891 to 2000 (`noms2008nat_txt.txt`) | replacement surnames | Licence Ouverte 2.0. Source : Insee |
| INSEE, Code officiel géographique 2025 (bundled `communes.txt.gz`) | replacement communes | Licence Ouverte 2.0. Source : Insee |
| Family 1 and family 2 generators of this repository | letters and memos | this repository |

The two INSEE name files hold aggregated counts, not individuals. `--names` must contain
them unmodified; their SHA-256 is checked (`training/data.py`, `SOURCES`). The eds-pseudo
generator also draws names from the INSEE register of deceased persons, which lists
individuals: it is not used here. The gated eds-pseudo weights are never downloaded.

## What the model never sees

- the held-out templates of the independent set;
- the dev and held-out seeds of family 1 (7001, 7919) and the held-out seed of family 2.
