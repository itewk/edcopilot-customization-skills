"""Hermetic tests for the copilot-events family CLI commands.

Covers ``edcpe validate [--live]``, ``content``, ``write --payload``,
``push [--co-author]``, ``filter-report [--tag]`` and the usage / help
surface. Every path is pinned under ``tmp_path`` via ``EDCPE_CONTENT_ROOT``
and ``EDCPE_EDCOPILOT_ROOT`` so no real EDCoPilot or content folder is
touched.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from edcpe import cli
from edcpe.common import config
from edcpe.common.attribution import render_attribution
from edcpe.state.profiles import new_profile
from edcpe.state.rules import (
    FilterQuota,
    TargetOverride,
    Theme,
    default_rules,
    save_rules,
)
from edcpe.write.writer import PushResult, write_content
from support import FixedStdin, run_git

REPO_ROOT = Path(__file__).resolve().parents[2]
README_ASSET = (
    REPO_ROOT
    / "skills"
    / "edcopilot-copilot-events"
    / "assets"
    / "generated-readme.md"
)

PROFILE = "test-profile"
TAG = "FSSEarthlikeWorldDiscovered"
EVENT_TAG = "EventDocked"
LINE = "Earthlike world found, <cmdrname>."
PROV = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
VERSION = "4.0.0"

MASTER_TEXT = (
    "<!-- shipped SpeechExtensions master fixture -->\n"
    f"@{TAG}\n"
    "Earthlike world found, <cmdrname>.\n"
    "\n"
    f"@{EVENT_TAG}\n"
    "Docked at station.\n"
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def set_roots(tmp_path, monkeypatch):
    """Pin both roots under ``tmp_path`` and create the custom files folder."""
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(
        parents=True, exist_ok=True
    )
    return tmp_path


def write_master(tmp_path):
    """Create the SpeechExtensions master so token checks are error-level."""
    master = config.speech_extensions_master_file_path(os.environ)
    master.parent.mkdir(parents=True, exist_ok=True)
    master.write_text(MASTER_TEXT, encoding="utf-8")
    return master


def valid_rules(*, label="", overrides=None, filters=None, themes=None):
    rules = default_rules()
    rules.label = label
    rules.personality = ["Terse and dry."]
    rules.target_total = 0
    rules.target_overrides = list(
        overrides if overrides is not None else [TargetOverride(TAG, 1)]
    )
    rules.themes = list(
        themes
        if themes is not None
        else [Theme(name="life", description="Daily life.", count=1)]
    )
    rules.filters = list(filters or [])
    return rules


def seed_profile(slug=PROFILE, rules=None):
    """Create a profile (setting active when none) with the given rules."""
    rules = rules or valid_rules()
    new_profile(os.environ, slug, rules.label or None)
    save_rules(config.profile_rules_path(os.environ, slug), rules)
    return rules


def family_text(tag=TAG, lines=(LINE,), version=VERSION, provenance=PROV):
    prompted, authored = render_attribution(
        provenance["prompted_by"],
        provenance["model"],
        provenance["thinking_level"],
        version,
    )
    return "\n".join([prompted, authored, f"@{tag}", *lines]) + "\n"


def write_family(rules, blocks, slug=PROFILE):
    return write_content(
        {"blocks": blocks, "provenance": dict(PROV)},
        family_path=config.family_file_path(os.environ, slug),
        rules=rules,
        master_tokens={},
        master_present=True,
        default_prompted_by=None,
        version=VERSION,
    )


def seed_family(rules=None, slug=PROFILE, tag=TAG, lines=(LINE,)):
    rules = rules or valid_rules()
    write_family(rules, [{"tag": tag, "lines": list(lines)}], slug)
    return rules


def write_payload(tmp_path, payload, name="payload.json"):
    path = tmp_path / name
    path.write_text(
        payload if isinstance(payload, str) else json.dumps(payload),
        encoding="utf-8",
    )
    return path


def assert_refused(captured):
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert any(line.startswith("error:") for line in lines)
    assert any(line.startswith("fix:") for line in lines)
    assert "Traceback" not in captured.err


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------


def test_validate_clean_and_error_exit_codes(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    seed_family()

    assert cli.main(["validate"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""

    family = config.family_file_path(os.environ, PROFILE)
    family.write_text(
        family_text(lines=("Unknown <notatoken> here.",)),
        encoding="utf-8",
    )

    assert cli.main(["validate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "notatoken" in captured.err


def test_validate_live_ignores_foreign_content(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    live = config.speech_extensions_custom_file_path(os.environ)
    prompted, authored = render_attribution(
        PROV["prompted_by"],
        PROV["model"],
        PROV["thinking_level"],
        VERSION,
    )
    live.write_text(
        "<!-- user header\n"
        "@RandomShipName\n"
        "Unowned <weird> [example] \U0001f680\n"
        "\n"
        f"{prompted}\n"
        f"{authored}\n"
        f"@{TAG}\n"
        f"{LINE}\n",
        encoding="utf-8",
    )

    assert cli.main(["validate", "--live"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""

    # A foreign block on an owned tag is a live conflict.
    with live.open("a", encoding="utf-8") as handle:
        handle.write(f"\n@{EVENT_TAG}\nForeign line.\n")
    assert cli.main(["validate", "--live"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "live block is not attributed" in captured.err


def test_validate_missing_file_treated_as_empty(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile(rules=valid_rules(overrides=[]))

    assert cli.main(["validate"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_validate_missing_master_prints_warning_exit_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    seed_family()

    assert cli.main(["validate"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "warning: master file not found" in captured.err
    assert "error:" not in captured.err


def test_validate_corrupt_rules_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    rules_path = config.profile_rules_path(os.environ, PROFILE)
    rules_path.write_text("{broken", encoding="utf-8")
    family = config.family_file_path(os.environ, PROFILE)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_bytes(b"\xff\xfe\x00")

    assert cli.main(["validate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "not valid UTF-8" in captured.err
    assert f"corrupt rules file {rules_path}" in captured.err
    assert "Traceback" not in captured.err


def test_validate_profile_override_selects_other_family(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile(
        "grumpy-sailor", valid_rules(overrides=[TargetOverride(TAG, 1)])
    )
    seed_family(
        rules=valid_rules(overrides=[TargetOverride(TAG, 1)]),
        slug="grumpy-sailor",
    )
    seed_profile(
        "calm-edie", valid_rules(overrides=[TargetOverride(EVENT_TAG, 1)])
    )
    calm_family = config.family_file_path(os.environ, "calm-edie")
    calm_family.parent.mkdir(parents=True, exist_ok=True)
    calm_family.write_text(
        family_text(tag=EVENT_TAG, lines=("Unknown <notatoken> here.",)),
        encoding="utf-8",
    )

    # The active profile (the first created) validates clean.
    assert cli.main(["validate"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""

    # The root --profile override selects the other profile's family.
    assert cli.main(["--profile", "calm-edie", "validate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "notatoken" in captured.err


# ---------------------------------------------------------------------------
# content
# ---------------------------------------------------------------------------


def test_content_json_and_missing(tmp_path, clean_env, monkeypatch, capsys):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    seed_family()
    family = config.family_file_path(os.environ, PROFILE)

    assert cli.main(["content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    document = json.loads(captured.out)
    assert document == {
        "present": True,
        "profile": PROFILE,
        "family_path": str(family),
        "blocks": [
            {
                "tag": TAG,
                "lines": [LINE],
                "provenance": dict(PROV),
            }
        ],
        "tags": {TAG: 1},
    }

    family.unlink()
    assert cli.main(["content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "present": False,
        "profile": PROFILE,
        "family_path": str(family),
        "blocks": [],
        "tags": {},
    }


def test_content_profile_override(tmp_path, clean_env, monkeypatch, capsys):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile("grumpy-sailor")
    seed_family(slug="grumpy-sailor")
    seed_profile(
        "calm-edie", valid_rules(overrides=[TargetOverride(EVENT_TAG, 1)])
    )
    seed_family(
        rules=valid_rules(overrides=[TargetOverride(EVENT_TAG, 1)]),
        slug="calm-edie",
        tag=EVENT_TAG,
        lines=("Docked at station.",),
    )

    assert cli.main(["content"]) == 0
    assert json.loads(capsys.readouterr().out)["profile"] == "grumpy-sailor"
    assert cli.main(["--profile", "calm-edie", "content"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["profile"] == "calm-edie"
    assert document["family_path"] == str(
        config.family_file_path(os.environ, "calm-edie")
    )
    assert document["tags"] == {EVENT_TAG: 1}


def test_content_corrupt_family_refused(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    family = config.family_file_path(os.environ, PROFILE)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_text("stray text\n", encoding="utf-8")

    assert cli.main(["content"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "outside any tag block" in captured.err


def test_content_fresh_root_without_profiles_is_empty_document(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)

    assert cli.main(["content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        json.dumps(
            {
                "present": False,
                "profile": None,
                "family_path": None,
                "blocks": [],
                "tags": {},
            },
            indent=2,
        )
        + "\n"
    )


def test_content_missing_explicit_profile_refused(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)

    assert cli.main(["--profile", PROFILE, "content"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "does not exist" in captured.err


def test_content_env_profile_missing_refuses_and_blank_is_absent(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    monkeypatch.setenv("EDCPE_PROFILE", PROFILE)

    assert cli.main(["content"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "does not exist" in captured.err

    monkeypatch.setenv("EDCPE_PROFILE", "   ")
    assert cli.main(["content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        json.dumps(
            {
                "present": False,
                "profile": None,
                "family_path": None,
                "blocks": [],
                "tags": {},
            },
            indent=2,
        )
        + "\n"
    )


def test_content_corrupt_active_pointer_refused(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    config.active_profile_path(os.environ).write_text(
        "Bad\n", encoding="utf-8"
    )

    assert cli.main(["content"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "corrupt active profile pointer" in captured.err


def test_content_multiple_profiles_without_active_pointer_refused(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile("grumpy-sailor")
    seed_profile("calm-edie")
    config.active_profile_path(os.environ).unlink()

    assert cli.main(["content"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "no active profile" in captured.err


# ---------------------------------------------------------------------------
# write
# ---------------------------------------------------------------------------


def test_write_success_refreshes_readme_and_prints_summary(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    payload = write_payload(
        tmp_path,
        {
            "blocks": [{"tag": TAG, "lines": [LINE]}],
            "provenance": dict(PROV),
        },
    )

    assert cli.main(["write", "--payload", str(payload)]) == 0
    captured = capsys.readouterr()
    family = config.family_file_path(os.environ, PROFILE)
    assert captured.err == ""
    assert captured.out == (
        f"edcpe: wrote 1 tag block(s), 1 phrase(s); file: {family}\n"
    )
    assert family.is_file()
    readme = config.generated_readme_path(os.environ)
    assert readme.read_bytes() == README_ASSET.read_bytes()


def test_write_from_stdin(tmp_path, clean_env, monkeypatch, capsys):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()

    stdin = json.dumps(
        {
            "blocks": [{"tag": TAG, "lines": [LINE]}],
            "provenance": dict(PROV),
        }
    )
    monkeypatch.setattr("sys.stdin", FixedStdin(stdin))
    assert cli.main(["write", "--payload", "-"]) == 0
    captured = capsys.readouterr()
    family = config.family_file_path(os.environ, PROFILE)
    assert captured.err == ""
    assert captured.out == (
        f"edcpe: wrote 1 tag block(s), 1 phrase(s); file: {family}\n"
    )
    assert family.is_file()


def test_write_invalid_payload_prints_error_fix_pairs_and_writes_nothing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    payload = write_payload(
        tmp_path,
        {
            "blocks": [
                {
                    "tag": "NotAnOwnedTag",
                    "lines": [LINE],
                    "provenance": dict(PROV),
                }
            ]
        },
    )

    assert cli.main(["write", "--payload", str(payload)]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    errors = [
        line
        for line in captured.err.splitlines()
        if line.startswith("error:")
    ]
    fixes = [
        line for line in captured.err.splitlines() if line.startswith("fix:")
    ]
    assert len(errors) == len(fixes) >= 1
    assert "NotAnOwnedTag" in captured.err
    assert not config.family_file_path(os.environ, PROFILE).exists()
    assert not config.generated_readme_path(os.environ).exists()


def test_write_bad_json_and_missing_payload_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    payload = write_payload(tmp_path, "{not json")

    assert cli.main(["write", "--payload", str(payload)]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "not valid JSON" in captured.err
    assert not config.family_file_path(os.environ, PROFILE).exists()

    missing = tmp_path / "missing-payload.json"
    assert cli.main(["write", "--payload", str(missing)]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "cannot read the payload" in captured.err


def test_write_corrupt_rules_exit_1(tmp_path, clean_env, monkeypatch, capsys):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    rules_path = config.profile_rules_path(os.environ, PROFILE)
    rules_path.write_text("{broken", encoding="utf-8")
    payload = write_payload(
        tmp_path,
        {
            "blocks": [{"tag": TAG, "lines": [LINE]}],
            "provenance": dict(PROV),
        },
    )

    assert cli.main(["write", "--payload", str(payload)]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "corrupt rules file" in captured.err
    assert not config.family_file_path(os.environ, PROFILE).exists()


def test_write_missing_master_prints_warning_and_still_exits_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    payload = write_payload(
        tmp_path,
        {
            "blocks": [{"tag": TAG, "lines": [LINE]}],
            "provenance": dict(PROV),
        },
    )

    assert cli.main(["write", "--payload", str(payload)]) == 0
    captured = capsys.readouterr()
    family = config.family_file_path(os.environ, PROFILE)
    warnings = [
        line
        for line in captured.err.splitlines()
        if line.startswith("warning:")
    ]
    assert any("master file not found" in line for line in warnings)
    assert "error:" not in captured.err
    assert captured.out == (
        f"edcpe: wrote 1 tag block(s), 1 phrase(s); file: {family}\n"
    )
    assert family.is_file()


# ---------------------------------------------------------------------------
# push
# ---------------------------------------------------------------------------


def test_push_success_prints_output_and_validates_first(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    seed_family()
    live = config.speech_extensions_custom_file_path(os.environ)
    original = b"<!-- header -->\n"
    live.write_bytes(original)

    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith(
        "edcpe: pushed 1 tag block(s); backup: "
    )
    backup_path = Path(captured.out.strip().split("backup: ", 1)[1])
    assert backup_path.is_file()
    assert backup_path.read_bytes() == original
    live_text = live.read_text(encoding="utf-8")
    assert "<!-- header -->" in live_text
    assert f"@{TAG}" in live_text
    assert LINE in live_text

    # A second push is an unchanged no-op.
    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "edcpe: live copilot blocks already up to date "
        "(1 block(s)); no backup or commit\n"
    )


def test_push_refuses_on_validation_error_before_writing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    family = config.family_file_path(os.environ, PROFILE)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_text(
        family_text(lines=("Unknown <notatoken> here.",)), encoding="utf-8"
    )
    live = config.speech_extensions_custom_file_path(os.environ)
    sentinel = b"<!-- untouched -->\n"
    live.write_bytes(sentinel)

    assert cli.main(["push"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "notatoken" in captured.err
    assert (
        "refusing to push: the generated copilot family file does not "
        "validate" in captured.err
    )
    assert any(
        line.startswith("fix:") for line in captured.err.splitlines()
    )
    assert live.read_bytes() == sentinel
    assert not (config.state_dir(os.environ) / "backups").exists()


def test_push_unchanged_prints_up_to_date(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    seed_family()

    # First push creates the live file (no previous content to back up).
    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    assert captured.out == (
        "edcpe: pushed 1 tag block(s); no previous live content to back up\n"
    )

    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "edcpe: live copilot blocks already up to date "
        "(1 block(s)); no backup or commit\n"
    )


def test_push_missing_family_diagnosed(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    # With no configured targets the empty family validates clean, so the
    # missing family is caught by push_family's FileNotFoundError.
    seed_profile(rules=valid_rules(overrides=[]))
    family = config.family_file_path(os.environ, PROFILE)

    assert cli.main(["push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert f"generated copilot family file not found: {family}" in captured.err
    assert "run edcpe.py write --payload <file> first" in captured.err

    # With a configured target the missing family fails validation first.
    save_rules(
        config.profile_rules_path(os.environ, PROFILE),
        valid_rules(overrides=[TargetOverride(TAG, 1)]),
    )
    assert cli.main(["push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "refusing to push" in captured.err


def test_push_missing_master_prints_warning_and_still_exits_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    seed_family()

    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    warnings = [
        line
        for line in captured.err.splitlines()
        if line.startswith("warning:")
    ]
    assert any("master file not found" in line for line in warnings)
    assert "error:" not in captured.err
    assert captured.out == (
        "edcpe: pushed 1 tag block(s); no previous live content to back up\n"
    )
    live = config.speech_extensions_custom_file_path(os.environ)
    assert live.is_file()
    assert f"@{TAG}" in live.read_text(encoding="utf-8")


def test_push_usage_error_exit_2_without_output(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["push", "--not-a-flag"])
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_push_output_variants_runtime_and_auto_commit(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    seed_family()
    live = config.speech_extensions_custom_file_path(os.environ)

    results = [
        (
            PushResult(
                file_path=live,
                backup_path=None,
                bytes_written=10,
                blocks_written=2,
                commit_hash="abc1234",
                unchanged=False,
                runtime_repo=True,
            ),
            "edcpe: pushed 2 tag block(s); runtime commit: abc1234\n",
            True,
        ),
        (
            PushResult(
                file_path=live,
                backup_path=None,
                bytes_written=10,
                blocks_written=2,
                commit_hash=None,
                unchanged=False,
                runtime_repo=True,
            ),
            "edcpe: pushed 2 tag block(s); auto-commit disabled: commit the "
            "live file in the runtime repository\n",
            False,
        ),
        (
            PushResult(
                file_path=live,
                backup_path=Path("backups") / "backup.txt",
                bytes_written=10,
                blocks_written=2,
                commit_hash=None,
                unchanged=False,
                runtime_repo=False,
            ),
            (
                "edcpe: pushed 2 tag block(s); backup: backups"
                f"{os.sep}backup.txt\n"
            ),
            True,
        ),
        (
            PushResult(
                file_path=live,
                backup_path=None,
                bytes_written=10,
                blocks_written=2,
                commit_hash=None,
                unchanged=False,
                runtime_repo=False,
            ),
            "edcpe: pushed 2 tag block(s); no previous live content to back "
            "up\n",
            True,
        ),
        (
            PushResult(
                file_path=live,
                backup_path=None,
                bytes_written=0,
                blocks_written=2,
                commit_hash=None,
                unchanged=True,
                runtime_repo=False,
            ),
            "edcpe: live copilot blocks already up to date (2 block(s)); no "
            "backup or commit\n",
            True,
        ),
    ]
    for result, expected, auto_commit in results:
        if auto_commit:
            monkeypatch.delenv("EDCPE_AUTO_COMMIT", raising=False)
        else:
            monkeypatch.setenv("EDCPE_AUTO_COMMIT", "off")
        monkeypatch.setattr(
            cli, "push_family", lambda *a, _r=result, **k: _r
        )
        assert cli.main(["push"]) == 0
        captured = capsys.readouterr()
        assert captured.err == ""
        assert captured.out == expected


def test_push_co_author_propagates_to_runtime_commit(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile()
    seed_family()
    live = config.speech_extensions_custom_file_path(os.environ)
    original = b"<!-- header -->\n"
    live.write_bytes(original)
    runtime_repo = live.parent
    run_git(runtime_repo, "init", "-q", "-b", "main")
    for key, value in (
        ("user.name", "Test User"),
        ("user.email", "test@example.com"),
        ("core.autocrlf", "false"),
        ("commit.gpgsign", "false"),
    ):
        run_git(runtime_repo, "config", key, value)
    run_git(runtime_repo, "add", "-A")
    run_git(runtime_repo, "commit", "-q", "-m", "initial")
    initial_head = run_git(runtime_repo, "rev-parse", "HEAD").strip()

    # A clean git-backed runtime repo refuses without --co-author and leaves
    # the live bytes and repository untouched.
    assert cli.main(["push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "--co-author" in captured.err
    assert live.read_bytes() == original
    assert run_git(runtime_repo, "rev-parse", "HEAD").strip() == initial_head
    assert (
        run_git(
            runtime_repo, "status", "--porcelain", "--untracked-files=all"
        )
        == ""
    )

    co_author = (
        "🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>"
    )
    assert cli.main(["push", "--co-author", co_author]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith(
        "edcpe: pushed 1 tag block(s); runtime commit: "
    )
    assert f"@{TAG}" in live.read_text(encoding="utf-8")
    message = run_git(runtime_repo, "log", "-1", "--format=%B")
    assert "feat: deploy copilot events custom file" in message
    assert f"Co-authored-by: {co_author}" in message
    assert (
        run_git(
            runtime_repo, "status", "--porcelain", "--untracked-files=all"
        )
        == ""
    )


# ---------------------------------------------------------------------------
# filter-report
# ---------------------------------------------------------------------------


def test_filter_report_prints_lines_and_exits_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    rules = valid_rules(
        label="Test Profile",
        overrides=[TargetOverride(TAG, 2)],
        themes=[Theme(name="life", description="Daily life.", count=2)],
        filters=[
            FilterQuota(name="allbusiness", count=1),
            FilterQuota(name="profanity", count=1),
            FilterQuota(name="innuendo", count=1),
        ],
    )
    seed_profile(rules=rules)
    seed_family(
        rules=rules,
        lines=(
            "(allbusiness)Earthlike world found.",
            "(profanity)(innuendo)Docked at <stationname>.",
        ),
    )

    assert cli.main(["filter-report"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == (
        "edcpe: filter report: profile test-profile - Test Profile"
    )
    assert lines[1] == "edcpe: lines: 2 across 1 tag(s)"
    assert "edcpe: filter (allbusiness): 1 line(s), planned 1" in lines
    assert "edcpe: filter (profanity): 1 line(s), planned 1" in lines
    assert "edcpe: filter (innuendo): 1 line(s), planned 1" in lines
    assert "edcpe: setting All Business OFF: 1/2 line(s) (50%) - ok" in lines
    assert "edcpe: setting Profanity OFF: 1/2 line(s) (50%) - ok" in lines
    assert "edcpe: setting Innuendo OFF: 1/2 line(s) (50%) - ok" in lines


def test_filter_report_warnings_never_change_exit_code(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    rules = valid_rules(
        overrides=[TargetOverride(TAG, 2)],
        themes=[Theme(name="life", description="Daily life.", count=2)],
        filters=[FilterQuota(name="innuendo", count=2)],
    )
    seed_profile(rules=rules)
    seed_family(
        rules=rules,
        lines=("(innuendo)Bad word.", "(innuendo)Another word."),
    )

    assert cli.main(["filter-report"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    warnings = [
        line
        for line in captured.out.splitlines()
        if line.startswith("edcpe: warning:")
    ]
    assert warnings == [
        "edcpe: warning: setting All Business ON leaves 0/2 line(s) (0%) "
        "and silences 1 tag(s): @FSSEarthlikeWorldDiscovered",
        "edcpe: warning: setting Innuendo OFF leaves 0/2 line(s) (0%) "
        "and silences 1 tag(s): @FSSEarthlikeWorldDiscovered",
    ]


def test_filter_report_tag_filter_and_refusals(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    rules = valid_rules(
        overrides=[
            TargetOverride(TAG, 1),
            TargetOverride(EVENT_TAG, 1),
        ],
    )
    seed_profile(rules=rules)
    write_family(
        rules,
        [
            {"tag": TAG, "lines": [LINE]},
            {"tag": EVENT_TAG, "lines": ["Docked at station."]},
        ],
    )

    assert cli.main(["filter-report", "--tag", f"@{EVENT_TAG}"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == (
        "edcpe: filter report: profile test-profile - test-profile "
        f"(tag @{EVENT_TAG})"
    )
    assert lines[1] == "edcpe: lines: 1 across 1 tag(s)"

    assert cli.main(["filter-report", "--tag", EVENT_TAG]) == 0
    assert capsys.readouterr().out.splitlines()[0] == lines[0]

    # An unknown tag is refused.
    assert cli.main(["filter-report", "--tag", "NotARealTag"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "unknown tag @NotARealTag" in captured.err

    # An owned tag with no block in the family is refused.
    assert cli.main(["filter-report", "--tag", "MiningCoreDetected"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert (
        "tag @MiningCoreDetected has no content in the family file"
        in captured.err
    )

    # A corrupt family is refused with its findings.
    family = config.family_file_path(os.environ, PROFILE)
    family.write_text("stray text\n", encoding="utf-8")
    assert cli.main(["filter-report"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "outside any tag block" in captured.err

    # A missing family is refused.
    family.unlink()
    assert cli.main(["filter-report"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "not found" in captured.err


def test_filter_report_rules_and_profile_refusals(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)

    # No profile selected.
    assert cli.main(["filter-report"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "no active profile" in captured.err

    # Configured rules with problems.
    seed_profile(rules=default_rules())
    assert cli.main(["filter-report"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "no themes are configured" in captured.err

    # Corrupt rules file.
    rules_path = config.profile_rules_path(os.environ, PROFILE)
    rules_path.write_text("{broken", encoding="utf-8")
    assert cli.main(["filter-report"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "corrupt rules file" in captured.err


def test_filter_report_profile_override(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_profile("grumpy-sailor", valid_rules())
    seed_family(slug="grumpy-sailor")
    calm_rules = valid_rules(
        label="Calm Edie",
        overrides=[TargetOverride(EVENT_TAG, 1)],
    )
    seed_profile("calm-edie", calm_rules)
    seed_family(
        rules=calm_rules,
        slug="calm-edie",
        tag=EVENT_TAG,
        lines=("Docked at station.",),
    )

    assert cli.main(["--profile", "calm-edie", "filter-report"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == (
        "edcpe: filter report: profile calm-edie - Calm Edie"
    )
    assert lines[1] == "edcpe: lines: 1 across 1 tag(s)"


# ---------------------------------------------------------------------------
# Help surface and usage errors
# ---------------------------------------------------------------------------


def test_help_mentions_examples(clean_env, capsys):
    for argv in (
        ["--help"],
        ["doctor", "--help"],
        ["status", "--help"],
        ["content", "--help"],
        ["validate", "--help"],
        ["filter-report", "--help"],
        ["write", "--help"],
        ["push", "--help"],
        ["profile", "--help"],
        ["rules", "--help"],
    ):
        with pytest.raises(SystemExit) as excinfo:
            cli.main(argv)
        assert excinfo.value.code == 0
        captured = capsys.readouterr()
        assert "Example:" in captured.out
        captured.out.encode("ascii")  # help text must stay ASCII-safe


def test_usage_errors_exit_2_without_stdout(clean_env, capsys):
    for argv in (
        ["validate", "--not-a-flag"],
        ["filter-report", "--not-a-flag"],
        ["write"],
        ["push", "--not-a-flag"],
    ):
        with pytest.raises(SystemExit) as excinfo:
            cli.main(argv)
        assert excinfo.value.code == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.strip()
