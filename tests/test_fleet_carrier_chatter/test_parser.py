"""Hermetic tests for fleet-carrier master observation, allowed sets and parser.

The master observations are read-only against a ``tmp_path`` fixture; the
parser is pure over the file text. Family mode reports structural findings
while live mode stays quiet about foreign blocks (edcg, edcph and user content
coexist in the live custom file).
"""

from __future__ import annotations

from edcfc.common.attribution import render_attribution
from edcfc.state.tags import OFFICER_TOKENS, OFFICER_VOICES, VISITOR_TAGS
from edcfc.validate.checks import (
    EventsBlock,
    EventsParseResult,
    allowed_event_tokens,
    allowed_event_voices,
    master_event_observations,
    parse_events_file,
)


def _pair(
    prompted_by: str = "CMDR Example",
    model: str = "opencode/flash",
    thinking_level: str = "high",
    version: str = "4.0.1",
) -> list[str]:
    return list(
        render_attribution(prompted_by, model, thinking_level, version)
    )


def test_allowed_sets_union_wiki_snapshot_global_officers_and_master():
    tokens = allowed_event_tokens(
        "FleetCarrierOwnerDockingGranted",
        {"FleetCarrierOwnerDockingGranted": {"MasterOnlyToken"}},
    )
    for name in (
        "$padnum",
        "cmdraddress",
        "stationnick",
        "stationname",
        "fcrefuel",
        "fccaptain",
        "masteronlytoken",
    ):
        assert name in tokens, name

    voices = allowed_event_voices("FleetCarrierOwnerDockingGranted")
    for name in ("fccaptain", "stationname", "fcrefuel"):
        assert name in voices, name

    # Own-FC social tags are owner-side: officer voices are allowed.
    ads_voices = allowed_event_voices("SocialSpaceChatterAdsOwnFCExclusive")
    for index in range(1, 7):
        assert f"advoice{index}" in ads_voices
    for name in ("fcrefuel", "fcbartender"):
        assert name in ads_voices, name
    assert "ship1" not in ads_voices

    own_voices = allowed_event_voices("SocialSpaceChatterOwnFCExclusive")
    for name in ("ship1", "ship2", "ship3", "fcrefuel", "fcbartender"):
        assert name in own_voices, name
    assert "advoice1" not in own_voices

    # Visitor tags keep fcOwner* and stationname but reject officer roles and
    # fcCaptain in both tokens and voices.
    squadron_tokens = allowed_event_tokens("WelcomeFleetCarrierSquadron")
    assert "fcownersquadron" in squadron_tokens
    assert "fcownercaptain" in squadron_tokens
    squadron_voices = allowed_event_voices("WelcomeFleetCarrierSquadron")
    assert "fcownercaptain" in squadron_voices
    for name in ("fcrefuel", "fcbartender", "fccaptain"):
        assert name not in squadron_tokens, name
        assert name not in squadron_voices, name

    forbidden_tokens = set(OFFICER_TOKENS) | {"fccaptain"}
    forbidden_voices = set(OFFICER_VOICES) | {"fccaptain"}
    for tag in VISITOR_TAGS:
        assert allowed_event_tokens(tag) & forbidden_tokens == set(), tag
        assert allowed_event_voices(tag) & forbidden_voices == set(), tag


