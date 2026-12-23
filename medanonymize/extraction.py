"""
Extraction du contenu d'un compte rendu médical PDF.

Au-delà de la conversion en Markdown, ce module isole le **corps du CR** : les
en-têtes administratifs, les pieds de page et la formule de politesse ne sont pas du
contenu clinique et polluent toute exploitation en aval. La version précédente
renvoyait le Markdown brut de bout en bout, pagination comprise.

Un PDF scanné produisait par ailleurs un texte vide, donc « 0 PHI détecté » : un faux
sentiment de sécurité. Ici, l'absence de couche texte déclenche l'OCR, et l'échec de
l'OCR lève `ScannedPdfError`.
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from medanonymize.errors import (
    CorruptedPdfError,
    EncryptedPdfError,
    ExtractionError,
    ScannedPdfError,
)
from medanonymize.ocr import OCR_LANG, ocr_page, ocr_scan_page
from medanonymize.qualite import detecter_suspicions

logger = logging.getLogger(__name__)

# En-dessous de ce nombre de caractères utiles par page, on considère la page comme
# une image et on tente l'OCR.
MIN_CHARS_PER_PAGE = 80

# Une ligne présente à l'identique sur au moins ce nombre de pages est un en-tête ou
# un pied de page, pas du contenu.
REPEAT_THRESHOLD = 2

MAX_PAGES = 300
ILLEGIBLE = "<ILLISIBLE>"

SECTION_TITLES = {
    "MOTIF": r"motifs?\s+(?:de\s+)?(?:consultation|hospitalisation|admission|recours)|motif",
    "ANTECEDENTS": r"ant[ée]c[ée]dents?(?:\s+(?:m[ée]dicaux|chirurgicaux|familiaux|personnels))?",
    "ALLERGIES": r"allergies?",
    "TRAITEMENT_ENTREE": r"traitements?\s+(?:habituel|[àa]\s+l'entr[ée]e|en\s+cours)",
    "HISTOIRE": r"histoire\s+de\s+la\s+maladie|anamn[èe]se|histoire\s+clinique",
    "EXAMEN": r"examens?\s+(?:clinique|physique)|[àa]\s+l'examen",
    "PARACLINIQUE": r"examens?\s+(?:compl[ée]mentaires?|paracliniques?)|imagerie|"
    r"biologie|r[ée]sultats?\s+(?:biologiques?|de\s+laboratoire)",
    "EVOLUTION": r"[ée]volution|suites?\s+op[ée]ratoires?|d[ée]roulement",
    "DIAGNOSTIC": r"diagnostics?(?:\s+retenus?)?",
    "CONCLUSION": r"conclusions?|au\s+total|synth[èe]se|en\s+r[ée]sum[ée]",
    "TRAITEMENT_SORTIE": r"traitements?\s+de\s+sortie|ordonnance|prescriptions?",
    "SUIVI": r"suivi|conduite\s+[àa]\s+tenir|surveillance|prochain\s+rendez-vous",
}

# Ces motifs signent la fin du contenu clinique.
RE_CLOTURE = re.compile(
    r"^\s*(?:"
    r"(?:bien\s+)?confraternellement|(?:bien\s+)?cordialement|"
    r"veuillez\s+(?:agr[ée]er|croire|recevoir)|"
    r"je\s+(?:vous\s+)?(?:reste|demeure)\s+(?:[àa]\s+votre\s+disposition|disponible)|"
    r"restant\s+[àa]\s+votre\s+disposition|"
    r"avec\s+mes\s+(?:sinc[èe]res\s+)?(?:salutations|remerciements)|"
    r"salutations\s+(?:distingu[ée]es|confraternelles)|"
    r"sign[ée]\s*:|dr\.?\s+[A-ZÀ-Ÿ]|"
    r"document\s+(?:sign[ée]|valid[ée])|"
    r"copie\s+(?:[àa]|adress[ée]e)"
    r")",
    re.IGNORECASE,
)

# Le corps commence après le bloc administratif : ces lignes en font partie.
RE_ENTETE_ADMIN = re.compile(
    r"^\s*(?:"
    r"(?:IPP|NDA|NIR|RPPS|ADELI|FINESS)\b|"
    r"n[°o]\s*(?:de\s*)?(?:dossier|s[ée]jour|venue|patient|admission)|"
    r"(?:nom|pr[ée]nom|patient|patiente|n[ée]e?\s+le|date\s+de\s+naissance|sexe|"
    r"[âa]ge|adresse|t[ée]l[ée]phone|t[ée]l|fax|mail|e-?mail|"
    r"m[ée]decin\s+(?:traitant|prescripteur|adresseur)|service|unit[ée]|chambre|"
    r"date\s+(?:d'|de\s+)?(?:admission|entr[ée]e|sortie|consultation|examen|"
    r"r[ée]alisation|[ée]dition)|objet|r[ée]f[ée]rence)\s*:"
    r")",
    re.IGNORECASE,
)

RE_TITRE_DOC = re.compile(
    r"^\s*#*\s*(?:compte[\s\-]?rendu|CR)\b.{0,60}$|^\s*#*\s*(?:lettre\s+de\s+"
    r"(?:liaison|sortie)|courrier|observation\s+m[ée]dicale)\b.{0,60}$",
    re.IGNORECASE,
)

RE_PAGINATION = re.compile(
    r"^\s*(?:-{1,3}\s*)?(?P<word>page\s*)?(?P<page>\d{1,3})\s*(?:(?:/|sur|de|of)\s*(?P<total>\d{1,3}))?"
    r"(?:\s*-{1,3})?\s*$",
    re.IGNORECASE,
)

# `pymupdf4llm` refond souvent les lignes d'une page en un seul paragraphe : la
# pagination se retrouve alors au milieu d'une ligne, où un motif ancré sur `^...$`
# ne la voit pas.
RE_PAGINATION_INLINE = re.compile(
    r"\s*\bpage\s+(?P<page>\d{1,3})(?:\s*(?:/|sur|de|of)\s*(?P<total>\d{1,3})\b|\s*$)",
    re.IGNORECASE,
)

#: Mentions reconnues seulement avec leur forme complete. Une phrase clinique peut
#: contenir « ne pas jeter » ou « conformement a la loi ».
RE_MENTION_LEGALE = re.compile(
    r"\bSIRET\b\W*\d{3}|\bcode\s+APE\b|\bAPE\s*:\s*\d{4}|association\s+loi\s+1901|"
    r"^\W*(?:document\s+(?:strictement\s+)?confidentiel|"
    r"ne\s+pas\s+(?:jeter|diffuser)(?:\s+sur\s+la\s+voie\s+publique)?)\W*$|"
    r"^\W*conform[ée]ment\s+(?:[àa]\s+la\s+loi|au\s+r[èe]glement)\b.*"
    r"(?:informatique\s+et\s+libert[ée]s|\bR\.?G\.?P\.?D\b)",
    re.IGNORECASE,
)

_RE_TITLE_LINE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:\*{0,2})\s*(?P<title>[^:\n]{2,60}?)\s*(?:\*{0,2})\s*:?\s*$"
)

# Blocs de texte reconnus dans un logo ou un tampon : quelques caractères sans
# structure, que l'OCR restitue en bouillie (« A<br>:dd<br>D »).
RE_TEXTE_IMAGE = re.compile(
    r"<!--\s*Start of picture text\s*-->.*?<!--\s*End of picture text\s*-->",
    re.S | re.IGNORECASE,
)

#: Balisage HTML résiduel émis par le convertisseur.
RE_HTML_RESIDUEL = re.compile(r"</?(?:br|sup|sub|i|b|em|strong)\s*/?>", re.IGNORECASE)

# Formule d'appel : sur un courrier médical, elle marque le début du contenu réel.
# Tout ce qui précède est l'en-tête pré-imprimé de l'établissement — coordonnées de
# services, noms de praticiens, numéros de téléphone — qui n'est pas du compte rendu
# et que l'OCR restitue de toute façon en désordre.
RE_FORMULE_APPEL = re.compile(
    r"(?:"
    r"(?:mon\s+|ma\s+)?(?:cher|chère|chers|chères)\s+(?:confrère|consœur|consoeur|"
    r"ami|collègue|maître|docteur|professeur)|"
    r"(?:madame|monsieur|docteur|professeur|cher\s+monsieur|chère\s+madame)\s*,|"
    r"madame\s*,\s*monsieur"
    r")\s*,",
    re.IGNORECASE,
)

#: Premier mot d'une formule d'appel, utilise comme ancre geometrique.
RE_ANCRE_APPEL = re.compile(r"^(?:chers?|ch[èe]res?|madame|monsieur|docteur)\b", re.IGNORECASE)

#: Formule d'appel orpheline laissee par la coupe de cloture (« Bien » seul, quand
#: « confraternellement » a ete reconnu comme debut de ligne suivante). Elle doit
#: porter une majuscule et preceder la formule : « va tres bien » reste entier.
RE_CLOTURE_ORPHELINE = re.compile(
    r"(?:^|(?<=[.!?\n]))\s*(?:Bien|Tr[èe]s|Veuillez|Avec\s+mes|En\s+vous)\s*$"
)
RE_FORMULE_POLITESSE = re.compile(r"\s*(?:confraternellement|cordialement|agr[ée]er)", re.IGNORECASE)


#: Motifs qui signent du contenu clinique : leur presence protege une ligne du filtre
#: de bruit, car une ligne de resultats biologiques ressemble a du charabia.
RE_CONTENU_CLINIQUE = re.compile(
    r"\d\s*(?:g/l|mg|µg|ug|umol|µmol|UI/|G/l|%|ans|mm|cm|kg)|"
    r"\b(?:patient|traitement|examen|diagnostic|dose|posologie|bilan)\b",
    re.IGNORECASE,
)
RE_CHAMP_ADMIN = re.compile(
    r"\b(?:IPP|NDA|NIR|RPPS|ADELI|FINESS|IBAN|courriel|t[ée]l[ée]phone)\s*:",
    re.IGNORECASE,
)


RE_VOYELLE = re.compile(r"[aeiouyàâäéèêëîïôöùûüAEIOUYÀÂÄÉÈÊËÎÏÔÖÙÛÜ]")

#: Attaques consonantiques valides en francais. Toute autre paire de consonnes en
#: debut de mot signe une reconnaissance erronee.
_ATTAQUES_VALIDES = (
    "bl br ch cl cr dr fl fr gl gn gr kh kl kr ph pl pn pr ps pt sc sf sk sl sm sn "
    "sp sq st sv th tr ts tz vl vr wh wr xh"
).split()
RE_ATTAQUE_IMPOSSIBLE = re.compile(
    r"^(?!(?:" + "|".join(_ATTAQUES_VALIDES) + r"))[b-df-hj-np-tv-xz]{2}",
    re.IGNORECASE,
)


#: Mots courts francais et sigles cliniques : ils ne signent pas une erreur de lecture.
_MOTS_OUTILS = frozenset(
    "a à ai as au ce de du en es et eu il je la le ma me mi ne ni nu on ou où sa se si "
    "su ta te tu un va vu y aux car les mes mon par pas sa ses son sur une est dr mr "
    "mme pr st cm mm kg mg ml cp gé j h".split()
)
_SIGLES = frozenset(
    "AC AIT AVC AVK BAV BBD BBG BPCO BU CG CI CIM CIVD CRP DID DNID DT1 DT2 ECBU ECG "
    "EEG EMG EP ETT EVA FA FC FE FR GB GCS GR HAD Hb HBP HDL HTA HTAP IC IDM INR IPP "
    "IRA IRC IRM IV IM LDL MC MI MS NFS NYHA OAP OMI ORL PA PC PL PNN PO RAI RAS RCH "
    "RGO RHA RS RV SC SCA SEP SNG SpO2 TA TAD TAS TC TCA TDM TP TR TSH TVP TV UI VA "
    "VG VD VVP".split()
)
#: « Rubrique : valeur », valeur eventuellement vide.
RE_RUBRIQUE = re.compile(r"^\s*(?:[-•*]\s*)?[A-ZÀ-Ÿ][A-Za-zÀ-ÿ'’ ()/.-]{1,45}:(?:\s|$)")


def _est_bruit_ocr(ligne: str) -> bool:
    """
    Une ligne est-elle du charabia produit par l'OCR d'un logo ou d'une marge ?

    Réservé aux pages scannées : le texte d'une page native est exact. Une ligne
    n'est ecartee que si elle cumule une majorite de jetons implausibles ET aucun
    marqueur clinique. La ligne écartée est signalée et remplacée par `<ILLISIBLE>`.
    """
    jetons = ligne.split()
    if (not jetons or RE_CONTENU_CLINIQUE.search(ligne) or RE_CHAMP_ADMIN.search(ligne)
            or RE_ENTETE_ADMIN.match(ligne) or RE_TITRE_DOC.match(ligne)
            or RE_RUBRIQUE.match(ligne)):
        return False

    def implausible(jeton: str) -> bool:
        mot = re.sub(r"[^\wÀ-ÿ]", "", jeton)
        if not mot:
            return True
        if mot in _SIGLES or mot.lower() in _MOTS_OUTILS:
            return False
        if len(mot) <= 2 and not mot.isdigit():
            # « B. » est une initiale.
            return not re.fullmatch(r"[A-ZÀ-Ÿ]\.", jeton)
        if not mot.isalpha():
            return False
        # Un mot francais de plus de deux lettres comporte une voyelle.
        if not RE_VOYELLE.search(mot):
            return True
        # « Hneninse », « Lriimiun » : ces attaques n'existent pas en francais.
        # Le test sur les voyelles seul ne les voit pas.
        return bool(RE_ATTAQUE_IMPOSSIBLE.match(mot))

    # Ligne tres courte : on n'ecarte que si elle ne contient AUCUN mot plausible.
    # « bilatéral » seul sur sa ligne est du contenu ; « Ï » ou « — qu » non.
    if len(jetons) <= 2:
        return not any(not implausible(j) for j in jetons)

    return sum(implausible(j) for j in jetons) / len(jetons) >= 0.5


#: Marge de tolerance a gauche de l'ancre, en points, pour absorber les variations
#: d'alignement du corps de texte.
MARGE_COLONNE = 14


#: Unites de biologie systematiquement deformees par l'OCR : la lettre « l » (litre)
#: est confondue avec « I », « 1 », « J » ou « L », et « µ » avec « u ».
#:
#: On ne corrige QUE l'unite, jamais la valeur. Reparer « X250 » en « 2250 »
#: reviendrait a inventer une donnee biologique, ce qui serait bien plus grave qu'une
#: unite illisible.
#: `\b` ne suffit pas apres « /1 » ou « /e » : on borne explicitement sur une
#: ponctuation, une espace ou une fin de chaine.
_FIN_UNITE = r"(?=[\s.,;:)\]]|$)"

_UNITES_OCR = [
    (re.compile(rf"(?<=\d)(\s*)(?:U[IJl]|Ul)\s*/\s*[IlL1i]{_FIN_UNITE}"), r"\1UI/l"),
    (re.compile(rf"(?<=\d)(\s*)u\s*mol\s*/\s*[lIL1i]{_FIN_UNITE}"), r"\1µmol/l"),
    (re.compile(rf"(?<=\d)(\s*)µ\s*mol\s*/\s*[IL1i]{_FIN_UNITE}"), r"\1µmol/l"),
    (re.compile(rf"(?<=\d)(\s*)[uµ]\s*g\s*/\s*[lIL1ie]{_FIN_UNITE}"), r"\1µg/l"),
    (re.compile(rf"(?<=\d)(\s*)(m?mol)\s*/\s*[IL1i]{_FIN_UNITE}"), r"\1\2/l"),
    (re.compile(rf"(?<=\d)(\s*)([mn]?g)\s*/\s*[IL1i]{_FIN_UNITE}"), r"\1\2/l"),
    # « 7,45 G/l » lu « 7,45 GA » : le slash lui-meme a disparu.
    (re.compile(rf"(?<=\d)(\s*)G\s*(?:/\s*[IL1i]|A){_FIN_UNITE}"), r"\1G/l"),
]


def normaliser_unites(texte: str) -> str:
    """Retablir les unites de biologie deformees par la reconnaissance."""
    for motif, remplacement in _UNITES_OCR:
        texte = motif.sub(remplacement, texte)
    return texte


def _texte_hors_colonne_entete(page) -> str | None:
    """
    Relire une page en ecartant la colonne d'en-tete, par geometrie.

    Sur un courrier a en-tete, les coordonnees de l'etablissement forment une colonne
    de gauche qui descend jusqu'au milieu de la page. Elle chevauche donc verticalement
    le debut du courrier, et la reconnaissance fusionne les deux sur une meme ligne :
    « Hopital de jour 01.99.00.00.00 Cher Confrere, ». Aucun filtre textuel ne peut
    defaire cette fusion sans risquer d'effacer du contenu clinique.

    La formule d'appel sert d'ancre : tout ce qui se trouve a sa gauche, sous elle,
    appartient a l'en-tete. Retourne `None` si aucune ancre n'est trouvee, auquel cas
    l'appelant conserve l'extraction normale.
    """
    try:
        textpage = page.get_textpage_ocr(language=OCR_LANG, dpi=300, full=True)
        mots = page.get_text("words", textpage=textpage)
    except Exception as exc:  # pragma: no cover - depend de Tesseract
        logger.debug("Relecture geometrique impossible : %s", exc)
        return None

    if not mots:
        return None

    ancre = next(
        (m for m in sorted(mots, key=lambda m: (m[1], m[0])) if RE_ANCRE_APPEL.match(m[4])),
        None,
    )
    if ancre is None:
        return None

    x_min, y_min = ancre[0] - MARGE_COLONNE, ancre[1] - 5
    retenus = [m for m in mots if m[1] >= y_min and m[0] >= x_min]
    if len(retenus) < 20:
        return None

    lignes: dict[tuple[int, int], list] = {}
    for mot in retenus:
        lignes.setdefault((mot[5], mot[6]), []).append(mot)

    sortie = [
        " ".join(m[4] for m in sorted(groupe, key=lambda m: m[0]))
        for _, groupe in sorted(lignes.items(), key=lambda kv: min(m[1] for m in kv[1]))
    ]
    return "\n".join(sortie).strip()


#: Une ligne qui ne se termine pas par une ponctuation forte, et dont la suivante ne
#: commence pas par une puce ou un titre, est la coupure d'un retour a la ligne
#: physique, pas une fin de paragraphe.
RE_FIN_DE_PHRASE = re.compile(r"[.!?:;)\]»]\s*$|^\s*$")
RE_DEBUT_PARAGRAPHE = re.compile(r"^\s*(?:[-–—•*]|\d+[.)]|#{1,6}\s)")


def rejoindre_lignes(texte: str, *, preserve_scan_structure: bool = False) -> str:
    """
    Recoller les lignes coupees au milieu d'une phrase.

    L'extraction geometrique restitue les lignes PHYSIQUES du scan, alors que la
    conversion Markdown des autres pages reflue en paragraphes. Sans normalisation, un
    meme document melange deux mises en forme, et tout traitement en aval qui segmente
    en phrases — dont le modele de pseudonymisation — voit des phrases tronquees la ou
    il n'y en a pas.
    """
    sortie: list[str] = []
    for ligne in texte.splitlines():
        courante = ligne.rstrip()
        if (
            sortie
            and sortie[-1].strip()
            and courante.strip()
            and not RE_FIN_DE_PHRASE.search(sortie[-1])
            and not RE_DEBUT_PARAGRAPHE.match(courante)
            and (not preserve_scan_structure or not (
                sortie[-1].startswith(("|", ILLEGIBLE)) or courante.startswith(("|", ILLEGIBLE))
            ))
        ):
            sortie[-1] = f"{sortie[-1]} {courante.lstrip()}"
        else:
            sortie.append(courante)
    return "\n".join(sortie)


def _corps_depuis_formule(texte: str) -> str | None:
    """
    Couper le document a la formule d'appel, si elle apparait dans sa premiere moitie.

    Sur un courrier medical scanne, l'en-tete pre-imprime de l'etablissement — services,
    praticiens, telephones — est OCRise en desordre et se retrouve fusionne avec le
    debut du texte. La formule d'appel est le seul repere fiable du debut du contenu,
    et elle n'est presque jamais en debut de ligne apres reconnaissance.
    """
    limite = max(400, len(texte) // 2)
    trouve = RE_FORMULE_APPEL.search(texte[:limite])
    return texte[trouve.start():] if trouve else None


#: Champs de métadonnées susceptibles de contenir un nom de patient ou de praticien.
#: Ils survivent à toute extraction de texte et sont invisibles à la lecture : c'est
#: la fuite la plus facile à oublier.
METADATA_FIELDS = ("author", "title", "subject", "keywords", "creator", "producer")


@dataclass
class ExtractionResult:
    """Résultat d'extraction d'un PDF."""

    markdown: str
    body: str
    sections: dict[str, str] = field(default_factory=dict)
    pages: int = 0
    ocr_used: bool = False
    removed_lines: list[str] = field(default_factory=list)
    #: Métadonnées non vides du PDF source, pour signalement.
    metadata: dict[str, str] = field(default_factory=dict)
    #: Champs de métadonnées où une entité identifiante a été repérée.
    metadata_phi: list[str] = field(default_factory=list)
    #: Nombre d'annotations et de champs de formulaire dont le texte a été récupéré.
    annotations: int = 0
    #: Passages probablement mal reconnus, a verifier par le relecteur.
    suspicions: list = field(default_factory=list)
    illegible_lines: int = 0
    #: Lignes du texte complet que le corps du compte rendu ne reprend pas.
    outside_body: list[str] = field(default_factory=list)

    def removed_for(self, body_only: bool) -> list[str]:
        """Lignes absentes de la sortie : retraits, plus hors-corps si seul le corps sort."""
        return self.removed_lines + (self.outside_body if body_only else [])

    @property
    def text(self) -> str:
        """Alias historique vers le Markdown complet."""
        return self.markdown

    @property
    def source_has_phi_metadata(self) -> bool:
        """Le PDF d'origine porte-t-il des identifiants dans ses métadonnées ?"""
        return bool(self.metadata_phi)


