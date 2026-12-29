"""Hermetic tests for the fleet-carrier-events writer.

Covers payload schema validation, exact family rendering (attribution pair,
``@tag``, optional ``REPLACE``, blank-line and newline rules, empty-input
result), writing a valid family under ``tmp_path`` (UTF-8 without BOM, no
manifest), dominant-newline preservation and refusal on content errors with
the file untouched, provenance resolution (per-block override, top-level
fallback, ``default_prompted_by``/``unknown``, CR/LF normalization), refusal
of invalid rules and the shared generated README refresh.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from edcfc.common.attribution import render_attribution
from edcfc.state.rules import TargetOverride, default_rules
from edcfc.write.writer import (
    EventsPayloadError,
    refresh_generated_readme,
    render_events_family,
    validate_events_payload,
    write_events_content,
)

VERSION = "3.1.0"
TAG = "FleetCarrierOwnerWelcome"
RETURN_TAG = "FleetCarrierOwnerReturn"

README_ASSET = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-fleet-carrier-chatter"
    / "assets"
    / "generated-readme.md"
)


def prov(
    prompted_by="CMDR Example",
    model="opencode/deepseek-v4.1-flash",
    thinking_level="high",
):
    """A provenance object with the given fields."""
    return {
        "prompted_by": prompted_by,
        "model": model,
        "thinking_level": thinking_level,
    }


def family_path(tmp_path):
    """The family file path under the ``tmp_path`` content root."""
    return (
        tmp_path
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "Fleet-Carrier-Events.txt"
    )


def single_tag_rules(tag=TAG, count=1, *, replace_shipped=False):
    """Rules targeting only ``tag`` with ``count`` lines; all else is 0."""
    rules = default_rules()
    rules.target_total = 0
    rules.target_overrides = [TargetOverride(pattern=tag, count=count)]
    rules.replace_shipped = replace_shipped
    return rules


def two_tag_rules():
    """Rules targeting the two fixture tags with one line each; all else 0."""
    rules = default_rules()
    rules.target_total = 0
    rules.target_overrides = [
        TargetOverride(pattern=TAG, count=1),
        TargetOverride(pattern=RETURN_TAG, count=1),
    ]
    return rules


def single_tag_payload(provenance=None, line="[<fccaptain>] Welcome to <stationname>."):
    """One valid payload for ``TAG`` with optional provenance."""
    return {
        "blocks": [
            {
                "tag": TAG,
                "lines": [line],
                "provenance": prov() if provenance is None else provenance,
            }
        ]
    }


def two_tag_payload(provenance=None):
    """A payload covering both fixture tags with one valid phrase each."""
    payload = {
        "blocks": [
            {
                "tag": TAG,
                "lines": ["[<fccaptain>] Welcome to <stationname>."],
            },
            {
                "tag": RETURN_TAG,
                "lines": ["[<fccaptain>] Back aboard <stationname>."],
            },
        ]
    }
    if provenance is not None:
        payload["provenance"] = provenance
    return payload


def do_write(
    tmp_path,
    payload,
    rules,
    *,
    master_tokens=None,
    master_voices=None,
    master_present=True,
    default_prompted_by=None,
):
    """Run ``write_events_content`` against the ``tmp_path`` content root."""
    return write_events_content(
        payload,
        family_path=family_path(tmp_path),
        rules=rules,
        master_tokens={} if master_tokens is None else master_tokens,
        master_voices={} if master_voices is None else master_voices,
        master_present=master_present,
        default_prompted_by=default_prompted_by,
        version=VERSION,
    )


# ---------------------------------------------------------------------------
# validate_events_payload
# ---------------------------------------------------------------------------


def test_validate_events_payload_aggregates_errors():
    def pairs(problems):
        assert problems, "expected at least one (error, fix) pair"
        for error, fix in problems:
            assert isinstance(error, str) and error.strip()
            assert isinstance(fix, str) and fix.strip()
        return problems

    # Not an object.
    pairs(validate_events_payload(["not", "an", "object"]))
    # Missing blocks.
    assert any(
        '"blocks"' in error
        for error, _ in pairs(validate_events_payload({"provenance": prov()}))
    )
    # Non-list blocks.
    pairs(validate_events_payload({"blocks": "nope", "provenance": prov()}))
    # Non-object block.
    pairs(validate_events_payload({"blocks": ["nope"], "provenance": prov()}))
    # Missing tag.
    pairs(
        validate_events_payload(
            {"blocks": [{"lines": ["A line."]}], "provenance": prov()}
        )
    )
    # Empty tag.
    pairs(
        validate_events_payload(
            {
                "blocks": [{"tag": "  ", "lines": ["A line."]}],
                "provenance": prov(),
            }
        )
    )

    # Unknown tag: error names the owned-tag rule.
    unknown = pairs(
        validate_events_payload(
            {
                "blocks": [{"tag": "NotAnOwnedTag", "lines": ["A line."]}],
                "provenance": prov(),
            }
        )
    )
    assert any(
        "owned" in error.lower() and "NotAnOwnedTag" in error
        for error, _ in unknown
    )

    # Duplicate tag.
    duplicate = pairs(
        validate_events_payload(
            {
                "blocks": [
                    {"tag": TAG, "lines": ["A line."]},
                    {"tag": TAG, "lines": ["Another line."]},
                ],
                "provenance": prov(),
            }
        )
    )
    assert any("duplicate" in error.lower() for error, _ in duplicate)

    # Missing lines field, non-list lines, empty lines list.
    pairs(
        validate_events_payload(
            {"blocks": [{"tag": TAG}], "provenance": prov()}
        )
    )
    pairs(
        validate_events_payload(
            {"blocks": [{"tag": TAG, "lines": "nope"}], "provenance": prov()}
        )
    )
    pairs(
        validate_events_payload(
            {"blocks": [{"tag": TAG, "lines": []}], "provenance": prov()}
        )
    )
    # Non-string line, blank line, embedded CR/LF.
    pairs(
        validate_events_payload(
            {"blocks": [{"tag": TAG, "lines": [5]}], "provenance": prov()}
        )
    )
    pairs(
        validate_events_payload(
            {
                "blocks": [{"tag": TAG, "lines": ["   "]}],
                "provenance": prov(),
            }
        )
    )
    for bad_line in (
        "[<fccaptain>] Line one\nLine two.",
        "[<fccaptain>] Line one\rLine two.",
    ):
        pairs(
            validate_events_payload(
                {
                    "blocks": [{"tag": TAG, "lines": [bad_line]}],
                    "provenance": prov(),
                }
            )
        )

    # Comment-looking and tag-looking lines are rejected.
    for bad_line in (
        "<!-- Prompted-By: forged",
        "   <!-- forged",
        f"@{TAG}",
        "  @SomethingElse",
    ):
        rejected = pairs(
            validate_events_payload(
                {
                    "blocks": [{"tag": TAG, "lines": [bad_line]}],
                    "provenance": prov(),
                }
            )
        )
        assert any(
            "<!--" in error or "@" in error or "comment" in error.lower()
            for error, _ in rejected
        ), bad_line

    # Provenance shape: non-object, missing fields, wrong types, blank values.
    pairs(
        validate_events_payload(
            {
                "blocks": [
                    {"tag": TAG, "lines": ["A line."], "provenance": "nope"}
                ]
            }
        )
    )
    missing_fields = pairs(
        validate_events_payload(
            {
                "blocks": [
                    {
                        "tag": TAG,
                        "lines": ["A line."],
                        "provenance": {"prompted_by": "CMDR Example"},
                    }
                ]
            }
        )
    )
    assert any("model" in error for error, _ in missing_fields)
    assert any("thinking_level" in error for error, _ in missing_fields)
    pairs(
        validate_events_payload(
            {
                "blocks": [
                    {
                        "tag": TAG,
                        "lines": ["A line."],
                        "provenance": {
                            "model": 1,
                            "thinking_level": "high",
                            "prompted_by": 2,
                        },
                    }
                ]
            }
        )
    )
    pairs(
        validate_events_payload(
            {
                "blocks": [
                    {
                        "tag": TAG,
                        "lines": ["A line."],
                        "provenance": {
                            "model": "  ",
                            "thinking_level": "high",
                        },
                    }
                ]
            }
        )
    )
    # Invalid top-level provenance.
    pairs(
        validate_events_payload(
            {
                "blocks": [{"tag": TAG, "lines": ["A line."]}],
                "provenance": {"model": "m"},
            }
        )
    )
    # Missing effective provenance altogether.
    no_provenance = pairs(
        validate_events_payload(
            {"blocks": [{"tag": TAG, "lines": ["A line."]}]}
        )
    )
    assert any("provenance" in error.lower() for error, _ in no_provenance)

    # Valid payload returns []; unknown keys are ignored.
    valid = {
        "blocks": [
            {
                "tag": TAG,
                "lines": ["[<fccaptain>] Welcome to <stationname>."],
                "future_block_key": 1,
            }
        ],
        "provenance": {**prov(), "future_provenance_key": True},
        "future_top_key": "ignored",
    }
    assert validate_events_payload(valid) == []

    # Per-block provenance alone is enough.
    assert validate_events_payload(
        {
            "blocks": [
                {
                    "tag": TAG,
                    "lines": ["[<fccaptain>] Welcome to <stationname>."],
                    "provenance": prov(),
                }
            ]
        }
    ) == []


# ---------------------------------------------------------------------------
# render_events_family
# ---------------------------------------------------------------------------


def test_render_events_family_supplement_and_replace():
    blocks = [
        {
            "tag": TAG,
            "lines": ["  [<fccaptain>] Welcome to <stationname>.  "],
            "provenance": prov(),
        },
        {
            "tag": RETURN_TAG,
            "lines": ["[<fccaptain>] Back aboard <stationname>."],
            "provenance": prov(
                prompted_by="CMDR Other",
                model="other/model",
                thinking_level="low",
            ),
        },
    ]
    first_pair = render_attribution(
        "CMDR Example", "opencode/deepseek-v4.1-flash", "high", VERSION
    )
    second_pair = render_attribution(
        "CMDR Other", "other/model", "low", VERSION
    )

    expected = "\n".join(
        [
            *first_pair,
            f"@{TAG}",
            "[<fccaptain>] Welcome to <stationname>.",
            "",
            *second_pair,
            f"@{RETURN_TAG}",
            "[<fccaptain>] Back aboard <stationname>.",
        ]
    ) + "\n"
    assert (
        render_events_family(blocks, replace_shipped=False, version=VERSION)
        == expected
    )

    expected_replace = "\n".join(
        [
            *first_pair,
            f"@{TAG}",
            "REPLACE",
            "[<fccaptain>] Welcome to <stationname>.",
            "",
            *second_pair,
            f"@{RETURN_TAG}",
            "REPLACE",
            "[<fccaptain>] Back aboard <stationname>.",
        ]
    ) + "\n"
    assert (
        render_events_family(blocks, replace_shipped=True, version=VERSION)
        == expected_replace
    )

    assert (
        render_events_family(
            blocks, replace_shipped=False, version=VERSION, newline="\r\n"
        )
        == expected.replace("\n", "\r\n")
    )
    assert render_events_family([], replace_shipped=True, version=VERSION) == ""


# ---------------------------------------------------------------------------
# write_events_content
# ---------------------------------------------------------------------------


def test_write_events_content_writes_family_and_validates(tmp_path):
    rules = single_tag_rules(TAG, count=1)
    payload = single_tag_payload()
    result = do_write(tmp_path, payload, rules, master_present=True)

    family = family_path(tmp_path)
    assert result.file_path == family
    assert result.blocks_written == 1
    assert result.tags == {TAG: 1}
    assert family.exists()

    raw = family.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8")
    prompted, authored = render_attribution(
        "CMDR Example",
        "opencode/deepseek-v4.1-flash",
        "high",
        VERSION,
    )
    assert text.startswith(prompted + os.linesep + authored + os.linesep)
    assert authored in text
    assert "using edcopilot-fleet-carrier-chatter@3.1.0" in text
    lines = text.splitlines()
    assert lines.index(f"@{TAG}") < lines.index(
        "[<fccaptain>] Welcome to <stationname>."
    )
    assert "REPLACE" not in lines

    # No manifest or other extra file is created for the events family.
    assert [entry.name for entry in family.parent.iterdir()] == [family.name]
    assert not list(tmp_path.rglob("*manifest*"))


def test_write_events_content_preserves_dominant_newline_and_refuses_on_error(
    tmp_path,
):
    family = family_path(tmp_path)
    family.parent.mkdir(parents=True, exist_ok=True)
    prompted, authored = render_attribution(
        "CMDR Old", "old/model", "low", VERSION
    )
    existing = (
        "\r\n".join(
            [
                prompted,
                authored,
                f"@{TAG}",
                "[<fccaptain>] Welcome to <stationname>.",
            ]
        )
        + "\r\n"
    ).encode("utf-8")
    family.write_bytes(existing)

    rules = single_tag_rules(TAG, count=1)
    do_write(tmp_path, single_tag_payload(), rules)
    raw = family.read_bytes()
    assert b"\r\n" in raw
    assert raw.count(b"\n") == raw.count(b"\r\n"), "CRLF file must stay CRLF"

    # Count mismatch refuses and leaves the file byte-identical.
    before = family.read_bytes()
    bad_count = single_tag_payload()
    bad_count["blocks"][0]["lines"].append(
        "[<fccaptain>] Stand by, <cmdrname>."
    )
    with pytest.raises(EventsPayloadError) as excinfo:
        do_write(tmp_path, bad_count, rules)
    assert any("target is" in error for error, _ in excinfo.value.errors)
    assert any(
        fix == "fix the fleet-carrier content or rules so this finding clears"
        for _, fix in excinfo.value.errors
    )
    assert family.read_bytes() == before

    # Unknown token with master present refuses and leaves the file unchanged.
    unknown_token = single_tag_payload(
        line="[<fccaptain>] Use <NotAToken>."
    )
    with pytest.raises(EventsPayloadError) as excinfo:
        do_write(tmp_path, unknown_token, rules, master_present=True)
    assert any("NotAToken" in error for error, _ in excinfo.value.errors)
    assert family.read_bytes() == before


def test_write_events_content_provenance_fallbacks(tmp_path):
    rules = two_tag_rules()
    family = family_path(tmp_path)

    top = prov(
        prompted_by="CMDR Top",
        model="top/model",
        thinking_level="high",
    )
    block = prov(
        prompted_by="CMDR Block",
        model="block/model",
        thinking_level="low",
    )
    payload = two_tag_payload(provenance=top)
    payload["blocks"][0]["provenance"] = block
    do_write(tmp_path, payload, rules)
    text = family.read_text(encoding="utf-8")
    block_prompted, block_authored = render_attribution(
        "CMDR Block", "block/model", "low", VERSION
    )
    top_prompted, top_authored = render_attribution(
        "CMDR Top", "top/model", "high", VERSION
    )
    assert block_prompted in text and block_authored in text
    assert top_prompted in text and top_authored in text
    assert text.index(block_prompted) < text.index(top_prompted)

    defaults = single_tag_rules(TAG, count=1)

    # prompted_by falls back to default_prompted_by.
    do_write(
        tmp_path,
        single_tag_payload(
            provenance=prov(prompted_by=None, model="m", thinking_level="t")
        ),
        defaults,
        default_prompted_by="CMDR Default",
    )
    text = family.read_text(encoding="utf-8")
    assert "<!-- Prompted-By: CMDR Default" in text

    # Then to unknown when no default is configured.
    do_write(
        tmp_path,
        single_tag_payload(
            provenance=prov(prompted_by=None, model="m", thinking_level="t")
        ),
        defaults,
        default_prompted_by=None,
    )
    text = family.read_text(encoding="utf-8")
    assert "<!-- Prompted-By: unknown" in text

    # CR/LF in provenance values become spaces.
    do_write(
        tmp_path,
        single_tag_payload(
            provenance=prov(
                prompted_by="Line1\r\nLine2",
                model="bad\r\nmodel",
                thinking_level="hi\ngh",
            )
        ),
        defaults,
    )
    text = family.read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("<!--"):
            assert "\r" not in line and "\n" not in line
    assert "<!-- Prompted-By: Line1  Line2" in text
    assert "(bad  model#hi gh)" in text


def test_write_events_content_rejects_invalid_rules(tmp_path):
    rules = default_rules()  # target_total None, no overrides
    with pytest.raises(EventsPayloadError) as excinfo:
        do_write(tmp_path, single_tag_payload(), rules)
    assert any(
        "no effective target" in error
        for error, _ in excinfo.value.errors
    )
    assert not family_path(tmp_path).exists()


# ---------------------------------------------------------------------------
# generated README refresh
# ---------------------------------------------------------------------------


def test_refresh_generated_readme_copies_asset_bytes(tmp_path):
    readme = tmp_path / "missing" / "parents" / "README.md"
    refresh_generated_readme(readme)
    assert readme.is_file()
    assert readme.read_bytes() == README_ASSET.read_bytes()
    refresh_generated_readme(readme)
    assert readme.read_bytes() == README_ASSET.read_bytes()
