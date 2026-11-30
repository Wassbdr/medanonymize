PYTHON ?= python

.PHONY: bench bench-hard bench-setup test lint
bench:
	OMP_THREAD_LIMIT=1 $(PYTHON) -m scripts.comparison $(BENCH_FLAGS)

bench-hard:
	OMP_THREAD_LIMIT=1 $(PYTHON) -m benchmarks.hard $(BENCH_HARD_FLAGS)

bench-setup:
	$(PYTHON) -m pip install '.[benchmark]' ./presidio-fr-recognizers \
		https://github.com/explosion/spacy-models/releases/download/fr_core_news_lg-3.8.0/fr_core_news_lg-3.8.0-py3-none-any.whl
	$(PYTHON) -c 'import nltk; nltk.download("averaged_perceptron_tagger_eng", raise_on_error=True); nltk.download("wordnet", raise_on_error=True)'

test:
	MEDANONYMIZE_SKIP_MODEL=1 $(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m mypy
