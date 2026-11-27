"""
Détection PHI à base de règles — filet de sécurité derrière le modèle eds-pseudo.

Deux invariants gouvernent ce module :

1. **Aucun motif ne franchit un saut de ligne.** On utilise `[ \\t]` et jamais `\\s`,
   et les quantificateurs sont bornés. C'est la correction du bug qui faisait avaler
   le nom du patient par le motif hôpital :
   `CENTRE HOSPITALIER SAINT-ANTOINE\\nDUPONT Marie` -> `<HOPITAL>`.
2. **`IGNORECASE` est réservé aux libellés non ambigus.** `CH|CHU|CHR` restent
   sensibles à la casse et bornés par `\\b`, sinon `CH` mord dans `CHIRURGIE`,
   `CHOREE`, `CHOLESTEROL`.

Le module ne dépend ni d'edsnlp ni de spaCy : il est testable seul et instantané.
"""

from __future__ import annotations

import re
import unicodedata

from medanonymize.communes import find_communes
from medanonymize.dates import (
    FULL_PROSE_DATE,
    NUMERIC_DATE_PATTERN,
    RE_FULL_DATE,
    RE_MONTH_DATE,
    RE_PARTIAL_NUMERIC_DATE,
    RE_PROSE_DATE,
    parse_date,
)
from medanonymize.spans import PhiSpan

# --------------------------------------------------------------------------------------
# Vocabulaires
# --------------------------------------------------------------------------------------

CIVILITES = (
    r"M\.|MM\.|Mr\.?|Mme\.?|Mmes\.?|Mlle\.?|Melle\.?|Madame|Monsieur|Mademoiselle|"
    r"Dr\.?|Dre\.?|Docteur|Pr\.?|Professeur|Patient\.?e?|Patiente|"
    r"Interne|Externe|Sage-femme|Infirmi[èe]re?|Kin[ée]sith[ée]rapeute|"
    r"Chirurgien|Anesth[ée]siste|Radiologue|Cardiologue|Neurologue|Confr[èe]re"
)

# Libellés d'établissement non ambigus.
# `Service de` et `Unité de soins` ont été retirés : un nom de service n'identifie
# personne, et les inclure masquait « SERVICE DE CARDIOLOGIE » et « Unité de soins
# intensifs », c'est-à-dire du contenu clinique.
ETABLISSEMENTS_LONGS = (
    r"H[ôo]pitaux?|H[ôo]pital|Centre[ \t]+Hospitalier(?:[ \t]+(?:Universitaire|R[ée]gional))?|"
    r"Groupe(?:ment)?[ \t]+Hospitalier|Polyclinique|Clinique|"
    r"Maison[ \t]+de[ \t]+[Ss]ant[ée]|Centre[ \t]+de[ \t]+[Ss]oins|"
    r"Centre[ \t]+Anti[ \t\-]?Canc[ée]reux|Institut|EHPAD|Fondation"
)

# Abréviations : sensibles à la casse et ancrées, pour ne pas mordre dans les mots
# cliniques (CHIRURGIE, CHOREE...).
ETABLISSEMENTS_ABBR = r"CHU|CHRU|CHR|CHI|GHU|GHT|APHP|AP-HP|CH"

VOIES = (
    r"rue|avenue|av\.|boulevard|bd\.?|impasse|place|all[ée]e|chemin|route|quai|"
    r"cours|square|villa|passage|faubourg|promenade|espla[n]ade"
)

# Tokens capitalisés qui ne sont JAMAIS un nom de personne. Le bug d'origine produisait
# « Patient: Marie Dupont Né(e) le: » -> « <NOM>(e) le: » parce que « Né » était happé.
NOT_A_NAME = {
    "ne", "nee", "né", "née", "nes", "nées", "le", "la", "les", "du", "de", "des",
    "et", "au", "aux", "en", "par", "pour", "vu", "vue", "date", "dates",
    "adresse", "adresses", "adresse", "adresse", "ipp", "nir", "nda", "rpps", "adeli",
    "tel", "tél", "telephone", "téléphone", "email", "mail", "fax", "service",
    "docteur", "dr", "professeur", "pr", "madame", "monsieur", "mademoiselle",
    "compte", "rendu", "consultation", "hospitalisation", "sejour", "séjour",
    "motif", "conclusion", "examen", "clinique", "biologie", "traitement",
    "antecedents", "antécédents", "histoire", "maladie", "diagnostic", "evolution",
    "évolution", "suivi", "total", "signature", "cordialement", "confraternellement",
    "sincères", "salutations", "page", "sur", "ancien", "nouveau", "chambre",
    "unite", "unité", "batiment", "bâtiment", "etage", "étage", "secretariat",
    "secrétariat", "objet", "reference", "référence", "copie", "destinataire",
    "hopital", "hôpital", "centre", "hospitalier", "clinique", "institut",
    "naissance", "sexe", "age", "âge", "agee", "âgée", "âgé", "agé", "poids",
    "taille", "allergie", "allergies", "traitant", "referent", "référent",
    "hospitalise", "hospitalisé", "hospitalisée", "admis", "admise", "sorti",
    "sortie", "revu", "revue", "presente", "présente", "presentait", "présentait",
}

