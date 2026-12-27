import json

from pr_preflight.formatter import format_json, format_markdown, format_text
from pr_preflight.models import PreflightReport, RepoMeta
from pr_preflight.rules import analyze_all


def make_report():
    repo = RepoMeta(name="r", url="u", is_local=True, license_spdx="MIT")
    files = {"CONTRIBUTING.md": "We forbid AI-generated code.\n"}
    return analyze_all("owner/repo", repo, files)


def test_format_text():
    report = make_report()
    out = format_text(report)
    assert "pr-preflight report" in out
    assert "Target:  owner/repo" in out
    assert "Verdict: STOP (exit 2)" in out
    assert "Name:      r" in out
    assert "License:   MIT" in out
    assert "[FAIL] ai_policy:" in out
    assert "  - CONTRIBUTING.md:1: We forbid AI-generated code." in out


def test_format_json_matches_to_dict():
    report = make_report()
    out = format_json(report)
    data = json.loads(out)
    assert data == report.to_dict()


def test_format_json_preserves_utf8():
    repo = RepoMeta(name="r\u0131", url="u", is_local=True)
    report = PreflightReport(target="t", verdict="GO", exit_code=0, repo=repo)
    out = format_json(report)
    assert "r\u0131" in out
    assert "\\u" not in out


def test_format_markdown():
    report = make_report()
    out = format_markdown(report)
    assert "# pr-preflight report" in out
    assert "**Verdict:** **STOP** (exit `2`)" in out
    assert "- [ ] **ai_policy** (fail):" in out
    assert "- [x] **repo_archived** (pass):" in out
    assert "`CONTRIBUTING.md:1` We forbid AI-generated code." in out
