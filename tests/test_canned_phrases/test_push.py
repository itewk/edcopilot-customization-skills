"""Hermetic tests for edcph push: generated family file → live custom file.

Every test is hermetic: tmp_path fixtures and monkeypatched environment only,
no real EDCoPilot folders, no network. The push mechanics in
``edcph.install.writer`` are tested directly; the CLI path is tested through
``edcph.cli.main`` with the ``clean_env`` fixture isolating the environment.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from edcph import cli
from edcph.install.writer import push_family


def valid_payload():
    """A minimal valid payload: one block, full provenance."""
    return {
        "blocks": [
            {
                "tag": "Greeting",
                "associate_keys": ["Welcome back, Commander"],
                "lines": ["Welcome back, Commander", "Welcome aboard"],
            }
        ],
        "provenance": {
            "generator": "test-generator",
            "version": "1.0.0",
            "prompted_by": "test-commander",
            "model": "lmstudio/qwen/qwen4-35b-a3b",
            "thinking_level": "medium",
            "timestamp": "2026-12-21T12:00:00Z",
        },
    }


def write_payload_file(tmp_path, payload) -> str:
    """Write ``payload`` as JSON to a file and return its path."""
    path = tmp_path / "payload.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def set_env(monkeypatch, clean_env):
    """Point the CLI at hermetic roots via monkeypatch (auto-restored).

    The state dir governs backups; the content root governs where the rules
    document lands (``<content_root>/context/npc-phrases/``). Both are pinned
    so no test reaches the developer's real folders.
    """
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))
    monkeypatch.setenv("EDCPH_STATE_DIR", str(clean_env / "state"))
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(clean_env / "content"))


# ---------------------------------------------------------------------------
# Review Focus #1: push preserves unmanaged lines byte-identical
# ---------------------------------------------------------------------------


def test_push_deploys_family_to_live(tmp_path):
    """Generated family file → live custom file; backup created."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    # A pre-existing live file is backed up before the push overwrites it
    # (the new-file no-backup shape is pinned by
    # test_push_skips_backup_for_new_file).
    live.write_text("@Old\ndata\n", encoding="utf-8")

    # Now push it to live
    result = push_family(family, live, state)

    assert live.is_file()
    assert result.file_path == live
    assert result.backup_path is not None
    assert result.backup_path.exists()
    assert result.blocks_written == 1
    text = live.read_text(encoding="utf-8")
    assert "@Greeting" in text


def test_push_preserves_unmanaged_lines(tmp_path):
    """Header, @RandomShipName, edcg provenance blocks byte-identical
    (Review Focus #1)."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()

    # Write the family file with just the Greeting block
    from edcph.install.writer import write_family

    write_family(payload, family)

    # Create a live file with unmanaged content
    live.write_text(
        "<!-- EDCoPilot header -->\r\n"
        "@RandomShipName\r\nship name line\r\n"
        "\r\n"
        "<!-- provenance: generator=edcg, system=foo -->\r\n"
        "@EdcgTag\r\nedcg line\r\n"
        "\r\n"
        "@Greeting\r\nold greeting line\r\n",
        encoding="utf-8",
        newline="",
    )

    result = push_family(family, live, state)

    text = live.read_text(encoding="utf-8")
    # All unmanaged content is preserved verbatim
    assert "<!-- EDCoPilot header -->" in text
    assert "@RandomShipName" in text
    assert "ship name line" in text
    assert "<!-- provenance: generator=edcg, system=foo -->" in text
    assert "@EdcgTag" in text
    assert "edcg line" in text
    # The managed block is replaced
    assert "old greeting line" not in text
    assert "Welcome back, Commander" in text


def test_push_noop_when_family_missing(tmp_path):
    """Missing family file → exit 0, 0 blocks, no live write."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"

    result = push_family(family, live, state)

    assert result.blocks_written == 0
    assert result.preserved_tags == 0
    assert not live.exists(), "push must not create the live file"


def test_push_noop_when_family_empty(tmp_path):
    """Empty family file (b"" or BOM-only) → 0 blocks, no live write (O1).

    The missing-file no-op is pinned above; this closes the empty-file case:
    a family file that exists but carries no managed block deploys nothing and
    never creates the live file.
    """
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"

    for name, raw in (("empty", b""), ("bom-only", b"\xef\xbb\xbf")):
        family = tmp_path / f"NPC-Phrases-{name}.txt"
        family.write_bytes(raw)
        live.unlink(missing_ok=True)

        result = push_family(family, live, state)

        assert result.blocks_written == 0, f"{name} family deployed blocks"
        assert result.preserved_tags == 0, f"{name} family preserved tags"
        assert not live.exists(), f"{name} family must not create the live file"


