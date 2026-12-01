"""Deterministic hard-set inputs for the local French de-identification benchmark."""

from .generator import Report, generate
from .render import render_pdf, scan

__all__ = ["Report", "generate", "render_pdf", "scan"]
