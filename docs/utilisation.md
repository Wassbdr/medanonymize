# Utiliser MedAnonymize

Installez Python 3.11 ou 3.12 et les données françaises de Tesseract pour les
scans. Sous Debian ou Ubuntu, installez `tesseract-ocr` et `tesseract-ocr-fra`.

```sh
pip install .
medanonymize /local/entree -o /local/relecture --mode rules --full --date-mode tag
medanonymize serve --mode rules
```

La commande écrit un fichier texte par PDF, sans parcourir les sous-dossiers.
Un PDF en erreur n'arrête pas le lot, mais le code de retour reste non nul.
Sans `--full`, la sortie vise le corps clinique. Pour les scans, comparez le
texte avec la page d'origine. Vérifiez aussi les en-têtes et les signatures.
Le PDF n'est jamais réécrit.

`--entities NOM,PRENOM,IPP,MAIL` limite les types à baliser. Les autres restent
visibles. Les dates restent en clair par défaut : utilisez `--date-mode tag`
pour les masquer. `--date-mode shift` conserve les écarts entre dates complètes.

Le mode `model` demande un téléchargement distinct. Acceptez les conditions
sur [AP-HP/eds-pseudo-public](https://huggingface.co/AP-HP/eds-pseudo-public),
installez Torch CPU et `pip install '.[model]'`, puis lancez
`medanonymize download-model` après `hf auth login`. Les poids ne sont pas
inclus dans le paquet, l'installeur ni l'image Docker.

Avant de traiter des données réelles, suivez la
[procédure de validation](PRIVACY.md). Les fichiers produits doivent rester
dans votre espace de travail protégé. Le [guide anglais](tutorial.md) contient
aussi les exemples Docker et Python.
