"""Hermetic tests for the space-chatter format parser and token inventory.

The parser is pure: :func:`parse_space_chatter` takes the file's text and
returns blocks, comment line numbers and structural findings. Comment lines
are ignored structurally but recorded so validation can flag them; a
``REPLACE`` line is the error ``replace_forbidden``. Nothing here touches the
filesystem except the :func:`master_token_inventory` tests, which use
``tmp_path``.

The exact finding codes and messages are pinned verbatim because the validator
(Task 4) surfaces them to the user and the CLI prints them as
``error: <message>``.
"""

from __future__ import annotations

from edcsc.validate.checks import (
    ALLOWED_CONDITIONS,
    ALLOWED_SPEAKERS,
    CANON_META_TERMS,
    WIKI_TOKENS,
    Block,
    BlockLine,
    Finding,
    ParseResult,
    master_token_inventory,
    parse_space_chatter,
)

EXPECTED_ALLOWED_SPEAKERS = (
    "ship1",
    "ship2",
    "ship3",
    "ship4",
    "stationname",
)
EXPECTED_WIKI_TOKENS = (
    "cmdrname",
    "cmdraddress",
    "myshipname",
    "fuellevels",
    "starsystem",
    "randomstarsystem",
    "stationname",
    "fcCaptain",
)
EXPECTED_ALLOWED_CONDITIONS = ("not-station", "not-planet", "not-deep-space")
EXPECTED_CANON_META_TERMS = (
    "Elite Dangerous",
    "game",
    "gamer",
    "gaming",
    "player",
    "players",
    "simulation",
    "simulated",
    "NPC",
    "NPCs",
    "respawn",
    "gameplay",
    "developer",
    "developers",
)

def codes(result: ParseResult) -> list[str]:
    return [finding.code for finding in result.findings]


def replace_forbidden_message(line_number: int) -> str:
    return (
        f"REPLACE is not valid in Space Chatter files at line {line_number} "
        "(EDCoPilot has no replace keyword for Space Chatter); remove the line"
    )


# ---------------------------------------------------------------------------
# Constants and dataclasses
# ---------------------------------------------------------------------------


def test_constants_match_the_brief_verbatim():
    assert ALLOWED_SPEAKERS == EXPECTED_ALLOWED_SPEAKERS
    assert WIKI_TOKENS == EXPECTED_WIKI_TOKENS
    assert ALLOWED_CONDITIONS == EXPECTED_ALLOWED_CONDITIONS
    assert CANON_META_TERMS == EXPECTED_CANON_META_TERMS


def test_dataclass_fields_and_raw_lines_property():
    finding = Finding("error", "some_code", "some message")
    assert (finding.level, finding.code, finding.message) == (
        "error",
        "some_code",
        "some message",
    )

    line = BlockLine(
        line_number=3,
        speaker="ship1",
        message="Hi.",
        conditions=("not-station",),
        tokens=("cmdrname",),
        raw="[<ship1>] (not-station) Hi.",
    )
    assert line.speaker == "ship1"

    block = Block(
        index=1,
        start_line=2,
        end_line=3,
        lines=[line],
    )
    assert block.raw_lines == ["[<ship1>] (not-station) Hi."]
    assert isinstance(block.raw_lines, list)
    assert not hasattr(block, "attribution")

    result = ParseResult(
        blocks=[block],
        comment_lines=[2],
        findings=[finding],
    )
    assert result.blocks == [block]
    assert not hasattr(result, "replace_lines")
    assert result.comment_lines == [2]
    assert result.findings == [finding]


# ---------------------------------------------------------------------------
# Valid files
# ---------------------------------------------------------------------------


VALID_FILE = "\n".join(
    [
        "[example]",
        "[<ship1>] (not-station) Requesting docking clearance, <cmdrname>.",
        "[<StationName>] (not-station) Cleared for pad three, <stationname>.",
        "[\\example]",
        "",
        "[example]",
        "[<ship2>] Good day (edited)",
        "",
        "[<ship3>] o7 <starsystem>",
        "[\\example]",
    ]
)


