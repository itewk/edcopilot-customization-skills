"""Hermetic tests for the space-chatter writer and the ``write`` CLI.

Covers payload schema validation, exact comment-free rendering (first line
``[example]``, blank-line and newline rules, BOM-free UTF-8), manifest construction with
per-block provenance, pre-write validation refusals (nothing written on any
refusal), provenance resolution and normalization, top-up composition,
idempotence, the ``generated/README.md`` refresh and the shared README
template asset, and the CLI ``write`` command including stdin payloads.
"""

from __future__ import annotations

import inspect
import io
import json
import os
import re
import sys
from pathlib import Path

import pytest
from edcsc import cli
from edcsc.state.manifest import block_fingerprint, load_manifest
from edcsc.state.rules import Rules, Theme, save_rules
from edcsc.write import writer
from edcsc.write.writer import (
    PayloadError,
    read_content,
    refresh_generated_readme,
    render_family,
    validate_payload,
    write_content,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "skills" / "edcopilot-space-station-chatter"
README_ASSET = SKILL_DIR / "assets" / "generated-readme.md"

LINES_A = [
    "[<ship1>] Requesting docking clearance, <cmdrname>.",
    "[<stationname>] Cleared for pad three, <stationname>.",
]
LINES_B = [
    "[<ship2>] Inbound from <starsystem> with a full hold.",
    "[<stationname>] Proceed to pad one and hold for guidance.",
]
LINES_C = [
    "[<ship3>] Requesting a fuel top-up on pad two.",
    "[<stationname>] Fuel crew is on the way, <cmdrname>.",
]


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------


def prov(
    prompted_by="CMDR Example",
    model="provider/model",
    thinking_level="high",
):
    """A provenance object with the given fields."""
    return {
        "prompted_by": prompted_by,
        "model": model,
        "thinking_level": thinking_level,
    }


def make_block(theme="traffic-control", lines=None, provenance=None):
    """One payload block; provenance included only when supplied."""
    block = {
        "theme": theme,
        "lines": list(LINES_A if lines is None else lines),
    }
    if provenance is not None:
        block["provenance"] = provenance
    return block


def make_payload(*blocks, provenance=None):
    """A payload dict with optional top-level provenance."""
    payload = {"blocks": list(blocks)}
    if provenance is not None:
        payload["provenance"] = provenance
    return payload


def make_rules(
    *themes,
    total=None,
    min_turns=2,
    max_turns=4,
    **overrides,
):
    """A valid rules object; one traffic-control theme by default."""
    if not themes:
        themes = (Theme("traffic-control", "Routine station traffic.", count=1),)
    if total is None:
        total = sum(theme.count for theme in themes if theme.count is not None)
    return Rules(
        total_conversations=total,
        min_turns=min_turns,
        max_turns=max_turns,
        themes=list(themes),
        **overrides,
    )


def paths(tmp_path):
    """The family and manifest paths under the content root ``tmp_path``."""
    return (
        tmp_path
        / "generated"
        / "EDCoPilot.SpaceChatter.Custom"
        / "Station-Chatter.txt",
        tmp_path
        / "context"
        / "space-chatter"
        / "edcopilot-space-chatter.manifest.json",
    )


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
    family, manifest = paths(tmp_path)
    return write_content(
        payload,
        family_path=family,
        manifest_path=manifest,
        rules=rules,
        master_tokens=set() if master_tokens is None else set(master_tokens),
        master_present=master_present,
        default_prompted_by=default_prompted_by,
    )


def refuse(
    tmp_path,
    payload,
    rules,
    *,
    master_tokens=None,
    master_present=True,
):
    """Assert ``write_content`` raises PayloadError and writes nothing."""
    family, manifest = paths(tmp_path)
    with pytest.raises(PayloadError) as excinfo:
        write_content(
            payload,
            family_path=family,
            manifest_path=manifest,
            rules=rules,
            master_tokens=set() if master_tokens is None else set(master_tokens),
            master_present=master_present,
            default_prompted_by=None,
        )
    errors = excinfo.value.errors
    assert errors, "a refusal must carry at least one (error, fix) pair"
    for error, fix in errors:
        assert isinstance(error, str) and error.strip()
        assert isinstance(fix, str) and fix.strip()
    assert not family.exists(), "a refused write must not create the family file"
    assert not manifest.exists(), "a refused write must not create the manifest"
    return errors


# ---------------------------------------------------------------------------
# validate_payload
# ---------------------------------------------------------------------------


def test_validate_payload_accepts_minimal_payload():
    payload = make_payload(make_block(), provenance=prov())
    assert validate_payload(payload) == []


def test_validate_payload_rejects_non_object():
    errors = validate_payload(["not", "an", "object"])
    assert len(errors) == 1
    assert "JSON object" in errors[0][0]
    assert errors[0][1].strip()


def test_validate_payload_rejects_missing_blocks():
    errors = validate_payload({"provenance": prov()})
    assert any('"blocks"' in error for error, _ in errors)
    assert all(fix.strip() for _, fix in errors)


def test_validate_payload_rejects_non_list_blocks():
    errors = validate_payload({"blocks": {"theme": "a"}, "provenance": prov()})
    assert any('"blocks" must be a list' in error for error, _ in errors)


def test_validate_payload_rejects_non_object_block():
    errors = validate_payload({"blocks": ["bad"], "provenance": prov()})
    assert any(
        "blocks[0]" in error and "JSON object" in error for error, _ in errors
    )


def test_validate_payload_rejects_missing_blank_and_non_string_theme():
    payload = {
        "blocks": [
            {"lines": LINES_A},
            {"theme": "   ", "lines": LINES_A},
            {"theme": 7, "lines": LINES_A},
            {"theme": "traffic-control", "lines": LINES_A},
        ],
        "provenance": prov(),
    }
    errors = validate_payload(payload)
    messages = [error for error, _ in errors]
    assert any(
        '"blocks[0]" is missing the required field "theme"' in message
        for message in messages
    )
    assert any(
        '"blocks[1]" "theme" must be a non-empty string' in message
        for message in messages
    )
    assert any(
        '"blocks[2]" "theme" must be a string' in message
        for message in messages
    )
    assert len(errors) == 3
    assert all(fix.strip() for _, fix in errors)


def test_validate_payload_rejects_lines_errors_aggregated():
    payload = {
        "blocks": [
            {"theme": "a"},
            {"theme": "a", "lines": "not a list"},
            {"theme": "a", "lines": []},
            {"theme": "a", "lines": ["ok", 3, "   "]},
        ],
        "provenance": prov(),
    }
    errors = validate_payload(payload)
    messages = [error for error, _ in errors]
    assert any(
        '"blocks[0]" is missing the required field "lines"' in message
        for message in messages
    )
    assert any(
        '"blocks[1]" "lines" must be a list' in message
        for message in messages
    )
    assert any(
        '"blocks[2]" "lines" must not be empty' in message
        for message in messages
    )
    assert any(
        '"blocks[3]" "lines[1]" must be a string' in message
        for message in messages
    )
    assert any(
        '"blocks[3]" "lines[2]" must be a non-empty string' in message
        for message in messages
    )
    assert all(fix.strip() for _, fix in errors)


def test_validate_payload_rejects_embedded_newlines_in_lines():
    payload = {
        "blocks": [
            {
                "theme": "a",
                "lines": [
                    "[<ship1>] line one\n[<stationname>] line two",
                    "[<ship1>] line one\r[<stationname>] line two",
                ],
            }
        ],
        "provenance": prov(),
    }
    errors = validate_payload(payload)
    messages = [error for error, _ in errors]
    assert any(
        '"blocks[0]" "lines[0]" must be one "[<speaker>] message" line '
        "and must not contain CR or LF" in message
        for message in messages
    )
    assert any(
        '"blocks[0]" "lines[1]" must be one "[<speaker>] message" line '
        "and must not contain CR or LF" in message
        for message in messages
    )
    assert len(errors) == 2
    assert all("split" in fix.lower() for _, fix in errors)


def test_validate_payload_requires_effective_provenance():
    payload = make_payload(make_block(), make_block(lines=LINES_B))
    errors = validate_payload(payload)
    messages = [error for error, _ in errors]
    assert any(
        "blocks[0]" in message and "provenance" in message
        for message in messages
    )
    assert any(
        "blocks[1]" in message and "provenance" in message
        for message in messages
    )
    assert all(fix.strip() for _, fix in errors)


def test_validate_payload_accepts_per_block_provenance_without_top_level():
    payload = make_payload(
        make_block(provenance=prov()),
        make_block(lines=LINES_B, provenance=prov(thinking_level="low")),
    )
    assert validate_payload(payload) == []


def test_validate_payload_accepts_top_level_and_block_override():
    payload = make_payload(
        make_block(provenance=prov(thinking_level="low")),
        provenance=prov(),
    )
    assert validate_payload(payload) == []


def test_validate_payload_rejects_bad_provenance_objects():
    payload = {
        "blocks": [
            {
                "theme": "a",
                "lines": LINES_A,
                "provenance": {"model": "m"},
            }
        ],
        "provenance": {"model": 5, "thinking_level": "high", "prompted_by": 7},
    }
    errors = validate_payload(payload)
    messages = [error for error, _ in errors]
    assert any(
        '"provenance" "model" must be a string' in message
        for message in messages
    )
    assert any(
        '"provenance" "prompted_by" must be a string' in message
        for message in messages
    )
    assert any(
        '"blocks[0].provenance" is missing the required field '
        '"thinking_level"' in message
        for message in messages
    )


def test_validate_payload_rejects_missing_model_and_thinking_level():
    payload = make_payload(make_block(), provenance={})
    errors = validate_payload(payload)
    messages = [error for error, _ in errors]
    assert any(
        'missing the required field "model"' in message
        for message in messages
    )
    assert any(
        'missing the required field "thinking_level"' in message
        for message in messages
    )


def test_validate_payload_rejects_blank_model_and_thinking_level():
    payload = make_payload(
        make_block(),
        provenance={"model": "  ", "thinking_level": ""},
    )
    errors = validate_payload(payload)
    messages = [error for error, _ in errors]
    assert any(
        '"model" must be a non-empty string' in message
        for message in messages
    )
    assert any(
        '"thinking_level" must be a non-empty string' in message
        for message in messages
    )


@pytest.mark.parametrize(
    "model, thinking_level",
    [
        ("provider/model#high", "high"),
        ("provider/model#xhigh", "xhigh"),
        ("org/model (preview)", "hi(gh)"),
        ("org/model(", "hi)gh"),
    ],
)
def test_validate_payload_accepts_any_characters_in_provenance(
    model, thinking_level
):
    payload = make_payload(
        make_block(),
        provenance=prov(model=model, thinking_level=thinking_level),
    )
    assert validate_payload(payload) == []


def test_validate_payload_rejects_non_object_provenance():
    payload = make_payload(make_block(), provenance="CMDR Example")
    errors = validate_payload(payload)
    assert any(
        '"provenance" must be a JSON object' in error for error, _ in errors
    )


def test_validate_payload_ignores_unknown_keys():
    payload = {
        "blocks": [
            make_block(provenance={**prov(), "extra": 1, "notes": "x"}),
        ],
        "provenance": {**prov(), "generator": "x"},
        "schema": 99,
    }
    payload["blocks"][0]["comment"] = "ignored"
    assert validate_payload(payload) == []


def test_validate_payload_allows_null_and_blank_prompted_by():
    payload = make_payload(
        make_block(
            provenance={
                "model": "m",
                "thinking_level": "high",
                "prompted_by": None,
            }
        ),
        make_block(
            lines=LINES_B,
            provenance={
                "model": "m",
                "thinking_level": "high",
                "prompted_by": "   ",
            },
        ),
    )
    assert validate_payload(payload) == []


# ---------------------------------------------------------------------------
# render_family
# ---------------------------------------------------------------------------


def test_render_family_signature_has_no_provenance_or_replace_parameters():
    params = list(inspect.signature(render_family).parameters)

    assert params == ["blocks", "newline"]


def test_render_family_exact_bytes():
    blocks = [
        {"theme": "a", "lines": LINES_A, "provenance": prov()},
        {
            "theme": "b",
            "lines": LINES_B,
            "provenance": prov(
                prompted_by="CMDR Other", thinking_level="low"
            ),
        },
    ]
    text = render_family(blocks, "\n")
    expected = (
        "[example]\n"
        f"{LINES_A[0]}\n"
        f"{LINES_A[1]}\n"
        "[\\example]\n"
        "\n"
        "[example]\n"
        f"{LINES_B[0]}\n"
        f"{LINES_B[1]}\n"
        "[\\example]\n"
    )
    assert text == expected
    assert text.splitlines()[0] == "[example]"
    assert "<!--" not in text
    assert "\U0001F916" not in text
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert text.count("\n\n") == 1
    assert "REPLACE" not in text
    assert text.count("[example]") == 2
    assert text.count("[\\example]") == 2


def test_render_family_starts_with_first_example_and_never_emits_replace():
    blocks = [{"theme": "a", "lines": LINES_A, "provenance": prov()}]
    lines = render_family(blocks, "\n").splitlines()
    assert lines[0] == "[example]"
    assert lines[1] == LINES_A[0]
    assert lines[2] == LINES_A[1]
    assert lines[3] == "[\\example]"
    assert lines[-1] == "[\\example]"
    assert "REPLACE" not in lines
    assert "<!--" not in "\n".join(lines)
    assert "\n".join(lines).endswith("[\\example]")


def test_render_family_two_blocks_blank_line_only_between_blocks():
    blocks = [
        {"theme": "a", "lines": LINES_A, "provenance": prov()},
        {"theme": "a", "lines": LINES_B, "provenance": prov()},
    ]
    lines = render_family(blocks, "\n").splitlines()
    assert lines[0] == "[example]"
    assert lines.count("") == 1
    index = lines.index("")
    assert lines[index - 1] == "[\\example]"
    assert lines[index + 1] == "[example]"


def test_render_family_uses_requested_newline():
    blocks = [{"theme": "a", "lines": LINES_A, "provenance": prov()}]
    text = render_family(blocks, "\r\n")
    assert text.endswith("\r\n") and not text.endswith("\r\n\r\n")
    assert text.replace("\r\n", "").count("\n") == 0
    assert "\r\n\r\n" not in text


def test_render_family_strips_lines():
    lines_input = [f"  {LINES_A[0]}  ", f"\t{LINES_A[1]}\t"]
    blocks = [{"theme": "a", "lines": lines_input, "provenance": prov()}]
    lines = render_family(blocks, "\n").splitlines()
    assert lines[1] == LINES_A[0]
    assert lines[2] == LINES_A[1]


# ---------------------------------------------------------------------------
# write_content: happy paths, provenance, newline, BOM
# ---------------------------------------------------------------------------


def test_write_content_happy_path_writes_family_and_manifest(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=2), total=2
    )
    payload = make_payload(
        make_block(lines=LINES_A),
        make_block(lines=LINES_B),
        provenance=prov(),
    )
    result = do_write(tmp_path, payload, rules)

    assert result.file_path == family
    assert result.manifest_path == manifest_path
    assert result.blocks_written == 2
    assert not hasattr(result, "replace_shipped")
    assert result.themes == {"traffic-control": 2}

    raw = family.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    expected = render_family(
        [
            {"theme": "traffic-control", "lines": LINES_A},
            {"theme": "traffic-control", "lines": LINES_B},
        ],
        os.linesep,
    )
    assert raw.decode("utf-8") == expected
    assert "<!--" not in expected

    manifest = load_manifest(manifest_path)
    assert manifest is not None
    assert manifest.version == 1
    assert [block.theme for block in manifest.blocks] == [
        "traffic-control",
        "traffic-control",
    ]
    assert [block.fingerprint for block in manifest.blocks] == [
        block_fingerprint(LINES_A),
        block_fingerprint(LINES_B),
    ]
    assert [block.provenance for block in manifest.blocks] == [
        prov(),
        prov(),
    ]


