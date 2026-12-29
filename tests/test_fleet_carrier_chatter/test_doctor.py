"""Hermetic tests for the ``edcfc doctor`` command.

``doctor`` reports one line per environment/path check: ``OK``/``FAIL`` lines
with an indented ``fix:`` hint under failures, plus bare ``WARN`` lines for
optional files that never move the exit code. Exit 1 only when any check
fails. Every path is rooted under ``tmp_path`` via environment overrides.
"""

from __future__ import annotations

from edcfc import cli
from edcfc.common import config


def paths(tmp_path):
    return {
        "rules": (
            tmp_path
            / "context"
            / "fleet-carrier-events"
            / "edcopilot-fleet-carrier-chatter.rules.json"
        ),
        "family": (
            tmp_path
            / "generated"
            / "EdCoPilot.SpeechExtensions.Custom"
            / "Fleet-Carrier-Events.txt"
        ),
        "master": (
            tmp_path
            / "edcopilot"
            / "working"
            / "EDCoPilot.SpeechExtensions.txt"
        ),
        "custom": tmp_path / "edcopilot" / "User custom files",
        "live": (
            tmp_path
            / "edcopilot"
            / "User custom files"
            / "EDCoPilot.SpeechExtensions.Custom.txt"
        ),
    }


def set_roots(tmp_path, monkeypatch):
    """Pin both roots under ``tmp_path`` and create the custom-files folder."""
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(
        parents=True, exist_ok=True
    )


def write_master(tmp_path):
    master = paths(tmp_path)["master"]
    master.parent.mkdir(parents=True, exist_ok=True)
    master.write_text("<!-- master -->\n", encoding="utf-8")
    return master


def test_doctor_reports_ok_and_warns_when_absent(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    write_master(tmp_path)

    assert cli.main(["doctor"]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0].startswith("OK   python: Python ")
    assert lines[0].endswith("(3.14 or newer required)")
    assert (
        f"OK   content root: {tmp_path} (source: EDCFC_CONTENT_ROOT)"
        in lines
    )
    assert (
        f"OK   edcopilot root: {tmp_path / 'edcopilot'} "
        "(source: EDCFC_EDCOPILOT_ROOT)" in lines
    )
    assert f"OK   custom files folder: {p['custom']}" in lines
    folder_index = lines.index(
        f"OK   custom files folder: {p['custom']}"
    )
    assert lines[folder_index + 1] == (
        f"WARN runtime repo: {p['custom']} is not a git repository - push "
        f"keeps timestamped backups under {p['custom'] / 'backups'}"
    )
    assert f"OK   speech extensions master: {p['master']}" in lines
    assert f"WARN rules: not found - {p['rules']}" in lines
    assert f"WARN generated: not found - {p['family']}" in lines
    assert f"WARN speech extensions live: not found - {p['live']}" in lines
    # Optional state lines appear in the pinned order.
    assert lines.index(
        f"OK   speech extensions master: {p['master']}"
    ) < lines.index(f"WARN rules: not found - {p['rules']}")
    assert lines.index(f"WARN rules: not found - {p['rules']}") < lines.index(
        f"WARN generated: not found - {p['family']}"
    )
    assert lines.index(
        f"WARN generated: not found - {p['family']}"
    ) < lines.index(f"WARN speech extensions live: not found - {p['live']}")


def test_doctor_corrupt_rules_fails_with_fix(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    write_master(tmp_path)
    p["rules"].parent.mkdir(parents=True)
    p["rules"].write_text("{not json", encoding="utf-8")

    assert cli.main(["doctor"]) == 1

    lines = capsys.readouterr().out.splitlines()
    index = next(
        i for i, line in enumerate(lines) if line.startswith("FAIL rules:")
    )
    fix_line = lines[index + 1]
    assert fix_line.startswith("     fix: ")
    assert "repair or remove the corrupt rules file" in fix_line
    assert "edcfc rules commands" in fix_line


def test_doctor_missing_custom_files_folder_fails(
    tmp_path, clean_env, monkeypatch, capsys
):
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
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
    fix_line = lines[index + 1]
    assert fix_line.startswith("     fix: ")
    assert "User custom files" in fix_line


def test_doctor_runtime_repo_git_and_non_git_lines(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    write_master(tmp_path)

    # Non-git folder: bare WARN with the backup location, exit 0.
    assert cli.main(["doctor"]) == 0
    lines = capsys.readouterr().out.splitlines()
    folder_index = lines.index(
        f"OK   custom files folder: {p['custom']}"
    )
    assert lines[folder_index + 1] == (
        f"WARN runtime repo: {p['custom']} is not a git repository - push "
        f"keeps timestamped backups under {p['custom'] / 'backups'}"
    )

    # Git-backed folder: OK line with auto-commit on.
    (p["custom"] / ".git").mkdir()
    assert cli.main(["doctor"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert (
        f"OK   runtime repo: {p['custom']} "
        "(git repository; auto-commit on)" in lines
    )
    assert not any(line.startswith("WARN runtime repo:") for line in lines)

    # Same folder with auto-commit off.
    monkeypatch.setenv("EDCFC_AUTO_COMMIT", "off")
    assert cli.main(["doctor"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert (
        f"OK   runtime repo: {p['custom']} "
        "(git repository; auto-commit off)" in lines
    )
