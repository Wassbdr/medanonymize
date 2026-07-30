# Statut du projet MedAnonymize

- **Version** : 2.0.0 — refonte complète (fiabilité PHI, corps du CR, distribution)
- **Détection** : modèle eds-pseudo (AP-HP) + règles durcies, rappel 100 % sur le corpus annoté
- **Extraction** : corps du CR isolé (en-têtes, pagination, signature retirés), OCR pour les scans
- **Modes** : extraction seule / anonymisation, balisage manuel par glisser-déposer
- **Dates** : keep (défaut) / shift / tag ; généralisation optionnelle
- **Tests** : 191 tests (`pytest -q`), métriques via `scripts/eval.py`
- **CI/CD** : tests bloquants puis build Windows onedir + installeur Inno Setup
- **Prérequis CI** : secret `HF_TOKEN` (modèle eds-pseudo à accès protégé)
- **Page de présentation** : `static/` déployé sur Vercel, téléchargement uniquement
