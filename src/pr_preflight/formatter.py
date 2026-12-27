from __future__ import annotations

import json

from .models import PreflightReport


_STATUS_ICON = {
    "pass": "PASS",
    "warn": "WARN",
    "fail": "FAIL",
    "info": "INFO",
}


def _status_label(status: str) -> str:
    return _STATUS_ICON.get(status.lower(), status.upper())


def format_text(report: PreflightReport) -> str:
    lines: list[str] = []
    lines.append("pr-preflight report")
    lines.append("=" * 72)
    lines.append(f"Target:  {report.target}")
    lines.append(f"Verdict: {report.verdict} (exit {report.exit_code})")
    lines.append("")
    lines.append("Repository")
    lines.append("-" * 72)
    lines.append(f"Name:      {report.repo.name}")
    lines.append(f"URL/Path:  {report.repo.url}")
    lines.append(f"Local:     {'yes' if report.repo.is_local else 'no'}")
    lines.append(f"License:   {report.repo.license_spdx or 'unknown'}")
    if report.repo.archived is not None:
        lines.append(f"Archived:  {'yes' if report.repo.archived else 'no'}")
    if report.repo.stars is not None:
        lines.append(f"Stars:     {report.repo.stars}")
    if report.repo.default_branch:
        lines.append(f"Default:   {report.repo.default_branch}")

    if report.issue is not None:
        lines.append("")
        lines.append("Issue")
        lines.append("-" * 72)
        lines.append(f"Number:    #{report.issue.number}")
        lines.append(f"Title:     {report.issue.title}")
        lines.append(f"State:     {report.issue.state}")
        lines.append(
            "Labels:    " + (", ".join(report.issue.labels) if report.issue.labels else "(none)")
        )
        lines.append(
            "Assignees: " + (", ".join(report.issue.assignees) if report.issue.assignees else "(none)")
        )
        if report.issue.competing_prs:
            refs = []
            for pr in report.issue.competing_prs:
                num = pr.get("number")
                title = pr.get("title")
                if num is None:
                    continue
                refs.append(f"#{num}" + (f" {title}" if title else ""))
            lines.append("Competing: " + (", ".join(refs) if refs else "(none)"))
        else:
            lines.append("Competing: (none)")

    lines.append("")
    lines.append("Checks")
    lines.append("-" * 72)
    for finding in report.findings:
        label = _status_label(finding.status)
        lines.append(f"[{label}] {finding.check}: {finding.summary}")
        if finding.evidence:
            for ev in finding.evidence:
                lines.append(f"  - {ev.file}:{ev.line}: {ev.snippet}")
        else:
            lines.append("  - evidence: (none)")
        for key, value in finding.details.items():
            if key in {"scanned_files"}:
                continue
            if value is None or value == [] or value == {}:
                continue
            lines.append(f"  - {key}: {value}")

    if report.warnings:
        lines.append("")
        lines.append("Warnings")
        lines.append("-" * 72)
        for warning in report.warnings:
            lines.append(f"- {warning}")

    lines.append("")
    lines.append(f"Files scanned: {len(report.files_scanned)}")
    return "\n".join(lines) + "\n"


def format_json(report: PreflightReport) -> str:
    return json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n"


def format_markdown(report: PreflightReport) -> str:
    lines: list[str] = []
    lines.append("# pr-preflight report")
    lines.append("")
    lines.append(f"- **Target:** `{report.target}`")
    lines.append(f"- **Verdict:** **{report.verdict}** (exit `{report.exit_code}`)")
    lines.append(f"- **Repository:** {report.repo.name}")
    lines.append(f"- **License:** `{report.repo.license_spdx or 'unknown'}`")
    if report.repo.archived is not None:
        lines.append(f"- **Archived:** {'yes' if report.repo.archived else 'no'}")
    if report.issue is not None:
        lines.append(
            f"- **Issue:** #{report.issue.number} ({report.issue.state}) - {report.issue.title}"
        )
        labels = ", ".join(f"`{label}`" for label in report.issue.labels) if report.issue.labels else "(none)"
        lines.append(f"- **Issue labels:** {labels}")
        if report.issue.competing_prs:
            refs = ", ".join(
                f"#{pr.get('number')}" for pr in report.issue.competing_prs if pr.get("number") is not None
            )
            lines.append(f"- **Competing PRs:** {refs or '(none)'}")
    lines.append("")
    lines.append("## Checks")
    lines.append("")
    for finding in report.findings:
        box = "[x]" if finding.status == "pass" else "[ ]"
        lines.append(f"- {box} **{finding.check}** ({finding.status}): {finding.summary}")
        for ev in finding.evidence:
            lines.append(f"  - `{ev.file}:{ev.line}` {ev.snippet}")
    if report.warnings:
        lines.append("")
        lines.append("## Warnings")
        lines.append("")
        for warning in report.warnings:
            lines.append(f"- {warning}")
    lines.append("")
    return "\n".join(lines)
