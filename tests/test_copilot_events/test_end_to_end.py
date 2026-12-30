"""Hermetic end-to-end flow through ``edcpe.cli.main``.

Starts from a tmp content root and a fake EDCoPilot root whose master mentions
copilot-events tags and whose live custom file carries edcg, edcsc, edcph,
edcfc and user lines plus an old attributed copilot-events block. Creates the
first profile, configures its rules plan through the CLI, writes a payload,
validates, runs the filter report, pushes (non-git backup + surgical replace),
validates live, exercises a profile swap to a second profile, and checks that
status reports the active profile in sync with the live file.
"""

from __future__ import annotations

import json
import os

from edcpe import cli
from edcpe.common import config
from edcpe.common.attribution import render_attribution
from edcpe.state.profiles import read_active_profile
from edcpe.state.rules import load_rules

EARTHLIKE = "FSSEarthlikeWorldDiscovered"
DOCKED = "EventDocked"
PROV = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
VERSION = "3.2.0"

MASTER_TEXT = (
    "<!-- shipped SpeechExtensions master fixture -->\n"
    f"@{EARTHLIKE}\n"
    "Earthlike world found: <$bodyShort>, <cmdrname>.\n"
    "\n"
    f"@{DOCKED}\n"
    "Docked at <stationname>, <cmdrname>.\n"
)

GRUMPY_LINES = [
    "(allbusiness)Earthlike world found: <$bodyShort>, <cmdrname>.",
    "(profanity)(innuendo)That planet is a damn fine sight, <cmdrname>.",
]
CALM_LINE = "Calm docking complete, <cmdrname>."


def build_live_text():
    prompted, authored = render_attribution(
        "CMDR Old", "opencode/old-model", "low", "1.0.0"
    )
    header = [
        "<!-- EDCoPilot custom file header -->",
        "<!-- keep this header verbatim -->",
    ]
    user = ["@RandomShipName", "The Unsinkable II"]
    edcg = [
        "<!-- Prompted-By: CMDR X",
        "<!-- Authored-By: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b#unknown) "
        "using edcopilot-system-content@2.0.0",
        "@StationGreeting<~>Sys<~>Sta",
        "[<StationGreeting>] Welcome to <stationname>.",
    ]
    old_copilot = [
        prompted,
        authored,
        f"@{EARTHLIKE}",
        "Old discovery phrase.",
    ]
    edcsc = [
        "<!-- Prompted-By: CMDR X",
        "<!-- Authored-By: 🤖 OpenCode (opencode/deepseek-v4.1-flash#high) "
        "using edcopilot-space-station-chatter@2.0.0",
        "@StationChatterDockingRequest",
        "[<stationname>] Station chatter phrase.",
    ]
    edcph = [
        "@Associate:StationChatterDockingRequest",
        "@SomeEdcphTag",
        "edcph phrase line",
    ]
    edcfc = [
        "<!-- Prompted-By: CMDR X",
        "<!-- Authored-By: 🤖 OpenCode (opencode/deepseek-v4.1-flash#high) "
        "using edcopilot-fleet-carrier-chatter@3.1.0",
        "@FleetCarrierOwnerWelcome",
        "[<fcCaptain>] Welcome aboard.",
    ]
    blocks = [header, user, edcg, old_copilot, edcsc, edcph, edcfc]
    return "\n\n".join("\n".join(block) for block in blocks) + "\n"


def invoke(argv, capsys):
    assert cli.main(argv) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    return captured.out


