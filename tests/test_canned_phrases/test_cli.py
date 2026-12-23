"""Hermetic tests for the canned-phrases CLI's wired commands.

Commands are invoked through the public entry point ``edcph.cli.main``; every
environment case goes through monkeypatch (the ``clean_env`` fixture clears
this skill's EDCPH_* names and the sibling's EDCG_* fallbacks), so the
developer's real environment never leaks into an assertion.
"""

from __future__ import annotations

import pytest
from edcph import cli


def test_doctor_exits_0_when_the_roots_exist(clean_env, monkeypatch, capsys):
    root = clean_env / "edcopilot"
    root.mkdir()
    journal = clean_env / "journals"
    journal.mkdir()
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    monkeypatch.setenv("EDCPH_JOURNAL_DIR", str(journal))

    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "OK   python:" in out
    assert f"OK   edcopilot root: {root} (source: EDCPH_EDCOPILOT_ROOT)" in out
    assert f"OK   journal: {journal}" in out


def test_doctor_exits_1_when_the_edcopilot_root_is_missing(
    clean_env, monkeypatch, capsys
):
    missing = clean_env / "no-such-root"
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(missing))
    # F-7: pin the state dir too, so the rules-file check resolves against a
    # tmp path rather than the developer's real state directory.
    monkeypatch.setenv("EDCPH_STATE_DIR", str(clean_env / "state"))

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert f"FAIL edcopilot root: {missing} does not exist" in out
    assert "EDCPH_EDCOPILOT_ROOT" in out
    assert any(
        line.startswith("     fix:") for line in out.splitlines()
    ), "a FAIL line must carry an indented fix hint"


def test_doctor_warn_lines_never_flip_the_exit_code(clean_env, monkeypatch, capsys):
    """A healthy root plus absent journal/file checks exits 0 despite WARNs.

    The journal check resolves through the real user profile and may or may not
    find a directory; either way the three file WARN lines (the tmp root is
    empty, so they are deterministic) must not move the exit status.
    """
    root = clean_env / "edcopilot"
    root.mkdir()
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    # F-7: pin the state dir so the rules-file check is hermetic too.
    monkeypatch.setenv("EDCPH_STATE_DIR", str(clean_env / "state"))

    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    warn_lines = [line for line in out.splitlines() if line.startswith("WARN ")]
    assert any("WARN custom file:" in line for line in warn_lines)
    assert any("WARN master file:" in line for line in warn_lines)
    assert any("WARN rules file:" in line for line in warn_lines)


def test_doctor_content_root_source_labels(clean_env, monkeypatch, capsys):
    """The content-root line reports which environment variable supplied it.

    The rules file resolves through the content root, so doctor checks it the
    same way as the EDCoPilot root: a writable root is an OK line carrying
    its source; nothing configured means the working directory.
    """
    root = clean_env / "edcopilot"
    root.mkdir()
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))

    # Nothing configured: the working directory is the content root.
    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert f"OK   content root: {clean_env} (source: default)" in out

    # This skill's override wins.
    content = clean_env / "content"
    content.mkdir()
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert f"OK   content root: {content} (source: EDCPH_CONTENT_ROOT)" in out

    # The sibling's name is the fallback.
    monkeypatch.delenv("EDCPH_CONTENT_ROOT")
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content))
    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert f"OK   content root: {content} (source: EDCG_CONTENT_DEFINITIONS_ROOT)" in out


def test_doctor_fails_when_content_root_is_missing(clean_env, monkeypatch, capsys):
    """A configured content root that does not exist is a FAIL (exit 1)."""
    root = clean_env / "edcopilot"
    root.mkdir()
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(clean_env / "no-such-content"))

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "FAIL content root:" in out
    assert any(
        line.startswith("     fix:") for line in out.splitlines()
    ), "a FAIL line must carry an indented fix hint"


def test_bare_install_and_rules_calls_are_usage_errors(
    clean_env, monkeypatch, capsys
):
    """``install`` now requires ``--payload``: argparse owns the usage error.

    (scan joined the wired commands in Task 4; its tests live in
    test_scan_coverage.py. ``rules`` joined in Task 5: its tests live in
    test_rules.py. ``validate`` joined in Task 6: its tests live in
    test_validate.py. ``install`` joined in Task 7: its tests live in
    test_install.py. A bare ``rules`` call still exits 2, as a usage error
    for the missing subcommand; a bare ``install`` call exits 2 via
    argparse's required ``--payload`` flag, raising SystemExit.)

    F-7: both state-dir and edcopilot-root env vars are pinned to tmp paths
    so the resolver chain never falls through to the developer's real
    ``C:/EDCoPilot`` or ``%USERPROFILE%`` defaults.
    """
    monkeypatch.setenv("EDCPH_STATE_DIR", str(clean_env / "state"))
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))

    with pytest.raises(SystemExit) as raised:
        cli.main(["install"])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.err.strip(), "install wrote nothing to stderr"
    assert "--payload" in captured.err
    assert captured.out == "", "install wrote to stdout"

    assert cli.main(["rules"]) == 2
    captured = capsys.readouterr()
    assert captured.err.strip()
    assert captured.out == ""