def test_write_content_resolves_per_block_provenance_override(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=2), total=2
    )
    payload = make_payload(
        make_block(lines=LINES_A),
        make_block(
            lines=LINES_B,
            provenance=prov(
                prompted_by="CMDR Block",
                model="block/model",
                thinking_level="low",
            ),
        ),
        provenance=prov(
            prompted_by="CMDR Top",
            model="top/model",
            thinking_level="high",
        ),
    )
    do_write(tmp_path, payload, rules)
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    assert [block.provenance for block in manifest.blocks] == [
        {
            "prompted_by": "CMDR Top",
            "model": "top/model",
            "thinking_level": "high",
        },
        {
            "prompted_by": "CMDR Block",
            "model": "block/model",
            "thinking_level": "low",
        },
    ]
    assert "<!--" not in family.read_text(encoding="utf-8")


def test_write_content_no_top_level_but_every_block_has_provenance(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=2), total=2
    )
    payload = make_payload(
        make_block(
            lines=LINES_A,
            provenance=prov(prompted_by="CMDR One", thinking_level="high"),
        ),
        make_block(
            lines=LINES_B,
            provenance=prov(prompted_by="CMDR Two", thinking_level="low"),
        ),
    )
    result = do_write(tmp_path, payload, rules)
    assert result.blocks_written == 2
    content = read_content(family, manifest_path)
    assert content.manifest_synced is True
    assert [
        block.provenance["prompted_by"] for block in content.blocks
    ] == ["CMDR One", "CMDR Two"]
    assert [
        block.provenance["thinking_level"] for block in content.blocks
    ] == ["high", "low"]