def test_allowed_sets_installed_services_restriction():
    installed = {"fccaptain", "fcrefuel"}
    tag = "FleetCarrierOwnerWelcome"

    tokens = allowed_event_tokens(tag, installed_services=installed)
    voices = allowed_event_voices(tag, installed_services=installed)
    assert "fccaptain" in tokens
    assert "fcrefuel" in tokens
    assert "fcrepair" not in tokens
    assert "fcbartender" not in tokens
    assert "fccaptain" in voices
    assert "fcrefuel" in voices
    assert "fcrepair" not in voices
    assert "fcbartender" not in voices

    # Master observations cannot re-add a removed service token or voice.
    tokens = allowed_event_tokens(
        tag,
        {tag: {"fcRepair", "masteronly"}},
        installed_services=installed,
    )
    assert "fcrepair" not in tokens
    assert "masteronly" in tokens
    voices = allowed_event_voices(
        tag,
        {tag: {"fcrepair", "fcbartender"}},
        installed_services=installed,
    )
    assert "fcrepair" not in voices
    assert "fcbartender" not in voices

    # The confirmed set is matched case-insensitively; a missing fccaptain
    # removes fcCaptain from tokens and voices too.
    tokens = allowed_event_tokens(
        tag, installed_services={"FcRefuel", "FCCAPTAIN"}
    )
    assert "fcrefuel" in tokens
    assert "fccaptain" in tokens
    assert "fcrepair" not in tokens
    assert "fccaptain" not in allowed_event_tokens(
        tag, installed_services={"fcrefuel"}
    )
    assert "fccaptain" not in allowed_event_voices(
        tag, installed_services={"fcrefuel"}
    )

    # Visitor tags are unchanged by the restriction (even with master
    # observations, since officer roles already stay off visitor tags).
    for visitor in VISITOR_TAGS:
        assert allowed_event_tokens(
            visitor, installed_services=installed
        ) == allowed_event_tokens(visitor), visitor
        assert allowed_event_voices(
            visitor, installed_services=installed
        ) == allowed_event_voices(visitor), visitor
    visitor = "WelcomeFleetCarrierStandard"
    assert "fcrepair" in allowed_event_tokens(
        visitor,
        {visitor: {"fcrepair"}},
        installed_services={"fccaptain"},
    )
    assert "fcrepair" in allowed_event_voices(
        visitor,
        {visitor: {"fcrepair"}},
        installed_services={"fccaptain"},
    )

    # No restriction (None) or an empty confirmed set leaves all allowed.
    unrestricted_tokens = allowed_event_tokens(tag)
    unrestricted_voices = allowed_event_voices(tag)
    assert "fcrepair" in unrestricted_tokens
    assert "fcbartender" in unrestricted_tokens
    assert (
        allowed_event_tokens(tag, installed_services=None)
        == unrestricted_tokens
    )
    assert (
        allowed_event_tokens(tag, installed_services=set())
        == unrestricted_tokens
    )
    assert (
        allowed_event_voices(tag, installed_services=None)
        == unrestricted_voices
    )
    assert (
        allowed_event_voices(tag, installed_services=set())
        == unrestricted_voices
    )


def test_parse_simple_family_block():
    prompted, authored = _pair()
    text = (
        f"{prompted}\n"
        f"{authored}\n"
        "@FleetCarrierOwnerWelcome\n"
        "[<stationname>] Welcome back, <cmdrname>.\n"
        "Carrier systems are online.\n"
    )

    result = parse_events_file(text)

    assert isinstance(result, EventsParseResult)
    assert result.findings == []
    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert isinstance(block, EventsBlock)
    assert block.tag == "FleetCarrierOwnerWelcome"
    assert block.tag_line == 3
    assert block.known is True
    assert block.attribution_state == "valid"
    assert block.attribution is not None
    assert block.attribution.prompted_by == "CMDR Example"
    assert block.attribution.model == "opencode/flash"
    assert block.attribution.thinking_level == "high"
    assert block.content_lines == [
        (4, "[<stationname>] Welcome back, <cmdrname>."),
        (5, "Carrier systems are online."),
    ]
    assert block.phrase_lines == block.content_lines
    assert block.replace_lines == []


