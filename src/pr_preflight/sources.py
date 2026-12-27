from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .models import IssueStatus, RepoMeta
from .rules import OSI_LICENSES, _detect_license_from_text

CANDIDATE_FILES: list[str] = [
    "CONTRIBUTING.md",
    ".github/CONTRIBUTING.md",
    "docs/contributing.md",
    "AI_POLICY.md",
    ".github/AI_POLICY.md",
    "AGENTS.md",
    "CLAUDE.md",
    "PULL_REQUEST_TEMPLATE.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/pull_request_template.md",
    "CODEOWNERS",
    ".github/CODEOWNERS",
]

_MAX_FILE_BYTES = 200 * 1024
_MAX_WORKFLOW_FILES = 15
_GITHUB_API = "https://api.github.com"


class PreflightError(RuntimeError):
    """Raised for invalid targets or data loading failures."""


def _is_windows_drive_path(target: str) -> bool:
    return bool(re.match(r"^[A-Za-z]:[\\/]", target))


def parse_target(target: str) -> tuple[str, ...]:
    raw = (target or "").strip()
    if not raw:
        raise PreflightError("Target is empty.")

    # Local path first: existing path, dot/relative, or Windows drive path.
    if raw in {".", ".."} or raw.startswith(("./", "../", ".\\", "..\\")):
        return ("local", raw)
    if _is_windows_drive_path(raw):
        return ("local", raw)
    if Path(raw).exists():
        return ("local", raw)

    # GitHub URL forms.
    m = re.match(
        r"^https?://github\.com/(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?(?:/(?:issues|pull)/(?P<num>\d+))?/?$",
        raw,
        re.IGNORECASE,
    )
    if m:
        owner = m.group("owner")
        repo = m.group("repo")
        num = m.group("num") or ""
        return ("github", owner, repo, num)

    # owner/repo or owner/repo#123
    m = re.match(
        r"^(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?(?:#(?P<num>\d+))?$",
        raw,
    )
    if m:
        owner = m.group("owner")
        repo = m.group("repo")
        num = m.group("num") or ""
        # Guard against accidental "foo/bar" local-like names that are not github repos.
        # But only treat as local if it actually exists.
        if Path(raw).exists():
            return ("local", raw)
        return ("github", owner, repo, num)

    # Fallback: if it looks like a path, treat as local.
    if "/" in raw or "\\" in raw:
        return ("local", raw)

    raise PreflightError(
        f"Unrecognized target {raw!r}. Use a local path, owner/repo, owner/repo#123, or a GitHub URL."
    )


def _read_local_text(path: Path, *, max_bytes: int = _MAX_FILE_BYTES) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) > max_bytes:
        data = data[:max_bytes]
    return data.decode("utf-8", errors="replace")


def _detect_repo_name_from_path(path: Path) -> str:
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    name = resolved.name or str(resolved)
    return name


def load_local_repo(path: Path) -> tuple[RepoMeta, dict[str, str], list[str]]:
    if not path.exists() or not path.is_dir():
        raise PreflightError(f"Local path is not a directory: {path}")

    warnings: list[str] = []
    files: dict[str, str] = {}

    for rel in CANDIDATE_FILES:
        file_path = path / rel
        if file_path.is_file():
            text = _read_local_text(file_path)
            if text is not None:
                files[rel] = text

    # Scan .github/workflows for yaml/yml files (max 15).
    workflows_dir = path / ".github" / "workflows"
    if workflows_dir.is_dir():
        try:
            workflow_files = sorted(
                [
                    p
                    for p in workflows_dir.iterdir()
                    if p.is_file() and p.suffix.lower() in {".yml", ".yaml"}
                ],
                key=lambda p: p.name.lower(),
            )
        except OSError as exc:
            warnings.append(f"Could not list workflows: {exc}")
            workflow_files = []
        for wf in workflow_files[:_MAX_WORKFLOW_FILES]:
            rel = ".github/workflows/" + wf.name
            text = _read_local_text(wf)
            if text is not None:
                files[rel] = text
        if len(workflow_files) > _MAX_WORKFLOW_FILES:
            warnings.append(
                f"Only the first {_MAX_WORKFLOW_FILES} workflow files were scanned."
            )

    # License detection from local LICENSE files.
    license_spdx = None
    license_file_names = [
        "LICENSE",
        "LICENSE.md",
        "LICENSE.txt",
        "LICENCE",
        "LICENCE.md",
        "LICENCE.txt",
        "COPYING",
        "COPYING.md",
    ]
    for name in license_file_names:
        p = path / name
        if p.is_file():
            text = _read_local_text(p)
            if text is not None:
                files.setdefault(name, text)
    license_spdx = _detect_license_from_text(files)

    repo = RepoMeta(
        name=_detect_repo_name_from_path(path),
        url=str(path.resolve()) if path.exists() else str(path),
        is_local=True,
        license_spdx=license_spdx,
        osi_approved=(license_spdx in OSI_LICENSES) if license_spdx else None,
        archived=None,
        stars=None,
        created_at=None,
        default_branch=None,
    )
    return repo, files, warnings


