# Utiliser MedAnonymize

Installez Python 3.11 ou plus récent et les données françaises de Tesseract pour les
scans. Sous Debian ou Ubuntu, installez `tesseract-ocr` et `tesseract-ocr-fra`.

```sh
pip install .
medanonymize /local/entree -o /local/relecture --full
medanonymize serve
```

La commande écrit `doc_0001.txt`, etc., sans parcourir les sous-dossiers sauf avec
`--recursive`. `--jobs N` traite le lot en parallèle sans modifier les noms
de sortie ni les numéros des balises.
L'index local `index.csv` associe le chemin source au nom neutre. Il est sensible :
ne le partagez pas. Pour un PDF seul, `-o` conserve le nom choisi. Sous POSIX,
les fichiers sont en mode 0600 et les nouveaux dossiers de sortie en mode 0700.
Un PDF en erreur n'arrête pas le lot, mais le code de retour reste non nul.
Sans `--full`, la sortie vise le corps clinique. Pour les scans, comparez le
texte avec la page d'origine. Vérifiez aussi les en-têtes et les signatures.
Le PDF n'est jamais réécrit.

`--entities NOM,PRENOM,IPP,MAIL` limite les types à baliser. Les autres restent
visibles. Par défaut, `--date-mode tag` balise les dates détectées, y compris
les dates de naissance. `--date-mode keep` les conserve en clair avec un
avertissement ; `--date-mode shift` conserve les écarts entre dates complètes.
Le décalage est stable par patient (IPP, NIR/INS ou date de naissance et nom).
Sans identité exploitable, un décalage pseudo-aléatoire dépend du contenu du PDF,
pas de son nom. L'année des dates partielles est déduite de la date du courrier
ou de la date de soins complète la plus proche ; sinon la date est balisée.

Les noms reçoivent par défaut des balises numérotées (`<NOM_1>`,
`<PRENOM_1>`). Dans un lot, les formes non ambiguës du même nom partagent le
même numéro. Le numérotage repart à chaque lot ou envoi via l'API. Utilisez
`--tags plain` pour revenir aux balises sans numéro, ou envoyez le champ
`tags=plain` à l'API.
La clé reste dans `~/.config/medanonymize/key` (mode 0600 sur POSIX), ou au
chemin défini par `MEDANONYMIZE_KEY_FILE`.

La CLI et le serveur utilisent le mode `auto` par défaut : avec edsnlp et les
poids locaux, le modèle est chargé ; sinon, le traitement continue avec les
règles et un avertissement. `--mode model` exige le modèle. Acceptez les conditions
sur [AP-HP/eds-pseudo-public](https://huggingface.co/AP-HP/eds-pseudo-public),
installez Torch CPU et `pip install '.[model]'`, puis lancez
`medanonymize download-model` après `hf auth login`. Les poids ne sont pas
inclus dans le paquet, l'installeur ni l'image Docker.
Pour ajouter le [NER local](NER.md) aux règles, installez l'extra `ner`, lancez
`medanonymize download-ner` une fois puis choisissez `--mode rules+ner`.
Ce mode n'est jamais activé par `auto`.

Les [résultats fictifs](../benchmarks/hard/results.md) ne garantissent pas le
masquage de tous les identifiants. Relisez chaque document, surtout les fax.

Avant de traiter des données réelles, suivez la
[procédure de validation](PRIVACY.md). Les fichiers produits doivent rester
dans votre espace de travail protégé. Le [guide anglais](tutorial.md) contient
aussi les exemples Docker et Python.
