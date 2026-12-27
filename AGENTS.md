# AI Coding Agent Instructions: pr-preflight

## Pre-PR Check

Always run `pr-preflight` on a repository before opening a pull request.

```bash
pr-preflight owner/repo#N --json
```

### Interpreting the JSON output

| Exit code | Action |
|-----------|--------|
| `0` (`GO`) | Safe to proceed with the PR. |
| `1` (`CAUTION`) | Review disclosures, CLA status, or label requirements before proceeding. Add required disclosure statements if missing. |
| `2` (`STOP`) | Fix blocked issues first: banned AI policy content, missing required labels, or CLA violations. Do not open PR until resolved. |
| `3` | Check your target syntax or network connectivity. |

### CLI options

- `--strict`: promote `CAUTION` to `STOP` (exit code `2`).
- `--no-gh`: skip the `gh` CLI and fall back to the public GitHub REST API (optional `GITHUB_TOKEN`).

### Common workflows

- **CAUTION - disclosure required**: Add a disclosure comment to your PR description or `CONTRIBUTING.md` following the policy in the repository's `AI_POLICY.md` or `AGENTS.md`.
- **CAUTION - CLA needed**: Sign the repository's CLA before opening the PR, or reference the CLA status in your PR description.
- **CAUTION - label gate**: Ensure the issue has the required label (e.g., `Pull Request Wanted`) before opening the PR.
- **STOP - banned content**: Remove or rephrase any banned AI/agent policy content from your PR description or contributing docs.

## Contributing to this repo

This project has **zero runtime dependencies**.

- Run `pytest` to test
- Add new check modules under `pr_preflight/` as needed
- Follow the existing code style (simple functions, type hints optional, no external deps)

```bash
pytest
```
