"""Hermetic end-to-end flow through ``edcfc.cli.main``.

Starts from a tmp content root and a fake EDCoPilot root whose master mentions
fleet-carrier tags and whose live custom file carries edcg, edcsc, edcph and
user lines plus an old attributed fleet-carrier block. Configures the rules
plan through the CLI, writes a payload for the targeted tag, inspects
``content``, validates, pushes (non-git backup + surgical replace), validates
live, checks ``status``, and proves a rerun push is an unchanged no-op.
"""

from __future__ import annotations

import json
import os

from edcfc import cli
from edcfc.common import config
from edcfc.common.attribution import render_attribution
from edcfc.state.tags import OWNER_TAGS, VISITOR_TAGS

WELCOME = "FleetCarrierOwnerWelcome"
PROV = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
VERSION = "4.0.0"
NEW_PHRASE = (
    "[<fccaptain>] <CustomWelcomeNote> Welcome to <stationname>, <cmdrname>."
)

MASTER_TEXT = (
    "<!-- shipped SpeechExtensions master fixture -->\n"
    "@FleetCarrierOwnerWelcome\n"
    "[<fcCaptain>] Welcome to <stationname>, <cmdrname>.\n"
    "[<fcCaptain>] <CustomWelcomeNote> Welcome aboard, <cmdrname>.\n"
    "\n"
    "@FleetCarrierOwnerReturn\n"
    "[<fcCaptain>] Welcome back to <stationname>.\n"
)

EDCG_BLOCK = [
    "<!-- Prompted-By: CMDR X",
    "<!-- Authored-By: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b#unknown) "
    "using edcopilot-system-content@2.0.0",
    "@StationGreeting<~>Sys<~>Sta",
    "[<StationGreeting>] Welcome to <stationname>.",
]

EDCSC_BLOCK = [
    "<!-- Prompted-By: CMDR X",
    "<!-- Authored-By: 🤖 OpenCode (opencode/deepseek-v4.1-flash#high) "
    "using edcopilot-space-station-chatter@2.0.0",
    "@StationChatterDockingRequest",
    "[<StationGreeting>] Station chatter phrase.",
]

EDCPH_BLOCK = [
    "@Associate:StationChatterDockingRequest",
    "@SomeEdcphTag",
    "edcph phrase line",
]

USER_TOKEN = [
    "@RandomShipName",
    "The Unsinkable II",
]


def write_payload(path):
    document = {
        "blocks": [{"tag": WELCOME, "lines": [NEW_PHRASE]}],
        "provenance": dict(PROV),
    }
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    return path


def build_live_text():
    prompted, authored = render_attribution(
        "CMDR Old", "opencode/old-model", "low", "1.0.0"
    )
    old_fc_block = [
        prompted,
        authored,
        f"@{WELCOME}",
        "[<fccaptain>] Old welcome phrase.",
    ]
    blocks = [
        [
            "<!-- EDCoPilot custom file header -->",
            "<!-- keep this header verbatim -->",
        ],
        USER_TOKEN,
        EDCG_BLOCK,
        old_fc_block,
        EDCSC_BLOCK,
        EDCPH_BLOCK,
    ]
    return "\n\n".join("\n".join(block) for block in blocks) + "\n"


