import pytest

from pr_preflight.sources import PreflightError, load_github_repo, load_local_repo, parse_target

MIT_TEXT = (
    "MIT License\n\nCopyright (c) 2026\n\n"
    "Permission is hereby granted, free of charge, to any person obtaining a copy.\n"
)

METADATA = {
    "full_name": "owner/repo",
    "html_url": "https://github.com/owner/repo",
    "license": {"spdx_id": "NOASSERTION"},
    "default_branch": "main",
    "archived": False,
    "stargazers_count": 3,
    "created_at": "2024-01-01T00:00:00Z",
}

ISSUE_DATA = {
    "number": 123,
    "title": "Help",
    "state": "open",
    "labels": [{"name": "Pull Request Wanted"}],
    "assignees": [],
}

SEARCH_ITEMS = [
    {
        "number": 55,
        "title": "PR",
        "html_url": "https://github.com/owner/repo/pull/55",
        "body": "see #123",
        "pull_request": {},
    }
]


def write_file(path, rel, content):
    target = path / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


# ---------------------------------------------------------------- parse_target


def test_parse_dot():
    assert parse_target(".") == ("local", ".")


def test_parse_local_path(tmp_path):
    assert parse_target(str(tmp_path)) == ("local", str(tmp_path))


def test_parse_relative_local():
    assert parse_target("./repo") == ("local", "./repo")


def test_parse_owner_repo():
    assert parse_target("owner/repo") == ("github", "owner", "repo", "")


def test_parse_owner_repo_issue():
    assert parse_target("owner/repo#123") == ("github", "owner", "repo", "123")


def test_parse_github_url_repo():
    assert parse_target("https://github.com/owner/repo") == ("github", "owner", "repo", "")


def test_parse_github_url_issue():
    assert parse_target("https://github.com/owner/repo/issues/123") == (
        "github",
        "owner",
        "repo",
        "123",
    )


def test_parse_github_url_pull():
    assert parse_target("https://github.com/owner/repo/pull/456") == (
        "github",
        "owner",
        "repo",
        "456",
    )


def test_parse_invalid():
    with pytest.raises(PreflightError):
        parse_target("this is not a target")


def test_parse_empty():
    with pytest.raises(PreflightError):
        parse_target("")


# ---------------------------------------------------------------- load_local_repo


def test_load_local_repo_reads_policy_workflows_and_license(tmp_path):
    write_file(tmp_path, "LICENSE", MIT_TEXT)
    write_file(tmp_path, "CONTRIBUTING.md", "We allow AI tools.\n")
    write_file(tmp_path, ".github/workflows/ci.yml", "name: CI\non: push\njobs:\n  - run: echo hi\n")
    repo, files, warnings = load_local_repo(tmp_path)
    assert repo.is_local is True
    assert repo.license_spdx == "MIT"
    assert "CONTRIBUTING.md" in files
    assert ".github/workflows/ci.yml" in files
    assert "LICENSE" in files
    assert warnings == []


def test_load_local_repo_missing_path(tmp_path):
    with pytest.raises(PreflightError):
        load_local_repo(tmp_path / "nope")


def test_load_local_repo_reads_ai_policy_file(tmp_path):
    write_file(tmp_path, "AI_POLICY.md", "We allow AI tools.\n")
    repo, files, _ = load_local_repo(tmp_path)
    assert "AI_POLICY.md" in files


def test_load_local_repo_workflow_cap(tmp_path):
    for i in range(20):
        write_file(tmp_path, f".github/workflows/wf{i:02d}.yml", "name: x\n")
    repo, files, warnings = load_local_repo(tmp_path)
    wf_files = sorted(f for f in files if f.startswith(".github/workflows/"))
    assert len(wf_files) == 15
    assert any("Only the first 15" in w for w in warnings)


@pytest.mark.parametrize(
    "license_text,expected",
    [
        ("MIT License\n\nCopyright (c) 2026\n", "MIT"),
        ("Apache License\nVersion 2.0, January 2004\n", "Apache-2.0"),
        ("BSD 3-Clause License\nRedistribution and use\n", "BSD-3-Clause"),
        ("GNU GENERAL PUBLIC LICENSE\nVersion 3, 29 June 2007\n", "GPL-3.0"),
        ("ISC License\nCopyright (c) 2026\n", "ISC"),
    ],
)
def test_load_local_repo_license_detection(tmp_path, license_text, expected):
    write_file(tmp_path, "LICENSE", license_text)
    repo, files, _ = load_local_repo(tmp_path)
    assert repo.license_spdx == expected


# ---------------------------------------------------------------- load_github_repo (gh CLI mocked)


def install_fake_gh(monkeypatch, router):
    monkeypatch.setattr("pr_preflight.sources._gh_available", lambda: True)
    monkeypatch.setattr("pr_preflight.sources._run_gh_api", router)


