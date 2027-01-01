# Contribuer à MedAnonymize

Merci de votre intérêt. Ce projet traite des documents de santé : quelques règles
non négociables s'appliquent avant toute considération de code.

## Règles sur les données

- **Aucun document réel**, ni dans une PR, ni dans une issue, ni dans une
  capture d'écran. L'historique git est indélébile.
- Les cas de test sont **fictifs** : `tests/corpus.py` (corpus annoté) et
  `medanonymize/synthetic.py` (générateur du benchmark, graine fixe). Les noms, numéros
  et adresses doivent être inventés ; les NIR et IBAN de test doivent être
  syntaxiquement plausibles mais non attribués.
- Les poids du modèle `AP-HP/eds-pseudo-public` sont sous accès protégé : ne les
  committez pas et ne les incluez dans aucun artefact.

## Installation de développement

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"            # mode règles : suffit pour la suite de tests
sudo apt-get install tesseract-ocr tesseract-ocr-fra   # OCR des PDF scannés
```

Mode modèle (facultatif) : acceptez les conditions sur
<https://huggingface.co/AP-HP/eds-pseudo-public>, puis

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e ".[model,dev]"
HF_TOKEN=hf_xxx medanonymize download-model
```

## Avant d'ouvrir une PR

```bash
ruff check .
MEDANONYMIZE_SKIP_MODEL=1 pytest -q
python scripts/eval.py                     # corpus annoté, règles seules
python scripts/benchmark.py --mode rules   # benchmark PDF fictif
```

- Une nouvelle règle de détection s'accompagne d'un cas de **fuite** (ce qu'elle doit
  masquer) **et** d'un cas de **sur-masquage** (le terme clinique voisin qu'elle ne doit
  pas toucher) dans `tests/corpus.py`.
- Une PR ne doit faire baisser ni le rappel ni la préservation clinique du benchmark ;
  les chiffres du tableau du README viennent de
  `python -m benchmarks.independent`, ne les modifiez jamais sans relancer la mesure.
- Messages de commit courts, à l'impératif, en français ou en anglais.

## Signaler une fuite

Une fuite d'identifiant est un bug de sécurité. Décrivez-la avec un exemple
**reconstruit et fictif** qui reproduit la même structure, sans extrait
d'origine.

## Licence

En contribuant, vous acceptez que votre contribution soit publiée sous licence MIT
(voir `LICENSE`).
