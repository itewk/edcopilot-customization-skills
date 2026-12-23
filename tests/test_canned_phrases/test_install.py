"""Hermetic tests for the installer: surgical replacement, backup, idempotence.

Every test is hermetic: tmp_path fixtures and monkeypatched environment only,
no real EDCoPilot folders, no network. The write mechanics in
``edcph.install.writer`` are tested directly; the CLI path is tested through
``edcph.cli.main`` with the ``clean_env`` fixture isolating the environment.
"""

from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path

import pytest
from edcph import cli
from edcph.install.writer import install

RULES_FILE_NAME = "edcopilot-canned-phrases.rules.json"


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
            "authored_by": "test-model",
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
    document lands (``<content_root>/phrases/``). Both are pinned so no test
    reaches the developer's real folders.
    """
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))
    monkeypatch.setenv("EDCPH_STATE_DIR", str(clean_env / "state"))
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(clean_env / "content"))


# ---------------------------------------------------------------------------
# Review Focus #2: non-managed lines preserved verbatim
# ---------------------------------------------------------------------------


def test_install_creates_missing_file(tmp_path):
    """A missing custom file is created; no backup is needed (RF#2)."""
    custom = tmp_path / "custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()

    result = install(payload, custom, state)

    assert custom.is_file()
    assert result.written_path == custom
    assert result.backup_path is None
    # the payload's one managed block is written
    assert result.blocks_written == 1
    assert result.preserved_tags == 0
    text = custom.read_text(encoding="utf-8")
    assert "@Greeting" in text


def test_install_preserves_non_managed_verbatim(tmp_path):
    """System-content tags (unmanaged blocks) are preserved verbatim (RF#2)."""
    custom = tmp_path / "custom.txt"
    custom.write_text(
        "<!-- a header comment -->\r\n@SystemTag\r\nsystem line 1\r\n"
        "\r\n@Hungry\r\nsystem line 2\r\n",
        encoding="utf-8",
        newline="",
    )
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "ManagedTag"

    result = install(payload, custom, state)

    text = custom.read_text(encoding="utf-8")
    assert "<!-- a header comment -->" in text
    assert "@SystemTag" in text
    assert "system line 1" in text
    assert "@Hungry" in text
    assert "system line 2" in text
    assert "@ManagedTag" in text
    # both unmanaged tags are preserved; the managed one is new
    assert result.preserved_tags == 2


def test_install_replaces_managed_block_in_place(tmp_path):
    """A managed block is replaced in place; its position is preserved."""
    custom = tmp_path / "custom.txt"
    custom.write_text(
        "@Before\nbefore line\n\n@OldTag\nold line 1\nold line 2\n\n"
        "@After\nafter line\n",
        encoding="utf-8",
    )
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "OldTag"
    payload["blocks"][0]["lines"] = ["new line 1", "new line 2"]
    payload["blocks"][0]["associate_keys"] = []

    result = install(payload, custom, state)

    text = custom.read_text(encoding="utf-8")
    lines = text.splitlines()
    before_idx = lines.index("@Before")
    old_idx = lines.index("@OldTag")
    after_idx = lines.index("@After")
    assert before_idx < old_idx < after_idx, "replacement keeps position"
    assert "new line 1" in text and "new line 2" in text
    assert "old line 1" not in text and "old line 2" not in text
    # the blank separator lines around the block survive verbatim
    assert lines.count("") == 2


def test_install_appends_new_managed_blocks(tmp_path):
    """Managed blocks not yet present are appended at end of file."""
    custom = tmp_path / "custom.txt"
    custom.write_text("@ExistingTag\nexisting line\n", encoding="utf-8")
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "NewTag"

    result = install(payload, custom, state)

    text = custom.read_text(encoding="utf-8")
    lines = text.splitlines()
    existing_idx = lines.index("@ExistingTag")
    new_idx = lines.index("@NewTag")
    assert existing_idx < new_idx, "the new block is appended after existing"
    assert result.preserved_tags == 1


def test_install_replaces_multiple_associate_keys_for_one_tag(tmp_path):
    """The whole run of associate lines + block is replaced in place (RF#8)."""
    custom = tmp_path / "custom.txt"
    custom.write_text(
        "@Associate:MultiTag=old-key-1\n@Associate:MultiTag=old-key-2\n"
        "@MultiTag\nold line\n",
        encoding="utf-8",
    )
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "MultiTag"
    payload["blocks"][0]["associate_keys"] = ["new-key-1", "new-key-2"]
    payload["blocks"][0]["lines"] = ["updated line"]

    result = install(payload, custom, state)

    text = custom.read_text(encoding="utf-8")
    assert "@Associate:MultiTag=new-key-1" in text
    assert "@Associate:MultiTag=new-key-2" in text
    assert "old-key-1" not in text and "old-key-2" not in text
    assert "@MultiTag" in text
    assert "updated line" in text
    assert "old line" not in text
    # the associate run precedes its header, so re-parsing sees one block
    from edcph.validate.checks import parse_custom_file

    blocks = parse_custom_file(text)
    assert len(blocks) == 1
    assert blocks[0].tag == "MultiTag"
    assert blocks[0].associate_keys == ["new-key-1", "new-key-2"]


def test_install_ignores_a_legacy_pools_key(tmp_path):
    """1.1.0 descope: the payload's ``pools`` key is no longer part of the
    schema. A legacy payload carrying it still installs (unknown extra keys
    are ignored, mirroring the rules loader's tolerance) and the pool content
    is dropped — only the payload's blocks are written."""
    custom = tmp_path / "custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"] = []
    payload["pools"] = {"TestPool": ["member1", "member2", "member3"]}

    result = install(payload, custom, state)

    text = custom.read_text(encoding="utf-8")
    assert "@TestPool" not in text
    for member in ("member1", "member2", "member3"):
        assert member not in text
    assert result.blocks_written == 0


