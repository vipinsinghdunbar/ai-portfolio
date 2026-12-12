"""Synthetic partner data generator (P1-D2). Every output is marked SYNTHETIC."""

from onboarding.synthetic.model import CanonicalInvoice, Line, Party, generate_invoices
from onboarding.synthetic.templates import TEMPLATES, LayoutTemplate, render

__all__ = [
    "TEMPLATES",
    "CanonicalInvoice",
    "LayoutTemplate",
    "Line",
    "Party",
    "generate_invoices",
    "render",
]
