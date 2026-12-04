"""Backward-compatible classifier facade.

The implementation lives in hybrid_classifier.py. This module keeps the
originally planned import path working without duplicating logic.
"""

from .hybrid_classifier import (  # noqa: F401
    classify_process,
    classify_processes,
    split_by_classification,
)

__all__ = [
    "classify_process",
    "classify_processes",
    "split_by_classification",
]