# Idem pour les patronymes isolés en majuscules d'un en-tête de courrier.
NOT_A_HEADER_NAME = {
    "compte", "rendu", "service", "unite", "unité", "pole", "pôle", "hopital",
    "hôpital", "centre", "hospitalier", "universitaire", "regional", "régional",
    "clinique", "polyclinique", "institut", "groupe", "federation", "fédération",
    "departement", "département", "consultation", "hospitalisation", "urgences",
    "cardiologie", "neurologie", "pneumologie", "radiologie", "chirurgie",
    "pediatrie", "pédiatrie", "gynecologie", "gynécologie", "oncologie",
    "psychiatrie", "reanimation", "réanimation", "anesthesie", "anesthésie",
    "gastro", "enterologie", "entérologie", "dermatologie", "rhumatologie",
    "endocrinologie", "nephrologie", "néphrologie", "urologie", "ophtalmologie",
    "orl", "stomatologie", "medecine", "médecine", "interne", "generale", "générale",
    "laboratoire", "pharmacie", "imagerie", "biologie", "anatomopathologie",
    "motif", "conclusion", "examen", "traitement", "diagnostic", "antecedents",
    "antécédents", "observation", "evolution", "évolution", "synthese", "synthèse",
    "ordonnance", "certificat", "lettre", "courrier", "objet", "date", "page",
    "monsieur", "madame", "docteur", "professeur", "confrere", "confrère",
    "resultats", "résultats", "prescription", "posologie", "allergies",
}


def _clean(token: str) -> str:
    return token.strip(" \t.,;:()[]").lower()


# --------------------------------------------------------------------------------------
# Motifs
# --------------------------------------------------------------------------------------

RE_DATE_NAISSANCE = re.compile(
    r"\b(?:n[ée]{1,2}\(?e?\)?[ \t]*(?:le)?|date[ \t]+de[ \t]+naissance|ddn)"
    rf"[ \t]*:?[ \t]*({NUMERIC_DATE_PATTERN}\b|{FULL_PROSE_DATE})",
    re.IGNORECASE,
)
_CLINICAL_SCORE = r"TA|PA|EVA|MMS"
RE_SCORE_CONTEXT = re.compile(
    rf"\b(?:{_CLINICAL_SCORE}|score(?:[ \t]+de[ \t]+[^\W\d_]+)?|"
    r"pression[ \t]+art[ée]rielle)[ \t:=]*(?:\([ \t]*)?$", re.IGNORECASE,
)
RE_PARTIAL_DATE_CUE = re.compile(
    r"\b(?:le|du|au|depuis|jusqu'au|RDV|date)[ \t:=]*(?:\([ \t]*)?$",
    re.IGNORECASE,
)

# La garde de fin ne rejette que d'autres chiffres : refuser un `.` faisait échouer
# la capture sur un numéro en fin de phrase, qui se voyait alors tronqué.
RE_TEL = re.compile(
    r"(?<![\d/\-])(?:(?:\+33|0033)[ \t]*(?:\(0\)[ \t]*)?|0)"
    r"[1-9](?:[ \t.\-]?\d{2}){4}(?!\d)"
)

# Numéros étrangers : fréquents en zone frontalière et dans les CR de patients
# résidant hors de France. L'indicatif +33 seul ne suffit pas.
RE_TEL_ETRANGER = re.compile(
    r"(?<![\d/\-])(?:\+|00)(?:1|[2-9][0-9])(?:[ \t.\-]?\d){6,12}(?!\d)"
)
_EXTENSION = r"(?:poste[ \t]*\d{2,6}|p\.[ \t]*\d{3,6})"
RE_TEL_EXTENSION = re.compile(
    rf"[ \t]*(?:\([ \t]*({_EXTENSION})[ \t]*\)|({_EXTENSION})(?!\w))",
    re.IGNORECASE,
)

# IBAN : présent dans les CR contenant une prise en charge financière ou un devis.
RE_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ \t]?[A-Z0-9]{4}){2,7}(?:[ \t]?[A-Z0-9]{1,4})?\b")
RE_IBAN_LABEL = re.compile(
    r"\bIBAN[ \t]*:?[ \t]*(F[RP][0-9OISBL]{2,3}"
    r"(?:[ \t]+[0-9A-Z]{4}){5}[ \t]+[0-9OISBL]{3})\b",
    re.IGNORECASE,
)

# Mutuelle, CPAM, ALD : identifiants administratifs absents de la version précédente.
RE_ID_ASSURANCE = re.compile(
    r"\b(?:mutuelle|compl[ée]mentaire[ \t]+sant[ée]|CMU(?:-C)?|"
    r"(?:num[ée]ro|n[°o])[ \t]*(?:d')?(?:adh[ée]rent|contrat|affiliation|allocataire)|"
    r"CPAM|caisse|organisme[ \t]+payeur|ALD|AME|"
    r"(?:num[ée]ro|n[°o])[ \t]*de[ \t]*(?:mutuelle|t[ée]l[ée]transmission))\b"
    # Pas d'espace dans la valeur : l'autoriser faisait déborder la capture sur le
    # libellé suivant (« 4587963210  - N° adhérent »).
    r"[ \t]*(?:n[°o])?[ \t]*:?[ \t]*"
    r"((?=[\dA-Z.-]*\d)[A-Z0-9][\dA-Z]{3,19}(?:[.-][\dA-Z]{1,10})*)(?!\w)",
    re.IGNORECASE,
)

