"""Hermetic tests for the ``edcpe status`` command.

``status`` always exits 0 and prints prose lines: content root, edcopilot
root, profiles (count and active), then the selected profile's rules,
generated family and live state compared against the family's block
renderings.
"""

from __future__ import annotations

import os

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
from edcpe.write.writer import push_family, write_content

SLUG = "grumpy-sailor"
LABEL = "Grumpy Sailor"
EARTHLIKE = "FSSEarthlikeWorldDiscovered"
DOCKED = "EventDocked"
EXTRA = "EventKilledByNPC"
PROV = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
VERSION = "3.2.0"


def set_roots(tmp_path, monkeypatch):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(
        parents=True, exist_ok=True
    )
    return tmp_path


def valid_rules():
    rules = default_rules()
    rules.label = LABEL
    rules.personality = ["Grumpy old sailor."]
    rules.target_total = 0
    rules.target_overrides = [
        TargetOverride(pattern=EARTHLIKE, count=2),
        TargetOverride(pattern=DOCKED, count=1),
    ]
    rules.themes = [Theme(name="life", description="Daily life.", count=3)]
    rules.filters = [FilterQuota(name="allbusiness", count=1)]
    rules.replace_shipped = False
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
                {
                    "tag": EARTHLIKE,
                    "lines": [
                        "(allbusiness)Earthlike world found.",
                        "Plain second line.",
                    ],
                },
                {"tag": DOCKED, "lines": ["Docked at station."]},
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


def test_status_reports_no_profiles(tmp_path, clean_env, monkeypatch, capsys):
    set_roots(tmp_path, monkeypatch)

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == 6
    assert lines[0] == (
        f"content root: {tmp_path} (source: EDCPE_CONTENT_ROOT)"
    )
    assert lines[1] == (
        f"edcopilot root: {tmp_path / 'edcopilot'} "
        "(source: EDCPE_EDCOPILOT_ROOT)"
    )
    assert lines[2] == "profiles: 0 profile(s), active: none"
    assert lines[3] == "rules: not configured (no profile)"
    assert lines[4] == "generated: missing (no profile)"
    assert lines[5] == "live: missing (no profile)"


def test_status_reports_configured_counts_and_live_missing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules = seed_profile()
    seed_family(rules)

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == 6
    assert lines[2] == "profiles: 1 profile(s), active: grumpy-sailor"
    assert lines[3] == (
        "rules: configured (2 tag(s) targeted, 2 override(s), 1 theme(s), "
        "1 filter(s), supplement)"
    )
    assert lines[4] == "generated: 2 tag(s), 3 phrase(s)"
    assert lines[5] == (
        "live: missing "
        f"({config.speech_extensions_custom_file_path(os.environ)})"
    )

    rules.replace_shipped = True
    save_rules(config.profile_rules_path(os.environ, SLUG), rules)
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[3] == (
        "rules: configured (2 tag(s) targeted, 2 override(s), 1 theme(s), "
        "1 filter(s), replace)"
    )