def test_write_content_provenance_round_trips_through_read_content(
    tmp_path,
):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    payload = make_payload(
        make_block(
            lines=LINES_A,
            provenance=prov(
                prompted_by="CMDR Example",
                model="provider/model",
                thinking_level="high",
            ),
        )
    )
    assert validate_payload(payload) == []
    do_write(tmp_path, payload, rules)

    content = read_content(family, manifest_path)
    assert content.present is True
    assert content.manifest_synced is True
    assert len(content.blocks) == 1
    assert content.blocks[0].provenance == {
        "prompted_by": "CMDR Example",
        "model": "provider/model",
        "thinking_level": "high",
    }
    text = family.read_text(encoding="utf-8")
    assert "<!--" not in text
    assert "\U0001F916" not in text


def test_write_content_hash_model_round_trips_through_read_content(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    payload = make_payload(
        make_block(
            lines=LINES_A,
            provenance=prov(
                prompted_by="CMDR Example",
                model="provider/model#high",
                thinking_level="high",
            ),
        )
    )
    assert validate_payload(payload) == []
    do_write(tmp_path, payload, rules)

    content = read_content(family, manifest_path)
    assert content.manifest_synced is True
    assert content.blocks[0].provenance == {
        "prompted_by": "CMDR Example",
        "model": "provider/model#high",
        "thinking_level": "high",
    }
    assert family.read_bytes().decode("utf-8") == render_family(
        [{"theme": "traffic-control", "lines": LINES_A}],
        os.linesep,
    )


def test_write_content_uses_default_prompted_by(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    payload = make_payload(
        make_block(
            lines=LINES_A,
            provenance={
                "model": "provider/model",
                "thinking_level": "high",
            },
        )
    )
    do_write(tmp_path, payload, rules, default_prompted_by="CMDR Config")
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    assert manifest.blocks[0].provenance == {
        "prompted_by": "CMDR Config",
        "model": "provider/model",
        "thinking_level": "high",
    }
    assert "<!--" not in family.read_text(encoding="utf-8")


def test_write_content_crlf_in_prompted_by_becomes_spaces(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    payload = make_payload(
        make_block(lines=LINES_A, provenance=prov(prompted_by="CMDR\r\nExample"))
    )
    do_write(tmp_path, payload, rules)
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    assert manifest.blocks[0].provenance["prompted_by"] == "CMDR  Example"
    assert "<!--" not in family.read_text(encoding="utf-8")


def test_write_content_normalizes_prompted_by_and_provenance_fields(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=2), total=2
    )
    payload = make_payload(
        make_block(
            lines=LINES_A,
            provenance={
                "prompted_by": "CMDR\r\nExample",
                "model": "mod\nel",
                "thinking_level": " high\r\n",
            },
        ),
        make_block(
            lines=LINES_B,
            provenance={
                "prompted_by": "   ",
                "model": "provider/model#high",
                "thinking_level": "low",
            },
        ),
    )
    do_write(
        tmp_path,
        payload,
        rules,
        default_prompted_by="CMDR Config",
    )

    manifest = load_manifest(manifest_path)
    assert manifest is not None
    assert [block.provenance for block in manifest.blocks] == [
        {
            "prompted_by": "CMDR  Example",
            "model": "mod el",
            "thinking_level": "high",
        },
        {
            "prompted_by": "unknown",
            "model": "provider/model#high",
            "thinking_level": "low",
        },
    ]
    assert "<!--" not in family.read_text(encoding="utf-8")


def test_write_content_strips_payload_lines(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    payload = make_payload(
        make_block(lines=[f"  {LINES_A[0]}  ", f"\t{LINES_A[1]}\t"]),
        provenance=prov(),
    )
    do_write(tmp_path, payload, rules)
    lines = family.read_text(encoding="utf-8").splitlines()
    assert LINES_A[0] in lines
    assert LINES_A[1] in lines
    assert all(not line.startswith("  ") for line in lines)
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    assert manifest.blocks[0].fingerprint == block_fingerprint(LINES_A)


def test_write_content_preserves_existing_crlf_newline(tmp_path):
    family, _ = paths(tmp_path)
    family.parent.mkdir(parents=True)
    family.write_bytes(b"old content\r\nfor detection\r\n")
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    do_write(
        tmp_path,
        make_payload(make_block(lines=LINES_A), provenance=prov()),
        rules,
    )
    raw = family.read_bytes()
    assert b"\r\n" in raw
    assert raw.replace(b"\r\n", b"").count(b"\n") == 0
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert raw.endswith(b"\r\n") and not raw.endswith(b"\r\n\r\n")


def test_write_content_preserves_existing_lf_newline(tmp_path):
    family, _ = paths(tmp_path)
    family.parent.mkdir(parents=True)
    family.write_bytes(b"old content\nfor detection\n")
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    do_write(
        tmp_path,
        make_payload(make_block(lines=LINES_A), provenance=prov()),
        rules,
    )
    raw = family.read_bytes()
    assert b"\r\n" not in raw
    text = raw.decode("utf-8")
    assert text.endswith("\n") and not text.endswith("\n\n")


def test_write_content_strips_existing_bom_and_keeps_crlf(tmp_path):
    family, _ = paths(tmp_path)
    family.parent.mkdir(parents=True)
    family.write_bytes(b"\xef\xbb\xbfold\r\ncontent\r\n")
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    do_write(
        tmp_path,
        make_payload(make_block(lines=LINES_A), provenance=prov()),
        rules,
    )
    raw = family.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert raw.replace(b"\r\n", b"").count(b"\n") == 0


def test_write_content_new_file_uses_os_linesep(tmp_path):
    family, _ = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    do_write(
        tmp_path,
        make_payload(make_block(lines=LINES_A), provenance=prov()),
        rules,
    )
    raw = family.read_bytes()
    assert os.linesep.encode("ascii") in raw
    if os.linesep == "\r\n":
        assert raw.replace(b"\r\n", b"").count(b"\n") == 0
    else:
        assert b"\r\n" not in raw


def test_write_content_starts_with_example_and_reports_no_replace(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    result = do_write(
        tmp_path,
        make_payload(make_block(lines=LINES_A), provenance=prov()),
        rules,
    )
    assert not hasattr(result, "replace_shipped")
    lines = family.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "[example]"
    assert "REPLACE" not in lines
    assert "<!--" not in "\n".join(lines)
    content = read_content(family, manifest_path)
    assert not hasattr(content, "replace_shipped")
    assert content.manifest_synced is True


def test_write_content_theme_counts_follow_payload_order(tmp_path):
    rules = make_rules(
        Theme("alpha", "Alpha theme.", count=1),
        Theme("beta", "Beta theme.", count=2),
        total=3,
    )
    payload = make_payload(
        make_block(theme="beta", lines=LINES_A),
        make_block(theme="alpha", lines=LINES_B),
        make_block(theme="beta", lines=LINES_C),
        provenance=prov(),
    )
    result = do_write(tmp_path, payload, rules)
    assert result.themes == {"beta": 2, "alpha": 1}
    assert result.blocks_written == 3


# ---------------------------------------------------------------------------
# write_content: refusals (PayloadError, nothing written)
# ---------------------------------------------------------------------------


def test_write_content_refuses_unconfigured_rules(tmp_path):
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=LINES_A), provenance=prov()),
        Rules(),
    )
    messages = [error for error, _ in errors]
    assert any("total_conversations" in message for message in messages)
    assert any("no themes" in message for message in messages)


def test_write_content_refuses_empty_themes(tmp_path):
    rules = Rules(
        total_conversations=1, min_turns=2, max_turns=4, themes=[]
    )
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=LINES_A), provenance=prov()),
        rules,
    )
    assert any("no themes" in error for error, _ in errors)