def _read_metadata(doc) -> dict[str, str]:
    """Relever les métadonnées non vides du document."""
    raw = doc.metadata or {}
    return {
        key: str(value).strip()
        for key, value in raw.items()
        if key in METADATA_FIELDS and value and str(value).strip()
    }


def _read_annotations(doc) -> tuple[str, int]:
    """
    Récupérer le texte des annotations et des champs de formulaire.

    Ces contenus n'apparaissent pas dans le flux de texte des pages : les ignorer
    reviendrait à laisser du contenu clinique — ou identifiant — hors du traitement.
    """
    chunks: list[str] = []
    count = 0
    for page in doc:
        try:
            for annot in page.annots() or []:
                info = annot.info or {}
                for key in ("content", "title", "subject"):
                    value = (info.get(key) or "").strip()
                    if value:
                        chunks.append(value)
                        count += 1
        except Exception:  # pragma: no cover - PDF exotique
            continue
        try:
            for widget in page.widgets() or []:
                value = (getattr(widget, "field_value", "") or "").strip()
                if value:
                    chunks.append(f"{getattr(widget, 'field_name', '')}: {value}".strip(": "))
                    count += 1
        except Exception:  # pragma: no cover
            continue
    return "\n".join(chunks), count


#: Titres de section reconnaissables au fil du texte, pour restaurer les frontières
#: quand le convertisseur a fusionné les lignes d'une page en un seul paragraphe.
_RE_TITRE_INLINE = re.compile(
    r"(?<!\n)[ \t]*(?=(?:" + "|".join(SECTION_TITLES.values()) + r")\s*:)",
    re.IGNORECASE,
)

