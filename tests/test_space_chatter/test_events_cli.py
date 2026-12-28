"""Hermetic tests for the station-events content CLI commands.

Covers ``edcsc events validate [--live]``, ``events content``,
``events write --payload``, ``events push [--co-author]`` and the usage /
help surface. Every path is pinned under ``tmp_path`` via
``EDCSC_CONTENT_ROOT`` and ``EDCSC_EDCOPILOT_ROOT`` so no real EDCoPilot or
content folder is touched.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from edcsc import cli
from edcsc.common import config
from edcsc.common.attribution import render_attribution
from edcsc.state.events_rules import (
    TargetOverride,
    default_events_rules,
    save_events_rules,
)
from edcsc.state.rules import Rules, Theme, save_rules
from edcsc.write.events_writer import write_events_content

REPO_ROOT = Path(__file__).resolve().parents[2]
README_ASSET = (
    REPO_ROOT
    / "skills"
    / "edcopilot-space-station-chatter"
    / "assets"
    / "generated-readme.md"
)

DOCKING = "StationChatterDockingRequest"
ADS = "SocialSpaceChatterAds"
CLEAN_LINE = "Control, this is <callsign>."
PROV = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
VERSION = "2.0.0"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def set_roots(tmp_path, monkeypatch):
    """Pin both roots under ``tmp_path`` and create the custom files folder."""
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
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
    rules = default_events_rules()
    rules.target_total = target_total
    rules.target_overrides = list(overrides or [])
    rules.replace_shipped = replace_shipped
    save_events_rules(config.events_rules_file_path(os.environ), rules)
    return rules


def one_tag_rules(**kwargs):
    return seed_rules(
        overrides=[TargetOverride(pattern=DOCKING, count=1)], **kwargs
    )


def family_text(tag=DOCKING, lines=(CLEAN_LINE,), version=VERSION):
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
            "blocks": [{"tag": DOCKING, "lines": list(lines)}],
            "provenance": dict(PROV),
        },
        family_path=config.events_family_file_path(os.environ),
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
# events validate
# ---------------------------------------------------------------------------


def test_events_validate_clean_and_error_exit_codes(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_family()

    assert cli.main(["events", "validate"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""

    family = config.events_family_file_path(os.environ)
    family.write_text(
        family_text(lines=("Unknown <notatoken> here.",)),
        encoding="utf-8",
    )

    assert cli.main(["events", "validate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "notatoken" in captured.err


def test_events_validate_live_ignores_foreign_content(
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
        f"@{DOCKING}\n"
        f"{CLEAN_LINE}\n",
        encoding="utf-8",
    )

    assert cli.main(["events", "validate", "--live"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_events_validate_missing_file_treated_as_empty(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_rules(target_total=0)

    assert cli.main(["events", "validate"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_events_validate_unreadable_target_is_diagnosed(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_rules(target_total=0)
    family = config.events_family_file_path(os.environ)
    family.mkdir(parents=True)

    # A directory (not FileNotFoundError) at the target is not empty text.
    assert cli.main(["events", "validate"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert str(family) in captured.err

    family.rmdir()
    live = config.speech_extensions_custom_file_path(os.environ)
    live.mkdir(parents=True)
    assert cli.main(["events", "validate", "--live"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert str(live) in captured.err


def test_events_validate_corrupt_rules_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.events_rules_file_path(os.environ)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text("{broken", encoding="utf-8")
    family = config.events_family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_bytes(b"\xff\xfe\x00")

    assert cli.main(["events", "validate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "not valid UTF-8" in captured.err
    assert f"edcsc: corrupt events rules file {rules_path}" in captured.err
    assert "Traceback" not in captured.err


def test_events_validate_uses_shared_banned_words_and_canon_as_reality(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    one_tag_rules()
    family = config.events_family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    shared = config.rules_file_path(os.environ)
    theme = Theme(name="station-life", description="Everyday traffic.", count=1)

    family.write_text(
        family_text(
            lines=("Control, this is <callsign>. Park in the hangar.",)
        ),
        encoding="utf-8",
    )
    save_rules(
        shared,
        Rules(
            total_conversations=1,
            themes=[theme],
            banned_words=["hangar"],
        ),
    )
    assert cli.main(["events", "validate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "banned word" in captured.err
    assert "hangar" in captured.err

    # Clearing the shared banned words makes the same file clean.
    save_rules(
        shared,
        Rules(total_conversations=1, themes=[theme], banned_words=[]),
    )
    assert cli.main(["events", "validate"]) == 0
    assert capsys.readouterr().err == ""

    # canon_as_reality comes from the shared rules too.
    family.write_text(
        family_text(lines=("Control, this is the game ship.",)),
        encoding="utf-8",
    )
    save_rules(
        shared,
        Rules(
            total_conversations=1,
            themes=[theme],
            canon_as_reality=True,
        ),
    )
    assert cli.main(["events", "validate"]) == 1
    captured = capsys.readouterr()
    assert "canon meta-term" in captured.err
    save_rules(
        shared,
        Rules(
            total_conversations=1,
            themes=[theme],
            canon_as_reality=False,
        ),
    )
    assert cli.main(["events", "validate"]) == 0
    assert capsys.readouterr().err == ""


def test_events_commands_refuse_corrupt_shared_space_rules(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    one_tag_rules()
    shared = config.rules_file_path(os.environ)
    shared.parent.mkdir(parents=True, exist_ok=True)
    shared.write_text("{broken", encoding="utf-8")

    # validate: refusal with error:/fix: naming the shared file.
    assert cli.main(["events", "validate"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert str(shared) in captured.err
    assert "edcsc.py rules show" in captured.err

    # write: refusal, nothing written.
    payload = write_payload(
        tmp_path,
        {
            "blocks": [{"tag": DOCKING, "lines": [CLEAN_LINE]}],
            "provenance": dict(PROV),
        },
    )
    assert cli.main(["events", "write", "--payload", str(payload)]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert str(shared) in captured.err
    assert not config.events_family_file_path(os.environ).exists()

    # push: refusal, live untouched.
    family = config.events_family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_text(family_text(), encoding="utf-8")
    live = config.speech_extensions_custom_file_path(os.environ)
    sentinel = b"<!-- untouched -->\n"
    live.write_bytes(sentinel)
    assert cli.main(["events", "push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert str(shared) in captured.err
    assert live.read_bytes() == sentinel


def test_events_write_uses_shared_banned_words_and_canon_as_reality(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    one_tag_rules()
    shared = config.rules_file_path(os.environ)
    family = config.events_family_file_path(os.environ)
    theme = Theme(name="station-life", description="Everyday traffic.", count=1)

    banned_payload = write_payload(
        tmp_path,
        {
            "blocks": [
                {
                    "tag": DOCKING,
                    "lines": [
                        "Control, this is <callsign>. Park in the hangar."
                    ],
                }
            ],
            "provenance": dict(PROV),
        },
        name="banned-payload.json",
    )
    save_rules(
        shared,
        Rules(
            total_conversations=1,
            themes=[theme],
            banned_words=["hangar"],
        ),
    )
    assert cli.main(
        ["events", "write", "--payload", str(banned_payload)]
    ) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "banned word" in captured.err
    assert "hangar" in captured.err
    assert not family.exists()

    canon_payload = write_payload(
        tmp_path,
        {
            "blocks": [
                {"tag": DOCKING, "lines": ["Control, this is the game ship."]}
            ],
            "provenance": dict(PROV),
        },
        name="canon-payload.json",
    )
    save_rules(
        shared,
        Rules(
            total_conversations=1,
            themes=[theme],
            banned_words=[],
            canon_as_reality=True,
        ),
    )
    assert cli.main(
        ["events", "write", "--payload", str(canon_payload)]
    ) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "canon meta-term" in captured.err
    assert not family.exists()

    # Turning the shared canon_as_reality off lets the canon meta-term pass.
    save_rules(
        shared,
        Rules(
            total_conversations=1,
            themes=[theme],
            banned_words=[],
            canon_as_reality=False,
        ),
    )
    assert cli.main(
        ["events", "write", "--payload", str(canon_payload)]
    ) == 0
    assert family.is_file()


def test_events_push_uses_shared_banned_words_and_canon_as_reality(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    one_tag_rules()
    shared = config.rules_file_path(os.environ)
    family = config.events_family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    live = config.speech_extensions_custom_file_path(os.environ)
    sentinel = b"<!-- untouched -->\n"
    live.write_bytes(sentinel)
    theme = Theme(name="station-life", description="Everyday traffic.", count=1)

    family.write_text(
        family_text(
            lines=("Control, this is <callsign>. Park in the hangar.",)
        ),
        encoding="utf-8",
    )
    save_rules(
        shared,
        Rules(
            total_conversations=1,
            themes=[theme],
            banned_words=["hangar"],
        ),
    )
    assert cli.main(["events", "push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "banned word" in captured.err
    assert "hangar" in captured.err
    assert live.read_bytes() == sentinel

    family.write_text(
        family_text(lines=("Control, this is the game ship.",)),
        encoding="utf-8",
    )
    save_rules(
        shared,
        Rules(
            total_conversations=1,
            themes=[theme],
            banned_words=[],
            canon_as_reality=True,
        ),
    )
    assert cli.main(["events", "push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "canon meta-term" in captured.err
    assert live.read_bytes() == sentinel

    save_rules(
        shared,
        Rules(
            total_conversations=1,
            themes=[theme],
            banned_words=[],
            canon_as_reality=False,
        ),
    )
    assert cli.main(["events", "push"]) == 0
    live_text = live.read_text(encoding="utf-8")
    assert "<!-- untouched -->" in live_text
    assert f"@{DOCKING}" in live_text


# ---------------------------------------------------------------------------
# events content
# ---------------------------------------------------------------------------


def test_events_content_json_and_missing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_family()
    family = config.events_family_file_path(os.environ)

    assert cli.main(["events", "content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    document = json.loads(captured.out)
    assert document == {
        "present": True,
        "family_path": str(family),
        "blocks": [
            {
                "tag": DOCKING,
                "lines": [CLEAN_LINE],
                "provenance": dict(PROV),
            }
        ],
        "tags": {DOCKING: 1},
    }

    family.unlink()
    assert cli.main(["events", "content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out) == {
        "present": False,
        "family_path": str(family),
        "blocks": [],
        "tags": {},
    }


def test_events_content_invalid_and_non_utf8_are_diagnosed(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    family = config.events_family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_text("stray text\n", encoding="utf-8")

    assert cli.main(["events", "content"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "stray text" in captured.err

    family.write_bytes(b"\xff\xfe\x00")
    assert cli.main(["events", "content"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "utf-8" in captured.err.lower()


# ---------------------------------------------------------------------------
# events write
# ---------------------------------------------------------------------------


def test_events_write_success_refreshes_readme_and_prints_summary(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    one_tag_rules()
    payload = write_payload(
        tmp_path,
        {
            "blocks": [{"tag": DOCKING, "lines": [CLEAN_LINE]}],
            "provenance": dict(PROV),
        },
    )

    assert cli.main(["events", "write", "--payload", str(payload)]) == 0
    captured = capsys.readouterr()
    family = config.events_family_file_path(os.environ)
    assert captured.err == ""
    assert captured.out == (
        f"edcsc: wrote 1 tag block(s), 1 phrase(s); file: {family}\n"
    )
    assert family.is_file()
    readme = config.generated_readme_path(os.environ)
    assert readme.read_bytes() == README_ASSET.read_bytes()


def test_events_write_invalid_payload_prints_error_fix_pairs_and_writes_nothing(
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

    assert cli.main(["events", "write", "--payload", str(payload)]) == 1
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
    assert not config.events_family_file_path(os.environ).exists()
    assert not config.generated_readme_path(os.environ).exists()


def test_events_write_bad_json_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    payload = write_payload(tmp_path, "{not json")

    assert cli.main(["events", "write", "--payload", str(payload)]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "not valid JSON" in captured.err
    assert not config.events_family_file_path(os.environ).exists()


def test_events_write_corrupt_rules_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.events_rules_file_path(os.environ)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text("{broken", encoding="utf-8")
    payload = write_payload(
        tmp_path,
        {
            "blocks": [{"tag": DOCKING, "lines": [CLEAN_LINE]}],
            "provenance": dict(PROV),
        },
    )

    assert cli.main(["events", "write", "--payload", str(payload)]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert (
        "fix: repair or remove the events rules file, then configure the "
        "rules again with the edcsc events rules commands"
        in captured.err
    )
    assert not config.events_family_file_path(os.environ).exists()


# ---------------------------------------------------------------------------
# events push
# ---------------------------------------------------------------------------


def test_events_push_success_prints_output_and_validates_first(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_family()
    live = config.speech_extensions_custom_file_path(os.environ)
    original = b"<!-- header -->\n"
    live.write_bytes(original)

    assert cli.main(["events", "push"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith(
        "edcsc: pushed 1 tag block(s); backup: "
    )
    backup_path = Path(captured.out.strip().split("backup: ", 1)[1])
    assert backup_path.is_file()
    assert backup_path.read_bytes() == original
    live_text = live.read_text(encoding="utf-8")
    assert "<!-- header -->" in live_text
    assert f"@{DOCKING}" in live_text
    assert CLEAN_LINE in live_text

    # A second push is an unchanged no-op.
    assert cli.main(["events", "push"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "edcsc: live station-events blocks already up to date "
        "(1 block(s)); no backup or commit\n"
    )


def test_events_push_refuses_on_validation_error_before_writing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    one_tag_rules()
    family = config.events_family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_text(
        family_text(lines=("Unknown <notatoken> here.",)),
        encoding="utf-8",
    )
    live = config.speech_extensions_custom_file_path(os.environ)
    sentinel = b"<!-- untouched -->\n"
    live.write_bytes(sentinel)

    assert cli.main(["events", "push"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "notatoken" in captured.err
    assert "refusing to push" in captured.err
    assert any(
        line.startswith("fix:") for line in captured.err.splitlines()
    )
    assert live.read_bytes() == sentinel
    assert not (config.state_dir(os.environ) / "backups").exists()


def test_events_push_unchanged_prints_up_to_date(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_family()

    # First push creates the live file (no previous content to back up).
    assert cli.main(["events", "push"]) == 0
    captured = capsys.readouterr()
    assert captured.out == (
        "edcsc: pushed 1 tag block(s); no previous live content to back up\n"
    )

    assert cli.main(["events", "push"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "edcsc: live station-events blocks already up to date "
        "(1 block(s)); no backup or commit\n"
    )


def test_events_push_usage_error_exit_2_without_output(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["events", "push", "--not-a-flag"])
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_events_push_missing_family_diagnosed(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    family = config.events_family_file_path(os.environ)

    assert cli.main(["events", "push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert (
        f"error: generated station-events family file not found: {family}"
        in captured.err
    )
    assert "run edcsc events write --payload <file> first" in captured.err


def test_events_push_non_utf8_live_and_family_are_diagnosed(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_family()
    live = config.speech_extensions_custom_file_path(os.environ)
    live.write_bytes(b"\xff\xfe\x00")

    assert cli.main(["events", "push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)

    live.unlink()
    family = config.events_family_file_path(os.environ)
    family.write_bytes(b"\xff\xfe\x00")
    assert cli.main(["events", "push"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert "not valid UTF-8" in captured.err


def test_events_push_output_variants_runtime_and_auto_commit(
    tmp_path, clean_env, monkeypatch, capsys
):
    from edcsc.write.events_writer import EventsPushResult

    set_roots(tmp_path, monkeypatch)
    write_master(tmp_path)
    seed_family()
    family = config.events_family_file_path(os.environ)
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
            "edcsc: pushed 2 tag block(s); runtime commit: abc1234\n",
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
            "edcsc: pushed 2 tag block(s); auto-commit disabled: commit the "
            "live file in the runtime repository\n",
        ),
    ]
    for result, expected in results:
        monkeypatch.setattr(
            cli, "push_events_family", lambda *a, _r=result, **k: _r
        )
        assert cli.main(["events", "push"]) == 0
        captured = capsys.readouterr()
        assert captured.err == ""
        assert captured.out == expected


# ---------------------------------------------------------------------------
# Dispatcher and help surface
# ---------------------------------------------------------------------------


def test_events_without_subcommand_is_usage_error_exit_2(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)

    assert cli.main(["events"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith(
        "edcsc events: a subcommand is required ("
    )
    for command in (
        "rules",
        "validate",
        "content",
        "write",
        "push",
        "status",
    ):
        assert command in captured.err


def test_events_commands_help_mentions_examples(clean_env, capsys):
    for argv in (
        ["events", "--help"],
        ["events", "validate", "--help"],
        ["events", "content", "--help"],
        ["events", "write", "--help"],
        ["events", "push", "--help"],
        ["events", "status", "--help"],
    ):
        with pytest.raises(SystemExit) as excinfo:
            cli.main(argv)
        assert excinfo.value.code == 0
        captured = capsys.readouterr()
        assert "Example:" in captured.out
        captured.out.encode("ascii")  # help text must stay ASCII-safe
