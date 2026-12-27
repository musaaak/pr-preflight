from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


def _clean(value: Any) -> Any:
    if isinstance(value, list):
        return [_clean(item) for item in value]
    if isinstance(value, dict):
        return {key: _clean(item) for key, item in value.items()}
    if hasattr(value, "to_dict"):
        return value.to_dict()
    return value


@dataclass(slots=True)
class Evidence:
    file: str
    line: int
    snippet: str

    def to_dict(self) -> dict[str, Any]:
        return {"file": self.file, "line": self.line, "snippet": self.snippet}


@dataclass(slots=True)
class Finding:
    check: str
    status: str
    summary: str
    evidence: list[Evidence] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "check": self.check,
            "status": self.status,
            "summary": self.summary,
            "evidence": [_clean(item) for item in self.evidence],
            "details": _clean(self.details),
        }


@dataclass(slots=True)
class IssueStatus:
    number: int
    title: str
    state: str
    labels: list[str] = field(default_factory=list)
    assignees: list[str] = field(default_factory=list)
    competing_prs: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "title": self.title,
            "state": self.state,
            "labels": list(self.labels),
            "assignees": list(self.assignees),
            "competing_prs": _clean(self.competing_prs),
        }


@dataclass(slots=True)
class RepoMeta:
    name: str
    url: str
    is_local: bool
    license_spdx: str | None = None
    osi_approved: bool | None = None
    archived: bool | None = None
    stars: int | None = None
    created_at: str | None = None
    default_branch: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "url": self.url,
            "is_local": self.is_local,
            "license_spdx": self.license_spdx,
            "osi_approved": self.osi_approved,
            "archived": self.archived,
            "stars": self.stars,
            "created_at": self.created_at,
            "default_branch": self.default_branch,
        }


@dataclass(slots=True)
class PreflightReport:
    target: str
    verdict: str
    exit_code: int
    repo: RepoMeta
    findings: list[Finding] = field(default_factory=list)
    issue: IssueStatus | None = None
    files_scanned: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "verdict": self.verdict,
            "exit_code": self.exit_code,
            "repo": self.repo.to_dict(),
            "findings": [_clean(finding) for finding in self.findings],
            "issue": self.issue.to_dict() if self.issue else None,
            "files_scanned": list(self.files_scanned),
            "warnings": list(self.warnings),
        }
