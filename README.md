<p align="center">
  <img src="assets/hero-banner.svg" alt="pr-preflight CLI hero banner showing a zero-dependency Python tool that checks AI policies and PR gates before writing code, with GO, CAUTION, and STOP exit-code verdicts" width="1200" />
</p>

# pr-preflight

**Zero-dependency Python 3.11+ CLI** that checks a repository's contribution and AI policies *before* you write a PR.

## Why it exists

Avoid blocked CI, CLA violations, AI policy rejections, and label gate issues by running a quick preflight check on any repository before opening a pull request.


## How it works

<p align="center">
  <img src="assets/workflow-diagram.svg" alt="Diagram showing pr-preflight workflow: target a local repo or GitHub issue, scan AI policy CONTRIBUTING AGENTS CLA DCO and issue gates, then return a deterministic GO CAUTION or STOP verdict with file and line evidence" width="1200" />
</p>

## Quickstart

```bash
pip install -e .
pr-preflight .
pr-preflight owner/repo#123
pr-preflight owner/repo --json
pr-preflight owner/repo --md
```

## Usage

```bash
pr-preflight <target> [--json | --md] [--strict] [--no-gh] [--version]
```

| Argument | Description |
|---|---|
| `<target>` | Local repo path (`.`, `/path/to/repo`) OR GitHub (`owner/repo`, `owner/repo#123`, or full GitHub issue/PR URL) |
| `--json` | Machine-readable JSON output |
| `--md` | Markdown checklist output |
| `--strict` | Promote `CAUTION` to `STOP` (exit code `2`) |
| `--no-gh` | Skip the `gh` CLI and fall back to the public GitHub REST API (optional `GITHUB_TOKEN`) |
| `--version` | Show version and exit |

Notes:

- Passing a local path (for example `.`) is offline mode.
- `--no-gh` only affects GitHub targets; local paths never use the network.


## Live examples

<p align="center">
  <img src="assets/real-examples.svg" alt="Terminal examples of pr-preflight results: kysely-org/kysely returns STOP for a banned AI policy, asbplayer/asbplayer returns CAUTION for disclosure requirements, and a local repo returns GO with license and policy checks" width="1200" />
</p>

## Output formats

### Terminal (default)

```
pr-preflight report
========================================================================
Target:  .
Verdict: GO (exit 0)

Repository
------------------------------------------------------------------------
Name:      pr-preflight
URL/Path:  C:\Users\rew\Documents\maxalmak\pr-preflight
Local:     yes
License:   MIT

Checks
------------------------------------------------------------------------
[PASS] repo_archived: Repository archive status is unknown.
  - evidence: (none)
[PASS] license: Repository license is OSI-approved (MIT).
  - LICENSE:1: MIT License
  - license_spdx: MIT
  - osi_approved: True
[PASS] ai_policy: No explicit AI contribution policy was found (unspecified).
  - evidence: (none)
  - policy: unspecified
  - banned_count: 0
  - disclosure_count: 0
  - allowed_count: 0
[PASS] cla_dco: No CLA/DCO requirement was detected.
  - evidence: (none)
  - cla_required: False
  - dco_required: False
[PASS] issue_gate: No explicit issue gate was detected (GO).
  - evidence: (none)
  - issue_first_rule: False

Files scanned: 3
```

### `--json`