def test_parse_splits_blocks_on_at_comment_and_blank():
    pair_one = _pair()
    pair_two = _pair(prompted_by="CMDR Other")
    text = "\n".join(
        [
            *pair_one,
            "@FleetCarrierOwnerWelcome",
            "First block line.",
            "",
            *pair_two,
            "@FleetCarrierOwnerReturn",
            "Second block line.",
            "",
        ]
    )

    result = parse_events_file(text)

    assert result.findings == []
    assert [block.tag for block in result.blocks] == [
        "FleetCarrierOwnerWelcome",
        "FleetCarrierOwnerReturn",
    ]
    assert result.blocks[0].content_lines == [(4, "First block line.")]
    assert result.blocks[1].content_lines == [(9, "Second block line.")]
    assert result.blocks[1].attribution.prompted_by == "CMDR Other"

    # A comment line closes the current block and starts a new comment run.
    comment_text = (
        f"{pair_one[0]}\n"
        f"{pair_one[1]}\n"
        "@FleetCarrierOwnerWelcome\n"
        "Before comment.\n"
        "<!-- a comment\n"
        "After comment.\n"
    )
    live = parse_events_file(comment_text, live=True)
    assert live.findings == []
    assert len(live.blocks) == 1
    assert live.blocks[0].content_lines == [(4, "Before comment.")]

    family = parse_events_file(comment_text)
    assert [finding.code for finding in family.findings] == ["outside_block"]
    assert "line 6" in family.findings[0].message


def test_parse_family_findings():
    pair = _pair()
    text = "\n".join(
        [
            "stray content",  # line 1
            "",
            "@Nope",  # line 3
            "nope line",  # line 4
            "",
            "@FleetCarrierOwnerWelcome<~>Sys",  # line 6
            "fielded line",  # line 7
            "",
            "@FleetCarrierOwnerWelcome",  # line 9: no attribution
            "welcome line",  # line 10
            "",
            pair[0],  # line 12
            pair[1],  # line 13
            "@FleetCarrierOwnerWelcome",  # line 14: duplicate
            "welcome line two",  # line 15
            "",
            "<!-- bad",  # line 17
            (
                "<!-- Authored-By: 🤖 OpenCode (model#high) "
                "using other-skill@1.0.0"
            ),  # line 18
            "@FleetCarrierOwnerReturn",  # line 19: invalid pair
            "return line",  # line 20
        ]
    ) + "\n"

    result = parse_events_file(text)
    findings = result.findings
    codes = [finding.code for finding in findings]

    assert all(finding.level == "error" for finding in findings)
    assert all(finding.message.startswith("line ") for finding in findings)
    assert codes.count("outside_block") == 1
    assert codes.count("tag_unknown") == 2
    assert codes.count("tag_duplicate") == 1
    assert codes.count("attribution_missing") == 1
    assert codes.count("attribution_invalid") == 1

    by_line: dict[str, list[int]] = {code: [] for code in codes}
    for finding in findings:
        line = int(finding.message.split(" ", 2)[1].rstrip(":"))
        by_line[finding.code].append(line)
    assert by_line["outside_block"] == [1]
    assert by_line["tag_unknown"] == [3, 6]
    assert by_line["tag_duplicate"] == [14]
    assert by_line["attribution_missing"] == [9]
    assert by_line["attribution_invalid"] == [19]

    assert len(result.blocks) == 5


def test_parse_live_mode_is_quiet_about_foreign_blocks():
    prompted, authored = _pair()
    text = "\n".join(
        [
            "<!-- header comment by the user",
            "@RandomShipName",
            "Some ship name content.",
            "",
            "@SystemGreeting<~>Test System",
            "Welcome to <stationname>.",
            "",
            "@Associate:Weather=1",
            "@Tag",
            "Tag phrase content.",
            "",
            prompted,
            authored,
            "@FleetCarrierOwnerWelcome",
            "[<stationname>] Welcome back, <cmdrname>.",
            "",
        ]
    )

    result = parse_events_file(text, live=True)

    assert result.findings == []
    known = [block for block in result.blocks if block.known]
    assert [block.tag for block in known] == ["FleetCarrierOwnerWelcome"]
    assert known[0].attribution_state == "valid"
    assert known[0].content_lines == [
        (15, "[<stationname>] Welcome back, <cmdrname>.")
    ]
    assert len(result.blocks) == 5