def test_write_content_refuses_invalid_rules_plan(tmp_path):
    rules = Rules(
        total_conversations=5,
        min_turns=2,
        max_turns=4,
        themes=[Theme("a", "Theme a.", count=1)],
    )
    errors = refuse(
        tmp_path,
        make_payload(make_block(theme="a", lines=LINES_A), provenance=prov()),
        rules,
    )
    assert any("unallocated" in error for error, _ in errors)


def test_write_content_refuses_theme_count_under_target(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=2), total=2
    )
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=LINES_A), provenance=prov()),
        rules,
    )
    assert any(
        'theme "traffic-control" has 1 conversation(s), target is 2'
        in error
        for error, _ in errors
    )


def test_write_content_refuses_theme_count_over_target(tmp_path):
    rules = make_rules(
        Theme("alpha", "Alpha theme.", count=1),
        Theme("beta", "Beta theme.", count=1),
        total=2,
    )
    payload = make_payload(
        make_block(theme="alpha", lines=LINES_A),
        make_block(theme="alpha", lines=LINES_B),
        provenance=prov(),
    )
    errors = refuse(tmp_path, payload, rules)
    messages = [error for error, _ in errors]
    assert any(
        'theme "alpha" has 2 conversation(s), target is 1' in message
        for message in messages
    )
    assert any(
        'theme "beta" has 0 conversation(s), target is 1' in message
        for message in messages
    )


