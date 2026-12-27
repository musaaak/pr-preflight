from __future__ import annotations

import re
from typing import Any

from .models import Evidence, Finding, IssueStatus, PreflightReport, RepoMeta

OSI_LICENSES: set[str] = {
    "MIT",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "GPL-2.0",
    "GPL-2.0-only",
    "GPL-2.0-or-later",
    "GPL-3.0",
    "GPL-3.0-only",
    "GPL-3.0-or-later",
    "LGPL-2.1",
    "LGPL-2.1-only",
    "LGPL-2.1-or-later",
    "LGPL-3.0",
    "ISC",
    "MPL-2.0",
    "Unlicense",
    "0BSD",
    "CC0-1.0",
    "Zlib",
    "BSL-1.0",
    "AGPL-3.0",
    "AGPL-3.0-only",
}

_PROPRIETARY_MARKERS = [
    "all rights reserved",
    "proprietary license",
    "proprietary",
    "business source license",
    "bsl 1.1",
    "commons clause",
    "server side public license",
    "sspl",
    "elastic license",
    "polyform",
    "source available",
    "not open source",
]

_POLICY_BASENAMES = {
    "contributing.md",
    "ai_policy.md",
    "agents.md",
    "claude.md",
    "pull_request_template.md",
}

_NEGATED_BAN = re.compile(
    r"\b(?:do\s+not|don't|dont|does\s+not|doesn't|doesnt|is\s+not|isn't|isnt|"
    r"are\s+not|aren't|arent|was\s+not|weren't|werent|never|cannot|can't|cant|"
    r"won't|wont|not\s+be)\s+(?:ban(?:ned)?|prohibit(?:ed)?|forbid(?:den)?|disallow(?:ed)?)\b",
    re.IGNORECASE,
)
_NEGATED_BAN_ADJ = re.compile(
    r"\b(?:not|never)\s+(?:ban(?:ned)?|prohibit(?:ed)?|forbid(?:den)?|disallowed?)\b",
    re.IGNORECASE,
)
_REAL_BAN_CUES = re.compile(
    r"\b(?:not\s+(?:allowed|accepted|welcome|permitted)|"
    r"do\s+not\s+(?:accept|allow|submit|use|send|welcome|merge)|"
    r"don't\s+(?:accept|allow|submit|use|send|welcome|merge)|"
    r"does\s+not\s+(?:accept|allow|submit|use|send|welcome|merge)|"
    r"doesn't\s+(?:accept|allow|submit|use|send|welcome|merge)|"
    r"no\s+(?:ai|llm|chatgpt|copilot|machine|agent|bot|automated)|"
    r"humans?\s+only|disallowed|rejected)\b",
    re.IGNORECASE,
)