#: Idem pour la formule de politesse, qui marque la fin du contenu clinique.
_RE_CLOTURE_INLINE = re.compile(
    r"(?<!\n)[ \t]*(?=(?:"
    r"(?:bien\s+)?confraternellement|(?:bien\s+)?cordialement|"
    r"veuillez\s+(?:agr[ée]er|croire|recevoir)|"
    r"restant\s+[àa]\s+votre\s+disposition|"
    r"salutations\s+(?:distingu[ée]es|confraternelles)"
    r"))",
    re.IGNORECASE,
)


def _restore_line_breaks(text: str) -> str:
    """
    Réinsérer un saut de ligne devant les titres de section et la formule de politesse.

    `pymupdf4llm` refond fréquemment une page en un unique paragraphe. Sans cette
    normalisation, la segmentation en sections et la coupe avant signature — toutes
    deux fondées sur les lignes — ne trouveraient rien sur un CR réel.
    """
    text = _RE_TITRE_INLINE.sub("\n", text)
    return _RE_CLOTURE_INLINE.sub("\n", text)


def _normalise(line: str) -> str:
    """Normaliser une ligne pour comparer les en-têtes d'une page à l'autre."""
    out = line.strip().lower()
    out = re.sub(r"#+|\*+|_+|\|", " ", out)
    out = re.sub(r"\d+", "#", out)
    return re.sub(r"\s+", " ", out).strip()


