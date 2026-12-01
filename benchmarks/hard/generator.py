"""Fictitious adversarial French clinical letters and exact-offset gold."""

from __future__ import annotations

import hashlib
import json
import random
import re
from dataclasses import dataclass
from datetime import date

SURNAMES = {
    "name_common_word": (
        "Martin", "Rose", "Petit", "Léger", "Blanc", "Roux", "Boucher", "Marchand",
        "Boulanger", "Pierre", "Olivier", "Lejeune", "Court", "Grand", "Fleury", "Marin",
        "Chevalier", "Sage", "Doux", "Long",
    ),
    "name_disease": (
        "Parkinson", "Alzheimer", "Crohn", "Basedow", "Hodgkin", "Charcot", "Paget",
        "Raynaud", "Horton", "Ménière",
    ),
    "name_compound": (
        "de La Tour d'Auvergne", "Le Gall-Dubois", "Ben Ahmed", "El Khoury", "N'Diaye",
        "O'Connor", "van der Berg", "Ait-Ouali", "Dos Santos", "D'Angelo", "Le Guen",
        "L'Hostis", "Garcia y Lopez", "du Plessis-Bellière", "Nguyen Van Minh",
    ),
    "name_rare": (
        "Kerhervé", "Wojciechowski", "Oyelaran", "Tchakounté", "Zhang", "Özdemir",
        "Rakotomalala", "Abgrall", "Schmitt-Weber", "Yildirim",
    ),
}
FIRST_NAMES = (
    "Jean-Baptiste", "Marie-Hélène", "Rose", "Olivier", "Pierre", "Marin", "Aimé",
    "Prudence", "Désiré", "Fleur", "Ange", "Côme", "Maël", "Thaïs", "Inès", "Gwenaël",
    "Aleksandra", "Zeynep", "Antoine", "Lou", "Octave", "Émile", "Camille", "\u0043laude",
    "Éléonore", "Yann", "Adrien", "Clémence", "Salomé", "Nina",
)
CITIES = (
    ("Montluçon", "03100"), ("Quimper", "29000"), ("Saint-Jean-de-Luz", "64500"),
    ("Villeneuve-d'Ascq", "59650"), ("Bagnères-de-Bigorre", "65200"),
    ("Le Kremlin-Bicêtre", "94270"), ("Fort-de-France", "97200"), ("Douarnenez", "29100"),
    ("Aurillac", "15000"), ("Brest", "29200"), ("Pau", "64000"), ("Épinal", "88000"),
)
WORD_CITIES = ("Tours", "Nice", "Sens", "Vienne", "Troyes", "Lourdes", "Gap", "Orange", "Dole", "Die")
STREETS = (
    "rue du Port", "route des Grèves", "avenue du Moulin", "rue des Glycines",
    "allée des Fauvettes", "boulevard de la Lune", "chemin des Genêts", "impasse des Ormes",
)
HOSPITALS = (
    "Clinique des Embruns", "EHPAD Les Trois Lucioles", "CH de {city} Rive-Ouest",
    "HIA des Caps d'Argent", "hôpital de la Dune Mauve", "clinique mutualiste du Grand Sureau",
    "SSR des Roches Claires", "Centre médical de l'Orée Indigo", "Polyclinique des Sept Saules",
    "Maison de santé du Pin Bleu", "Institut des Marais Verts", "CHU des Deux Cèdres",
)
CARE_SITES = ("Cavale des Brumes", "consultation mémoire de la Lande Claire", "clinique du Lys Bleu")
EPONYMS = (
    "maladie de Parkinson", "score de Glasgow à 15", "signe de Babinski", "Lasègue à 40°",
    "Gleason 7 (3+4)", "anse en Y de Roux", "valve Saint-Jude", "signe de Hoffmann",
    "syndrome de Raynaud", "maladie de Crohn", "maladie de Basedow", "lymphome de Hodgkin",
    "signe de Tinel", "test de Romberg", "manœuvre de Valsalva", "score de Wells à 2",
    "score de Child-Pugh", "syndrome de Ménière", "maladie de Paget", "physe de Salter-Harris",
    "maladie d'Alzheimer", "maladie de Horton", "test de Schober", "échelle de Borg",
    "maladie de Charcot", "score de Mallampati II", "stade de Hoehn et Yahr", "score d'Apgar à 9",
)
BARE_EPONYMS = (
    "Babinski", "Lasègue", "Gleason", "Hoffmann", "Tinel", "Romberg", "Valsalva",
    "Schober", "Mallampati", "Apgar",
)
DRUGS = (
    "Inexium 20 mg", "Augmentin 1 g", "Levothyrox 50 µg", "Bisoce 2,5 mg", "Doliprane 1 g",
    "Modopar 125 mg", "Kardégic 75 mg", "Tahor 10 mg", "Metformine 500 mg", "Tareg 80 mg",
    "Lasilix 40 mg", "Imovane 7,5 mg", "Seresta 10 mg", "Xarelto 15 mg",
)
COLLISIONS = {
    "Rose": "Rose cutané discret", "Petit": "Petit épanchement pleural droit",
    "Léger": "Léger souffle systolique", "Blanc": "Blanc de l'œil sans ictère",
    "Roux": "Roux est le montage retenu", "Court": "Court épisode vertigineux",
    "Grand": "Grand axe mesuré à 12 mm", "Long": "Long discours cohérent",
    "Parkinson": "Parkinson stable sous Modopar", "Alzheimer": "Alzheimer au stade initial",
    "Crohn": "Crohn actuellement en rémission", "Raynaud": "Raynaud des deux mains",
    "Hodgkin": "Hodgkin en rémission complète", "Ménière": "Ménière sans crise récente",
}
MONTHS = (
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
    "septembre", "octobre", "novembre", "décembre",
)
MONTH_SHORT = (
    "janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août",
    "sept.", "oct.", "nov.", "déc.",
)
WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


