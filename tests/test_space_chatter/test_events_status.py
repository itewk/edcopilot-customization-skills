"""Hermetic tests for the ``edcsc events status`` command.

``events status`` always exits 0 and prints five prose lines: content root,
edcopilot root, events rules state, events generated state and events live
state compared against the family's block renderings.
"""

from __future__ import annotations

import os

from edcsc import cli
from edcsc.common import config
from edcsc.common.attribution import render_attribution
from edcsc.state.events_rules import (
    TargetOverride,
    default_events_rules,
    save_events_rules,
)
from edcsc.write.events_writer import (
    push_events_family,
    write_events_content,
)

DOCKING = "StationChatterDockingRequest"
ADS = "SocialSpaceChatterAds"
CLEAN_DOCKING = "Control, this is <callsign>."
PROV = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
VERSION = "2.0.0"


def set_roots(tmp_path, monkeypatch):
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(
        parents=True, exist_ok=True
    )
    return tmp_path


def seed_two_tag(tmp_path):
    rules = default_events_rules()
    rules.target_total = 0
    rules.target_overrides = [
        TargetOverride(pattern=DOCKING, count=1),
        TargetOverride(pattern=ADS, count=2),
    ]
    rules.replace_shipped = False
    save_events_rules(config.events_rules_file_path(os.environ), rules)
    write_events_content(
        {
            "blocks": [
                {
                    "tag": DOCKING,
                    "lines": [CLEAN_DOCKING],
                    "provenance": dict(PROV),
                },
                {
                    "tag": ADS,
                    "lines": [
                        "[<AdVoice2>] (forcetannoy) Fresh coffee here.",
                        "[<AdVoice1>] (forcetannoy) Bar specials today.",
                    ],
                    "provenance": dict(PROV),
                },
            ]
        },
        family_path=config.events_family_file_path(os.environ),
        rules=rules,
        master_tokens={},
        master_voices={},
        master_present=True,
        default_prompted_by=None,
        version=VERSION,
    )
    return rules