def test_write_content_refuses_total_mismatch_under(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=2), total=2
    )
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=LINES_A), provenance=prov()),
        rules,
    )
    assert any(
        "file has 1 conversation(s), rules.total_conversations is 2"
        in error
        for error, _ in errors
    )


def test_write_content_refuses_total_mismatch_over(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    payload = make_payload(
        make_block(lines=LINES_A),
        make_block(lines=LINES_B),
        provenance=prov(),
    )
    errors = refuse(tmp_path, payload, rules)
    assert any(
        "file has 2 conversation(s), rules.total_conversations is 1"
        in error
        for error, _ in errors
    )


def test_write_content_refuses_turns_below_min(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1),
        total=1,
        min_turns=2,
        max_turns=4,
    )
    errors = refuse(
        tmp_path,
        make_payload(
            make_block(lines=[LINES_A[0]]), provenance=prov()
        ),
        rules,
    )
    assert any("below min_turns 2" in error for error, _ in errors)


def test_write_content_refuses_turns_above_max(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1),
        total=1,
        min_turns=2,
        max_turns=2,
    )
    lines = [
        "[<ship1>] Requesting docking clearance, <cmdrname>.",
        "[<stationname>] Cleared for pad three, <stationname>.",
        "[<ship1>] Thank you, station control.",
    ]
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=lines), provenance=prov()),
        rules,
    )
    assert any("above max_turns 2" in error for error, _ in errors)


def test_write_content_refuses_unknown_theme(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    payload = make_payload(
        make_block(theme="mystery", lines=LINES_A), provenance=prov()
    )
    errors = refuse(tmp_path, payload, rules)
    assert any(
        'manifest theme "mystery" is not in the rules themes' in error
        for error, _ in errors
    )


def test_write_content_refuses_banned_word(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1),
        total=1,
        banned_words=["queue"],
    )
    lines = [
        "[<ship1>] Joining the queue, <cmdrname>.",
        "[<stationname>] Hold position and wait.",
    ]
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=lines), provenance=prov()),
        rules,
    )
    assert any('banned word "queue"' in error for error, _ in errors)


