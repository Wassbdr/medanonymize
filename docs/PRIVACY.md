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
des balises (`<NOM>`, `<IPP>`…) ou des valeurs décalées. Il laisse intact le contenu
clinique. Or ce contenu, combiné à d'autres informations (âge,
service, période, pathologie rare), peut suffire à ré-identifier une personne. Le CEPD
(ex-G29, avis 05/2014) et la CNIL rappellent que le simple masquage d'identifiants
directs ne constitue pas une anonymisation.

Conséquence pratique : un texte produit par l'outil ne peut **pas** être publié, partagé
librement ou envoyé à un service tiers au motif qu'il serait
« anonyme ».

## 2. Ce que garantit l'architecture

- **Traitement 100 % local** : extraction, OCR, règles et modèle tournent sur le poste.
  Aucune requête réseau n'est émise pendant le traitement d'un document. Le seul accès
  réseau est le téléchargement unique du modèle `AP-HP/eds-pseudo-public`, déclenché
  explicitement par l'utilisateur.
  La télémétrie ONNX Runtime est désactivée au démarrage et la CI vérifie qu'un lot
  de PDF fictifs se traite dans la CLI et l'interface sans connexion externe.
- **Écoute locale uniquement** : l'interface web écoute sur `127.0.0.1` et refuse
  d'écouter sur le réseau sans `MEDANONYMIZE_ALLOW_REMOTE=1` (elle n'a pas
  d'authentification).
- **Pas de texte brut dans les réponses** : en mode pseudonymisation, l'API ne renvoie
  que le texte balisé, jamais les entités en clair ; le mode « extraction seule » est
  réservé aux appels locaux.
- **Aucune ressource distante** dans l'interface (polices, CDN) : rien ne signale à un
  tiers qu'un document est en cours de traitement.
- **Pas de repli silencieux** : si le mode modèle est demandé et que le modèle est
  absent, le traitement échoue au lieu de basculer sans prévenir sur les règles seules.

## 3. Risques résiduels

1. **Identifiants manqués** (faux négatifs). Le benchmark fictif du README en montre
   la nature : en mode règles seules, des noms et des villes sans contexte identifiable
   peuvent passer. Le mode modèle réduit ce risque sans
   l'annuler. **Aucun taux de rappel ne vaut garantie** sur vos documents.
2. **Erreurs d'OCR** : sur un scan, un nom mal lu (« Fontalne ») échappe aux règles et
   au modèle, puis reste lisible pour un humain.
3. **Quasi-identifiants cliniques** : pathologie rare, combinaison âge + service +
   dates, profession, description d'un accident. L'outil ne les masque pas.
4. **Éléments non textuels** : signatures manuscrites, tampons, logos, photos,
   codes-barres ne sont pas vérifiés.
5. **Métadonnées du PDF** (auteur, titre, annotations) : l'outil les signale mais ne
   modifie jamais le fichier d'origine, qui reste entièrement identifiant.
6. **Décalage de dates** (`--date-mode shift`) : il préserve les intervalles ; une
   seule date réelle connue par ailleurs permet de retrouver le décalage du document.
7. **Sur-masquage** (faux positifs) : un éponyme (« maladie de Crohn ») ou un
   médicament masqué à tort dégrade la valeur clinique du texte. Le benchmark le
   mesure séparément.

## 4. Valider l'outil sur vos documents

Les chiffres du README portent sur des comptes rendus **fictifs** et générés : ils
montrent le fonctionnement de l'outil, ils ne prédisent pas sa performance sur vos
documents. Avant tout usage :

1. **Cadre** : vérifiez la base légale et la finalité avec votre DPO ; travaillez sur
   un poste autorisé à traiter ces données. Rien ne sort du poste, mais les fichiers
   produits doivent rester dans votre environnement sécurisé.
2. **Échantillon** : tirez au hasard 30 à 100 comptes rendus représentatifs (services,
   modèles de courrier, PDF texte **et** scannés).
3. **Annotation de référence** : deux personnes surlignent indépendamment tous les
   identifiants (y compris dans les en-têtes et signatures) ; arbitrez les
   désaccords.
4. **Mesure** : traitez l'échantillon (`medanonymize cr.pdf -o cr.txt --mode model`) et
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