```json
{
  "target": ".",
  "verdict": "GO",
  "exit_code": 0,
  "repo": {
    "name": "pr-preflight",
    "url": "C:\\Users\\rew\\Documents\\maxalmak\\pr-preflight",
    "is_local": true,
    "license_spdx": "MIT",
    "osi_approved": true,
    "archived": null,
    "stars": null,
    "created_at": null,
    "default_branch": null
  },
  "findings": [
    {
      "check": "repo_archived",
      "status": "pass",
      "summary": "Repository archive status is unknown.",
      "evidence": [],
      "details": {
        "archived": null
      }
    },
    {
      "check": "license",
      "status": "pass",
      "summary": "Repository license is OSI-approved (MIT).",
      "evidence": [
        {
          "file": "LICENSE",
          "line": 1,
          "snippet": "MIT License"
        }
      ],
      "details": {
        "license_spdx": "MIT",
        "osi_approved": true
      }
    },
    {
      "check": "ai_policy",
      "status": "pass",
      "summary": "No explicit AI contribution policy was found (unspecified).",
      "evidence": [],
      "details": {
        "policy": "unspecified",
        "scanned_files": [
          "AGENTS.md"
        ],
        "banned_count": 0,
        "disclosure_count": 0,
        "allowed_count": 0
      }
    },
    {
      "check": "cla_dco",
      "status": "pass",
      "summary": "No CLA/DCO requirement was detected.",
      "evidence": [],
      "details": {
        "cla_required": false,
        "dco_required": false
      }
    },
    {
      "check": "issue_gate",
      "status": "pass",
      "summary": "No explicit issue gate was detected (GO).",
      "evidence": [],
      "details": {
        "required_label": null,
        "issue_first_rule": false
      }
    }
  ],
  "issue": null,
  "files_scanned": [
    ".github/workflows/ci.yml",
    "AGENTS.md",
    "LICENSE"
  ],
  "warnings": []
}
```

### `--md`

```markdown
# pr-preflight report

- **Target:** `.`
- **Verdict:** **GO** (exit `0`)
- **Repository:** pr-preflight
- **License:** `MIT`

## Checks

- [x] **repo_archived** (pass): Repository archive status is unknown.
- [x] **license** (pass): Repository license is OSI-approved (MIT).
  - `LICENSE:1` MIT License
- [x] **ai_policy** (pass): No explicit AI contribution policy was found (unspecified).
- [x] **cla_dco** (pass): No CLA/DCO requirement was detected.
- [x] **issue_gate** (pass): No explicit issue gate was detected (GO).
```

## Exit codes

| Code | Meaning |
|---|---|
| `0` | `GO` - All checks passed, safe to PR |
| `1` | `CAUTION` - Warning disclosures or minor issues |
| `2` | `STOP` - Banned content or blocking issues |
| `3` | Usage / network error |

`--strict` promotes `CAUTION` to `STOP`: the report verdict becomes `STOP` and the exit code becomes `2`.

## What it checks

1. **AI / Agent Policy** - `banned` (`STOP`), `disclosure-required` (`CAUTION`), `allowed` (`GO`), or `unspecified` in `CONTRIBUTING.md`, `AI_POLICY.md`, `AGENTS.md`, `CLAUDE.md`, and PR templates
2. **Issue & Label Gate** - Detects rules like *"only issues labeled `Pull Request Wanted`"* or *"open an issue first"*; checks issue state, required label presence, assignees, and competing open PRs referencing the target
3. **CLA / DCO** - Detects CLA bots (`cla-assistant`, `EasyCLA`, `sign the CLA`) and DCO (`Signed-off-by:`) in docs and `.github/workflows/*.yml`
4. **Repo Health & License** - Checks `archived` status and OSI-approved SPDX license (`MIT`, `Apache-2.0`, `BSD-*`, `GPL-*`, `LGPL-*`, `ISC`, `MPL-2.0`, etc.)

## Local offline mode

Passing a local path (for example `pr-preflight .`) runs entirely offline. `--no-gh` skips the `gh` CLI and falls back to the public GitHub REST API (optionally authenticated via `GITHUB_TOKEN`).

## Comparison with manual checking

Manual preflight checks typically involve reading `CONTRIBUTING.md`, checking issue labels, verifying CLA status, and confirming license compatibility — often taking 10+ minutes. `pr-preflight` automates all of these checks in seconds, with consistent output formats for terminal, CI, or agent consumption.

## FAQ

**Q:** Does it work with private repos?  
**A:** Yes, if `gh` is installed and authenticated, or provide a `GITHUB_TOKEN`.

**Q:** Can I suppress specific warnings?  
**A:** Not yet — the tool reports what it finds. Contributions welcome!

## License

MIT License. Copyright (c) 2026 musaaak.
