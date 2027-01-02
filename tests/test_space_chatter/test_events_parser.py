"""Hermetic tests for the station-events registry, master observation, allowed
sets and file parser.

The registry tables are re-exported from ``edcsc.state.events_tags`` through
``edcsc.validate.events_checks`` so the validator, CLI and tests import them
from one place. The master observations are read-only against a ``tmp_path``
fixture; the parser is pure over the file text.
"""

from __future__ import annotations

from collections import Counter

from edcsc.common.attribution import render_attribution
from edcsc.validate.events_checks import (
    EVENT_SHAPES,
    FORCE_TANNOY_TAGS,
    KNOWN_FILTERS,
    OWNED_TAGS,
    PROBABILITY_TAG,
    SNAPSHOT_TOKENS,
    SNAPSHOT_VOICES,
    WIKI_EVENT_TOKENS,
    WIKI_EVENT_VOICES,
    WIKI_GLOBAL_TOKENS,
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
    version: str = "1.0.0",
) -> list[str]:
    return list(
        render_attribution(prompted_by, model, thinking_level, version)
    )


def test_registry_has_34_owned_tags_and_shapes():
    assert len(OWNED_TAGS) == 34
    assert len(set(OWNED_TAGS)) == 34
    assert set(EVENT_SHAPES) == set(OWNED_TAGS)
    assert set(EVENT_SHAPES.values()) == {"plain", "voice-led", "mixed"}

    counts = Counter(EVENT_SHAPES.values())
    assert counts == {"plain": 15, "mixed": 3, "voice-led": 16}

    assert FORCE_TANNOY_TAGS
    assert all(tag in OWNED_TAGS for tag in FORCE_TANNOY_TAGS)
    assert PROBABILITY_TAG in OWNED_TAGS
    assert all(
        tag in OWNED_TAGS
        for table in (
            WIKI_EVENT_TOKENS,
            WIKI_EVENT_VOICES,
            SNAPSHOT_TOKENS,
            SNAPSHOT_VOICES,
        )
        for tag in table
    )
    assert WIKI_GLOBAL_TOKENS
    assert "allbusiness" in KNOWN_FILTERS


def test_parse_simple_family_block():
    prompted, authored = _pair()
    text = (
        f"{prompted}\n"
        f"{authored}\n"
        "@StationChatterDockingRequest\n"
        "<callsign> request docking.\n"
        "Welcome, <callsign>.\n"
    )

    result = parse_events_file(text)

    assert isinstance(result, EventsParseResult)
    assert result.findings == []
    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert isinstance(block, EventsBlock)
    assert block.tag == "StationChatterDockingRequest"
    assert block.tag_line == 3
    assert block.known is True
    assert block.attribution_state == "valid"
    assert block.attribution is not None
    assert block.attribution.prompted_by == "CMDR Example"
    assert block.attribution.model == "opencode/flash"
    assert block.attribution.thinking_level == "high"
    assert block.content_lines == [
        (4, "<callsign> request docking."),
        (5, "Welcome, <callsign>."),
    ]
    assert block.phrase_lines == block.content_lines
    assert block.replace_lines == []


def test_parse_splits_blocks_on_at_comment_and_blank():
    pair_one = _pair()
    pair_two = _pair(prompted_by="CMDR Other")
    text = "\n".join(
        [
            *pair_one,
            "@StationChatterDockingRequest",
            "First block line.",
            "",
            *pair_two,
            "@StationChatterDockingStandby",
            "Second block line.",
            "",
        ]
    )

    result = parse_events_file(text)

    assert result.findings == []
    assert [block.tag for block in result.blocks] == [
        "StationChatterDockingRequest",
        "StationChatterDockingStandby",
    ]
    assert result.blocks[0].content_lines == [(4, "First block line.")]
    assert result.blocks[1].content_lines == [(9, "Second block line.")]
    assert result.blocks[1].attribution.prompted_by == "CMDR Other"

    # A comment line closes the current block and starts a new comment run.
    comment_text = (
        f"{pair_one[0]}\n"
        f"{pair_one[1]}\n"
        "@StationChatterDockingRequest\n"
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
            "@StationChatter<~>Sys<~>Sta",  # line 6
            "fielded line",  # line 7
            "",
            "@StationChatterDockingRequest",  # line 9: no attribution
            "request line",  # line 10
            "",
            pair[0],  # line 12
            pair[1],  # line 13
            "@StationChatterDockingRequest",  # line 14: duplicate
            "request line two",  # line 15
            "",
            "<!-- bad",  # line 17
            (
                "<!-- Authored-By: 🤖 OpenCode (model#high) "
                "using other-skill@1.0.0"
            ),  # line 18
            "@StationChatterDockingStandby",  # line 19: invalid pair
            "standby line",  # line 20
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

    by_line = {finding.code: [] for finding in findings}
    for finding in findings:
        line = int(finding.message.split(" ", 2)[1].rstrip(":"))
        by_line[finding.code].append(line)
    assert by_line["outside_block"] == [1]
    assert by_line["tag_unknown"] == [3, 6]
    assert by_line["attribution_missing"] == [9]
    assert by_line["tag_duplicate"] == [14]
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
            "@StationChatter<~>Test System<~>Test Station",
            "Welcome to <stationname>.",
            "",
            "@Associate:Weather=1",
            "@Tag",
            "Tag phrase content.",
            "",
            prompted,
            authored,
            "@StationChatterDockingRequest",
            "<callsign> request docking.",
            "",
        ]
    )

    result = parse_events_file(text, live=True)

    assert result.findings == []
    known = [block for block in result.blocks if block.known]
    assert [block.tag for block in known] == ["StationChatterDockingRequest"]
    assert known[0].attribution_state == "valid"
    assert known[0].content_lines == [(15, "<callsign> request docking.")]
    assert len(result.blocks) == 5


