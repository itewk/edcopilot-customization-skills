"""Hermetic tests for the copilot-events file parser.

The parser is pure over the file text: every test builds its file with the
real attribution renderer and checks blocks, line numbers and structural
findings. No network, no real EDCoPilot folders, ``tmp_path`` never needed.
"""

from __future__ import annotations

from edcpe.common.attribution import render_attribution
from edcpe.validate.checks import (
    EventsBlock,
    EventsParseResult,
    parse_events_file,
)

PROMPTED_BY = "CMDR Example"
MODEL = "opencode/flash"
THINKING = "high"
VERSION = "4.0.1"


def _pair(
    prompted_by: str = PROMPTED_BY,
    model: str = MODEL,
    thinking_level: str = THINKING,
    version: str = VERSION,
) -> list[str]:
    return list(
        render_attribution(prompted_by, model, thinking_level, version)
    )


def test_parse_valid_family_block_with_replace():
    prompted, authored = _pair()
    text = (
        f"{prompted}\n"
        f"{authored}\n"
        "@FSSEarthlikeWorldDiscovered\n"
        "REPLACE\n"
        "<Commander>, an Earth-like world.\n"
    )

    result = parse_events_file(text)

    assert isinstance(result, EventsParseResult)
    assert result.findings == []
    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert isinstance(block, EventsBlock)
    assert block.tag == "FSSEarthlikeWorldDiscovered"
    assert block.tag_line == 3
    assert block.known is True
    assert block.attribution_state == "valid"
    assert block.attribution is not None
    assert block.attribution.prompted_by == PROMPTED_BY
    assert block.attribution.model == MODEL
    assert block.attribution.thinking_level == THINKING
    assert block.attribution.skill == "edcopilot-copilot-events"
    assert block.content_lines == [
        (4, "REPLACE"),
        (5, "<Commander>, an Earth-like world."),
    ]
    assert block.replace_lines == [(4, "REPLACE")]
    assert block.phrase_lines == [
        (5, "<Commander>, an Earth-like world."),
    ]


def test_tag_with_spaces_parses():
    prompted, authored = _pair()
    text = (
        f"{prompted}\n"
        f"{authored}\n"
        "@EventDropAtStation - Coriolis\n"
        "Docking request acknowledged.\n"
    )

    result = parse_events_file(text)

    assert result.findings == []
    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert block.tag == "EventDropAtStation - Coriolis"
    assert block.known is True
    assert block.content_lines == [
        (4, "Docking request acknowledged."),
    ]


def test_unknown_and_fielded_tags_are_tag_unknown():
    text = (
        "@NotATag\n"
        "nope line\n"
        "\n"
        "@EventDropAtStation - Coriolis<~>Test System<~>Station\n"
        "fielded line\n"
    )

    result = parse_events_file(text)

    codes = [finding.code for finding in result.findings]
    assert codes == ["tag_unknown", "tag_unknown"]
    assert all(finding.level == "error" for finding in result.findings)
    assert "line 1" in result.findings[0].message
    assert "line 4" in result.findings[1].message
    assert result.blocks[0].known is False
    assert result.blocks[1].known is False


def test_duplicate_tag_is_reported_at_second_block():
    pair = _pair()
    text = (
        "\n".join(
            [
                *pair,
                "@MiningCoreDetected",
                "First block line.",
                "",
                *pair,
                "@MiningCoreDetected",
                "Second block line.",
            ]
        )
        + "\n"
    )

    result = parse_events_file(text)

    assert [finding.code for finding in result.findings] == ["tag_duplicate"]
    assert "line 8" in result.findings[0].message
    assert "line 3" in result.findings[0].message
    assert [block.tag_line for block in result.blocks] == [3, 8]


def test_outside_block_before_first_tag_and_after_blank():
    pair = _pair()
    text = (
        "\n".join(
            [
                "stray before",  # line 1
                "",  # line 2
                *pair,  # lines 3-4
                "@MiningCoreDetected",  # line 5
                "Inside line.",  # line 6
                "",  # line 7
                "stray after",  # line 8
            ]
        )
        + "\n"
    )

    result = parse_events_file(text)

    assert [finding.code for finding in result.findings] == [
        "outside_block",
        "outside_block",
    ]
    assert [finding.message.split(":", 1)[0] for finding in result.findings] == [
        "line 1",
        "line 8",
    ]
    assert result.blocks[0].content_lines == [(6, "Inside line.")]


