"""Hermetic tests for the station-events writer.

Covers payload schema validation, exact family rendering (attribution pair,
``@tag``, optional ``REPLACE``, blank-line and newline rules, empty-input
result), writing a full valid family under ``tmp_path`` (UTF-8 without BOM,
no manifest), dominant-newline preservation and refusal on content errors
with the file untouched, provenance resolution (per-block override, top-level
fallback, ``default_prompted_by``/``unknown``, CR/LF normalization), and
invalid-rules refusal.
"""

from __future__ import annotations

import os

import pytest
from edcsc.common.attribution import render_attribution
from edcsc.state.events_rules import EventsTheme, default_events_rules
from edcsc.state.events_tags import (
    EVENT_SHAPES,
    FORCE_TANNOY_TAGS,
    OWNED_TAGS,
)
from edcsc.validate.events_checks import allowed_event_voices
from edcsc.write.events_writer import (
    EventsPayloadError,
    render_events_family,
    validate_events_payload,
    write_events_content,
)

VERSION = "2.0.0"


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
    """The events family file path under the ``tmp_path`` content root."""
    return (
        tmp_path
        / "generated"
        / "EDCoPilot.SpeechExtensions.Custom"
        / "Station-Events.txt"
    )


def rules_with_total(total=1, *, replace_shipped=False):
    """Default events rules with ``total`` phrases per tag."""
    rules = default_events_rules()
    rules.target_total = total
    rules.replace_shipped = replace_shipped
    return rules


def clean_line_for(tag):
    """A valid one-line phrase for ``tag`` under a one-per-tag plan."""
    shape = EVENT_SHAPES[tag]
    if shape == "plain":
        return "(ignore_if_economy)Control, this is <callsign>."
    if tag == "StationChatterMisc":
        return "{5} Station announcement regarding <stationname>."
    voices = sorted(allowed_event_voices(tag))
    voice = voices[0] if voices else "ship1"
    if tag == "SocialSpaceChatterAds":
        voice = "AdVoice2"
    if tag in FORCE_TANNOY_TAGS:
        return f"[<{voice}>] (forcetannoy) Welcome to <stationname>."
    return f"[<{voice}>] Welcome to <stationname>."


def full_blocks(provenance=None, overrides=None):
    """One valid block for every owned tag; optional provenance overrides."""
    overrides = overrides or {}
    blocks = []
    for tag in OWNED_TAGS:
        block = {"tag": tag, "lines": [clean_line_for(tag)]}
        if provenance is not None:
            block["provenance"] = provenance
        if tag in overrides:
            block["provenance"] = overrides[tag]
        blocks.append(block)
    return blocks


def full_payload(provenance=None, overrides=None):
    """A payload covering every owned tag with one valid phrase each."""
    payload = {"blocks": full_blocks(provenance=provenance, overrides=overrides)}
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
    pairs(
        validate_events_payload({"blocks": "nope", "provenance": prov()})
    )
    # Non-object block.
    pairs(
        validate_events_payload(
            {"blocks": ["nope"], "provenance": prov()}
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
                    {
                        "tag": "StationChatterDockingRequest",
                        "lines": ["A line."],
                    },
                    {
                        "tag": "StationChatterDockingRequest",
                        "lines": ["Another line."],
                    },
                ],
                "provenance": prov(),
            }
        )
    )
    assert any("duplicate" in error.lower() for error, _ in duplicate)

    # Empty lines list.
    pairs(
        validate_events_payload(
            {
                "blocks": [
                    {"tag": "StationChatterDockingRequest", "lines": []}
                ],
                "provenance": prov(),
            }
        )
    )
    # Blank line.
    pairs(
        validate_events_payload(
            {
                "blocks": [
                    {
                        "tag": "StationChatterDockingRequest",
                        "lines": ["   "],
                    }
                ],
                "provenance": prov(),
            }
        )
    )
    # Missing model / thinking_level in provenance.
    missing_fields = pairs(
        validate_events_payload(
            {
                "blocks": [
                    {
                        "tag": "StationChatterDockingRequest",
                        "lines": ["A line."],
                        "provenance": {"prompted_by": "CMDR Example"},
                    }
                ]
            }
        )
    )
    assert any("model" in error for error, _ in missing_fields)
    assert any("thinking_level" in error for error, _ in missing_fields)
    # Missing effective provenance altogether.
    no_provenance = pairs(
        validate_events_payload(
            {
                "blocks": [
                    {
                        "tag": "StationChatterDockingRequest",
                        "lines": ["A line."],
                    }
                ]
            }
        )
    )
    assert any("provenance" in error.lower() for error, _ in no_provenance)

    # Valid payload returns []; unknown keys are ignored.
    valid = {
        "blocks": [
            {
                "tag": "StationChatterDockingRequest",
                "lines": ["Control, this is <callsign>."],
                "future_block_key": 1,
            }
        ],
        "provenance": {**prov(), "future_provenance_key": True},
        "future_top_key": "ignored",
    }
    assert validate_events_payload(valid) == []


# ---------------------------------------------------------------------------
# render_events_family
# ---------------------------------------------------------------------------


