"""Hermetic tests for the fleet-carrier-chatter CLI's basic surface.

Commands are invoked through the public entry point ``edcfc.cli.main``; every
environment case goes through monkeypatch via the ``clean_env`` fixture.
"""

from __future__ import annotations

import edcfc
from edcfc import cli


def test_version_prints_3_0_0(clean_env, capsys):
    assert cli.main(["version"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "4.0.0\n"
    assert captured.err == ""
    assert edcfc.__version__ == "4.0.0"


def test_no_command_prints_help_and_exits_0(clean_env, capsys):
    assert cli.main([]) == 0
    captured = capsys.readouterr()
    assert "usage:" in captured.out
    assert captured.err == ""


def test_parser_epilog_names_exit_codes():
    parser = cli.build_parser()
    assert parser.prog == "edcfc"
    assert parser.epilog == (
        "Exit codes: 0 success, 1 refused/findings, 2 usage error."
    )
