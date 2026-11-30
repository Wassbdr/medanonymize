"""
MedAnonymize — extraction et pseudonymisation locale de comptes rendus médicaux (PDF).

Exécution 100 % locale : aucune donnée de santé ne quitte le poste.
"""

import os

os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
try:
    import onnxruntime

    onnxruntime.disable_telemetry_events()
except (ImportError, AttributeError, OSError, RuntimeError):
    pass

from medanonymize.errors import (  # noqa: E402
    CorruptedPdfError,
    EncryptedPdfError,
    ExtractionError,
    ModelUnavailableError,
    ScannedPdfError,
)
from medanonymize.extraction import ExtractionResult, extract, extract_text  # noqa: E402
from medanonymize.pipeline import (  # noqa: E402
    PHI_TAGS,
    anonymize_text,
    build_nlp_pipeline,
    count_phi,
    process_pdf_pipeline,
)

__version__ = "3.1.0"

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
