"""Benchveil: privacy-first, verifiable benchmark bundles."""

from .compare import Comparison, compare_runs
from .core import BundleManifest, CaseResult, Policy, Run, case_id, redact

__all__ = ["BundleManifest", "CaseResult", "Comparison", "Policy", "Run", "case_id", "compare_runs", "redact"]
__version__ = "0.1.0"