def _open_document(pdf_path: Path):
    try:
        import pymupdf
    except ImportError:  # pragma: no cover
        import fitz as pymupdf  # type: ignore

    try:
        doc = pymupdf.open(str(pdf_path))
    except Exception as exc:
        raise CorruptedPdfError(
            f"« {pdf_path.name} » n'est pas un PDF exploitable : {exc}"
        ) from exc

    if doc.needs_pass:
        doc.close()
        raise EncryptedPdfError(
            f"« {pdf_path.name} » est protégé par mot de passe. "
            "Retirez la protection avant traitement."
        )
    if doc.page_count == 0:
        doc.close()
        raise CorruptedPdfError(f"« {pdf_path.name} » ne contient aucune page.")
    if doc.page_count > MAX_PAGES:
        count = doc.page_count
        doc.close()
        raise ExtractionError(
            f"« {pdf_path.name} » compte {count} pages (maximum {MAX_PAGES})."
        )
    return doc


def _page_texts(doc, pdf_name: str) -> tuple[list[str], bool, set[int]]:
    """
    Extraire le Markdown page par page, avec bascule OCR si la couche texte manque.

    `page_chunks=True` est nécessaire pour raisonner par page : c'est ce qui permet
    de repérer les en-têtes et pieds récurrents.
    """
    import pymupdf4llm

    # Mesurer la couche texte AVANT la conversion : `to_markdown` océrise lui-même les
    # pages qui n'en ont pas et **écrit le résultat dans le document en mémoire**. Pris
    # après, ce relevé verrait le texte reconnu et conclurait à tort qu'il était natif.
    lengths = [len(page.get_text().strip()) for page in doc]
    scan_pages = {index for index, length in enumerate(lengths) if length == 0}
    native_pages = [index for index in range(len(lengths)) if index not in scan_pages]
    markdown_pages = native_pages
    native_chars = sum(lengths)

    try:
        chunks = pymupdf4llm.to_markdown(
            doc,
            page_chunks=True,
            table_strategy="lines_strict",
            show_progress=False,
            ignore_images=True,
            ignore_graphics=True,
            # `pymupdf4llm` océrise en anglais par défaut. Sur un compte rendu
            # français, cela détruit les accents : « très » devient « trés »,
            # « hôpital » devient « hépital », « à 60 % » devient « 460 % ».
            # Forcer le français fait gagner plus de six points de fidélité.
            ocr_language=OCR_LANG,
            **({"pages": markdown_pages} if scan_pages else {}),
        ) if markdown_pages else []
    except Exception as exc:
        raise ExtractionError(f"Échec de la conversion Markdown de « {pdf_name} » : {exc}") from exc

    markdown_texts = [
        RE_HTML_RESIDUEL.sub(" ", RE_TEXTE_IMAGE.sub(" ", chunk.get("text") or ""))
        for chunk in chunks
    ]
    texts = [""] * len(lengths)
    for index, value in zip(markdown_pages, markdown_texts, strict=True):
        texts[index] = value
    for index in sorted(scan_pages):
        texts[index] = ocr_scan_page(doc[index])
    useful = sum(len(texts[index].strip()) for index in native_pages)

    # `pymupdf4llm` océrise lui-même les pages sans couche texte quand Tesseract est
    # disponible. Sans ce constat, `ocr_used` resterait faux sur un document
    # entièrement scanné, et l'utilisateur ne saurait pas que le texte provient d'une
    # reconnaissance de caractères — donc qu'il peut comporter des erreurs de lecture.
    ocr_used = any(texts[index].strip() for index in scan_pages)
    ocr_used = ocr_used or (native_chars < MIN_CHARS_PER_PAGE and useful > native_chars)

    if native_pages and useful < MIN_CHARS_PER_PAGE * len(native_pages):
        logger.info("Couche texte insuffisante (%d caractères) : bascule OCR", useful)
        ocr_texts: list[str] = []
        for index, page in enumerate(doc):
            existing = texts[index] if index < len(texts) else ""
            if index in scan_pages or len(existing.strip()) >= MIN_CHARS_PER_PAGE:
                ocr_texts.append(existing)
                continue
            recovered = ocr_page(page)
            ocr_used = ocr_used or bool(recovered.strip())
            ocr_texts.append(recovered if recovered.strip() else existing)
        texts = ocr_texts

    # Sur la page portant la formule d'appel, une relecture geometrique retire la
    # colonne d'en-tete que la conversion fusionne avec le debut du courrier.
    for index, page in enumerate(doc):
        # Une couche texte native est exacte : la remplacer par une relecture OCR
        # rognee perdrait du texte.
        if index in scan_pages or index >= len(texts) or lengths[index] >= MIN_CHARS_PER_PAGE:
            continue
        if not RE_FORMULE_APPEL.search(texts[index]):
            continue
        propre = _texte_hors_colonne_entete(page)
        if propre and len(propre) < len(texts[index]):
            logger.info(
                "Colonne d'en-tete ecartee page %d (%d -> %d caracteres)",
                index + 1, len(texts[index]), len(propre),
            )
            texts[index] = propre

    if sum(len(t.strip()) for t in texts) < MIN_CHARS_PER_PAGE:
        raise ScannedPdfError(
            f"Aucun texte exploitable dans « {pdf_name} ». Le document est probablement "
            "scanné et l'OCR n'a rien produit (Tesseract absent, ou données de langue "
            "françaises manquantes). Un résultat vide serait trompeur : il afficherait "
            "« 0 PHI détecté » sur un document qui en contient."
        )

    return texts, ocr_used, scan_pages


