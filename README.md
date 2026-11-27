# MedAnonymize

**Extraire le corps clinique de comptes rendus médicaux PDF en français (scans compris) et
pseudonymiser les données identifiantes, entièrement sur le poste** — pour les développeurs
d'établissements de santé et les équipes data qui doivent réutiliser des CR sans exposer
les patients.

![Démo : dépôt d'un CR fictif, balises, correction manuelle, export](showcase/demo.gif)

<sub>Enregistrement Playwright d'une exécution réelle de l'interface (mode règles, CR
fictif), régénéré par `showcase/make_showcase.sh`.</sub>

```bash
pip install git+https://github.com/Wassbdr/classify_extract   # ou : pip install . depuis un clone
medanonymize compte_rendu.pdf -o sortie.txt --mode rules       # CLI, sans compte ni modèle
medanonymize serve --mode rules                                # interface : http://127.0.0.1:8050
```

| Benchmark fictif, mode règles seules | PDF texte | PDF scanné (OCR) |
|---|---:|---:|
| Rappel des identifiants (corps du CR) | **93.8 %** | **93.6 %** |
| Précision | 100.0 % | 98.3 % |
| Termes cliniques sur-masqués | **0 / 160** | **0 / 160** |
| Temps par CR | 0.17 s | 1.11 s |

<sub>20 CR fictifs générés (graine 2026), PDF texte + scan 200 dpi, mode règles, CPU Intel(R) Xeon(R) Processor (8 vCPU), sans GPU — `python scripts/benchmark.py --mode rules`. Le mode modèle (eds-pseudo)
n'est pas mesuré ici : ses poids sont protégés et n'étaient pas disponibles.</sub>

```mermaid
flowchart LR
    A[PDF texte<br/>ou scanné] --> B[Extraction PyMuPDF<br/>+ OCR Tesseract]
    B --> C[Corps du CR<br/>en-têtes écartés]
    C --> D[Règles<br/>IPP, NIR, IBAN, tél., dates…]
    C --> E[eds-pseudo AP-HP<br/>optionnel, local]
    D --> F[Fusion des empans<br/>le plus long gagne]
    E --> F
    F --> G[Relecture et correction<br/>dans l'interface]
    G --> H[Texte pseudonymisé<br/>.txt / .md]
```

**Rien ne quitte le poste** : ni le PDF, ni le texte, ni les entités. L'interface écoute sur
`127.0.0.1`, n'appelle aucune ressource distante, et le seul accès réseau est le
téléchargement unique du modèle, déclenché par vous. **C'est de la pseudonymisation, pas
de l'anonymisation** : la sortie reste une donnée de santé au sens du RGPD — voir
[docs/PRIVACY.md](docs/PRIVACY.md).

---

## Ce que fait l'outil

Deux couches de détection en défense de profondeur :

- le modèle **[eds-pseudo](https://huggingface.co/AP-HP/eds-pseudo-public)** (AP-HP),
  entraîné sur de vrais comptes rendus français, qui trouve les noms au fil du texte ;
- un jeu de **règles** qui rattrape les identifiants structurés (IPP, NDA, NIR, RPPS,
  IBAN, coordonnées) et sert de filet si le modèle manque une occurrence.

En cas de chevauchement, l'empan le plus long l'emporte : un faux négatif (une donnée
qui fuit) coûte plus cher qu'un faux positif. Un nom reconnu une fois est ensuite masqué
partout dans le document (propagation, mot par mot pour les noms composés).

Les en-têtes administratifs (bandeau patient, IPP, adresse de l'établissement), la
pagination et la signature sont retirés du corps : ils ne figurent pas dans la sortie.

## Installation

### Depuis les sources (Linux, macOS, Windows)

```bash
python -m venv .venv && source .venv/bin/activate
pip install .                 # mode règles : extraction, OCR, règles, interface
```

Pour l'OCR des PDF scannés, installez Tesseract avec les données françaises
(`apt install tesseract-ocr tesseract-ocr-fra`, `brew install tesseract-lang`). Sans lui,
un PDF scanné est **refusé avec un message explicite** plutôt que de produire un
résultat vide.

### Mode modèle (eds-pseudo, recommandé en production)

Les poids d'eds-pseudo sont sous licence BSD-3-Clause mais leur accès Hugging Face est
**protégé par un formulaire d'acceptation** : ils ne sont ni dans ce dépôt ni dans
l'installeur. Chacun les télécharge une fois, avec son propre compte :

```bash
# torch CPU d'abord : le wheel CUDA par défaut pèse ~2,5 Go pour aucun gain ici
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install ".[model]"

# 1. Acceptez les conditions sur https://huggingface.co/AP-HP/eds-pseudo-public
# 2. Téléchargez le modèle (jeton lu dans HF_TOKEN, --token ou `hf auth login`)
medanonymize download-model
```

Le modèle est rangé dans `~/.local/share/medanonymize/models/eds-pseudo`
(`%LOCALAPPDATA%\MedAnonymize\models` sous Windows ; `MEDANONYMIZE_HOME` ou
`MEDANONYMIZE_MODEL_DIR` pour un autre emplacement), puis chargé hors ligne.

`--mode model` est le défaut. S'il est demandé et que le modèle est absent, le
traitement **échoue** au lieu de basculer en silence sur les règles seules ; le mode
règles doit être choisi explicitement (`--mode rules`), et l'interface l'affiche alors
dans un bandeau.

### Windows — installeur

Le workflow [`release.yml`](.github/workflows/release.yml) produit
`MedAnonymize-Setup.exe` (Python, interface et Tesseract embarqués, sans droits
administrateur). Le modèle n'y est **pas** inclus — une vérification du workflow
échoue s'il s'y trouvait : au premier lancement, l'application propose de le
télécharger avec votre jeton Hugging Face, ou de continuer en mode règles. Une fois le
modèle téléchargé, l'application fonctionne connexion coupée.

## Utilisation

### Interface locale

```bash
medanonymize serve                 # mode modèle — http://127.0.0.1:8050
medanonymize serve --mode rules    # sans modèle
```

L'interface propose un bouton bascule :

- **Extraction + anonymisation** — le serveur pseudonymise, vous corrigez le résultat ;
- **Extraction seule** — le texte brut s'affiche, à vous de poser les balises.

Dans les deux cas, la révision se fait en sélectionnant du texte puis en cliquant une
balise, ou par **glisser-déposer** d'une balise sur la sélection. Le résultat s'exporte
en Markdown.

Le mode extraction seule renvoie du texte identifiant : il est refusé pour tout appel
non local. L'écoute sur le réseau exige `MEDANONYMIZE_ALLOW_REMOTE=1`, l'interface
n'ayant pas d'authentification.

### Ligne de commande

```bash
medanonymize cr.pdf -o sortie.txt --mode rules     # règles seules
medanonymize cr.pdf -o sortie.txt                  # règles + eds-pseudo (défaut)
medanonymize cr.pdf --sections                     # JSON par section
medanonymize cr.pdf --full                         # document entier, en-têtes compris
medanonymize --help
```

`python -m medanonymize.pipeline --pdf cr.pdf` reste accepté.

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
medanonymize cr.pdf --date-mode shift
medanonymize cr.pdf --date-mode keep --birthdate-mode tag
```

Le décalage est déterministe : deux traitements du même document donnent le même
résultat, et tous les intervalles — y compris entre la naissance et les dates de soins —
sont préservés au jour près.

## Généralisation

Plutôt que d'effacer, `--generalise` remplace par une valeur moins précise mais encore
exploitable :

```bash
medanonymize cr.pdf --generalise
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
medanonymize cr.pdf --age-mode keep
```

Le triplet *date de naissance complète + sexe + code postal* est le vecteur de
ré-identification le plus documenté ; généraliser deux de ses trois membres suffit à le
casser sans rien retirer de cliniquement utile.

---

## Benchmark sur PDF fictifs

`scripts/benchmark.py` génère des comptes rendus **entièrement fictifs**
(`medanonymize/synthetic.py` : cardiologie, neurologie, gastro-entérologie…, noms,
adresses, NIR, IBAN et téléphones inventés, graine fixe), les écrit en PDF texte, puis
les **rastérise** en PDF scanné (200 dpi, niveaux de gris, JPEG, sans couche texte)
pour passer par l'OCR. Chaque document porte deux annotations exactes :

- les **identifiants** à masquer, avec leur position, y compris ceux de l'en-tête ;
- les **termes cliniques** à préserver (pathologies, éponymes comme « maladie de
  Crohn », traitements, examens).

Il mesure, par entité, le rappel et la précision sur le corps extrait, le nombre
d'identifiants distincts encore lisibles dans la sortie et le nombre de termes
cliniques touchés par un masque.

```bash
python scripts/benchmark.py --mode rules     # ~1 min sur CPU
python scripts/benchmark.py --mode model     # après medanonymize download-model
```

Setup : 20 CR fictifs × 2 variantes (texte, scan 200 dpi), graine 2026, dates en mode `tag`, CPU Intel(R) Xeon(R) Processor (8 vCPU), OCR tesseract 4.1.1.

**Mode `rules`**

| Entité | Rappel texte | Précision texte | Rappel scan | Précision scan |
|---|---:|---:|---:|---:|
| NOM | 100.0 % | 100.0 % | 100.0 % | 95.1 % |
| DATE | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| DATE_NAISSANCE | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| SECU | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| TEL | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| MAIL | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| ADRESSE | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| ZIP | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| VILLE | 50.0 % | 100.0 % | 50.0 % | 100.0 % |
| HOPITAL | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| IBAN | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| **Total** | **93.8 %** | **100.0 %** | **93.6 %** | **98.3 %** |

| | Texte | Scan |
|---|---:|---:|
| Identifiants distincts encore lisibles (en-tête compris) | 21 / 375 | 21 / 375 |
| Termes cliniques sur-masqués | 0 / 160 | 0 / 160 |
| Termes cliniques perdus à l'extraction | 0 | 8 |
| Temps moyen par document | 0.17 s | 1.11 s |

Lecture :

- **Les fuites sont presque toutes des villes citées hors adresse** (« médecin traitant
  à Arras ») : les règles ne reconnaissent une ville qu'après un code postal. C'est le
  rôle du modèle ; la démo montre la correction manuelle de ce cas.
- **Zéro terme clinique sur-masqué** : aucun éponyme ni médicament touché.
- Sur scan, quelques termes cliniques ne sont pas restitués à l'identique par l'OCR
  (« Termes cliniques perdus à l'extraction ») ; ils ne sont pas masqués pour autant.
- Les IPP, NDA et RPPS de l'en-tête n'apparaissent pas dans le tableau : l'extraction
  écarte l'en-tête avant la détection. Ils sont en revanche comptés dans les fuites
  s'ils restaient lisibles dans la sortie.
- Documents **générés** : ces chiffres montrent le fonctionnement de l'outil, ils ne
  prédisent pas sa performance sur vos comptes rendus. Validez-le sur vos documents
  ([docs/PRIVACY.md](docs/PRIVACY.md#4-valider-loutil-sur-vos-documents)).

## Tests

```bash
pip install ".[dev]"
MEDANONYMIZE_SKIP_MODEL=1 pytest -q    # sans le modèle ; les tests modèle sont alors ignorés
python scripts/eval.py                 # rappel des règles sur le corpus annoté tests/corpus.py
python scripts/eval.py --model         # règles + modèle
```

`scripts/eval.py` donne **100 % de rappel** en règles seules sur le corpus de cas
synthétiques annotés de `tests/corpus.py` (19 cas sans défaut sur 19, recalculé sur
cette branche). Ce corpus sert à détecter les régressions, pas à estimer la performance
réelle.

Deux familles de tests structurent la suite :

- `test_no_leak.py` — aucune donnée identifiante ne subsiste ;
- `test_no_overcapture.py` — aucun terme clinique n'est masqué à tort. Masquer
  `CHIRURGIE`, `CHOREE` ou une posologie rend le document inexploitable sans que
  personne ne s'en aperçoive : c'est un défaut aussi grave qu'une fuite.

La CI ([`ci.yml`](.github/workflows/ci.yml)) installe le paquet depuis un clone
propre, lance le lint, les tests, la CLI sur un PDF fictif et le benchmark en mode
règles.

## Architecture

```
medanonymize/
├── cli.py             point d'entrée `medanonymize` (traitement, serve, download-model)
├── extraction.py      PDF → Markdown, OCR, en-têtes, sections, corps du CR
├── phi_rules.py       règles de détection (aucune dépendance NLP, testable seul)
├── phi_model.py       eds-pseudo : téléchargement au premier lancement, chargement local
├── spans.py           empans en offsets caractères, fusion par longueur
├── dates.py           analyse, décalage et reformatage des dates
├── generalisation.py  code postal → département, âge → classe, etc.
├── ocr.py             Tesseract (système ou embarqué dans l'installeur)
├── pipeline.py        orchestration
├── server.py          API FastAPI locale + interface (static/)
└── synthetic.py       générateur de CR fictifs annotés (benchmark, démo)
scripts/               benchmark.py, eval.py
showcase/              démo, affiche, showcase.json — make_showcase.sh les régénère
```

Le raisonnement se fait en **offsets caractères** et non en tokens spaCy :
`Doc.char_span(..., alignment_mode="expand")` élargit l'empan jusqu'aux frontières de
tokens, ce qui fait mordre la balise sur le texte voisin.

## Régénérer la démo et les résultats

```bash
bash showcase/make_showcase.sh   # benchmark, affiche, démo Playwright, GIF/MP4, showcase.json
```

Outils : Python 3.11+, Tesseract (fra), ffmpeg, Chromium pour Playwright (installé par
le script). Aucun GPU ni accès Hugging Face : tout tourne en mode règles.

![Affiche : CR fictif original et sortie pseudonymisée](showcase/poster.png)

## Roadmap et limites connues

- **Mode modèle non mesuré** sur le benchmark fictif : les poids eds-pseudo sont
  protégés. `python scripts/benchmark.py --mode model` le mesure dès qu'ils sont
  installés.
- **Villes hors adresse** non détectées par les règles (50 % de rappel `VILLE`) ; une
  liste de communes INSEE, sous licence ouverte, comblerait l'essentiel.
- **Noms sans civilité ni contexte** (« Fontaine décrit… ») : détectés par les règles
  seulement s'ils ont été vus ailleurs dans le document (propagation).
- **OCR** : Tesseract 4/5, sans correction orthographique ; un nom mal lu échappe à la
  détection. Les signatures manuscrites, tampons et images ne sont pas analysés.
- **Métadonnées PDF** signalées mais non nettoyées (le fichier source n'est jamais
  modifié).
- Installeur **Windows uniquement** ; pas encore d'image Docker ni de paquet PyPI.
- Interface sans authentification : usage mono-poste, sur `127.0.0.1`.

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md) — **jamais de document réel**, uniquement des
CR fictifs.

## Licences des composants

EDS-NLP BSD-3-Clause · Tesseract Apache 2.0 ·
PyMuPDF AGPL-3.0 · PyTorch BSD-3-Clause.

eds-pseudo (AP-HP) est sous BSD-3-Clause mais son accès Hugging Face est protégé : il
n'est **jamais** redistribué avec ce dépôt ni avec l'installeur, chacun le télécharge
avec son propre compte. Code de MedAnonymize : [MIT](LICENSE).
