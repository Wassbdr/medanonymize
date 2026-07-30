# Status du projet classify_extract

- **Statut** : Déploiement Vercel Static CDN optimisé (< 1 Mo, déploiement instantané)
- **Étape 1 (Extraction PDF)** : Opérationnel (`pymupdf4llm`)
- **Étape 2 (Pseudonymisation NLP)** : Opérationnel (`edsnlp` + règles PHI personnalisées)
- **Serveur Backend Local** : `pipeline.py` & `app.py` (FastAPI local)
- **Landing Page Produit Vercel** : `static/landing.html` & `static/landing.css` (`/`)
- **Application Web Locale** : `static/index.html` & `static/styles.css` (`/app`)
- **Redirection Téléchargement Windows** : `/download/win` -> GitHub Release Asset (`MedAnonymize-Setup.exe`)
