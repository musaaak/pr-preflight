from pr_preflight.models import IssueStatus, RepoMeta
from pr_preflight.rules import (
    analyze_ai_policy,
    analyze_all,
    analyze_cla_dco,
    analyze_issue_gate,
    analyze_repo_health,
)

LABEL_RULE = "Only issues labeled `Pull Request Wanted` may open PRs."


def _license_finding(findings):
    return next(f for f in findings if f.check == "license")


def test_banned_kysely_style():
    finding = analyze_ai_policy({"CONTRIBUTING.md": "Forbids external agent PRs.\n"})
    assert finding.check == "ai_policy"
    assert finding.status == "fail"
    assert finding.details["policy"] == "banned"
    assert finding.details["banned_count"] == 1
    assert any(ev.file == "CONTRIBUTING.md" for ev in finding.evidence)


def test_banned_keymap_drawer_style():
    finding = analyze_ai_policy({"CONTRIBUTING.md": "We forbid AI-generated code.\n"})
    assert finding.status == "fail"
    assert finding.details["policy"] == "banned"


def test_banned_no_automated_prs():
    finding = analyze_ai_policy({"CONTRIBUTING.md": "no automated PRs\n"})
    assert finding.status == "fail"
    assert finding.details["policy"] == "banned"


def test_banned_humans_only():
    finding = analyze_ai_policy({"CONTRIBUTING.md": "This project is humans only.\n"})
    assert finding.status == "fail"
    assert finding.details["policy"] == "banned"


def test_disclosure_asbplayer_style():
    finding = analyze_ai_policy({"CONTRIBUTING.md": "Assisted-by: Someone\n"})
    assert finding.status == "warn"
    assert finding.details["policy"] == "disclosure-required"
    assert finding.details["disclosure_count"] == 1


def test_disclosure_markup_style():
    finding = analyze_ai_policy({"CONTRIBUTING.md": "AI assistance is required.\n"})
    assert finding.status == "warn"
    assert finding.details["policy"] == "disclosure-required"


def test_allowed_antfu_style():
    finding = analyze_ai_policy({"CONTRIBUTING.md": "AI tools are welcome.\n"})
    assert finding.status == "pass"
    assert finding.details["policy"] == "allowed"
    assert finding.details["allowed_count"] == 1


def test_allowed_you_may_use_ai():
    finding = analyze_ai_policy({"CONTRIBUTING.md": "You may use AI.\n"})
    assert finding.status == "pass"
    assert finding.details["policy"] == "allowed"


def test_unspecified():
    finding = analyze_ai_policy({"CONTRIBUTING.md": "Just a normal line.\n"})
    assert finding.status == "pass"
    assert finding.details["policy"] == "unspecified"
    assert finding.evidence == []


def test_negated_bans_do_not_trigger():
    for text in [
        "We do not ban AI.",
        "AI tools are not prohibited.",
        "AI is not disallowed.",
        "We do not prohibit AI.",
    ]:
        finding = analyze_ai_policy({"CONTRIBUTING.md": text + "\n"})
        assert finding.details["policy"] != "banned", text
        assert finding.status in {"pass", "warn"}, text


def test_banned_beats_disclosure_and_allowed():
    files = {
        "CONTRIBUTING.md": "Assisted-by: Someone\n",
        "AGENTS.md": "We forbid AI-generated code.\n",
    }
    finding = analyze_ai_policy(files)
    assert finding.status == "fail"
    assert finding.details["policy"] == "banned"


def test_disclosure_beats_allowed():
    files = {
        "CONTRIBUTING.md": "Assisted-by: Someone\n",
        "AGENTS.md": "AI tools are welcome.\n",
    }
    finding = analyze_ai_policy(files)
    assert finding.status == "warn"
    assert finding.details["policy"] == "disclosure-required"


def test_evidence_line_numbers_and_snippet():
    files = {"CONTRIBUTING.md": "Intro.\nWe forbid AI-generated code.\nOutro.\n"}
    finding = analyze_ai_policy(files)
    assert len(finding.evidence) == 1
    ev = finding.evidence[0]
    assert ev.file == "CONTRIBUTING.md"
    assert ev.line == 2
    assert ev.snippet == "We forbid AI-generated code."


def test_evidence_snippet_cap():
    long_line = "We forbid AI-generated code " + "lorem ipsum dolor sit amet " * 10
    files = {"CONTRIBUTING.md": long_line + "\n"}
    finding = analyze_ai_policy(files)
    assert len(finding.evidence) == 1
    ev = finding.evidence[0]
    assert len(ev.snippet) <= 160
    assert ev.snippet.endswith("...") or len(ev.snippet) < 160


