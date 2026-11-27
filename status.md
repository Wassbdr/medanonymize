# Statut du projet MedAnonymize

- **Paquet** : `pip install .` → CLI `medanonymize` (traitement, `serve`, `download-model`)
- **Détection** : règles (cœur) + modèle eds-pseudo (AP-HP) optionnel, téléchargé par l'utilisateur
- **Extraction** : corps du CR isolé (en-têtes, pagination, signature retirés), OCR pour les scans
- **Modes** : `--mode model` (défaut, échec explicite sans modèle) / `--mode rules`
- **Dates** : keep (défaut) / shift / tag ; généralisation optionnelle
- **Mesures** : `scripts/benchmark.py` (PDF fictifs texte + scan), `scripts/eval.py` (corpus annoté)
- **CI** : `ci.yml` (lint, tests, CLI, benchmark règles) ; `release.yml` (installeur Windows sans modèle)
- **Licence** : MIT ; eds-pseudo jamais redistribué
