"""Hermetic tests for the ``edcpe doctor`` command.

``doctor`` reports one line per environment/path check: ``OK``/``FAIL`` lines
with an indented ``fix:`` hint under failures, plus bare ``WARN`` lines for
optional state and files that never move the exit code. Exit 1 only when any
check fails. Every path is rooted under ``tmp_path`` via environment overrides.
"""

from __future__ import annotations

import os

from edcpe import cli
from edcpe.common import config
from edcpe.state.profiles import new_profile
from edcpe.state.rules import (
    TargetOverride,
    Theme,
    default_rules,
    save_rules,
)
from edcpe.write.writer import write_content

SLUG = "grumpy-sailor"
LABEL = "Grumpy Sailor"
TAG = "FSSEarthlikeWorldDiscovered"
PROV = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
VERSION = "3.2.0"


def paths(tmp_path):
    return {
        "profiles_dir": tmp_path / "context" / "copilot-events" / "profiles",
        "rules": (
            tmp_path
            / "context"
            / "copilot-events"
            / "profiles"
            / f"{SLUG}.json"
        ),
        "active": tmp_path / "context" / "copilot-events" / "active.txt",
        "family": (
            tmp_path
            / "generated"
            / "EdCoPilot.SpeechExtensions.Custom"
            / f"Copilot-Events-{SLUG}.txt"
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
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(
        parents=True, exist_ok=True
    )


def write_master(tmp_path):
    master = paths(tmp_path)["master"]
    master.parent.mkdir(parents=True, exist_ok=True)
    master.write_text(
        "<!-- master fixture -->\n"
        f"@{TAG}\n"
        "Earthlike world found, <cmdrname>.\n",
        encoding="utf-8",
    )
    return master


def valid_rules():
    rules = default_rules()
    rules.label = LABEL
    rules.personality = ["Terse and dry."]
    rules.target_total = 0
    rules.target_overrides = [TargetOverride(pattern=TAG, count=1)]
    rules.themes = [Theme(name="life", description="Daily life.", count=1)]
    return rules


def seed_profile(rules=None, slug=SLUG, label=LABEL):
    rules = rules or valid_rules()
    new_profile(os.environ, slug, label)
    save_rules(config.profile_rules_path(os.environ, slug), rules)
    return rules


def seed_family(rules=None, slug=SLUG):
    rules = rules or valid_rules()
    write_content(
        {
            "blocks": [
                {"tag": TAG, "lines": ["Earthlike world found, <cmdrname>."]}
            ],
            "provenance": dict(PROV),
        },
        family_path=config.family_file_path(os.environ, slug),
        rules=rules,
        master_tokens={},
        master_present=True,
        default_prompted_by=None,
        version=VERSION,
    )
    return rules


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
        f"OK   content root: {tmp_path} (source: EDCPE_CONTENT_ROOT)"
        in lines
    )
    assert (
        f"OK   edcopilot root: {tmp_path / 'edcopilot'} "
        "(source: EDCPE_EDCOPILOT_ROOT)" in lines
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
    assert f"WARN profiles: none ({p['profiles_dir']})" in lines
    assert "WARN rules: no profile selected" in lines
    assert "WARN generated: not found (no profile)" in lines
    assert f"WARN speech extensions live: not found - {p['live']}" in lines
    # Optional state lines appear in the pinned order.
    assert lines.index(
        f"OK   speech extensions master: {p['master']}"
    ) < lines.index(f"WARN profiles: none ({p['profiles_dir']})")
    assert lines.index(
        f"WARN profiles: none ({p['profiles_dir']})"
    ) < lines.index("WARN rules: no profile selected")
    assert lines.index("WARN rules: no profile selected") < lines.index(
        "WARN generated: not found (no profile)"
    )
    assert lines.index("WARN generated: not found (no profile)") < lines.index(
        f"WARN speech extensions live: not found - {p['live']}"
    )


def test_doctor_missing_master_warns(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)

    assert cli.main(["doctor"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert (
        f"WARN speech extensions master: not found - {p['master']} "
        "(token validation limited to the shipped baseline)" in lines
    )


def test_doctor_corrupt_profile_json_fails_with_fix(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    write_master(tmp_path)
    seed_profile()
    p["rules"].write_text("{not json", encoding="utf-8")

    assert cli.main(["doctor"]) == 1

    lines = capsys.readouterr().out.splitlines()
    index = next(
        i for i, line in enumerate(lines) if line.startswith("FAIL rules:")
    )
    fix_line = lines[index + 1]
    assert fix_line.startswith("     fix: ")
    assert "repair or remove the corrupt rules file" in fix_line
    assert "edcpe rules commands" in fix_line


def test_doctor_corrupt_active_pointer_fails(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    write_master(tmp_path)
    seed_profile()
    p["active"].write_text("Bad\n", encoding="utf-8")

    assert cli.main(["doctor"]) == 1

    lines = capsys.readouterr().out.splitlines()
    index = next(
        i for i, line in enumerate(lines) if line.startswith("FAIL profiles:")
    )
    assert lines[index].startswith(
        f"FAIL profiles: corrupt active profile pointer {p['active']}: "
        "invalid profile slug 'Bad'"
    )
    fix_line = lines[index + 1]
    assert fix_line.startswith("     fix: ")
    assert "edcpe.py profile use" in fix_line
    assert "WARN rules: no profile selected" in lines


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
    monkeypatch.setenv("EDCPE_AUTO_COMMIT", "off")
    assert cli.main(["doctor"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert (
        f"OK   runtime repo: {p['custom']} "
        "(git repository; auto-commit off)" in lines
    )


def test_doctor_missing_custom_files_folder_fails(
    tmp_path, clean_env, monkeypatch, capsys
):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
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


def test_doctor_rules_configured_with_problems_warns(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    write_master(tmp_path)
    seed_profile(rules=default_rules())

    assert cli.main(["doctor"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert "WARN rules: no themes are configured" in lines
    assert not any(line.startswith("FAIL rules:") for line in lines)
    assert f"WARN generated: not found - {p['family']}" in lines


def test_doctor_all_good_exit_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    p = paths(tmp_path)
    write_master(tmp_path)
    rules = seed_profile()
    seed_family(rules)
    p["live"].write_text("<!-- live -->\n", encoding="utf-8")

    assert cli.main(["doctor"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert not any(line.startswith("FAIL ") for line in lines)
    assert f"OK   profiles: 1 profile(s), active: {SLUG}" in lines
    assert f"OK   rules: {p['rules']}" in lines
    assert f"OK   generated: {p['family']}" in lines
    assert f"OK   speech extensions live: {p['live']}" in lines


def test_doctor_content_root_missing_fails(
    tmp_path, clean_env, monkeypatch, capsys
):
    missing_root = tmp_path / "missing-content"
    edcopilot = tmp_path / "edcopilot"
    (edcopilot / "User custom files").mkdir(parents=True)
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(missing_root))
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(edcopilot))

    assert cli.main(["doctor"]) == 1
    lines = capsys.readouterr().out.splitlines()
    index = next(
        i
        for i, line in enumerate(lines)
        if line.startswith("FAIL content root:")
    )
    fix_line = lines[index + 1]
    assert fix_line.startswith("     fix: ")
    assert "EDCPE_CONTENT_ROOT" in fix_line