_BANNED_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:no|never)\s+(?:ai|llm|chatgpt|copilot|machine|agent|bot)[- ](?:generated|written|assisted|created)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:no|never)\s+(?:ai|llm|agent|bot)\s+(?:prs?|pull\s+requests?|contributions?|code|commits?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bno\s+automated\s+(?:prs?|pull\s+requests?|contributions?|commits?|submissions?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:do\s+not|don't|dont|does\s+not|doesn't|doesnt)\s+"
        r"(?:accept|allow|submit|use|send|welcome|merge)\b[^.\n]{0,100}\b"
        r"(?:ai|llm|chatgpt|copilot|agent|bot|automated|machine)"
        r"(?:[- ]?(?:generated|written|assisted|created|based|produced|pr|prs|pull\s+requests?|contributions?|code|tools?|output))?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:ai|llm|chatgpt|copilot|machine|agent|bot)[- ]?"
        r"(?:generated|written|assisted|created|based|produced)?\b[^.\n]{0,100}\b"
        r"(?:is|are|will\s+be|must\s+be)?\s*"
        r"(?:not\s+(?:allowed|accepted|welcome|permitted)|disallowed|forbidden|banned|rejected)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:forbid(?:s|den)?|prohibit(?:s|ed)?|ban(?:s|ned)?|disallow(?:s|ed)?)\b"
        r"[^.\n]{0,100}\b(?:ai|llm|chatgpt|copilot|agents?|bots?|automated|machine[- ]generated)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:ai|llm|chatgpt|copilot|agents?|bots?|automated|machine[- ]generated)\b"
        r"[^.\n]{0,100}\b(?:is\s+|are\s+)?(?:forbidden|prohibited|banned|disallowed)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bhumans?\s+only\b", re.IGNORECASE),
    re.compile(
        r"\b(?:external\s+)?agents?\s+(?:are\s+)?(?:not\s+(?:allowed|permitted|accepted)|forbidden|banned|disallowed)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:fully\s+)?automated\s+(?:prs?|pull\s+requests?|agents?)\s+"
        r"(?:are\s+)?(?:not\s+(?:allowed|accepted|welcome|permitted)|forbidden|banned|disallowed)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:external\s+)?contributors?\s+(?:are\s+not|aren't|are\s+never)\s+allowed\s+to\s+"
        r"(?:drive|use)\s+(?:ai|llm|agents?|bots?|copilot|chatgpt|generative\s+ai)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bwould\s+like\b[^.\n]{0,120}\b(?:ai|llm|chatgpt|copilot|agent|bot|machine)[- ]"
        r"(?:generated|written|assisted|created|based|produced)\b[^.\n]{0,80}\bto\s+[*_~`]*not[*_~`]*\s+be\s+part\s+of\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bprefer\s+not\s+(?:to\s+)?have\s+to\s+interact\s+with\s+(?:generative\s+)?(?:ai|llm|chatgpt|copilot|agents?|bots?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:do\s+not|don't|dont|would\s+not|wouldn't|wouldnt)\s+want\b[^.\n]{0,60}\b"
        r"(?:ai|llm|chatgpt|copilot|agent|bot|machine)[- ]?(?:generated|written|assisted|created|based|produced)?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:will\s+)?not\s+accept(?:ing)?\b[^.\n]{0,60}\b(?:ai|llm|chatgpt|copilot|agent|bot|machine)[- ]"
        r"?(?:generated|written|assisted|created|based|produced)\b",
        re.IGNORECASE,
    ),
]

_DISCLOSURE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bai\s+assistance\b", re.IGNORECASE),
    re.compile(r"\bdisclose\s+(?:any\s+)?(?:ai|llm|machine|automated)\b", re.IGNORECASE),
    re.compile(r"\bai\s+disclosure\b", re.IGNORECASE),
    re.compile(
        r"\b(?:must|should|please)\s+(?:include|add|state|disclose|mention|check)\b[^.\n]{0,120}\b"
        r"(?:ai|llm|assisted[- ]by|co[- ]authored[- ]by|ai\s+assistance)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bstate\s+whether\s+you\s+used\s+ai\b", re.IGNORECASE),
    re.compile(r"\bassisted[- ]by\s*:", re.IGNORECASE),
    re.compile(
        r"\bco[- ]authored[- ]by\s*:[^\n]*(?:chatgpt|copilot|claude|gemini|cursor|\bai\b|\bllm\b|bot)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:ai|llm)[- ]generated\b[^.\n]{0,80}\b(?:must|should|need\s+to)\b[^.\n]{0,80}\b(?:disclose|label|tag|mention)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bif\s+you\s+(?:used|use)\s+(?:ai|an\s+llm|chatgpt|copilot|cursor|claude)\b", re.IGNORECASE),
]