@dataclass
class Report:
    doc_id: str
    text: str
    entities: list[dict]
    keep: list[dict]
    blocks: list[dict]
    meta: dict
    person_at: dict[int, str]

    def gold_sha256(self) -> str:
        gold = {"text": self.text, "entities": self.entities, "keep": self.keep}
        data = json.dumps(gold, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(data.encode("utf-8")).hexdigest()


class Builder:
    def __init__(self) -> None:
        self.parts: list[str] = []
        self.size = 0
        self.entities: list[dict] = []
        self.keep: list[dict] = []
        self.blocks: list[dict] = []
        self.person_at: dict[int, str] = {}

    def block(self, kind: str) -> None:
        if self.blocks:
            self.blocks[-1]["end"] = self.size
        self.blocks.append({"kind": kind, "start": self.size, "end": self.size})

    def t(self, value: str) -> Builder:
        self.parts.append(value)
        self.size += len(value)
        return self

    def e(self, label: str, value: str, cat: str, *, person: Person | None = None) -> Builder:
        if person is not None:
            self.person_at[self.size] = person.inverted
        self.entities.append({
            "label": label, "cat": cat, "zone": self.blocks[-1]["kind"],
            "start": self.size, "end": self.size + len(value), "text": value,
        })
        return self.t(value)

    def k(self, value: str, cat: str) -> Builder:
        self.keep.append({"cat": cat, "start": self.size, "end": self.size + len(value), "text": value})
        return self.t(value)

    def report(self, doc_id: str, meta: dict) -> Report:
        if self.blocks:
            self.blocks[-1]["end"] = self.size
        return Report(doc_id, "".join(self.parts), self.entities, self.keep, self.blocks, meta, self.person_at)


@dataclass(frozen=True)
class Person:
    first: str
    last: str
    cat: str

    @property
    def full(self) -> str:
        return f"{self.first} {self.last}"

    @property
    def inverted(self) -> str:
        return f"{self.last.upper()} {self.first}"

    @property
    def short(self) -> str:
        return f"{self.first[0]}. {self.last}"

    @property
    def initials(self) -> str:
        return f"{self.first[0]}.{self.last[0]}."

    @property
    def mail(self) -> str:
        last = re.sub(r"[^\w-]", "", self.last)
        return f"{self.first}.{last}".lower()


def _digits(rng: random.Random, n: int) -> str:
    return "".join(rng.choices("0123456789", k=n))


def _nir(rng: random.Random, birth: date, sex: str) -> str:
    core = f"{1 if sex == 'M' else 2} {birth:%y %m} {rng.randrange(1, 96):02d}"
    core += f" {_digits(rng, 3)} {_digits(rng, 3)}"
    return f"{core} {97 - int(core.replace(' ', '')) % 97:02d}"


def _phone(rng: random.Random, style: int) -> str:
    digits = "0" + rng.choice("123456789") + _digits(rng, 8)
    pairs = [digits[p:p + 2] for p in range(0, 10, 2)]
    return (
        " ".join(pairs), ".".join(pairs), "-".join(pairs), digits,
        "+33 " + digits[1] + " " + " ".join(pairs[1:]),
        "+33 (0)" + digits[1] + " " + " ".join(pairs[1:]),
    )[style]


def generate(n: int = 24, seed: int = 7001) -> list[Report]:
    """Build a reproducible split without reading any document or gazetteer."""
    if n < 0:
        raise ValueError("report count must be non-negative")
    rng = random.Random(seed)
    reports = []
    for i in range(n):
        reports.append(_letter(rng, i))
    return reports


def _letter(rng: random.Random, i: int) -> Report:
    slot = i % 24
    cats = tuple(SURNAMES)
    firsts = iter(rng.sample(FIRST_NAMES, 7))
    used: set[str] = set()

    def person(cat: str) -> Person:
        last = rng.choice([name for name in SURNAMES[cat] if name not in used])
        used.add(last)
        return Person(next(firsts), last, cat)

    patient = person(cats[i % 4])
    gp, author, head, nurse, relative, physio = (
        person(cats[(i + j + 1) % 4]) for j in range(6)
    )
    city, zip_code = rng.choice(CITIES)
    origin, copy_city = rng.sample([c for c, _ in CITIES if c != city], 2)
    word_city = rng.choice(WORD_CITIES)
    current = date(2025, rng.randint(1, 12), rng.randint(3, 27))
    old = slot % 2 == 0
    birth = date(rng.randint(1924, 1934) if old else rng.randint(1940, 2001),
                 rng.randint(1, 12), rng.randint(1, 28))
    sex = rng.choice(("M", "F"))
    civility = "M" if sex == "M" else "MME"
    age = current.year - birth.year - ((current.month, current.day) < (birth.month, birth.day))
    month = MONTHS[current.month - 1]
    birth_display = f"{birth:%d/%m/%Y}"
    ipp = _digits(rng, 10)
    header_phone = _phone(rng, 1)
    eponyms = rng.sample(EPONYMS, 4)
    drugs = rng.sample(DRUGS, 3)
    body_street, head_street = rng.sample(STREETS, 2)
    city_site = HOSPITALS[slot % len(HOSPITALS)].format(city=city)
    b = Builder()

    b.block("letterhead")
    b.e("HOPITAL", f"CENTRE HOSPITALIER DE {city.upper()} - LES AULNES BLEUS", "hospital").t("\n")
    b.t("Pôle médecine - Service de neurologie\nChef de service : Pr ")
    b.e("NOM", head.full, head.cat, person=head).t("\nPraticiens : Dr ")
    b.e("NOM", gp.short, "name_cue", person=gp).t(" - ")
    b.e("NOM", nurse.inverted, "name_nocue", person=nurse).t(" (cadre de santé)\n")
    b.t("Secrétariat : ").e("TEL", header_phone, "tel").t(" (poste ")
    b.e("TEL", _digits(rng, 4), "tel_short").t(")\nFINESS : ")
    b.e("FINESS", "29" + _digits(rng, 7), "id_rare").t("\n")
    b.e("ADRESSE", f"{rng.randint(2, 95)} {head_street}", "addr_full").t("\n")
    b.e("CODE_POSTAL", zip_code, "zip").t(" ").e("VILLE", city, "city_cue").t(" Cedex\n")
    b.e("MAIL", "neurologie@aulnes-bleus.example", "mail").t("\n")

    b.block("table")
    form = slot % 3
    if slot == 23:
        form = 0
    if form == 0:
        b.t("PATIENT | ").e("NOM", f"{civility} {patient.inverted.upper()}", "name_upper", person=patient)
    elif form == 1:
        b.t("patient | ").e("NOM", patient.inverted.lower(), "name_lower", person=patient)
    else:
        b.t("Nom | ").e("NOM", patient.last.upper(), patient.cat, person=patient)
        b.t(" | Prénom | ").e("PRENOM", patient.first, "name_cue", person=patient)
    b.t("\nNé(e) le | ").e("DATE", birth_display, "date_birth").t(f" | Sexe | {sex}\n")
    b.t("IPP | ").e("IPP", ipp, "id_std").t(" | Séjour | ").e("NDA", _digits(rng, 9), "id_std")
    b.t("\nINS | ").e("SECU", _nir(rng, birth, sex), "id_std")
    b.t(" | Chambre | ").e("CHAMBRE", str(rng.randint(100, 699)), "id_rare").t("\n")

    b.block("body")
    b.e("VILLE", city, "city_cue" if slot % 2 else "city_nocue").t(", le ")
    b.e("DATE", f"{current.day} {month} {current.year}", "date_prose").t("\nCher ")
    b.e("PRENOM", patient.first, "name_nocue", person=patient).t(",\n")
    if slot % 6 == 0:
        b.t("NOUS AVONS REVU ").e("NOM", f"{civility} {patient.inverted.upper()}", "name_upper", person=patient)
    elif slot % 4 == 1:
        b.t("j'ai revu ").e("NOM", f"{civility.lower()} {patient.last.lower()}", "name_lower", person=patient)
    else:
        b.e("NOM", patient.full, "name_nocue", person=patient).t(" est revenu me voir")
    prior = current.replace(day=current.day - 1)
    b.t(" le ").e("DATE", f"{WEEKDAYS[prior.weekday()]} {prior.day} {month}", "date_prose").t(". ")
    if old:
        old_age = (f"{age} a.", f"patiente de {age} ans", f"{birth.year}")[slot // 2 % 3]
        b.t(("Âge : ", "", "Année de naissance : ")[slot // 2 % 3])
        b.e("AGE" if slot // 2 % 3 != 2 else "DATE", old_age, "age89")
    else:
        b.k(f"{age} ans", "age_normal")
    b.t(". Diagnostic : ").k(eponyms[0], "eponym").t(".\nHospitalisation en ")
    timing = f"{rng.choice(MONTHS)} {rng.randint(2022, 2024)}"
    b.e("DATE", f"début {timing}" if slot % 3 == 0 else timing, "date_prose")
    b.t(" (").e("HOPITAL", city_site, "hospital").t("), puis du ")
    b.e("DATE", f"{current.replace(day=current.day - 2):%d.%m.%y}", "date_full")
    b.t(" au ").e("DATE", f"{current:%Y-%m-%d}", "date_full").t(", sortie à ")
    b.k("J+5", "relative_date").t(".\nChute dans la nuit du ")
    b.e("DATE", f"{prior.day} au {current.day} {month}", "date_prose").t(", revu le ")
    b.e("DATE", f"{current:%d/%m}", "date_prose").t(" à ").k("H+48", "relative_date").t(".\n\n")

    _social(b, rng, slot, relative, nurse, physio, body_street, origin, word_city)
    b.block("body")
    b.t("\nTraitement : ").k(drugs[0], "drug").t(" et ").k(drugs[1], "drug").t(".\n")
    b.k(f"Patiente sous {drugs[2]}", "rule_trap").t(". ").k("ALD exonérante", "rule_trap").t(".\n")
    b.k("Repos au lit strict", "rule_trap").t(", ").k("lit du malade", "rule_trap").t(".\n")
    work = ("Travaille comme avant sans dyspnée d'effort",
            "Travaille à mi-temps depuis son infarctus du myocarde")[slot % 2]
    b.k(work, "rule_trap").t(".\n").k("EXAMEN CLINIQUE NORMAL", "rule_trap").t("\n")
    b.k("TA 12/8", "score_fraction").t(" ; ").k("EVA 3/10", "score_fraction")
    b.t(" ; ").k("MMS 26/30", "score_fraction").t(".\n")
    b.k(eponyms[1], "eponym").t(" ; ").k(eponyms[2], "eponym").t(".\n")
    if patient.last in COLLISIONS:
        b.k(COLLISIONS[patient.last], "word_collision")
    else:
        b.k(BARE_EPONYMS[slot % len(BARE_EPONYMS)], "eponym_bare")
    b.t(". ").e("NOM", patient.last, patient.cat, person=patient).t(" se plaint peu. Vu avec Mme ")
    b.e("NOM", relative.last[0] + ".", "name_initials", person=relative).t(" et le Dr ")
    b.e("NOM", author.initials, "name_initials", person=author).t("\n")

    b.block("table")
    b.t("Biologie | ").e("DATE", f"{prior:%d/%m/%Y}", "date_full").t(" | ")
    b.e("DATE", f"{current:%d/%m/%Y}", "date_full").t("\n")
    b.t("Hémoglobine g/dl | 12,6 | 12,8\nCréatinine µmol/L | 75 | 79\n")
    b.k("VS 102 MM", "rule_trap").t(" | CRP mg/L | 8\nPrélèvement n° | ")
    b.e("NDA", f"{current:%y}H{_digits(rng, 5)}", "id_rare").t(" | validé par | ")
    b.e("NOM", f"{head.last.upper()} {head.first[0]}.", "name_nocue", person=head).t("\n")

    b.block("body")
    b.t("Conclusion : ").k(eponyms[3], "eponym").t(".\nContrôle prévu le ")
    b.e("DATE", f"{current.day} {MONTH_SHORT[current.month - 1]}", "date_prose").t(" à ")
    b.e("HOPITAL", CARE_SITES[slot % len(CARE_SITES)], "hospital_nocue").t(".\n")
    b.t("Pacemaker n° de série ").e("ID_PRO", "PJ" + _digits(rng, 8), "id_rare").t("\n")
    b.t("Ordonnance sécurisée n° ").e("NDA", _digits(rng, 9), "id_rare").t("\n")
    b.t("Ligne directe : ").e("TEL", _phone(rng, slot % 6), "tel").t(" ; ")
    b.e("MAIL", author.mail + "@aulnes-bleus.mssante.example", "mail").t("\n")
    b.e("URL", "www.aulnes-bleus.example/rdv", "url").t("\n")

    b.block("signature")
    b.t("Bien amicalement,\n").e("NOM", author.full, "name_nocue", person=author)
    b.t("\nPraticien hospitalier - RPPS ")
    b.e("ID_PRO", "1000" + _digits(rng, 7), "id_rare").t(" - ADELI ")
    b.e("ID_PRO", f"29 1 {_digits(rng, 5)} {_digits(rng, 1)}", "id_rare").t("\nDicté par ")
    b.e("NOM", author.short, "name_initials", person=author).t(", interne - Réf : ")
    b.e("NOM", author.initials.replace(".", "") + "/" + nurse.initials.replace(".", "").lower(),
        "name_initials").t("\nCopie : Dr ").e("NOM", gp.last, gp.cat, person=gp)
    b.t(", Maison de santé du Pin Bleu, ").e("VILLE", copy_city, "city_nocue").t("\nSigné le ")
    b.e("DATE", f"{current:%d/%m/%Y}", "date_full").t("\n")

    b.block("handnote")
    b.t("Rappeler ").e("PRENOM", patient.first, "name_nocue", person=patient).t(" au ")
    b.e("TEL", _phone(rng, 0), "tel").t(" - RDV ")
    b.e("DATE", f"{current.day}/{current.month}", "date_prose").t(" avec Dr ")
    b.e("NOM", author.last, author.cat, person=author).t("\n")
    return b.report(f"hard-{i + 1:03d}", {
        "patient": patient.inverted, "birth_date": birth_display, "ipp": ipp,
        "city": city, "phone": header_phone,
    })


def _social(b: Builder, rng: random.Random, slot: int, relative: Person,
            nurse: Person, physio: Person, street: str, origin: str, word_city: str) -> None:
    b.t("Domicile : ")
    if slot < 5:
        b.e("ADRESSE", f"{rng.randint(2, 95)} bis {street}", "addr_full").t(", ")
        b.e("CODE_POSTAL", rng.choice(CITIES)[1], "zip").t(", ")
        b.e("ADRESSE", "bâtiment C", "addr_partial")
    elif slot % 3 == 0:
        b.e("ADRESSE", street, "addr_partial").t(", ")
        b.e("ADRESSE", "résidence Les Glycines", "addr_partial")
    elif slot % 3 == 1:
        b.e("ADRESSE", "résidence Les Glycines", "addr_partial").t(", ")
        b.e("ADRESSE", f"bâtiment C, appartement {rng.randint(1, 29)} ({origin})", "addr_partial")
    else:
        b.e("ADRESSE", "lieu-dit du Val Brumeux", "addr_partial").t(", commune de ")
        b.e("ADRESSE", origin, "addr_partial")
    b.t(". Originaire de ").e("VILLE", origin, "city_nocue").t(". Son fils vit à ")
    b.e("VILLE", word_city, "city_word").t(".\n")
    if slot < 7:
        b.t("Aidant principal : ").e("NOM", relative.inverted, "name_nocue", person=relative).t(" (")
        b.e("MAIL", relative.mail + "[at]mail.example", "mail_obfuscated").t(")")
    elif slot % 2:
        b.t("Personne de confiance : sa fille ").e("NOM", relative.full, "name_nocue", person=relative).t(", ")
        b.e("TEL", _phone(rng, 0), "tel")
    else:
        b.e("PRENOM", relative.first, "name_nocue", person=relative).t(" (sa fille) : ")
        b.e("TEL", _phone(rng, 0), "tel")
    profession = (
        f"boulanger à {origin}", "institutrice à l'école des Alouettes", "marin-pêcheur",
        "maire de sa commune",
    )[slot % 4]
    b.t(".\nAncienne ").e("PROFESSION", profession, "profession").t(". Véhicule immatriculé ")
    plate = (f"{_digits(rng, 4)} AB 29" if slot % 4 == 0 else f"AB-{_digits(rng, 3)}-CD")
    b.e("PLAQUE", plate, "id_rare").t(".\n")
    b.k(("Suivi en ville", "Retour de son fils prévu", "Retour à domicile",
         "Admission de son épouse en EHPAD")[slot % 4], "commune_trap").t(".\n")
    b.t("Infirmière : ").e("NOM", nurse.full, "name_nocue", person=nurse).t(" ; kinésithérapeute : ")
    b.e("NOM", physio.full, "name_cue", person=physio).t(" (").e("TEL", _phone(rng, 3), "tel").t(").\n")
