import argparse
import io
import sys
from edcshared.cli_support import (
    command_version, diagnose, format_percent, normalize_percent, parse_bool,
    parse_int, read_payload, report_line, run_main, usage_error, warn_line,
)

def test_report_warn_diagnose_lines(capsys):
    assert report_line("python", True, "3.14") is True
    assert report_line("git", False, "missing", "install git") is False
    warn_line("logs", "not found")
    assert capsys.readouterr().out.splitlines() == [
        "OK   python: 3.14", "FAIL git: missing", "     fix: install git", "WARN logs: not found",
    ]
    assert diagnose("bad", "fix it") == 1
    assert capsys.readouterr().err.splitlines() == ["error: bad", "fix: fix it"]
    assert usage_error("edcpe: ", "nope") == 2
    assert capsys.readouterr().err.splitlines() == ["edcpe: nope"]

def test_parsers_and_percent_formatting():
    assert parse_bool(" TRUE ") is True and parse_bool("no") is None
    assert parse_int("-12") == -12 and parse_int("1_0") is None
    assert normalize_percent(5.0) == 5 and isinstance(normalize_percent(5.5), float)
    assert format_percent(5.0) == "5" and format_percent(5.5) == "5.5"

def test_read_payload_file_stdin_and_refusal(tmp_path, monkeypatch, capsys):
    path = tmp_path / "p.json"
    path.write_text("\ufeff{}", encoding="utf-8")
    assert read_payload(str(path)) == "{}"
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"a": 1}'))
    assert read_payload("-") == '{"a": 1}'
    assert read_payload(str(tmp_path / "missing")) is None
    err = capsys.readouterr().err
    assert err.startswith("error: cannot read the payload:")

def test_command_version_and_run_main(capsys):
    assert command_version(object(), "9.9.9") == 0
    assert capsys.readouterr().out.strip() == "9.9.9"
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command")
    p = sub.add_parser("hi")
    p.set_defaults(func=lambda args: 7)
    assert run_main(lambda: parser, ["hi"]) == 7
    assert run_main(lambda: parser, []) == 0
