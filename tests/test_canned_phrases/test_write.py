"""Hermetic tests for edcph write: payload → generated family file.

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
from edcph.install.writer import push_family, write_family, PayloadError, validate_payload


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
# Review Focus #2: non-managed lines preserved verbatim
# ---------------------------------------------------------------------------


def test_write_creates_missing_file(tmp_path):
    """A missing family file is created; no backup is needed (RF#2)."""
    family = tmp_path / "NPC-Phrases.txt"
    payload = valid_payload()

    result = write_family(payload, family)

    assert family.is_file()
    assert result.file_path == family
    # the payload's one managed block is written
    assert result.blocks_written == 1
    assert result.preserved_tags == 0
    text = family.read_text(encoding="utf-8")
    assert "@Greeting" in text


def test_write_preserves_non_managed_verbatim(tmp_path):
    """System-content tags (unmanaged blocks) are preserved verbatim (RF#2)."""
    family = tmp_path / "NPC-Phrases.txt"
    family.write_text(
        "<!-- a header comment -->\r\n@SystemTag\r\nsystem line 1\r\n"
        "\r\n@Hungry\r\nsystem line 2\r\n",
        encoding="utf-8",
        newline="",
    )
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "ManagedTag"

    result = write_family(payload, family)

    text = family.read_text(encoding="utf-8")
    assert "<!-- a header comment -->" in text
    assert "@SystemTag" in text
    assert "system line 1" in text
    assert "@Hungry" in text
    assert "system line 2" in text
    assert "@ManagedTag" in text
    # both unmanaged tags are preserved; the managed one is new
    assert result.preserved_tags == 2


def test_write_replaces_managed_block_in_place(tmp_path):
    """A managed block is replaced in place; its position is preserved."""
    family = tmp_path / "NPC-Phrases.txt"
    family.write_text(
        "@Before\nbefore line\n\n@OldTag\nold line 1\nold line 2\n\n"
        "@After\nafter line\n",
        encoding="utf-8",
    )
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "OldTag"
    payload["blocks"][0]["lines"] = ["new line 1", "new line 2"]
    payload["blocks"][0]["associate_keys"] = []

    result = write_family(payload, family)

    text = family.read_text(encoding="utf-8")
    lines = text.splitlines()
    before_idx = lines.index("@Before")
    old_idx = lines.index("@OldTag")
    after_idx = lines.index("@After")
    assert before_idx < old_idx < after_idx, "replacement keeps position"
    assert "new line 1" in text and "new line 2" in text
    assert "old line 1" not in text and "old line 2" not in text
    # the blank separator lines around the block survive verbatim
    assert lines.count("") == 2


def test_write_appends_new_managed_blocks(tmp_path):
    """Managed blocks not yet present are appended at end of file."""
    family = tmp_path / "NPC-Phrases.txt"
    family.write_text("@ExistingTag\nexisting line\n", encoding="utf-8")
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "NewTag"

    result = write_family(payload, family)

    text = family.read_text(encoding="utf-8")
    lines = text.splitlines()
    existing_idx = lines.index("@ExistingTag")
    new_idx = lines.index("@NewTag")
    assert existing_idx < new_idx, "the new block is appended after existing"
    assert result.preserved_tags == 1


def test_write_replaces_multiple_associate_keys_for_one_tag(tmp_path):
    """The whole run of associate lines + block is replaced in place (RF#8)."""
    family = tmp_path / "NPC-Phrases.txt"
    family.write_text(
        "@Associate:MultiTag=old-key-1\n@Associate:MultiTag=old-key-2\n"
        "@MultiTag\nold line\n",
        encoding="utf-8",
    )
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "MultiTag"
    payload["blocks"][0]["associate_keys"] = ["new-key-1", "new-key-2"]
    payload["blocks"][0]["lines"] = ["updated line"]

    result = write_family(payload, family)

    text = family.read_text(encoding="utf-8")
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


def test_write_ignores_a_legacy_pools_key(tmp_path):
    """1.1.0 descope: the payload's ``pools`` key is no longer part of the
    schema. A legacy payload carrying it still writes (unknown extra keys
    are ignored, mirroring the rules loader's tolerance) and the pool content
    is dropped — only the payload's blocks are written."""
    family = tmp_path / "NPC-Phrases.txt"
    payload = valid_payload()
    payload["blocks"] = []
    payload["pools"] = {"TestPool": ["member1", "member2", "member3"]}

    result = write_family(payload, family)

    text = family.read_text(encoding="utf-8")
    assert "@TestPool" not in text
    for member in ("member1", "member2", "member3"):
        assert member not in text
    assert result.blocks_written == 0


# ---------------------------------------------------------------------------
# Review Focus #3: UTF-8 without BOM, dominant newline preserved
# ---------------------------------------------------------------------------


def test_write_utf8_no_bom(tmp_path):
    """Output is UTF-8 without BOM, even when the input carried one."""
    family = tmp_path / "NPC-Phrases.txt"
    family.write_bytes(b"\xef\xbb\xbf@Old\nold line\n")
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "Old"
    payload["blocks"][0]["lines"] = ["Café phrase", "naïve line"]

    result = write_family(payload, family)

    raw = family.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "output must carry no BOM"
    text = family.read_text(encoding="utf-8")
    assert "Café phrase" in text
    assert "naïve line" in text
    assert "@Old" in text


def test_write_preserves_crlf(tmp_path):
    """The dominant newline style of the existing file is preserved."""
    family = tmp_path / "NPC-Phrases.txt"
    family.write_bytes(b"@Tag\r\nline1\r\nline2\r\n")
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "Tag"
    payload["blocks"][0]["lines"] = ["fresh line"]

    result = write_family(payload, family)

    raw = family.read_bytes()
    assert b"\r\n" in raw
    # every newline in the file is CRLF: no bare LF survives the write
    assert raw.replace(b"\r\n", b"").count(b"\n") == 0
    text = family.read_text(encoding="utf-8")
    assert "@Tag" in text and "fresh line" in text


def test_write_new_file_uses_os_linesep(tmp_path):
    """A brand-new file uses the platform's line separator."""
    family = tmp_path / "NPC-Phrases.txt"
    payload = valid_payload()
    payload["blocks"][0]["lines"] = ["one", "two"]

    write_family(payload, family)

    raw = family.read_bytes()
    assert os.linesep.encode("ascii") in raw
    # no foreign newline style sneaks in
    if os.linesep == "\r\n":
        assert b"\n\n" not in raw


# ---------------------------------------------------------------------------
# Provenance, refusal, CLI exit codes, idempotence
# ---------------------------------------------------------------------------


def test_write_provenance_comment_per_block(tmp_path):
    """Two-line Prompted-By/Authored-By attribution comments per managed block.

    The user's live-file convention (format authority ruling): two unclosed
    comment lines, in order, directly above the block's first @ line. The
    Prompted-By value is preserved verbatim; the Authored-By value is built
    from the structured ``model`` + ``thinking_level`` payload fields:
    ``🤖 OpenCode (<model>#<thinking_level>) using
    edcopilot-canned-phrases@<version>``.
    """
    family = tmp_path / "NPC-Phrases.txt"
    payload = valid_payload()
    payload["blocks"] = [
        {"tag": "Block1", "associate_keys": [], "lines": ["line1"]},
        {"tag": "Block2", "associate_keys": ["key1"], "lines": ["line2"]},
    ]
    payload["provenance"]["model"] = "lmstudio/qwen/qwen4-35b-a3b"
    payload["provenance"]["thinking_level"] = "medium"
    payload["provenance"]["prompted_by"] = "commander ünïcode"

    result = write_family(payload, family)

    text = family.read_text(encoding="utf-8")
    lines = text.splitlines()
    comment_lines = [ln for ln in lines if ln.strip().startswith("<!--")]
    # exactly two comment lines per managed block, in order
    expected_pair = [
        "<!-- Prompted-By: commander ünïcode",
        "<!-- Authored-By: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b#medium)"
        " using edcopilot-canned-phrases@2.0.0",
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
    # values preserved verbatim: non-ASCII prompted-by, structured model id
    assert "commander ünïcode" in text
    assert "lmstudio/qwen/qwen4-35b-a3b#medium" in text
    # comments are not phrase lines: the parser still sees the blocks
    from edcph.validate.checks import parse_custom_file

    blocks = parse_custom_file(text)
    assert [b.tag for b in blocks] == ["Block1", "Block2"]


def test_write_requires_model_and_thinking_level(tmp_path):
    """The provenance schema requires structured model + thinking_level fields.

    A payload whose ``provenance`` omits ``model`` or ``thinking_level`` is
    refused by ``validate_payload`` / ``write_family`` with the same
    aggregated ``error:``/``fix:`` pattern the other missing fields use;
    the free-text ``authored_by`` key is no longer part of the schema.
    """
    # missing model
    payload = valid_payload()
    del payload["provenance"]["model"]
    errors = validate_payload(payload)
    assert any("model" in err and "missing" in err for err, _ in errors), errors
    assert any("model" in fix for _, fix in errors), errors

    # missing thinking_level
    payload = valid_payload()
    del payload["provenance"]["thinking_level"]
    errors = validate_payload(payload)
    assert any(
        "thinking_level" in err and "missing" in err for err, _ in errors
    ), errors
    assert any("thinking_level" in fix for _, fix in errors), errors

    # both missing: both findings aggregate into one refusal
    payload = valid_payload()
    del payload["provenance"]["model"]
    del payload["provenance"]["thinking_level"]
    errors = validate_payload(payload)
    assert len(errors) == 2, errors

    # write_family refuses before anything is touched
    family = tmp_path / "NPC-Phrases.txt"
    payload = valid_payload()
    del payload["provenance"]["model"]
    with pytest.raises(PayloadError):
        write_family(payload, family)
    assert not family.exists(), "a refused payload writes nothing"


def test_write_consumes_old_two_line_pair_above_managed_run(tmp_path):
    """A pre-existing two-line pair above a managed run is consumed, not orphaned.

    The user's live file carries such pairs from earlier hand-authoring; a
    write replaces the run's pair with the payload's and never grows the
    file on a second write (ruling 6).
    """
    family = tmp_path / "NPC-Phrases.txt"
    family.write_text(
        "<!-- Prompted-By: OLD COMMANDER\n"
        "<!-- Authored-By: 🤖 OpenCode (old-model)\n"
        "@Greeting\nold line\n",
        encoding="utf-8",
    )
    payload = valid_payload()
    payload["provenance"]["prompted_by"] = "CMDR Skyrunner42"
    payload["provenance"]["model"] = "muse-spark-1.3-contributor"
    payload["provenance"]["thinking_level"] = "medium"

    write_family(payload, family)
    text1 = family.read_text(encoding="utf-8")
    # exactly one pair remains, carrying the payload's values
    assert text1.count("<!-- Prompted-By:") == 1
    assert text1.count("<!-- Authored-By:") == 1
    assert "OLD COMMANDER" not in text1, "the old pair is consumed, not orphaned"
    assert "(old-model)" not in text1
    assert "<!-- Prompted-By: CMDR Skyrunner42" in text1
    assert (
        "<!-- Authored-By: 🤖 OpenCode (muse-spark-1.3-contributor#medium)"
        " using edcopilot-canned-phrases@2.0.0"
    ) in text1
    # no orphans and no growth on a second write
    write_family(payload, family)
    assert family.read_text(encoding="utf-8") == text1


def test_write_preserves_pair_above_unmanaged_run(tmp_path):
    """A pair above an UNMANAGED run is preserved verbatim, not consumed."""
    family = tmp_path / "NPC-Phrases.txt"
    family.write_text(
        "<!-- Prompted-By: USER\n"
        "<!-- Authored-By: 🤖 user\n"
        "@SystemTag\nsystem line\n",
        encoding="utf-8",
    )
    payload = valid_payload()
    payload["blocks"][0]["tag"] = "ManagedTag"

    write_family(payload, family)

    text = family.read_text(encoding="utf-8")
    assert "<!-- Prompted-By: USER" in text, "the pair stays above its run"
    assert "<!-- Authored-By: 🤖 user" in text
    assert "<!-- Prompted-By: test-commander" in text, "the payload's own pair is written too"


def test_write_consumes_old_closed_provenance_line(tmp_path):
    """Backward compat: the old closed ``<!-- provenance: ... -->`` line is consumed."""
    family = tmp_path / "NPC-Phrases.txt"
    family.write_text(
        "<!-- provenance: generator=old, version=0, prompted-by=x, "
        "authored-by=y, timestamp=z -->\n"
        "@Greeting\nold line\n",
        encoding="utf-8",
    )
    payload = valid_payload()

    write_family(payload, family)

    text = family.read_text(encoding="utf-8")
    assert "provenance:" not in text, "the old closed line is consumed, never orphaned"
    assert text.count("<!-- Prompted-By:") == 1
    assert text.count("<!-- Authored-By:") == 1


def test_write_invalid_payload_refuses_exit_1(tmp_path, clean_env, monkeypatch, capsys):
    """An invalid payload refuses: exit 1, aggregated error:/fix:, no traceback."""
    set_env(monkeypatch, clean_env)
    payload_file = tmp_path / "payload.json"
    payload_file.write_text(
        json.dumps({"blocks": "not-a-list"}), encoding="utf-8"
    )

    exit_code = cli.main(["write", "--payload", str(payload_file)])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert captured.out == "", "stdout stays empty on refusal"
    err_lines = captured.err.splitlines()
    assert any(ln.startswith("error:") for ln in err_lines)
    assert any(ln.startswith("fix:") for ln in err_lines)
    assert "Traceback" not in captured.err


def test_write_payload_file_invalid_utf8_refuses_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    """A payload file with invalid UTF-8 bytes refuses: exit 1, no traceback."""
    set_env(monkeypatch, clean_env)
    payload_file = tmp_path / "payload.json"
    # 0xFF is never valid UTF-8 (e.g. a UTF-16LE file from PowerShell 5.1)
    payload_file.write_bytes(b"\xff\xfe\x00\x00not utf-8 at all")

    exit_code = cli.main(["write", "--payload", str(payload_file)])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert captured.out == "", "stdout stays empty on refusal"
    err_lines = captured.err.splitlines()
    assert any(ln.startswith("error:") for ln in err_lines)
    assert any(ln.startswith("fix:") for ln in err_lines)
    assert "Traceback" not in captured.err


def test_write_invalid_utf8_stdin_refuses_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    """``--payload -`` with undecodable stdin refuses the same way."""
    set_env(monkeypatch, clean_env)
    monkeypatch.setattr(
        sys,
        "stdin",
        io.TextIOWrapper(io.BytesIO(b"\xff\xfe\x00\x00"), encoding="utf-8"),
    )

    exit_code = cli.main(["write", "--payload", "-"])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert captured.out == "", "stdout stays empty on refusal"
    err_lines = captured.err.splitlines()
    assert any(ln.startswith("error:") for ln in err_lines)
    assert any(ln.startswith("fix:") for ln in err_lines)
    assert "Traceback" not in captured.err


def test_write_payload_file_with_bom_installs(tmp_path, clean_env, monkeypatch, capsys):
    """A BOM-prefixed payload file writes (the read is utf-8-sig)."""
    set_env(monkeypatch, clean_env)
    payload_file = tmp_path / "payload.json"
    payload_file.write_bytes(
        b"\xef\xbb\xbf" + json.dumps(valid_payload()).encode("utf-8")
    )

    exit_code = cli.main(["write", "--payload", str(payload_file)])

    assert exit_code == 0
    family = clean_env / "content" / "generated" / "EdCoPilot.SpeechExtensions.Custom" / "NPC-Phrases.txt"
    assert family.is_file()
    assert "@Greeting" in family.read_text(encoding="utf-8")


def test_write_cli_exit_codes(tmp_path, clean_env, monkeypatch, capsys):
    """CLI exit codes: 0 success, 1 refusal, 2 usage error."""
    # 0 on success, with the payload from a file
    set_env(monkeypatch, clean_env)
    payload_path = Path(write_payload_file(tmp_path, valid_payload()))
    assert cli.main(["write", "--payload", str(payload_path)]) == 0
    capsys.readouterr()

    # 1 on a refusal: unreadable payload file
    assert cli.main(["write", "--payload", str(tmp_path / "missing.json")]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(ln.startswith("error:") for ln in captured.err.splitlines())

    # 1 on a refusal: payload missing a required field
    payload_path.write_text(json.dumps({"blocks": []}), encoding="utf-8")
    assert cli.main(["write", "--payload", str(payload_path)]) == 1
    captured = capsys.readouterr()
    assert any(ln.startswith("error:") for ln in captured.err.splitlines())
    assert "Traceback" not in captured.err

    # 2 on a usage error: argparse owns the missing required flag
    with pytest.raises(SystemExit) as raised:
        cli.main(["write"])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_write_payload_from_stdin(tmp_path, clean_env, monkeypatch, capsys):
    """``--payload -`` reads the payload JSON from stdin."""
    set_env(monkeypatch, clean_env)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(valid_payload())))

    assert cli.main(["write", "--payload", "-"]) == 0
    captured = capsys.readouterr()
    assert captured.out
    family = clean_env / "content" / "generated" / "EdCoPilot.SpeechExtensions.Custom" / "NPC-Phrases.txt"
    assert family.is_file()
    assert "@Greeting" in family.read_text(encoding="utf-8")


def test_write_leaves_the_rules_state_alone(tmp_path, clean_env, monkeypatch):
    """Scoping is intrinsic: write no longer records managed tags, so it
    never writes the rules document — the state dir governs backups only and
    the content root's ``context/npc-phrases/`` folder stays untouched by
    write.
    """
    set_env(monkeypatch, clean_env)
    payload_file = write_payload_file(tmp_path, valid_payload())

    assert cli.main(["write", "--payload", str(payload_file)]) == 0

    rules_file = clean_env / "content" / "context" / "npc-phrases" / "edcopilot-canned-phrases.rules.json"
    assert not rules_file.exists(), "write must not write the rules state"


def test_write_idempotent_second_run(tmp_path):
    """The same payload written twice produces the same managed content."""
    family = tmp_path / "NPC-Phrases.txt"
    payload = valid_payload()

    result1 = write_family(payload, family)
    text1 = family.read_bytes()

    result2 = write_family(payload, family)
    text2 = family.read_bytes()

    assert text1 == text2, "the second write must not grow the file"
    assert result1.blocks_written == result2.blocks_written
    assert result1.preserved_tags == result2.preserved_tags
    # no duplicated blocks and no growing attribution comments
    assert text1.count(b"@Greeting") == 1
    assert text1.count(b"<!-- Prompted-By:") == 1  # one managed block
    assert text1.count(b"<!-- Authored-By:") == 1
    # re-parsing the written file sees exactly the payload's blocks
    from edcph.validate.checks import parse_custom_file

    blocks = parse_custom_file(text1.decode("utf-8"))
    assert [b.tag for b in blocks] == ["Greeting"]
    assert blocks[0].associate_keys == ["Welcome back, Commander"]


# ---------------------------------------------------------------------------
# Inter-block blanks: exactly one between consecutive managed blocks, idempotent
# ---------------------------------------------------------------------------


def test_write_separates_managed_blocks_with_one_blank(tmp_path):
    """Three managed blocks into an empty family file: exactly one blank line
    separates every two consecutive managed blocks.

    The blank sits immediately above each block's ``<!-- Prompted-By:`` line
    (for every block but the first, which opens the file), and no double blank
    ever appears — the family file's inter-block shape is one blank line, not
    zero and not two.
    """
    family = tmp_path / "NPC-Phrases.txt"
    payload = valid_payload()
    payload["blocks"] = [
        {"tag": "Block1", "associate_keys": [], "lines": ["line1"]},
        {"tag": "Block2", "associate_keys": ["key2"], "lines": ["line2"]},
        {"tag": "Block3", "associate_keys": [], "lines": ["line3"]},
    ]

    result = write_family(payload, family)

    assert result.blocks_written == 3
    lines = family.read_text(encoding="utf-8").splitlines()
    prompted = [i for i, ln in enumerate(lines) if ln.startswith("<!-- Prompted-By:")]
    assert len(prompted) == 3, "one attribution pair per managed block"
    # exactly one blank line between consecutive blocks: it sits immediately
    # above each block after the first, and nowhere else
    assert lines.count("") == 2, "one blank per boundary, two boundaries"
    for i in prompted[1:]:
        assert lines[i - 1] == "", "a blank line sits immediately above each block"
        assert lines[i - 2] != "", "exactly one blank line, never two"


def test_write_blank_emission_is_idempotent(tmp_path):
    """write→write→write is byte-stable: blank emission never accumulates.

    The same payload written three times produces byte-identical output, and
    the stable shape carries exactly the boundary blanks — one per boundary,
    no more on each pass.
    """
    family = tmp_path / "NPC-Phrases.txt"
    payload = valid_payload()
    payload["blocks"] = [
        {"tag": "Block1", "associate_keys": [], "lines": ["line1"]},
        {"tag": "Block2", "associate_keys": ["key2"], "lines": ["line2"]},
        {"tag": "Block3", "associate_keys": [], "lines": ["line3"]},
    ]

    write_family(payload, family)
    first = family.read_bytes()
    write_family(payload, family)
    second = family.read_bytes()
    write_family(payload, family)
    third = family.read_bytes()

    assert first == second == third, "the blank shape must be byte-stable"
    lines = second.decode("utf-8").splitlines()
    assert lines.count("") == 2, "still exactly one blank per boundary after three writes"


def test_write_normalises_missing_blanks(tmp_path):
    """A pre-existing family file whose managed blocks run together (no blanks)
    is rewritten with exactly one blank line per boundary."""
    family = tmp_path / "NPC-Phrases.txt"
    family.write_text(
        "@Block1\nline1\n@Block2\nline2\n",
        encoding="utf-8",
    )
    payload = valid_payload()
    payload["blocks"] = [
        {"tag": "Block1", "associate_keys": [], "lines": ["line1"]},
        {"tag": "Block2", "associate_keys": [], "lines": ["line2"]},
    ]

    write_family(payload, family)

    lines = family.read_text(encoding="utf-8").splitlines()
    prompted = [i for i, ln in enumerate(lines) if ln.startswith("<!-- Prompted-By:")]
    assert len(prompted) == 2
    assert lines.count("") == 1, "the missing boundary blank is inserted"
    assert lines[prompted[1] - 1] == "", "exactly one blank above the second block"
    assert lines[prompted[1] - 2] != "", "never two"


def test_push_preserves_unmanaged_blanks_and_normalises_managed_boundaries(tmp_path):
    """The push path: managed boundaries end with exactly one blank line each
    (no doubling), while blanks in UNMANAGED content survive verbatim (RF#2).

    The live file already carries blanks at managed boundaries — one between
    Block1|Block2 and two between Block2|Block3 — plus a blank inside the
    unmanaged user-token region. ``_parse_family_file`` attaches the family
    file's boundary blanks to the renderings as trailing blanks, and ``_rebuild``
    preserves the live file's own boundary blanks; the doubled run must collapse
    back to exactly one, and the unmanaged blank must not be touched.
    """
    family = tmp_path / "NPC-Phrases.txt"
    live = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    state = tmp_path / "state"
    payload = valid_payload()
    payload["blocks"] = [
        {"tag": "Block1", "associate_keys": [], "lines": ["line1"]},
        {"tag": "Block2", "associate_keys": ["key2"], "lines": ["line2"]},
        {"tag": "Block3", "associate_keys": [], "lines": ["line3"]},
    ]

    # the family file carries the writer's single-blank separators
    write_family(payload, family)

    # the live file already has blanks at some managed boundaries (one at
    # Block1|Block2, two at Block2|Block3) and one inside unmanaged content
    live.write_text(
        "<!-- EDCoPilot header -->\n"
        "@UserToken\nuser line 1\n"
        "\n"
        "@UserToken2\nuser line 2\n"
        "<!-- Prompted-By: OLD 1\n"
        "<!-- Authored-By: 🤖 old\n"
        "@Block1\nold block1 line\n"
        "\n"
        "<!-- Prompted-By: OLD 2\n"
        "<!-- Authored-By: 🤖 old\n"
        "@Block2\nold block2 line\n"
        "\n"
        "\n"
        "<!-- Prompted-By: OLD 3\n"
        "<!-- Authored-By: 🤖 old\n"
        "@Block3\nold block3 line\n",
        encoding="utf-8",
    )

    result = push_family(family, live, state)

    assert result.blocks_written == 3
    lines = live.read_text(encoding="utf-8").splitlines()
    # unmanaged content is preserved verbatim, blanks included (RF#2)
    assert lines[0] == "<!-- EDCoPilot header -->"
    assert "@UserToken" in lines and "@UserToken2" in lines
    tok2 = lines.index("@UserToken2")
    assert lines[tok2 - 1] == "", "the unmanaged blank line survives verbatim"
    assert lines[tok2 - 2] == "user line 1"
    # every managed boundary carries exactly one blank line — no doubling
    prompted = [i for i, ln in enumerate(lines) if ln.startswith("<!-- Prompted-By:")]
    assert len(prompted) == 3, "one attribution pair per managed block"
    for i in prompted[1:]:
        assert lines[i - 1] == "", "exactly one blank line above each block"
        assert lines[i - 2] != "", "no doubling at managed boundaries"
    # the old pairs are consumed with their regions; the payload's pairs deploy
    joined = "\n".join(lines)
    assert "OLD 1" not in joined and "OLD 2" not in joined and "OLD 3" not in joined
    assert "test-commander" in joined
    # push→push is byte-stable at the multi-block shape too: the boundary
    # blanks neither grow nor shrink on a second pass
    first_push = live.read_bytes()
    push_family(family, live, state)
    assert live.read_bytes() == first_push, "the second push must not grow the file"