def test_only_policy_files_are_scanned():
    files = {"README.md": "We forbid AI-generated code.\n"}
    finding = analyze_ai_policy(files)
    assert finding.details["policy"] == "unspecified"
    assert finding.evidence == []


def test_required_label_rule_detection():
    files = {"CONTRIBUTING.md": LABEL_RULE + "\n"}
    finding = analyze_issue_gate(files, None)
    assert finding.status == "warn"
    assert finding.details["required_label"] == "Pull Request Wanted"
    assert finding.evidence[0].line == 1


def test_required_label_rule_lowercase():
    files = {"CONTRIBUTING.md": "only issues labeled `Pull Request Wanted`\n"}
    finding = analyze_issue_gate(files, None)
    assert finding.status == "warn"
    assert finding.details["required_label"] == "Pull Request Wanted"


def test_required_label_rule_satisfied_no_issue_warning():
    files = {"CONTRIBUTING.md": LABEL_RULE + "\n"}
    issue = IssueStatus(number=1, title="t", state="open", labels=["Pull Request Wanted"])
    finding = analyze_issue_gate(files, issue)
    assert finding.status == "pass"


def test_required_label_missing_with_issue():
    files = {"CONTRIBUTING.md": LABEL_RULE + "\n"}
    issue = IssueStatus(number=1, title="t", state="open", labels=[])
    finding = analyze_issue_gate(files, issue)
    assert finding.status == "fail"
    assert finding.details["required_label"] == "Pull Request Wanted"


def test_closed_issue_fails():
    files = {"CONTRIBUTING.md": LABEL_RULE + "\n"}
    issue = IssueStatus(number=1, title="t", state="closed", labels=["Pull Request Wanted"])
    finding = analyze_issue_gate(files, issue)
    assert finding.status == "fail"


def test_assignee_warns():
    files = {"CONTRIBUTING.md": LABEL_RULE + "\n"}
    issue = IssueStatus(
        number=1,
        title="t",
        state="open",
        labels=["Pull Request Wanted"],
        assignees=["alice"],
    )
    finding = analyze_issue_gate(files, issue)
    assert finding.status == "warn"


def test_competing_prs_warn():
    files = {"CONTRIBUTING.md": LABEL_RULE + "\n"}
    issue = IssueStatus(
        number=1,
        title="t",
        state="open",
        labels=["Pull Request Wanted"],
        competing_prs=[{"number": 9, "title": "PR", "url": "u"}],
    )
    finding = analyze_issue_gate(files, issue)
    assert finding.status == "warn"


def test_open_an_issue_first_warns_without_issue():
    files = {"CONTRIBUTING.md": "Please open an issue first before submitting a PR.\n"}
    finding = analyze_issue_gate(files, None)
    assert finding.status == "warn"
    assert finding.evidence[0].line == 1


def test_no_issue_gate_passes():
    files = {"CONTRIBUTING.md": "Nothing to see here.\n"}
    finding = analyze_issue_gate(files, None)
    assert finding.status == "pass"


def test_cla_bot_in_docs():
    finding = analyze_cla_dco({"CONTRIBUTING.md": "This project uses cla-assistant.\n"})
    assert finding.check == "cla_dco"
    assert finding.status == "warn"
    assert finding.details["cla_required"] is True


def test_easycla_in_docs():
    finding = analyze_cla_dco({"CONTRIBUTING.md": "We use EasyCLA.\n"})
    assert finding.status == "warn"


def test_sign_the_cla_in_docs():
    finding = analyze_cla_dco({"CONTRIBUTING.md": "Please sign the CLA.\n"})
    assert finding.status == "warn"


def test_dco_signed_off_in_docs():
    finding = analyze_cla_dco({"CONTRIBUTING.md": "Signed-off-by: X\n"})
    assert finding.status == "warn"


def test_dco_in_workflow():
    files = {".github/workflows/ci.yml": "name: CI\non: push\njobs:\n  - name: sign\n    run: echo 'Signed-off-by: X'\n"}
    finding = analyze_cla_dco(files)
    assert finding.status == "warn"
    assert any(ev.file == ".github/workflows/ci.yml" for ev in finding.evidence)


def test_no_cla_dco_passes():
    finding = analyze_cla_dco({"CONTRIBUTING.md": "Nothing to see here.\n"})
    assert finding.status == "pass"


def test_archived_repo_fails():
    repo = RepoMeta(name="r", url="u", is_local=True, archived=True)
    findings = analyze_repo_health(repo, {})
    assert findings[0].check == "repo_archived"
    assert findings[0].status == "fail"


