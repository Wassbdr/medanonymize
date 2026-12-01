# Confidentialité, RGPD et limites de MedAnonymize

> **En une phrase** : MedAnonymize fait de la **pseudonymisation**, pas de
> l'anonymisation. Un compte rendu traité reste une **donnée personnelle de santé** au
> sens du RGPD, et doit être protégé comme tel.

Ce document n'est pas un avis juridique. Il décrit ce que fait l'outil, ce qu'il ne fait
pas, et comment le valider avant de l'utiliser sur vos propres documents. Associez votre
DPO (délégué à la protection des données) à toute mise en production.

## 1. Pseudonymisation ≠ anonymisation

| | Pseudonymisation (ce que fait l'outil) | Anonymisation |
|---|---|---|
| Définition RGPD | Art. 4(5) : les données ne peuvent plus être attribuées à une personne **sans information supplémentaire** | Considérant 26 : la ré-identification est **impossible** par des moyens raisonnables |
| Statut des données | **Restent des données personnelles** (art. 9 : données de santé) | Sortent du champ du RGPD |
| Obligations | Base légale, information des patients, sécurité, registre, AIPD le cas échéant | Aucune sur le résultat |

MedAnonymize remplace les identifiants **directs** (noms, numéros, coordonnées, dates) par
des balises (`<NOM_1>`, `<IPP>`…) ou des valeurs décalées. Il laisse intact le contenu
clinique. Or ce contenu, combiné à d'autres informations (âge,
service, période, pathologie rare), peut suffire à ré-identifier une personne. Le CEPD
(ex-G29, avis 05/2014) et la CNIL rappellent que le simple masquage d'identifiants
directs ne constitue pas une anonymisation.

Conséquence pratique : un texte produit par l'outil ne peut **pas** être publié, partagé
librement ou envoyé à un service tiers au motif qu'il serait
« anonyme ».

## 2. Ce que garantit l'architecture

- **Traitement 100 % local** : extraction, OCR, règles et modèle tournent sur le poste.
  Aucune requête réseau n'est émise pendant le traitement d'un document. Les
  téléchargements de poids pour eds-pseudo ou le NER local sont explicites.
  La télémétrie ONNX Runtime est désactivée au démarrage et la CI vérifie qu'un lot
  de PDF fictifs se traite dans la CLI et l'interface sans connexion externe.
- **Écoute locale uniquement** : l'interface web écoute sur `127.0.0.1` et refuse
  d'écouter sur le réseau sans `MEDANONYMIZE_ALLOW_REMOTE=1` (elle n'a pas
  d'authentification). Elle vérifie l'en-tête Host et demande au navigateur
  de ne pas mettre les réponses en cache.
- **Pas de texte brut dans les réponses** : en mode pseudonymisation, l'API ne renvoie
  que le texte traité, sans le nom du fichier source ni la liste des entités
  détectées en clair. Le mode « extraction seule » est réservé aux appels locaux.
- **Aucune ressource distante** dans l'interface (polices, CDN) : rien ne signale à un
  tiers qu'un document est en cours de traitement.
- **Pas de repli silencieux** : le mode `auto` avertit avant de passer aux règles
  si le modèle local ne peut pas être chargé. Le mode `model` refuse le traitement
  dans ce cas. Le mode facultatif `rules+ner` exige ses propres poids locaux et
  n'est jamais activé par `auto`.
- **Dates balisées par défaut** : la politique couvre les dates détectées, y compris
  les dates de naissance. Le choix explicite `keep` laisse les dates en clair et avertit.
- **Noms numérotés par lot** : la correspondance repose sur la clé locale de
  pseudonymisation et reste en mémoire. Les balises rendent les mentions d'une
  même personne reconnaissables dans le lot, même si le nom d'origine n'est pas
  visible. `--tags plain` désactive ce lien.