# ---------------------------------------------------------------------------
# Backup behaviour
# ---------------------------------------------------------------------------


def test_install_backs_up_previous_file(tmp_path):
    """The previous custom file is backed up before being overwritten."""
    custom = tmp_path / "custom.txt"
    custom.write_text("@Old\ndata\n", encoding="utf-8")
    state = tmp_path / "state"
    payload = valid_payload()

    result = install(payload, custom, state)

    assert result.backup_path is not None
    assert result.backup_path.exists()
    assert result.backup_path.parent == state / "backups"
    # the backup name carries a deterministically sortable timestamp
    name = result.backup_path.name
    assert name.startswith("EDCoPilot.SpeechExtensions.Custom.")
    assert name.endswith(".txt")
    # the backup holds the exact previous bytes
    assert result.backup_path.read_text(encoding="utf-8") == "@Old\ndata\n"


def test_install_skips_backup_for_new_file(tmp_path):
    """No backup is made when the custom file does not exist."""
    custom = tmp_path / "custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()

    result = install(payload, custom, state)

    assert result.backup_path is None
    backups_dir = state / "backups"
    assert not backups_dir.exists() or list(backups_dir.iterdir()) == []


# ---------------------------------------------------------------------------
# Review Focus #3: UTF-8 without BOM, dominant newline preserved
# ---------------------------------------------------------------------------


def test_install_utf8_no_bom(tmp_path):
    """Output is UTF-8 without BOM, even when the input carried one."""
    custom = tmp_path / "custom.txt"
    custom.write_bytes(b"\xef\xbb\xbf@Old\nold line\n")
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "Old"
    payload["blocks"][0]["lines"] = ["Café phrase", "naïve line"]

    result = install(payload, custom, state)

    raw = custom.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "output must carry no BOM"
    text = custom.read_text(encoding="utf-8")
    assert "Café phrase" in text
    assert "naïve line" in text
    assert "@Old" in text
    # the backup is the exact previous bytes, BOM and all
    assert result.backup_path is not None
    assert result.backup_path.read_bytes() == b"\xef\xbb\xbf@Old\nold line\n"