_SIV_BLOCK = r"(?!SS|WW)[A-HJ-NP-TV-Z]{2}"
RE_PLAQUE = re.compile(
    rf"\b(?:{_SIV_BLOCK}[ \t-]?(?!000)\d{{3}}[ \t-]?{_SIV_BLOCK}|"
    r"(?!0+(?!\d))\d{1,4}[ \t-]+[A-Z]{1,3}[ \t-]+(?:0[1-9]|[1-8]\d|9[0-5]|2[AB]|97[1-6]))\b"
)
RE_VEHICULE = re.compile(
    r"\b(?:immatricul\w*|v[ée]hicules?|plaques?|voitures?)\b", re.IGNORECASE
)
VEHICLE_CONTEXT = 30

RE_MAIL = re.compile(
    r"(?<![\w.%+\-\u0300-\u036f])[\w.%+\-\u0300-\u036f]+"
    r"@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
)
RE_MAIL_LABEL = re.compile(
    r"\b(?:courriel|e-?mail|messagerie)[ \t]*:[ \t]*"
    r"([\w.%+\-]+[ \t]*@[ \t]*[\w\-]+(?:[ \t]*\.[ \t]*[\w\-]+)*[ \t]*\.[ \t]*[a-z]{2,})\b",
    re.IGNORECASE,
)

RE_URL = re.compile(
    r"(?<![\w@.])(?:https?://[^\s<>\"]{4,120}|"
    r"www\.[\w-]+(?:\.[\w-]+)+(?:[/?#][^\s<>\"]{0,120})?)", re.IGNORECASE
)

# NIR : candidat large, validé ensuite par comptage de chiffres. L'ancien motif
# exigeait un préfixe [12] et ratait les NIR provisoires (7, 8).
RE_SECU_CANDIDAT = re.compile(r"(?<!\d)[12783][\d \t.\-]{12,24}(?!\d)")

RE_SECU_MOTCLE = re.compile(
    r"\b(?:NIR|N\.?I\.?R\.?|num[ée]ro[ \t]+de[ \t]+s[ée]curit[ée][ \t]+sociale|"
    r"s[ée]curit[ée][ \t]+sociale|matricule|INS(?:-C|-NIR)?)[ \t]*(?:n[°o])?[ \t]*:?[ \t]*"
    r"([\d \t.\-]{13,25})",
    re.IGNORECASE,
)

# Identifiants hospitaliers : totalement absents de la version d'origine, alors que
# ce sont des identifiants directs.
RE_IPP = re.compile(
    r"\b(?:IPP|I\.P\.P\.?|identifiant[ \t]+(?:permanent[ \t]+du[ \t]+)?patient|"
    r"num[ée]ro[ \t]+patient|n[°o][ \t]*patient)"
    r"[ \t]*(?:n[°o])?[ \t]*:?[ \t]*((?:[A-Z]{1,5}-?)?\d[\dA-Z\-]{2,19})\b",
    re.IGNORECASE,
)

RE_NDA = re.compile(
    r"\b(?:NDA|N\.D\.A\.?|num[ée]ro[ \t]+de[ \t]+dossier|n[°o][ \t]*(?:de[ \t]*)?"
    r"(?:dossier|s[ée]jour|venue|admission|passage)|dossier[ \t]+n[°o]|"
    r"s[ée]jour[ \t]+n[°o]|venue[ \t]+n[°o]|s[ée]jour(?=[ \t]*:))"
    r"[ \t]*(?:n[°o])?[ \t]*:?[ \t]*((?:[A-Z]-?)?\d[\dA-Z\-]{2,19})\b",
    re.IGNORECASE,
)

RE_RPPS = re.compile(
    r"\bRPPS\b[ \t]*(?:n[°o])?[ \t]*:?[ \t]*(1[ \t-]*0(?:[ \t-]*\d){9}\d?)\b",
    re.IGNORECASE,
)
RE_ADELI_FINESS = re.compile(
    r"\b(?:ADELI|FINESS)\b[ \t]*(?:n[°o])?[ \t]*:?[ \t]*(\d(?:[ \t-]*\d){8})\b",
    re.IGNORECASE,
)
RE_ID_PRO = re.compile(
    r"\b(?:SIRET|N[°o][ \t]*(?:d')?(?:ordre|inscription))"
    r"[ \t]*(?:n[°o])?[ \t]*:?[ \t]*([\d \t\-]{8,20})",
    re.IGNORECASE,
)
_NUM_CUE = r"(?:n[°ºo]|num[ée]ro)"
_NUMBER_SIGN = r"n[°º](?=[^\W_])"
_REF_CUE = r"(?:r[ée]f\.?|r[ée]f[ée]rence)"
_VALUE_SEPARATOR = r"(?:[ \t]*:[ \t]*|[ \t]+)"
RE_NUMBER_REFERENCE = re.compile(
    rf"\b(?:(?:(?P<device>pacemaker[ \t]+(?:{_NUM_CUE}[ \t]+(?:de[ \t]+)?)?s[ée]rie)|"
    rf"{_NUM_CUE}(?:[ \t]+(?:de[ \t]+)?s[ée]rie)?|{_REF_CUE}){_VALUE_SEPARATOR}|{_NUMBER_SIGN})"
    r"(?P<value>[^\W_]+(?:-[^\W_]+)*)\b",
    re.IGNORECASE,
)
RE_DICTATION_REF = re.compile(
    rf"\b(?i:{_REF_CUE}){_VALUE_SEPARATOR}([A-ZÀ-Ÿ]{{2,4}}/[A-Za-zÀ-ÿ]{{2,4}})\b"
)
_CLINICAL_UNIT = (
    r"(?:[mµμun]?g|kg|[mµμu]?mol|(?:m|d|c|µ|μ)?l(?!['’])|mm(?:hg)?|cm|"
    r"UI|IU|U|mUI|Giga|bpm|Hz|kPa|kcal|ans?|unit[ée]s?|cellules?|comprim[ée]s?)\b|%"
)
RE_REFERENCE_UNIT = re.compile(rf"\d+[ \t]*(?:\|[ \t]*)?(?:{_CLINICAL_UNIT})", re.IGNORECASE)
RE_DATE_UNIT = re.compile(rf"[ \t]*(?:{_CLINICAL_UNIT})", re.IGNORECASE)
RE_REFERENCE_MEASUREMENT = re.compile(r"(?:[.,/]\d|[ \t]*[%/])")
RE_CLINICAL_REFERENCE_CUE = re.compile(
    r"\b(?:dose|posologie|concentration|valeur|r[ée]sultat|glyc[ée]mie|"
    r"cr[ée]atinine|h[ée]moglobine|plaquettes|leucocytes|CRP)[ \t]+$", re.IGNORECASE
)

