# Status du projet classify_extract

- **Statut** : Migration Vercel Pure Static Web Site (Zero Serverless Function, Zero crash)
- **Étape 1 (Extraction PDF)** : Opérationnel (`pymupdf4llm`)
- **Étape 2 (Pseudonymisation NLP)** : Opérationnel (`edsnlp` + règles PHI personnalisées)
- **Serveur Backend Local** : `pipeline.py` & `app.py` (FastAPI local)
- **Landing Page Produit Vercel** : `public/index.html` & `public/landing.css` (`/`)
- **Application Web Locale Vercel** : `public/app.html` & `public/styles.css` (`/app`)
- **Redirection Téléchargement Windows** : `/download/win` -> Release Asset GitHub (`MedAnonymize-Setup.exe`)
