"""File-path payload flags on the two definition commands.

A live dossier and its rules are too large to paste into a shell heredoc, so
``validate-definition`` and ``save-definition`` also accept ``--dossier-file``,
``--rules-file`` and (validate only) ``--all-rules-file``. The flags feed the
same JSON payload contract: relative paths resolve from the content root,
absolute paths are taken as given, files must be UTF-8, and a field may arrive
from stdin or from a file but never from both.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest

from edcg import cli
from support import FixedStdin, run_git

DOSSIER = "# Test System\n\nDossier body.\n"
RULES = '[system]\nnames = ["Test System"]\n'
ALL_RULES = '[rules.content.station_landable]\nseverity = "error"\n'


def _run(argv, stdin=""):
    original = sys.stdin
    sys.stdin = FixedStdin(stdin)
    try:
        return cli.main(argv)
    finally:
        sys.stdin = original


def _write(path: Path, text: str) -> Path:
    """Write exact bytes: Path.write_text would translate newlines on Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def _content_root(monkeypatch, tmp_path: Path) -> Path:
    root = tmp_path / "content"
    root.mkdir()
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(root))
    return root


def test_validate_definition_from_files_matches_the_stdin_payload(
    monkeypatch, tmp_path, capsys
):
    root = _content_root(monkeypatch, tmp_path)
    dossier = _write(root / "dossier.md", DOSSIER)
    rules = _write(root / "rules.toml", RULES)
    all_rules = _write(root / "all_rules.toml", ALL_RULES)
    system_name = {"system_name": "Test System"}

    flags_code = _run(
        [
            "validate-definition",
            "--dossier-file",
            str(dossier),
            "--rules-file",
            str(rules),
            "--all-rules-file",
            str(all_rules),
        ],
        stdin=json.dumps(system_name),
    )
    from_flags = json.loads(capsys.readouterr().out)

    stdin_code = _run(
        ["validate-definition"],
        stdin=json.dumps(
            {
                **system_name,
                "dossier": DOSSIER,
                "rules": RULES,
                "all_rules": ALL_RULES,
            }
        ),
    )
    from_stdin = json.loads(capsys.readouterr().out)

    assert (flags_code, from_flags) == (stdin_code, from_stdin)
    assert from_flags["passed"] is False
    assert from_flags["findings"]


def test_relative_path_resolves_from_content_root(monkeypatch, tmp_path, capsys):
    root = _content_root(monkeypatch, tmp_path)
    _write(root / "dossier.md", DOSSIER)
    _write(root / "rules.toml", RULES)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    code = _run(
        [
            "validate-definition",
            "--dossier-file",
            "dossier.md",
            "--rules-file",
            "rules.toml",
        ],
        stdin=json.dumps({"system_name": "Test System"}),
    )
    captured = capsys.readouterr()

    # Both files exist only under the content root, so a cwd-relative
    # resolution would have failed as a missing-file usage error.
    assert code != 2
    assert "could not read" not in captured.err
    assert json.loads(captured.out)["findings"]


def test_absolute_path_is_accepted_from_any_cwd(monkeypatch, tmp_path, capsys):
    _content_root(monkeypatch, tmp_path)
    outside = tmp_path / "outside"
    dossier = _write(outside / "dossier.md", DOSSIER)
    rules = _write(outside / "rules.toml", RULES)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    code = _run(
        [
            "validate-definition",
            "--dossier-file",
            str(dossier),
            "--rules-file",
            str(rules),
        ],
        stdin=json.dumps({"system_name": "Test System"}),
    )
    captured = capsys.readouterr()

    assert code != 2
    assert "could not read" not in captured.err
    assert json.loads(captured.out)["findings"]


@pytest.mark.parametrize(
    "command, option, field",
    [
        ("validate-definition", "--dossier-file", "dossier"),
        ("validate-definition", "--rules-file", "rules"),
        ("validate-definition", "--all-rules-file", "all_rules"),
        ("save-definition", "--dossier-file", "dossier_md"),
        ("save-definition", "--rules-file", "rules_toml"),
    ],
)
def test_flag_and_json_field_conflict_is_usage_error(
    monkeypatch, tmp_path, capsys, command, option, field
):
    _content_root(monkeypatch, tmp_path)
    payload = {"system_name": "Test System", field: "from stdin"}

    # The path does not exist: the conflict must be reported before any read.
    code = _run(
        [command, option, str(tmp_path / "never-read.txt")],
        stdin=json.dumps(payload),
    )
    captured = capsys.readouterr()

    assert code == 2
    assert f"'{field}'" in captured.err
    assert "given twice" in captured.err
    assert option in captured.err
    assert "could not read" not in captured.err
    assert "fix:" in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""