RE_CHAMBRE = re.compile(
    r"\b(?:chambre|lit|box)\b[ \t]*(?:n[°o])?[ \t]*:?[ \t]*"
    r"((?=[\dA-Z-]{0,7}\d)[\dA-Z][\dA-Z-]{0,7})\b",
    re.IGNORECASE,
)

# Code postal + ville, bornés, sans traversée de ligne.
RE_ZIP_VILLE = re.compile(
    r"(?<!\d)\b((?:0[1-9]|[1-8]\d|9[0-8])\d{3})(?!\d)"
    r"(?:[ \t]+([A-ZÀ-Ÿ][A-ZÀ-Ÿa-zà-ÿ\-']{1,24}(?:[ \t\-][A-ZÀ-Ÿ][A-ZÀ-Ÿa-zà-ÿ\-']{1,24}){0,3}))?"
)

# Adresse : borne à 60 caractères et s'arrête en fin de cellule ou devant un code postal.
RE_ADRESSE = re.compile(
    rf"\b\d{{1,4}}(?:[ \t]?(?:bis|ter|quater))?[ \t]+(?:{VOIES})\b[ \t]+"
    r"[^\n,;|]{2,60}?(?=[,;\n|]|[ \t]\d{5}|$)",
    re.IGNORECASE,
)

# Établissements — la partie identifiante est le NOM, pas le type d'établissement.
# On exige donc au moins un token de nom propre : « CLINIQUE » nu (dans « EXAMEN
# CLINIQUE ») ne matche plus, « Clinique Pasteur » si.
_MOT_ETAB = r"(?:(?i:de|du|des|la|le|les|d'|au|aux)[ \t]*)?(?:Saint[e]?[ \t\-])?[A-ZÀ-Ÿ][\wÀ-ÿ'\-]{1,20}"
_TAIL_ETAB = rf"(?:[ \t]+{_MOT_ETAB}){{1,4}}"

# `(?i:...)` limite l'insensibilité à la casse au libellé : appliquer `re.IGNORECASE`
# au motif entier ferait accepter des minuscules là où `[A-ZÀ-Ÿ]` exige une capitale.
RE_ETAB_LONG = re.compile(rf"\b(?:(?i:{ETABLISSEMENTS_LONGS})){_TAIL_ETAB}")
RE_ETAB_ABBR = re.compile(rf"\b(?:{ETABLISSEMENTS_ABBR})\b{_TAIL_ETAB}")
RE_ETAB_HEAD = re.compile(rf"(?i:{ETABLISSEMENTS_LONGS}|{ETABLISSEMENTS_ABBR})\b")
RE_EXAMEN = re.compile(r"\bexamen[ \t]+$", re.IGNORECASE)
RE_ETAB_CLINICAL = re.compile(
    r"\b(?:norm(?:al(?:e?s)?|aux)|anorm(?:al(?:e?s)?|aux)|"
    r"rassurant(?:e?s)?|pathologiques?|stables?|neurologiques?|cardiaques?|"
    rf"respiratoires?|objectifs?|objectives?|inchang[ée]e?s?|{_CLINICAL_SCORE}|SpO2|FC)\b",
    re.IGNORECASE,
)
RE_WEAK_CITY_CUE = re.compile(r"\b(?:en|de|du|des)[ \t]*$", re.IGNORECASE)
WEAK_CITY_WORDS = {"son", "sa", "ses", "leur", "leurs", "ville", "domicile"}

# Un token de nom : capitale initiale, puis composition par trait d'union ou apostrophe
# avec capitale interne autorisée — « Jean-Pierre », « D'Artagnan », « Saint-Exupéry ».
# Sans la partie composée, « Jean-Pierre BERNARD » ne masquait que « Jean- ».
_TOKEN_NOM = (
    r"(?:[A-ZÀ-Ÿ][A-Za-zÀ-ÿ']{1,24}(?:[\-'][A-ZÀ-Ÿa-zà-ÿ][A-Za-zÀ-ÿ']{0,24})*)"
)