_ALLOWED_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bai\s+tools?\s+(?:are\s+)?welcome\b", re.IGNORECASE),
    re.compile(r"\byou\s+may\s+use\s+(?:ai|llm|chatgpt|copilot|agents?)\b", re.IGNORECASE),
    re.compile(r"\baccepts?\s+ai[- ]assisted\b", re.IGNORECASE),
    re.compile(r"\bagents?\s+(?:are\s+)?welcome\b", re.IGNORECASE),
    re.compile(
        r"\bai[- ]assisted\s+(?:contributions?|prs?|pull\s+requests?)\s+(?:are\s+)?(?:welcome|allowed|accepted)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:welcome|allow(?:ed)?|accept(?:ed)?)\b[^.\n]{0,80}\b(?:ai|llm|agent)[- ]?(?:assisted|generated|tools?|contributions?)\b",
        re.IGNORECASE,
    ),
]

_CLA_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bcla-assistant\b", re.IGNORECASE),
    re.compile(r"\beasycla\b", re.IGNORECASE),
    re.compile(r"\bcla[- ]bot\b", re.IGNORECASE),
    re.compile(r"\bcla/google\b", re.IGNORECASE),
    re.compile(r"\bsign\s+(?:the\s+)?cla\b", re.IGNORECASE),
    re.compile(r"\bcontributor\s+license\s+agreement\b", re.IGNORECASE),
]

_DCO_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bsigned[- ]off[- ]by\s*:", re.IGNORECASE),
    re.compile(r"\bdeveloper\s+certificate\s+of\s+origin\b", re.IGNORECASE),
    re.compile(r"\b(?:dco)\s+(?:check|sign[- ]off|required|enforced|bot)\b", re.IGNORECASE),
    re.compile(r"\brequire(?:s|d)?\s+(?:a\s+)?dco\b", re.IGNORECASE),
    re.compile(r"\bdco\b", re.IGNORECASE),
]

_ISSUE_FIRST_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bopen\s+an\s+issue\s+first\b", re.IGNORECASE),
    re.compile(r"\b(?:please\s+)?(?:open|file|create)\s+an?\s+issue\b[^.\n]{0,80}\b(?:before|prior\s+to)\b[^.\n]{0,60}\b(?:pr|pull\s+request)\b", re.IGNORECASE),
    re.compile(r"\bdiscuss\b[^.\n]{0,60}\b(?:before|prior\s+to)\b[^.\n]{0,60}\b(?:opening|submitting)\s+(?:a\s+)?(?:pr|pull\s+request)\b", re.IGNORECASE),
    re.compile(r"\b(?:issue|discussion)\s+(?:is\s+)?(?:required|needed)\b[^.\n]{0,60}\b(?:before|prior\s+to)\b", re.IGNORECASE),
]

# Label rule patterns: capture the required label name.
_LABEL_RULE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"only[^.\n]{0,80}issue[^.\n]{0,60}label(?:ed|led)?[^.\n]{0,40}[`\"']([^`\"'\n]+)[`\"']", re.IGNORECASE),
    re.compile(r"has\s+the\s+[`\"']([^`\"'\n]+)[`\"']\s+label", re.IGNORECASE),
    re.compile(r"(?:issue\s+)?(?:must\s+be|should\s+be|needs\s+to\s+be)\s+labeled\s+[`\"']?([^`\"'\n,]+)[`\"']?", re.IGNORECASE),
    re.compile(r"labeled\s+[`\"']([^`\"'\n]+)[`\"']\s+before", re.IGNORECASE),
    re.compile(r"label(?:ed)?\s+[`\"']([^`\"'\n]+)[`\"'][^.\n]{0,60}(?:before|required|needed)", re.IGNORECASE),
]


def _snippet(line: str) -> str:
    text = line.strip().replace("\t", " ")
    text = re.sub(r"\s+", " ", text)
    if len(text) > 160:
        return text[:157] + "..."
    return text


def _evidence(file: str, line_no: int, line: str) -> Evidence:
    return Evidence(file=file, line=line_no, snippet=_snippet(line))


def _basename(name: str) -> str:
    return name.replace("\\", "/").rsplit("/", 1)[-1].lower()