def test_missing_files_are_one_aggregated_usage_error(
    monkeypatch, tmp_path, capsys
):
    _content_root(monkeypatch, tmp_path)

    code = _run(
        [
            "validate-definition",
            "--dossier-file",
            str(tmp_path / "no-dossier.md"),
            "--rules-file",
            str(tmp_path / "no-rules.toml"),
        ],
        stdin=json.dumps({"system_name": "Test System"}),
    )
    captured = capsys.readouterr()

    assert code == 2
    assert captured.err.count("error:") == 2  # both faults, one message
    assert "no-dossier.md" in captured.err
    assert "no-rules.toml" in captured.err
    assert "fix:" in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""


def test_undecodable_file_is_usage_error(monkeypatch, tmp_path, capsys):
    root = _content_root(monkeypatch, tmp_path)
    bad = root / "dossier.md"
    bad.write_bytes(b"# Test System\n\xff\xfe broken\n")
    _write(root / "rules.toml", RULES)

    code = _run(
        ["validate-definition", "--dossier-file", str(bad), "--rules-file", "rules.toml"],
        stdin=json.dumps({"system_name": "Test System"}),
    )
    captured = capsys.readouterr()

    assert code == 2
    assert "dossier" in captured.err
    assert "UTF-8" in captured.err
    assert "fix:" in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""


def test_bom_prefixed_rules_file_is_read_as_clean_text(monkeypatch, tmp_path, capsys):
    """A Windows-editor BOM is stripped, not turned into a misleading finding.

    ``EF BB BF`` is a byte-order mark, not content: read as plain UTF-8 it lands
    as a stray ``U+FEFF`` at the start of the rules file, and TOML rejects it as
    ``Invalid statement (at line 1, column 1)``. The BOM run must answer exactly
    as the clean one.
    """
    root = _content_root(monkeypatch, tmp_path)
    _write(root / "dossier.md", DOSSIER)
    _write(root / "rules.toml", RULES)
    (root / "bom-rules.toml").write_bytes(b"\xef\xbb\xbf" + RULES.encode("utf-8"))
    payload = json.dumps({"system_name": "Test System"})

    plain_code = _run(
        [
            "validate-definition",
            "--dossier-file",
            "dossier.md",
            "--rules-file",
            "rules.toml",
        ],
        stdin=payload,
    )
    plain = capsys.readouterr()
    bom_code = _run(
        [
            "validate-definition",
            "--dossier-file",
            "dossier.md",
            "--rules-file",
            "bom-rules.toml",
        ],
        stdin=payload,
    )
    bom = capsys.readouterr()

    assert (bom_code, bom.out, bom.err) == (plain_code, plain.out, plain.err)
    assert "\ufeff" not in bom.out
    assert "Invalid TOML syntax" not in bom.err
    assert "UTF-8" not in bom.err


def test_bom_prefixed_dossier_is_saved_without_the_bom(
    monkeypatch, tmp_path, capsys, git_repo
):
    """The stripped BOM must not reach the dossier that gets committed."""
    root = git_repo(files={"README.md": "# content\n"})
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(root))
    monkeypatch.setenv("EDCG_AUTO_COMMIT", "false")
    (root / "bom-dossier.md").write_bytes(b"\xef\xbb\xbf" + DOSSIER.encode("utf-8"))
    _write(root / "rules.toml", RULES)

    code = _run(
        [
            "save-definition",
            "--dossier-file",
            "bom-dossier.md",
            "--rules-file",
            "rules.toml",
        ],
        stdin=json.dumps({"system_name": "Test System"}),
    )

    assert code == 0
    saved = (root / "context" / "systems" / "test-system.md").read_bytes()
    assert not saved.startswith(b"\xef\xbb\xbf")
    assert saved.decode("utf-8").replace("\r\n", "\n") == DOSSIER


def test_save_definition_normalises_a_crlf_dossier_file(
    monkeypatch, tmp_path, capsys, git_repo
):
    """D5 at the file boundary: a CRLF --dossier-file must not double endings.

    ``save_definition`` writes with ``newline="\\r\\n"``: a payload that still
    carries CRLF would land on disk as ``\\r\\r\\n``. The reader boundary
    normalises file-flag payloads like stdin ones, so the saved file carries
    single ``\\r\\n`` endings.
    """
    root = git_repo(files={"README.md": "# content\n"})
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(root))
    monkeypatch.setenv("EDCG_AUTO_COMMIT", "false")
    _write(root / "crlf-dossier.md", DOSSIER.replace("\n", "\r\n"))
    _write(root / "rules.toml", RULES.replace("\n", "\r\n"))

    code = _run(
        [
            "save-definition",
            "--dossier-file",
            "crlf-dossier.md",
            "--rules-file",
            "rules.toml",
        ],
        stdin=json.dumps({"system_name": "Test System"}),
    )

    assert code == 0
    saved = (root / "context" / "systems" / "test-system.md").read_bytes()
    assert b"\r\r\n" not in saved
    assert saved.decode("utf-8").replace("\r\n", "\n") == DOSSIER
    saved_rules = (root / "context" / "systems" / "test-system.rules.toml").read_bytes()
    assert b"\r\r\n" not in saved_rules
    assert saved_rules.decode("utf-8").replace("\r\n", "\n") == RULES