def write_payload(path, tag, lines):
    path.write_text(
        json.dumps(
            {
                "blocks": [{"tag": tag, "lines": list(lines)}],
                "provenance": dict(PROV),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return path


def test_full_authoring_flow_hermetic(
    tmp_path, clean_env, monkeypatch, capsys
):
    content_root = tmp_path / "content"
    content_root.mkdir()
    edcopilot = tmp_path / "edcopilot"
    custom_dir = edcopilot / "User custom files"
    custom_dir.mkdir(parents=True)
    working = edcopilot / "working"
    working.mkdir(parents=True)
    (working / "EDCoPilot.SpeechExtensions.txt").write_text(
        MASTER_TEXT, encoding="utf-8"
    )
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(content_root))
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(edcopilot))

    live = custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt"
    original_live_text = build_live_text()
    live.write_bytes(original_live_text.encode("utf-8"))

    # Create the first profile; it becomes active automatically.
    assert (
        invoke(
            ["profile", "new", "grumpy-sailor", "--label", "Grumpy Sailor"],
            capsys,
        )
        == "edcpe: created profile: grumpy-sailor\n"
    )
    assert read_active_profile(os.environ) == "grumpy-sailor"

    # Configure the rules plan through the CLI.
    assert (
        invoke(["rules", "set", "target_total", "0"], capsys)
        == "edcpe: target_total = 0\n"
    )
    assert (
        invoke(
            ["rules", "target-add", EARTHLIKE, "2"], capsys
        )
        == f"edcpe: target override: {EARTHLIKE} = 2\n"
    )
    assert (
        invoke(["rules", "target-add", "Event*", "0"], capsys)
        == "edcpe: target override: Event* = 0\n"
    )
    assert invoke(
        [
            "rules",
            "list-set",
            "personality",
            "Grumpy old sailor",
            "Hates long jumps",
        ],
        capsys,
    ) == 'edcpe: personality = ["Grumpy old sailor", "Hates long jumps"]\n'
    assert (
        invoke(
            [
                "rules",
                "theme-add",
                "life",
                "--description",
                "Life aboard.",
                "--count",
                "2",
            ],
            capsys,
        )
        == "edcpe: added theme: life\n"
    )
    assert (
        invoke(
            ["rules", "filter-add", "allbusiness", "--count", "1"], capsys
        )
        == "edcpe: added filter: allbusiness = 1\n"
    )
    assert (
        invoke(
            ["rules", "filter-add", "profanity", "--count", "1"], capsys
        )
        == "edcpe: added filter: profanity = 1\n"
    )
    assert (
        invoke(
            ["rules", "filter-add", "innuendo", "--count", "1"], capsys
        )
        == "edcpe: added filter: innuendo = 1\n"
    )

    targets_out = invoke(["rules", "targets"], capsys)
    target_lines = targets_out.splitlines()
    assert (
        f"edcpe: {EARTHLIKE}: 2 (override: {EARTHLIKE})" in target_lines
    )
    assert "edcpe: 1 tag(s), 2 phrase(s)" in target_lines
    assert "edcpe: theme life: 2 phrase(s) (count 2)" in target_lines
    assert "edcpe: themed phrases: 2/2" in target_lines
    assert "edcpe: filter allbusiness: 1 line(s) (count 1)" in target_lines
    assert "edcpe: filter profanity: 1 line(s) (count 1)" in target_lines
    assert "edcpe: filter innuendo: 1 line(s) (count 1)" in target_lines
    assert (
        "edcpe: filtered lines (filters may overlap): 3/2" in target_lines
    )

    rules_path = config.profile_rules_path(os.environ, "grumpy-sailor")
    document = load_rules(rules_path).to_dict()
    assert document["label"] == "Grumpy Sailor"
    assert document["target_total"] == 0
    assert document["target_overrides"] == [
        {"pattern": EARTHLIKE, "count": 2},
        {"pattern": "Event*", "count": 0},
    ]
    assert [theme["name"] for theme in document["themes"]] == ["life"]
    assert document["themes"][0]["count"] == 2
    assert [quota["name"] for quota in document["filters"]] == [
        "allbusiness",
        "profanity",
        "innuendo",
    ]
    assert [quota["count"] for quota in document["filters"]] == [1, 1, 1]
    assert document["replace_shipped"] is False

    family = config.family_file_path(os.environ, "grumpy-sailor")
    assert family == (
        content_root
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "Copilot-Events-grumpy-sailor.txt"
    )
    backups_dir = custom_dir / "backups"

    # Write the payload, inspect content, and validate the family.
    payload_path = write_payload(
        tmp_path / "grumpy-payload.json", EARTHLIKE, GRUMPY_LINES
    )
    assert (
        invoke(["write", "--payload", str(payload_path)], capsys)
        == f"edcpe: wrote 1 tag block(s), 2 phrase(s); file: {family}\n"
    )
    family_text = family.read_text(encoding="utf-8")
    assert f"@{EARTHLIKE}" in family_text
    assert GRUMPY_LINES[0] in family_text
    assert GRUMPY_LINES[1] in family_text

    content = json.loads(invoke(["content"], capsys))
    assert content["present"] is True
    assert content["profile"] == "grumpy-sailor"
    assert content["family_path"] == str(family)
    assert content["tags"] == {EARTHLIKE: 2}

    assert invoke(["validate"], capsys) == ""

    # Filter report prints the profile report and every setting row for the
    # two-line block; silence warnings never change the exit code.
    report = invoke(["filter-report"], capsys)
    report_lines = report.splitlines()
    assert report_lines[0] == (
        "edcpe: filter report: profile grumpy-sailor - Grumpy Sailor"
    )
    assert report_lines[1] == "edcpe: lines: 2 across 1 tag(s)"
    assert "edcpe: filter (allbusiness): 1 line(s), planned 1" in report_lines
    assert "edcpe: filter (profanity): 1 line(s), planned 1" in report_lines
    assert "edcpe: filter (innuendo): 1 line(s), planned 1" in report_lines
    for label in ("All Business OFF", "Profanity OFF", "Innuendo OFF"):
        assert (
            f"edcpe: setting {label}: 1/2 line(s) (50%) - ok"
            in report_lines
        )

    # Push in a non-git folder: backs up the live file and surgically
    # replaces the old attributed block while preserving every foreign block.
    push_out = invoke(["push"], capsys)
    assert push_out.startswith(
        "edcpe: pushed 1 tag block(s); backup: "
    )
    backup_path = push_out.strip().split("backup: ", 1)[1]
    backups = sorted(backups_dir.iterdir())
    assert len(backups) == 1
    assert str(backups[0]) == backup_path
    assert backups[0].read_bytes() == original_live_text.encode("utf-8")
    live_text = live.read_text(encoding="utf-8")
    assert "<!-- EDCoPilot custom file header -->" in live_text
    assert "The Unsinkable II" in live_text
    assert "@StationGreeting<~>Sys<~>Sta" in live_text
    assert "@StationChatterDockingRequest" in live_text
    assert "@SomeEdcphTag" in live_text
    assert "edcph phrase line" in live_text
    assert "@FleetCarrierOwnerWelcome" in live_text
    assert GRUMPY_LINES[0] in live_text
    assert GRUMPY_LINES[1] in live_text
    assert "Old discovery phrase." not in live_text
    assert live_text.count(f"@{EARTHLIKE}") == 1

    assert invoke(["validate", "--live"], capsys) == ""

    status_out = invoke(["status"], capsys)
    assert "profiles: 1 profile(s), active: grumpy-sailor" in status_out
    assert (
        "rules: configured (1 tag(s) targeted, 2 override(s), 1 theme(s), "
        "3 filter(s), supplement)" in status_out
    )
    assert "generated: 1 tag(s), 2 phrase(s)" in status_out
    assert "live: in sync with generated (1 block(s))" in status_out

    # Rerunning push is an unchanged no-op with no new backup.
    live_bytes_before = live.read_bytes()
    assert invoke(["push"], capsys) == (
        "edcpe: live copilot blocks already up to date "
        "(1 block(s)); no backup or commit\n"
    )
    assert live.read_bytes() == live_bytes_before
    assert len(sorted(backups_dir.iterdir())) == 1

    # Create a second profile and generate a different block set through the
    # root --profile override (the active pointer stays on grumpy-sailor).
    assert (
        invoke(
            ["profile", "new", "calm-edie", "--label", "Calm Edie"], capsys
        )
        == "edcpe: created profile: calm-edie\n"
    )
    assert read_active_profile(os.environ) == "grumpy-sailor"

    def invoke_calm(argv):
        return invoke(["--profile", "calm-edie", *argv], capsys)

    assert (
        invoke_calm(["rules", "set", "target_total", "0"])
        == "edcpe: target_total = 0\n"
    )
    assert (
        invoke_calm(["rules", "target-add", DOCKED, "1"])
        == f"edcpe: target override: {DOCKED} = 1\n"
    )
    assert (
        invoke_calm(
            ["rules", "list-set", "personality", "Calm and steady"]
        )
        == 'edcpe: personality = ["Calm and steady"]\n'
    )
    assert (
        invoke_calm(
            [
                "rules",
                "theme-add",
                "calm-life",
                "--description",
                "Calm life aboard.",
                "--count",
                "1",
            ]
        )
        == "edcpe: added theme: calm-life\n"
    )
    calm_targets = invoke_calm(["rules", "targets"]).splitlines()
    assert f"edcpe: {DOCKED}: 1 (override: {DOCKED})" in calm_targets
    assert "edcpe: 1 tag(s), 1 phrase(s)" in calm_targets

    calm_family = config.family_file_path(os.environ, "calm-edie")
    calm_payload = write_payload(
        tmp_path / "calm-payload.json", DOCKED, [CALM_LINE]
    )
    assert (
        invoke_calm(["write", "--payload", str(calm_payload)])
        == f"edcpe: wrote 1 tag block(s), 1 phrase(s); file: {calm_family}\n"
    )
    assert invoke_calm(["validate"]) == ""

    calm_push_out = invoke_calm(["push"])
    assert calm_push_out.startswith(
        "edcpe: pushed 1 tag block(s); backup: "
    )
    assert len(sorted(backups_dir.iterdir())) == 2
    live_text = live.read_text(encoding="utf-8")
    assert f"@{DOCKED}" in live_text
    assert CALM_LINE in live_text
    assert f"@{EARTHLIKE}" not in live_text
    assert GRUMPY_LINES[0] not in live_text
    assert "<!-- EDCoPilot custom file header -->" in live_text
    assert "The Unsinkable II" in live_text
    assert "@StationGreeting<~>Sys<~>Sta" in live_text
    assert "@StationChatterDockingRequest" in live_text
    assert "@SomeEdcphTag" in live_text
    assert "edcph phrase line" in live_text
    assert "@FleetCarrierOwnerWelcome" in live_text

    # Switch the active profile: status reports calm-edie in sync with live.
    assert (
        invoke(["profile", "use", "calm-edie"], capsys)
        == "edcpe: active profile: calm-edie\n"
    )
    assert read_active_profile(os.environ) == "calm-edie"
    assert invoke(["validate", "--live"], capsys) == ""
    status_out = invoke(["status"], capsys)
    assert status_out.splitlines()[2] == (
        "profiles: 2 profile(s), active: calm-edie"
    )
    assert (
        "rules: configured (1 tag(s) targeted, 1 override(s), 1 theme(s), "
        "0 filter(s), supplement)" in status_out
    )
    assert "generated: 1 tag(s), 1 phrase(s)" in status_out
    assert "live: in sync with generated (1 block(s))" in status_out
