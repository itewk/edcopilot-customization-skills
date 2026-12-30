"""Hermetic tests for the copilot-events CLI's basic surface.

Commands are invoked through the public entry point ``edcpe.cli.main``; every
environment case goes through monkeypatch via the ``clean_env`` fixture.
"""

from __future__ import annotations

import edcpe
from edcpe import cli


def test_version_prints_3_2_0(clean_env, capsys):
    assert cli.main(["version"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "4.0.0\n"
    assert captured.err == ""
    assert edcpe.__version__ == "4.0.0"


def test_no_command_prints_help_and_exits_0(clean_env, capsys):
    assert cli.main([]) == 0
    captured = capsys.readouterr()
    assert "usage:" in captured.out
    assert captured.err == ""


def test_parser_epilog_and_profile_option():
    parser = cli.build_parser()
    assert parser.prog == "edcpe"
    assert parser.epilog == (
        "Exit codes: 0 success, 1 refused/findings, 2 usage error."
    )
    args = parser.parse_args(["--profile", "calm-edie", "rules", "show"])
    assert args.profile == "calm-edie"
    assert args.command == "rules"
    assert parser.parse_args(["rules", "show"]).profile is None


def test_help_flag_exits_0(capsys):
    try:
        cli.build_parser().parse_args(["--help"])
    except SystemExit as raised:
        assert raised.code == 0
    else:  # pragma: no cover - argparse always exits on --help
        raise AssertionError("--help did not raise SystemExit")
    assert "usage:" in capsys.readouterr().out