def test_valid_two_block_file_parses_without_findings():
    result = parse_space_chatter(VALID_FILE)

    assert result.findings == []
    assert result.comment_lines == []
    assert len(result.blocks) == 2

    first, second = result.blocks
    assert first.index == 1
    assert first.start_line == 1
    assert first.end_line == 4
    assert second.index == 2
    assert second.start_line == 6
    assert second.end_line == 10

    assert first.lines == [
        BlockLine(
            line_number=2,
            speaker="ship1",
            message="Requesting docking clearance, <cmdrname>.",
            conditions=("not-station",),
            tokens=("cmdrname",),
            raw="[<ship1>] (not-station) Requesting docking clearance, "
            "<cmdrname>.",
        ),
        BlockLine(
            line_number=3,
            speaker="stationname",
            message="Cleared for pad three, <stationname>.",
            conditions=("not-station",),
            tokens=("stationname",),
            raw="[<StationName>] (not-station) Cleared for pad three, "
            "<stationname>.",
        ),
    ]
    assert first.raw_lines == [
        "[<ship1>] (not-station) Requesting docking clearance, <cmdrname>.",
        "[<StationName>] (not-station) Cleared for pad three, <stationname>.",
    ]
    assert second.lines == [
        BlockLine(
            line_number=7,
            speaker="ship2",
            message="Good day (edited)",
            conditions=(),
            tokens=(),
            raw="[<ship2>] Good day (edited)",
        ),
        BlockLine(
            line_number=9,
            speaker="ship3",
            message="o7 <starsystem>",
            conditions=(),
            tokens=("starsystem",),
            raw="[<ship3>] o7 <starsystem>",
        ),
    ]


