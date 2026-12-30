"""Hermetic tests for the ``edcfc status`` command.

``status`` always exits 0 and prints five prose lines: content root,
edcopilot root, rules state, generated state and live state compared against
the family's block renderings.
"""

from __future__ import annotations

import os

from edcfc import cli
from edcfc.common import config
from edcfc.common.attribution import render_attribution
from edcfc.state.rules import (
    Plot,
    TargetOverride,
    Theme,
    default_rules,
    save_rules,
)
from edcfc.write.writer import push_events_family, write_events_content

WELCOME = "FleetCarrierOwnerWelcome"
RETURN = "FleetCarrierOwnerReturn"
CLEAN_WELCOME = "[<fccaptain>] Welcome to <stationname>."
CLEAN_RETURN = "[<fccaptain>] Back aboard <stationname>."
PROV = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
VERSION = "3.2.0"


def set_roots(tmp_path, monkeypatch):
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(
        parents=True, exist_ok=True
    )
    return tmp_path


def seed_two_tag(tmp_path):
    rules = default_rules()
    rules.target_total = 0
    rules.target_overrides = [
        TargetOverride(pattern=WELCOME, count=2),
        TargetOverride(pattern=RETURN, count=1),
    ]
    rules.themes = [
        Theme(name="daily", description="Daily carrier life.", count=2),
        Theme(name="visitor", description="Visitor traffic.", count=1),
    ]
    rules.plots = [
        Plot(
            name="lost-child",
            description="A child keeps getting lost.",
            count=1,
            tags=[WELCOME],
        )
    ]
    rules.replace_shipped = False
    save_rules(config.rules_file_path(os.environ), rules)
    write_events_content(
        {
            "blocks": [
                {
                    "tag": WELCOME,
                    "lines": [
                        CLEAN_WELCOME,
                        "[<fccaptain>] Glad to see you at <stationname>.",
                    ],
                },
                {"tag": RETURN, "lines": [CLEAN_RETURN]},
            ],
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
    return rules


def test_status_reports_not_configured_and_missing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == 5
    assert lines[0] == (
        f"content root: {tmp_path} (source: EDCFC_CONTENT_ROOT)"
    )
    assert lines[1] == (
        f"edcopilot root: {tmp_path / 'edcopilot'} "
        "(source: EDCFC_EDCOPILOT_ROOT)"
    )
    assert lines[2] == (
        f"rules: not configured ({config.rules_file_path(os.environ)})"
    )
    assert lines[3] == (
        f"generated: missing ({config.family_file_path(os.environ)})"
    )
    assert lines[4] == (
        f"live: missing ({config.speech_extensions_custom_file_path(os.environ)})"
    )


def test_status_reports_configured_and_counts(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules = seed_two_tag(tmp_path)

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[2] == (
        "rules: configured (2 tag(s) targeted, 2 override(s), 2 theme(s), "
        "1 plot(s), supplement)"
    )
    assert lines[3] == "generated: 2 tag(s), 3 phrase(s)"
    assert lines[4] == (
        f"live: missing ({config.speech_extensions_custom_file_path(os.environ)})"
    )

    rules.replace_shipped = True
    save_rules(config.rules_file_path(os.environ), rules)
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[2] == (
        "rules: configured (2 tag(s) targeted, 2 override(s), 2 theme(s), "
        "1 plot(s), replace)"
    )


def test_status_reports_invalid_rules_and_corrupt_family(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.rules_file_path(os.environ)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text("{broken", encoding="utf-8")
    family = config.family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_text("stray text\n", encoding="utf-8")

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[2].startswith(f"rules: invalid ({rules_path}): ")
    assert "corrupt rules file" in lines[2]
    assert lines[3].startswith(f"generated: invalid ({family}): ")
    assert "outside any tag block" in lines[3]


def test_status_live_in_sync_and_differs(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_two_tag(tmp_path)
    family = config.family_file_path(os.environ)
    live = config.speech_extensions_custom_file_path(os.environ)
    push_events_family(
        family,
        live,
        config.state_dir(os.environ),
        auto_commit=False,
    )

    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "live: in sync with generated (2 block(s))"

    # A changed phrase line in an attributed live block -> differs.
    live.write_text(
        live.read_text(encoding="utf-8").replace(
            CLEAN_WELCOME, "Changed phrase."
        ),
        encoding="utf-8",
    )
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "live: differs from generated"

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
            "@FleetCarrierOwnerOnDeck\n[<fccaptain>] On deck.\n"
        )
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "live: differs from generated"

    # A conflicting foreign owned block in live -> differs.
    with live.open("a", encoding="utf-8") as handle:
        handle.write("\n@FleetCarrierOwnerDocked\nForeign.\n")
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "live: differs from generated"

    # A corrupt family with a live file -> differs (never raises).
    family.write_text("stray\n", encoding="utf-8")
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "live: differs from generated"

    # A missing family -> differs (never raises).
    family.unlink()
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "live: differs from generated"


def test_status_always_exits_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules_path = config.rules_file_path(os.environ)
    rules_path.parent.mkdir(parents=True, exist_ok=True)
    rules_path.write_text("{broken", encoding="utf-8")
    family = config.family_file_path(os.environ)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_bytes(b"\xff\xfe\x00")
    live = config.speech_extensions_custom_file_path(os.environ)
    live.write_bytes(b"\xff\xfe\x00")

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == 5
    assert lines[2].startswith("rules: invalid (")
    assert lines[3].startswith("generated: invalid (")
    assert lines[4] == "live: differs from generated"