# Un prénom peut être saisi en minuscules (« docteur bernard Leroy ») : on tolère un
# token minuscule à condition qu'un nom capitalisé suive, et on l'inclut dans l'empan.
_PREFIXE_MINUSCULE = r"(?:[a-zà-ÿ][a-zà-ÿ\-']{1,20}[ \t]+)?"
_SUITE_NOM = rf"(?:[ \t]+(?:(?i:de|du|des|la|le|van|von|del|da)[ \t]+){{0,2}}{_TOKEN_NOM}){{0,3}}"

# Le libellé de civilité est insensible à la casse, le nom ne l'est pas.
RE_NOM_CIVILITE = re.compile(
    rf"\b(?:(?i:{CIVILITES}))[ \t]*:?[ \t]+"
    rf"({_PREFIXE_MINUSCULE}{_TOKEN_NOM}{_SUITE_NOM})"
)

# Nom introduit par un lien de parenté : « sa fille Marie », « son époux M. Durand ».
# Aucune civilité ne précède forcément le prénom, donc les règles de civilité seules
# laissaient ces noms en clair.
RE_NOM_PARENTE = re.compile(
    r"\b(?i:(?:sa|son|ses|leur|la|le)[ \t]+"
    r"(?:fille|fils|m[èe]re|p[èe]re|maman|papa|[ée]pouse?|[ée]poux|mari|conjoint\.?e?|"
    r"compagne?|compagnon|s[oœ]ur|fr[èe]re|grand-m[èe]re|grand-p[èe]re|"
    r"tante|oncle|cousine?|ni[èe]ce|neveu|petite?-(?:fille|fils)|"
    r"tutrice|tuteur|aidante?|voisine?|amie?))"
    rf"[ \t]+((?:(?i:M\.|Mme|Mlle|Dr)[ \t]+)?{_TOKEN_NOM}(?:[ \t]+{_TOKEN_NOM}){{0,2}})"
)

# Initiale isolée après une civilité : « Mme D. », « M. B. ». Le nom est réduit à une
# lettre mais reste identifiant en contexte, et n'était pas masqué.
RE_INITIALE = re.compile(
    rf"\b(?:(?i:{CIVILITES}))[ \t]+((?:[A-ZÀ-Ÿ]\.[ \t]?){{1,3}})"
)

# Profession et employeur : identifiants indirects, forts en zone peu dense.
RE_PROFESSION = re.compile(
    r"\b(?i:(?P<label>profession|m[ée]tier|employeur)|"
    r"(?P<role>exerce[ \t]+(?:comme|en[ \t]+tant[ \t]+que)|travaille[ \t]+comme)|"
    r"travaille[ \t]+(?:chez|[àa])|salari[ée]e?[ \t]+(?:chez|de)|"
    r"employ[ée]e?[ \t]+(?:chez|de))"
    r"(?:[ \t]*:[ \t]*|[ \t]+)(?P<value>[^\n,.;:!?|]{3,45})"
)
RE_PROFESSION_STOP = re.compile(
    r"\b(?:[àa]|au|aux|avec|chez|de|des|du|dans|en|depuis|pour|par|sous|sans|"
    r"avant|apr[èe]s|mais|et|ou|dyspn[ée]e|douleurs?|fatigue|infarctus)\b",
    re.IGNORECASE,
)
RE_OCCUPATION = re.compile(
    r"(?:agricul(?:teur|trice)|aide-soignant[e]?|artisan[e]?|avocat[e]?|"
    r"boulanger|boulangère|chauffeur|commercial[e]?|comptable|cuisini(?:er|ère)|"
    r"[ée]lectricien(?:ne)?|enseignant[e]?|infirmi(?:er|ère)|institut(?:eur|rice)|"
    r"ing[ée]nieur[e]?|ma[çc]on|m[ée]canicien(?:ne)?|m[ée]decin|menuisier|"
    r"ouvri(?:er|ère)|plombier|professeur[e]?|secr[ée]taire|technicien(?:ne)?|"
    r"vendeu(?:r|se))\b", re.IGNORECASE,
)

# Âge élevé : un grand âge est rare, donc singularisant. La pratique de référence
# consiste à ne pas publier les âges au-delà de 89 ans en clair.
RE_AGE = re.compile(
    r"\b(?:[âa]g[ée]e?[ \t]+de[ \t]+|[âa]ge[ \t]*:?[ \t]*)?(\d{1,3})[ \t]*"
    r"(?:ans?|années?)\b",
    re.IGNORECASE,
)

#: Seuil au-delà duquel un âge est généralisé plutôt que laissé en clair.
AGE_THRESHOLD = 89

# Patronyme en MAJUSCULES suivi d'un prénom, en tête de ligne (en-tête de courrier).
# L'ancien motif exigeait `[A-ZÀ-Ÿ][a-zà-ÿ\-]+` et ratait donc `DUPONT Marie`,
# alors que c'est la forme dominante dans les CR.
RE_NOM_MAJUSCULES = re.compile(
    r"(?m)^[ \t]*([A-ZÀ-Ÿ]{2,}(?:[ \t\-'][A-ZÀ-Ÿ]{2,})?)"
    r"[ \t]+([A-ZÀ-Ÿ][a-zà-ÿ\-']{1,24}(?:[ \t]+[A-ZÀ-Ÿ][a-zà-ÿ\-']{1,24})?)\b"
)