def test_full_authoring_flow_hermetic(
    tmp_path, clean_env, monkeypatch, capsys
):
    content_root = tmp_path
    edcopilot = tmp_path / "edcopilot"
    custom_dir = edcopilot / "User custom files"
    custom_dir.mkdir(parents=True)
    working = edcopilot / "working"
    working.mkdir(parents=True)
    (working / "EDCoPilot.SpeechExtensions.txt").write_text(
        MASTER_TEXT, encoding="utf-8"
    )
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(content_root))
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(edcopilot))

    live = custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt"
    original_live_text = build_live_text()
    live.write_bytes(original_live_text.encode("utf-8"))

    # Configure the rules plan through the CLI.
    assert cli.main(["rules", "set", "target_total", "0"]) == 0
    capsys.readouterr()
    assert (
        cli.main(["rules", "target-add", WELCOME, "1"]) == 0
    )
    capsys.readouterr()
    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "daily",
                "--description",
                "Daily carrier life.",
                "--count",
                "1",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        cli.main(
            [
                "rules",
                "plot-add",
                "lost-child",
                "--description",
                "A child keeps getting lost.",
                "--percent",
                "50",
                "--tag",
                "FleetCarrierOwner*",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        cli.main(["rules", "list-set", "tone", "dry and warm"]) == 0
    )
    capsys.readouterr()
    assert (
        cli.main(["rules", "list-set", "banned_words", "hangar"]) == 0
    )
    capsys.readouterr()

    assert cli.main(["rules", "targets"]) == 0
    targets_out = capsys.readouterr().out
    assert f"edcfc: {WELCOME}: 1 (override: {WELCOME})" in targets_out
    assert "edcfc: 1 tag(s), 1 phrase(s)" in targets_out
    assert cli.main(["rules", "show"]) == 0
    rules_document = json.loads(capsys.readouterr().out)
    assert rules_document["tone"] == ["dry and warm"]
    assert rules_document["banned_words"] == ["hangar"]
    assert rules_document["target_total"] == 0
    assert rules_document["target_overrides"] == [
        {"pattern": WELCOME, "count": 1}
    ]
    assert rules_document["themes"][0]["count"] == 1
    assert rules_document["plots"][0]["percent"] == 50
    assert rules_document["plots"][0]["tags"] == ["FleetCarrierOwner*"]
    assert rules_document["replace_shipped"] is False

    family = config.family_file_path(os.environ)
    assert family == (
        content_root
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "Fleet-Carrier-Events.txt"
    )
    backups_dir = custom_dir / "backups"

    # Write the payload, inspect content, and validate the family.
    payload_path = write_payload(tmp_path / "payload.json")
    assert cli.main(["write", "--payload", str(payload_path)]) == 0
    write_out = capsys.readouterr()
    assert write_out.err == ""
    assert write_out.out == (
        f"edcfc: wrote 1 tag block(s), 1 phrase(s); file: {family}\n"
    )
    family_text = family.read_text(encoding="utf-8")
    assert f"@{WELCOME}" in family_text
    assert NEW_PHRASE in family_text
    assert "CustomWelcomeNote" in family_text

    assert cli.main(["content"]) == 0
    content = json.loads(capsys.readouterr().out)
    assert content["present"] is True
    assert content["family_path"] == str(family)
    assert content["blocks"] == [
        {
            "tag": WELCOME,
            "lines": [NEW_PHRASE],
            "provenance": dict(PROV),
        }
    ]
    assert content["tags"] == {WELCOME: 1}

    assert cli.main(["validate"]) == 0
    validate_out = capsys.readouterr()
    assert validate_out.out == ""
    assert validate_out.err == ""

    # First push in a non-git folder: backs up the live file and surgically
    # replaces the old attributed block while preserving every foreign line.
    assert cli.main(["push"]) == 0
    push_out = capsys.readouterr()
    assert push_out.err == ""
    assert push_out.out.startswith(
        "edcfc: pushed 1 tag block(s); backup: "
    )
    backup_path = push_out.out.strip().split("backup: ", 1)[1]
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
    assert NEW_PHRASE in live_text
    assert "Old welcome phrase." not in live_text
    assert live_text.count(f"@{WELCOME}") == 1

    # Live validation ignores the foreign blocks and stays clean.
    assert cli.main(["validate", "--live"]) == 0
    live_validate = capsys.readouterr()
    assert live_validate.out == ""
    assert live_validate.err == ""

    # Status reports rules counts, generated counts and live in sync.
    assert cli.main(["status"]) == 0
    status_out = capsys.readouterr().out
    assert (
        "rules: configured (1 tag(s) targeted, 1 override(s), 1 theme(s), "
        "1 plot(s), supplement)" in status_out
    )
    assert "generated: 1 tag(s), 1 phrase(s)" in status_out
    assert "live: in sync with generated (1 block(s))" in status_out

    # Rerunning push is an unchanged no-op with no new backup.
    live_bytes_before = live.read_bytes()
    assert cli.main(["push"]) == 0
    unchanged_out = capsys.readouterr()
    assert unchanged_out.err == ""
    assert unchanged_out.out == (
        "edcfc: live fleet-carrier blocks already up to date "
        "(1 block(s)); no backup or commit\n"
    )
    assert live.read_bytes() == live_bytes_before
    assert len(sorted(backups_dir.iterdir())) == 1


# ---------------------------------------------------------------------------
# Owner and visitor lanes end to end
# ---------------------------------------------------------------------------

ADS_EXCLUSIVE = "SocialSpaceChatterAdsOwnFCExclusive"
ADS_ADDITIONAL = "SocialSpaceChatterAdsOwnFCAdditional"
OWNFC_CHATTER_EXCLUSIVE = "SocialSpaceChatterOwnFCExclusive"
OWNER_LANE_LINES = {
    "FleetCarrierOwnerWelcome": (
        "[<fccaptain>] Welcome home, <cmdrname>. <stationname> is ready."
    ),
    "FleetCarrierOwnerReturn": (
        "[<fccaptain>] Welcome back aboard <stationname>."
    ),
    "FleetCarrierOwnerOnDeck": (
        "[<fccaptain>] Good to see you on deck, <cmdrname>."
    ),
    "FleetCarrierOwnerDockingGranted": (
        "[<fccaptain>] Pad <$padNum> is yours at <stationname>."
    ),
    "FleetCarrierOwnerDocked": (
        "[<fccaptain>] Docked cleanly at <stationname>, <cmdrname>."
    ),
    "FleetCarrierOwnerCarrierJumped": (
        "[<fccaptain>] Jump complete; <stationname> stands ready, <cmdrname>."
    ),
    "FleetCarrierOwnerLaunch": (
        "[<fccaptain>] Launch lane is clear at <stationname>."
    ),
    "FleetCarrierOwnerExitFireZone": (
        "[<stationname>] Clear of the fire zone."
    ),
    "FleetCarrierOwnerGeneralChatter": (
        "[<fcRefuel>] Refuelling is available on the deck."
    ),
    ADS_EXCLUSIVE: (
        "[<AdVoice2>] (forcetannoy) Fuel prices are low at <stationname> "
        "today."
    ),
    ADS_ADDITIONAL: (
        "[<AdVoice2>] (forcetannoy) Extra fuel deals are running at "
        "<stationname>."
    ),
    OWNFC_CHATTER_EXCLUSIVE: (
        "[<ship1>] The <fcBartender> is open aboard <stationname>."
    ),
}
# Visitor lines keep the visitor tags and voices: fcOwnerCaptain, fcOwner*
# and stationname, never an officer role or fcCaptain.
VISITOR_LANE_LINES = (
    "[<fcOwnerCaptain>] Welcome aboard, <cmdrname>. Safe docking at "
    "<stationname>.",
    "[<stationname>] Clearance confirmed, <cmdrname>; welcome to "
    "<stationname>.",
    "[<fcOwnerCaptain>] Good to see you, <cmdrname>; the deck crew is "
    "standing by.",
    "[<stationname>] Approach lane is clear for <cmdrname>.",
    "[<fcOwnerCaptain>] <stationname> is glad to have you aboard, <cmdrname>.",
)


def lanes_payload(ads_tag):
    """The full valid owner/visitor payload for the selected ads mode."""
    owner_blocks = [
        {"tag": tag, "lines": [OWNER_LANE_LINES[tag]]}
        for tag in OWNER_TAGS
    ]
    ownfc_blocks = [
        {"tag": tag, "lines": [OWNER_LANE_LINES[tag]]}
        for tag in (ads_tag, OWNFC_CHATTER_EXCLUSIVE)
    ]
    visitor_blocks = [
        {"tag": tag, "lines": list(VISITOR_LANE_LINES)}
        for tag in VISITOR_TAGS
    ]
    return {
        "blocks": owner_blocks + ownfc_blocks + visitor_blocks,
        "provenance": dict(PROV),
    }


def test_end_to_end_owner_visitor_lanes(
    tmp_path, clean_env, monkeypatch, capsys
):
    content_root = tmp_path
    edcopilot = tmp_path / "edcopilot"
    custom_dir = edcopilot / "User custom files"
    custom_dir.mkdir(parents=True)
    working = edcopilot / "working"
    working.mkdir(parents=True)
    (working / "EDCoPilot.SpeechExtensions.txt").write_text(
        "<!-- shipped master fixture -->\n", encoding="utf-8"
    )
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(content_root))
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(edcopilot))

    # Configure the plan: five lines for the generic visitor tags, one for
    # each owner-side family, a visitor tone, a theme and an owner-side plot.
    assert cli.main(["rules", "set", "target_total", "5"]) == 0
    assert capsys.readouterr().out == "edcfc: target_total = 5\n"
    assert (
        cli.main(
            ["rules", "target-add", "FleetCarrierOwner*", "1"]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        cli.main(
            [
                "rules",
                "target-add",
                "SocialSpaceChatter*OwnFC*",
                "1",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        cli.main(
            [
                "rules",
                "list-set",
                "visitor_tone",
                "brisk",
                "professional",
            ]
        )
        == 0
    )
    assert capsys.readouterr().out == (
        'edcfc: visitor_tone = ["brisk", "professional"]\n'
    )
    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "daily",
                "--description",
                "Daily carrier life.",
                "--count",
                "1",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        cli.main(
            [
                "rules",
                "plot-add",
                "owner-plot",
                "--description",
                "A running owner-side gag.",
                "--count",
                "1",
                "--tag",
                "FleetCarrierOwner*",
            ]
        )
        == 0
    )
    capsys.readouterr()

    # The new defaults: Exclusive modes, visitor plots off, visitor tone set.
    assert cli.main(["rules", "show"]) == 0
    rules_document = json.loads(capsys.readouterr().out)
    assert rules_document["own_fc_ads"] == "exclusive"
    assert rules_document["own_fc_chatter"] == "exclusive"
    assert rules_document["visitor_plots"] is False
    assert rules_document["visitor_tone"] == ["brisk", "professional"]

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    targets = captured.out.splitlines()
    assert "edcfc: WelcomeFleetCarrierVIP: 5 (default)" in targets
    assert (
        "edcfc: FleetCarrierOwnerWelcome: 1 "
        "(override: FleetCarrierOwner*)" in targets
    )
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCExclusive: 1 "
        "(override: SocialSpaceChatter*OwnFC*)" in targets
    )
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCAdditional: 0 "
        "(override: SocialSpaceChatter*OwnFC*)" in targets
    )
    assert "edcfc: 41 tag(s), 161 phrase(s)" in targets
    assert (
        "edcfc: plot owner-plot: 1 phrase(s) (count 1); tags: "
        "FleetCarrierOwner*" in targets
    )

    family = config.family_file_path(os.environ)
    payload_path = tmp_path / "lanes.json"
    payload_path.write_text(
        json.dumps(lanes_payload(ADS_EXCLUSIVE)), encoding="utf-8"
    )
    assert cli.main(["write", "--payload", str(payload_path)]) == 0
    write_out = capsys.readouterr()
    assert write_out.err == ""
    assert write_out.out == (
        f"edcfc: wrote 41 tag block(s), 161 phrase(s); file: {family}\n"
    )

    assert cli.main(["validate"]) == 0
    validate_out = capsys.readouterr()
    assert validate_out.out == ""
    assert validate_out.err == ""

    assert cli.main(["content"]) == 0
    content = json.loads(capsys.readouterr().out)
    assert content["tags"][WELCOME] == 1
    assert content["tags"]["WelcomeFleetCarrierVIP"] == 5
    assert content["tags"][ADS_EXCLUSIVE] == 1
    assert content["tags"][OWNFC_CHATTER_EXCLUSIVE] == 1
    assert ADS_ADDITIONAL not in content["tags"]

    # A visitor-scoped plot refuses while visitor_plots is false, then
    # resolves cleanly once visitor_plots is set true.
    assert (
        cli.main(
            [
                "rules",
                "plot-add",
                "visitor-hail",
                "--description",
                "A visitor-side hail.",
                "--percent",
                "10",
                "--tag",
                "WelcomeFleetCarrier*",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert cli.main(["rules", "targets"]) == 1
    blocked = capsys.readouterr()
    assert blocked.out == ""
    assert (
        "error: plot 'visitor-hail' tag scope matches visitor tag(s) but "
        "visitor_plots is false" in blocked.err
    )
    assert (
        "fix: set visitor_plots true (edcfc.py rules set visitor_plots "
        "true) or scope the plot to "
        "FleetCarrierOwner*/SocialSpaceChatter*OwnFC* tags" in blocked.err
    )

    assert cli.main(["rules", "set", "visitor_plots", "true"]) == 0
    assert capsys.readouterr().out == "edcfc: visitor_plots = true\n"
    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert (
        "edcfc: plot visitor-hail: 16 phrase(s) (percent 10); tags: "
        "WelcomeFleetCarrier*" in captured.out.splitlines()
    )

    # A block for the unselected own-FC tag is refused at target 0 and
    # leaves the generated family untouched.
    bad_payload = lanes_payload(ADS_EXCLUSIVE)
    bad_payload["blocks"].append(
        {
            "tag": ADS_ADDITIONAL,
            "lines": [OWNER_LANE_LINES[ADS_ADDITIONAL]],
        }
    )
    bad_path = tmp_path / "lanes-bad.json"
    bad_path.write_text(json.dumps(bad_payload), encoding="utf-8")
    family_before = family.read_bytes()
    assert cli.main(["write", "--payload", str(bad_path)]) == 1
    refused = capsys.readouterr()
    assert refused.out == ""
    assert "error:" in refused.err
    assert "@" + ADS_ADDITIONAL in refused.err
    assert "block is present but its effective target is 0" in refused.err
    assert any(
        line.startswith("fix:") for line in refused.err.splitlines()
    )
    assert family.read_bytes() == family_before

    # Switching own_fc_ads to additional flips the pair and the selected
    # Additional block writes cleanly.
    assert cli.main(["rules", "set", "own_fc_ads", "additional"]) == 0
    assert capsys.readouterr().out == 'edcfc: own_fc_ads = "additional"\n'
    assert cli.main(["rules", "targets"]) == 0
    switched = capsys.readouterr()
    assert switched.err == ""
    switched_lines = switched.out.splitlines()
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCAdditional: 1 "
        "(override: SocialSpaceChatter*OwnFC*)" in switched_lines
    )
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCExclusive: 0 "
        "(override: SocialSpaceChatter*OwnFC*)" in switched_lines
    )

    good_path = tmp_path / "lanes-additional.json"
    good_path.write_text(
        json.dumps(lanes_payload(ADS_ADDITIONAL)), encoding="utf-8"
    )
    assert cli.main(["write", "--payload", str(good_path)]) == 0
    wrote = capsys.readouterr()
    assert wrote.err == ""
    assert wrote.out == (
        f"edcfc: wrote 41 tag block(s), 161 phrase(s); file: {family}\n"
    )
    assert cli.main(["validate"]) == 0
    validate_out = capsys.readouterr()
    assert validate_out.out == ""
    assert validate_out.err == ""
    family_text = family.read_text(encoding="utf-8")
    assert f"@{ADS_ADDITIONAL}" in family_text
    assert f"@{ADS_EXCLUSIVE}" not in family_text


# ---------------------------------------------------------------------------
# Journal carrier services -> confirmed installed_services -> write/validate
# ---------------------------------------------------------------------------

CARRIER_SERVICES_TAG = "FleetCarrierOwnerGeneralChatter"
CARRIER_ID = 3700000000
JOURNAL_NAME = "Journal.2026-12-29T000000.01.log"
CARRIER_MASTER_TEXT = (
    "<!-- shipped SpeechExtensions master fixture -->\n"
    "@FleetCarrierOwnerGeneralChatter\n"
    "[<fcCaptain>] Welcome aboard, <cmdrname>.\n"
    "[<fcRepair>] Master repair line <fcRepair>.\n"
)
INSTALLED_LINE = "[<fcRefuel>] The <fcRefuel> depot is open."
UNINSTALLED_LINE = "[<fcRepair>] Visit <fcRepair> for repairs."
CARRIER_SERVICES_OUTPUT = (
    "edcfc: carrier: Test Carrier (X1X-1X, FleetCarrier 3700000000)\n"
    "edcfc: installed services: "
    "Captain (fccaptain, Captain Ada), "
    "Refuel (fcrefuel, Fuel Officer Fran)\n"
    "edcfc: not installed: Repair, Rearm, Commodities, "
    "VoucherRedemption, Exploration, Shipyard, Outfitting, CarrierFuel, "
    "VistaGenomics, PioneerSupplies, Bartender, BlackMarket\n"
    "edcfc: installed tokens: fccaptain, fcrefuel\n"
)


def write_carrier_journal(directory):
    directory.mkdir(parents=True, exist_ok=True)
    events = [
        {
            "timestamp": "2026-12-29T00:00:00Z",
            "event": "CarrierStats",
            "CarrierID": CARRIER_ID,
            "CarrierType": "FleetCarrier",
            "Callsign": "X1X-1X",
            "Name": "Test Carrier",
            "DockingAccess": "all",
            "SpaceUsage": 0,
            "ShipPacks": [],
            "ModulePacks": [],
            "Crew": [
                {
                    "CrewRole": "Captain",
                    "Activated": True,
                    "Enabled": True,
                    "CrewName": "Captain Ada",
                },
                {"CrewRole": "Refuel", "Activated": True, "Enabled": True},
                {
                    "CrewRole": "Repair",
                    "Activated": True,
                    "Enabled": True,
                    "CrewName": "Repair Officer",
                },
            ],
        },
        # Real CarrierCrewServices events carry no CarrierType: match by ID.
        {
            "timestamp": "2026-12-29T01:00:00Z",
            "event": "CarrierCrewServices",
            "CarrierID": CARRIER_ID,
            "CrewRole": "Repair",
            "Operation": "Deactivate",
            "CrewName": "Repair Officer",
        },
        {
            "timestamp": "2026-12-29T02:00:00Z",
            "event": "CarrierCrewServices",
            "CarrierID": CARRIER_ID,
            "CrewRole": "Refuel",
            "Operation": "Replace",
            "CrewName": "Fuel Officer Fran",
        },
    ]
    path = directory / JOURNAL_NAME
    path.write_text(
        "".join(json.dumps(event) + "\n" for event in events),
        encoding="utf-8",
    )
    return path


def carrier_payload(lines):
    return {
        "blocks": [{"tag": CARRIER_SERVICES_TAG, "lines": list(lines)}],
        "provenance": dict(PROV),
    }


def test_end_to_end_carrier_services_flow(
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
        CARRIER_MASTER_TEXT, encoding="utf-8"
    )
    journal_dir = tmp_path / "journals"
    journal = write_carrier_journal(journal_dir)
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(content_root))
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(edcopilot))
    monkeypatch.setenv("EDCFC_JOURNAL_DIR", str(journal_dir))

    journal_bytes = journal.read_bytes()
    journal_mtime = journal.stat().st_mtime_ns
    rules_path = config.rules_file_path(os.environ)
    assert not rules_path.exists()

    # 1. Detect the carrier services from the synthetic journal.
    assert cli.main(["carrier-services"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == CARRIER_SERVICES_OUTPUT
    assert journal.read_bytes() == journal_bytes
    assert journal.stat().st_mtime_ns == journal_mtime
    assert sorted(path.name for path in journal_dir.iterdir()) == [JOURNAL_NAME]
    assert not rules_path.exists()

    # 2. Persist the human-confirmed services and configure an owner-side tag.
    assert (
        cli.main(
            [
                "rules",
                "list-set",
                "installed_services",
                "fccaptain",
                "fcrefuel",
            ]
        )
        == 0
    )
    assert capsys.readouterr().out == (
        'edcfc: installed_services = ["fccaptain", "fcrefuel"]\n'
    )
    assert cli.main(["rules", "set", "target_total", "0"]) == 0
    assert capsys.readouterr().out == "edcfc: target_total = 0\n"
    assert (
        cli.main(
            [
                "rules",
                "target-add",
                CARRIER_SERVICES_TAG,
                "1",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == (
        f"edcfc: target override: {CARRIER_SERVICES_TAG} = 1\n"
    )
    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "daily",
                "--description",
                "Daily carrier life.",
                "--count",
                "1",
            ]
        )
        == 0
    )
    assert capsys.readouterr().out == "edcfc: added theme: daily\n"
    assert cli.main(["rules", "targets"]) == 0
    targets = capsys.readouterr()
    assert targets.err == ""
    target_lines = targets.out.splitlines()
    assert (
        f"edcfc: {CARRIER_SERVICES_TAG}: 1 "
        f"(override: {CARRIER_SERVICES_TAG})" in target_lines
    )
    assert "edcfc: themed phrases: 1/1" in target_lines

    # The rules file exists now; carrier-services still never touches it or
    # the journals.
    rules_bytes = rules_path.read_bytes()
    rules_mtime = rules_path.stat().st_mtime_ns
    assert cli.main(["carrier-services"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == CARRIER_SERVICES_OUTPUT
    assert rules_path.read_bytes() == rules_bytes
    assert rules_path.stat().st_mtime_ns == rules_mtime
    assert journal.read_bytes() == journal_bytes
    assert journal.stat().st_mtime_ns == journal_mtime

    # 3. A family using the installed officer token/voice validates clean.
    payload_path = tmp_path / "installed.json"
    payload_path.write_text(
        json.dumps(carrier_payload([INSTALLED_LINE])), encoding="utf-8"
    )
    family = config.family_file_path(os.environ)
    assert cli.main(["write", "--payload", str(payload_path)]) == 0
    wrote = capsys.readouterr()
    assert wrote.err == ""
    assert wrote.out == (
        f"edcfc: wrote 1 tag block(s), 1 phrase(s); file: {family}\n"
    )
    assert cli.main(["validate"]) == 0
    validated = capsys.readouterr()
    assert validated.out == ""
    assert validated.err == ""

    # 4. An uninstalled officer voice/token is refused by write (the rendered
    # family validation reports voice_unknown/token_unknown errors), even
    # though the master mentions fcRepair. The family stays untouched.
    family_before = family.read_bytes()
    uninstalled_path = tmp_path / "uninstalled.json"
    uninstalled_path.write_text(
        json.dumps(carrier_payload([UNINSTALLED_LINE])), encoding="utf-8"
    )
    assert cli.main(["write", "--payload", str(uninstalled_path)]) == 1
    refused = capsys.readouterr()
    assert refused.out == ""
    assert any(
        line.startswith("error:")
        and f"unknown voice fcRepair for @{CARRIER_SERVICES_TAG}" in line
        for line in refused.err.splitlines()
    )
    assert any(
        line.startswith("error:")
        and f"unknown token <fcRepair> for @{CARRIER_SERVICES_TAG}" in line
        for line in refused.err.splitlines()
    )
    assert any(
        line.startswith("fix:") for line in refused.err.splitlines()
    )
    assert "Traceback" not in refused.err
    assert family.read_bytes() == family_before

    # 5. Clearing installed_services returns to unrestricted: the same
    # officer line now validates and writes clean.
    assert cli.main(["rules", "list-set", "installed_services"]) == 0
    assert capsys.readouterr().out == "edcfc: installed_services = []\n"
    assert cli.main(["rules", "show"]) == 0
    assert json.loads(capsys.readouterr().out)["installed_services"] == []

    assert cli.main(["write", "--payload", str(uninstalled_path)]) == 0
    wrote = capsys.readouterr()
    assert wrote.err == ""
    assert wrote.out == (
        f"edcfc: wrote 1 tag block(s), 1 phrase(s); file: {family}\n"
    )
    assert cli.main(["validate"]) == 0
    validated = capsys.readouterr()
    assert validated.out == ""
    assert validated.err == ""
    assert UNINSTALLED_LINE in family.read_text(encoding="utf-8")

    # Journals were never modified across the whole flow.
    assert journal.read_bytes() == journal_bytes
    assert journal.stat().st_mtime_ns == journal_mtime
    assert sorted(path.name for path in journal_dir.iterdir()) == [JOURNAL_NAME]