def test_install_preserves_crlf(tmp_path):
    """The dominant newline style of the existing file is preserved."""
    custom = tmp_path / "custom.txt"
    custom.write_bytes(b"@Tag\r\nline1\r\nline2\r\n")
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "Tag"
    payload["blocks"][0]["lines"] = ["fresh line"]

    result = install(payload, custom, state)

    raw = custom.read_bytes()
    assert b"\r\n" in raw
    # every newline in the file is CRLF: no bare LF survives the write
    assert raw.replace(b"\r\n", b"").count(b"\n") == 0
    text = custom.read_text(encoding="utf-8")
    assert "@Tag" in text and "fresh line" in text


def test_install_new_file_uses_os_linesep(tmp_path):
    """A brand-new file uses the platform's line separator."""
    custom = tmp_path / "custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["lines"] = ["one", "two"]

    install(payload, custom, state)

    raw = custom.read_bytes()
    assert os.linesep.encode("ascii") in raw
    # no foreign newline style sneaks in
    if os.linesep == "\r\n":
        assert b"\n\n" not in raw


# ---------------------------------------------------------------------------
# Provenance, refusal, CLI exit codes, idempotence
# ---------------------------------------------------------------------------


def test_install_provenance_comment_per_block(tmp_path):
    """Two-line Prompted-By/Authored-By attribution comments per managed block.

    The user's live-file convention (format authority ruling): two unclosed
    comment lines, in order, directly above the block's first @ line. Values
    are preserved verbatim — the 🤖 emoji, commas, and non-ASCII included.
    """
    custom = tmp_path / "custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"] = [
        {"tag": "Block1", "associate_keys": [], "lines": ["line1"]},
        {"tag": "Block2", "associate_keys": ["key1"], "lines": ["line2"]},
    ]
    payload["provenance"]["authored_by"] = "🤖 test-model, v2"
    payload["provenance"]["prompted_by"] = "commander ünïcode"

    result = install(payload, custom, state)

    text = custom.read_text(encoding="utf-8")
    lines = text.splitlines()
    comment_lines = [ln for ln in lines if ln.strip().startswith("<!--")]
    # exactly two comment lines per managed block, in order
    expected_pair = [
        "<!-- Prompted-By: commander ünïcode",
        "<!-- Authored-By: 🤖 test-model, v2",
    ]
    assert len(comment_lines) == 4, "two attribution lines per managed block"
    assert comment_lines == expected_pair * 2
    # no attribution line is closed with -->
    assert not any(ln.rstrip().endswith("-->") for ln in comment_lines)
    # the pair sits directly above the block's first @ line
    for first_at in ("@Block1", "@Associate:Block2=key1"):
        idx = lines.index(first_at)
        assert lines[idx - 2] == expected_pair[0]
        assert lines[idx - 1] == expected_pair[1]
    # values preserved verbatim: emoji, comma, non-ASCII
    assert "🤖 test-model, v2" in text
    assert "commander ünïcode" in text
    # comments are not phrase lines: the parser still sees the blocks
    from edcph.validate.checks import parse_custom_file

    blocks = parse_custom_file(text)
    assert [b.tag for b in blocks] == ["Block1", "Block2"]


def test_install_consumes_old_two_line_pair_above_managed_run(tmp_path):
    """A pre-existing two-line pair above a managed run is consumed, not orphaned.

    The user's live file carries such pairs from earlier hand-authoring; an
    install replaces the run's pair with the payload's and never grows the
    file on a second install (ruling 6).
    """
    custom = tmp_path / "custom.txt"
    custom.write_text(
        "<!-- Prompted-By: OLD COMMANDER\n"
        "<!-- Authored-By: 🤖 OpenCode (old-model)\n"
        "@Greeting\nold line\n",
        encoding="utf-8",
    )
    state = tmp_path / "state"
    payload = valid_payload()
    payload["provenance"]["prompted_by"] = "CMDR Skyrunner42"
    payload["provenance"]["authored_by"] = "🤖 OpenCode (muse-spark-1.3-contributor#medium)"

    install(payload, custom, state)
    text1 = custom.read_text(encoding="utf-8")
    # exactly one pair remains, carrying the payload's values
    assert text1.count("<!-- Prompted-By:") == 1
    assert text1.count("<!-- Authored-By:") == 1
    assert "OLD COMMANDER" not in text1, "the old pair is consumed, not orphaned"
    assert "(old-model)" not in text1
    assert "<!-- Prompted-By: CMDR Skyrunner42" in text1
    assert "<!-- Authored-By: 🤖 OpenCode (muse-spark-1.3-contributor#medium)" in text1
    # no orphans and no growth on a second install
    install(payload, custom, state)
    assert custom.read_text(encoding="utf-8") == text1