def _is_policy_file(name: str) -> bool:
    base = _basename(name)
    if base in _POLICY_BASENAMES:
        return True
    lowered = name.replace("\\", "/").lower()
    return "pull_request_template" in lowered and lowered.endswith(".md")


def _is_issue_gate_file(name: str) -> bool:
    base = _basename(name)
    if base == "contributing.md":
        return True
    lowered = name.replace("\\", "/").lower()
    return "pull_request_template" in lowered and lowered.endswith(".md")


def _iter_lines(text: str) -> list[tuple[int, str]]:
    return list(enumerate(text.splitlines(), start=1))


def _iter_paragraphs(text: str) -> list[list[tuple[int, str]]]:
    paragraphs: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    for line_no, line in _iter_lines(text):
        if line.strip() == "":
            if current:
                paragraphs.append(current)
                current = []
            continue
        current.append((line_no, line))
    if current:
        paragraphs.append(current)
    return paragraphs


def _line_for_offset(para: list[tuple[int, str]], offset: int) -> tuple[int, str]:
    pos = 0
    for i, (line_no, line) in enumerate(para):
        line_end = pos + len(line)
        if offset < line_end or i == len(para) - 1:
            return line_no, line
        # Offset falls on the synthetic space between joined lines.
        pos = line_end + 1
        if offset < pos:
            return para[i + 1]
    return para[-1]


def _is_negated_ban(line: str, match: re.Match[str]) -> bool:
    window_start = max(0, match.start() - 40)
    window_end = min(len(line), match.end() + 60)
    window = line[window_start:window_end]
    # Skip meta/descriptive mentions (e.g. tool docs describing "banned AI policy content").
    if re.search(
        r"\b(?:ban(?:ned)?|prohibit(?:ed)?|forbid(?:den)?)\s+(?:ai|llm|agent|automated)\b[^.\n]{0,40}\bpolicy\s+content\b",
        window,
        re.IGNORECASE,
    ):
        return True

    if not (_NEGATED_BAN.search(window) or _NEGATED_BAN_ADJ.search(window)):
        return False
    # If the same window also contains a real ban cue, do not suppress.
    if _REAL_BAN_CUES.search(window):
        real = _REAL_BAN_CUES.search(window)
        neg = _NEGATED_BAN.search(window) or _NEGATED_BAN_ADJ.search(window)
        if real and neg:
            real_text = real.group(0).lower()
            if real_text.startswith(("not allowed", "not accepted", "not welcome", "not permitted",
                                     "do not accept", "do not allow", "do not submit", "do not use",
                                     "do not send", "do not welcome", "do not merge",
                                     "don't accept", "don't allow", "don't submit", "don't use",
                                     "don't send", "don't welcome", "don't merge",
                                     "does not accept", "does not allow", "does not submit",
                                     "does not use", "does not send", "does not welcome", "does not merge",
                                     "doesn't accept", "doesn't allow", "doesn't submit",
                                     "doesn't use", "doesn't send", "doesn't welcome", "doesn't merge",
                                     "no ai", "no llm", "no chatgpt", "no copilot", "no machine",
                                     "no agent", "no bot", "no automated", "humans only")):
                return False
        return True
    return True


def _find_first_matches(
    files: dict[str, str],
    *,
    file_predicate,
    patterns: list[re.Pattern[str]],
    negation_guard: bool = False,
) -> list[Evidence]:
    matches: list[Evidence] = []
    seen: set[tuple[str, int, str]] = set()
    for name in sorted(files):
        if not file_predicate(name):
            continue
        found_lines: dict[int, Evidence] = {}
        for para in _iter_paragraphs(files[name]):
            joined = " ".join(line for _, line in para)
            for pattern in patterns:
                for match in pattern.finditer(joined):
                    start_line_no, start_line = _line_for_offset(para, match.start())
                    if start_line_no in found_lines:
                        continue
                    if negation_guard and _is_negated_ban(joined, match):
                        continue
                    key = (name, start_line_no, pattern.pattern)
                    if key in seen:
                        continue
                    seen.add(key)
                    found_lines[start_line_no] = _evidence(name, start_line_no, start_line)
        for line_no in sorted(found_lines):
            matches.append(found_lines[line_no])
    return matches