def test_write_content_refuses_canon_meta_term(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    lines = [
        "[<ship1>] This game has strange traffic today.",
        "[<stationname>] Hold position and wait.",
    ]
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=lines), provenance=prov()),
        rules,
    )
    assert any('canon meta-term "game"' in error for error, _ in errors)


def test_write_content_refuses_unknown_token(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    lines = [
        "[<ship1>] Contact <nosuchtoken> for clearance.",
        "[<stationname>] Hold position and wait.",
    ]
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=lines), provenance=prov()),
        rules,
        master_tokens={"callsign"},
        master_present=True,
    )
    assert any(
        "unknown token <nosuchtoken>" in error for error, _ in errors
    )


def test_write_content_refuses_duplicate_blocks(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=2), total=2
    )
    payload = make_payload(
        make_block(lines=LINES_A),
        make_block(lines=LINES_A),
        provenance=prov(),
    )
    errors = refuse(tmp_path, payload, rules)
    assert any("duplicates conversation 1" in error for error, _ in errors)


def test_write_content_refuses_malformed_line(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    lines = [
        "[<ship1>] Requesting docking clearance, <cmdrname>.",
        "not a conversation line",
    ]
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=lines), provenance=prov()),
        rules,
    )
    assert any(
        "malformed conversation line" in error for error, _ in errors
    )


@pytest.mark.parametrize(
    "bad_line",
    [
        "[<ship1>] Requesting docking clearance.\n[<stationname>] Cleared.",
        "[<ship1>] Requesting docking clearance.\r[<stationname>] Cleared.",
    ],
)
def test_write_content_refuses_embedded_newline_and_writes_nothing(
    tmp_path, bad_line
):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    lines = [bad_line, LINES_A[1]]
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=lines), provenance=prov()),
        rules,
    )
    assert any(
        "must not contain CR or LF" in error for error, _ in errors
    )
    assert any("split" in fix.lower() for _, fix in errors)


def test_write_content_refuses_non_ascii_dialogue(tmp_path):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    lines = [
        "[<ship1>] Caf\u00e9 traffic today.",
        "[<stationname>] Hold position and wait.",
    ]
    errors = refuse(
        tmp_path,
        make_payload(make_block(lines=lines), provenance=prov()),
        rules,
    )
    assert any("non-ASCII" in error for error, _ in errors)


def test_write_content_refuses_missing_provenance_fields_and_writes_nothing(
    tmp_path,
):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    errors = refuse(
        tmp_path,
        make_payload(
            make_block(lines=LINES_A),
            provenance={"model": "m"},
        ),
        rules,
    )
    messages = " ".join(error for error, _ in errors)
    assert "thinking_level" in messages
    assert "missing" in messages


def test_write_content_refuses_invalid_provenance_schema_and_writes_nothing(
    tmp_path,
):
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    errors = refuse(
        tmp_path,
        make_payload(
            make_block(lines=LINES_A, provenance="CMDR Example"),
        ),
        rules,
    )
    messages = " ".join(error for error, _ in errors)
    assert '"blocks[0].provenance" must be a JSON object' in messages
    assert "no effective provenance" in messages


# ---------------------------------------------------------------------------
# write_content: top-up composition and idempotence
# ---------------------------------------------------------------------------


def test_write_content_top_up_preserves_existing_blocks_and_provenance(
    tmp_path,
):
    family, manifest_path = paths(tmp_path)
    rules_v1 = make_rules(
        Theme("alpha", "Alpha theme.", count=2),
        total=2,
        min_turns=2,
        max_turns=4,
    )
    first_payload = make_payload(
        make_block(
            theme="alpha",
            lines=LINES_A,
            provenance=prov(
                prompted_by="CMDR First",
                model="model/one",
                thinking_level="high",
            ),
        ),
        make_block(
            theme="alpha",
            lines=LINES_B,
            provenance=prov(
                prompted_by="CMDR First",
                model="model/one",
                thinking_level="high",
            ),
        ),
    )
    write_content(
        first_payload,
        family_path=family,
        manifest_path=manifest_path,
        rules=rules_v1,
        master_tokens=set(),
        master_present=True,
        default_prompted_by=None,
    )

    read1 = read_content(family, manifest_path)
    assert read1.present is True
    assert read1.manifest_synced is True
    assert [block.theme for block in read1.blocks] == ["alpha", "alpha"]
    first_two = [
        {
            "theme": block.theme,
            "lines": block.lines,
            "provenance": block.provenance,
        }
        for block in read1.blocks
    ]

    rules_v2 = make_rules(
        Theme("alpha", "Alpha theme.", count=2),
        Theme("beta", "Beta theme.", count=1),
        total=3,
        min_turns=2,
        max_turns=4,
    )
    new_block = make_block(
        theme="beta",
        lines=LINES_C,
        provenance=prov(
            prompted_by="CMDR Second",
            model="model/two",
            thinking_level="low",
        ),
    )
    second_payload = {"blocks": first_two + [new_block]}
    result = write_content(
        second_payload,
        family_path=family,
        manifest_path=manifest_path,
        rules=rules_v2,
        master_tokens=set(),
        master_present=True,
        default_prompted_by=None,
    )
    assert result.blocks_written == 3
    assert result.themes == {"alpha": 2, "beta": 1}

    assert "<!--" not in family.read_text(encoding="utf-8")

    manifest = load_manifest(manifest_path)
    assert manifest is not None
    assert [block.theme for block in manifest.blocks] == [
        "alpha",
        "alpha",
        "beta",
    ]
    assert [block.provenance for block in manifest.blocks] == [
        {
            "prompted_by": "CMDR First",
            "model": "model/one",
            "thinking_level": "high",
        },
        {
            "prompted_by": "CMDR First",
            "model": "model/one",
            "thinking_level": "high",
        },
        {
            "prompted_by": "CMDR Second",
            "model": "model/two",
            "thinking_level": "low",
        },
    ]
    read2 = read_content(family, manifest_path)
    assert read2.manifest_synced is True
    assert read2.themes == {"alpha": 2, "beta": 1}
    assert [block.provenance for block in read2.blocks] == [
        block.provenance for block in manifest.blocks
    ]


