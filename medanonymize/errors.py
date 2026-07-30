"""Erreurs métier du pipeline — toutes explicites, jamais silencieuses."""


class MedAnonymizeError(Exception):
    """Base de toutes les erreurs du pipeline."""


class ExtractionError(MedAnonymizeError):
    """Échec générique d'extraction du PDF."""


class EncryptedPdfError(ExtractionError):
    """Le PDF est protégé par mot de passe et ne peut pas être lu."""


class CorruptedPdfError(ExtractionError):
    """Le fichier n'est pas un PDF exploitable."""


class ScannedPdfError(ExtractionError):
    """
    Le PDF ne contient pas de couche texte (document scanné) et l'OCR n'a rien produit.

    Cette erreur existe pour ne JAMAIS retourner un document vide : un texte vide
    donnerait « 0 PHI détecté », soit un faux sentiment de sécurité.
    """


class ModelUnavailableError(MedAnonymizeError):
    """
    Le modèle de pseudonymisation est introuvable.

    On échoue plutôt que de retomber silencieusement sur les seules règles : la
    dégradation muette du rappel est un risque de fuite de PHI.
    """