def analyze_ai_policy(files: dict[str, str]) -> Finding:
    banned = _find_first_matches(
        files,
        file_predicate=_is_policy_file,
        patterns=_BANNED_PATTERNS,
        negation_guard=True,
    )
    disclosure = _find_first_matches(
        files,
        file_predicate=_is_policy_file,
        patterns=_DISCLOSURE_PATTERNS,
        negation_guard=False,
    )
    allowed = _find_first_matches(
        files,
        file_predicate=_is_policy_file,
        patterns=_ALLOWED_PATTERNS,
        negation_guard=False,
    )

    scanned = sorted(name for name in files if _is_policy_file(name))
    details: dict[str, Any] = {
        "policy": "unspecified",
        "scanned_files": scanned,
        "banned_count": len(banned),
        "disclosure_count": len(disclosure),
        "allowed_count": len(allowed),
    }

    if banned:
        details["policy"] = "banned"
        return Finding(
            check="ai_policy",
            status="fail",
            summary="AI contributions appear to be banned by repository policy (STOP).",
            evidence=banned[:5],
            details=details,
        )
    if disclosure:
        details["policy"] = "disclosure-required"
        return Finding(
            check="ai_policy",
            status="warn",
            summary="AI contributions require disclosure or explicit tagging (CAUTION).",
            evidence=disclosure[:5],
            details=details,
        )
    if allowed:
        details["policy"] = "allowed"
        return Finding(
            check="ai_policy",
            status="pass",
            summary="Repository policy appears to allow AI-assisted contributions (GO).",
            evidence=allowed[:5],
            details=details,
        )
    return Finding(
        check="ai_policy",
        status="pass",
        summary="No explicit AI contribution policy was found (unspecified).",
        evidence=[],
        details=details,
    )


def _normalize_label(label: str) -> str:
    return " ".join(label.strip().strip("`\"' ").split()).lower()


def _find_required_label(files: dict[str, str]) -> tuple[str | None, Evidence | None]:
    for name in sorted(files):
        if not _is_issue_gate_file(name):
            continue
        for line_no, line in _iter_lines(files[name]):
            lowered = line.lower()
            if "label" not in lowered and "labeled" not in lowered:
                continue
            for pattern in _LABEL_RULE_PATTERNS:
                match = pattern.search(line)
                if not match:
                    continue
                label = match.group(1).strip().strip("`\"' ")
                # Filter obvious non-label captures.
                if not label or len(label) > 60:
                    continue
                if label.lower() in {"a", "an", "the", "this", "that", "issue"}:
                    continue
                # Require issue/PR gating context nearby.
                context = lowered
                if not any(token in context for token in ("issue", "pull request", "pr", "before")):
                    continue
                return label, _evidence(name, line_no, line)
    return None, None


def _find_issue_first_rule(files: dict[str, str]) -> Evidence | None:
    for name in sorted(files):
        if not _is_issue_gate_file(name):
            continue
        for line_no, line in _iter_lines(files[name]):
            for pattern in _ISSUE_FIRST_PATTERNS:
                if pattern.search(line):
                    return _evidence(name, line_no, line)
    return None