def test_status_reports_invalid_rules_and_corrupt_family(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    rules_path = config.profile_rules_path(os.environ, SLUG)
    rules_path.write_text("{broken", encoding="utf-8")
    family = config.family_file_path(os.environ, SLUG)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_text("stray text\n", encoding="utf-8")

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[3].startswith(f"rules: invalid ({rules_path}): ")
    assert "corrupt rules file" in lines[3]
    assert lines[4].startswith(f"generated: invalid ({family}): ")
    assert "outside any tag block" in lines[4]


def test_status_reports_valid_rules_with_problems(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile(rules=default_rules())
    rules_path = config.profile_rules_path(os.environ, SLUG)

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[3] == (
        f"rules: invalid ({rules_path}): no themes are configured"
    )


def test_status_live_in_sync_and_differs(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    rules = seed_profile()
    seed_family(rules)
    family = config.family_file_path(os.environ, SLUG)
    live = config.speech_extensions_custom_file_path(os.environ)
    push_family(
        family,
        live,
        config.state_dir(os.environ) / "backups",
        auto_commit=False,
    )

    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[5] == "live: in sync with generated (2 block(s))"

    # A changed phrase line in an attributed live block -> differs.
    live.write_text(
        live.read_text(encoding="utf-8").replace(
            "(allbusiness)Earthlike world found.", "Changed phrase."
        ),
        encoding="utf-8",
    )
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[5] == "live: differs from generated"

    # Re-sync, then add an extra attributed live block -> differs.
    push_family(
        family,
        live,
        config.state_dir(os.environ) / "backups",
        auto_commit=False,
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
            f"@{EXTRA}\nExtra attributed line.\n"
        )
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[5] == "live: differs from generated"

    # A conflicting foreign owned block in live -> differs.
    with live.open("a", encoding="utf-8") as handle:
        handle.write(f"\n@{DOCKED}\nForeign.\n")
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[5] == "live: differs from generated"

    # A corrupt family with a live file -> differs (never raises).
    family.write_text("stray\n", encoding="utf-8")
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[5] == "live: differs from generated"

    # A missing family -> differs (never raises).
    family.unlink()
    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[5] == "live: differs from generated"


def test_status_corrupt_active_pointer_always_exits_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    active = config.active_profile_path(os.environ)
    active.write_text("Bad\n", encoding="utf-8")

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == 6
    assert lines[2].startswith(
        "profiles: 1 profile(s), active: invalid (corrupt active profile "
        "pointer "
    )
    assert "invalid profile slug 'Bad'" in lines[2]
    assert lines[3] == "rules: not configured (no profile)"
    assert lines[4] == "generated: missing (no profile)"
    assert lines[5] == "live: missing (no profile)"


def test_status_always_exits_0(tmp_path, clean_env, monkeypatch, capsys):
    set_roots(tmp_path, monkeypatch)
    seed_profile()
    rules_path = config.profile_rules_path(os.environ, SLUG)
    rules_path.write_text("{broken", encoding="utf-8")
    family = config.family_file_path(os.environ, SLUG)
    family.parent.mkdir(parents=True, exist_ok=True)
    family.write_bytes(b"\xff\xfe\x00")
    live = config.speech_extensions_custom_file_path(os.environ)
    live.write_bytes(b"\xff\xfe\x00")

    assert cli.main(["status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == 6
    assert lines[3].startswith("rules: invalid (")
    assert lines[4].startswith("generated: invalid (")
    assert lines[5] == "live: differs from generated"


def test_status_profile_flag_selects_other_profile(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_roots(tmp_path, monkeypatch)
    seed_profile(slug="grumpy-sailor", label="Grumpy Sailor")
    seed_family(slug="grumpy-sailor")
    calm_rules = default_rules()
    calm_rules.label = "Calm Edie"
    calm_rules.personality = ["Calm and steady."]
    calm_rules.target_total = 0
    calm_rules.target_overrides = [TargetOverride(pattern=DOCKED, count=1)]
    calm_rules.themes = [Theme(name="calm", description="Calm.", count=1)]
    seed_profile(calm_rules, slug="calm-edie", label="Calm Edie")
    write_content(
        {
            "blocks": [
                {"tag": DOCKED, "lines": ["Docked at station."]}
            ],
            "provenance": dict(PROV),
        },
        family_path=config.family_file_path(os.environ, "calm-edie"),
        rules=calm_rules,
        master_tokens={},
        master_present=True,
        default_prompted_by=None,
        version=VERSION,
    )

    assert cli.main(["status"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[2] == "profiles: 2 profile(s), active: grumpy-sailor"
    assert lines[4] == "generated: 2 tag(s), 3 phrase(s)"

    assert cli.main(["--profile", "calm-edie", "status"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[2] == "profiles: 2 profile(s), active: grumpy-sailor"
    assert lines[3] == (
        "rules: configured (1 tag(s) targeted, 1 override(s), 1 theme(s), "
        "0 filter(s), supplement)"
    )
    assert lines[4] == "generated: 1 tag(s), 1 phrase(s)"
