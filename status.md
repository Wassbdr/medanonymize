# Status du projet classify_extract

- **Statut** : Optimisation Vercel et correction taille de bundle (<= 500 Mo)
- **Étape 1 (Extraction PDF)** : Opérationnel (`pymupdf4llm`)
- **Étape 2 (Pseudonymisation NLP)** : Opérationnel (`edsnlp` + règles PHI personnalisées)
- **Serveur Backend** : `pipeline.py` & `app.py` (FastAPI)
- **Landing Page Produit** : `static/landing.html` & `static/landing.css` (`GET /`)
- **Application Web Locale** : `static/index.html` & `static/styles.css` (`GET /app`)
- **Configuration Vercel** : `.vercelignore` et `vercel.json` configurés pour exclure les gros binaires et respecter la limite Vercel Serverless.