def analyze_issue_gate(files: dict[str, str], issue: IssueStatus | None) -> Finding:
    required_label, label_evidence = _find_required_label(files)
    issue_first_evidence = _find_issue_first_rule(files)
    details: dict[str, Any] = {
        "required_label": required_label,
        "issue_first_rule": issue_first_evidence is not None,
    }

    if issue is not None:
        details["issue_number"] = issue.number
        details["issue_state"] = issue.state
        details["issue_labels"] = list(issue.labels)
        details["issue_assignees"] = list(issue.assignees)
        details["competing_prs"] = list(issue.competing_prs)

        labels_norm = {_normalize_label(label) for label in issue.labels}
        required_norm = _normalize_label(required_label) if required_label else None

        if issue.state.lower() == "closed":
            evidence = [_evidence("issue", issue.number, f"Issue #{issue.number} state: {issue.state}")]
            if label_evidence:
                evidence.append(label_evidence)
            return Finding(
                check="issue_gate",
                status="fail",
                summary=f"Target issue #{issue.number} is closed (STOP).",
                evidence=evidence,
                details=details,
            )

        if required_label and required_norm not in labels_norm:
            evidence = []
            if label_evidence:
                evidence.append(label_evidence)
            evidence.append(
                _evidence(
                    "issue",
                    issue.number,
                    f"Issue #{issue.number} labels: {', '.join(issue.labels) if issue.labels else '(none)'}",
                )
            )
            return Finding(
                check="issue_gate",
                status="fail",
                summary=(
                    f"Issue #{issue.number} is missing required label {required_label!r} (STOP)."
                ),
                evidence=evidence,
                details=details,
            )

        warnings: list[str] = []
        evidence: list[Evidence] = []
        if label_evidence and required_label and required_norm in labels_norm:
            evidence.append(label_evidence)
            evidence.append(
                _evidence("issue", issue.number, f"Issue #{issue.number} has required label {required_label!r}.")
            )
        if issue.assignees:
            warnings.append(f"assignees present: {', '.join(issue.assignees)}")
            evidence.append(
                _evidence("issue", issue.number, f"Assignees: {', '.join(issue.assignees)}")
            )
        if issue.competing_prs:
            refs = []
            for pr in issue.competing_prs:
                number = pr.get("number")
                title = pr.get("title")
                if number is None:
                    continue
                refs.append(f"#{number}" + (f" {title}" if title else ""))
            if refs:
                warnings.append(f"competing PRs: {', '.join(refs)}")
                evidence.append(
                    _evidence("issue", issue.number, "Competing PRs: " + ", ".join(refs))
                )

        if warnings:
            return Finding(
                check="issue_gate",
                status="warn",
                summary=f"Issue #{issue.number} is open but needs caution ({'; '.join(warnings)}).",
                evidence=evidence,
                details=details,
            )

        return Finding(
            check="issue_gate",
            status="pass",
            summary=f"Issue #{issue.number} passes issue-gate checks (GO).",
            evidence=evidence,
            details=details,
        )

    # No issue provided.
    if required_label and label_evidence:
        return Finding(
            check="issue_gate",
            status="warn",
            summary=(
                f"Repository requires issue label {required_label!r} before PR work; "
                "no target issue was checked (CAUTION)."
            ),
            evidence=[label_evidence],
            details=details,
        )
    if issue_first_evidence:
        return Finding(
            check="issue_gate",
            status="warn",
            summary="Repository asks to open/discuss an issue before a PR; no target issue was checked (CAUTION).",
            evidence=[issue_first_evidence],
            details=details,
        )
    return Finding(
        check="issue_gate",
        status="pass",
        summary="No explicit issue gate was detected (GO).",
        evidence=[],
        details=details,
    )


def _is_workflow_file(name: str) -> bool:
    lowered = name.replace("\\", "/").lower()
    return (
        lowered.startswith(".github/workflows/")
        and (lowered.endswith(".yml") or lowered.endswith(".yaml"))
    )


