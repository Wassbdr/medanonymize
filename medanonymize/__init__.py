"""
MedAnonymize — extraction et pseudonymisation locale de comptes rendus médicaux (PDF).

Exécution 100 % locale : aucune donnée de santé ne quitte le poste.
"""

from medanonymize.errors import (
    CorruptedPdfError,
    EncryptedPdfError,
    ExtractionError,
    ModelUnavailableError,
    ScannedPdfError,
)
from medanonymize.extraction import ExtractionResult, extract, extract_text
from medanonymize.pipeline import (
    PHI_TAGS,
    anonymize_text,
    build_nlp_pipeline,
    count_phi,
    process_pdf_pipeline,
)

__version__ = "2.1.0"

__all__ = [
    "PHI_TAGS",
    "CorruptedPdfError",
    "EncryptedPdfError",
    "ExtractionError",
    "ExtractionResult",
    "ModelUnavailableError",
    "ScannedPdfError",
    "anonymize_text",
    "build_nlp_pipeline",
    "count_phi",
    "extract",
    "extract_text",
    "process_pdf_pipeline",
]