#: Identifiants qui signent un bandeau (patient ou etablissement) et pas une phrase
#: clinique. Les dates et les noms seuls n'en font pas partie.
_LABELS_BANDEAU = frozenset(
    {"ADRESSE", "CODE_POSTAL", "DATE_NAISSANCE", "FINESS", "HOPITAL", "IPP", "MAIL",
     "NDA", "SECU", "TEL", "URL"}
)


def _est_bandeau(line: str) -> bool:
    """Sans indice clair, une ligne répétée est du contenu : on garde toutes ses copies."""
    from medanonymize.phi_rules import find_phi

    if RE_ENTETE_ADMIN.match(line) or RE_CHAMP_ADMIN.search(line):
        return True
    return any(span.label in _LABELS_BANDEAU for span in find_phi(line))


def _copy_key(line: str) -> str:
    """Comparer des copies : les chiffres comptent, « TA 12/8 » n'est pas « TA 16/10 »."""
    return re.sub(r"\s+", " ", re.sub(r"#+|\*+|_+|\|", " ", line)).strip().lower()


def _repeated_lines(pages: list[list[str]]) -> dict[str, int]:
    """
    Identifier les bandeaux d'en-tête ou de pied répétés d'une page à l'autre.

    Retourne, pour chacun, la page qui garde son exemplaire : la première pour un
    en-tête, la dernière pour un pied. Un exemplaire reste donc toujours.
    """
    if len(pages) < REPEAT_THRESHOLD:
        return {}

    seen: dict[str, set[int]] = {}
    lines_by_key: dict[str, str] = {}
    footers: set[str] = set()
    for index, page in enumerate(pages):
        lines = [line for line in page if line.strip()]
        for position, line in enumerate(lines):
            # Seules les bordures de page peuvent être en-tête ou pied.
            from_end = len(lines) - 1 - position
            if position >= 6 and from_end >= 6:
                continue
            key = _copy_key(line)
            if len(key) < 3:
                continue
            seen.setdefault(key, set()).add(index)
            lines_by_key[key] = line
            if from_end < position:
                footers.add(key)

    return {key: max(idx) if key in footers else min(idx)
            for key, idx in seen.items()
            if len(idx) >= REPEAT_THRESHOLD and _est_bandeau(lines_by_key[key])}