def test_comment_lines_recorded_outside_and_inside_blocks_without_findings():
    text = "\n".join(
        [
            "<!-- header 🤖 -->",
            "[example]",
            "<!-- interior note -->",
            "[<ship1>] hi",
            "[\\example]",
            "<!-- between blocks -->",
            "[example]",
            "[<ship2>] o7",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    assert result.comment_lines == [1, 3, 6]
    assert [block.start_line for block in result.blocks] == [2, 7]
    assert [line.line_number for line in result.blocks[0].lines] == [4]
    assert [line.line_number for line in result.blocks[1].lines] == [8]


def test_indented_and_emoji_comment_lines_recorded_without_findings():
    text = "\n".join(
        [
            "   <!-- 🤖 emoji comment — café -->   ",
            "[example]",
            "  <!-- Museum note -->",
            "[<ship1>] hi",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    assert result.comment_lines == [1, 3]
    assert len(result.blocks[0].lines) == 1


def test_all_allowed_speakers_accepted_case_insensitively_and_lowercased():
    lines = ["[example]"]
    for speaker in ("Ship1", "SHIP2", "ship3", "Ship4", "StationName"):
        lines.append(f"[<{speaker}>] line from {speaker}")
    lines.append("[\\example]")
    result = parse_space_chatter("\n".join(lines))

    assert result.findings == []
    block = result.blocks[0]
    assert [line.speaker for line in block.lines] == list(EXPECTED_ALLOWED_SPEAKERS)
    assert [line.line_number for line in block.lines] == [2, 3, 4, 5, 6]


def test_station_name_speaker_in_any_case_is_accepted():
    text = "\n".join(
        [
            "[example]",
            "[<StationName>] Cleared for pad three.",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    line = result.blocks[0].lines[0]
    assert line.speaker == "stationname"
    assert line.raw == "[<StationName>] Cleared for pad three."


def test_leading_conditions_parsed_in_order_and_excluded_from_message():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>] (not-station) (not-planet) (not-deep-space) Arriving.",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    line = result.blocks[0].lines[0]
    assert line.conditions == ("not-station", "not-planet", "not-deep-space")
    assert line.message == "Arriving."
    assert line.raw == (
        "[<ship1>] (not-station) (not-planet) (not-deep-space) Arriving."
    )


def test_mid_sentence_parenthetical_is_not_a_condition():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>] Good day (edited)",
            "[<stationname>] o7 (not-station)",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    first, second = result.blocks[0].lines
    assert first.conditions == ()
    assert first.message == "Good day (edited)"
    assert second.conditions == ()
    assert second.message == "o7 (not-station)"


def test_parenthesis_without_close_stops_condition_scan():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>] (not-station Hello.",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    line = result.blocks[0].lines[0]
    assert line.conditions == ()
    assert line.message == "(not-station Hello."


def test_tokens_lowercased_in_order_with_duplicates_and_token_shape():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>] Calling <CMDRNAME> at <starsystem>, <cmdrname> again.",
            "[<ship2>] Probe <1bad> <good_token> <bad-token> <ok>.",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    first, second = result.blocks[0].lines
    assert first.tokens == ("cmdrname", "starsystem", "cmdrname")
    assert second.tokens == ("good_token", "ok")


def test_raw_is_the_full_stripped_line_and_whitespace_is_tolerated():
    text = "\n".join(
        [
            "   [example]   ",
            "   [<Ship1>]   (not-station)   Hi there.   ",
            "  [\\example]  ",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    block = result.blocks[0]
    assert block.start_line == 1
    assert block.end_line == 3
    line = block.lines[0]
    assert line.speaker == "ship1"
    assert line.conditions == ("not-station",)
    assert line.message == "Hi there."
    assert line.raw == "[<Ship1>]   (not-station)   Hi there."


def test_blank_lines_and_comments_inside_block_are_ignored():
    text = "\n".join(
        [
            "[example]",
            "",
            "<!-- interior note 🤖 -->",
            "[<ship1>] hi",
            "   ",
            "[<stationname>] o7",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    assert result.comment_lines == [3]
    block = result.blocks[0]
    assert block.start_line == 1
    assert block.end_line == 7
    assert [line.line_number for line in block.lines] == [4, 6]


def test_comment_lines_with_emoji_produce_no_findings():
    text = "\n".join(
        [
            "<!-- 🤖 emoji comment — café -->",
            "[example]",
            "<!-- interior 🤖 comment -->",
            "[<ship1>] hi",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == []
    assert result.comment_lines == [1, 3]
    assert len(result.blocks[0].lines) == 1


def test_empty_and_comment_only_text_has_no_findings():
    for text, expected_comments in (
        ("", []),
        ("\n\n", []),
        ("<!-- only a comment 🤖 -->\n\n", [1]),
    ):
        result = parse_space_chatter(text)
        assert result.blocks == []
        assert result.comment_lines == expected_comments
        assert result.findings == []


def test_replace_outside_block_is_replace_forbidden_only():
    result = parse_space_chatter("REPLACE\n")

    assert result.findings == [
        Finding("error", "replace_forbidden", replace_forbidden_message(1))
    ]
    assert result.blocks == []


def test_replace_before_block_is_replace_forbidden_and_blocks_still_parse():
    text = "\n".join(
        [
            "  REPLACE  ",
            "[example]",
            "[<ship1>] hi",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding("error", "replace_forbidden", replace_forbidden_message(1))
    ]
    assert len(result.blocks) == 1
    assert result.blocks[0].start_line == 2
    assert [line.line_number for line in result.blocks[0].lines] == [3]


def test_multiple_replace_lines_outside_blocks_are_each_replace_forbidden():
    text = "\n".join(
        [
            "REPLACE",
            "[example]",
            "[<ship1>] hi",
            "[\\example]",
            "REPLACE",
        ]
    )
    result = parse_space_chatter(text)

    assert codes(result) == ["replace_forbidden", "replace_forbidden"]
    assert [finding.message for finding in result.findings] == [
        replace_forbidden_message(1),
        replace_forbidden_message(5),
    ]


# ---------------------------------------------------------------------------
# Structural errors
# ---------------------------------------------------------------------------


def test_example_unclosed_reports_error_and_still_appends_block():
    result = parse_space_chatter("[example]\n[<ship1>] hi\n")

    assert result.findings == [
        Finding("error", "example_unclosed", "unclosed [example] opened at line 1")
    ]
    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert block.index == 1
    assert block.start_line == 1
    assert block.end_line == 2
    assert len(block.lines) == 1
    assert block.lines[0].message == "hi"


def test_example_unclosed_with_no_lines_still_appends_block():
    result = parse_space_chatter("[example]\n")

    assert codes(result) == ["example_unclosed"]
    assert result.blocks[0].start_line == 1
    assert result.blocks[0].end_line == 1
    assert result.blocks[0].lines == []


def test_example_nested_reports_error_and_ignores_nested_opener():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>] hi",
            "[example]",
            "[<stationname>] o7",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding(
            "error",
            "example_nested",
            "nested [example] at line 3 (block opened at line 1)",
        )
    ]
    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert block.start_line == 1
    assert block.end_line == 5
    assert [line.message for line in block.lines] == ["hi", "o7"]


def test_example_stray_reports_error():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>] hi",
            "[\\example]",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding("error", "example_stray", "stray [\\example] at line 4")
    ]
    assert len(result.blocks) == 1


def test_outside_block_reports_error_with_stripped_line():
    result = parse_space_chatter("hello there\n")

    assert result.findings == [
        Finding(
            "error",
            "outside_block",
            "unexpected line outside [example] block at line 1: hello there",
        )
    ]
    assert result.blocks == []


def test_outside_block_truncates_text_to_60_chars():
    long_line = "A" * 70
    result = parse_space_chatter(long_line + "\n")

    assert result.findings == [
        Finding(
            "error",
            "outside_block",
            "unexpected line outside [example] block at line 1: " + "A" * 60,
        )
    ]


def test_line_before_first_block_is_outside_block_error():
    text = "\n".join(
        [
            "stray text",
            "[example]",
            "[<ship1>] hi",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding(
            "error",
            "outside_block",
            "unexpected line outside [example] block at line 1: stray text",
        )
    ]
    assert len(result.blocks) == 1


def test_line_malformed_reports_error_and_is_not_recorded():
    text = "\n".join(
        [
            "[example]",
            "oops not a tag",
            "[<ship1>] hi",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding(
            "error",
            "line_malformed",
            "malformed conversation line at line 2: expected [<speaker>] message",
        )
    ]
    block = result.blocks[0]
    assert len(block.lines) == 1
    assert block.lines[0].line_number == 3


def test_line_malformed_speaker_with_hyphen_is_not_recorded():
    text = "\n".join(
        [
            "[example]",
            "[<ship-1>] hi",
            "[<ship1>] hi",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert codes(result) == ["line_malformed"]
    assert len(result.blocks[0].lines) == 1


def test_speaker_unknown_reports_error_and_line_still_recorded_as_turn():
    text = "\n".join(
        [
            "[example]",
            "[<Ship5>] hi",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding(
            "error",
            "speaker_unknown",
            "unknown speaker Ship5 at line 2 (allowed: ship1, ship2, ship3, "
            "ship4, stationname)",
        )
    ]
    block = result.blocks[0]
    assert len(block.lines) == 1
    line = block.lines[0]
    assert line.line_number == 2
    assert line.speaker == "ship5"
    assert line.message == "hi"


def test_condition_unknown_reports_error_and_prefix_is_still_stripped():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>] (bogus) Hello there.",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding("error", "condition_unknown", "unknown condition (bogus) at line 2")
    ]
    line = result.blocks[0].lines[0]
    assert line.conditions == ()
    assert line.message == "Hello there."


def test_multiple_unknown_conditions_do_not_cascade():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>] (alpha) (beta) Hi",
            "[<ship2>] (not-station) (bogus) (not-planet) Hi",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding("error", "condition_unknown", "unknown condition (alpha) at line 2"),
        Finding("error", "condition_unknown", "unknown condition (beta) at line 2"),
        Finding("error", "condition_unknown", "unknown condition (bogus) at line 3"),
    ]
    first, second = result.blocks[0].lines
    assert first.conditions == ()
    assert first.message == "Hi"
    assert second.conditions == ("not-station", "not-planet")
    assert second.message == "Hi"


def test_message_empty_reports_error_and_line_is_recorded():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>]   ",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding(
            "error",
            "message_empty",
            "conversation line at line 2 has no message text",
        )
    ]
    line = result.blocks[0].lines[0]
    assert line.message == ""
    assert line.tokens == ()
    assert line.raw == "[<ship1>]"


def test_message_empty_after_condition_only_reports_error():
    text = "\n".join(
        [
            "[example]",
            "[<ship1>] (not-station)",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding(
            "error",
            "message_empty",
            "conversation line at line 2 has no message text",
        )
    ]
    line = result.blocks[0].lines[0]
    assert line.conditions == ("not-station",)
    assert line.message == ""


def test_block_empty_reports_error_and_appends_block():
    result = parse_space_chatter("[example]\n[\\example]\n")

    assert result.findings == [
        Finding(
            "error",
            "block_empty",
            "conversation block opened at line 1 has no lines",
        )
    ]
    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert block.index == 1
    assert block.start_line == 1
    assert block.end_line == 2
    assert block.lines == []


def test_block_with_only_comments_and_blanks_is_empty():
    text = "\n".join(
        [
            "[example]",
            "<!-- note 🤖 -->",
            "",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding.level == "error"
    assert finding.code == "block_empty"
    assert finding.message == "conversation block opened at line 1 has no lines"
    assert result.comment_lines == [2]
    assert result.blocks[0].lines == []
    assert result.blocks[0].end_line == 4


def test_replace_inside_block_is_replace_forbidden_and_not_a_block_line():
    text = "\n".join(
        [
            "[example]",
            "REPLACE",
            "[<ship1>] hi",
            "[\\example]",
        ]
    )
    result = parse_space_chatter(text)

    assert result.findings == [
        Finding("error", "replace_forbidden", replace_forbidden_message(2))
    ]
    block = result.blocks[0]
    assert len(block.lines) == 1
    assert block.lines[0].line_number == 3


def test_replace_before_inside_and_after_block_are_all_replace_forbidden():
    text = "\n".join(
        [
            "REPLACE",
            "[example]",
            "[<ship1>] hi",
            "REPLACE",
            "[\\example]",
            "REPLACE",
        ]
    )
    result = parse_space_chatter(text)

    assert codes(result) == [
        "replace_forbidden",
        "replace_forbidden",
        "replace_forbidden",
    ]
    assert [finding.message for finding in result.findings] == [
        replace_forbidden_message(1),
        replace_forbidden_message(4),
        replace_forbidden_message(6),
    ]
    block = result.blocks[0]
    assert [line.line_number for line in block.lines] == [3]


def test_replace_with_extra_text_is_not_the_replace_keyword():
    result = parse_space_chatter("REPLACE everything\n")

    assert codes(result) == ["outside_block"]


def test_findings_carry_error_level_and_expected_codes_for_mixed_bad_file():
    text = "\n".join(
        [
            "bogus outside",
            "[example]",
            "not a conversation line",
            "[<ship9>] (weird) hi",
            "REPLACE",
            "[\\example]",
            "[\\example]",
            "[example]",
            "[\\example]",
            "[example]",
            "[<ship1>] ",
        ]
    )
    result = parse_space_chatter(text)

    assert all(finding.level == "error" for finding in result.findings)
    assert codes(result) == [
        "outside_block",
        "line_malformed",
        "speaker_unknown",
        "condition_unknown",
        "replace_forbidden",
        "example_stray",
        "block_empty",
        "message_empty",
        "example_unclosed",
    ]
    # The unclosed final block is still appended for counts/other checks.
    assert len(result.blocks) == 3
    assert result.blocks[-1].start_line == 10
    assert result.blocks[-1].lines[0].message == ""


# ---------------------------------------------------------------------------
# Master token inventory
# ---------------------------------------------------------------------------


def test_master_token_inventory_missing_file(tmp_path):
    tokens, present = master_token_inventory(tmp_path / "no-such-master.txt")

    assert tokens == set()
    assert present is False


def test_master_token_inventory_unreadable_path(tmp_path):
    directory = tmp_path / "master-is-a-directory"
    directory.mkdir()

    tokens, present = master_token_inventory(directory)

    assert tokens == set()
    assert present is False


def test_master_token_inventory_present_empty_file(tmp_path):
    path = tmp_path / "EDCoPilot.SpaceChatter.txt"
    path.write_text("", encoding="utf-8")

    tokens, present = master_token_inventory(path)

    assert tokens == set()
    assert present is True


def test_master_token_inventory_strips_speaker_tags_skips_comments_and_lowercases(
    tmp_path,
):
    path = tmp_path / "EDCoPilot.SpaceChatter.txt"
    path.write_text(
        "\n".join(
            [
                "[<ship1>] Requesting clearance for <callsign>, <starsystem>.",
                "[<stationname>] Cleared, <othercallsign>.",
                "[<ship2>] Using <FlightNum> and <localdestination>.",
                "[<stationname>] (not-station) Condition before <mycallsign>.",
                "Plain <omega> line without a speaker tag.",
                "<!-- comment with <ignoredtoken> and 🤖 -->",
                "  <!-- indented comment <ignored2> -->",
                "[<ship3>] plain line without tokens",
                "[<ship1>] [<ship2>] <foo>",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    tokens, present = master_token_inventory(path)

    assert present is True
    # The five tokens the master uses in its content lines, plus foo. The
    # speaker tags (ship1, stationname, ship2) are stripped and never appear;
    # only ONE leading speaker tag is stripped, so the second tag's "ship2"
    # surfaces as a token. Comments are skipped entirely.
    assert tokens == {
        "callsign",
        "starsystem",
        "othercallsign",
        "flightnum",
        "localdestination",
        "mycallsign",
        "omega",
        "ship2",
        "foo",
    }


def test_master_token_inventory_tolerates_bom(tmp_path):
    path = tmp_path / "EDCoPilot.SpaceChatter.txt"
    path.write_bytes(b"\xef\xbb\xbf[<ship1>] <bomtoken>\n")

    tokens, present = master_token_inventory(path)

    assert present is True
    assert tokens == {"bomtoken"}


def test_master_token_inventory_invalid_utf8_is_not_present(tmp_path):
    path = tmp_path / "EDCoPilot.SpaceChatter.txt"
    path.write_bytes(b"[<ship1>] \xff\xfe broken\n")

    tokens, present = master_token_inventory(path)

    assert tokens == set()
    assert present is False
