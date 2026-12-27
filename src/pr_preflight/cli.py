from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .formatter import format_json, format_markdown, format_text
from .rules import analyze_all
from .sources import PreflightError, load_github_repo, load_local_repo, parse_target


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pr-preflight",
        description=(
            "Check a local or GitHub repository for PR readiness: AI policy, issue gates, "
            "CLA/DCO signals, and basic repo health."
        ),
    )
    parser.add_argument(
        "target",
        nargs="?",
        help="Local path, owner/repo, owner/repo#123, or a GitHub issue/PR/repo URL.",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON.")
    parser.add_argument("--md", action="store_true", help="Output Markdown.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat CAUTION as STOP for the process exit code.",
    )
    parser.add_argument(
        "--no-gh",
        action="store_true",
        help="Do not use the gh CLI; use direct GitHub API requests instead.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _configure_stdout() -> None:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _emit(report_text: str) -> None:
    sys.stdout.write(report_text)


def _apply_strict(report):
    if report.verdict == "CAUTION":
        report.verdict = "STOP"
        report.exit_code = 2
        report.warnings = list(report.warnings) + ["Strict mode: CAUTION promoted to STOP."]
    return report


def main(argv: list[str] | None = None) -> int:
    _configure_stdout()
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.target:
        parser.print_usage(sys.stderr)
        print("pr-preflight: error: target is required", file=sys.stderr)
        return 3

    if args.json and args.md:
        print("pr-preflight: error: choose only one of --json or --md", file=sys.stderr)
        return 3

    try:
        parsed = parse_target(args.target)
        if parsed[0] == "local":
            repo, files, warnings = load_local_repo(Path(parsed[1]))
            report = analyze_all(args.target, repo, files, issue=None, warnings=warnings)
        elif parsed[0] == "github":
            owner, repo_name = parsed[1], parsed[2]
            issue_num = int(parsed[3]) if len(parsed) > 3 and parsed[3] else None
            repo, files, issue, warnings = load_github_repo(
                owner,
                repo_name,
                issue_num=issue_num,
                use_gh=not args.no_gh,
            )
            report = analyze_all(args.target, repo, files, issue=issue, warnings=warnings)
        else:
            raise PreflightError(f"Unsupported parsed target type: {parsed[0]}")
    except PreflightError as exc:
        print(f"pr-preflight: error: {exc}", file=sys.stderr)
        return 3
    except KeyboardInterrupt:
        print("pr-preflight: interrupted", file=sys.stderr)
        return 3
    except Exception as exc:  # noqa: BLE001
        print(f"pr-preflight: unexpected error: {exc}", file=sys.stderr)
        return 3

    if args.strict:
        report = _apply_strict(report)

    if args.json:
        _emit(format_json(report))
    elif args.md:
        _emit(format_markdown(report))
    else:
        _emit(format_text(report))

    return int(report.exit_code)


if __name__ == "__main__":
    raise SystemExit(main())
