"""pr-preflight: check a repository before opening a pull request."""

from .models import (
    Evidence,
    Finding,
    IssueStatus,
    PreflightReport,
    RepoMeta,
)
from .rules import analyze_all

__all__ = [
    "Evidence",
    "Finding",
    "IssueStatus",
    "PreflightReport",
    "RepoMeta",
    "analyze_all",
    "__version__",
]

__version__ = "0.1.0"