def test_attribution_missing_and_invalid():
    missing = "@MiningCoreDetected\nA clean line.\n"
    result = parse_events_file(missing)
    assert [finding.code for finding in result.findings] == [
        "attribution_missing"
    ]
    assert "line 1" in result.findings[0].message
    assert result.blocks[0].attribution_state == "none"

    invalid = (
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "other-skill@4.0.1\n"
        "@MiningCoreDetected\n"
        "A line.\n"
    )
    result = parse_events_file(invalid)
    assert [finding.code for finding in result.findings] == [
        "attribution_invalid"
    ]
    assert "line 3" in result.findings[0].message
    assert result.blocks[0].attribution_state == "invalid"
    assert result.blocks[0].attribution is None


def test_live_mode_returns_same_blocks_with_no_findings():
    pair = _pair()
    text = (
        "\n".join(
            [
                "stray",  # line 1
                "",
                *pair,
                "@MiningCoreDetected",
                "Line one.",
                "",
                "@NotATag",
                "Line two.",
                "",
                *pair,
                "@MiningProspectorReport",
                "Line three.",
            ]
        )
        + "\n"
    )

    family = parse_events_file(text)
    live = parse_events_file(text, live=True)

    assert live.findings == []
    assert [
        (block.tag, block.tag_line, block.content_lines)
        for block in live.blocks
    ] == [
        (block.tag, block.tag_line, block.content_lines)
        for block in family.blocks
    ]
    assert [finding.code for finding in family.findings] == [
        "outside_block",
        "tag_unknown",
    ]


def test_crlf_input_normalised_and_numbered():
    prompted, authored = _pair()
    text = (
        f"{prompted}\r\n"
        f"{authored}\r\n"
        "@MiningCoreDetected\r\n"
        "Line one.\r\n"
        "\r\n"
        f"{prompted}\r\n"
        f"{authored}\r\n"
        "@MiningProspectorReport\r\n"
        "Line two.\r\n"
    )

    result = parse_events_file(text)

    assert result.findings == []
    assert [block.tag for block in result.blocks] == [
        "MiningCoreDetected",
        "MiningProspectorReport",
    ]
    assert result.blocks[0].tag_line == 3
    assert result.blocks[0].content_lines == [(4, "Line one.")]
    assert result.blocks[1].tag_line == 8
    assert result.blocks[1].content_lines == [(9, "Line two.")]


def test_comment_run_reset_rules():
    pair = _pair()

    # A blank line resets the comment run so the pair no longer sits above
    # the tag.
    blank_reset = (
        f"{pair[0]}\n{pair[1]}\n\n@MiningCoreDetected\nLine.\n"
    )
    result = parse_events_file(blank_reset)
    assert [finding.code for finding in result.findings] == [
        "attribution_missing"
    ]

    # A content line resets the comment run too.
    content_reset = (
        f"{pair[0]}\n{pair[1]}\nstray\n@MiningCoreDetected\nLine.\n"
    )
    result = parse_events_file(content_reset)
    assert [finding.code for finding in result.findings] == [
        "outside_block",
        "attribution_missing",
    ]

    # A comment line closes the current block and starts a new comment run.
    comment_closes = (
        f"{pair[0]}\n{pair[1]}\n@MiningCoreDetected\nInside.\n"
        "<!-- a comment\n"
        "After comment.\n"
    )
    result = parse_events_file(comment_closes)
    assert [finding.code for finding in result.findings] == [
        "outside_block"
    ]
    assert "line 6" in result.findings[0].message
    assert result.blocks[0].content_lines == [(4, "Inside.")]

    # A comment run without an attribution line is still "none".
    comment_only = "<!-- note\n@MiningCoreDetected\nLine.\n"
    result = parse_events_file(comment_only)
    assert [finding.code for finding in result.findings] == [
        "attribution_missing"
    ]