def test_write_content_is_idempotent(tmp_path):
    family, manifest_path = paths(tmp_path)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=2), total=2
    )
    payload = make_payload(
        make_block(
            lines=LINES_A,
            provenance=prov(prompted_by="CMDR One", thinking_level="high"),
        ),
        make_block(
            lines=LINES_B,
            provenance=prov(prompted_by="CMDR Two", thinking_level="low"),
        ),
    )
    do_write(tmp_path, payload, rules)
    family_first = family.read_bytes()
    manifest_first = manifest_path.read_bytes()
    do_write(tmp_path, payload, rules)
    assert family.read_bytes() == family_first
    assert manifest_path.read_bytes() == manifest_first


# ---------------------------------------------------------------------------
# generated README refresh and template asset
# ---------------------------------------------------------------------------


def test_refresh_generated_readme_copies_asset_bytes(tmp_path):
    readme = tmp_path / "missing" / "parents" / "README.md"
    refresh_generated_readme(readme)
    assert readme.is_file()
    assert readme.read_bytes() == README_ASSET.read_bytes()
    refresh_generated_readme(readme)
    assert readme.read_bytes() == README_ASSET.read_bytes()


def test_generated_readme_asset_documents_all_three_skills():
    text = README_ASSET.read_text(encoding="utf-8")
    assert "# generated/ \u2014 deployed artifacts" in text
    for needle in (
        "context/",
        "generated/",
        "context/systems/",
        "context/npc-phrases/",
        "context/space-chatter/",
        "NPC-Phrases.txt",
        "System-Colonization.txt",
        "Station-Chatter.txt",
        "EDCoPilot.SpeechExtensions.Custom.txt",
        "EDCoPilot.SpaceChatter.Custom.txt",
        "edcph.py push",
        'edcg.py push --system "<name>"',
        "edcsc.py push",
        "@RandomShipName",
        "Close EDCoPilot before",
        "restart it after",
        "byte-identically",
        "Do not hand-edit",
    ):
        assert needle in text, f"missing {needle!r} in the shared template"


def test_generated_readme_asset_is_neutral():
    text = README_ASSET.read_text(encoding="utf-8")
    cmdr_name_re = re.compile(r"\bCMDR\s+([A-Za-z][A-Za-z0-9_]*)")
    names = [
        match.group(0)
        for match in cmdr_name_re.finditer(text)
        if match.group(1) not in {"Example", "Your"}
    ]
    assert names == [], f"commander name leaked into generated README: {names}"
    assert re.search(r"\bI\b|\bmy\b|\bI'm\b", text) is None


# ---------------------------------------------------------------------------
# CLI write
# ---------------------------------------------------------------------------


def cli_env(tmp_path, monkeypatch):
    """Pin both roots under ``tmp_path`` so no real EDCoPilot folder is read."""
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))


def write_rules_file(tmp_path, rules):
    path = (
        tmp_path
        / "context"
        / "space-chatter"
        / "edcopilot-space-chatter.rules.json"
    )
    save_rules(path, rules)
    return path


def payload_file(tmp_path, payload, name="payload.json"):
    path = tmp_path / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_cli_write_happy_path_creates_family_manifest_and_readme(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=2), total=2
    )
    write_rules_file(tmp_path, rules)
    payload = make_payload(
        make_block(lines=LINES_A),
        make_block(lines=LINES_B),
        provenance=prov(prompted_by="CMDR CLI"),
    )
    source = payload_file(tmp_path, payload)

    assert cli.main(["write", "--payload", str(source)]) == 0
    captured = capsys.readouterr()
    family, manifest_path = paths(tmp_path)
    assert captured.out == (
        f"edcsc: wrote 2 conversation(s) across 1 theme(s); "
        f"file: {family}; manifest: {manifest_path}\n"
    )
    assert captured.err == ""
    assert family.is_file()
    assert manifest_path.is_file()
    readme = tmp_path / "generated" / "README.md"
    assert readme.read_bytes() == README_ASSET.read_bytes()
    assert "<!--" not in family.read_text(encoding="utf-8")
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    assert manifest.blocks[0].provenance["prompted_by"] == "CMDR CLI"