def analyze_cla_dco(files: dict[str, str]) -> Finding:
    cla_evidence: list[Evidence] = []
    dco_evidence: list[Evidence] = []

    for name in sorted(files):
        lower = name.replace("\\", "/").lower()
        is_doc = lower.endswith((".md", ".rst", ".txt")) or lower in {
            "contributing",
            "code_of_conduct",
        }
        is_workflow = _is_workflow_file(name)
        if not (is_doc or is_workflow):
            continue
        for line_no, line in _iter_lines(files[name]):
            if not cla_evidence:
                for pattern in _CLA_PATTERNS:
                    if pattern.search(line):
                        cla_evidence.append(_evidence(name, line_no, line))
                        break
            if not dco_evidence:
                for pattern in _DCO_PATTERNS:
                    if pattern.search(line):
                        dco_evidence.append(_evidence(name, line_no, line))
                        break
            if cla_evidence and dco_evidence:
                break

    details = {
        "cla_required": bool(cla_evidence),
        "dco_required": bool(dco_evidence),
    }
    evidence = cla_evidence + dco_evidence
    if cla_evidence or dco_evidence:
        parts = []
        if cla_evidence:
            parts.append("CLA")
        if dco_evidence:
            parts.append("DCO/sign-off")
        return Finding(
            check="cla_dco",
            status="warn",
            summary=f"Repository appears to require {' and '.join(parts)} (CAUTION).",
            evidence=evidence,
            details=details,
        )
    return Finding(
        check="cla_dco",
        status="pass",
        summary="No CLA/DCO requirement was detected.",
        evidence=[],
        details=details,
    )


def _license_evidence(files: dict[str, str]) -> Evidence | None:
    for name in sorted(files):
        base = _basename(name)
        if base == "license" or base.startswith("license.") or base == "copying" or base.startswith("copying."):
            for line_no, line in _iter_lines(files[name]):
                stripped = line.strip()
                if stripped:
                    return _evidence(name, line_no, stripped[:160])
    return None


def _detect_license_from_text(files: dict[str, str]) -> str | None:
    for name in sorted(files):
        base = _basename(name)
        if not (base == "license" or base.startswith("license.") or base == "copying" or base.startswith("copying.")):
            continue
        text = files[name]
        head = text[:4000]
        lower = head.lower()
        if "mit license" in lower or re.search(r"\bpermission is hereby granted, free of charge\b", lower):
            return "MIT"
        if "apache license" in lower and "version 2.0" in lower:
            return "Apache-2.0"
        if "gnu general public license" in lower and "version 3" in lower:
            return "GPL-3.0"
        if "gnu general public license" in lower and "version 2" in lower:
            return "GPL-2.0"
        if "gnu affero general public license" in lower and "version 3" in lower:
            return "AGPL-3.0"
        if "gnu lesser general public license" in lower and "version 2.1" in lower:
            return "LGPL-2.1"
        if "gnu lesser general public license" in lower and "version 3" in lower:
            return "LGPL-3.0"
        if "bsd 3-clause" in lower or ("redistribution and use in source and binary forms" in lower and "neither the name" in lower):
            return "BSD-3-Clause"
        if "bsd 2-clause" in lower or ("redistribution and use in source and binary forms" in lower and "neither the name" not in lower and "bsd" in lower):
            return "BSD-2-Clause"
        if "isc license" in lower:
            return "ISC"
        if "mozilla public license" in lower and "2.0" in lower:
            return "MPL-2.0"
        if "the unlicense" in lower or "unlicense" == lower.strip():
            return "Unlicense"
        if "boost software license" in lower:
            return "BSL-1.0"
        if "creative commons zero" in lower or "cc0" in lower:
            return "CC0-1.0"
    return None


def _contains_proprietary_marker(files: dict[str, str]) -> Evidence | None:
    for name in sorted(files):
        base = _basename(name)
        if not (base == "license" or base.startswith("license.") or base == "copying" or base.startswith("copying.")):
            continue
        for line_no, line in _iter_lines(files[name]):
            lowered = line.lower()
            for marker in _PROPRIETARY_MARKERS:
                if marker in lowered:
                    # Avoid false positive on "MIT License" lines containing nothing proprietary.
                    if marker == "proprietary" and "non-proprietary" in lowered:
                        continue
                    return _evidence(name, line_no, line)
    return None