def test_save_definition_maps_flags_to_md_toml_keys(
    monkeypatch, tmp_path, capsys, git_repo
):
    root = git_repo(files={"README.md": "# content\n"})
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(root))
    monkeypatch.setenv("EDCG_AUTO_COMMIT", "true")
    dossier = _write(tmp_path / "dossier.md", DOSSIER)
    rules = _write(tmp_path / "rules.toml", RULES)

    code = _run(
        [
            "save-definition",
            "--dossier-file",
            str(dossier),
            "--rules-file",
            str(rules),
        ],
        stdin=json.dumps(
            {
                "system_name": "Test System",
                "commit_co_author": "Test <test@example.com>",
            }
        ),
    )
    captured = capsys.readouterr()
    result = json.loads(captured.out)

    assert code == 0
    assert captured.err == ""
    assert len(result["commit_hash"]) == 8
    # files_changed reports what the commit actually recorded, so the paths are
    # git's posix ones on every platform.
    assert result["files_changed"] == [
        "context/systems/test-system.md",
        "context/systems/test-system.rules.toml",
    ]
    # The file contents are the flag payloads, not the stdin fields.
    assert (root / "context" / "systems" / "test-system.md").read_text(
        encoding="utf-8"
    ).replace("\r\n", "\n") == DOSSIER
    assert (root / "context" / "systems" / "test-system.rules.toml").read_text(
        encoding="utf-8"
    ).replace("\r\n", "\n") == RULES
    message = run_git(root, "log", "-1", "--format=%B")
    assert message.startswith("edcg: scaffold Test System")
    assert "Co-authored-by: Test <test@example.com>" in message


def test_load_payload_files_fills_all_rules(monkeypatch, tmp_path):
    """--all-rules-file is wired even when the dossier has no all-rules uses.

    The end-to-end case cannot see this: ``all_rules`` is only consulted when
    the dossier needs it, so the flag could be ignored and the output would not
    change. This reads the merged payload directly.
    """
    root = _content_root(monkeypatch, tmp_path)
    _write(root / "dossier.md", DOSSIER)
    _write(root / "rules.toml", RULES)
    _write(root / "all_rules.toml", ALL_RULES)
    data = {"system_name": "Test System"}
    args = argparse.Namespace(
        dossier_file="dossier.md",
        rules_file="rules.toml",
        all_rules_file="all_rules.toml",
    )

    cli._load_payload_files(
        data,
        args,
        [
            ("dossier_file", "dossier"),
            ("rules_file", "rules"),
            ("all_rules_file", "all_rules"),
        ],
    )

    assert data == {
        "system_name": "Test System",
        "dossier": DOSSIER,
        "rules": RULES,
        "all_rules": ALL_RULES,
    }


def test_null_payload_field_does_not_conflict_with_its_file_flag(
    monkeypatch, tmp_path, capsys
):
    """Null already means absent everywhere else, so it cannot mean "supplied"."""
    root = _content_root(monkeypatch, tmp_path)
    _write(root / "dossier.md", DOSSIER)
    payload = {"system_name": "Test System", "dossier": None, "rules": RULES}

    code = _run(
        ["validate-definition", "--dossier-file", "dossier.md"],
        stdin=json.dumps(payload),
    )
    captured = capsys.readouterr()

    assert "given twice" not in captured.err
    assert code != 2
    from_files = json.loads(captured.out)

    # The file stood in for the null field: identical answer to passing it.
    assert _run(
        ["validate-definition"],
        stdin=json.dumps({**payload, "dossier": DOSSIER}),
    ) == code
    assert json.loads(capsys.readouterr().out) == from_files


def test_save_definition_relative_paths_resolve_from_content_root(
    monkeypatch, tmp_path, capsys, git_repo
):
    root = git_repo(files={"README.md": "# content\n"})
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(root))
    _write(root / "dossier.md", DOSSIER)
    _write(root / "rules.toml", RULES)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    code = _run(
        [
            "save-definition",
            "--dossier-file",
            "dossier.md",
            "--rules-file",
            "rules.toml",
        ],
        stdin=json.dumps({"system_name": "Test System"}),
    )
    captured = capsys.readouterr()

    assert code == 0
    assert "could not read" not in captured.err
    assert (root / "context" / "systems" / "test-system.md").read_text(
        encoding="utf-8"
    ).replace("\r\n", "\n") == DOSSIER
    assert (root / "context" / "systems" / "test-system.rules.toml").read_text(
        encoding="utf-8"
    ).replace("\r\n", "\n") == RULES
    # Nothing was read or written relative to the working directory.
    assert not (elsewhere / "context").exists()