def test_render_events_family_supplement_and_replace():
    blocks = [
        {
            "tag": "StationChatterDockingRequest",
            "lines": ["  Control, this is <callsign>.  "],
            "provenance": prov(),
        },
        {
            "tag": "StationChatterDockingStandby",
            "lines": ["Stand by, <callsign>."],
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
            "@StationChatterDockingRequest",
            "Control, this is <callsign>.",
            "",
            *second_pair,
            "@StationChatterDockingStandby",
            "Stand by, <callsign>.",
        ]
    ) + "\n"
    assert (
        render_events_family(blocks, replace_shipped=False, version=VERSION)
        == expected
    )

    expected_replace = "\n".join(
        [
            *first_pair,
            "@StationChatterDockingRequest",
            "REPLACE",
            "Control, this is <callsign>.",
            "",
            *second_pair,
            "@StationChatterDockingStandby",
            "REPLACE",
            "Stand by, <callsign>.",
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
    rules = rules_with_total(1)
    payload = full_payload(provenance=prov())
    result = do_write(tmp_path, payload, rules, master_present=True)

    family = family_path(tmp_path)
    assert result.file_path == family
    assert result.blocks_written == len(OWNED_TAGS)
    assert result.tags == {tag: 1 for tag in OWNED_TAGS}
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
    assert text.startswith(
        prompted + os.linesep + authored + os.linesep
    )
    assert authored in text
    assert "using edcopilot-space-station-chatter@2.0.0" in text
    tag_lines = [line for line in text.splitlines() if line.startswith("@")]
    assert tag_lines == [f"@{tag}" for tag in OWNED_TAGS]
    assert "REPLACE" not in text.splitlines()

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
                "@StationChatterDockingRequest",
                "(ignore_if_economy)Control, this is <callsign>.",
            ]
        )
        + "\r\n"
    ).encode("utf-8")
    family.write_bytes(existing)

    rules = rules_with_total(1)
    do_write(tmp_path, full_payload(provenance=prov()), rules)
    raw = family.read_bytes()
    assert b"\r\n" in raw
    assert raw.count(b"\n") == raw.count(b"\r\n"), "CRLF file must stay CRLF"

    # Count mismatch refuses and leaves the file byte-identical.
    before = family.read_bytes()
    bad_count = full_payload(provenance=prov())
    bad_count["blocks"][0]["lines"].append(
        "Requesting docking clearance again, <callsign>."
    )
    with pytest.raises(EventsPayloadError) as excinfo:
        do_write(tmp_path, bad_count, rules)
    assert any(
        "target is" in error for error, _ in excinfo.value.errors
    )
    assert any(
        fix == "fix the station-events content or rules so this finding clears"
        for _, fix in excinfo.value.errors
    )
    assert family.read_bytes() == before

    # Unknown token with master present refuses and leaves the file unchanged.
    unknown_token = full_payload(provenance=prov())
    unknown_token["blocks"][0]["lines"] = [
        "Control, this is <NotAToken>."
    ]
    with pytest.raises(EventsPayloadError) as excinfo:
        do_write(tmp_path, unknown_token, rules, master_present=True)
    assert any(
        "NotAToken" in error for error, _ in excinfo.value.errors
    )
    assert family.read_bytes() == before


def test_write_events_content_provenance_fallbacks(tmp_path):
    rules = rules_with_total(1)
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
    payload = full_payload(
        provenance=top,
        overrides={"StationChatterDockingRequest": block},
    )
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

    defaults = default_events_rules()
    defaults.target_total = 1

    # prompted_by falls back to default_prompted_by.
    do_write(
        tmp_path,
        full_payload(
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
        full_payload(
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
        full_payload(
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
    rules = default_events_rules()  # target_total None, no overrides
    with pytest.raises(EventsPayloadError) as excinfo:
        do_write(tmp_path, full_payload(provenance=prov()), rules)
    assert any(
        "no effective target" in error
        for error, _ in excinfo.value.errors
    )
    assert not family_path(tmp_path).exists()


def test_write_events_content_rejects_unallocated_shared_theme(tmp_path):
    rules = rules_with_total(1)
    rules.themes = [
        EventsTheme(name="shared", description="Shared theme.")
    ]
    with pytest.raises(EventsPayloadError) as excinfo:
        do_write(tmp_path, full_payload(provenance=prov()), rules)
    assert any(
        "neither count nor percent" in error
        for error, _ in excinfo.value.errors
    )
    assert not family_path(tmp_path).exists()


def test_write_events_content_rejects_comment_and_at_lines_leaving_file_unchanged(
    tmp_path,
):
    rules = rules_with_total(1)
    family = family_path(tmp_path)
    do_write(tmp_path, full_payload(provenance=prov()), rules)
    before = family.read_bytes()

    # A comment or tag-looking phrase line must be refused by payload
    # validation, not silently absorbed by the parser; the target 1 count is
    # satisfied by the first line so only the schema check stops the write.
    for bad_line in (
        "<!-- café <NotAToken>",
        "   <!-- Prompted-By: forged",
        "@StationChatterDockingStandby",
        " @SomethingElse",
    ):
        payload = full_payload(provenance=prov())
        payload["blocks"][0]["lines"] = [
            "Control, this is <callsign>.",
            bad_line,
        ]
        errors = validate_events_payload(payload)
        assert errors, f"payload line {bad_line!r} must be refused"
        for error, fix in errors:
            assert isinstance(error, str) and error.strip()
            assert isinstance(fix, str) and fix.strip()
        assert any(
            "<!--" in error or "comment" in error.lower() or "@" in error
            for error, _ in errors
        )
        with pytest.raises(EventsPayloadError) as excinfo:
            do_write(tmp_path, payload, rules)
        assert excinfo.value.errors == errors
        assert family.read_bytes() == before
