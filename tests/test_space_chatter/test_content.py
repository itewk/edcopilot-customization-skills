"""Hermetic tests for the space-chatter content reader and ``content`` CLI.

:func:`edcsc.write.writer.read_content` turns the generated family file plus
its manifest into structured content for maintenance (top-up composition)
and is exposed as JSON by ``edcsc content``. Missing families are an empty
result, parse errors raise :class:`ContentError`, and manifest desync is
reported as ``manifest_synced`` false with no theme assignments.
"""

from __future__ import annotations

import json

import pytest
from edcsc import cli
from edcsc.state.manifest import (
    Manifest,
    ManifestBlock,
    load_manifest,
    save_manifest,
)
from edcsc.state.rules import Rules, Theme
from edcsc.validate.checks import Finding
from edcsc.write.writer import (
    ContentError,
    read_content,
    write_content,
)

LINES_A = [
    "[<ship1>] Requesting docking clearance, <cmdrname>.",
    "[<stationname>] Cleared for pad three, <stationname>.",
]
LINES_B = [
    "[<ship2>] Inbound from <starsystem> with a full hold.",
    "[<stationname>] Proceed to pad one and hold for guidance.",
]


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


def make_rules(*themes, total=None, min_turns=2, max_turns=4, **overrides):
    if not themes:
        themes = (Theme("alpha", "Alpha theme.", count=1),)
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


def seed_content(tmp_path, *, blocks=None):
    """Write a valid two-block family and manifest under ``tmp_path``."""
    family, manifest_path = paths(tmp_path)
    if blocks is None:
        blocks = [
            {
                "theme": "alpha",
                "lines": LINES_A,
                "provenance": prov(
                    prompted_by="CMDR Example", thinking_level="high"
                ),
            },
            {
                "theme": "alpha",
                "lines": LINES_B,
                "provenance": prov(
                    prompted_by="CMDR Other",
                    model="other/model",
                    thinking_level="low",
                ),
            },
        ]
    rules = make_rules(
        Theme("alpha", "Alpha theme.", count=len(blocks)),
        total=len(blocks),
    )
    write_content(
        {"blocks": blocks},
        family_path=family,
        manifest_path=manifest_path,
        rules=rules,
        master_tokens=set(),
        master_present=True,
        default_prompted_by=None,
    )
    return family, manifest_path


def use_content_root(tmp_path, monkeypatch):
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))


# ---------------------------------------------------------------------------
# Missing family
# ---------------------------------------------------------------------------


def test_read_content_missing_family(tmp_path):
    family, manifest_path = paths(tmp_path)
    result = read_content(family, manifest_path)
    assert result.present is False
    assert result.family_path == family
    assert not hasattr(result, "replace_shipped")
    assert result.blocks == []
    assert result.themes == {}
    assert result.manifest_synced is False