def test_cli_write_refusal_leaves_existing_outputs_untouched(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    rules = make_rules(
        Theme("traffic-control", "Routine traffic.", count=1), total=1
    )
    write_rules_file(tmp_path, rules)
    payload = make_payload(
        make_block(lines=LINES_A), provenance=prov(prompted_by="CMDR CLI")
    )
    source = payload_file(tmp_path, payload)
    assert cli.main(["write", "--payload", str(source)]) == 0
    capsys.readouterr()

    family, manifest_path = paths(tmp_path)
    readme = tmp_path / "generated" / "README.md"
    snapshots = {
        family: family.read_bytes(),
        manifest_path: manifest_path.read_bytes(),
        readme: readme.read_bytes(),
    }
    tree_before = sorted(
        path.relative_to(tmp_path) for path in tmp_path.rglob("*")
    )

    # A payload failing content validation is refused against the existing
    # family file, manifest and README.
    bad_lines = [
        "[<ship1>] Requesting docking clearance, <cmdrname>.",
        "not a conversation line",
    ]
    bad = payload_file(
        tmp_path,
        make_payload(
            make_block(lines=bad_lines),
            provenance=prov(prompted_by="CMDR CLI"),
        ),
        name="bad-payload.json",
    )
    assert cli.main(["write", "--payload", str(bad)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err

    for path, before in snapshots.items():
        assert path.read_bytes() == before, f"{path.name} changed on refusal"
    tree_after = sorted(
        path.relative_to(tmp_path) for path in tmp_path.rglob("*")
    )
    assert set(tree_after) == set(tree_before) | {Path("bad-payload.json")}


def test_cli_write_invalid_payload_exit_1_nothing_written(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    write_rules_file(
        tmp_path,
        make_rules(
            Theme("traffic-control", "Routine traffic.", count=1), total=1
        ),
    )
    source = payload_file(
        tmp_path, {"blocks": [{"theme": "traffic-control"}]}
    )
    assert cli.main(["write", "--payload", str(source)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err
    family, manifest_path = paths(tmp_path)
    assert not family.exists()
    assert not manifest_path.exists()
    assert not (tmp_path / "generated" / "README.md").exists()


def test_cli_write_content_refusal_prints_error_and_fix(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    write_rules_file(
        tmp_path,
        make_rules(
            Theme("traffic-control", "Routine traffic.", count=2), total=2
        ),
    )
    source = payload_file(
        tmp_path, make_payload(make_block(lines=LINES_A), provenance=prov())
    )
    assert cli.main(["write", "--payload", str(source)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err
    assert "target is 2" in captured.err
    family, manifest_path = paths(tmp_path)
    assert not family.exists()
    assert not manifest_path.exists()


def test_cli_write_embedded_newline_payload_line_exit_1_nothing_written(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    write_rules_file(
        tmp_path,
        make_rules(
            Theme("traffic-control", "Routine traffic.", count=1), total=1
        ),
    )
    bad_lines = [
        "[<ship1>] Requesting docking clearance.\n[<stationname>] Cleared.",
        LINES_A[1],
    ]
    source = payload_file(
        tmp_path, make_payload(make_block(lines=bad_lines), provenance=prov())
    )
    assert cli.main(["write", "--payload", str(source)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err
    assert "must not contain CR or LF" in captured.err
    family, manifest_path = paths(tmp_path)
    assert not family.exists()
    assert not manifest_path.exists()
    assert not (tmp_path / "generated" / "README.md").exists()


def test_cli_write_corrupt_rules_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    rules_path = (
        tmp_path
        / "context"
        / "space-chatter"
        / "edcopilot-space-chatter.rules.json"
    )
    rules_path.parent.mkdir(parents=True)
    rules_path.write_text("{not json", encoding="utf-8")
    source = payload_file(
        tmp_path, make_payload(make_block(lines=LINES_A), provenance=prov())
    )
    assert cli.main(["write", "--payload", str(source)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    family, _ = paths(tmp_path)
    assert not family.exists()


def test_cli_write_bad_json_payload_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    write_rules_file(
        tmp_path,
        make_rules(
            Theme("traffic-control", "Routine traffic.", count=1), total=1
        ),
    )
    source = tmp_path / "payload.json"
    source.write_text("{not json", encoding="utf-8")
    assert cli.main(["write", "--payload", str(source)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err
    assert not paths(tmp_path)[0].exists()


def test_cli_write_unreadable_payload_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    write_rules_file(
        tmp_path,
        make_rules(
            Theme("traffic-control", "Routine traffic.", count=1), total=1
        ),
    )
    assert (
        cli.main(["write", "--payload", str(tmp_path / "missing.json")]) == 1
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err


def test_cli_write_reads_payload_from_stdin(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    write_rules_file(
        tmp_path,
        make_rules(
            Theme("traffic-control", "Routine traffic.", count=1), total=1
        ),
    )
    payload = make_payload(
        make_block(lines=LINES_A), provenance=prov(prompted_by="CMDR Stdin")
    )
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert cli.main(["write", "--payload", "-"]) == 0
    captured = capsys.readouterr()
    family, manifest_path = paths(tmp_path)
    assert family.is_file()
    assert manifest_path.is_file()
    assert f"file: {family}" in captured.out
    assert captured.err == ""


def test_cli_write_reads_bom_prefixed_payload(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    write_rules_file(
        tmp_path,
        make_rules(
            Theme("traffic-control", "Routine traffic.", count=1), total=1
        ),
    )
    payload = make_payload(make_block(lines=LINES_A), provenance=prov())
    source = tmp_path / "payload.json"
    source.write_bytes(b"\xef\xbb\xbf" + json.dumps(payload).encode("utf-8"))
    assert cli.main(["write", "--payload", str(source)]) == 0
    assert paths(tmp_path)[0].is_file()


def test_cli_write_uses_commander_name_as_prompted_by_fallback(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    write_rules_file(
        tmp_path,
        make_rules(
            Theme("traffic-control", "Routine traffic.", count=1), total=1
        ),
    )
    (tmp_path / "edcopilot-customization-generator.toml").write_text(
        '[commander]\nname = "CMDR Config"\n', encoding="utf-8"
    )
    payload = make_payload(
        make_block(
            lines=LINES_A,
            provenance={
                "model": "provider/model",
                "thinking_level": "high",
            },
        )
    )
    source = payload_file(tmp_path, payload)
    assert cli.main(["write", "--payload", str(source)]) == 0
    family, manifest_path = paths(tmp_path)
    assert "<!--" not in family.read_text(encoding="utf-8")
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    assert manifest.blocks[0].provenance == {
        "prompted_by": "CMDR Config",
        "model": "provider/model",
        "thinking_level": "high",
    }


def test_cmd_write_helper_parses_argv(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    write_rules_file(
        tmp_path,
        make_rules(
            Theme("traffic-control", "Routine traffic.", count=1), total=1
        ),
    )
    source = payload_file(
        tmp_path, make_payload(make_block(lines=LINES_A), provenance=prov())
    )
    assert cli.cmd_write(["write", "--payload", str(source)]) == 0
    assert paths(tmp_path)[0].is_file()


def test_cli_write_requires_payload_flag(
    tmp_path, clean_env, monkeypatch, capsys
):
    cli_env(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["write"])
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "payload" in captured.err
