# MedAnonymize

Extraction du corps clinique d'un compte rendu médical PDF, puis pseudonymisation des
données identifiantes. Exécution **100 % locale** : le document ne quitte jamais le poste.

Deux couches de détection en défense de profondeur :

- le modèle **[eds-pseudo](https://huggingface.co/AP-HP/eds-pseudo-public)** (AP-HP),
  entraîné sur de vrais comptes rendus français, qui trouve les noms au fil du texte ;
- un jeu de **règles** qui rattrape les identifiants structurés (IPP, NDA, NIR, RPPS,
  IBAN, coordonnées) et sert de filet si le modèle manque une occurrence.

En cas de chevauchement, l'empan le plus long l'emporte : un faux négatif (une donnée
qui fuit) coûte plus cher qu'un faux positif.

---

## Ce que l'outil n'est pas

**C'est de la pseudonymisation, pas de l'anonymisation.** Les documents traités restent
des données personnelles au sens du RGPD, et le règlement continue de s'appliquer
(hébergement HDS si vous stockez, méthodologie de référence CNIL type MR-004 pour de la
recherche sur données existantes). Le seuil de l'anonymisation — résister à la
singularisation, la corrélation et l'inférence, selon l'avis EDPB 05/2014 repris par la
CNIL — n'est pas atteint par un simple masquage d'entités. La qualification relève de
votre DPO ; rien ici ne constitue un avis juridique.

Risques résiduels connus :

| Risque | Statut |
| --- | --- |
| Métadonnées du PDF source (auteur, titre) | **signalées**, mais le fichier d'origine n'est pas modifié |
| Pathologie rare croisée avec une zone géographique | non détectable par règle — relève de votre AIPD |
| Nom mal orthographié, tronqué ou en écriture inhabituelle | rappel imparfait, d'où le mode manuel |
| Contenu d'une image intégrée (tampon, signature manuscrite) | non traité |

Une relecture humaine reste nécessaire avant toute diffusion.

---

## Installation

### Windows — installeur

Téléchargez `MedAnonymize-Setup.exe` depuis les
[releases](https://github.com/Wassbdr/classify_extract/releases/latest). Le modèle de
langue et le moteur OCR sont **embarqués** : aucun téléchargement, l'outil fonctionne
connexion coupée. Installation sans droits administrateur.

### Depuis les sources

```bash
python -m venv .venv && source .venv/bin/activate

# torch en version CPU : le wheel CUDA par défaut pèse ~2,5 Go pour aucun gain ici
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

Le modèle eds-pseudo est sous licence BSD-3-Clause mais son accès HuggingFace est
protégé par un mur d'acceptation :

```bash
# 1. Acceptez les conditions sur https://huggingface.co/AP-HP/eds-pseudo-public
# 2. Authentifiez-vous
hf auth login
# 3. Vérifiez
python -c "import edsnlp; edsnlp.load('AP-HP/eds-pseudo-public')"
```

Pour l'OCR des PDF scannés, installez Tesseract avec les données françaises
(`apt install tesseract-ocr tesseract-ocr-fra`). Sans lui, un PDF scanné est **refusé
avec un message explicite** plutôt que de produire un résultat vide.

---

## Utilisation

### Interface locale

```bash
python app.py     # http://127.0.0.1:8050
```

L'interface propose un bouton bascule :

- **Extraction + anonymisation** — le serveur pseudonymise, vous corrigez le résultat ;
- **Extraction seule** — le texte brut s'affiche, à vous de poser les balises.

Dans les deux cas, la révision se fait au clavier ou par **glisser-déposer** d'une
balise sur une sélection de texte. Le panneau latéral liste les entités détectées et
permet de les masquer une par une.

Le mode extraction seule renvoie du texte identifiant : il est refusé pour tout appel
non local.

### Ligne de commande

```bash
python -m medanonymize.pipeline --pdf compte_rendu.pdf
python -m medanonymize.pipeline --pdf cr.pdf --output resultat.md
python -m medanonymize.pipeline --pdf cr.pdf --sections     # JSON par section
python -m medanonymize.pipeline --pdf cr.pdf --full         # document entier
```

---

## Politique de dates

Masquer les dates **introduit un biais analytique réel** : plus de délai
diagnostic-traitement, plus d'ordre des événements, plus de durée de séjour. Trois
politiques sont donc disponibles :

| Mode | Effet | Biais | Ré-identification |
| --- | --- | --- | --- |
| `keep` *(défaut)* | dates intactes | aucun | date d'admission = quasi-identifiant |
| `shift` | décalage constant par document | aucun sur les durées | cassée |
| `tag` | `<DATE>` | **chronologie détruite** | cassée |

```bash
python -m medanonymize.pipeline --pdf cr.pdf --date-mode shift
python -m medanonymize.pipeline --pdf cr.pdf --date-mode keep --birthdate-mode tag
```

Le décalage est déterministe : deux traitements du même document donnent le même
résultat, et tous les intervalles — y compris entre la naissance et les dates de soins —
sont préservés au jour près.

## Généralisation

Plutôt que d'effacer, `--generalise` remplace par une valeur moins précise mais encore
exploitable :

```bash
python -m medanonymize.pipeline --pdf cr.pdf --generalise
```

| Entité | Masquage | Généralisation |
| --- | --- | --- |
| Code postal | `<CODE_POSTAL>` | `75***` (département) |
| Établissement | `<HOPITAL>` | `<CHU>`, `<CLINIQUE>`, `<EHPAD>` |
| Âge > 89 ans | `<AGE>` | `90+` |
| Date de naissance | `<DATE_NAISSANCE>` | `1958` |

## Âge et sexe

**Le sexe n'est jamais masqué** : aucune règle ne le cible. Il est cliniquement
indispensable et faiblement identifiant seul. Il constitue en revanche le troisième
terme du triplet *date de naissance complète + sexe + code postal* — le risque se
casse en généralisant les deux autres, pas en effaçant celui-ci.

**Les âges jusqu'à 89 ans sont toujours conservés.** Un âge courant n'identifie
personne ; au-delà, la population devient rare donc singularisante. Seule cette
tranche est gouvernée par `--age-mode` :

| Mode | Effet sur « 97 ans » | Effet sur « 45 ans » |
| --- | --- | --- |
| `tag` *(défaut)* | `<AGE>` | inchangé |
| `generalise` | `90+` | inchangé |
| `keep` | `97` | inchangé |

```bash
python -m medanonymize.pipeline --pdf cr.pdf --age-mode keep
```

Le triplet *date de naissance complète + sexe + code postal* est le vecteur de
ré-identification le plus documenté ; généraliser deux de ses trois membres suffit à le
casser sans rien retirer de cliniquement utile.

---

## Tests et métriques

```bash
pytest -q                          # 191 tests
python scripts/eval.py             # rappel des règles seules
python scripts/eval.py --model     # rappel règles + modèle
```

Rappel mesuré : **100 %** sur un corpus annoté de 20 comptes rendus synthétiques
(`tests/corpus.py`), sans destruction de contenu clinique. Ce chiffre sert à détecter
les régressions ; il ne préjuge pas du résultat sur vos propres documents.

Deux familles de tests structurent la suite :

- `test_no_leak.py` — aucune donnée identifiante ne subsiste ;
- `test_no_overcapture.py` — aucun terme clinique n'est masqué à tort. Masquer
  `CHIRURGIE`, `CHOREE` ou une posologie rend le document inexploitable sans que
  personne ne s'en aperçoive : c'est un défaut aussi grave qu'une fuite.

---

## Architecture

```
medanonymize/
├── extraction.py      PDF → Markdown, OCR, en-têtes, sections, corps du CR
├── phi_rules.py       règles de détection (aucune dépendance NLP, testable seul)
├── phi_model.py       chargement eds-pseudo, résolution du modèle embarqué
├── spans.py           empans en offsets caractères, fusion par longueur
├── dates.py           analyse, décalage et reformatage des dates
├── generalisation.py  code postal → département, âge → classe, etc.
├── ocr.py             Tesseract embarqué
└── pipeline.py        orchestration + CLI
```

Le raisonnement se fait en **offsets caractères** et non en tokens spaCy :
`Doc.char_span(..., alignment_mode="expand")` élargit l'empan jusqu'aux frontières de
tokens, ce qui fait mordre la balise sur le texte voisin.

## Déploiement de la page de présentation

```bash
vercel deploy          # sert web/, /download/win redirige vers la release
```

Deux dossiers, séparés **physiquement** :

| Dossier | Contenu | Déployé |
| --- | --- | --- |
| `web/` | page de présentation, autonome, aucun champ de fichier | oui |
| `static/` | interface de traitement (dépôt de PDF, éditeur) | **jamais** |

Cette séparation n'est pas cosmétique. Tant que l'interface de traitement était
présente dans le dossier déployé, un visiteur pouvait y déposer un compte rendu : son
navigateur transmettait le PDF au serveur avant même d'échouer, et les octets du
document avaient traversé le réseau. `tests/test_deploiement.py` verrouille la
frontière — aucun fichier de `web/` ne peut contenir de formulaire d'envoi, et la page
publique ne référence aucune ressource de `static/`.

## Licences des composants embarqués

eds-pseudo (AP-HP) BSD-3-Clause · EDS-NLP BSD-3-Clause · Tesseract Apache 2.0 ·
PyMuPDF AGPL-3.0 · PyTorch BSD-3-Clause.
