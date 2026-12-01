"""
Corpus annoté de comptes rendus synthétiques.

Aucune donnée réelle : tous les noms, dates et identifiants sont inventés.

Chaque cas déclare :

* `leaks` — chaînes identifiantes qui **doivent disparaître** de la sortie ;
* `keep`  — termes cliniques qui **doivent survivre** (garde anti-sur-capture) ;
* `labels` — labels attendus, pour le rapport de métriques.

Le corpus est volontairement centré sur les formes qui fuyaient dans la version 1 :
patronymes en majuscules, civilités en minuscules, identifiants hospitaliers, dates
littérales partielles.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Case:
    name: str
    text: str
    leaks: list[str] = field(default_factory=list)
    keep: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    #: Cas dont la détection dépend du modèle (nom nu, sans déclencheur).
    needs_model: bool = False
    #: Chaînes qui doivent disparaître seulement quand les dates sont masquées
    #: (`--date-mode tag`). En mode `keep`, la politique par défaut, elles restent.
    date_leaks: list[str] = field(default_factory=list)

    def leaks_for(self, date_mode: str) -> list[str]:
        return self.leaks + (self.date_leaks if date_mode != "keep" else [])

    def keep_for(self, date_mode: str) -> list[str]:
        return self.keep + (self.date_leaks if date_mode == "keep" else [])


CASES: list[Case] = [
    Case(
        name="patronyme_majuscules",
        text=(
            "CENTRE HOSPITALIER RIVE-OPALE\n"
            "DUPONT Marie, née le 12/04/1958\n"
            "Motif: suivi de chorée de Huntington.\n"
        ),
        leaks=["DUPONT", "Marie"],
        date_leaks=["12/04/1958"],
        keep=["chorée", "Huntington", "Motif"],
        labels=["NOM", "DATE_NAISSANCE", "HOPITAL"],
    ),
    Case(
        name="civilite_minuscule",
        text=(
            "Patiente adressée par le docteur bernard Leroy du service de cardiologie.\n"
            "Avis demandé au professeur Anne MARTIN.\n"
        ),
        leaks=["Leroy", "MARTIN", "Anne"],
        keep=["cardiologie", "Avis demandé"],
        labels=["NOM"],
    ),
    Case(
        name="civilites_longues",
        text=(
            "Madame DUBOIS a consulté ce jour.\n"
            "Monsieur Jean-Pierre BERNARD, accompagnant.\n"
            "Mademoiselle Claire PETIT, interne.\n"
        ),
        leaks=["DUBOIS", "BERNARD", "Jean-Pierre", "PETIT", "Claire"],
        keep=["consulté", "accompagnant"],
        labels=["NOM"],
    ),
    Case(
        name="identifiants_hospitaliers",
        text=(
            "IPP: 08812345\n"
            "NDA: 4455667\n"
            "N° de séjour: 9988776\n"
            "Numéro de dossier: D-114522\n"
            "RPPS: 10101234567\n"
            "ADELI: 751234567\n"
        ),
        leaks=["08812345", "4455667", "9988776", "D-114522", "10101234567", "751234567"],
        keep=["IPP", "NDA", "RPPS"],
        labels=["IPP", "NDA", "ID_PRO"],
    ),
    Case(
        name="nir_prefixes_varies",
        text=(
            "NIR: 2 58 04 75 116 001 42\n"
            "Numéro de sécurité sociale : 1 80 12 33 456 789 12\n"
            "Matricule: 7 99 01 99 123 456\n"
        ),
        leaks=["2 58 04 75 116 001", "1 80 12 33 456 789", "7 99 01 99 123 456"],
        keep=["NIR", "Matricule"],
        labels=["SECU"],
    ),
    Case(
        name="dates_litterales_partielles",
        text=(
            "Vu en consultation le 3 mai. Aggravation depuis mars 2024.\n"
            "Hospitalisé du 15 mars 2024 au 22 mars 2024.\n"
        ),
        leaks=[],
        date_leaks=["3 mai", "mars 2024", "15 mars 2024"],
        keep=["consultation", "Aggravation", "Hospitalisé"],
        labels=["DATE"],
    ),
    Case(
        name="dates_numeriques",
        text="Date d'admission: 15/03/2024. Sortie le 2024-03-22. Contrôle 05.04.2024.\n",
        leaks=[],
        date_leaks=["15/03/2024", "2024-03-22", "05.04.2024"],
        keep=["admission", "Contrôle"],
        labels=["DATE"],
    ),
    Case(
        name="ne_le_suivi_de_date",
        text="Patient: Marie Dupont\nNé(e) le: 03/03/1970\nSexe: F\n",
        leaks=["Marie", "Dupont"],
        date_leaks=["03/03/1970"],
        # Le bug d'origine produisait « <NOM>(e) le: » en happant « Né ».
        keep=["Né(e) le", "Sexe"],
        labels=["NOM", "DATE_NAISSANCE"],
    ),
    Case(
        name="coordonnees",
        text=(
            "Secrétariat: 01 42 68 99 00 - Portable 06.12.34.56.78\n"
            "Mail: marie.dupont@chu-exemple.fr\n"
            "Fax: +33 1 42 68 99 01\n"
        ),
        leaks=[
            "01 42 68 99 00",
            "06.12.34.56.78",
            "marie.dupont@chu-exemple.fr",
            "+33 1 42 68 99 01",
        ],
        keep=["Secrétariat", "Portable", "Fax"],
        labels=["TEL", "MAIL"],
    ),
    Case(
        name="adresse_complete",
        text="Adresse: 14 Rue de la Paix, 75002 Paris\nDomicilié 3 bis avenue Victor Hugo\n",
        leaks=["14 Rue de la Paix", "75002", "Paris", "avenue Victor Hugo"],
        keep=["Adresse", "Domicilié"],
        labels=["ADRESSE", "ZIP", "VILLE"],
    ),
    Case(
        name="etablissements",
        text=(
            "Transfert au CHU des Saules Bleus depuis la Clinique Cormoran.\n"
            "Suivi à l'Hôpital Aurorelune et au Centre Hospitalier de Sablelune.\n"
        ),
        leaks=["Saules Bleus", "Cormoran", "Aurorelune", "Sablelune"],
        keep=["Transfert", "Suivi"],
        labels=["HOPITAL"],
    ),
    Case(
        name="anti_surcapture_termes_cliniques",
        text=(
            "Bilan: CHOREE modérée, CHOLESTASE anictérique, CHOC septique résolutif.\n"
            "Intervention en CHIRURGIE viscérale. CHIMIOTHERAPIE poursuivie.\n"
            "Antécédent de CHOLECYSTECTOMIE. CHARGE virale indétectable.\n"
        ),
        # Aucune PHI : ce cas vérifie que rien n'est masqué.
        leaks=[],
        keep=[
            "CHOREE",
            "CHOLESTASE",
            "CHOC septique",
            "CHIRURGIE",
            "CHIMIOTHERAPIE",
            "CHOLECYSTECTOMIE",
            "CHARGE virale",
        ],
        labels=[],
    ),
    Case(
        name="anti_surcapture_hopital_multiligne",
        text=(
            "CENTRE HOSPITALIER UNIVERSITAIRE DE SABLELUNE\n"
            "Le patient présente une insuffisance cardiaque stade III.\n"
        ),
        leaks=["SABLELUNE"],
        # Le motif gourmand d'origine traversait le saut de ligne et effaçait
        # la phrase clinique entière.
        keep=["insuffisance cardiaque", "stade III"],
        labels=["HOPITAL"],
    ),
    Case(
        name="anti_surcapture_titres",
        text=(
            "COMPTE RENDU D'HOSPITALISATION\n"
            "EXAMEN CLINIQUE\n"
            "CONCLUSION ET SUIVI\n"
            "SERVICE DE CARDIOLOGIE\n"
        ),
        leaks=[],
        keep=["COMPTE RENDU", "EXAMEN CLINIQUE", "CONCLUSION", "CARDIOLOGIE"],
        labels=[],
    ),
    Case(
        name="signature",
        text=(
            "Conclusion: évolution favorable.\n"
            "Confraternellement,\n"
            "Dr LEROY, praticien hospitalier\n"
        ),
        leaks=["LEROY"],
        keep=["évolution favorable"],
        labels=["NOM"],
    ),
    Case(
        name="chambre_et_unite",
        text="Chambre 214 - Unité de soins intensifs. Lit n° 3.\n",
        leaks=["214"],
        keep=["soins intensifs"],
        labels=["CHAMBRE"],
    ),
    Case(
        name="labels_administratifs",
        text=(
            "Nom: MOREAU\n"
            "Prénom: Sophie\n"
            "Nom de naissance: GIRARD\n"
            "Médecin traitant: Dr Paul RICHARD\n"
        ),
        leaks=["MOREAU", "Sophie", "GIRARD", "RICHARD", "Paul"],
        keep=["Nom", "Prénom", "Médecin traitant"],
        labels=["NOM"],
    ),
    Case(
        name="url_et_web",
        text="Résultats disponibles sur https://portail.chu-exemple.fr/dossier/8812345\n",
        leaks=["https://portail.chu-exemple.fr/dossier/8812345"],
        keep=["Résultats disponibles"],
        labels=["URL"],
    ),
    Case(
        name="nom_nu_sans_declencheur",
        text=(
            "L'état de Ghislaine Vandenberghe s'est amélioré sous traitement.\n"
            "Contact pris avec Thibault Rocheteau pour le suivi.\n"
        ),
        leaks=["Ghislaine", "Vandenberghe", "Thibault", "Rocheteau"],
        keep=["traitement", "suivi"],
        labels=["NOM"],
        # Un nom sans civilité ni label ne peut pas être trouvé par règles :
        # c'est précisément ce que le modèle eds-pseudo apporte.
        needs_model=True,
    ),
    Case(
        name="cr_complet",
        text=(
            "CENTRE HOSPITALIER DE SABLELUNE\n"
            "Service de Neurologie - Tél: 01 64 71 60 00\n"
            "COMPTE RENDU DE CONSULTATION\n"
            "Patient: DUPONT Marie\n"
            "Né(e) le: 12/04/1958 - IPP: 08812345\n"
            "Adresse: 14 Rue de la Paix, 75002 Paris\n"
            "Date: 15/03/2024\n"
            "\n"
            "Motif de consultation: suivi de maladie de Huntington.\n"
            "Examen clinique: chorée des membres supérieurs, marche ataxique.\n"
            "Conclusion: traitement réévalué, majoration de la tétrabénazine.\n"
            "\n"
            "Confraternellement,\n"
            "Dr Bernard LEROY\n"
        ),
        leaks=[
            "SABLELUNE",
            "01 64 71 60 00",
            "DUPONT",
            "08812345",
            "14 Rue de la Paix",
            "75002",
            "LEROY",
        ],
        date_leaks=["12/04/1958", "15/03/2024"],
        keep=[
            "Huntington",
            "chorée des membres supérieurs",
            "marche ataxique",
            "tétrabénazine",
        ],
        labels=["HOPITAL", "TEL", "NOM", "DATE_NAISSANCE", "IPP", "ADRESSE", "ZIP", "DATE"],
    ),
]


def rules_only_cases() -> list[Case]:
    """Cas dont la détection ne dépend pas du modèle."""
    return [case for case in CASES if not case.needs_model]
