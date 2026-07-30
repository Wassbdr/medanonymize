"""
Signalement des passages probablement mal reconnus.

Une erreur d'OCR silencieuse est le pire cas : `4130 µg/l` lu `X130 ug/e` reste
plausible à l'œil dans un pavé de texte, et personne ne le vérifie. Ce module ne
corrige rien — il **désigne** les endroits douteux pour que le relecteur sache où
regarder.

Le parti pris est l'inverse de celui de la détection PHI : ici un faux positif ne
coûte qu'une vérification inutile, alors qu'un faux négatif laisse passer une donnée
biologique fausse. On signale donc largement.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

#: Unités de biologie et de posologie considérées comme bien formées.
UNITES_CONNUES = {
    "g/l", "mg/l", "µg/l", "ng/l", "kg", "g", "mg", "µg", "ng",
    "mmol/l", "µmol/l", "mol/l", "ui/l", "ui", "g/dl", "mg/dl",
    "g/24h", "mg/24h", "ml", "l", "mm", "cm", "m", "mm3", "mmhg",
    "g/j", "mg/j", "mg/kg/j", "mg/kg/jour", "mg/jour", "g/jour",
    "%", "ans", "mois", "jours", "semaines", "bpm", "ds", "µl",
    "ui/ml", "mg/ml", "g/ml", "µg/ml", "ng/ml", "pg/ml", "mui/l",
}

#: Un nombre suivi d'un groupe qui ressemble à une unité.
RE_VALEUR_UNITE = re.compile(
    r"(?<![\w/])(\d+(?:[.,]\d+)?)\s*([A-Za-zµ%][\w/µ°]{0,11})", re.UNICODE
)

#: Lettre AU MILIEU de chiffres (« 1O5 »), ou lettre confusable collee devant un
#: nombre d'au moins trois chiffres (« X130 »). Les nomenclatures du type « B19 »
#: ou « T4 » sont legitimes et ne doivent pas etre signalees.
RE_NOMBRE_POLLUE = re.compile(r"\b\d+[A-Za-z]\d+\b|\b[lIOSXZQ]\d{3,}\b")

#: Suite de chiffres trop longue pour une valeur usuelle. Les dates francaises
#: abregees (« 13.8.02 », « 26.7.02 ») sont legitimes et exclues explicitement.
RE_DATE_ABREGEE = re.compile(r"^\d{1,2}[./]\d{1,2}[./]\d{2,4}$")
RE_NOMBRE_ABERRANT = re.compile(r"(?<![\w.,/-])\d[\d.,]{6,}(?![\w])")

RE_VOYELLE = re.compile(r"[aeiouyàâäéèêëîïôöùûü]", re.IGNORECASE)

_ATTAQUES_VALIDES = (
    "bl br ch cl cr dr fl fr gl gn gr kh kl kr ph pl pn pr ps pt sc sf sk sl sm sn "
    "sp sq st sv th tr ts tz vl vr wh wr xh"
).split()
RE_ATTAQUE_IMPOSSIBLE = re.compile(
    r"^(?!(?:" + "|".join(_ATTAQUES_VALIDES) + r"))[b-df-hj-np-tv-xz]{2}", re.IGNORECASE
)

#: Sigles et acronymes médicaux qui violent la phonotactique sans être des erreurs.
SIGLES_MEDICAUX = {
    "asat", "alat", "ggt", "tp", "tca", "crp", "vs", "nfs", "hb", "gb", "pq",
    "ldh", "cpk", "tsh", "ecbu", "irm", "tdm", "ecg", "eeg", "vih", "vhb", "vhc",
    "ebv", "cmv", "igg", "igm", "iga", "bt", "bc", "ta", "fc", "spo2", "bmi",
    "ds", "ui", "mgkg", "dpenicillamine", "ph", "pth", "psa", "hba1c",
    # Emprunts courants en francais medical, dont la phonotactique n'est pas francaise.
    "shunt", "stent", "flush", "scanner", "pacemaker", "screening", "shock",
    "sludge", "spot", "stripping", "clamp", "drain", "shaver", "score",
}


@dataclass(frozen=True)
class Suspicion:
    """Un passage dont la reconnaissance est douteuse."""

    start: int
    end: int
    texte: str
    genre: str
    raison: str


#: Elisions et prefixes d'une lettre : «  l'hopital » ne doit pas etre analyse comme
#: « lhopital », dont l'attaque « lh » serait jugee impossible.
RE_ELISION = re.compile(r"^(?:[ldnsjmtcqu]{1,2}['’])+", re.IGNORECASE)


def _mot_implausible(mot: str) -> bool:
    """Un mot est douteux si AUCUN de ses composants n'est plausible."""
    nettoye = mot.strip(".,;:()[]«»\"'")
    nettoye = RE_ELISION.sub("", nettoye)
    # Les composes (« D-Penicillamine », « Kayser-Fleischer ») s'analysent par partie.
    parties = [p for p in re.split(r"[-–—'’]", nettoye) if len(p) >= 3]
    if not parties:
        return False

    def partie_douteuse(partie: str) -> bool:
        if not partie.isalpha() or partie.lower() in SIGLES_MEDICAUX:
            return False
        # Un sigle entièrement en capitales est légitime (ASAT, TROLOVOL, EBV).
        if partie.isupper():
            return False
        if not RE_VOYELLE.search(partie):
            return True
        return bool(RE_ATTAQUE_IMPOSSIBLE.match(partie))

    return all(partie_douteuse(p) for p in parties)


def detecter_suspicions(texte: str) -> list[Suspicion]:
    """
    Repérer les passages probablement mal reconnus.

    Ne modifie rien : la correction automatique d'une valeur biologique reviendrait à
    inventer une donnée, ce qui est plus grave que de la signaler.
    """
    trouvees: list[Suspicion] = []

    for match in RE_VALEUR_UNITE.finditer(texte):
        unite = match.group(2).lower().rstrip(".,;:)")
        if not unite or unite in UNITES_CONNUES:
            continue
        # Un mot ordinaire suivant un nombre n'est pas une unite (« 21 aout »,
        # « 2002 pour »). Seules les formes en fraction, ou tres courtes et non
        # alphabetiques, sont considerees comme des unites candidates.
        if "/" not in unite and not re.fullmatch(r"[µ%°]\w{0,3}|\w{0,2}[%°]", unite):
            continue
        if True:
            trouvees.append(
                Suspicion(
                    match.start(2), match.end(2), match.group(2), "unite",
                    f"unité « {match.group(2)} » non reconnue après « {match.group(1)} »",
                )
            )

    for regex, genre, raison in (
        (RE_NOMBRE_POLLUE, "nombre", "lettre collée à un nombre"),
        (RE_NOMBRE_ABERRANT, "nombre", "suite de chiffres anormalement longue"),
    ):
        for match in regex.finditer(texte):
            if RE_DATE_ABREGEE.match(match.group(0).strip(".,;:")):
                continue
            trouvees.append(
                Suspicion(match.start(), match.end(), match.group(0), genre, raison)
            )

    for match in re.finditer(r"\S+", texte):
        if _mot_implausible(match.group(0)):
            trouvees.append(
                Suspicion(
                    match.start(), match.end(), match.group(0), "mot",
                    "graphie improbable en français",
                )
            )

    # Dédoublonnage par position, en gardant la première raison trouvée.
    vues: dict[tuple[int, int], Suspicion] = {}
    for suspicion in trouvees:
        vues.setdefault((suspicion.start, suspicion.end), suspicion)
    return sorted(vues.values(), key=lambda s: s.start)
