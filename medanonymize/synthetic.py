"""
Générateur de comptes rendus médicaux **fictifs**, annotés exactement.

Tout est inventé : patients, médecins, numéros, adresses. Les villes et les noms
d'éponymes médicaux sont réels parce qu'ils doivent l'être (c'est précisément ce qui
rend la détection difficile : « maladie de Parkinson » ne doit pas être masqué, « Mme
Lemoine » doit l'être). Les numéros (IPP, NIR, RPPS, IBAN, téléphones) sont tirés au
hasard et ne correspondent à aucune personne.

Chaque document porte deux listes d'annotations, en offsets sur son texte :
  * `entities` : identifiants à masquer (`label` dans le vocabulaire de l'outil) ;
  * `keep`     : termes cliniques qui doivent survivre intacts.

    from medanonymize.synthetic import generate_reports, write_text_pdf
    reports = generate_reports(n=20, seed=2026)
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

Layout = Literal["legacy", "main", "heldout"]

PRENOMS_F = ["Hélène", "Sophie", "Camille", "Nadia", "Brigitte", "Louise", "Inès", "Odile",
             "Maëlle", "Yasmina", "Françoise", "Agathe", "Solène", "Rachida", "Margaux"]
PRENOMS_M = ["Thierry", "Karim", "Julien", "Bernard", "Mathis", "Pascal", "Olivier",
             "Yannick", "Rémi", "Gaspard", "Hervé", "Samir", "Damien", "Lucien", "Fabrice"]
NOMS = ["Lemoine", "Roussel", "Garnier", "Benali", "Fontaine", "Chevallier", "Marchand",
        "Perrin", "Lacroix", "Barbier", "Kessler", "Morvan", "Dumoulin", "Toussaint",
        "Caradec", "Vasseur", "Hamidou", "Le Goff", "Delattre", "Brossard", "Aubriot",
        "Ferrand", "Quéméner", "Saulnier", "Jacquet"]
VILLES = [("Melun", "77000"), ("Saint-Brieuc", "22000"), ("Valence", "26000"),
          ("Périgueux", "24000"), ("Annecy", "74000"), ("Chartres", "28000"),
          ("Niort", "79000"), ("Colmar", "68000"), ("Vannes", "56000"), ("Arras", "62000")]
VOIES = ["rue des Tilleuls", "avenue Jean Jaurès", "boulevard de la Liberté",
         "rue du Moulin", "allée des Peupliers", "chemin de la Croix", "place du Marché",
         "rue Victor Hugo", "impasse des Lilas", "route de Paris"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]

SPECIALITES = {
    "neurologie": {
        "motif": ["maladie de Parkinson", "syndrome parkinsonien"],
        "atcd": ["hypertension artérielle", "maladie d'Alzheimer chez la mère", "migraine"],
        "examen": ["signe de Babinski", "réflexes ostéotendineux", "rigidité en roue dentée"],
        "concl": ["Lévodopa 100 mg", "IRM cérébrale", "score MMS à 26/30"],
    },
    "cardiologie": {
        "motif": ["fibrillation atriale", "insuffisance cardiaque"],
        "atcd": ["diabète de type 2", "tabagisme sevré", "dyslipidémie"],
        "examen": ["souffle systolique", "classe NYHA II", "oedèmes des membres inférieurs"],
        "concl": ["Bisoprolol 2,5 mg", "Holter ECG", "échocardiographie transthoracique"],
    },
    "gastro-entérologie": {
        "motif": ["maladie de Crohn", "rectocolite hémorragique"],
        "atcd": ["appendicectomie", "anémie ferriprive", "reflux gastro-oesophagien"],
        "examen": ["abdomen souple", "sensibilité de la fosse iliaque droite", "calprotectine fécale"],
        "concl": ["Infliximab", "coloscopie de contrôle", "Azathioprine"],
    },
    "endocrinologie": {
        "motif": ["maladie de Basedow", "thyroïdite de Hashimoto"],
        "atcd": ["obésité", "diabète de type 2", "syndrome d'apnées du sommeil"],
        "examen": ["goitre homogène", "tremblement fin des extrémités", "HbA1c à 7,4 %"],
        "concl": ["Lévothyroxine 75 µg", "Metformine 1000 mg", "échographie thyroïdienne"],
    },
    "rhumatologie": {
        "motif": ["polyarthrite rhumatoïde", "maladie de Horton"],
        "atcd": ["ostéoporose", "syndrome de Sjögren", "cataracte opérée"],
        "examen": ["synovites des poignets", "artère temporale indurée", "VS à 48 mm"],
        "concl": ["Méthotrexate 15 mg", "Prednisone", "biopsie de l'artère temporale"],
    },
}

ETABLISSEMENTS = ["Centre hospitalier Rive-Opale de {ville}", "CHU des Saules Bleus de {ville}",
                  "Clinique du Cormoran Mauve", "Hôpital des Aurores d'Argile", "Clinique du Galet Bleu"]


@dataclass
class Report:
    """Un compte rendu fictif et ses annotations exactes (offsets sur `text`)."""

    doc_id: str
    specialite: str
    text: str
    entities: list[dict] = field(default_factory=list)
    keep: list[dict] = field(default_factory=list)
    layout: Layout = "legacy"


class _Builder:
    def __init__(self) -> None:
        self.parts: list[str] = []
        self.size = 0
        self.entities: list[dict] = []
        self.keep: list[dict] = []
        self.zone = "entete"

    def t(self, text: str) -> _Builder:
        self.parts.append(text)
        self.size += len(text)
        return self

    def e(self, label: str, value: str) -> _Builder:
        self.entities.append({"label": label, "start": self.size, "end": self.size + len(value),
                              "text": value, "zone": self.zone})
        return self.t(value)

    def k(self, value: str) -> _Builder:
        self.keep.append({"start": self.size, "end": self.size + len(value), "text": value})
        return self.t(value)

    def text(self) -> str:
        return "".join(self.parts)


def _digits(rng: random.Random, n: int) -> str:
    return "".join(rng.choice("0123456789") for _ in range(n))


def _nir(rng: random.Random, sexe: str, annee: int, mois: int) -> str:
    corps = f"{1 if sexe == 'M' else 2}{annee % 100:02d}{mois:02d}{rng.randint(1, 95):02d}{_digits(rng, 6)}"
    cle = 97 - int(corps) % 97
    return f"{corps[0]} {corps[1:3]} {corps[3:5]} {corps[5:7]} {corps[7:10]} {corps[10:13]} {cle:02d}"


def _tel(rng: random.Random) -> str:
    return "0" + rng.choice("1234567") + "".join(f" {rng.randint(0, 99):02d}" for _ in range(4))


def _date(rng: random.Random, annee: int, textuelle: bool) -> tuple[str, int, int]:
    jour, mois = rng.randint(1, 28), rng.randint(1, 12)
    if textuelle:
        return f"{jour} {MOIS[mois - 1]} {annee}", jour, mois
    return f"{jour:02d}/{mois:02d}/{annee}", jour, mois


def _sans_accent(text: str) -> str:
    import unicodedata

    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def _report(rng: random.Random, index: int, layout: Layout) -> Report:
    specialite = rng.choice(sorted(SPECIALITES))
    clinique = SPECIALITES[specialite]
    sexe = rng.choice("FM")
    prenom = rng.choice(PRENOMS_F if sexe == "F" else PRENOMS_M)
    nom = rng.choice(NOMS)
    civ = "Mme" if sexe == "F" else "M."
    accord = "e" if sexe == "F" else ""
    med_prenom = rng.choice(PRENOMS_F + PRENOMS_M)
    med_nom = rng.choice([n for n in NOMS if n != nom])
    adr_prenom = rng.choice(PRENOMS_F + PRENOMS_M)
    adr_nom = rng.choice([n for n in NOMS if n not in (nom, med_nom)])
    proche = rng.choice(PRENOMS_M if sexe == "F" else PRENOMS_F)
    ville, cp = rng.choice(VILLES)
    ville_hop, _ = rng.choice(VILLES)
    annee_naiss = rng.randint(1938, 1990)
    ddn, _, mois_naiss = _date(rng, annee_naiss, textuelle=rng.random() < 0.3)
    visite, _, _ = _date(rng, rng.randint(2023, 2025), textuelle=rng.random() < 0.5)
    atcd_date, _, _ = _date(rng, rng.randint(2015, 2022), textuelle=rng.random() < 0.5)
    age = 2024 - annee_naiss
    ipp, nda, rpps = _digits(rng, 8), "1" + _digits(rng, 8), "10" + _digits(rng, 9)
    nir = _nir(rng, sexe, annee_naiss, mois_naiss)
    domain = "messagerie.test" if layout == "legacy" else "example.org"
    mail = f"{_sans_accent(prenom).lower()}.{_sans_accent(nom).lower().replace(' ', '')}@{domain}"
    etab = rng.choice(ETABLISSEMENTS)
    motif, atcd, examen, concl = (rng.sample(clinique[k], 2 if k != "motif" else 1)
                                   for k in ("motif", "atcd", "examen", "concl"))

    b = _Builder()
    # En-tête administratif : écarté par l'extraction du corps, mais une fuite y
    # resterait une fuite — il est donc annoté et vérifié comme le reste.
    if "{ville}" in etab:
        b.t(etab.split("{ville}")[0]).e("HOPITAL", ville_hop).t("\n")
    else:
        b.e("HOPITAL", etab).t("\n")
    b.t(f"Service de {specialite}\n")
    b.t("Patient : ").e("NOM", f"{nom.upper()} {prenom}").t("\n")
    b.t("Né(e) le : ").e("DATE_NAISSANCE", ddn).t("\n")
    b.t("IPP : ").e("IPP", ipp).t("    NDA : ").e("NDA", nda).t("\n")
    b.t("Date de consultation : ").e("DATE", visite).t("\n\n")
    if layout != "legacy":
        b.t("Correspondant : " if layout == "main" else "À l’attention de : ")
        b.e("NOM", f"{adr_prenom} {adr_nom}").t("\n")
    b.t("COMPTE RENDU DE CONSULTATION\n\n")

    b.zone = "corps"
    b.t("Motif de consultation :\n")
    b.t(f"{civ} ").e("NOM", f"{prenom} {nom}").t(f", âgé{accord} de {age} ans, né{accord} le ")
    b.e("DATE_NAISSANCE", ddn).t(", est vu" + accord + " le ").e("DATE", visite)
    b.t(" pour le suivi d'une ").k(motif[0]).t(".\n")
    b.t("Adressé" + accord + " par le Dr ").e("NOM", f"{adr_prenom} {adr_nom}").t(", ")
    b.t("médecin traitant à ").e("VILLE", ville).t(".\n\n")

    b.t("Antécédents :\n- ").k(atcd[0]).t("\n- ").k(atcd[1]).t(", diagnostiqué le ")
    b.e("DATE", atcd_date).t("\n\n")

    b.t("Mode de vie :\n")
    b.t("Vit au ").e("ADRESSE", f"{rng.randint(2, 98)} {rng.choice(VOIES)}").t(", ")
    b.e("ZIP", cp).t(" ").e("VILLE", ville).t(f", avec son {'époux' if sexe == 'F' else 'épouse'} ")
    b.e("NOM", proche).t(".\n")
    b.t("Joignable au ").e("TEL", _tel(rng)).t(" ou par courriel : ").e("MAIL", mail).t(".\n")
    if rng.random() < 0.5:
        b.t("NIR : ").e("SECU", nir).t("\n")
    if rng.random() < 0.3:
        groups = [_digits(rng, 4) for _ in range(5)] + [_digits(rng, 3)]
        key = 76 if layout == "legacy" else 98 - int("".join(groups) + "152700") % 97
        iban = f"FR{key:02d} " + " ".join(groups)
        b.t("Remboursement du transport sur l'IBAN ").e("IBAN", iban).t(".\n")
    b.t("\n")

    b.t("Examen clinique :\n")
    b.t("On retrouve ").k(examen[0]).t(" ainsi que ").k(examen[1]).t(". ")
    b.e("NOM", f"{prenom} {nom}" if rng.random() < 0.5 else nom)
    b.t(" décrit une fatigue modérée.\n\n")

    b.t("Conclusion :\n")
    b.t("Évolution compatible avec le diagnostic de ").k(motif[0]).t(". Poursuite : ").k(concl[0])
    b.t(" ; ").k(concl[1]).t(" à programmer, lieu : ")
    if "{ville}" in etab:
        b.t(etab.split("{ville}")[0]).e("HOPITAL", ville_hop)
    else:
        b.e("HOPITAL", etab)
    b.t(".\nCopie au Dr ").e("NOM", f"{adr_prenom} {adr_nom}").t(".\n\n")
    b.t("Dr ").e("NOM", f"{med_prenom} {med_nom.upper()}").t("\n")
    b.t("RPPS : ").e("ID_PRO", rpps).t("\n")

    if layout == "main":
        b.t("\nDocument signé par ").e("NOM", f"{rng.choice(PRENOMS_F + PRENOMS_M)} "
                                       f"{rng.choice(['Courtin', 'Belhaj', 'Briand'])}").t(".\n")
        b.t("Réside à ").e("VILLE", rng.choice([
            "Aix-en-Provence", "Le Puy-en-Velay", "Bourg-en-Bresse", "La Rochelle",
        ])).t(" depuis son retour.\n")
        b.t("Consultation le ").e("DATE", "1er sept. 2024").t(".\n")
        b.t("Téléphone : ").e("TEL", "+33 (0)6 12 34 56 78").t("\n")
    elif layout == "heldout":
        b.t("\nValidé par ").e("NOM", f"{rng.choice(['Anaïs', 'Gabin', 'Hana'])} "
                                  f"{rng.choice(['de La Rivière', 'du Pré', 'Des Roches'])}").t(".\n")
        b.t("Retour prévu vers ").e("VILLE", rng.choice([
            "L'Haÿ-les-Roses", "Nogent-sur-Marne", "Les Sables-d'Olonne", "Saint-Étienne",
        ])).t(".\n")
        b.t("Rendez-vous le ").e("DATE", "25 / 04 / 2025").t(".\n")
        b.t("Identifiant patient : ").e("IPP", f"PT-{_digits(rng, 6)}").t("\n")
        b.t("Courriel : ").e("MAIL", "anais.service @ example.org").t("\n")
    if layout != "legacy":
        b.t("Discussion du ").k("syndrome de Paris").t(" sans signe de gravité.\n")

    return Report(
        doc_id=f"cr_{index:03d}", specialite=specialite, text=b.text(),
        entities=b.entities, keep=b.keep, layout=layout,
    )


def generate_reports(n: int = 20, seed: int = 2026, *, layout: Layout = "legacy") -> list[Report]:
    """`n` comptes rendus fictifs, identiques d'une exécution à l'autre pour une graine."""
    rng = random.Random(seed)
    return [_report(rng, i, layout) for i in range(n)]


def write_text_pdf(report: Report, path: Path) -> Path:
    """PDF avec couche texte, une page A4."""
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    if report.layout == "legacy":
        blocks = [((56, 56, 540, 800), report.text)]
    else:
        header, body = report.text.split("COMPTE RENDU DE CONSULTATION\n\n", 1)
        left, right = body.split("Examen clinique :", 1)
        blocks = [
            ((42, 35, 553, 180), header),
            ((42, 177, 553, 200), "COMPTE RENDU DE CONSULTATION"),
            ((42, 225, 281, 790), left),
            ((314, 225, 553, 790), "Examen clinique :" + right),
        ]
        page.draw_rect(pymupdf.Rect(36, 29, 559, 170), width=0.5)
        for y in (69, 107, 147):
            page.draw_line((36, y), (559, y), width=0.4)
        page.draw_line((298, 220), (298, 790), width=0.4)
    for rect, text in blocks:
        reste = page.insert_textbox(pymupdf.Rect(rect), text, fontname="helv", fontsize=10,
                                    lineheight=1.25)
        if reste < 0:
            raise ValueError(f"{report.doc_id} déborde de la page")
    doc.set_metadata({"title": "Compte rendu fictif", "producer": "medanonymize.synthetic"})
    doc.save(str(path), garbage=3, deflate=True)
    doc.close()
    return path


def write_scanned_pdf(
    text_pdf: Path, path: Path, *, dpi: int = 200, jpeg_quality: int = 70, skew: float = 0,
) -> Path:
    """
    Simuler un scan : rendre la page, la rastériser, ne garder que l'image.

    Le PDF produit n'a aucune couche texte ; l'outil doit passer par l'OCR.
    """
    import pymupdf

    src = pymupdf.open(str(text_pdf))
    out = pymupdf.open()
    for number in range(src.page_count):
        page = src.load_page(number)
        pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
        if skew:
            import io

            from PIL import Image

            raster = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            stream = io.BytesIO()
            raster.rotate(skew, Image.Resampling.BILINEAR, fillcolor=245).save(
                stream, format="JPEG", quality=jpeg_quality
            )
            image = stream.getvalue()
        else:
            image = pix.tobytes("jpeg", jpg_quality=jpeg_quality)
        target = out.new_page(width=page.rect.width, height=page.rect.height)
        target.insert_image(target.rect, stream=image)
    out.save(str(path), garbage=3, deflate=True)
    out.close()
    src.close()
    return path