#: Nombre maximal de mots retirés comme début ou fin commune à toutes les pages.
MAX_COMMON_WORDS = 40

#: En deçà, le début commun est trop court pour être un en-tête (« Le patient »).
MIN_COMMON_WORDS = 4


def _banner_chunk(text: str, cut: int, *, head: bool) -> bool:
    """
    Le début (ou la fin) de page coupé à `cut` n'est-il fait que d'un bandeau ?

    Chaque ligne entière retirée doit être un bandeau. Une ligne coupée en deux
    (`pymupdf4llm` fusionne l'en-tête et le contenu) ne l'est qu'au bord exact d'un
    identifiant : « Pas de » ne doit jamais être séparé de la suite de sa phrase.
    """
    from medanonymize.phi_rules import find_phi

    begin = text.rfind("\n", 0, cut) + 1
    finish = text.find("\n", cut)
    finish = len(text) if finish < 0 else finish
    line, offset = text[begin:finish], cut - begin
    whole = text[:begin] if head else text[finish:]
    if not all(_est_bandeau(x) for x in whole.splitlines() if x.strip()):
        return False
    part = line[:offset] if head else line[offset:]
    rest = line[offset:] if head else line[:offset]
    if not part.strip():
        return True
    if not rest.strip():
        return _est_bandeau(part)
    spans = [x for x in find_phi(line) if x.label in _LABELS_BANDEAU | {"VILLE"}]
    edges = {x.end if head else x.start for x in spans}
    return offset in edges and _est_bandeau(part)


