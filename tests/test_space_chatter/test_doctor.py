"""Hermetic tests for the ``doctor`` command and the complete CLI parser.

``doctor`` reports one line per environment/path check: ``OK``/``FAIL`` lines
with an indented ``fix:`` hint under failures, plus bare ``WARN`` lines for
optional files that never move the exit code. Exit 1 only when any check
fails. Every path is rooted under ``tmp_path`` via environment overrides.
"""

from __future__ import annotations

import subprocess

import pytest
from edcsc import cli
from edcsc.common import config
from edcsc.state.events_rules import (
    default_events_rules,
    save_events_rules,
)
from edcsc.state.manifest import Manifest, save_manifest
from edcsc.state.rules import Rules, Theme, save_rules


def paths(tmp_path):
    return {
        "rules": (
            tmp_path
            / "context"
            / "space-chatter"
            / "edcopilot-space-chatter.rules.json"
        ),
        "manifest": (
            tmp_path
            / "context"
            / "space-chatter"
            / "edcopilot-space-chatter.manifest.json"
        ),
        "family": (
            tmp_path
            / "generated"
            / "EDCoPilot.SpaceChatter.Custom"
            / "Station-Chatter.txt"
        ),
        "master": tmp_path / "edcopilot" / "working" / "EDCoPilot.SpaceChatter.txt",
        "custom": tmp_path / "edcopilot" / "User custom files",
        "live": (
            tmp_path
            / "edcopilot"
            / "User custom files"
            / "EDCoPilot.SpaceChatter.Custom.txt"
        ),
        "events_rules": (
            tmp_path
            / "context"
            / "station-events"
            / "edcopilot-space-station-chatter.events.rules.json"
        ),
        "events_family": (
            tmp_path
            / "generated"
            / "EdCoPilot.SpeechExtensions.Custom"
            / "Station-Events.txt"
        ),
        "se_master": (
            tmp_path
            / "edcopilot"
            / "working"
            / "EDCoPilot.SpeechExtensions.txt"
        ),
        "se_live": (
            tmp_path
            / "edcopilot"
            / "User custom files"
            / "EDCoPilot.SpeechExtensions.Custom.txt"
        ),
    }


def set_roots(tmp_path, monkeypatch):
    """Pin both roots under ``tmp_path`` and create the custom-files folder."""
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(
        parents=True, exist_ok=True
    )


def test_doctor_healthy_env_exit_0_with_ok_lines(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)

    assert cli.main(["doctor"]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0].startswith("OK   python: Python ")
    assert lines[0].endswith("(3.14 or newer required)")
    assert (
        f"OK   content root: {tmp_path} (source: EDCSC_CONTENT_ROOT)" in lines
    )
    assert (
        f"OK   edcopilot root: {tmp_path / 'edcopilot'} "
        "(source: EDCSC_EDCOPILOT_ROOT)" in lines
    )
    assert f"OK   custom files folder: {p['custom']}" in lines
    folder_index = lines.index(f"OK   custom files folder: {p['custom']}")
    assert lines[folder_index + 1] == (
        f"WARN runtime repo: {p['custom']} is not a git repository - push "
        f"keeps timestamped backups under {p['custom'] / 'backups'}"
    )
    # Optional files are bare WARN lines and do not flip the exit code.
    assert (
        f"WARN master file: not found - {p['master']} "
        "(token validation limited to wiki tokens)" in lines
    )
    assert f"WARN rules file: not found - {p['rules']}" in lines
    assert f"WARN generated file: not found - {p['family']}" in lines
    assert f"WARN manifest: not found - {p['manifest']}" in lines


def test_doctor_missing_edcopilot_root_fails_with_fix(
    tmp_path, clean_env, monkeypatch, capsys
):
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    missing = tmp_path / "edcopilot"
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(missing))

    assert cli.main(["doctor"]) == 1

    lines = capsys.readouterr().out.splitlines()
    index = lines.index(
        f"FAIL edcopilot root: {missing} (source: EDCSC_EDCOPILOT_ROOT)"
    )
    fix_line = lines[index + 1]
    assert fix_line.startswith("     fix: ")
    assert "EDCSC_EDCOPILOT_ROOT" in fix_line
    assert "config" in fix_line


