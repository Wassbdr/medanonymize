# Status du projet classify_extract

- **Statut** : Tag `v1.0.1` poussé - Compilation GitHub Actions Windows en cours
- **Étape 1 (Extraction PDF)** : Opérationnel (`pymupdf4llm`)
- **Étape 2 (Pseudonymisation NLP)** : Opérationnel (`edsnlp` + règles PHI personnalisées)
- **CI/CD** : GitHub Actions Workflow (`.github/workflows/release.yml`) actif sur runner Windows `windows-latest`.
- **Landing Page Vercel** : Redirection `/download/win` vers le binaire Windows natif généré par GitHub Releases.