def _strip_common_affixes(pages: list[str]) -> tuple[list[str], list[str]]:
    """
    Ne garder qu'un exemplaire du bandeau commun à toutes les pages.

    Le bandeau (identité du patient, coordonnées du service) reste en tête de la
    première page et le pied en fin de dernière page : les identifiants qu'ils
    portent restent dans le texte, donc détectés et masqués. La comparaison se fait
    mot à mot car `pymupdf4llm` fusionne souvent le bandeau avec le contenu. Les
    mots doivent être identiques, chiffres compris.
    """
    if len(pages) < REPEAT_THRESHOLD:
        return pages, []
    tokens = [list(re.finditer(r"\S+", page)) for page in pages]
    if any(not found for found in tokens):
        return pages, []

    def common(step: int) -> int:
        order = slice(None, None, step)
        columns = zip(*(found[order][:MAX_COMMON_WORDS] for found in tokens), strict=False)
        count = 0
        for column in columns:
            if len({match.group(0).casefold() for match in column}) != 1:
                break
            count += 1
        return count

    def longest(step: int) -> int:
        for count in range(common(step), MIN_COMMON_WORDS - 1, -1):
            if all(
                _banner_chunk(page, found[count - 1].end(), head=True) if step == 1
                else _banner_chunk(page, found[-count].start(), head=False)
                for page, found in zip(pages, tokens, strict=True)
            ):
                return count
        return 0

    head, tail = longest(1), longest(-1)
    removed: list[str] = []
    trimmed: list[str] = []
    for index, (page, found) in enumerate(zip(pages, tokens, strict=True)):
        start, end = 0, len(page)
        if head and index:
            start = found[head - 1].end()
            removed.append(" ".join(match.group(0) for match in found[:head]))
        if tail and index < len(pages) - 1:
            end = max(start, found[-tail].start())
            removed.append(" ".join(match.group(0) for match in found[-tail:]))
        trimmed.append(page[start:end].strip())
    return trimmed, removed


def _strip_pagination(line: str, number: int, total: int, edge: bool) -> tuple[str, list[str]]:
    """Retirer la pagination que le numéro et le nombre de pages confirment."""
    whole = RE_PAGINATION.match(line)
    if whole:
        page = int(whole["page"])
        if whole["word"]:
            paginated = True
        elif whole["total"]:
            # « 2/6 » est un souffle, sauf si la page et le total concordent.
            paginated = edge and page == number and int(whole["total"]) == total
        else:
            text = line.strip()
            paginated = page == number and text.startswith("-") and text.endswith("-")
        if paginated:
            return "", [line.strip()]
    removed: list[str] = []

    def drop(match: re.Match[str]) -> str:
        expected = total if match["total"] else number
        if int(match["total"] or match["page"]) != expected:
            return match.group(0)
        removed.append(match.group(0).strip())
        return ""

    return RE_PAGINATION_INLINE.sub(drop, line), removed


def _strip_noise(
    pages: list[str], *, first: int = 1, total: int | None = None
) -> tuple[str, list[str]]:
    """
    Retirer la pagination, les copies de bandeaux et les mentions légales.

    Le texte d'une page native est exact : aucun filtre de bruit OCR ici.
    """
    total = total or len(pages)
    removed: list[str] = []
    page_lines: list[list[str]] = []
    for index, page in enumerate(pages):
        lines = _restore_line_breaks(page).splitlines()
        filled = [position for position, line in enumerate(lines) if line.strip()]
        edges = {filled[0], filled[-1]} if filled else set()
        kept: list[str] = []
        for position, line in enumerate(lines):
            line, dropped = _strip_pagination(line, first + index, total, position in edges)
            removed.extend(dropped)
            if not dropped or line.strip():
                kept.append(line)
        page_lines.append(kept)

    texts, common = _strip_common_affixes(["\n".join(lines).strip() for lines in page_lines])
    removed.extend(common)
    page_lines = [text.splitlines() for text in texts]

    repeated = _repeated_lines(page_lines)
    kept_pages: list[str] = []
    kept_copies: set[str] = set()
    for index, lines in enumerate(page_lines):
        kept = []
        for line in lines:
            key = _copy_key(line)
            if key in repeated and not RE_TITRE_DOC.match(line):
                if repeated[key] != index or key in kept_copies:
                    removed.append(line.strip())
                    continue
                kept_copies.add(key)
            if RE_MENTION_LEGALE.search(line) and len(line) < 200:
                removed.append(line.strip())
                continue
            kept.append(line)
        kept_pages.append("\n".join(kept))

    merged = "\n\n".join(p.strip() for p in kept_pages if p.strip())
    return re.sub(r"\n{3,}", "\n\n", merged).strip(), removed


def _clean_scan_pages(pages: list[str], scan_pages: set[int]) -> tuple[str, list[str], int]:
    kept = []
    removed = []
    illegible = 0
    for index, page in enumerate(pages):
        if index not in scan_pages:
            native, native_removed = _strip_noise([page], first=index + 1, total=len(pages))
            kept.append(rejoindre_lignes(native))
            removed.extend(native_removed)
            continue
        lines = []
        for line in rejoindre_lignes(page, preserve_scan_structure=True).splitlines():
            if not line.startswith("|") and _est_bruit_ocr(line):
                removed.append(line.strip())
                lines.append(ILLEGIBLE)
                illegible += 1
            else:
                lines.append(line)
        kept.append("\n".join(lines).strip())
    return "\n\n".join(page for page in kept if page), removed, illegible


def _body_bounds(lines: list[str]) -> tuple[int, int]:
    """
    Délimiter le contenu clinique : après le bloc administratif, avant la signature.
    """
    start = 0
    for index, line in enumerate(lines[:40]):
        if RE_ENTETE_ADMIN.match(line) or RE_TITRE_DOC.match(line):
            start = index + 1
        elif line.strip() and start:
            # Ligne substantielle juste après l'en-tête : le corps commence ici.
            break

    while start < len(lines) and not lines[start].strip():
        start += 1

    end = len(lines)
    for index in range(len(lines) - 1, max(start, len(lines) - 25) - 1, -1):
        if RE_CLOTURE.match(lines[index]):
            end = index
    return start, end


