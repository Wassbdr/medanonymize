"""Held-out ASCII referral memos, separate from the original letter generator."""

from __future__ import annotations

import random

from .generator import Builder, Person, Report

SPLIT = "family2-heldout"
TITLE = "Family 2 held-out"
SEED = 9353

FIRST_NAMES = ("maud", "gabin", "celia", "loic", "nola", "bastien", "nelly", "romain")
SURNAMES = ("Vaugrenon", "Merlevat", "Bellerive", "Chantebrun", "Valecourt", "Ramefleur",
            "Aubreciel", "Brumelot", "Niverose", "Montreval", "Sablereau", "Cendrelac")
CITIES = ("Quimper", "Lannion", "Chinon", "Albi", "Dinard", "Paimpol",
          "Menton", "Dinan", "Yvetot", "Concarneau", "La Rochelle", "Les Sables-d'Olonne")
STREETS = ("Amandiers Rue", "Noyers Avenue", "rue Basse", "Fauvettes Rue",
           "avenue des Vents", "Tisserands Avenue", "rue Haute", "Eglantines Rue")
FACILITIES = ("hopital des Hiboux Dores", "clinique des Brumes Ambrees",
              "centre medical des Abeilles Bleues", "hopital des Ormes Lilas")


def generate(n: int = 24) -> list[Report]:
    if n < 0:
        raise ValueError("report count must be non-negative")
    rng = random.Random(SEED)
    return [_memo(rng, i) for i in range(n)]


def _memo(rng: random.Random, i: int) -> Report:
    first, clinician = rng.sample(FIRST_NAMES, 2)
    last, clinician_last = rng.sample(SURNAMES, 2)
    patient = Person(first, last, "name_lower")
    doctor = Person(clinician, clinician_last, "name_lower")
    site, residence = rng.sample(CITIES, 2)
    facility = FACILITIES[i % len(FACILITIES)]
    address = f"{rng.randrange(2, 98)} {STREETS[i % len(STREETS)]}"
    birth = f"{rng.randrange(1, 29):02d}/{rng.randrange(1, 13):02d}/{rng.randrange(1950, 1990)}"
    ipp = str(rng.randrange(82000000, 89000000))
    phone = f"01 99 00 00 {i % 100:02d}"
    cue, birth_cue = (("Mr. ", ", ne le "), ("mme ", ", nee le "), ("mr. ", ", ne le "))[i % 3]
    patient_name = patient.full.lower() if i % 4 else patient.full
    doctor_name = doctor.full.lower() if i % 4 != 1 else doctor.full

    b = Builder()
    b.block("letterhead")
    b.e("HOPITAL", facility, "hospital").t(" ")
    b.e("VILLE", site, "city_nocue").t("\n")
    b.t("secretariat / liaison interne\n\n")

    b.block("body")
    b.t("Objet : retour apres consultation\n")
    b.t("Dossier IPP : ").e("IPP", ipp, "id_std").t("\n")
    b.t(cue).e("NOM", patient_name, "name_lower", person=patient)
    b.t(birth_cue).e("DATE", birth, "date_birth").t("\n")
    b.t("adresse : " if i % 2 else "domicilie : ")
    b.e("ADRESSE", address, "addr_partial").t("\n\n")

    b.block("body")
    b.t("Bonjour,\n")
    b.t("Le patient travaille comme chauffeur de bus a ")
    b.e("VILLE", residence, "city_nocue").t(" et reprend son service ")
    b.k("la semaine prochaine", "relative_date").t(".\n")
    b.t("La tension est ").k("120/75 mmHg", "score_fraction").t(".\n\n")

    b.block("body")
    b.t("Point de suivi : ").k("insuffisance cardiaque", "rule_trap").t(" stable ; ")
    b.k("syndrome de Raynaud", "eponym").t(" connu.\n")
    b.t("Il prend ").k("ramipril", "drug").t(" et ")
    b.k("paracetamol", "drug").t(" si besoin. Pas de ")
    b.k("dyspnee au repos", "rule_trap").t(".\n")
    b.t("Controle ").k("dans trois semaines", "relative_date").t(" ; score ")
    b.k("EVA 3/10", "score_fraction").t(".\n\n")

    b.block("signature")
    b.t("Merci pour le relais,\n")
    b.t("docteur ").e("NOM", doctor_name, "name_lower", person=doctor).t(", medecin de garde\n")
    b.t("rappel du secretariat : ").e("TEL", phone, "tel").t("\n")
    b.t("courriel : ").e("MAIL", f"{doctor.mail}@liaison.example", "mail").t("\n")
    return b.report(f"memo-{i + 1:02d}", {
        "style": "memo", "patient": patient_name, "birth_date": birth,
        "ipp": ipp, "city": site, "phone": phone,
    })