def test_osi_approved_licenses_pass():
    for spdx in ["MIT", "Apache-2.0", "BSD-3-Clause", "GPL-3.0"]:
        repo = RepoMeta(name="r", url="u", is_local=True, license_spdx=spdx)
        findings = analyze_repo_health(repo, {})
        lic = _license_finding(findings)
        assert lic.status == "pass", spdx
        assert spdx in lic.summary


def test_missing_license_warns():
    repo = RepoMeta(name="r", url="u", is_local=True)
    findings = analyze_repo_health(repo, {})
    assert _license_finding(findings).status == "warn"


def test_noassertion_license_warns():
    repo = RepoMeta(name="r", url="u", is_local=True, license_spdx="NOASSERTION")
    findings = analyze_repo_health(repo, {})
    assert _license_finding(findings).status == "warn"


def test_license_detected_from_file():
    files = {"LICENSE": "MIT License\n\nCopyright (c) 2026\n\nPermission is hereby granted, free of charge.\n"}
    repo = RepoMeta(name="r", url="u", is_local=True)
    findings = analyze_repo_health(repo, files)
    assert _license_finding(findings).status == "pass"


def test_analyze_all_go():
    repo = RepoMeta(name="r", url="u", is_local=True, license_spdx="MIT")
    report = analyze_all("owner/repo", repo, {})
    assert report.verdict == "GO"
    assert report.exit_code == 0


def test_analyze_all_banned_is_stop():
    repo = RepoMeta(name="r", url="u", is_local=True, license_spdx="MIT")
    files = {"CONTRIBUTING.md": "We forbid AI-generated code.\n"}
    report = analyze_all("owner/repo", repo, files)
    assert report.verdict == "STOP"
    assert report.exit_code == 2


def test_analyze_all_disclosure_is_caution():
    repo = RepoMeta(name="r", url="u", is_local=True, license_spdx="MIT")
    files = {"CONTRIBUTING.md": "Assisted-by: Someone\n"}
    report = analyze_all("owner/repo", repo, files)
    assert report.verdict == "CAUTION"
    assert report.exit_code == 1


def test_evidence_multiple_lines():
    files = {"CONTRIBUTING.md": "no automated PRs\nplain line\nhumans only\n"}
    finding = analyze_ai_policy(files)
    assert finding.status == "fail"
    assert [ev.line for ev in finding.evidence] == [1, 3]


def test_dco_word_in_docs():
    finding = analyze_cla_dco({"CONTRIBUTING.md": "This project uses DCO.\n"})
    assert finding.status == "warn"


def test_dco_word_in_workflow():
    files = {".github/workflows/ci.yml": "name: CI\non: push\njobs:\n  - run: echo DCO\n"}
    finding = analyze_cla_dco(files)
    assert finding.status == "warn"


def test_banned_kysely_ai_policy_exact_excerpt():
    # Exact excerpt shape from kysely-org/kysely AI_POLICY.md (Collaborators + External contributors).
    policy = (
        "## Collaborators\n"
        "\n"
        "Collaborators are allowed to drive agents when working on pull requests and\n"
        "issues.\n"
        "\n"
        "## External contributors\n"
        "\n"
        "External contributors are not allowed to drive agents in pull requests or\n"
        "comments, including asking to be assigned to an issue.\n"
    )
    finding = analyze_ai_policy({"AI_POLICY.md": policy})
    assert finding.status == "fail"
    assert finding.details["policy"] == "banned"
    assert finding.details["banned_count"] >= 1
    assert any(ev.file == "AI_POLICY.md" for ev in finding.evidence)
    # Must point at the external-contributors rule (starts on line 8), not the collaborators allowance.
    assert any(ev.line == 8 for ev in finding.evidence)
    assert any("External contributors are not allowed to drive agents" in ev.snippet for ev in finding.evidence)


def test_banned_keymap_drawer_exact_excerpt():
    # Exact excerpt from caksoylar/keymap-drawer CONTRIBUTING.md.
    policy = (
        "As a general rule I also would like AI-generated code to _not_ be\n"
        "part of this codebase. As this is a hobby project, I would prefer\n"
        "not have to interact with generative AI or code written using it.\n"
    )
    finding = analyze_ai_policy({"CONTRIBUTING.md": policy})
    assert finding.status == "fail"
    assert finding.details["policy"] == "banned"
    assert finding.details["banned_count"] >= 1
    # Wrapped sentence starts on line 1; paragraph matching must preserve that start line.
    assert any(ev.line == 1 for ev in finding.evidence)
    assert any(
        ev.file == "CONTRIBUTING.md"
        and "would like AI-generated code to _not_ be" in ev.snippet
        for ev in finding.evidence
    )