def router_unexpected(endpoint):
    ep = endpoint.split("?")[0]
    if ep == "/repos/owner/repo":
        return METADATA
    if ep.endswith("/contents/CONTRIBUTING.md"):
        return {"type": "file", "content": "We allow AI tools.\n"}
    if ep.endswith("/contents/.github/workflows"):
        return [{"type": "file", "name": "ci.yml"}]
    if ep.endswith("/contents/.github/workflows/ci.yml"):
        return {"type": "file", "content": "name: CI\non: push\n"}
    if ep.endswith("/contents/LICENSE"):
        return {"type": "file", "content": MIT_TEXT}
    if ep == "/repos/owner/repo/issues/123":
        return ISSUE_DATA
    if ep.startswith("/search/issues"):
        return {"items": SEARCH_ITEMS}
    raise PreflightError(f"HTTP 404 for {ep}")


def test_load_github_repo_metadata_and_files(monkeypatch):
    install_fake_gh(monkeypatch, router_unexpected)
    meta, files, issue, warnings = load_github_repo("owner", "repo")
    assert meta.is_local is False
    assert meta.name == "owner/repo"
    assert meta.url == "https://github.com/owner/repo"
    assert meta.license_spdx == "MIT"
    assert meta.osi_approved is True
    assert "CONTRIBUTING.md" in files
    assert ".github/workflows/ci.yml" in files
    assert "LICENSE" in files
    assert issue is None
    assert warnings == []


def test_load_github_repo_missing_policy_file_is_404(monkeypatch):
    def router(endpoint):
        ep = endpoint.split("?")[0]
        if ep == "/repos/owner/repo":
            return METADATA
        raise PreflightError(f"HTTP 404 for {ep}")
    install_fake_gh(monkeypatch, router)
    meta, files, issue, warnings = load_github_repo("owner", "repo")
    assert "AI_POLICY.md" not in files
    assert "CONTRIBUTING.md" not in files


def test_load_github_repo_workflow_listing_cap(monkeypatch):
    def router(endpoint):
        ep = endpoint.split("?")[0]
        if ep == "/repos/owner/repo":
            return METADATA
        if ep.endswith("/contents/.github/workflows"):
            return [{"type": "file", "name": f"wf{i:02d}.yml"} for i in range(20)]
        if "/contents/.github/workflows/" in ep:
            return {"type": "file", "content": "name: CI\n"}
        if ep.endswith("/contents/LICENSE"):
            return {"type": "file", "content": MIT_TEXT}
        raise PreflightError(f"HTTP 404 for {ep}")

    install_fake_gh(monkeypatch, router)
    meta, files, issue, warnings = load_github_repo("owner", "repo")
    wf_files = sorted(f for f in files if f.startswith(".github/workflows/"))
    assert len(wf_files) == 15
    assert any("Only the first 15" in w for w in warnings)


def test_load_github_repo_issue_and_competing_prs(monkeypatch):
    install_fake_gh(monkeypatch, router_unexpected)
    meta, files, issue, warnings = load_github_repo("owner", "repo", issue_num=123)
    assert issue is not None
    assert issue.number == 123
    assert issue.state == "open"
    assert "Pull Request Wanted" in issue.labels
    assert len(issue.competing_prs) == 1
    assert issue.competing_prs[0]["number"] == 55


def test_load_github_repo_error(monkeypatch):
    def router(endpoint):
        raise PreflightError("boom")

    install_fake_gh(monkeypatch, router)
    with pytest.raises(PreflightError):
        load_github_repo("owner", "repo")


def test_load_github_repo_requires_owner_and_repo():
    with pytest.raises(PreflightError):
        load_github_repo("", "repo")


# ---------------------------------------------------------------- load_github_repo (urllib fallback)


def install_fake_urllib(monkeypatch):
    monkeypatch.setattr("pr_preflight.sources._gh_available", lambda: False)

    def fake_json(url, token=None):
        if url.endswith("/repos/owner/repo"):
            return METADATA
        if "contents/.github/workflows" in url:
            return [{"type": "file", "name": "ci.yml"}]
        if "/issues/123" in url:
            return ISSUE_DATA
        if "/search/issues" in url:
            return {"items": SEARCH_ITEMS}
        raise AssertionError(f"unexpected url {url}")

    def fake_text(url, token=None):
        if "CONTRIBUTING.md" in url:
            return "We allow AI tools.\n"
        if "ci.yml" in url:
            return "name: CI\non: push\n"
        if "LICENSE" in url:
            return MIT_TEXT
        return None

    monkeypatch.setattr("pr_preflight.sources._http_get_json", fake_json)
    monkeypatch.setattr("pr_preflight.sources._http_get_text", fake_text)


def test_load_github_repo_urllib_fallback(monkeypatch):
    install_fake_urllib(monkeypatch)
    meta, files, issue, warnings = load_github_repo(
        "owner", "repo", issue_num=123, use_gh=False
    )
    assert meta.is_local is False
    assert meta.license_spdx == "MIT"
    assert "CONTRIBUTING.md" in files
    assert ".github/workflows/ci.yml" in files
    assert "LICENSE" in files
    assert issue is not None
    assert issue.number == 123
    assert len(issue.competing_prs) == 1
