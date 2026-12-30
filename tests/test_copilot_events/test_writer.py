"""Hermetic tests for the copilot-events writer.

Covers payload schema validation, exact family rendering (attribution pair,
``@tag``, optional ``REPLACE``, blank-line and newline rules, empty-input
result), writing a valid family under ``tmp_path`` (UTF-8 without BOM,
dominant-newline preservation, shared generated README refresh), refusal on
invalid payload, unknown tag, duplicate tag, target 0, invalid rules and
content errors with nothing touched, provenance resolution (per-block
override, top-level fallback, ``default_prompted_by``/``unknown``, CR/LF
normalization) and the absence of sibling-skill strings.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from edcpe.common.attribution import render_attribution
from edcpe.state.rules import TargetOverride, Theme, default_rules
from edcpe.write.writer import (
    PayloadError,
    refresh_generated_readme,
    render_family,
    validate_payload,
    write_content,
)

VERSION = "3.2.0"
ADDRESS = "DefaultCommanderAddress"
CONFIRMED = "ConfirmedCommander"
WRITER_SOURCE = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-copilot-events"
    / "scripts"
    / "edcpe"
    / "write"
    / "writer.py"
)
README_ASSET = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-copilot-events"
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
        / "Copilot-Events-demo.txt"
    )


def rules_for(*targets, replace_shipped=False):
    """Valid rules targeting the given ``(tag, count)`` pairs; all else 0."""
    rules = default_rules()
    rules.personality = ["Friendly and concise."]
    rules.themes = [
        Theme(name="Standard", description="General chatter", count=1)
    ]
    rules.target_total = 0
    rules.target_overrides = [
        TargetOverride(pattern=tag, count=count) for tag, count in targets
    ]
    rules.replace_shipped = replace_shipped
    return rules


def single_tag_rules(tag, count=1, *, replace_shipped=False):
    return rules_for((tag, count), replace_shipped=replace_shipped)


def single_tag_payload(provenance=None, line="Welcome aboard, <cmdrname>."):
    """One valid payload for ``ADDRESS`` with optional provenance."""
    return {
        "blocks": [
            {
                "tag": ADDRESS,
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
                "tag": ADDRESS,
                "lines": ["Welcome aboard, <cmdrname>."],
            },
            {
                "tag": CONFIRMED,
                "lines": ["All stations ready, <cmdrname>."],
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
    master_present=True,
    default_prompted_by=None,
):
    """Run ``write_content`` against the ``tmp_path`` content root."""
    return write_content(
        payload,
        family_path=family_path(tmp_path),
        rules=rules,
        master_tokens={} if master_tokens is None else master_tokens,
        master_present=master_present,
        default_prompted_by=default_prompted_by,
        version=VERSION,
    )


# ---------------------------------------------------------------------------
# validate_payload
# ---------------------------------------------------------------------------


def test_validate_payload_aggregates_errors():
    def pairs(problems):
        assert problems, "expected at least one (error, fix) pair"
        for error, fix in problems:
            assert isinstance(error, str) and error.strip()
            assert isinstance(fix, str) and fix.strip()
        return problems

    # Not an object.
    pairs(validate_payload(["not", "an", "object"]))
    # Missing blocks.
    assert any(
        '"blocks"' in error
        for error, _ in pairs(validate_payload({"provenance": prov()}))
    )
    # Non-list blocks.
    pairs(validate_payload({"blocks": "nope", "provenance": prov()}))
    # Empty blocks list.
    pairs(validate_payload({"blocks": [], "provenance": prov()}))
    # Non-object block.
    pairs(validate_payload({"blocks": ["nope"], "provenance": prov()}))
    # Missing tag.
    pairs(
        validate_payload(
            {"blocks": [{"lines": ["A line."]}], "provenance": prov()}
        )
    )
    # Empty tag.
    pairs(
        validate_payload(
            {
                "blocks": [{"tag": "  ", "lines": ["A line."]}],
                "provenance": prov(),
            }
        )
    )

    # Unknown tags are accepted here: the writer checks them against the
    # registry with a clear fix.
    assert (
        validate_payload(
            {
                "blocks": [{"tag": "NotAnOwnedTag", "lines": ["A line."]}],
                "provenance": prov(),
            }
        )
        == []
    )

    # Duplicate tag.
    duplicate = pairs(
        validate_payload(
            {
                "blocks": [
                    {"tag": ADDRESS, "lines": ["A line."]},
                    {"tag": ADDRESS, "lines": ["Another line."]},
                ],
                "provenance": prov(),
            }
        )
    )
    assert any("duplicate" in error.lower() for error, _ in duplicate)

    # Missing lines field, non-list lines, empty lines list.
    pairs(
        validate_payload(
            {"blocks": [{"tag": ADDRESS}], "provenance": prov()}
        )
    )
    pairs(
        validate_payload(
            {"blocks": [{"tag": ADDRESS, "lines": "nope"}], "provenance": prov()}
        )
    )
    pairs(
        validate_payload(
            {"blocks": [{"tag": ADDRESS, "lines": []}], "provenance": prov()}
        )
    )
    # Non-string line, blank line, embedded CR/LF.
    pairs(
        validate_payload(
            {"blocks": [{"tag": ADDRESS, "lines": [5]}], "provenance": prov()}
        )
    )
    pairs(
        validate_payload(
            {
                "blocks": [{"tag": ADDRESS, "lines": ["   "]}],
                "provenance": prov(),
            }
        )
    )
    for bad_line in (
        "Line one\nLine two.",
        "Line one\rLine two.",
    ):
        pairs(
            validate_payload(
                {
                    "blocks": [{"tag": ADDRESS, "lines": [bad_line]}],
                    "provenance": prov(),
                }
            )
        )

    # Comment-looking and tag-looking lines are rejected.
    for bad_line in (
        "<!-- Prompted-By: forged",
        "   <!-- forged",
        f"@{ADDRESS}",
        "  @SomethingElse",
    ):
        rejected = pairs(
            validate_payload(
                {
                    "blocks": [{"tag": ADDRESS, "lines": [bad_line]}],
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
        validate_payload(
            {
                "blocks": [
                    {"tag": ADDRESS, "lines": ["A line."], "provenance": "nope"}
                ]
            }
        )
    )
    missing_fields = pairs(
        validate_payload(
            {
                "blocks": [
                    {
                        "tag": ADDRESS,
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
        validate_payload(
            {
                "blocks": [
                    {
                        "tag": ADDRESS,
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
        validate_payload(
            {
                "blocks": [
                    {
                        "tag": ADDRESS,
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
        validate_payload(
            {
                "blocks": [{"tag": ADDRESS, "lines": ["A line."]}],
                "provenance": {"model": "m"},
            }
        )
    )
    # Missing effective provenance altogether.
    no_provenance = pairs(
        validate_payload(
            {"blocks": [{"tag": ADDRESS, "lines": ["A line."]}]}
        )
    )
    assert any("provenance" in error.lower() for error, _ in no_provenance)

    # Valid payload returns []; unknown keys are ignored.
    valid = {
        "blocks": [
            {
                "tag": ADDRESS,
                "lines": ["Welcome aboard, <cmdrname>."],
                "future_block_key": 1,
            }
        ],
        "provenance": {**prov(), "future_provenance_key": True},
        "future_top_key": "ignored",
    }
    assert validate_payload(valid) == []

    # Per-block provenance alone is enough.
    assert validate_payload(
        {
            "blocks": [
                {
                    "tag": ADDRESS,
                    "lines": ["Welcome aboard, <cmdrname>."],
                    "provenance": prov(),
                }
            ]
        }
    ) == []


# ---------------------------------------------------------------------------
# render_family
# ---------------------------------------------------------------------------


def test_render_family_supplement_and_replace():
    blocks = [
        {
            "tag": ADDRESS,
            "lines": ["  Welcome aboard, <cmdrname>.  "],
            "provenance": prov(),
        },
        {
            "tag": CONFIRMED,
            "lines": ["All stations ready, <cmdrname>."],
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
            f"@{ADDRESS}",
            "Welcome aboard, <cmdrname>.",
            "",
            *second_pair,
            f"@{CONFIRMED}",
            "All stations ready, <cmdrname>.",
        ]
    ) + "\n"
    assert (
        render_family(blocks, replace_shipped=False, version=VERSION)
        == expected
    )

    expected_replace = "\n".join(
        [
            *first_pair,
            f"@{ADDRESS}",
            "REPLACE",
            "Welcome aboard, <cmdrname>.",
            "",
            *second_pair,
            f"@{CONFIRMED}",
            "REPLACE",
            "All stations ready, <cmdrname>.",
        ]
    ) + "\n"
    assert (
        render_family(blocks, replace_shipped=True, version=VERSION)
        == expected_replace
    )

    assert (
        render_family(
            blocks, replace_shipped=False, version=VERSION, newline="\r\n"
        )
        == expected.replace("\n", "\r\n")
    )
    assert render_family([], replace_shipped=True, version=VERSION) == ""


# ---------------------------------------------------------------------------
# write_content
# ---------------------------------------------------------------------------


def test_write_content_writes_family_and_validates(tmp_path):
    rules = single_tag_rules(ADDRESS, count=1)
    payload = single_tag_payload()
    result = do_write(tmp_path, payload, rules, master_present=True)

    family = family_path(tmp_path)
    assert result.file_path == family
    assert result.blocks_written == 1
    assert result.tags == {ADDRESS: 1}
    assert result.warnings == ()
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
    assert "using edcopilot-copilot-events@3.2.0" in text
    lines = text.splitlines()
    assert lines.index(f"@{ADDRESS}") < lines.index(
        "Welcome aboard, <cmdrname>."
    )
    assert "REPLACE" not in lines

    # No manifest or other extra file is created for the events family.
    assert [entry.name for entry in family.parent.iterdir()] == [family.name]
    assert not list(tmp_path.rglob("*manifest*"))

    # The shared generated/README.md is refreshed byte-identically.
    readme = tmp_path / "generated" / "README.md"
    assert readme.is_file()
    assert readme.read_bytes() == README_ASSET.read_bytes()


def test_write_content_preserves_dominant_newline_and_refuses_on_error(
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
                f"@{ADDRESS}",
                "Welcome aboard, <cmdrname>.",
            ]
        )
        + "\r\n"
    ).encode("utf-8")
    family.write_bytes(existing)

    rules = single_tag_rules(ADDRESS, count=1)
    do_write(tmp_path, single_tag_payload(), rules)
    raw = family.read_bytes()
    assert b"\r\n" in raw
    assert raw.count(b"\n") == raw.count(b"\r\n"), "CRLF file must stay CRLF"

    # Count mismatch refuses and leaves the file byte-identical.
    before = family.read_bytes()
    bad_count = single_tag_payload()
    bad_count["blocks"][0]["lines"].append(
        "Stand by, <cmdrname>."
    )
    with pytest.raises(PayloadError) as excinfo:
        do_write(tmp_path, bad_count, rules)
    assert any("target is" in error for error, _ in excinfo.value.errors)
    assert any(
        fix == "fix the content or rules so this finding clears"
        for _, fix in excinfo.value.errors
    )
    assert family.read_bytes() == before

    # Unknown token with master present refuses and leaves the file unchanged.
    unknown_token = single_tag_payload(line="Use <NotAToken> now.")
    with pytest.raises(PayloadError) as excinfo:
        do_write(tmp_path, unknown_token, rules, master_present=True)
    assert any("NotAToken" in error for error, _ in excinfo.value.errors)
    assert family.read_bytes() == before


def test_write_content_missing_master_surfaces_warning_without_refusing(
    tmp_path,
):
    rules = single_tag_rules(ADDRESS, count=1)
    result = do_write(
        tmp_path, single_tag_payload(), rules, master_present=False
    )
    assert result.warnings == (
        "master file not found; token validation is limited to the shipped "
        "baseline sets",
    )
    assert family_path(tmp_path).is_file()


def test_write_content_provenance_fallbacks(tmp_path):
    rules = rules_for((ADDRESS, 1), (CONFIRMED, 1))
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

    defaults = single_tag_rules(ADDRESS, count=1)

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


def test_write_content_rejects_invalid_rules(tmp_path):
    rules = rules_for()
    rules.target_total = None  # no effective target for any owned tag
    with pytest.raises(PayloadError) as excinfo:
        do_write(tmp_path, single_tag_payload(), rules)
    assert any(
        "no effective target" in error
        for error, _ in excinfo.value.errors
    )
    assert not family_path(tmp_path).exists()
    assert not (tmp_path / "generated" / "README.md").exists()


def test_write_content_rejects_unknown_tag_duplicate_and_target_zero(tmp_path):
    family = family_path(tmp_path)
    readme = tmp_path / "generated" / "README.md"
    rules = rules_for((ADDRESS, 1))

    # Unknown tag: clear message and fix, nothing written.
    unknown = {
        "blocks": [
            {
                "tag": "NotAnOwnedTag",
                "lines": ["Some line."],
                "provenance": prov(),
            }
        ]
    }
    with pytest.raises(PayloadError) as excinfo:
        do_write(tmp_path, unknown, rules)
    assert (
        "unknown tag @NotAnOwnedTag",
        "use an owned tag from the registry",
    ) in excinfo.value.errors
    assert not family.exists()
    assert not readme.exists()

    # Duplicate tag block.
    duplicate = {
        "blocks": [
            {"tag": ADDRESS, "lines": ["Welcome aboard, <cmdrname>."]},
            {"tag": ADDRESS, "lines": ["Stand by, <cmdrname>."]},
        ],
        "provenance": prov(),
    }
    with pytest.raises(PayloadError):
        do_write(tmp_path, duplicate, rules)
    assert not family.exists()
    assert not readme.exists()

    # Effective target 0.
    zero_rules = rules_for()  # target_total 0, no overrides
    zero = {
        "blocks": [
            {
                "tag": ADDRESS,
                "lines": ["Welcome aboard, <cmdrname>."],
                "provenance": prov(),
            }
        ]
    }
    with pytest.raises(PayloadError) as excinfo:
        do_write(tmp_path, zero, zero_rules)
    assert (
        f"tag @{ADDRESS} has effective target 0",
        "remove the block or raise its target with edcpe.py rules "
        "target-add",
    ) in excinfo.value.errors
    assert not family.exists()
    assert not readme.exists()


def test_write_content_rejects_invalid_payload(tmp_path):
    family = family_path(tmp_path)
    rules = single_tag_rules(ADDRESS, count=1)
    with pytest.raises(PayloadError):
        do_write(tmp_path, {"blocks": []}, rules)
    assert not family.exists()


def test_write_content_has_no_sibling_skill_strings():
    source = WRITER_SOURCE.read_text(encoding="utf-8")
    assert "edcfc" not in source.lower()
    assert "fleet-carrier" not in source.lower()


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