def test_doctor_missing_content_root_fails_with_fix(
    tmp_path, clean_env, monkeypatch, capsys
):
    missing = tmp_path / "missing-content-root"
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(missing))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(parents=True)

    assert cli.main(["doctor"]) == 1

    lines = capsys.readouterr().out.splitlines()
    index = lines.index(
        f"FAIL content root: {missing} (source: EDCSC_CONTENT_ROOT)"
    )
    fix_line = lines[index + 1]
    assert fix_line.startswith("     fix: ")
    assert "EDCSC_CONTENT_ROOT" in fix_line
    assert "content repo" in fix_line


def test_doctor_missing_custom_files_folder_fails_with_fix(
    tmp_path, clean_env, monkeypatch, capsys
):
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot").mkdir(parents=True)
    missing = tmp_path / "edcopilot" / "User custom files"

    assert cli.main(["doctor"]) == 1

    lines = capsys.readouterr().out.splitlines()
    assert any(
        line.startswith(f"FAIL custom files folder: {missing}")
        for line in lines
    )
    index = next(
        i
        for i, line in enumerate(lines)
        if line.startswith("FAIL custom files folder:")
    )
    assert lines[index + 1].startswith("     fix: ")


def test_doctor_corrupt_rules_file_fails_with_fix(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    p["rules"].parent.mkdir(parents=True)
    p["rules"].write_text("{not json", encoding="utf-8")

    assert cli.main(["doctor"]) == 1

    lines = capsys.readouterr().out.splitlines()
    index = next(
        i for i, line in enumerate(lines) if line.startswith("FAIL rules file:")
    )
    assert lines[index + 1].startswith("     fix: ")


def test_doctor_corrupt_manifest_fails_with_fix(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    p["manifest"].parent.mkdir(parents=True)
    p["manifest"].write_text("{not json", encoding="utf-8")

    assert cli.main(["doctor"]) == 1

    lines = capsys.readouterr().out.splitlines()
    index = next(
        i for i, line in enumerate(lines) if line.startswith("FAIL manifest:")
    )
    assert lines[index + 1].startswith("     fix: ")


def test_doctor_existing_optional_files_are_ok(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    p["master"].parent.mkdir(parents=True)
    p["master"].write_text(
        "[example]\n"
        "[<stationname>] Tower to <callsign>, report inbound.\n"
        "[\\example]\n",
        encoding="utf-8",
    )
    rules = Rules(
        total_conversations=1,
        min_turns=2,
        max_turns=3,
        themes=[Theme("routine", "Routine traffic.", count=1)],
    )
    save_rules(p["rules"], rules)
    p["family"].parent.mkdir(parents=True)
    p["family"].write_text(
        "[example]\n[<ship1>] hello\n[\\example]\n", encoding="utf-8"
    )
    save_manifest(p["manifest"], Manifest(blocks=[]))

    assert cli.main(["doctor"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert f"OK   master file: {p['master']}" in lines
    assert f"OK   rules file: {p['rules']}" in lines
    assert f"OK   generated file: {p['family']}" in lines
    assert f"OK   manifest: {p['manifest']}" in lines
    assert not any(
        line.startswith(
            (
                "WARN master file:",
                "WARN rules file:",
                "WARN generated file:",
                "WARN manifest:",
            )
        )
        for line in lines
    )


def test_doctor_runtime_repo_warn_uses_state_dir_and_keeps_exit_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    state = tmp_path / "state"
    monkeypatch.setenv("EDCSC_STATE_DIR", str(state))
    p = paths(tmp_path)

    assert cli.main(["doctor"]) == 0

    lines = capsys.readouterr().out.splitlines()
    folder_index = lines.index(f"OK   custom files folder: {p['custom']}")
    assert lines[folder_index + 1] == (
        f"WARN runtime repo: {p['custom']} is not a git repository - push "
        f"keeps timestamped backups under {state / 'backups'}"
    )


def test_doctor_runtime_repo_ok_for_git_backed_custom_folder(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    subprocess.run(
        ["git", "init", "-q"],
        cwd=p["custom"],
        check=True,
        capture_output=True,
    )

    assert cli.main(["doctor"]) == 0

    lines = capsys.readouterr().out.splitlines()
    folder_index = lines.index(f"OK   custom files folder: {p['custom']}")
    assert lines[folder_index + 1] == (
        f"OK   runtime repo: {p['custom']} (git repository; auto-commit on)"
    )
    assert not any(line.startswith("WARN runtime repo:") for line in lines)


def test_doctor_runtime_repo_ok_with_auto_commit_off(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    (p["custom"] / ".git").mkdir()
    monkeypatch.setenv("EDCSC_AUTO_COMMIT", "off")

    assert cli.main(["doctor"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert (
        f"OK   runtime repo: {p['custom']} (git repository; auto-commit off)"
        in lines
    )


def test_doctor_source_labels_default_and_config(
    tmp_path, clean_env, monkeypatch, capsys
):
    edcopilot = tmp_path / "edcopilot"
    (edcopilot / "User custom files").mkdir(parents=True)
    (tmp_path / config.CONFIG_FILE_NAME).write_text(
        f'[roots]\nedcopilot = "{edcopilot.as_posix()}"\n',
        encoding="utf-8",
    )

    assert cli.main(["doctor"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert f"OK   content root: {tmp_path} (source: default)" in lines
    assert f"OK   edcopilot root: {edcopilot} (source: config)" in lines


def test_doctor_reports_events_lines_when_absent_as_warn_exit_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)

    assert cli.main(["doctor"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert f"WARN events rules: not found - {p['events_rules']}" in lines
    assert f"WARN events generated: not found - {p['events_family']}" in lines
    assert (
        f"WARN speech extensions master: not found - {p['se_master']} "
        "(token validation limited to the shipped baseline)" in lines
    )
    assert f"WARN speech extensions live: not found - {p['se_live']}" in lines
    # The events lines come after the Space Chatter manifest line.
    manifest_index = next(
        i for i, line in enumerate(lines) if line.startswith("WARN manifest:")
    )
    events_rules_index = lines.index(
        f"WARN events rules: not found - {p['events_rules']}"
    )
    events_generated_index = lines.index(
        f"WARN events generated: not found - {p['events_family']}"
    )
    se_master_index = lines.index(
        f"WARN speech extensions master: not found - {p['se_master']} "
        "(token validation limited to the shipped baseline)"
    )
    se_live_index = lines.index(
        f"WARN speech extensions live: not found - {p['se_live']}"
    )
    assert manifest_index < events_rules_index < events_generated_index
    assert events_generated_index < se_master_index < se_live_index


def test_doctor_reports_events_ok_when_present(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    save_events_rules(p["events_rules"], default_events_rules())
    p["events_family"].parent.mkdir(parents=True)
    p["events_family"].write_text("", encoding="utf-8")
    p["se_master"].parent.mkdir(parents=True)
    p["se_master"].write_text("<!-- master -->\n", encoding="utf-8")
    p["se_live"].write_text("<!-- live -->\n", encoding="utf-8")

    assert cli.main(["doctor"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert f"OK   events rules: {p['events_rules']}" in lines
    assert f"OK   events generated: {p['events_family']}" in lines
    assert f"OK   speech extensions master: {p['se_master']}" in lines
    assert f"OK   speech extensions live: {p['se_live']}" in lines
    assert not any(
        line.startswith(
            (
                "WARN events rules:",
                "WARN events generated:",
                "WARN speech extensions master:",
                "WARN speech extensions live:",
            )
        )
        for line in lines
    )


def test_doctor_corrupt_events_rules_fails_with_fix(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    p["events_rules"].parent.mkdir(parents=True)
    p["events_rules"].write_text("{not json", encoding="utf-8")

    assert cli.main(["doctor"]) == 1

    lines = capsys.readouterr().out.splitlines()
    index = next(
        i
        for i, line in enumerate(lines)
        if line.startswith("FAIL events rules:")
    )
    fix_line = lines[index + 1]
    assert fix_line.startswith("     fix: ")
    assert "repair or remove the corrupt events rules file" in fix_line
    assert "edcsc events rules commands" in fix_line


def test_doctor_missing_speech_extensions_master_is_warn(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)

    assert cli.main(["doctor"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert (
        f"WARN speech extensions master: not found - {p['se_master']} "
        "(token validation limited to the shipped baseline)" in lines
    )


def test_help_lists_every_command(clean_env, capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["--help"])
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    for command in (
        "doctor",
        "rules",
        "validate",
        "content",
        "write",
        "push",
        "status",
        "version",
    ):
        assert command in out


def test_unknown_command_exits_2_with_empty_stdout(clean_env, capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["definitely-not-a-command"])
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "invalid choice" in captured.err
