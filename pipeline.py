#!/usr/bin/env python3
"""
Point d'entrée de compatibilité — l'implémentation vit désormais dans `medanonymize/`.

    python -m medanonymize.pipeline --pdf document.pdf
"""

from medanonymize.errors import (  # noqa: F401
    CorruptedPdfError,
    EncryptedPdfError,
    ExtractionError,
    ModelUnavailableError,
    ScannedPdfError,
)
from medanonymize.extraction import ExtractionResult, extract, extract_text  # noqa: F401
from medanonymize.pipeline import (  # noqa: F401
    PHI_TAGS,
    anonymize_text,
    build_nlp_pipeline,
    count_phi,
    find_all_phi,
    main,
    process_pdf_detailed,
    process_pdf_pipeline,
)

__all__ = [
    "PHI_TAGS",
    "ExtractionResult",
    "anonymize_text",
    "build_nlp_pipeline",
    "count_phi",
    "extract",
    "extract_text",
    "find_all_phi",
    "process_pdf_detailed",
    "process_pdf_pipeline",
]

if __name__ == "__main__":
    import sys

    sys.exit(main())