- **Sorties locales protégées** : sous POSIX, les fichiers sont en mode 0600 et
  les nouveaux dossiers de sortie en 0700. Les noms de sortie d'un lot sont neutres,
  mais son `index.csv` contient les chemins d'origine et reste sensible. Gardez-le
  local et excluez-le de tout partage.

## 3. Risques résiduels

1. **Identifiants manqués** (faux négatifs). Le benchmark fictif du README en montre
   la nature : en mode règles seules, des noms et des villes sans contexte identifiable
   peuvent passer. Le NER local en récupère certains sans éliminer le risque.
   **Aucun taux de rappel ne vaut garantie** sur vos documents.
2. **Erreurs d'OCR** : sur un scan, un nom mal lu (« Fontalne ») échappe aux règles et
   au modèle, puis reste lisible pour un humain.
3. **Quasi-identifiants cliniques** : pathologie rare, combinaison âge + service +
   dates, profession, description d'un accident. L'outil ne les masque pas.
4. **Éléments non textuels** : signatures manuscrites, tampons, logos, photos,
   codes-barres ne sont pas vérifiés.
5. **Métadonnées du PDF** (auteur, titre, annotations) : l'outil les signale mais ne
   modifie jamais le fichier d'origine, qui reste entièrement identifiant.
6. **Décalage de dates** (`--date-mode shift`) : il préserve les intervalles
   entre dates précises. Une date réelle connue et sa valeur décalée permettent
   de retrouver le décalage du patient. Gardez la clé locale séparée des sorties
   et utilisez `--date-mode tag` si vous ne voulez pas conserver les intervalles.
7. **Sur-masquage** (faux positifs) : un éponyme (« maladie de Crohn ») ou un
   médicament masqué à tort dégrade la valeur clinique du texte. Le benchmark le
   mesure séparément.

## 4. Valider l'outil sur vos documents

Les chiffres du README portent sur des comptes rendus **fictifs**. Le jeu
difficile utilise une même famille de modèles de courrier pour la mise au point
et le test, avec des graines différentes. Même à 99,0 % de rappel, le mode
`rules+ner` a couvert toutes les annotations de seulement 10 lettres texte
sur 24 et d'aucun des 24 fax. Ces chiffres ne prédisent pas la performance sur
vos documents. Avant tout usage :

1. **Cadre** : vérifiez la base légale et la finalité avec votre DPO ; travaillez sur
   un poste autorisé à traiter ces données. Rien ne sort du poste, mais les fichiers
   produits doivent rester dans votre environnement sécurisé.
2. **Échantillon** : tirez au hasard 30 à 100 comptes rendus représentatifs (services,
   modèles de courrier, PDF texte **et** scannés).
3. **Annotation de référence** : deux personnes surlignent indépendamment tous les
   identifiants (y compris dans les en-têtes et signatures) ; arbitrez les
   désaccords.
4. **Mesure** : traitez l'échantillon dans le mode que vous comptez utiliser et
   comptez pour chaque document les identifiants encore lisibles (fuites) et les termes
   cliniques masqués à tort. La structure de `scripts/comparison.py` peut servir de
   modèle : remplacez le générateur par vos annotations, en restant sur le poste.
5. **Critère d'acceptation** : fixez-le **avant** la mesure (par exemple « zéro nom
   de patient lisible sur l'échantillon »). Une seule fuite de nom de patient impose
   une relecture humaine systématique.
6. **Relecture humaine** : quelle que soit la mesure, prévoyez une relecture avant toute
   diffusion hors de l'équipe de soins ; l'interface permet de poser ou retirer une
   balise à la main.
7. **Revalidation** à chaque changement de version de l'outil, du modèle, de l'OCR ou
   des modèles de courrier de l'établissement.

## 5. Signaler un problème

Une fuite d'identifiant est un bug de sécurité. Signalez-la avec un exemple
**reconstruit et fictif** reproduisant la même structure, sans extrait réel
(voir `CONTRIBUTING.md`).
