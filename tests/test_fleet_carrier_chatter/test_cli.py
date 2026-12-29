"""Hermetic tests for the fleet-carrier-chatter family CLI commands.

Covers ``edcfc validate [--live]``, ``content``, ``write --payload``,
``push [--co-author]`` and the usage / help surface. Every path is pinned
under ``tmp_path`` via ``EDCFC_CONTENT_ROOT`` and ``EDCFC_EDCOPILOT_ROOT`` so
no real EDCoPilot or content folder is touched.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from edcfc import cli
from edcfc.common import config
from edcfc.common.attribution import render_attribution
from edcfc.state.rules import TargetOverride, default_rules, save_rules
from edcfc.write.writer import write_events_content
from support import init_repo, run_git

REPO_ROOT = Path(__file__).resolve().parents[2]
README_ASSET = (
    REPO_ROOT
    / "skills"
    / "edcopilot-fleet-carrier-chatter"
    / "assets"
    / "generated-readme.md"
)

WELCOME = "FleetCarrierOwnerWelcome"
CLEAN_LINE = "[<fccaptain>] Welcome to <stationname>."
PROV = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
VERSION = "3.1.0"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def set_roots(tmp_path, monkeypatch):
    """Pin both roots under ``tmp_path`` and create the custom files folder."""
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(
        parents=True, exist_ok=True
    )
    return tmp_path


def write_master(tmp_path):
    """Create the SpeechExtensions master so token checks are error-level."""
    master = config.speech_extensions_master_file_path(os.environ)
    master.parent.mkdir(parents=True, exist_ok=True)
    master.write_text("<!-- master -->\n", encoding="utf-8")
    return master


def seed_rules(*, target_total=0, overrides=None, replace_shipped=False):
    rules = default_rules()
    rules.target_total = target_total
    rules.target_overrides = list(overrides or [])
    rules.replace_shipped = replace_shipped
    save_rules(config.rules_file_path(os.environ), rules)
    return rules


def one_tag_rules(**kwargs):
    return seed_rules(
        overrides=[TargetOverride(pattern=WELCOME, count=1)], **kwargs
    )


def family_text(tag=WELCOME, lines=(CLEAN_LINE,), version=VERSION):
    prompted, authored = render_attribution(
        PROV["prompted_by"],
        PROV["model"],
        PROV["thinking_level"],
        version,
    )
    return "\n".join([prompted, authored, f"@{tag}", *lines]) + "\n"


def seed_family(lines=(CLEAN_LINE,)):
    rules = one_tag_rules()
    result = write_events_content(
        {
            "blocks": [{"tag": WELCOME, "lines": list(lines)}],
            "provenance": dict(PROV),
        },
        family_path=config.family_file_path(os.environ),
        rules=rules,
        master_tokens={},
        master_voices={},
        master_present=True,
        default_prompted_by=None,
        version=VERSION,
    )
    return result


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
    seed_family()

    assert cli.main(["validate"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""

    family = config.family_file_path(os.environ)
    family.write_text(
        family_text(lines=("[<fccaptain>] Unknown <notatoken> here.",)),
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
    one_tag_rules()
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
        f"@{WELCOME}\n"
        f"{CLEAN_LINE}\n",
        encoding="utf-8",
    )

    assert cli.main(["validate", "--live"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_validate_missing_file_treated_as_empty(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_rules(target_total=0)

    assert cli.main(["validate"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_validate_corrupt_rules_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.rules_file_path(os.environ)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text("{broken", encoding="utf-8")
    family = config.family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_bytes(b"\xff\xfe\x00")

    assert cli.main(["validate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "not valid UTF-8" in captured.err
    assert f"corrupt rules file {rules_path}" in captured.err
    assert "Traceback" not in captured.err


# ---------------------------------------------------------------------------
# content
# ---------------------------------------------------------------------------


def test_content_json_and_missing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_family()
    family = config.family_file_path(os.environ)

    assert cli.main(["content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    document = json.loads(captured.out)
    assert document == {
        "present": True,
        "family_path": str(family),
        "blocks": [
            {
                "tag": WELCOME,
                "lines": [CLEAN_LINE],
                "provenance": dict(PROV),
            }
        ],
        "tags": {WELCOME: 1},
    }

    family.unlink()
    assert cli.main(["content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "present": False,
        "family_path": str(family),
        "blocks": [],
        "tags": {},
    }


# ---------------------------------------------------------------------------
# write
# ---------------------------------------------------------------------------


def test_write_success_refreshes_readme_and_prints_summary(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    one_tag_rules()
    payload = write_payload(
        tmp_path,
        {
            "blocks": [{"tag": WELCOME, "lines": [CLEAN_LINE]}],
            "provenance": dict(PROV),
        },
    )

    assert cli.main(["write", "--payload", str(payload)]) == 0
    captured = capsys.readouterr()
    family = config.family_file_path(os.environ)
    assert captured.err == ""
    assert captured.out == (
        f"edcfc: wrote 1 tag block(s), 1 phrase(s); file: {family}\n"
    )
    assert family.is_file()
    readme = config.generated_readme_path(os.environ)
    assert readme.read_bytes() == README_ASSET.read_bytes()


def test_write_invalid_payload_prints_error_fix_pairs_and_writes_nothing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    one_tag_rules()
    payload = write_payload(
        tmp_path,
        {
            "blocks": [
                {
                    "tag": "NotAnOwnedTag",
                    "lines": [CLEAN_LINE],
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
    assert not config.family_file_path(os.environ).exists()
    assert not config.generated_readme_path(os.environ).exists()


def test_write_bad_json_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    payload = write_payload(tmp_path, "{not json")

    assert cli.main(["write", "--payload", str(payload)]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "not valid JSON" in captured.err
    assert not config.family_file_path(os.environ).exists()


def test_write_corrupt_rules_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.rules_file_path(os.environ)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text("{broken", encoding="utf-8")
    payload = write_payload(
        tmp_path,
        {
            "blocks": [{"tag": WELCOME, "lines": [CLEAN_LINE]}],
            "provenance": dict(PROV),
        },
    )

    assert cli.main(["write", "--payload", str(payload)]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "corrupt rules file" in captured.err
    assert not config.family_file_path(os.environ).exists()


# ---------------------------------------------------------------------------
# push
# ---------------------------------------------------------------------------


def test_push_success_prints_output_and_validates_first(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_family()
    live = config.speech_extensions_custom_file_path(os.environ)
    original = b"<!-- header -->\n"
    live.write_bytes(original)

    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith(
        "edcfc: pushed 1 tag block(s); backup: "
    )
    backup_path = Path(captured.out.strip().split("backup: ", 1)[1])
    assert backup_path.is_file()
    assert backup_path.read_bytes() == original
    live_text = live.read_text(encoding="utf-8")
    assert "<!-- header -->" in live_text
    assert f"@{WELCOME}" in live_text
    assert CLEAN_LINE in live_text

    # A second push is an unchanged no-op.
    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "edcfc: live fleet-carrier blocks already up to date "
        "(1 block(s)); no backup or commit\n"
    )


def test_push_refuses_on_validation_error_before_writing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    one_tag_rules()
    family = config.family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_text(
        family_text(lines=("[<fccaptain>] Unknown <notatoken> here.",)),
        encoding="utf-8",
    )
    live = config.speech_extensions_custom_file_path(os.environ)
    sentinel = b"<!-- untouched -->\n"
    live.write_bytes(sentinel)

    assert cli.main(["push"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "notatoken" in captured.err
    assert "refusing to push" in captured.err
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
    seed_family()

    # First push creates the live file (no previous content to back up).
    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    assert captured.out == (
        "edcfc: pushed 1 tag block(s); no previous live content to back up\n"
    )

    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "edcfc: live fleet-carrier blocks already up to date "
        "(1 block(s)); no backup or commit\n"
    )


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


def test_push_missing_family_diagnosed(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    family = config.family_file_path(os.environ)

    assert cli.main(["push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert (
        f"error: generated fleet-carrier family file not found: {family}"
        in captured.err
    )
    assert "run edcfc write --payload <file> first" in captured.err


def test_push_output_variants_runtime_and_auto_commit(
    tmp_path, clean_env, monkeypatch, capsys
):
    from edcfc.write.writer import EventsPushResult

    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_family()
    live = config.speech_extensions_custom_file_path(os.environ)

    results = [
        (
            EventsPushResult(
                file_path=live,
                backup_path=None,
                bytes_written=10,
                blocks_written=2,
                commit_hash="abc1234",
                unchanged=False,
                runtime_repo=True,
            ),
            "edcfc: pushed 2 tag block(s); runtime commit: abc1234\n",
        ),
        (
            EventsPushResult(
                file_path=live,
                backup_path=None,
                bytes_written=10,
                blocks_written=2,
                commit_hash=None,
                unchanged=False,
                runtime_repo=True,
            ),
            "edcfc: pushed 2 tag block(s); auto-commit disabled: commit the "
            "live file in the runtime repository\n",
        ),
    ]
    for result, expected in results:
        monkeypatch.setattr(
            cli, "push_events_family", lambda *a, _r=result, **k: _r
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
    seed_family()
    live = config.speech_extensions_custom_file_path(os.environ)
    original = b"<!-- header -->\n"
    live.write_bytes(original)
    runtime_repo = init_repo(live.parent)
    for key, value in (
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
    assert run_git(
        runtime_repo, "status", "--porcelain", "--untracked-files=all"
    ) == ""

    co_author = (
        "🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>"
    )
    assert cli.main(["push", "--co-author", co_author]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith(
        "edcfc: pushed 1 tag block(s); runtime commit: "
    )
    assert f"@{WELCOME}" in live.read_text(encoding="utf-8")
    message = run_git(runtime_repo, "log", "-1", "--format=%B")
    assert "feat: deploy fleet carrier events custom file" in message
    assert f"Co-authored-by: {co_author}" in message
    assert run_git(
        runtime_repo, "status", "--porcelain", "--untracked-files=all"
    ) == ""


# ---------------------------------------------------------------------------
# Old rules migration through the CLI
# ---------------------------------------------------------------------------


def test_old_rules_file_gets_new_defaults_and_targets_reflect_modes(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.rules_file_path(os.environ)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text(
        json.dumps(
            {
                "replace_shipped": False,
                "target_total": 2,
                "target_overrides": [],
                "themes": [
                    {
                        "name": "daily",
                        "description": "Daily carrier life.",
                        "lore": "",
                        "count": 1,
                        "percent": None,
                    }
                ],
                "plots": [],
                "tone": ["dry and warm"],
                "banned_words": [],
                "lore_sources": [],
                "canon_as_reality": True,
                "language": "English",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    original_bytes = rules_path.read_bytes()

    # Status and rules show fill in the four new keys with their defaults.
    assert cli.main(["status"]) == 0
    status_lines = capsys.readouterr().out.splitlines()
    assert (
        "rules: configured (41 tag(s) targeted, 0 override(s), 1 theme(s), "
        "0 plot(s), supplement)" in status_lines
    )

    assert cli.main(["rules", "show"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    document = json.loads(captured.out)
    assert list(document) == list(default_rules().to_dict())
    assert document["own_fc_ads"] == "exclusive"
    assert document["own_fc_chatter"] == "exclusive"
    assert document["visitor_plots"] is False
    assert document["visitor_tone"] == []
    assert document["tone"] == ["dry and warm"]
    assert document["target_total"] == 2

    # Default Exclusive zeroes the two Additional tags out of the 43 targets.
    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    targets = captured.out.splitlines()
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCAdditional: 0 (default)"
        in targets
    )
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCExclusive: 2 (default)" in targets
    )
    assert (
        "edcfc: SocialSpaceChatterOwnFCAdditional: 0 (default)" in targets
    )
    assert "edcfc: SocialSpaceChatterOwnFCExclusive: 2 (default)" in targets
    assert "edcfc: 41 tag(s), 82 phrase(s)" in targets

    # Read-only commands leave the old ten-key rules file bytes untouched.
    assert rules_path.read_bytes() == original_bytes

    # Switching each mode flips which tag of the pair is generated.
    assert cli.main(["rules", "set", "own_fc_ads", "additional"]) == 0
    captured = capsys.readouterr()
    assert captured.out == 'edcfc: own_fc_ads = "additional"\n'
    assert cli.main(["rules", "set", "own_fc_chatter", "additional"]) == 0
    captured = capsys.readouterr()
    assert captured.out == 'edcfc: own_fc_chatter = "additional"\n'

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    targets = captured.out.splitlines()
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCAdditional: 2 (default)" in targets
    )
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCExclusive: 0 (default)" in targets
    )
    assert (
        "edcfc: SocialSpaceChatterOwnFCAdditional: 2 (default)" in targets
    )
    assert "edcfc: SocialSpaceChatterOwnFCExclusive: 0 (default)" in targets
    assert "edcfc: 41 tag(s), 82 phrase(s)" in targets

    # Saving through show/set persists the 15-key document.
    saved = json.loads(rules_path.read_text(encoding="utf-8"))
    assert list(saved) == list(default_rules().to_dict())
    assert saved["own_fc_ads"] == "additional"
    assert saved["own_fc_chatter"] == "additional"
    assert saved["visitor_plots"] is False
    assert saved["visitor_tone"] == []


# ---------------------------------------------------------------------------
# Help surface
# ---------------------------------------------------------------------------


def test_help_mentions_examples(clean_env, capsys):
    for argv in (
        ["--help"],
        ["doctor", "--help"],
        ["rules", "--help"],
        ["carrier-services", "--help"],
        ["validate", "--help"],
        ["content", "--help"],
        ["write", "--help"],
        ["push", "--help"],
        ["status", "--help"],
    ):
        with pytest.raises(SystemExit) as excinfo:
            cli.main(argv)
        assert excinfo.value.code == 0
        captured = capsys.readouterr()
        assert "Example:" in captured.out
        captured.out.encode("ascii")  # help text must stay ASCII-safe

    with pytest.raises(SystemExit):
        cli.main(["carrier-services", "--help"])
    carrier_help = capsys.readouterr().out
    assert "edcfc.py carrier-services" in carrier_help

    with pytest.raises(SystemExit):
        cli.main(["validate", "--help"])
    validate_help = capsys.readouterr().out
    assert "edcfc.py validate --live" in validate_help

    with pytest.raises(SystemExit):
        cli.main(["write", "--help"])
    write_help = capsys.readouterr().out
    assert "edcfc.py write --payload <file>" in write_help
