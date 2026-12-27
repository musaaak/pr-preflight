import json

import pytest

from pr_preflight.cli import main

MIT = (
    "MIT License\n\nCopyright (c) 2026\n\n"
    "Permission is hereby granted, free of charge, to any person obtaining a copy.\n"
)


def make_repo(tmp_path, files=None):
    for rel, content in (files or {}).items():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    if "LICENSE" not in (files or {}):
        (tmp_path / "LICENSE").write_text(MIT, encoding="utf-8")
    return tmp_path


def test_version():
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0


def test_clean_repo_exit_zero(tmp_path, capsys):
    make_repo(tmp_path)
    rc = main([str(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Verdict: GO (exit 0)" in out


def test_disclosure_exit_one(tmp_path):
    make_repo(tmp_path, {"CONTRIBUTING.md": "Assisted-by: Someone\n"})
    rc = main([str(tmp_path)])
    assert rc == 1


def test_disclosure_with_strict_exit_two(tmp_path):
    make_repo(tmp_path, {"CONTRIBUTING.md": "Assisted-by: Someone\n"})
    rc = main([str(tmp_path), "--strict"])
    assert rc == 2


def test_cla_exit_one(tmp_path):
    make_repo(tmp_path, {"CONTRIBUTING.md": "This project uses cla-assistant.\n"})
    rc = main([str(tmp_path)])
    assert rc == 1


def test_cla_with_strict_exit_two(tmp_path):
    make_repo(tmp_path, {"CONTRIBUTING.md": "This project uses cla-assistant.\n"})
    rc = main([str(tmp_path), "--strict"])
    assert rc == 2


def test_banned_exit_two(tmp_path):
    make_repo(tmp_path, {"CONTRIBUTING.md": "We forbid AI-generated code.\n"})
    rc = main([str(tmp_path)])
    assert rc == 2


def test_missing_target():
    rc = main([])
    assert rc == 3


def test_invalid_target():
    rc = main(["this is not a target"])
    assert rc == 3


def test_json_flag(tmp_path, capsys):
    make_repo(tmp_path)
    rc = main([str(tmp_path), "--json"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["verdict"] == "GO"
    assert data["exit_code"] == 0


def test_md_flag(tmp_path, capsys):
    make_repo(tmp_path)
    rc = main([str(tmp_path), "--md"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "# pr-preflight report" in out