def test_push_backup_goes_to_state_dir(tmp_path):
    """Backup goes to state_dir/backups/<name>."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    # Create a live file to back up
    live.write_text("@Old\ndata\n", encoding="utf-8")

    result = push_family(family, live, state)

    assert result.backup_path is not None
    assert result.backup_path.exists()
    assert result.backup_path.parent == state / "backups"
    # the backup name carries a deterministically sortable timestamp
    name = result.backup_path.name
    assert name.startswith("EDCoPilot.SpeechExtensions.Custom.")
    assert name.endswith(".txt")
    # the backup holds the exact previous bytes
    assert result.backup_path.read_text(encoding="utf-8") == "@Old\ndata\n"


def test_push_skips_backup_for_new_file(tmp_path):
    """No backup is made when the live file does not exist."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    result = push_family(family, live, state)

    assert result.backup_path is None
    backups_dir = state / "backups"
    assert not backups_dir.exists() or list(backups_dir.iterdir()) == []


# ---------------------------------------------------------------------------
# Review Focus #3: UTF-8 without BOM, dominant newline preserved
# ---------------------------------------------------------------------------


def test_push_utf8_no_bom(tmp_path):
    """Output is UTF-8 without BOM, even when the input carried one."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "Old"
    payload["blocks"][0]["lines"] = ["Café phrase", "naïve line"]

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    # Create a live file with a BOM
    live.write_bytes(b"\xef\xbb\xbf@Old\nold line\n")

    result = push_family(family, live, state)

    raw = live.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "output must carry no BOM"
    text = live.read_text(encoding="utf-8")
    assert "Café phrase" in text
    assert "naïve line" in text
    assert "@Old" in text
    # the backup is the exact previous bytes, BOM and all
    assert result.backup_path is not None
    assert result.backup_path.read_bytes() == b"\xef\xbb\xbf@Old\nold line\n"


def test_push_preserves_crlf(tmp_path):
    """The dominant newline style of the existing file is preserved."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "Tag"
    payload["blocks"][0]["lines"] = ["fresh line"]

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    # Create a live file with CRLF
    live.write_bytes(b"@Tag\r\nline1\r\nline2\r\n")

    result = push_family(family, live, state)

    raw = live.read_bytes()
    assert b"\r\n" in raw
    # every newline in the file is CRLF: no bare LF survives the write
    assert raw.replace(b"\r\n", b"").count(b"\n") == 0
    text = live.read_text(encoding="utf-8")
    assert "@Tag" in text and "fresh line" in text


def test_push_new_file_uses_os_linesep(tmp_path):
    """A brand-new file uses the platform's line separator."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["lines"] = ["one", "two"]

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    push_family(family, live, state)

    raw = live.read_bytes()
    assert os.linesep.encode("ascii") in raw
    # no foreign newline style sneaks in
    if os.linesep == "\r\n":
        assert b"\n\n" not in raw


# ---------------------------------------------------------------------------
# Provenance, refusal, CLI exit codes, idempotence
# ---------------------------------------------------------------------------


def test_push_consumes_old_two_line_pair_above_managed_run(tmp_path):
    """A pre-existing two-line pair above a managed run is consumed, not orphaned.

    The user's live file carries such pairs from earlier hand-authoring; a
    push replaces the run's pair with the family file's and never grows the
    file on a second push (ruling 6).
    """
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()
    payload["provenance"]["prompted_by"] = "CMDR Skyrunner42"
    payload["provenance"]["model"] = "muse-spark-1.3-contributor"
    payload["provenance"]["thinking_level"] = "medium"

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    # Create a live file with an old pair
    live.write_text(
        "<!-- Prompted-By: OLD COMMANDER\n"
        "<!-- Authored-By: 🤖 OpenCode (old-model)\n"
        "@Greeting\nold line\n",
        encoding="utf-8",
    )

    push_family(family, live, state)
    text1 = live.read_text(encoding="utf-8")
    # exactly one pair remains, carrying the family file's values
    assert text1.count("<!-- Prompted-By:") == 1
    assert text1.count("<!-- Authored-By:") == 1
    assert "OLD COMMANDER" not in text1, "the old pair is consumed, not orphaned"
    assert "(old-model)" not in text1
    assert "<!-- Prompted-By: CMDR Skyrunner42" in text1
    assert (
        "<!-- Authored-By: 🤖 OpenCode (muse-spark-1.3-contributor#medium)"
        " using edcopilot-canned-phrases@2.0.0"
    ) in text1
    # no orphans and no growth on a second push
    push_family(family, live, state)
    assert live.read_text(encoding="utf-8") == text1


def test_push_preserves_pair_above_unmanaged_run(tmp_path):
    """A pair above an UNMANAGED run is preserved verbatim, not consumed."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "ManagedTag"

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    # Create a live file with an unmanaged pair
    live.write_text(
        "<!-- Prompted-By: USER\n"
        "<!-- Authored-By: 🤖 user\n"
        "@SystemTag\nsystem line\n",
        encoding="utf-8",
    )

    push_family(family, live, state)

    text = live.read_text(encoding="utf-8")
    assert "<!-- Prompted-By: USER" in text, "the pair stays above its run"
    assert "<!-- Authored-By: 🤖 user" in text
    assert "<!-- Prompted-By: test-commander" in text, "the family file's own pair is written too"