# Les libellés les plus spécifiques d'abord : « nom de naissance » doit être essayé
# avant « nom », sinon l'alternance s'arrête sur le préfixe court.
_NAME_LABELS = (
    r"nom[ \t]+de[ \t]+naissance|nom[ \t]+du[ \t]+patient|nom[ \t]+d'usage|"
    r"nom[ \t]+de[ \t]+jeune[ \t]+fille|"
    r"patiente|patient|pr[ée]nom|nom|b[ée]n[ée]ficiaire|assur[ée]e?|adress[ée]e?[ \t]+par|"
    r"demandeur|prescripteur|op[ée]rateur|r[ée]dacteur|signataire|correspondant|destinataire|"
    r"[àa][ \t]+l['’]attention[ \t]+de|sign[ée]e?[ \t]+par|valid[ée]e?[ \t]+par|"
    r"m[ée]decin[ \t]+(?:traitant|prescripteur|adresseur|r[ée]f[ée]rent)"
)
RE_NOM_APRES_LABEL = re.compile(
    rf"\b(?i:{_NAME_LABELS}){_VALUE_SEPARATOR}"
    rf"({_PREFIXE_MINUSCULE}{_TOKEN_NOM}{_SUITE_NOM}(?:[ \t]+[A-ZÀ-Ÿ]\.)?)"
)
_TABLE_NAME_TOKEN = r"[^\W\d_]+(?:['’\-][^\W\d_]+)*\.?"
RE_TABLE_NAME = re.compile(
    rf"(?i:{_NAME_LABELS})[ \t]*:[ \t]*({_TABLE_NAME_TOKEN}(?:[ \t]+{_TABLE_NAME_TOKEN}){{0,4}})"
)
RE_NAME_LABEL = re.compile(_NAME_LABELS, re.IGNORECASE)
RE_TABLE_PIPE = re.compile(r"(?<!\\)\|")
RE_PATIENT_SURNAME = re.compile(
    r"\bnom(?:[ \t]+(?:du[ \t]+patient|de[ \t]+naissance|d['’]usage))?[ \t]*[:|][ \t]*$",
    re.IGNORECASE,
)
RE_PATIENT_NAME = re.compile(
    r"\bpatient[e]?[ \t]*[:|][ \t]*(?:" + CIVILITES + r")[ \t]+$|"
    r"\bpatient[e]?[ \t]*[:|][ \t]*$", re.IGNORECASE,
)
RE_NAME_CIVILITY_PREFIX = re.compile(rf"^(?:{CIVILITES}|M)[ \t]+", re.IGNORECASE)

# Longueur maximale acceptée pour un empan issu des règles : garde-fou contre toute
# sur-capture résiduelle qui effacerait du contenu clinique.
MAX_SPAN_LEN = 80


def _digits(raw: str) -> str:
    return re.sub(r"\D", "", raw)


def _trim_tokens(
    text: str, start: int, end: int, stopset: set[str], *, keep_leading: set[str] | None = None,
    lowercase_particles: bool = False,
) -> tuple[int, int] | None:
    """
    Rogner aux extrémités les tokens qui ne peuvent pas appartenir à l'entité.

    Corrige deux sur-captures observées : « Patient: Marie Dupont Né(e) le: » qui
    produisait `<NOM>(e) le:` en happant « Né », et « 75002 Paris Date: » où le
    libellé « Date » se retrouvait dans `<VILLE>`.
    """
    tokens = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", text[start:end])]
    if not tokens:
        return None
    while tokens and _clean(tokens[-1][0]) in stopset:
        tokens.pop()
    while tokens and _clean(tokens[0][0]) in stopset:
        raw = tokens[0][0]
        if (len(tokens) > 1 and keep_leading and _clean(raw) in keep_leading
                and (raw[0].isupper() or lowercase_particles)):
            break
        tokens.pop(0)
    if not tokens:
        return None
    return start + tokens[0][1], start + tokens[-1][2]


def _trim_name(
    text: str, start: int, end: int, *, lowercase_particles: bool = False,
) -> tuple[int, int] | None:
    """Rogner les tokens capitalisés qui ne sont pas des noms de personne."""
    return _trim_tokens(
        text, start, end, NOT_A_NAME, keep_leading={"le", "la", "du", "des"},
        lowercase_particles=lowercase_particles,
    )


def _add(
    spans: list[PhiSpan], start: int, end: int, label: str, *, max_len: int = MAX_SPAN_LEN
) -> None:
    """Ajouter un empan en refusant les longueurs aberrantes et les sauts de ligne."""
    if end <= start or (end - start) > max_len:
        return
    spans.append(PhiSpan(start, end, label, source="rules"))


