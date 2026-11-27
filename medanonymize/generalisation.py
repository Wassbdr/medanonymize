"""
Généralisation : remplacer une valeur identifiante par une valeur moins précise mais
toujours exploitable, plutôt que par une balise opaque.

La suppression pure détruit de l'information et biaise toute analyse en aval. La
généralisation casse le pouvoir ré-identifiant tout en conservant ce qui sert :

* code postal 5 chiffres -> département 2 chiffres (l'analyse régionale survit) ;
* date de naissance complète -> année, ou mois/année ;
* âge > 89 ans -> « 90+ » (les grands âges sont rares donc singularisants) ;
* nom d'établissement -> type d'établissement (le niveau de recours survit).

Le triplet *date de naissance complète + sexe + code postal* est le vecteur de
ré-identification documenté le plus efficace ; généraliser deux de ses trois membres
suffit à le casser sans rien perdre de cliniquement utile.
"""

from __future__ import annotations

import re
from typing import Literal

from medanonymize.dates import parse_date

GeneralisationMode = Literal["tag", "generalise"]

#: Au-delà de ce seuil, l'âge est regroupé dans une classe ouverte.
AGE_CEILING = 89

_TYPES_ETABLISSEMENT = (
    (r"\bCHU|Centre[ \t]+Hospitalier[ \t]+Universitaire", "<CHU>"),
    (r"\bCHR U?|Centre[ \t]+Hospitalier[ \t]+R[ée]gional", "<CHR>"),
    (r"Polyclinique|Clinique", "<CLINIQUE>"),
    (r"EHPAD", "<EHPAD>"),
    (r"Institut", "<INSTITUT>"),
    (r"Maison[ \t]+de[ \t]+[Ss]ant[ée]|Centre[ \t]+de[ \t]+[Ss]oins", "<CENTRE_DE_SOINS>"),
    (r"H[ôo]pital|Centre[ \t]+Hospitalier|\bCH\b|Groupe(?:ment)?[ \t]+Hospitalier", "<HOPITAL>"),
)


def generalise_zip(raw: str) -> str:
    """
    Code postal -> département.

    « 75002 » devient « 75*** » : la maille départementale reste exploitable pour une
    analyse géographique, mais ne singularise plus une commune ou un quartier.
    """
    digits = re.sub(r"\D", "", raw)
    if len(digits) < 2:
        return "<CODE_POSTAL>"
    # Corse et outre-mer se codent sur trois chiffres.
    width = 3 if digits.startswith(("20", "97", "98")) else 2
    return f"{digits[:width]}{'*' * (5 - width)}"


def generalise_age(raw: str) -> str:
    """Âge -> classe ouverte au-delà du plafond."""
    if raw.casefold().rstrip("s") in {"nonagénaire", "nonagenaire", "centenaire"}:
        return f"{AGE_CEILING + 1}+"
    try:
        value = int(re.sub(r"\D", "", raw))
    except ValueError:
        return "<AGE>"
    if value >= 1000:
        return "<AGE>"
    return f"{AGE_CEILING + 1}+" if value > AGE_CEILING else str(value)


def generalise_date(raw: str, *, precision: str = "year") -> str:
    """
    Date -> année, ou mois/année.

    Retourne `None`-équivalent (`<DATE>`) si la date est incomplète : on ne devine
    pas une année absente.
    """
    parsed = parse_date(raw)
    if not parsed:
        return "<DATE>"
    value, _ = parsed
    if precision == "month":
        return f"{value.month:02d}/{value.year}"
    return str(value.year)


def generalise_hopital(raw: str) -> str:
    """
    Nom d'établissement -> type d'établissement.

    « CHU des Saules Bleus » devient « <CHU> » : le niveau de recours, qui explique souvent
    la gravité du cas, est conservé alors que l'établissement n'est plus identifiable.
    """
    for pattern, label in _TYPES_ETABLISSEMENT:
        if re.search(pattern, raw, re.IGNORECASE):
            return label
    return "<HOPITAL>"


#: Généralisations disponibles, par label d'entité.
GENERALISERS = {
    "ZIP": generalise_zip,
    "AGE": generalise_age,
    "HOPITAL": generalise_hopital,
}


def generalise(label: str, raw: str, *, birth_precision: str = "year") -> str | None:
    """
    Retourner la forme généralisée d'une entité, ou `None` si aucune ne s'applique.

    `None` signifie « masquer normalement » : pour un nom ou un NIR, il n'existe pas
    de version moins précise qui garde du sens.
    """
    if label == "DATE_NAISSANCE":
        return generalise_date(raw, precision=birth_precision)
    handler = GENERALISERS.get(label)
    return handler(raw) if handler else None