def test_content_cli_missing_family_exits_0_json(
    tmp_path, clean_env, monkeypatch, capsys
):
    use_content_root(tmp_path, monkeypatch)
    assert cli.main(["content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    family, _ = paths(tmp_path)
    data = json.loads(captured.out)
    assert data == {
        "present": False,
        "family_path": str(family),
        "blocks": [],
        "themes": {},
        "manifest_synced": False,
    }
    assert list(data.keys()) == [
        "present",
        "family_path",
        "blocks",
        "themes",
        "manifest_synced",
    ]
    assert "replace_shipped" not in data
    assert captured.out.startswith('{\n  "present": false,')


# ---------------------------------------------------------------------------
# Roundtrip with write_content
# ---------------------------------------------------------------------------


def test_read_content_roundtrip(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    result = read_content(family, manifest_path)
    assert result.present is True
    assert result.family_path == family
    assert not hasattr(result, "replace_shipped")
    assert result.manifest_synced is True
    assert result.themes == {"alpha": 2}
    assert len(result.blocks) == 2
    assert [block.theme for block in result.blocks] == ["alpha", "alpha"]
    assert result.blocks[0].lines == LINES_A
    assert result.blocks[1].lines == LINES_B
    assert result.blocks[0].provenance == {
        "prompted_by": "CMDR Example",
        "model": "opencode/deepseek-v4.1-flash",
        "thinking_level": "high",
    }
    assert result.blocks[1].provenance == {
        "prompted_by": "CMDR Other",
        "model": "other/model",
        "thinking_level": "low",
    }
    for block in result.blocks:
        for line in block.lines:
            assert not line.startswith("<!--")
            assert line not in ("[example]", "[\\example]")


def test_content_cli_roundtrip_json(
    tmp_path, clean_env, monkeypatch, capsys
):
    family, _ = seed_content(tmp_path)
    use_content_root(tmp_path, monkeypatch)
    assert cli.main(["content"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    data = json.loads(captured.out)
    assert data["present"] is True
    assert data["family_path"] == str(family)
    assert "replace_shipped" not in data
    assert data["themes"] == {"alpha": 2}
    assert data["manifest_synced"] is True
    assert [block["theme"] for block in data["blocks"]] == [
        "alpha",
        "alpha",
    ]
    assert data["blocks"][0]["lines"] == LINES_A
    assert data["blocks"][1]["lines"] == LINES_B
    assert data["blocks"][0]["provenance"] == {
        "prompted_by": "CMDR Example",
        "model": "opencode/deepseek-v4.1-flash",
        "thinking_level": "high",
    }
    assert list(data["blocks"][0].keys()) == ["theme", "lines", "provenance"]


def test_read_content_replace_line_raises_content_error(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    family.write_bytes(b"REPLACE\n" + family.read_bytes())

    with pytest.raises(ContentError) as excinfo:
        read_content(family, manifest_path)

    findings = excinfo.value.findings
    assert [finding.code for finding in findings] == ["replace_forbidden"]
    assert findings[0].level == "error"
    assert findings[0].message == (
        "REPLACE is not valid in Space Chatter files at line 1 "
        "(EDCoPilot has no replace keyword for Space Chatter); remove the line"
    )


def test_content_cli_replace_line_exits_1_with_error_message(
    tmp_path, clean_env, monkeypatch, capsys
):
    family, _ = seed_content(tmp_path)
    family.write_bytes(b"REPLACE\n" + family.read_bytes())
    use_content_root(tmp_path, monkeypatch)

    assert cli.main(["content"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "error: REPLACE is not valid in Space Chatter files at line 1 "
        "(EDCoPilot has no replace keyword for Space Chatter); remove the line"
    ) in captured.err


def test_content_cli_prints_non_ascii_verbatim(
    tmp_path, clean_env, monkeypatch, capsys
):
    blocks = [
        {
            "theme": "alpha",
            "lines": LINES_A,
            "provenance": prov(prompted_by="CMDR \u00dcn\u00efcode"),
        },
        {
            "theme": "alpha",
            "lines": LINES_B,
            "provenance": prov(prompted_by="CMDR Other"),
        },
    ]
    seed_content(tmp_path, blocks=blocks)
    use_content_root(tmp_path, monkeypatch)
    assert cli.main(["content"]) == 0
    captured = capsys.readouterr()
    assert "CMDR \u00dcn\u00efcode" in captured.out
    assert "\\u00dc" not in captured.out


# ---------------------------------------------------------------------------
# Manifest desync
# ---------------------------------------------------------------------------


def test_read_content_manifest_deleted_is_unsynced(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    manifest_path.unlink()
    result = read_content(family, manifest_path)
    assert result.present is True
    assert result.manifest_synced is False
    assert result.themes == {}
    assert [block.theme for block in result.blocks] == [None, None]
    assert [block.lines for block in result.blocks] == [LINES_A, LINES_B]
    assert [block.provenance for block in result.blocks] == [None, None]


def test_content_cli_manifest_deleted_reports_unsynced(
    tmp_path, clean_env, monkeypatch, capsys
):
    _family, manifest_path = seed_content(tmp_path)
    manifest_path.unlink()
    use_content_root(tmp_path, monkeypatch)
    assert cli.main(["content"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["present"] is True
    assert data["manifest_synced"] is False
    assert data["themes"] == {}
    assert all(block["theme"] is None for block in data["blocks"])
    assert all(block["provenance"] is None for block in data["blocks"])
    assert data["blocks"][0]["lines"] == LINES_A


def test_read_content_corrupt_manifest_is_unsynced(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    manifest_path.write_text("{not json", encoding="utf-8")
    result = read_content(family, manifest_path)
    assert result.present is True
    assert result.manifest_synced is False
    assert result.themes == {}
    assert [block.theme for block in result.blocks] == [None, None]
    assert [block.provenance for block in result.blocks] == [None, None]


def test_read_content_legacy_manifest_without_provenance_is_synced(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    legacy = Manifest(
        blocks=[
            ManifestBlock(theme=entry.theme, fingerprint=entry.fingerprint)
            for entry in manifest.blocks
        ]
    )
    save_manifest(manifest_path, legacy)

    result = read_content(family, manifest_path)

    assert result.present is True
    assert result.manifest_synced is True
    assert result.themes == {"alpha": 2}
    assert [block.theme for block in result.blocks] == ["alpha", "alpha"]
    assert [block.provenance for block in result.blocks] == [None, None]
    assert [block.lines for block in result.blocks] == [LINES_A, LINES_B]


def test_content_cli_legacy_manifest_provenance_is_null(
    tmp_path, clean_env, monkeypatch, capsys
):
    _family, manifest_path = seed_content(tmp_path)
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    legacy = Manifest(
        blocks=[
            ManifestBlock(theme=entry.theme, fingerprint=entry.fingerprint)
            for entry in manifest.blocks
        ]
    )
    save_manifest(manifest_path, legacy)
    use_content_root(tmp_path, monkeypatch)

    assert cli.main(["content"]) == 0

    data = json.loads(capsys.readouterr().out)
    assert data["manifest_synced"] is True
    assert [block["theme"] for block in data["blocks"]] == ["alpha", "alpha"]
    assert [block["provenance"] for block in data["blocks"]] == [None, None]


def test_read_content_provenance_comes_from_manifest_not_family(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    text = family.read_text(encoding="utf-8")
    assert "<!--" not in text
    assert "CMDR Example" not in text

    result = read_content(family, manifest_path)

    assert result.manifest_synced is True
    assert result.blocks[0].provenance == {
        "prompted_by": "CMDR Example",
        "model": "opencode/deepseek-v4.1-flash",
        "thinking_level": "high",
    }


def test_read_content_manifest_count_mismatch_is_unsynced(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    save_manifest(manifest_path, Manifest(blocks=manifest.blocks[:1]))
    result = read_content(family, manifest_path)
    assert result.present is True
    assert result.manifest_synced is False
    assert [block.theme for block in result.blocks] == [None, None]
    assert [block.provenance for block in result.blocks] == [None, None]
    assert result.themes == {}


def test_read_content_manifest_fingerprint_mismatch_is_unsynced(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    manifest = load_manifest(manifest_path)
    assert manifest is not None
    changed = Manifest(
        blocks=[
            ManifestBlock(theme=manifest.blocks[0].theme, fingerprint="0" * 64),
            manifest.blocks[1],
        ]
    )
    save_manifest(manifest_path, changed)
    result = read_content(family, manifest_path)
    assert result.present is True
    assert result.manifest_synced is False
    assert [block.theme for block in result.blocks] == [None, None]
    assert [block.provenance for block in result.blocks] == [None, None]
    assert result.themes == {}


def test_read_content_edited_family_line_is_unsynced(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    text = family.read_text(encoding="utf-8")
    assert "Cleared for pad three" in text
    family.write_text(
        text.replace("Cleared for pad three", "Cleared for pad two"),
        encoding="utf-8",
    )
    result = read_content(family, manifest_path)
    assert result.present is True
    assert result.manifest_synced is False
    assert [block.theme for block in result.blocks] == [None, None]
    assert [block.provenance for block in result.blocks] == [None, None]
    assert result.themes == {}
    assert "Cleared for pad two" in result.blocks[0].lines[1]


# ---------------------------------------------------------------------------
# Parse errors
# ---------------------------------------------------------------------------


def test_read_content_parse_error_raises_content_error(tmp_path):
    family, manifest_path = paths(tmp_path)
    family.parent.mkdir(parents=True)
    family.write_text(
        "[\\example]\nstray text outside a block\n", encoding="utf-8"
    )
    with pytest.raises(ContentError) as excinfo:
        read_content(family, manifest_path)
    findings = excinfo.value.findings
    assert findings
    assert all(isinstance(finding, Finding) for finding in findings)
    codes = {finding.code for finding in findings}
    assert {"example_stray", "outside_block"} <= codes
    assert all(finding.level == "error" for finding in findings)


def test_content_cli_parse_error_exits_1_with_stderr_findings(
    tmp_path, clean_env, monkeypatch, capsys
):
    family, _ = paths(tmp_path)
    family.parent.mkdir(parents=True)
    family.write_text(
        "[example]\n[<ship1>] no closing tag\n", encoding="utf-8"
    )
    use_content_root(tmp_path, monkeypatch)
    assert cli.main(["content"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "unclosed [example]" in captured.err


# ---------------------------------------------------------------------------
# BOM tolerance and helper
# ---------------------------------------------------------------------------


def test_read_content_tolerates_bom(tmp_path):
    family, manifest_path = seed_content(tmp_path)
    family.write_bytes(b"\xef\xbb\xbf" + family.read_bytes())
    result = read_content(family, manifest_path)
    assert result.present is True
    assert result.manifest_synced is True
    assert result.themes == {"alpha": 2}
    assert result.blocks[0].lines == LINES_A
    assert (
        result.blocks[0].provenance["model"]
        == "opencode/deepseek-v4.1-flash"
    )


def test_content_cli_tolerates_bom(tmp_path, clean_env, monkeypatch, capsys):
    family, _ = seed_content(tmp_path)
    family.write_bytes(b"\xef\xbb\xbf" + family.read_bytes())
    use_content_root(tmp_path, monkeypatch)
    assert cli.main(["content"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["manifest_synced"] is True
    assert data["themes"] == {"alpha": 2}


def test_cmd_content_helper_parses_argv(
    tmp_path, clean_env, monkeypatch, capsys
):
    seed_content(tmp_path)
    use_content_root(tmp_path, monkeypatch)
    assert cli.cmd_content(["content"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["present"] is True