def test_status_reports_not_configured_and_missing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)

    assert cli.main(["events", "status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == 5
    assert lines[0] == (
        f"content root: {tmp_path} (source: EDCSC_CONTENT_ROOT)"
    )
    assert lines[1] == (
        f"edcopilot root: {tmp_path / 'edcopilot'} "
        "(source: EDCSC_EDCOPILOT_ROOT)"
    )
    assert lines[2] == (
        f"events rules: not configured "
        f"({config.events_rules_file_path(os.environ)})"
    )
    assert lines[3] == (
        f"events generated: missing "
        f"({config.events_family_file_path(os.environ)})"
    )
    assert lines[4] == (
        f"events live: missing "
        f"({config.speech_extensions_custom_file_path(os.environ)})"
    )


def test_status_reports_configured_and_counts(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_two_tag(tmp_path)

    assert cli.main(["events", "status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[2] == (
        "events rules: configured (2 tag(s) targeted, 2 override(s), "
        "supplement)"
    )
    assert lines[3] == "events generated: 2 tag(s), 3 phrase(s)"
    assert lines[4] == (
        f"events live: missing "
        f"({config.speech_extensions_custom_file_path(os.environ)})"
    )


def test_status_reports_invalid_rules_and_corrupt_family(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.events_rules_file_path(os.environ)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text("{broken", encoding="utf-8")
    family = config.events_family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_text("stray text\n", encoding="utf-8")

    assert cli.main(["events", "status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[2].startswith(f"events rules: invalid ({rules_path}): ")
    assert "corrupt events rules file" in lines[2]
    assert lines[3].startswith(f"events generated: invalid ({family}): ")
    assert "outside any tag block" in lines[3]


def test_status_live_in_sync_and_differs(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_two_tag(tmp_path)
    family = config.events_family_file_path(os.environ)
    live = config.speech_extensions_custom_file_path(os.environ)
    push_events_family(
        family,
        live,
        config.state_dir(os.environ),
        auto_commit=False,
    )

    assert cli.main(["events", "status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "events live: in sync with generated (2 block(s))"

    # A changed phrase line in an attributed live block -> differs.
    live.write_text(
        live.read_text(encoding="utf-8").replace(
            CLEAN_DOCKING, "Changed phrase."
        ),
        encoding="utf-8",
    )
    assert cli.main(["events", "status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "events live: differs from generated"

    # Re-sync, then add an extra attributed live block -> differs.
    push_events_family(
        family, live, config.state_dir(os.environ), auto_commit=False
    )
    prompted, authored = render_attribution(
        PROV["prompted_by"],
        PROV["model"],
        PROV["thinking_level"],
        VERSION,
    )
    with live.open("a", encoding="utf-8") as handle:
        handle.write(
            f"\n{prompted}\n{authored}\n"
            "@StationChatterDockingStandby\nStand by, <callsign>.\n"
        )
    assert cli.main(["events", "status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "events live: differs from generated"

    # A conflicting foreign owned block in live -> differs.
    with live.open("a", encoding="utf-8") as handle:
        handle.write("\n@StationChatterDockingAccepted\nForeign.\n")
    assert cli.main(["events", "status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "events live: differs from generated"

    # A corrupt family with a live file -> differs (never raises).
    family.write_text("stray\n", encoding="utf-8")
    assert cli.main(["events", "status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "events live: differs from generated"


def test_status_in_sync_with_loose_line_and_push_preserves_it(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_two_tag(tmp_path)
    family = config.events_family_file_path(os.environ)
    live = config.speech_extensions_custom_file_path(os.environ)
    push_events_family(
        family,
        live,
        config.state_dir(os.environ),
        auto_commit=False,
    )
    loose = "Loose user line after a blank."
    live.write_text(
        live.read_text(encoding="utf-8") + f"\n{loose}\n",
        encoding="utf-8",
    )

    assert cli.main(["events", "status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "events live: in sync with generated (2 block(s))"

    original = live.read_bytes()
    result = push_events_family(
        family,
        live,
        config.state_dir(os.environ),
        auto_commit=False,
    )
    assert result.unchanged is True
    assert result.bytes_written == 0
    assert live.read_bytes() == original

    # Change the family so a replace happens; the loose line survives.
    family.write_text(
        family.read_text(encoding="utf-8").replace(
            CLEAN_DOCKING, "Changed docking phrase."
        ),
        encoding="utf-8",
    )
    result = push_events_family(
        family,
        live,
        config.state_dir(os.environ),
        auto_commit=False,
    )
    assert result.unchanged is False
    live_lines = live.read_text(encoding="utf-8").splitlines()
    assert "Changed docking phrase." in live_lines
    loose_index = live_lines.index(loose)
    assert live_lines[loose_index - 1] == ""

    assert cli.main(["events", "status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "events live: in sync with generated (2 block(s))"


def test_status_rules_without_targets_is_invalid_like_write(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.events_rules_file_path(os.environ)
    save_events_rules(rules_path, default_events_rules())

    assert cli.main(["events", "status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[2].startswith(f"events rules: invalid ({rules_path}): ")
    assert "no effective target for " in lines[2]


def test_status_reports_corrupt_shared_space_rules_in_prose(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_two_tag(tmp_path)
    rules_path = config.events_rules_file_path(os.environ)
    shared = config.rules_file_path(os.environ)
    shared.parent.mkdir(parents=True, exist_ok=True)
    shared.write_text("{broken", encoding="utf-8")

    assert cli.main(["events", "status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[2].startswith(f"events rules: invalid ({rules_path}): ")
    assert str(shared) in lines[2]
    assert "corrupt rules file" in lines[2]


def test_status_always_exits_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.events_rules_file_path(os.environ)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text("{broken", encoding="utf-8")
    family = config.events_family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_bytes(b"\xff\xfe\x00")
    live = config.speech_extensions_custom_file_path(os.environ)
    live.write_bytes(b"\xff\xfe\x00")

    assert cli.main(["events", "status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == 5
    assert lines[2].startswith("events rules: invalid (")
    assert lines[3].startswith("events generated: invalid (")
    assert lines[4] == "events live: differs from generated"