def _find_labelled_phi(
    text: str, *, table: bool = False, unit_after_value: bool = False,
) -> list[PhiSpan]:
    spans: list[PhiSpan] = []
    for match in RE_DATE_NAISSANCE.finditer(text):
        _add(spans, match.start(1), match.end(1), "DATE_NAISSANCE")

    for match in RE_MAIL_LABEL.finditer(text):
        _add(spans, match.start(1), match.end(1), "MAIL")

    for match in RE_IBAN_LABEL.finditer(text):
        _add(spans, match.start(1), match.end(1), "IBAN")

    for match in RE_SECU_MOTCLE.finditer(text):
        raw = match.group(1).rstrip(" \t.-")
        if len(_digits(raw)) >= 13:
            _add(spans, match.start(1), match.start(1) + len(raw), "SECU")

    for regex, label in (
        (RE_IPP, "IPP"),
        (RE_NDA, "NDA"),
        (RE_RPPS, "ID_PRO"),
        (RE_ADELI_FINESS, "ID_PRO"),
        (RE_ID_PRO, "ID_PRO"),
        (RE_CHAMBRE, "CHAMBRE"),
        (RE_ID_ASSURANCE, "ID_ASSURANCE"),
    ):
        for match in regex.finditer(text):
            raw = match.group(1).rstrip(" \t.-")
            _add(spans, match.start(1), match.start(1) + len(raw), label, max_len=24)

    for match in RE_NUMBER_REFERENCE.finditer(text):
        start, end = match.span("value")
        if len(_digits(match["value"])) < 5:
            continue
        if RE_REFERENCE_UNIT.match(text, start) or (unit_after_value and match["value"].isdigit()):
            continue
        if RE_REFERENCE_MEASUREMENT.match(text, end):
            continue
        if RE_CLINICAL_REFERENCE_CUE.search(text[max(0, match.start() - 32):match.start()]):
            continue
        _add(spans, start, end, "ID_PRO" if match["device"] else "NDA", max_len=32)

    for match in RE_DICTATION_REF.finditer(text):
        _add(spans, *match.span(1), "NDA")

    for match in RE_PROFESSION.finditer(text):
        value = match["value"].strip()
        stop = RE_PROFESSION_STOP.search(value)
        if stop:
            value = value[:stop.start()].rstrip()
        if len(value) < 3:
            continue
        if match["role"] and not RE_OCCUPATION.match(value):
            continue
        if not (match["label"] or match["role"] or value[0].isupper()):
            continue
        start = match.start("value") + len(match["value"]) - len(match["value"].lstrip())
        _add(spans, start, start + len(value), "PROFESSION", max_len=45)

    if table:
        name = RE_TABLE_NAME.fullmatch(text)
        if (name and not re.match(r"(?i:sous)\b", name[1])
                and not RE_NAME_LABEL.fullmatch(name[1])):
            trimmed = _trim_name(text, *name.span(1), lowercase_particles=True)
            if trimmed:
                _add(spans, *trimmed, "NOM", max_len=60)

    for regex in (RE_NOM_CIVILITE, RE_NOM_PARENTE, RE_NOM_APRES_LABEL):
        if table and regex is RE_NOM_APRES_LABEL:
            continue
        for match in regex.finditer(text):
            if re.match(r"(?i:sous)\b", match[1]):
                continue
            trimmed = _trim_name(text, *match.span(1))
            if trimmed:
                _add(spans, *trimmed, "NOM", max_len=60)

    for match in RE_INITIALE.finditer(text):
        raw = match.group(1).rstrip(" \t")
        _add(spans, match.start(1), match.start(1) + len(raw), "NOM", max_len=12)

    for start, end in find_communes(text):
        if RE_WEAK_CITY_CUE.search(text[max(0, start - 12):start]):
            if not text[start].isupper() or text[start:end].casefold() in WEAK_CITY_WORDS:
                continue
        _add(spans, start, end, "VILLE")
    return spans


def _find_table_phi(text: str) -> list[PhiSpan]:
    spans: list[PhiSpan] = []
    row_start = 0
    for line in text.splitlines(keepends=True):
        row = line.rstrip("\r\n")
        pipes = [m.start() for m in RE_TABLE_PIPE.finditer(row)]
        if pipes:
            cells = [
                (row[start:end], start)
                for start, end in zip([0, *(pos + 1 for pos in pipes)], [*pipes, len(row)], strict=True)
            ]
            for (raw_label, _), (raw_value, offset) in zip(cells, cells[1:]):
                label, value = raw_label.strip().strip("*").strip(), raw_value.strip()
                if not label or not value:
                    continue
                prefix = label.rstrip(":") + " : "
                value_start = row_start + offset + len(raw_value) - len(raw_value.lstrip())
                unit_after_value = value.isdigit() and RE_REFERENCE_UNIT.match(row, value_start - row_start)
                for span in _find_labelled_phi(
                    prefix + value, table=True, unit_after_value=bool(unit_after_value),
                ):
                    if span.start >= len(prefix):
                        _add(spans, value_start + span.start - len(prefix),
                             value_start + span.end - len(prefix), span.label)
        row_start += len(line)
    return spans


def date_shift_identity(text: str) -> str | None:
    """Choisir une identité patient à partir des libellés administratifs."""
    spans = sorted(_find_labelled_phi(text) + _find_table_phi(text))
    for label in ("IPP", "SECU"):
        for span in spans:
            if span.label != label:
                continue
            raw = text[span.start:span.end]
            if label == "SECU" and len(_digits(raw)) in (13, 15):
                return "nir:" + _digits(raw)[:13]
            if label == "IPP":
                return "ipp:" + "".join(char for char in raw.casefold() if char.isalnum())
    for match in RE_SECU_CANDIDAT.finditer(text):
        digits = _digits(match[0])
        if len(digits) in (13, 15):
            return "nir:" + digits[:13]

    birth = next((parsed[0] for span in spans if span.label == "DATE_NAISSANCE"
                  and (parsed := parse_date(text[span.start:span.end]))), None)
    if birth is None:
        return None
    for span in spans:
        if span.label != "NOM":
            continue
        before = text[max(0, span.start - 48):span.start]
        raw = text[span.start:span.end]
        if RE_PATIENT_SURNAME.search(before):
            surname = raw
            break
        if RE_PATIENT_NAME.search(before):
            words = RE_NAME_CIVILITY_PREFIX.sub("", raw).split()
            caps = [word for word in words if word.isupper()]
            if len(words) == 1 or (caps and len(caps) < len(words)):
                surname = " ".join(caps or words)
                break
    else:
        return None
    normalized = unicodedata.normalize("NFKC", surname.casefold())
    surname_key = "".join(char for char in normalized if char.isalnum())
    return f"birth:{birth.isoformat()}:{surname_key}" if surname_key else None