def test_parse_live_mode_station_skill_block_is_quiet_but_foreign():
    prompted, authored = map(
        str,
        render_attribution(
            "CMDR Example",
            "opencode/flash",
            "high",
            "1.0.0",
        ),
    )
    # The station skill's attribution line is spotted as a comment run; the
    # parser does not know that tag, and live mode emits no findings.
    station_authored = authored.replace(
        "edcopilot-fleet-carrier-chatter",
        "edcopilot-space-station-chatter",
    )
    text = "\n".join(
        [
            prompted,
            station_authored,
            "@StationChatterDockingRequest",
            "<callsign> request docking.",
            "",
        ]
    )

    result = parse_events_file(text, live=True)

    assert result.findings == []
    assert [block.tag for block in result.blocks] == [
        "StationChatterDockingRequest"
    ]
    assert result.blocks[0].known is False


def test_attribution_must_be_directly_above_tag():
    prompted, authored = _pair()
    text = (
        f"{prompted}\n"
        f"{authored}\n"
        "\n"
        "@FleetCarrierOwnerWelcome\n"
        "Welcome line.\n"
    )

    result = parse_events_file(text)

    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert block.attribution_state == "none"
    assert block.attribution is None
    assert [finding.code for finding in result.findings] == [
        "attribution_missing"
    ]
    assert "line 4" in result.findings[0].message


def test_parse_crlf_and_replace_properties():
    prompted, authored = _pair()
    text = (
        f"{prompted}\r\n"
        f"{authored}\r\n"
        "@FleetCarrierOwnerOnDeck\r\n"
        "REPLACE\r\n"
        "[<fccaptain>] Welcome aboard.\r\n"
    )

    result = parse_events_file(text)

    assert result.findings == []
    block = result.blocks[0]
    assert block.content_lines == [
        (4, "REPLACE"),
        (5, "[<fccaptain>] Welcome aboard."),
    ]
    assert block.replace_lines == [(4, "REPLACE")]
    assert block.phrase_lines == [(5, "[<fccaptain>] Welcome aboard.")]


def test_master_event_observations_collects_tokens_and_voices(tmp_path):
    master = tmp_path / "EDCoPilot.SpeechExtensions.txt"
    master.write_text(
        "\ufeff"
        "<!-- header <commenttoken>\r\n"
        "@FleetCarrierOwnerWelcome\r\n"
        "[<StationName>] Welcome <cmdrname> <$padNum>\r\n"
        "UPDATEDB\r\n"
        "REPLACE\r\n"
        "img_url=https://example.invalid/img.png\r\n"
        "\r\n"
        "@FleetCarrierOwnerWelcome\r\n"
        "[<fcCaptain>] Log entry <cmdrname>\r\n"
        "\r\n"
        "@FleetCarrierOwnerOnDeck\r\n"
        "On deck <stationname>\r\n"
        "\r\n"
        "@UnrelatedTag\r\n"
        "[<ship9>] <unownedtoken>\r\n",
        encoding="utf-8",
        newline="",
    )

    tokens, voices, present = master_event_observations(master)

    assert present is True
    assert set(tokens) == {
        "FleetCarrierOwnerWelcome",
        "FleetCarrierOwnerOnDeck",
    }
    assert set(voices) == {"FleetCarrierOwnerWelcome"}
    assert tokens["FleetCarrierOwnerWelcome"] == {
        "cmdrname",
        "$padNum",
    }
    assert tokens["FleetCarrierOwnerOnDeck"] == {"stationname"}
    assert voices["FleetCarrierOwnerWelcome"] == {
        "stationname",
        "fccaptain",
    }
    assert "FleetCarrierOwnerOnDeck" not in voices

    missing_tokens, missing_voices, missing_present = (
        master_event_observations(tmp_path / "missing.txt")
    )
    assert (missing_tokens, missing_voices, missing_present) == (
        {},
        {},
        False,
    )
