"""Hermetic tests for the copilot-events content reader.

:func:`edcpe.write.writer.read_content` reads the generated copilot-events
family file back: a missing file is ``present=False``, a written family
round-trips into blocks with tag, phrase lines (``REPLACE`` excluded) and
attribution provenance plus per-tag phrase counts, CRLF and a BOM are
tolerated, and any parser finding (missing/invalid attribution, unknown tag,
outside-block line) raises :class:`ContentError` carrying the findings.
"""

from __future__ import annotations

import pytest
from edcpe.common.attribution import render_attribution
from edcpe.state.rules import TargetOverride, Theme, default_rules
from edcpe.write.writer import (
    ContentError,
    read_content,
    write_content,
)

VERSION = "3.2.0"
ADDRESS = "DefaultCommanderAddress"
CONFIRMED = "ConfirmedCommander"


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
        / "Copilot-Events-demo.txt"
    )


def two_tag_rules(*, replace_shipped=False):
    rules = default_rules()
    rules.personality = ["Friendly and concise."]
    rules.themes = [
        Theme(name="Standard", description="General chatter", count=1)
    ]
    rules.target_total = 0
    rules.target_overrides = [
        TargetOverride(pattern=ADDRESS, count=1),
        TargetOverride(pattern=CONFIRMED, count=1),
    ]
    rules.replace_shipped = replace_shipped
    return rules


def write_two_tag_family(tmp_path, *, replace_shipped=True):
    rules = two_tag_rules(replace_shipped=replace_shipped)
    blocks = [
        {
            "tag": ADDRESS,
            "lines": ["Welcome aboard, <cmdrname>."],
            "provenance": prov(
                prompted_by="CMDR One", model="one/model", thinking_level="high"
            ),
        },
        {
            "tag": CONFIRMED,
            "lines": ["All stations ready, <cmdrname>."],
            "provenance": prov(
                prompted_by="CMDR Two", model="two/model", thinking_level="low"
            ),
        },
    ]
    return write_content(
        {"blocks": blocks},
        family_path=family_path(tmp_path),
        rules=rules,
        master_tokens={},
        master_present=True,
        default_prompted_by=None,
        version=VERSION,
    )


def test_read_missing_file_is_present_false(tmp_path):
    family = family_path(tmp_path)
    result = read_content(family)
    assert result.present is False
    assert result.family_path == family
    assert result.blocks == []
    assert result.tags == {}


def test_read_round_trip_returns_blocks_and_provenance(tmp_path):
    write_two_tag_family(tmp_path, replace_shipped=True)
    family = family_path(tmp_path)

    # The written family really carries a REPLACE first content line.
    assert "REPLACE" in family.read_text(encoding="utf-8").splitlines()

    result = read_content(family)
    assert result.present is True
    assert result.family_path == family
    assert [block.tag for block in result.blocks] == [ADDRESS, CONFIRMED]
    assert result.blocks[0].lines == ["Welcome aboard, <cmdrname>."]
    assert result.blocks[1].lines == ["All stations ready, <cmdrname>."]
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
    assert result.tags == {ADDRESS: 1, CONFIRMED: 1}


def test_read_tolerates_crlf_and_bom(tmp_path):
    family = family_path(tmp_path)
    family.parent.mkdir(parents=True, exist_ok=True)
    prompted, authored = render_attribution(
        "CMDR Example", "m", "high", VERSION
    )
    text = "\r\n".join(
        [
            prompted,
            authored,
            f"@{ADDRESS}",
            "Welcome aboard, <cmdrname>.",
        ]
    ) + "\r\n"
    family.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))

    result = read_content(family)
    assert result.present is True
    assert [block.tag for block in result.blocks] == [ADDRESS]
    assert result.blocks[0].lines == ["Welcome aboard, <cmdrname>."]
    assert result.blocks[0].provenance == {
        "prompted_by": "CMDR Example",
        "model": "m",
        "thinking_level": "high",
    }
    assert result.tags == {ADDRESS: 1}


def test_read_attribution_findings_raise_content_error(tmp_path):
    family = family_path(tmp_path)
    family.parent.mkdir(parents=True, exist_ok=True)

    plain_tag = (
        f"@{ADDRESS}\n"
        "Welcome aboard, <cmdrname>.\n"
    )

    # No attribution comments at all -> attribution_missing.
    family.write_text(plain_tag, encoding="utf-8")
    with pytest.raises(ContentError) as excinfo:
        read_content(family)
    codes = [finding.code for finding in excinfo.value.findings]
    assert "attribution_missing" in codes
    assert excinfo.value.findings[0].message

    # Valid pair that names a different skill -> attribution_invalid.
    prompted, _authored = render_attribution(
        "CMDR Example", "m", "high", VERSION
    )
    other_authored = (
        "<!-- Authored-By: 🤖 OpenCode (m#high) using other-skill@3.2.0"
    )
    family.write_text(
        prompted + "\n" + other_authored + "\n" + plain_tag,
        encoding="utf-8",
    )
    with pytest.raises(ContentError) as excinfo:
        read_content(family)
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
    with pytest.raises(ContentError) as excinfo:
        read_content(family)
    findings = excinfo.value.findings
    assert findings, "parse errors must carry findings"
    assert any(finding.code == "tag_unknown" for finding in findings)

    # Content line outside any tag block -> outside_block.
    family.write_text("Orphan line.\n", encoding="utf-8")
    with pytest.raises(ContentError) as excinfo:
        read_content(family)
    findings = excinfo.value.findings
    assert any(finding.code == "outside_block" for finding in findings)
