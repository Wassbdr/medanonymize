# Status du projet classify_extract

- **Statut** : Initialisation et Application Web terminées
- **Étape 1 (Extraction PDF)** : Opérationnel (`pymupdf4llm`)
- **Étape 2 (Pseudonymisation NLP)** : Opérationnel (`edsnlp` + règles PHI personnalisées)
- **Pipeline Backend** : `pipeline.py` & `app.py` (FastAPI local)
- **Interface Web** : `static/index.html` (Glisser-déposer, comparaison côte à côte, badges d'entités PHI masquées, export Markdown)
- **Port d'exécution Web** : `http://127.0.0.1:8050`