def _split_sections(body: str) -> dict[str, str]:
    """Découper le corps par titres de section canoniques."""
    compiled = {
        name: re.compile(rf"^{pattern}$", re.IGNORECASE)
        for name, pattern in SECTION_TITLES.items()
    }
    inline = {
        name: re.compile(rf"^\s*(?:#{{1,6}}\s*)?(?:\*{{0,2}})\s*(?:{pattern})\s*(?:\*{{0,2}})\s*:\s*(.*)$", re.IGNORECASE)
        for name, pattern in SECTION_TITLES.items()
    }

    sections: dict[str, list[str]] = {}
    current: str | None = None

    for line in body.splitlines():
        matched = False
        for name, regex in inline.items():
            hit = regex.match(line)
            if hit:
                current = name
                sections.setdefault(current, [])
                if hit.group(1).strip():
                    sections[current].append(hit.group(1).strip())
                matched = True
                break
        if matched:
            continue

        title_hit = _RE_TITLE_LINE.match(line)
        if title_hit:
            candidate = re.sub(r"\s+", " ", title_hit.group("title")).strip()
            for name, regex in compiled.items():
                if regex.match(candidate):
                    current = name
                    sections.setdefault(current, [])
                    matched = True
                    break
        if matched:
            continue

        if current:
            sections[current].append(line)

    return {
        name: re.sub(r"\n{3,}", "\n\n", "\n".join(chunk).strip())
        for name, chunk in sections.items()
        if "".join(chunk).strip()
    }


def extract(pdf_path: str | Path) -> ExtractionResult:
    """Extraire le Markdown complet, le corps du CR et ses sections."""
    path = Path(pdf_path)
    if not path.is_file():
        raise FileNotFoundError(f"Le fichier PDF spécifié n'existe pas : {path.resolve()}")

    document_id = hashlib.sha256(bytes(path.absolute())).hexdigest()[:10]
    logger.info("Extraction du contenu PDF : %s", document_id)
    doc = _open_document(path)
    try:
        pages, ocr_used, scan_pages = _page_texts(doc, path.name)
        page_count = doc.page_count
        metadata = _read_metadata(doc)
        annot_text, annot_count = _read_annotations(doc)
    finally:
        doc.close()

    if ocr_used:
        pages = [normaliser_unites(p) for p in pages]

    illegible_lines = 0
    if scan_pages:
        cleaned, removed, illegible_lines = _clean_scan_pages(pages, scan_pages)
    else:
        cleaned, removed = _strip_noise(pages)
    lines = cleaned.splitlines()
    start, end = _body_bounds(lines)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines[start:end]).strip())

    # La formule d'appel prime sur l'heuristique de lignes : c'est le repere le plus
    # fiable du debut d'un courrier, et elle survit mieux a l'OCR qu'une mise en page.
    depuis_formule = _corps_depuis_formule(cleaned)
    if depuis_formule and len(depuis_formule) < len(body):
        lignes = depuis_formule.splitlines()
        _, fin = _body_bounds(lignes)
        body = "\n".join(lignes[:fin]).strip()

    position = cleaned.find(body)
    after = cleaned[position + len(body):] if position >= 0 else ""
    if RE_FORMULE_POLITESSE.match(after):
        body = RE_CLOTURE_ORPHELINE.sub("", body).strip()
    position = cleaned.find(body)
    outside_body = [] if not body or position < 0 else [
        line.strip()
        for part in (cleaned[:position], cleaned[position + len(body):])
        for line in part.splitlines()
        if line.strip() and line.strip() != ILLEGIBLE
    ]
    # Uniformiser la mise en forme : des paragraphes, jamais de coupure en milieu de
    # phrase, quelle que soit la page d'origine.
    body = rejoindre_lignes(body, preserve_scan_structure=bool(scan_pages))
    cleaned = rejoindre_lignes(cleaned, preserve_scan_structure=bool(scan_pages))

    if not body.strip():
        body = cleaned

    # Le texte des annotations rejoint le corps pour être pseudonymisé comme le reste.
    if annot_text.strip():
        body = f"{body}\n\n{annot_text}".strip()
        cleaned = f"{cleaned}\n\n{annot_text}".strip()

    metadata_phi = _metadata_with_phi(metadata)
    if metadata_phi:
        logger.warning(
            "Le PDF source porte des identifiants dans ses métadonnées (%s). "
            "Le fichier .pdf d'origine reste à protéger : seul le texte extrait est "
            "pseudonymisé.",
            ", ".join(metadata_phi),
        )

    return ExtractionResult(
        markdown=cleaned,
        body=body,
        sections=_split_sections(body),
        pages=page_count,
        ocr_used=ocr_used,
        removed_lines=removed,
        metadata=metadata,
        metadata_phi=metadata_phi,
        annotations=annot_count,
        illegible_lines=illegible_lines,
        outside_body=outside_body,
        # Ne signaler que sur un document ocerise : sur un PDF natif le texte est exact.
        suspicions=detecter_suspicions(body) if ocr_used else [],
    )


def _metadata_with_phi(metadata: dict[str, str]) -> list[str]:
    """Repérer les champs de métadonnées contenant une entité identifiante."""
    from medanonymize.phi_rules import find_phi

    flagged: list[str] = []
    for field_name, value in metadata.items():
        # `Producer` et `Creator` nomment le logiciel, pas une personne : on ne les
        # signale que si un identifiant fort y apparaît.
        labels = {span.label for span in find_phi(value)}
        if field_name in ("producer", "creator"):
            labels &= {"NOM", "SECU", "IPP", "NDA", "MAIL", "TEL"}
        if labels:
            flagged.append(field_name)
    return flagged


def extract_text(pdf_path: str | Path) -> str:
    """Extraire le Markdown nettoyé (API conservée depuis la version 1)."""
    return extract(pdf_path).markdown
