# Status du projet classify_extract

- **Statut** : Dépôt, Pipeline NLP, Interface Web & Distribution Exécutable Windows terminés
- **Étape 1 (Extraction PDF)** : Opérationnel (`pymupdf4llm`)
- **Étape 2 (Pseudonymisation NLP)** : Opérationnel (`edsnlp` + règles PHI personnalisées)
- **Serveur Backend** : `pipeline.py` & `app.py` (FastAPI)
- **Landing Page Produit** : `static/landing.html` & `static/landing.css` (`GET /`)
- **Application Web Locale** : `static/index.html` & `static/styles.css` (`GET /app`)
- **Empaquetage Exécutable Windows** : `build_exe.py` et `MedAnonymize.spec` (`GET /download/win`)
- **Port d'exécution** : `http://127.0.0.1:8050` (ou `8060`)
