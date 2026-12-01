# Optional local named entity recognition

`rules+ner` combines the existing rules with the public multilingual GLiNER
model on CPU. It is opt-in: `auto` continues to select between the existing
local model and the rules. Numbers and IDs are handled by the rules, while
clinical guards reject proposed model spans overlapping protected expressions.
Review outputs before sharing them.

## Install and run

On Linux with CPU-only PyTorch, install the lock and then the project:

```sh
python -m pip install -r requirements-ner.lock
python -m pip install --no-deps .
medanonymize download-ner
medanonymize sample.pdf -o review.txt --mode rules+ner
```

For platforms without the locked CPU PyTorch wheel, install the appropriate
CPU wheel from the [PyTorch CPU index](https://download.pytorch.org/whl/cpu)
first, then install `pip install '.[ner]'`. The download is about 1.16 GB.
The command fetches the GLiNER weights and the base encoder's configuration
and tokenizer, not the base encoder weights. The model is stored under the
user data directory (on Linux, normally
`~/.local/share/medanonymize/models/gliner-multi-pii-v1`). Set
`MEDANONYMIZE_HOME` to override the user data root. After download, inference
uses the local directory with `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`,
and `local_files_only=True`; a missing model produces an error.

## Licence verification at source

| Artifact | Exact source licence string | Source |
| --- | --- | --- |
| `urchade/gliner_multi_pii-v1` | `apache-2.0` | [Hugging Face API](https://huggingface.co/api/models/urchade/gliner_multi_pii-v1), [model card](https://huggingface.co/urchade/gliner_multi_pii-v1) |
| `microsoft/mdeberta-v3-base` | `mit` | [Hugging Face API](https://huggingface.co/api/models/microsoft/mdeberta-v3-base), [model card](https://huggingface.co/microsoft/mdeberta-v3-base) |
| `gliner` 0.2.30 | `Apache-2.0` | [PyPI JSON metadata](https://pypi.org/pypi/gliner/0.2.30/json), [release](https://pypi.org/project/gliner/0.2.30/) |

The published [GLiNER configuration](https://huggingface.co/urchade/gliner_multi_pii-v1/raw/1fcf13e85f4eef5394e1fcd406cf2ca9ea82351d/gliner_config.json)
names `microsoft/mdeberta-v3-base`. The installer uses pinned revisions and
does not require credentials.

## Reproduce the comparison

```sh
OMP_NUM_THREADS=3 OMP_THREAD_LIMIT=3 python -m benchmarks.hard --with-ner --split dev --out hard-dev
OMP_NUM_THREADS=3 OMP_THREAD_LIMIT=3 python -m benchmarks.hard --with-ner --split heldout --out hard-heldout
OMP_NUM_THREADS=3 OMP_THREAD_LIMIT=3 python -m scripts.comparison --rules-only --with-ner --out existing-ner
```

The raw GLiNER comparison uses the same prompts and overlapping chunks at
GLiNER's default confidence threshold (0.5), with neither rules nor guards.