def test_push_consumes_old_closed_provenance_line(tmp_path):
    """Backward compat: the old closed ``<!-- provenance: ... -->`` line is consumed."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    # Create a live file with an old closed provenance line
    live.write_text(
        "<!-- provenance: generator=old, version=0, prompted-by=x, "
        "authored-by=y, timestamp=z -->\n"
        "@Greeting\nold line\n",
        encoding="utf-8",
    )

    push_family(family, live, state)

    text = live.read_text(encoding="utf-8")
    assert "provenance:" not in text, "the old closed line is consumed, never orphaned"
    assert text.count("<!-- Prompted-By:") == 1
    assert text.count("<!-- Authored-By:") == 1


def test_push_cli_exit_codes(tmp_path, clean_env, monkeypatch, capsys):
    """CLI exit codes: 0 success, 1 refusal, 2 usage error."""
    # 0 on success
    set_env(monkeypatch, clean_env)
    payload_path = Path(write_payload_file(tmp_path, valid_payload()))
    assert cli.main(["write", "--payload", str(payload_path)]) == 0
    capsys.readouterr()

    assert cli.main(["push"]) == 0
    captured = capsys.readouterr()
    assert captured.out
    assert "pushed" in captured.out.lower() or "deployed" in captured.out.lower()

    # 2 on a usage error: argparse owns the unknown subcommand
    with pytest.raises(SystemExit) as raised:
        cli.main(["install"])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_push_exit_1_refusal_shape(clean_env, monkeypatch, capsys):
    """O3: push's exit-1 refusal shape — exit 1, error:/fix: lines, no traceback.

    A refusal is a failed action, never a crash: when the family file cannot be
    read, the CLI prints an aggregated ``error:`` line and a ``fix:`` hint on
    stderr and exits 1. The addendum's mechanism (point EDCPH_CONTENT_ROOT at a
    file) does not raise on Windows — a path under a file reports
    ``exists() == False``, so push takes the missing-family no-op and exits 0 —
    so this pins the refusal shape through a family path that genuinely cannot
    be read: a directory sitting where the family file belongs.
    """
    content = clean_env / "content"
    content.mkdir()
    # A directory where the generated family file belongs: reading it raises.
    family_dir = (
        content / "generated" / "EdCoPilot.SpeechExtensions.Custom" / "NPC-Phrases.txt"
    )
    family_dir.mkdir(parents=True)
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))
    monkeypatch.setenv("EDCPH_STATE_DIR", str(clean_env / "state"))

    assert cli.main(["push"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "", "a refusal must print nothing on stdout"
    err = captured.err
    assert err.strip(), "a refusal must print on stderr"
    assert "error:" in err, f"refusal has no error: line: {err}"
    assert "fix:" in err, f"refusal has no fix: line: {err}"
    assert "Traceback" not in err, f"refusal leaked a traceback: {err}"


def test_push_idempotent_second_run(tmp_path):
    """The same family file pushed twice produces the same live content."""
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()

    # Write the family file first
    from edcph.install.writer import write_family

    write_family(payload, family)

    # Push once
    result1 = push_family(family, live, state)
    text1 = live.read_bytes()

    # Push again
    result2 = push_family(family, live, state)
    text2 = live.read_bytes()

    assert text1 == text2, "the second push must not grow the file"
    assert result1.blocks_written == result2.blocks_written
    assert result1.preserved_tags == result2.preserved_tags
    # no duplicated blocks and no growing attribution comments
    assert text1.count(b"@Greeting") == 1
    assert text1.count(b"<!-- Prompted-By:") == 1  # one managed block
    assert text1.count(b"<!-- Authored-By:") == 1
    # re-parsing the pushed file sees exactly the payload's blocks
    from edcph.validate.checks import parse_custom_file

    blocks = parse_custom_file(text1.decode("utf-8"))
    assert [b.tag for b in blocks] == ["Greeting"]
    assert blocks[0].associate_keys == ["Welcome back, Commander"]