"""Hermetic tests for the fleet-carrier-events content reader.

:func:`edcfc.write.writer.read_events_content` reads the generated
fleet-carrier-events family file back: a missing file is ``present=False``, a
written family round-trips into blocks with tag, phrase lines (``REPLACE``
excluded) and attribution provenance plus per-tag phrase counts, and any
parser finding (missing/invalid attribution, unknown tag, outside-block line)
raises :class:`EventsContentError` carrying the findings.
"""

from __future__ import annotations

import pytest
from edcfc.common.attribution import render_attribution
from edcfc.state.rules import TargetOverride, default_rules
from edcfc.write.writer import (
    EventsContentError,
    read_events_content,
    write_events_content,
)

VERSION = "4.0.0"
WELCOME = "FleetCarrierOwnerWelcome"
RETURN = "FleetCarrierOwnerReturn"


def prov(
    prompted_by="CMDR Example",
    model="opencode/deepseek-v4.1-flash",
    thinking_level="high",
):
    return {
        "prompted_by": prompted_by,
        "model": model,
        "thinking_level": thinking_level,
    }


def family_path(tmp_path):
    return (
        tmp_path
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "Fleet-Carrier-Events.txt"
    )


def two_tag_rules(*, replace_shipped=False):
    rules = default_rules()
    rules.target_total = 0
    rules.target_overrides = [
        TargetOverride(pattern=WELCOME, count=1),
        TargetOverride(pattern=RETURN, count=1),
    ]
    rules.replace_shipped = replace_shipped
    return rules


def write_two_tag_family(tmp_path, *, replace_shipped=True):
    rules = two_tag_rules(replace_shipped=replace_shipped)
    blocks = [
        {
            "tag": WELCOME,
            "lines": ["[<fccaptain>] Welcome to <stationname>."],
            "provenance": prov(
                prompted_by="CMDR One", model="one/model", thinking_level="high"
            ),
        },
        {
            "tag": RETURN,
            "lines": ["[<fccaptain>] Back aboard <stationname>."],
            "provenance": prov(
                prompted_by="CMDR Two", model="two/model", thinking_level="low"
            ),
        },
    ]
    return write_events_content(
        {"blocks": blocks},
        family_path=family_path(tmp_path),
        rules=rules,
        master_tokens={},
        master_voices={},
        master_present=True,
        default_prompted_by=None,
        version=VERSION,
    )


def test_read_missing_file_is_present_false(tmp_path):
    family = family_path(tmp_path)
    result = read_events_content(family)
    assert result.present is False
    assert result.family_path == family
    assert result.blocks == []
    assert result.tags == {}


def test_read_round_trip_returns_blocks_and_provenance(tmp_path):
    write_two_tag_family(tmp_path, replace_shipped=True)
    family = family_path(tmp_path)

    # The written family really carries a REPLACE first content line.
    assert "REPLACE" in family.read_text(encoding="utf-8").splitlines()

    result = read_events_content(family)
    assert result.present is True
    assert result.family_path == family
    assert [block.tag for block in result.blocks] == [WELCOME, RETURN]
    assert result.blocks[0].lines == [
        "[<fccaptain>] Welcome to <stationname>."
    ]
    assert result.blocks[1].lines == [
        "[<fccaptain>] Back aboard <stationname>."
    ]
    for block in result.blocks:
        assert "REPLACE" not in block.lines
    assert result.blocks[0].provenance == {
        "prompted_by": "CMDR One",
        "model": "one/model",
        "thinking_level": "high",
    }
    assert result.blocks[1].provenance == {
        "prompted_by": "CMDR Two",
        "model": "two/model",
        "thinking_level": "low",
    }
    assert result.tags == {WELCOME: 1, RETURN: 1}


def test_read_attribution_findings_raise_content_error(tmp_path):
    family = family_path(tmp_path)
    family.parent.mkdir(parents=True, exist_ok=True)

    plain_tag = (
        f"@{WELCOME}\n"
        "[<fccaptain>] Welcome to <stationname>.\n"
    )

    # No attribution comments at all -> attribution_missing.
    family.write_text(plain_tag, encoding="utf-8")
    with pytest.raises(EventsContentError) as excinfo:
        read_events_content(family)
    codes = [finding.code for finding in excinfo.value.findings]
    assert "attribution_missing" in codes

    # Valid pair that names a different skill -> attribution_invalid.
    prompted, _authored = render_attribution(
        "CMDR Example", "m", "high", VERSION
    )
    other_authored = (
        "<!-- Authored-By: 🤖 OpenCode (m#high) using other-skill@3.1.0"
    )
    family.write_text(
        prompted + "\n" + other_authored + "\n" + plain_tag,
        encoding="utf-8",
    )
    with pytest.raises(EventsContentError) as excinfo:
        read_events_content(family)
    codes = [finding.code for finding in excinfo.value.findings]
    assert "attribution_invalid" in codes


def test_read_parse_error_raises_content_error(tmp_path):
    family = family_path(tmp_path)
    family.parent.mkdir(parents=True, exist_ok=True)
    prompted, authored = render_attribution(
        "CMDR Example", "m", "high", VERSION
    )

    # Unknown tag -> tag_unknown.
    family.write_text(
        "\n".join(
            [prompted, authored, "@NotAnOwnedTag", "Some line."]
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(EventsContentError) as excinfo:
        read_events_content(family)
    findings = excinfo.value.findings
    assert findings, "parse errors must carry findings"
    assert any(finding.code == "tag_unknown" for finding in findings)

    # Content line outside any tag block -> outside_block.
    family.write_text("Orphan line.\n", encoding="utf-8")
    with pytest.raises(EventsContentError) as excinfo:
        read_events_content(family)
    findings = excinfo.value.findings
    assert any(finding.code == "outside_block" for finding in findings)