def test_install_preserves_pair_above_unmanaged_run(tmp_path):
    """A pair above an UNMANAGED run is preserved verbatim, not consumed."""
    custom = tmp_path / "custom.txt"
    custom.write_text(
        "<!-- Prompted-By: USER\n"
        "<!-- Authored-By: 🤖 user\n"
        "@SystemTag\nsystem line\n",
        encoding="utf-8",
    )
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "ManagedTag"

    install(payload, custom, state)

    text = custom.read_text(encoding="utf-8")
    assert "<!-- Prompted-By: USER" in text, "the pair stays above its run"
    assert "<!-- Authored-By: 🤖 user" in text
    assert "<!-- Prompted-By: test-commander" in text, "the payload's own pair is written too"


def test_install_consumes_old_closed_provenance_line(tmp_path):
    """Backward compat: the old closed ``<!-- provenance: ... -->`` line is consumed."""
    custom = tmp_path / "custom.txt"
    custom.write_text(
        "<!-- provenance: generator=old, version=0, prompted-by=x, "
        "authored-by=y, timestamp=z -->\n"
        "@Greeting\nold line\n",
        encoding="utf-8",
    )
    state = tmp_path / "state"
    payload = valid_payload()

    install(payload, custom, state)

    text = custom.read_text(encoding="utf-8")
    assert "provenance:" not in text, "the old closed line is consumed, never orphaned"
    assert text.count("<!-- Prompted-By:") == 1
    assert text.count("<!-- Authored-By:") == 1


def test_install_invalid_payload_refuses_exit_1(tmp_path, clean_env, monkeypatch, capsys):
    """An invalid payload refuses: exit 1, aggregated error:/fix:, no traceback."""
    set_env(monkeypatch, clean_env)
    payload_file = tmp_path / "payload.json"
    payload_file.write_text(
        json.dumps({"blocks": "not-a-list"}), encoding="utf-8"
    )

    exit_code = cli.main(["install", "--payload", str(payload_file)])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert captured.out == "", "stdout stays empty on refusal"
    err_lines = captured.err.splitlines()
    assert any(ln.startswith("error:") for ln in err_lines)
    assert any(ln.startswith("fix:") for ln in err_lines)
    assert "Traceback" not in captured.err


def test_install_payload_file_invalid_utf8_refuses_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    """A payload file with invalid UTF-8 bytes refuses: exit 1, no traceback."""
    set_env(monkeypatch, clean_env)
    payload_file = tmp_path / "payload.json"
    # 0xFF is never valid UTF-8 (e.g. a UTF-16LE file from PowerShell 5.1)
    payload_file.write_bytes(b"\xff\xfe\x00\x00not utf-8 at all")

    exit_code = cli.main(["install", "--payload", str(payload_file)])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert captured.out == "", "stdout stays empty on refusal"
    err_lines = captured.err.splitlines()
    assert any(ln.startswith("error:") for ln in err_lines)
    assert any(ln.startswith("fix:") for ln in err_lines)
    assert "Traceback" not in captured.err


def test_install_invalid_utf8_stdin_refuses_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    """``--payload -`` with undecodable stdin refuses the same way."""
    set_env(monkeypatch, clean_env)
    monkeypatch.setattr(
        sys,
        "stdin",
        io.TextIOWrapper(io.BytesIO(b"\xff\xfe\x00\x00"), encoding="utf-8"),
    )

    exit_code = cli.main(["install", "--payload", "-"])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert captured.out == "", "stdout stays empty on refusal"
    err_lines = captured.err.splitlines()
    assert any(ln.startswith("error:") for ln in err_lines)
    assert any(ln.startswith("fix:") for ln in err_lines)
    assert "Traceback" not in captured.err