def analyze_repo_health(repo: RepoMeta, files: dict[str, str]) -> list[Finding]:
    findings: list[Finding] = []

    if repo.archived is True:
        findings.append(
            Finding(
                check="repo_archived",
                status="fail",
                summary="Repository is archived (STOP).",
                evidence=[],
                details={"archived": True},
            )
        )
    else:
        findings.append(
            Finding(
                check="repo_archived",
                status="pass",
                summary="Repository is not archived." if repo.archived is False else "Repository archive status is unknown.",
                evidence=[],
                details={"archived": repo.archived},
            )
        )

    spdx = (repo.license_spdx or "").strip() or None
    if spdx is None:
        detected = _detect_license_from_text(files)
        if detected:
            spdx = detected

    details: dict[str, Any] = {"license_spdx": spdx}
    lic_ev = _license_evidence(files)
    evidence = [lic_ev] if lic_ev else []

    if spdx is None:
        # See if license file exists but we couldn't identify it.
        proprietary = _contains_proprietary_marker(files)
        if proprietary:
            findings.append(
                Finding(
                    check="license",
                    status="fail",
                    summary="License appears proprietary or non-OSI (STOP).",
                    evidence=[proprietary],
                    details=details,
                )
            )
        else:
            findings.append(
                Finding(
                    check="license",
                    status="warn",
                    summary="Repository license is missing or unknown (CAUTION).",
                    evidence=evidence,
                    details=details,
                )
            )
        return findings

    spdx_upper = spdx.upper()
    if spdx_upper in {"NOASSERTION", "NONE", "OTHER", "UNKNOWN"}:
        proprietary = _contains_proprietary_marker(files)
        if proprietary and spdx_upper != "NOASSERTION":
            findings.append(
                Finding(
                    check="license",
                    status="fail",
                    summary=f"Repository license marker {spdx!r} appears proprietary/non-OSI (STOP).",
                    evidence=[proprietary],
                    details=details,
                )
            )
        else:
            findings.append(
                Finding(
                    check="license",
                    status="warn",
                    summary=f"Repository license is unclear ({spdx}) (CAUTION).",
                    evidence=evidence or ([proprietary] if proprietary else []),
                    details=details,
                )
            )
        return findings

    if spdx in OSI_LICENSES:
        findings.append(
            Finding(
                check="license",
                status="pass",
                summary=f"Repository license is OSI-approved ({spdx}).",
                evidence=evidence,
                details={**details, "osi_approved": True},
            )
        )
        return findings

    # Known but not in our OSI allowlist: treat as non-OSI/proprietary risk.
    proprietary = _contains_proprietary_marker(files)
    findings.append(
        Finding(
            check="license",
            status="fail",
            summary=f"Repository license is not in the OSI allowlist ({spdx}) (STOP).",
            evidence=[proprietary] if proprietary else evidence,
            details={**details, "osi_approved": False},
        )
    )
    return findings


def compute_verdict(findings: list[Finding]) -> tuple[str, int]:
    statuses = {finding.status for finding in findings}
    if "fail" in statuses:
        return "STOP", 2
    if "warn" in statuses:
        return "CAUTION", 1
    return "GO", 0


def analyze_all(
    target: str,
    repo: RepoMeta,
    files: dict[str, str],
    issue: IssueStatus | None = None,
    warnings: list[str] | None = None,
) -> PreflightReport:
    findings: list[Finding] = []
    findings.extend(analyze_repo_health(repo, files))
    findings.append(analyze_ai_policy(files))
    findings.append(analyze_cla_dco(files))
    findings.append(analyze_issue_gate(files, issue))
    verdict, exit_code = compute_verdict(findings)
    return PreflightReport(
        target=target,
        verdict=verdict,
        exit_code=exit_code,
        repo=repo,
        findings=findings,
        issue=issue,
        files_scanned=sorted(files.keys()),
        warnings=list(warnings or []),
    )