def _gh_available() -> bool:
    return shutil.which("gh") is not None


def _run_gh_api(endpoint: str) -> Any:
    # endpoint like "/repos/owner/repo" or full path; gh api expects path without leading https://api.github.com
    ep = endpoint
    if ep.startswith(_GITHUB_API):
        ep = ep[len(_GITHUB_API):]
    if not ep.startswith("/"):
        ep = "/" + ep
    cmd = ["gh", "api", ep]
    try:
        proc = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise PreflightError(f"Failed to run gh: {exc}") from exc
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "").strip()
        raise PreflightError(f"gh api {ep} failed: {msg or f'exit {proc.returncode}'}")
    out = proc.stdout.strip()
    if not out:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError as exc:
        raise PreflightError(f"gh api {ep} returned invalid JSON: {exc}") from exc


def _http_get_json(url: str, *, token: str | None = None) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "pr-preflight/0.1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read(_MAX_FILE_BYTES + 1)
            charset = resp.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            body = ""
        detail = f"HTTP {exc.code} for {url}"
        if body:
            detail += f": {body.strip()}"
        raise PreflightError(detail) from exc
    except urllib.error.URLError as exc:
        raise PreflightError(f"Network error for {url}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise PreflightError(f"Timeout fetching {url}") from exc
    try:
        return json.loads(raw.decode(charset, errors="replace"))
    except json.JSONDecodeError as exc:
        raise PreflightError(f"Invalid JSON from {url}: {exc}") from exc


def _http_get_text(url: str, *, token: str | None = None) -> str | None:
    headers = {
        "Accept": "application/vnd.github.raw+json, application/vnd.github+json, text/plain",
        "User-Agent": "pr-preflight/0.1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read(_MAX_FILE_BYTES + 1)
            charset = resp.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            body = ""
        detail = f"HTTP {exc.code} for {url}"
        if body:
            detail += f": {body.strip()}"
        raise PreflightError(detail) from exc
    except urllib.error.URLError as exc:
        raise PreflightError(f"Network error for {url}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise PreflightError(f"Timeout fetching {url}") from exc
    if len(raw) > _MAX_FILE_BYTES:
        raw = raw[:_MAX_FILE_BYTES]
    return raw.decode(charset, errors="replace")


def _github_get_json(endpoint: str, *, use_gh: bool, token: str | None) -> Any:
    if use_gh and _gh_available():
        return _run_gh_api(endpoint)
    url = endpoint if endpoint.startswith("http") else _GITHUB_API + endpoint
    return _http_get_json(url, token=token)


def _github_get_text(owner: str, repo: str, path: str, *, ref: str | None, use_gh: bool, token: str | None) -> str | None:
    # Prefer contents API which gives us raw/decoded content.
    endpoint = f"/repos/{owner}/{repo}/contents/{urllib.parse.quote(path)}"
    if ref:
        endpoint += f"?ref={urllib.parse.quote(ref)}"
    if use_gh and _gh_available():
        try:
            data = _run_gh_api(endpoint)
        except PreflightError as exc:
            msg = str(exc).lower()
            if "404" in msg or "not found" in msg:
                return None
            raise
        if isinstance(data, dict):
            if data.get("type") == "file":
                content = data.get("content")
                encoding = (data.get("encoding") or "").lower()
                if isinstance(content, str) and encoding == "base64":
                    import base64

                    try:
                        raw = base64.b64decode(content, validate=False)
                    except Exception:
                        raw = content.encode("utf-8", errors="replace")
                    if len(raw) > _MAX_FILE_BYTES:
                        raw = raw[:_MAX_FILE_BYTES]
                    return raw.decode("utf-8", errors="replace")
                if isinstance(content, str):
                    return content
                download_url = data.get("download_url")
                if isinstance(download_url, str) and download_url:
                    return _http_get_text(download_url, token=token)
            return None
        return None

    # urllib path: use raw.githubusercontent.com when ref is known, else contents API.
    if ref:
        raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{urllib.parse.quote(ref)}/{path}"
        return _http_get_text(raw_url, token=token)
    # No ref known: try contents API
    url = _GITHUB_API + endpoint
    try:
        data = _http_get_json(url, token=token)
    except PreflightError as exc:
        if "HTTP 404" in str(exc):
            return None
        raise
    if isinstance(data, dict) and data.get("type") == "file":
        content = data.get("content")
        encoding = (data.get("encoding") or "").lower()
        if isinstance(content, str) and encoding == "base64":
            import base64

            raw = base64.b64decode(content, validate=False)
            if len(raw) > _MAX_FILE_BYTES:
                raw = raw[:_MAX_FILE_BYTES]
            return raw.decode("utf-8", errors="replace")
        if isinstance(content, str):
            return content
    return None


def _list_github_workflows(owner: str, repo: str, *, ref: str | None, use_gh: bool, token: str | None) -> list[str]:
    endpoint = f"/repos/{owner}/{repo}/contents/.github/workflows"
    if ref:
        endpoint += f"?ref={urllib.parse.quote(ref)}"
    try:
        data = _github_get_json(endpoint, use_gh=use_gh, token=token)
    except PreflightError as exc:
        msg = str(exc)
        if "404" in msg or "Not Found" in msg.lower():
            return []
        # Workflow listing is best-effort.
        return []
    names: list[str] = []
    if isinstance(data, list):
        for item in data:
            if not isinstance(item, dict):
                continue
            if item.get("type") != "file":
                continue
            name = item.get("name")
            if not isinstance(name, str):
                continue
            lower = name.lower()
            if lower.endswith(".yml") or lower.endswith(".yaml"):
                names.append(".github/workflows/" + name)
    names.sort(key=str.lower)
    return names[:_MAX_WORKFLOW_FILES]


def _fetch_competing_prs(owner: str, repo: str, issue_num: int, *, use_gh: bool, token: str | None) -> list[dict[str, Any]]:
    # Try search/issues first (finds PRs/issues referencing the number). Filter to PRs.
    query = urllib.parse.quote(f"repo:{owner}/{repo} is:pr is:open {issue_num}")
    endpoint = f"/search/issues?q={query}&per_page=20"
    results: list[dict[str, Any]] = []
    try:
        data = _github_get_json(endpoint, use_gh=use_gh, token=token)
        items = data.get("items", []) if isinstance(data, dict) else []
        for item in items:
            if not isinstance(item, dict):
                continue
            if "pull_request" not in item:
                continue
            number = item.get("number")
            if not isinstance(number, int) or number == issue_num:
                continue
            title = item.get("title") or ""
            url = item.get("html_url") or ""
            # Ensure the issue number is actually referenced.
            body = item.get("body") or ""
            hay = f"{title}\n{body}".lower()
            if f"#{issue_num}" not in hay and str(issue_num) not in hay:
                # Search may return loose matches; keep only clear refs.
                continue
            results.append({"number": number, "title": str(title), "url": str(url)})
    except PreflightError:
        results = []

    if results:
        # Deduplicate by number.
        seen: set[int] = set()
        uniq: list[dict[str, Any]] = []
        for item in results:
            n = item.get("number")
            if isinstance(n, int) and n not in seen:
                seen.add(n)
                uniq.append(item)
        return uniq[:20]

    # Fallback: list open PRs (up to 50) and scan title/body for #<num>.
    endpoint = f"/repos/{owner}/{repo}/pulls?state=open&per_page=50"
    try:
        data = _github_get_json(endpoint, use_gh=use_gh, token=token)
    except PreflightError:
        return []
    if not isinstance(data, list):
        return []
    needle = f"#{issue_num}"
    for item in data:
        if not isinstance(item, dict):
            continue
        number = item.get("number")
        if not isinstance(number, int) or number == issue_num:
            continue
        title = str(item.get("title") or "")
        body = str(item.get("body") or "")
        if needle in title or needle in body:
            results.append({"number": number, "title": title, "url": str(item.get("html_url") or "")})
    # Deduplicate
    seen2: set[int] = set()
    uniq2: list[dict[str, Any]] = []
    for item in results:
        n = item.get("number")
        if isinstance(n, int) and n not in seen2:
            seen2.add(n)
            uniq2.append(item)
    return uniq2[:20]


def load_github_repo(
    owner: str,
    repo: str,
    issue_num: int | None = None,
    use_gh: bool = True,
) -> tuple[RepoMeta, dict[str, str], IssueStatus | None, list[str]]:
    if not owner or not repo:
        raise PreflightError("GitHub target must include owner and repo.")

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    warnings: list[str] = []

    # Repo metadata
    repo_data = _github_get_json(f"/repos/{owner}/{repo}", use_gh=use_gh, token=token)
    if not isinstance(repo_data, dict):
        raise PreflightError(f"Unexpected repo metadata response for {owner}/{repo}.")

    license_info = repo_data.get("license") or {}
    spdx = None
    if isinstance(license_info, dict):
        spdx = license_info.get("spdx_id") or None
        if isinstance(spdx, str):
            spdx = spdx.strip() or None
    if spdx in {"NOASSERTION", "NONE"}:
        # keep as-is; rules.py will handle
        pass

    default_branch = repo_data.get("default_branch")
    if not isinstance(default_branch, str) or not default_branch:
        default_branch = None

    meta = RepoMeta(
        name=str(repo_data.get("full_name") or f"{owner}/{repo}"),
        url=str(repo_data.get("html_url") or f"https://github.com/{owner}/{repo}"),
        is_local=False,
        license_spdx=spdx,
        osi_approved=(spdx in OSI_LICENSES) if isinstance(spdx, str) else None,
        archived=bool(repo_data.get("archived")) if "archived" in repo_data else None,
        stars=int(repo_data["stargazers_count"]) if isinstance(repo_data.get("stargazers_count"), int) else None,
        created_at=str(repo_data.get("created_at")) if repo_data.get("created_at") else None,
        default_branch=default_branch,
    )

    files: dict[str, str] = {}
    ref = default_branch

    # Fetch candidate files.
    for rel in CANDIDATE_FILES:
        try:
            text = _github_get_text(owner, repo, rel, ref=ref, use_gh=use_gh, token=token)
        except PreflightError as exc:
            # For policy files, fail hard? better warn for non-critical; but metadata already loaded.
            warnings.append(f"Could not fetch {rel}: {exc}")
            continue
        if text is not None:
            files[rel] = text

    # Also fetch LICENSE to help license detection when API is unclear.
    if not meta.license_spdx or meta.license_spdx in {"NOASSERTION", "NONE", "OTHER"}:
        for lic_name in ["LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"]:
            if lic_name in files:
                continue
            try:
                text = _github_get_text(owner, repo, lic_name, ref=ref, use_gh=use_gh, token=token)
            except PreflightError:
                text = None
            if text is not None:
                files[lic_name] = text
                break

    # List and fetch workflows (max 15).
    workflow_names = _list_github_workflows(owner, repo, ref=ref, use_gh=use_gh, token=token)
    for rel in workflow_names:
        try:
            text = _github_get_text(owner, repo, rel, ref=ref, use_gh=use_gh, token=token)
        except PreflightError:
            text = None
        if text is not None:
            files[rel] = text
    if len(workflow_names) >= _MAX_WORKFLOW_FILES:
        warnings.append(f"Only the first {_MAX_WORKFLOW_FILES} workflow files were scanned.")

    issue_status: IssueStatus | None = None
    if issue_num is not None:
        try:
            issue_data = _github_get_json(f"/repos/{owner}/{repo}/issues/{issue_num}", use_gh=use_gh, token=token)
        except PreflightError as exc:
            raise PreflightError(f"Could not fetch issue #{issue_num}: {exc}") from exc
        if not isinstance(issue_data, dict):
            raise PreflightError(f"Unexpected issue response for #{issue_num}.")
        # Guard: if it's a PR, the issues endpoint returns it but we should note.
        labels_raw = issue_data.get("labels") or []
        labels: list[str] = []
        for item in labels_raw:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                labels.append(item["name"])
            elif isinstance(item, str):
                labels.append(item)
        assignees_raw = issue_data.get("assignees") or []
        assignees: list[str] = []
        for item in assignees_raw:
            if isinstance(item, dict) and isinstance(item.get("login"), str):
                assignees.append(item["login"])
            elif isinstance(item, str):
                assignees.append(item)
        competing = _fetch_competing_prs(owner, repo, issue_num, use_gh=use_gh, token=token)
        # Exclude the target itself if it was a PR number.
        competing = [p for p in competing if p.get("number") != issue_num]
        issue_status = IssueStatus(
            number=int(issue_data.get("number") or issue_num),
            title=str(issue_data.get("title") or ""),
            state=str(issue_data.get("state") or "unknown"),
            labels=labels,
            assignees=assignees,
            competing_prs=competing,
        )

    # If license was NOASSERTION, try to detect from LICENSE file content.
    if meta.license_spdx in {None, "NOASSERTION", "NONE", "OTHER"}:
        detected = _detect_license_from_text(files)
        if detected:
            meta.license_spdx = detected
            meta.osi_approved = detected in OSI_LICENSES

    return meta, files, issue_status, warnings