def test_install_payload_file_with_bom_installs(tmp_path, clean_env, monkeypatch, capsys):
    """A BOM-prefixed payload file installs (the read is utf-8-sig)."""
    set_env(monkeypatch, clean_env)
    payload_file = tmp_path / "payload.json"
    payload_file.write_bytes(
        b"\xef\xbb\xbf" + json.dumps(valid_payload()).encode("utf-8")
    )

    exit_code = cli.main(["install", "--payload", str(payload_file)])

    assert exit_code == 0
    custom = (
        clean_env
        / "edcopilot"
        / "User custom files"
        / "EDCoPilot.SpeechExtensions.Custom.txt"
    )
    assert custom.is_file()
    assert "@Greeting" in custom.read_text(encoding="utf-8")



def test_install_cli_exit_codes(tmp_path, clean_env, monkeypatch, capsys):
    """CLI exit codes: 0 success, 1 refusal, 2 usage error."""
    # 0 on success, with the payload from a file
    set_env(monkeypatch, clean_env)
    payload_path = Path(write_payload_file(tmp_path, valid_payload()))
    assert cli.main(["install", "--payload", str(payload_path)]) == 0
    capsys.readouterr()

    # 1 on a refusal: unreadable payload file
    assert cli.main(["install", "--payload", str(tmp_path / "missing.json")]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(ln.startswith("error:") for ln in captured.err.splitlines())

    # 1 on a refusal: payload missing a required field
    payload_path.write_text(json.dumps({"blocks": []}), encoding="utf-8")
    assert cli.main(["install", "--payload", str(payload_path)]) == 1
    captured = capsys.readouterr()
    assert any(ln.startswith("error:") for ln in captured.err.splitlines())
    assert "Traceback" not in captured.err

    # 2 on a usage error: argparse owns the missing required flag
    with pytest.raises(SystemExit) as raised:
        cli.main(["install"])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_install_payload_from_stdin(tmp_path, clean_env, monkeypatch, capsys):
    """``--payload -`` reads the payload JSON from stdin."""
    set_env(monkeypatch, clean_env)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(valid_payload())))

    assert cli.main(["install", "--payload", "-"]) == 0
    captured = capsys.readouterr()
    assert captured.out
    custom = clean_env / "edcopilot" / "User custom files" / \
        "EDCoPilot.SpeechExtensions.Custom.txt"
    assert custom.is_file()
    assert "@Greeting" in custom.read_text(encoding="utf-8")


def test_install_leaves_the_rules_state_alone(tmp_path, clean_env, monkeypatch):
    """Scoping is intrinsic: install no longer records managed tags, so it
    never writes the rules document — the state dir governs backups only and
    the content root's ``phrases/`` folder stays untouched by install.
    """
    set_env(monkeypatch, clean_env)
    payload_file = write_payload_file(tmp_path, valid_payload())

    assert cli.main(["install", "--payload", str(payload_file)]) == 0

    rules_file = clean_env / "content" / "phrases" / RULES_FILE_NAME
    assert not rules_file.exists(), "install must not write the rules state"


def test_install_idempotent_second_run(tmp_path):
    """The same payload installed twice produces the same managed content."""
    custom = tmp_path / "custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()

    result1 = install(payload, custom, state)
    text1 = custom.read_bytes()

    result2 = install(payload, custom, state)
    text2 = custom.read_bytes()

    assert text1 == text2, "the second install must not grow the file"
    assert result1.blocks_written == result2.blocks_written
    assert result1.preserved_tags == result2.preserved_tags
    # no duplicated blocks and no growing attribution comments
    assert text1.count(b"@Greeting") == 1
    assert text1.count(b"<!-- Prompted-By:") == 1  # one managed block
    assert text1.count(b"<!-- Authored-By:") == 1
    # re-parsing the installed file sees exactly the payload's blocks
    from edcph.validate.checks import parse_custom_file

    blocks = parse_custom_file(text1.decode("utf-8"))
    assert [b.tag for b in blocks] == ["Greeting"]
    assert blocks[0].associate_keys == ["Welcome back, Commander"]