def find_phi(text: str) -> list[PhiSpan]:
    """Localiser toutes les entités identifiantes détectables par règles."""
    spans = _find_labelled_phi(text)
    if "|" in text:
        spans.extend(_find_table_phi(text))

    for regex, label in (
        (RE_MAIL, "MAIL"),
        (RE_IBAN, "IBAN"),
        (RE_FULL_DATE, "DATE"),
        (RE_PROSE_DATE, "DATE"),
        (RE_MONTH_DATE, "DATE"),
    ):
        for match in regex.finditer(text):
            _add(spans, match.start(), match.end(), label)

    for match in RE_PARTIAL_NUMERIC_DATE.finditer(text):
        before = text[max(0, match.start() - 48):match.start()]
        if RE_SCORE_CONTEXT.search(before) or RE_DATE_UNIT.match(text, match.end()):
            continue
        if match["month"] == "10" and match["sep"] == "/" and not RE_PARTIAL_DATE_CUE.search(before):
            continue
        _add(spans, *match.span(), "DATE")

    for regex in (RE_TEL, RE_TEL_ETRANGER):
        for match in regex.finditer(text):
            _add(spans, match.start(), match.end(), "TEL")
            extension = RE_TEL_EXTENSION.match(text, match.end())
            if extension:
                value = extension[1] or extension[2]
                digits = _digits(value)
                end = extension.end(1 if extension[1] else 2)
                _add(spans, end - len(digits), end, "TEL")

    for match in RE_URL.finditer(text):
        end = match.start() + len(match[0].rstrip(".,;:!?)]}"))
        _add(spans, match.start(), end, "URL", max_len=124)

    for match in RE_PLAQUE.finditer(text):
        before = text[max(0, match.start() - VEHICLE_CONTEXT):match.start()].rsplit("\n", 1)[-1]
        after = text[match.end():match.end() + VEHICLE_CONTEXT].split("\n", 1)[0]
        if RE_VEHICULE.search(before) or RE_VEHICULE.search(after):
            _add(spans, match.start(), match.end(), "PLAQUE")

    # NIR : valider par comptage de chiffres (13 sans clé, 15 avec).
    for match in RE_SECU_CANDIDAT.finditer(text):
        raw = match.group(0).rstrip(" \t.-")
        if len(_digits(raw)) in (13, 15):
            _add(spans, match.start(), match.start() + len(raw), "SECU")

    # Seuls les âges élevés sont masqués : « 45 ans » n'identifie personne, « 97 ans »
    # singularise. Le pipeline peut aussi les généraliser (voir `generalisation`).
    for match in RE_AGE.finditer(text):
        try:
            if int(match.group(1)) > AGE_THRESHOLD:
                _add(spans, match.start(1), match.end(1), "AGE", max_len=4)
        except ValueError:  # pragma: no cover
            continue

    for match in RE_ZIP_VILLE.finditer(text):
        if (RE_REFERENCE_UNIT.match(text, match.start(1))
                or RE_REFERENCE_MEASUREMENT.match(text, match.end(1))):
            continue
        _add(spans, match.start(1), match.end(1), "ZIP", max_len=6)
        if match.group(2):
            # Le nom de commune peut être suivi d'un libellé administratif quand le
            # convertisseur a fusionné les lignes (« 75002 Paris Date: 15/03/2024 »).
            trimmed = _trim_tokens(
                text, match.start(2), match.end(2), NOT_A_HEADER_NAME | NOT_A_NAME
            )
            if trimmed:
                _add(spans, *trimmed, "VILLE", max_len=40)

    for match in RE_ADRESSE.finditer(text):
        _add(spans, match.start(), match.start() + len(match[0].rstrip()), "ADRESSE")

    for regex in (RE_ETAB_LONG, RE_ETAB_ABBR):
        for match in regex.finditer(text):
            if RE_EXAMEN.search(text[max(0, match.start() - 24):match.start()]):
                continue
            head = RE_ETAB_HEAD.match(match[0])
            if head is None:
                continue
            tail = match[0][head.end():]
            clinical = RE_ETAB_CLINICAL.search(tail)
            if clinical:
                tail = tail[:clinical.start()]
            tail = tail.rstrip()
            if tail and _clean(tail.split()[-1]) not in {"de", "du", "des", "le", "la", "les"}:
                _add(spans, match.start(), match.start() + head.end() + len(tail), "HOPITAL")

    for match in RE_NOM_MAJUSCULES.finditer(text):
        surname, given = match.group(1), match.group(2)
        tokens = re.split(r"[ \t\-']+", f"{surname} {given}")
        if any(_clean(tok) in NOT_A_HEADER_NAME for tok in tokens if tok):
            continue
        # Le prénom doit contenir de vraies minuscules : sans cette garde,
        # « COMPTE RENDU D'HOSPITALISATION » passait pour « COMPTE RENDU D' ».
        if len(re.findall(r"[a-zà-ÿ]", given)) < 2:
            continue
        _add(spans, match.start(1), match.end(2), "NOM", max_len=60)

    return spans