def test_parse_crlf_and_replace_properties():
    prompted, authored = _pair()
    text = (
        f"{prompted}\r\n"
        f"{authored}\r\n"
        "@StationChatterMisc\r\n"
        "REPLACE\r\n"
        "{3} Welcome.\r\n"
    )

    result = parse_events_file(text)

    assert result.findings == []
    block = result.blocks[0]
    assert block.content_lines == [(4, "REPLACE"), (5, "{3} Welcome.")]
    assert block.replace_lines == [(4, "REPLACE")]
    assert block.phrase_lines == [(5, "{3} Welcome.")]


def test_attribution_must_be_directly_above_tag():
    prompted, authored = _pair()
    text = (
        f"{prompted}\n"
        f"{authored}\n"
        "\n"
        "@StationChatterDockingRequest\n"
        "Request docking.\n"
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


def test_master_event_observations_collects_tokens_and_voices(tmp_path):
    master = tmp_path / "EDCoPilot.SpeechExtensions.txt"
    master.write_text(
        "\ufeff"
        "<!-- header <commenttoken>\r\n"
        "@StationChatterDockingRequest\r\n"
        "[<StationName>] Welcome <callsign> to <StationName>\r\n"
        "UPDATEDB\r\n"
        "REPLACE\r\n"
        "img_url=https://example.invalid/img.png\r\n"
        "\r\n"
        "@StationChatterDockingRequest\r\n"
        "[<Ship1>] <localdestination> here\r\n"
        "\r\n"
        "@StationChatterDockingStandby\r\n"
        "Stand by <callsign>\r\n"
        "\r\n"
        "@UnrelatedTag\r\n"
        "[<ship9>] <unownedtoken>\r\n",
        encoding="utf-8",
        newline="",
    )

    tokens, voices, present = master_event_observations(master)

    assert present is True
    assert set(tokens) == {
        "StationChatterDockingRequest",
        "StationChatterDockingStandby",
    }
    assert set(voices) == {"StationChatterDockingRequest"}
    assert tokens["StationChatterDockingRequest"] == {
        "callsign",
        "StationName",
        "localdestination",
    }
    assert tokens["StationChatterDockingStandby"] == {"callsign"}
    assert voices["StationChatterDockingRequest"] == {
        "stationname",
        "ship1",
    }
    assert "StationChatterDockingStandby" not in voices

    missing_tokens, missing_voices, missing_present = (
        master_event_observations(tmp_path / "missing.txt")
    )
    assert (missing_tokens, missing_voices, missing_present) == (
        {},
        {},
        False,
    )


def test_allowed_sets_union_wiki_snapshot_global_and_master():
    tokens = allowed_event_tokens(
        "StationChatterDockingRequest",
        {"StationChatterDockingRequest": {"MasterOnlyToken"}},
    )
    assert "callsign" in tokens
    assert "localdestination" in tokens
    assert "stationname" in tokens
    assert "commander" in tokens
    assert "masteronlytoken" in tokens

    voices = allowed_event_voices("SocialSpaceChatterAds")
    assert "advoice2" in voices
    assert "ship1" not in voices

    extra = allowed_event_voices(
        "SocialSpaceChatterAds",
        {"SocialSpaceChatterAds": {"ExtraVoice"}},
    )
    assert "extravoice" in extra
