"""Hermetic tests for the validator: structure, counts, ASCII, tokens, CLI.

Every test is hermetic: tmp_path fixtures and monkeypatched environment only,
no real EDCoPilot folders, no network. The pure functions in
``edcph.validate.checks`` are tested directly; the CLI path is tested through
``edcph.cli.main`` with the ``clean_env`` fixture isolating the environment.
"""

from __future__ import annotations

import json

import pytest
from edcph import cli
from edcph.state.rules import Rules
from edcph.validate.checks import (
    WIKI_GLOBAL_TOKENS,
    Block,
    Finding,
    master_builtin_tokens,
    master_token_names,
    parse_custom_file,
    validate_file,
)

RULES_FILE_NAME = "edcopilot-canned-phrases.rules.json"


def rules_with(**kwargs) -> Rules:
    """A Rules with the given fields overridden (defaults otherwise)."""
    return Rules(**kwargs)


def errors(findings, code=None):
    """The error-level findings, optionally filtered by code."""
    return [
        f for f in findings
        if f.level == "error" and (code is None or f.code == code)
    ]


def warnings(findings, code=None):
    """The warning-level findings, optionally filtered by code."""
    return [
        f for f in findings
        if f.level == "warning" and (code is None or f.code == code)
    ]


# ---------------------------------------------------------------------------
# parse_custom_file
# ---------------------------------------------------------------------------


def test_parse_custom_file_blocks():
    """An @Associate run followed by its @tag header groups into one Block."""
    text = "\n".join(
        [
            "@Associate:Greeting=Welcome back, Commander",
            "@Associate:Greeting=Welcome aboard",
            "@Greeting",
            "Welcome back, Commander",
            "Welcome aboard",
        ]
    )
    blocks = parse_custom_file(text)
    assert len(blocks) == 1
    block = blocks[0]
    assert block.tag == "Greeting"
    assert block.associate_keys == ["Welcome back, Commander", "Welcome aboard"]
    assert block.lines == ["Welcome back, Commander", "Welcome aboard"]
    assert block.has_replace is False


def test_parse_custom_file_multiple_blocks():
    """Two @tag headers in one file produce two independent Blocks."""
    text = "@Alpha\nline a1\n\n@Beta\nline b1\n"
    blocks = parse_custom_file(text)
    assert [b.tag for b in blocks] == ["Alpha", "Beta"]
    assert blocks[0].lines == ["line a1"]
    assert blocks[1].lines == ["line b1"]


def test_parse_custom_file_replace_first_line():
    """A REPLACE line as the first content line sets has_replace and is
    excluded from the block's phrase lines."""
    text = "@Gamma\nREPLACE\nphrase one\nphrase two\n"
    blocks = parse_custom_file(text)
    assert len(blocks) == 1
    assert blocks[0].has_replace is True
    assert blocks[0].lines == ["phrase one", "phrase two"]


def test_parse_custom_file_replace_not_first_line():
    """A REPLACE line later in a block is kept in lines (the structure check
    flags its placement); has_replace stays False because it is not first."""
    text = "@Delta\nphrase one\nREPLACE\nphrase two\n"
    blocks = parse_custom_file(text)
    assert len(blocks) == 1
    assert blocks[0].has_replace is False
    assert blocks[0].lines == ["phrase one", "REPLACE", "phrase two"]


def test_parse_custom_file_orphan_associate_run():
    """An @Associate run with no matching @tag header yields a Block with
    empty lines — the structure check flags it as a missing block."""
    text = "@Associate:Orphan=Hello there\n"
    blocks = parse_custom_file(text)
    assert len(blocks) == 1
    assert blocks[0].tag == "Orphan"
    assert blocks[0].associate_keys == ["Hello there"]
    assert blocks[0].lines == []


def test_parse_custom_file_skips_comments_and_blanks():
    """Comment lines and blank lines are not phrase lines."""
    text = "<!-- provenance: x -->\n\n@A\n\nphrase one\n<!-- note -->\nphrase two\n"
    blocks = parse_custom_file(text)
    assert len(blocks) == 1
    assert blocks[0].lines == ["phrase one", "phrase two"]


def test_parse_custom_file_empty_text():
    """An empty file produces no blocks."""
    assert parse_custom_file("") == []


# ---------------------------------------------------------------------------
# validate_file: structure
# ---------------------------------------------------------------------------


def test_validate_structure_missing_block_for_associate():
    """An orphaned @Associate run (no @tag block content) is an error."""
    blocks = parse_custom_file("@Associate:Orphan=Hello there\n")
    findings = validate_file(blocks, rules_with(), set(), set())
    assert errors(findings, "structure")


def test_validate_structure_bad_tag_name():
    """A managed block (it carries an @Associate line) whose tag name does not
    match [A-Za-z0-9_]+ is an error; a foreign bare block's name is not this
    skill's finding (intrinsic scoping)."""
    blocks = [Block(tag="bad-tag!", associate_keys=["phrase"], lines=["hello"], has_replace=False)]
    findings = validate_file(blocks, rules_with(), set(), set())
    assert errors(findings, "structure")


def test_validate_structure_replace_misplaced():
    """A REPLACE line that is not the first line of a MANAGED block (it
    carries an @Associate line) is an error; a foreign bare block's REPLACE
    placement is not this skill's finding (intrinsic scoping)."""
    blocks = [
        Block(tag="Gamma", associate_keys=["phrase"], lines=["p1", "REPLACE", "p2"],
              has_replace=False)
    ]
    findings = validate_file(blocks, rules_with(), set(), set())
    assert errors(findings, "structure")


# ---------------------------------------------------------------------------
# validate_file: counts
# ---------------------------------------------------------------------------


def test_validate_counts_below_target_errors():
    """A tracked block with fewer phrase lines than target_total is an error."""
    blocks = [Block(tag="A", associate_keys=["phrase"], lines=["p1", "p2", "p3"],
                    has_replace=False)]
    findings = validate_file(blocks, rules_with(target_total=5), set(), set())
    assert errors(findings, "counts")


def test_validate_counts_at_target_passes():
    """A block whose phrase-line count meets target_total produces no count
    error."""
    blocks = [Block(tag="A", associate_keys=["phrase"],
                    lines=["p1", "p2", "p3", "p4", "p5"], has_replace=False)]
    findings = validate_file(blocks, rules_with(target_total=5), set(), set())
    assert not errors(findings, "counts")


def test_validate_counts_warns_when_target_unset():
    """Review Focus #5: target_total=None emits exactly one warning, not
    per-block errors."""
    blocks = [
        Block(tag="A", associate_keys=["phrase"], lines=["p1"], has_replace=False),
        Block(tag="B", associate_keys=["phrase"], lines=["p2"], has_replace=False),
    ]
    findings = validate_file(blocks, rules_with(target_total=None), set(), set())
    assert len(warnings(findings, "counts")) == 1
    assert not errors(findings)


# ---------------------------------------------------------------------------
# validate_file: counts against per-family target overrides
# ---------------------------------------------------------------------------


def cruise_block(tag="CruiseLinerSCPatrol", lines=3) -> Block:
    """A tracked block (one ``@Associate`` key) with ``lines`` phrase lines."""
    return Block(tag=tag, associate_keys=["phrase"], lines=[f"p{i}" for i in range(lines)],
                 has_replace=False)


def test_validate_counts_use_the_override_for_a_matching_tag():
    """A tag below its family's override count errors, naming the pattern."""
    rules = rules_with(target_total=5,
                       target_overrides=[{"pattern": "Cruise*", "count": 50}])
    findings = validate_file([cruise_block(lines=3)], rules, set(), set())
    count_errors = errors(findings, "counts")
    assert len(count_errors) == 1
    assert "CruiseLinerSCPatrol" in count_errors[0].message
    assert "50" in count_errors[0].message, "the effective count must be named"
    assert "Cruise*" in count_errors[0].message, "the matched pattern must be named"


def test_validate_counts_override_at_or_above_the_count_is_clean():
    """A tag meeting its override count produces no count finding."""
    rules = rules_with(target_total=5,
                       target_overrides=[{"pattern": "Cruise*", "count": 3}])
    findings = validate_file([cruise_block(lines=3)], rules, set(), set())
    assert not errors(findings, "counts")
    assert not warnings(findings, "counts")


def test_validate_counts_first_matching_override_wins():
    """Precedence is the list order: the first matching pattern decides."""
    rules = rules_with(
        target_total=5,
        target_overrides=[
            {"pattern": "Cruise*", "count": 50},
            {"pattern": "CruiseLinerSC*", "count": 1},
        ],
    )
    findings = validate_file([cruise_block(lines=3)], rules, set(), set())
    count_errors = errors(findings, "counts")
    assert len(count_errors) == 1
    assert "50" in count_errors[0].message
    assert "Cruise*" in count_errors[0].message


def test_validate_counts_matching_is_case_insensitive():
    """A lowercase pattern still matches the tag's mixed case."""
    rules = rules_with(target_total=5,
                       target_overrides=[{"pattern": "cruiselinerscpatrol*",
                                          "count": 50}])
    findings = validate_file([cruise_block(lines=3)], rules, set(), set())
    assert len(errors(findings, "counts")) == 1


def test_validate_counts_warning_only_without_default_and_overrides():
    """The one-warning case fires only when BOTH are absent."""
    # Default set, no overrides: today's behaviour, no warning.
    assert not warnings(
        validate_file([cruise_block(lines=1)], rules_with(target_total=5),
                      set(), set()),
        "counts",
    )
    # Default null, no overrides: exactly one warning, as before.
    findings = validate_file([cruise_block(lines=1)],
                            rules_with(target_total=None), set(), set())
    assert len(warnings(findings, "counts")) == 1
    assert not errors(findings)
    # Default null WITH overrides: no warning — something is being checked.
    findings = validate_file(
        [cruise_block(lines=1)],
        rules_with(target_total=None,
                   target_overrides=[{"pattern": "Cruise*", "count": 5}]),
        set(), set(),
    )
    assert not warnings(findings, "counts")
    assert len(errors(findings, "counts")) == 1


def test_validate_counts_null_default_checks_only_overridden_families():
    """With a null default, unmatched tags are not count-checked at all."""
    rules = rules_with(
        target_total=None,
        target_overrides=[{"pattern": "Cruise*", "count": 5}],
    )
    blocks = [cruise_block("CruiseLinerSCPatrol", lines=1),
              cruise_block("DockingChatter", lines=1)]
    findings = validate_file(blocks, rules, set(), set())
    count_errors = errors(findings, "counts")
    assert len(count_errors) == 1
    assert "CruiseLinerSCPatrol" in count_errors[0].message


def test_validate_counts_fallback_message_unchanged_without_overrides():
    """A file with no overrides keeps the pre-1.1 finding message byte for byte."""
    rules = rules_with(target_total=5)
    findings = validate_file([cruise_block("A", lines=1)], rules, set(), set())
    count_errors = errors(findings, "counts")
    assert len(count_errors) == 1
    assert count_errors[0].message == (
        "tag 'A' has 1 phrase lines, target_total is 5"
    )


def test_validate_counts_scoped_to_associate_lines_with_overrides():
    """Intrinsic scoping survives: foreign and bare-header blocks are still
    not counted, and the override pattern applies to tracked blocks only."""
    rules = rules_with(
        target_total=5,
        target_overrides=[{"pattern": "*", "count": 50}],
    )
    blocks = [
        cruise_block("Managed", lines=3),
        Block(tag="Foreign", associate_keys=[], lines=["f1"], has_replace=False),
        Block(tag="Bare", associate_keys=[], lines=["a", "b"],
              has_replace=False),
    ]
    findings = validate_file(blocks, rules, set(), set())
    count_errors = errors(findings, "counts")
    assert len(count_errors) == 1
    assert "Managed" in count_errors[0].message


def test_validate_counts_ignores_blocks_without_associate_lines():
    """Intrinsic scoping: a bare @tag block with no @Associate lines is out
    of scope for the count check, however far it is below the target."""
    rules = rules_with(
        target_total=5,
        target_overrides=[{"pattern": "Cruise*", "count": 50}],
    )
    blocks = [cruise_block("CruiseA", lines=1), cruise_block("CruiseB", lines=1),
              Block(tag="Other", associate_keys=[], lines=["o1"],
                    has_replace=False)]
    findings = validate_file(blocks, rules, set(), set())
    # The two tracked Cruise tags fail their override; the unscoped "Other"
    # block (1 line against a default of 5) is not count-checked at all.
    assert len(errors(findings, "counts")) == 2


def test_validate_cli_counts_per_family_override(clean_env, monkeypatch, capsys):
    """End to end: the rules file's overrides drive the CLI's count check."""
    root = clean_env / "edcopilot"
    content = clean_env / "content"
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    # The Cruise block carries an @Associate line, so intrinsic scoping puts
    # it in scope for the count check; the bare Docking block stays out.
    write_custom(
        clean_env,
        monkeypatch,
        "@Associate:CruiseLinerSCPatrolAlpha=Welcome back, Commander\n"
        "@CruiseLinerSCPatrolAlpha\n"
        + "\n".join(f"c{i}" for i in range(5))
        + "\n@DockingChatter\n"
        + "\n".join(f"d{i}" for i in range(5))
        + "\n",
    )

    # Default 5 alone: the tracked block meets it, so validation is clean.
    assert cli.main(["rules", "set", "target_total", "5"]) == 0
    assert cli.main(["validate", "--live"]) == 0

    # An override raises the Cruise family's bar: now one error, naming the
    # pattern that supplied it.
    assert cli.main(["rules", "target-add", "CruiseLinerSCPatrol*", "50"]) == 0
    assert cli.main(["validate", "--live"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "CruiseLinerSCPatrol*" in captured.err
    assert "50" in captured.err

    # Removing the override restores the clean run.
    assert cli.main(["rules", "target-remove", "CruiseLinerSCPatrol*"]) == 0
    assert cli.main(["validate", "--live"]) == 0


# ---------------------------------------------------------------------------
# validate_file: ascii
# ---------------------------------------------------------------------------


def test_validate_ascii_error_on_non_ascii_managed_line():
    """A non-ASCII phrase line in a tracked block (it carries an @Associate
    line) is an error."""
    blocks = [Block(tag="A", associate_keys=["phrase"], lines=["héllo"],
                    has_replace=False)]
    findings = validate_file(blocks, rules_with(), set(), set())
    assert errors(findings, "ascii")


def test_validate_ignores_non_ascii_in_preserved_content():
    """Non-ASCII before the first header is preserved content: the parser
    never puts it in a Block's lines, so no ascii finding is produced."""
    text = "héllo preamble preserved\n@A\nascii line\n"
    blocks = parse_custom_file(text)
    findings = validate_file(blocks, rules_with(), set(), set())
    assert not errors(findings, "ascii")


# ---------------------------------------------------------------------------
# validate_file: token resolution
# ---------------------------------------------------------------------------


def test_validate_token_resolves_via_master():
    """A <token> in a managed line resolves when the master file defines it."""
    blocks = [Block(tag="A", associate_keys=["phrase"], lines=["<MyToken> hello"],
                    has_replace=False)]
    findings = validate_file(blocks, rules_with(), {"MyToken"}, set())
    assert not errors(findings, "tokens")


def test_validate_token_resolves_via_custom_tag():
    """A <token> resolves when it names a tag in the custom file."""
    blocks = [Block(tag="A", associate_keys=["phrase"], lines=["<Other> hello"],
                    has_replace=False)]
    findings = validate_file(blocks, rules_with(), set(), {"Other"})
    assert not errors(findings, "tokens")


def test_validate_token_resolving_only_via_pool_is_now_unresolvable():
    """1.1.0 descope: token resolution is flat — a master-file token, a
    custom-file tag, or a wiki-documented global token, nothing else. A
    ``<token>`` that only the old pool mechanism could resolve is now
    unresolvable (error with a master inventory present)."""
    blocks = [Block(tag="A", associate_keys=["phrase"], lines=["<Somewhere> hello"],
                    has_replace=False)]
    findings = validate_file(blocks, rules_with(), {"SomeToken"}, set())
    assert errors(findings, "tokens")


def test_validate_unresolvable_token_errors():
    """A <token> that resolves to nothing is an error (master inventory
    present to check against)."""
    blocks = [Block(tag="A", associate_keys=["phrase"], lines=["<NoSuch> hello"],
                    has_replace=False)]
    findings = validate_file(blocks, rules_with(), {"SomeToken"}, set())
    assert errors(findings, "tokens")


# ---------------------------------------------------------------------------
# Wiki-documented global tokens (WIKI_GLOBAL_TOKENS)
# ---------------------------------------------------------------------------

# Drift pin: the 18 tokens EDCoPilot documents on its wiki page
# speech_extensions_tokens (fetched 2026-12-23). Casing is part of the pin —
# the validator matches the documented casing exactly.
_EXPECTED_WIKI_GLOBAL_TOKENS = frozenset({
    "Commander",
    "Nice",
    "cmdrname",
    "cmdraddress",
    "myshipname",
    "fuellevels",
    "starsystem",
    "randomstarsystem",
    "stationname",
    "fcCaptain",
    "shipAIName",
    "mycallsign",
    "callsign",
    "othercallsign",
    "flightnum",
    "shipCorporation",
    "shipCorpShipType",
    "localdestination",
})


def test_wiki_global_tokens_pins_documented_set():
    """WIKI_GLOBAL_TOKENS is exactly EDCoPilot's 18 documented global tokens
    — no additions, no removals, no casing drift."""
    assert WIKI_GLOBAL_TOKENS == _EXPECTED_WIKI_GLOBAL_TOKENS


@pytest.mark.parametrize("token", sorted(_EXPECTED_WIKI_GLOBAL_TOKENS))
def test_validate_wiki_global_token_resolves_with_nonempty_master(token):
    """Every wiki-documented global token resolves even when the master
    inventory is non-empty and does not contain it — the master-file
    derivation cannot see <mycallsign> or <shipCorporation> (the real master
    file never uses them), yet EDCoPilot core resolves them at speak time."""
    blocks = [Block(tag="A", associate_keys=["phrase"], lines=[f"<{token}> hello"],
                    has_replace=False)]
    findings = validate_file(blocks, rules_with(), {"SomeToken"}, set())
    assert not errors(findings, "tokens")


def test_validate_unknown_token_still_errors_with_nonempty_master():
    """The wiki source does not make everything resolve: an unknown token is
    still an error when the master inventory is non-empty."""
    blocks = [Block(tag="A", associate_keys=["phrase"],
                    lines=["<TotallyMadeUp> hello"], has_replace=False)]
    findings = validate_file(blocks, rules_with(), {"SomeToken"}, set())
    assert errors(findings, "tokens")


def test_validate_master_missing_warns_unknown_but_never_wiki_tokens():
    """Review Focus #6 still holds with an empty master inventory: an
    unresolvable token degrades to a warning, and wiki-documented global
    tokens produce no finding regardless of inventory state."""
    blocks = [
        Block(tag="A", associate_keys=["phrase"], lines=["<TotallyMadeUp> hello"],
              has_replace=False),
        Block(tag="B", associate_keys=["phrase"], lines=["<mycallsign> hello"],
              has_replace=False),
    ]
    findings = validate_file(blocks, rules_with(), set(), set())
    assert not errors(findings, "tokens")
    token_warnings = warnings(findings, "tokens")
    assert len(token_warnings) == 1
    assert "TotallyMadeUp" in token_warnings[0].message


# ---------------------------------------------------------------------------
# validate_file: master missing degrades to warning
# ---------------------------------------------------------------------------


def test_validate_master_missing_degrades_to_warning():
    """Review Focus #6: with an empty master inventory, an unresolvable token
    cannot be distinguished from 'no inventory to check against' — warn,
    don't error."""
    blocks = [Block(tag="A", associate_keys=["phrase"], lines=["<Unknown> hello"],
                    has_replace=False)]
    findings = validate_file(blocks, rules_with(), set(), set())
    assert not errors(findings, "tokens")
    assert warnings(findings, "tokens")


# ---------------------------------------------------------------------------
# master_token_names
# ---------------------------------------------------------------------------


def test_master_token_names_empty_for_missing_file(tmp_path):
    """Review Focus #6: a missing master file yields an empty inventory."""
    assert master_token_names(tmp_path / "no-such-file.txt") == set()


def test_master_token_names_extracts_tags(tmp_path):
    """The master file's @tag headers yield the token inventory."""
    path = tmp_path / "EDCoPilot.SpeechExtensions.txt"
    path.write_text("@hungry\n<intensifier> hungry\n@somewhere\nplace\n",
                    encoding="utf-8")
    assert master_token_names(path) == {"hungry", "somewhere"}


def test_master_token_names_reads_bom_master(tmp_path):
    """A BOM'd master file still yields its first tag: the BOM is not
    whitespace, so a plain utf-8 read would hide "@hungry" behind U+FEFF."""
    path = tmp_path / "EDCoPilot.SpeechExtensions.txt"
    path.write_bytes("\ufeff@hungry\nplace\n".encode("utf-8"))
    assert master_token_names(path) == {"hungry"}


def test_master_token_names_invalid_utf8_degrades_to_empty(tmp_path):
    """Invalid UTF-8 in the master file degrades to the empty inventory —
    the same warning-level behaviour as a missing master (ruling 4), never
    a traceback."""
    path = tmp_path / "EDCoPilot.SpeechExtensions.txt"
    path.write_bytes(b"@hungry\n\xff\xfe not valid utf-8\n")
    assert master_token_names(path) == set()


def test_master_token_names_skips_associate_lines(tmp_path):
    """@Associate lines in the master file are mappings, not token
    definitions; their tag names stay out of the inventory."""
    path = tmp_path / "EDCoPilot.SpeechExtensions.txt"
    path.write_text("@hungry\nplace\n@Associate:Greeting=Hello\n",
                    encoding="utf-8")
    assert master_token_names(path) == {"hungry"}


# ---------------------------------------------------------------------------
# CLI: validate
# ---------------------------------------------------------------------------


def write_custom(clean_env, monkeypatch, text, encoding="utf-8"):
    """Write a synthetic custom file under a tmp EDCoPilot root and point the
    env at it; return the root."""
    root = clean_env / "edcopilot"
    custom_dir = root / "User custom files"
    custom_dir.mkdir(parents=True)
    path = custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt"
    path.write_bytes(text.encode(encoding) if isinstance(text, str) else text)
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    return root


def write_generated(clean_env, monkeypatch, text, encoding="utf-8"):
    """Write a synthetic generated family file under a tmp content root and
    point the env at it; return the content root.

    The v2 layout: ``validate``'s default target is the generated family
    file (``<content_root>/generated/EdCoPilot.SpeechExtensions.Custom/
    NPC-Phrases.txt``); ``--live`` validates the live custom file instead.
    """
    content = clean_env / "content"
    generated_dir = (
        content / "generated" / "EdCoPilot.SpeechExtensions.Custom"
    )
    generated_dir.mkdir(parents=True)
    path = generated_dir / "NPC-Phrases.txt"
    path.write_bytes(text.encode(encoding) if isinstance(text, str) else text)
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    return content


def test_validate_cli_clean_exits_0(clean_env, monkeypatch, capsys):
    """A well-formed custom file with no rules validates clean (exit 0)."""
    write_custom(clean_env, monkeypatch,
                 "@Associate:Greeting=Welcome back, Commander\n"
                 "@Greeting\nWelcome back, Commander\n")
    assert cli.main(["validate", "--live"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""


def test_validate_cli_errors_exit_1(clean_env, monkeypatch, capsys):
    """An error-level finding (bad tag name) exits 1; findings print to
    stderr, stdout stays empty. The bad-tag block carries an @Associate line,
    so intrinsic scoping puts it in scope; a foreign bare block would not be
    flagged at all."""
    write_custom(clean_env, monkeypatch,
                 "@Associate:Bad-Tag!=hello\n@Bad-Tag!\nhello\n")
    assert cli.main(["validate", "--live"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err


def test_validate_cli_warnings_alone_exit_0(clean_env, monkeypatch, capsys):
    """Warnings alone do not fail the exit code (ruling 7)."""
    # No rules file → target_total=None → one count warning, no errors.
    write_custom(clean_env, monkeypatch, "@A\nhello\n")
    assert cli.main(["validate", "--live"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "warning:" in captured.err


def test_validate_cli_bom_is_tolerated(clean_env, monkeypatch, capsys):
    """F-4 ruling: every read is utf-8-sig, so a BOM is tolerated, not a finding.

    A BOM'd custom file validates on its content alone; the old
    BOM-is-error behaviour (Review Focus #3, superseded by the F-4 ruling)
    is gone.
    """
    write_custom(clean_env, monkeypatch, "\ufeff@A\nhello\n".encode("utf-8"))
    assert cli.main(["validate", "--live"]) == 0
    captured = capsys.readouterr()
    assert "error:" not in captured.err


def test_validate_cli_missing_custom_file(clean_env, monkeypatch, capsys):
    """A missing custom file is a valid empty validation (exit 0), not a
    crash."""
    root = clean_env / "edcopilot"
    root.mkdir()
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    assert cli.main(["validate", "--live"]) == 0


def test_validate_cli_usage_error_exits_2(clean_env, capsys):
    """A usage error (unknown flag) exits 2: argparse's message on stderr,
    nothing on stdout."""
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["validate", "--no-such-flag"])
    assert excinfo.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_validate_cli_custom_file_tags_resolve_cross_block_tokens(
    clean_env, monkeypatch, capsys
):
    """Ruling 8: cmd_validate computes custom_file_tags from the parse, so a
    <token> in one block's line that names another block's tag resolves.

    A regression that dropped the set (e.g. hardcoding set()) would surface
    as a token finding on stderr — the assertion below is what pins it.
    """
    write_custom(clean_env, monkeypatch,
                 "@Associate:A=k\n@A\n<OtherTag> hello\n@OtherTag\nplain line\n")
    assert cli.main(["validate", "--live"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "<OtherTag>" not in captured.err


def test_validate_cli_corrupt_rules_is_diagnosed_not_silent(
    clean_env, monkeypatch, capsys
):
    """A corrupt rules file is diagnosed on stderr; the exit stays 1.

    (Superseded from ``test_validate_cli_bom_finding_survives_corrupt_rules``
    by the F-4 ruling: every read is now utf-8-sig, so the BOM'd custom file
    here is tolerated — the surviving invariant is that the rules-load refusal
    is never silently dropped.)"""
    root = clean_env / "edcopilot"
    custom_dir = root / "User custom files"
    custom_dir.mkdir(parents=True)
    (custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt").write_bytes(
        "\ufeff@A\nhello\n".encode("utf-8")
    )
    content = clean_env / "content"
    (content / "context" / "npc-phrases").mkdir(parents=True)
    (content / "context" / "npc-phrases" / RULES_FILE_NAME).write_text(
        "{not json at all", encoding="utf-8"
    )
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    assert cli.main(["validate", "--live"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "corrupt rules file" in captured.err


def test_validate_cli_invalid_utf8_is_error(clean_env, monkeypatch, capsys):
    """The encoding check covers "the file is UTF-8": bytes that are not
    valid UTF-8 are an error-level finding (exit 1)."""
    root = clean_env / "edcopilot"
    custom_dir = root / "User custom files"
    custom_dir.mkdir(parents=True)
    (custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt").write_bytes(
        b"@A\n\xff\xfe not valid utf-8\n"
    )
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    assert cli.main(["validate", "--live"]) == 1
    captured = capsys.readouterr()
    assert "error:" in captured.err


# ---------------------------------------------------------------------------
# F-2: inline <!-- comments on @ header lines
# ---------------------------------------------------------------------------


def test_parse_custom_file_strips_inline_comments():
    """An inline <!-- comment on a header line must not pollute the tag name.

    The real master file carries inline comments on hundreds of header lines;
    the parser extracts the tag name before the comment marker.
    """
    text = "@Greeting <!-- a note -->\nWelcome back, Commander\n"
    blocks = parse_custom_file(text)
    assert len(blocks) == 1
    assert blocks[0].tag == "Greeting"
    assert blocks[0].lines == ["Welcome back, Commander"]


def test_master_token_names_strips_inline_comments(tmp_path):
    """master_token_names extracts the tag before an inline <!-- comment."""
    path = tmp_path / "EDCoPilot.SpeechExtensions.txt"
    path.write_text("@hungry <!-- a note -->\n<intensifier> hungry\n",
                    encoding="utf-8")
    assert master_token_names(path) == {"hungry"}


# ---------------------------------------------------------------------------
# F-3: built-in tokens derived from the master file's content
# ---------------------------------------------------------------------------


def test_master_builtin_tokens_from_content(tmp_path):
    """Tokens the master content uses without defining are built-ins."""
    path = tmp_path / "EDCoPilot.SpeechExtensions.txt"
    path.write_text(
        "@hungry\n<intensifier> hungry <Commander>\n@somewhere\nplace\n",
        encoding="utf-8",
    )
    # <Commander> is referenced but never defined -> built-in; <intensifier>
    # is referenced and... also never defined as a tag here, so it too is a
    # built-in. The defined tags (hungry, somewhere) are not.
    assert master_builtin_tokens(path) == {"intensifier", "Commander"}


def test_master_builtin_tokens_empty_for_missing_file(tmp_path):
    assert master_builtin_tokens(tmp_path / "no-such-file.txt") == set()


def test_master_builtin_tokens_strips_inline_comments(tmp_path):
    """A token inside an inline <!-- comment does not become a built-in."""
    path = tmp_path / "EDCoPilot.SpeechExtensions.txt"
    path.write_text("@hungry\n<!-- <Commented> note -->\nreal <Live>\n",
                    encoding="utf-8")
    assert master_builtin_tokens(path) == {"Live"}


def test_validate_cli_builtin_tokens_resolve(clean_env, monkeypatch, capsys):
    """F-3: a token the master content uses but never defines resolves."""
    root = clean_env / "edcopilot"
    working = root / "working"
    working.mkdir(parents=True)
    (working / "EDCoPilot.SpeechExtensions.txt").write_text(
        "@hungry\n<Commander> is hungry\n", encoding="utf-8"
    )
    custom_dir = root / "User custom files"
    custom_dir.mkdir(parents=True)
    (custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt").write_text(
        "@Associate:Greeting=k\n@Greeting\n<Commander> welcome back\n", encoding="utf-8"
    )
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    assert cli.main(["validate", "--live"]) == 0


def test_validate_cli_token_defined_nowhere_still_errors(clean_env, monkeypatch, capsys):
    """F-3: a token defined nowhere (not master content, not a master tag,
    not a custom-file tag, not a wiki-documented global) still errors even
    when the master file supplies built-ins."""
    root = clean_env / "edcopilot"
    working = root / "working"
    working.mkdir(parents=True)
    (working / "EDCoPilot.SpeechExtensions.txt").write_text(
        "@hungry\n<Commander> is hungry\n", encoding="utf-8"
    )
    custom_dir = root / "User custom files"
    custom_dir.mkdir(parents=True)
    (custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt").write_text(
        "@Associate:Greeting=k\n@Greeting\n<NowhereDefined> welcome back\n", encoding="utf-8"
    )
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    assert cli.main(["validate", "--live"]) == 1


# ---------------------------------------------------------------------------
# 1.1.0: intrinsic @Associate scoping of counts and ascii
# ---------------------------------------------------------------------------


def test_validate_counts_scopes_to_blocks_with_associate_lines():
    """A block is count-checked iff it carries ≥1 @Associate line; a bare
    @tag header (the shape the descoped pool blocks had) is out of scope."""
    rules = rules_with(target_total=5)
    blocks = [
        Block(tag="Managed", associate_keys=["phrase"], lines=["p1", "p2"],
              has_replace=False),
        Block(tag="Foreign", associate_keys=[], lines=["f1"],
              has_replace=False),
        Block(tag="Bare", associate_keys=[], lines=["a", "b"],
              has_replace=False),
    ]
    findings = validate_file(blocks, rules, set(), set())
    # Only the tracked block's shortfall errors; the foreign block (1 line)
    # and the bare block (2 lines, no @Associate lines) are not.
    count_errors = errors(findings, "counts")
    assert len(count_errors) == 1
    assert "Managed" in count_errors[0].message


def test_validate_ascii_scopes_to_blocks_with_associate_lines():
    """Foreign non-ASCII content (no @Associate lines) is not checked."""
    rules = rules_with()
    blocks = [
        Block(tag="Managed", associate_keys=["phrase"], lines=["héllo"],
              has_replace=False),
        Block(tag="Foreign", associate_keys=[], lines=["héllo"],
              has_replace=False),
    ]
    findings = validate_file(blocks, rules, set(), set())
    ascii_errors = errors(findings, "ascii")
    assert len(ascii_errors) == 1
    assert "Managed" in ascii_errors[0].message


# ---------------------------------------------------------------------------
# 1.1.0: intrinsic @Associate scoping of structure and token resolution
# ---------------------------------------------------------------------------


def test_validate_structure_and_tokens_scope_to_blocks_with_associate_lines():
    """Owner ruling: every check the validator runs is intrinsically scoped —
    a block is checked only when it carries ≥1 @Associate line. A sibling
    block (bare @tag header, NO @Associate lines) carrying an invalid tag
    name, an unresolvable token, and a misplaced REPLACE line — the shape
    foreign sibling-skill content has — produces ZERO findings of any kind;
    the same defects inside a managed block still produce findings."""
    rules = rules_with(target_total=5)
    defects = ["<Nowhere> hello", "REPLACE", "extra"]
    sibling = Block(tag="bad-tag!", associate_keys=[], lines=list(defects),
                    has_replace=False)
    # The sibling block is invisible: not structure-, count-, ascii-, or
    # token-checked. (target_total is set, so the one-warning case cannot
    # stand in for real findings — there are simply none.)
    assert validate_file([sibling], rules, {"SomeToken"}, set()) == []

    managed = Block(tag="bad-tag!", associate_keys=["phrase"], lines=list(defects),
                    has_replace=False)
    findings = validate_file([managed], rules, {"SomeToken"}, set())
    # The managed block's identical defects are all this skill's findings:
    # invalid tag name + misplaced REPLACE (structure), unresolvable token
    # (tokens), and the count shortfall (counts).
    assert len(errors(findings, "structure")) == 2
    assert len(errors(findings, "tokens")) == 1
    assert len(errors(findings, "counts")) == 1


def test_validate_cli_ignores_sibling_block_defects(clean_env, monkeypatch, capsys):
    """End to end: the live shape of the owner ruling — a foreign sibling
    block (bare @tag header, no @Associate lines) carrying an invalid tag
    name, an unresolvable token, and a misplaced REPLACE line never reaches
    stderr, while this skill's managed block validates clean."""
    root = write_custom(clean_env, monkeypatch,
                        "@Associate:Greeting=Welcome back, Commander\n"
                        "@Greeting\n"
                        + "\n".join(f"g{i}" for i in range(5)) + "\n"
                        "@bad-tag!\n<Nowhere> hello\nREPLACE\nextra\n")
    # A master inventory exists, so an unresolvable token WOULD be an error if
    # the sibling block were in scope; it is not, and the managed block is
    # clean, so nothing prints at all.
    working = root / "working"
    working.mkdir()
    (working / "EDCoPilot.SpeechExtensions.txt").write_text(
        "@hungry\n<intensifier> hungry\n", encoding="utf-8"
    )
    assert cli.main(["rules", "set", "target_total", "5"]) == 0
    assert cli.main(["validate", "--live"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_write_then_validate_loop_is_clean(clean_env, monkeypatch, capsys):
    """F-1: the documented write→validate→fix→repeat loop terminates. A
    write with a tracked block at the target count validates clean (exit 0).

    The v2 loop: ``write`` renders the payload into the generated family
    file (the default validate target), and the rules state stays untouched
    — scoping is intrinsic (a tag is tracked iff the file carries
    ``@Associate:`` lines for it).
    """
    root = clean_env / "edcopilot"
    state = clean_env / "state"
    content = clean_env / "content"
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    monkeypatch.setenv("EDCPH_STATE_DIR", str(state))
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))

    assert cli.main(["rules", "set", "target_total", "5"]) == 0

    payload = {
        "blocks": [
            {
                "tag": "Greeting",
                "associate_keys": ["Welcome back, Commander"],
                "lines": ["line 1", "line 2", "line 3", "line 4", "line 5"],
            }
        ],
        "provenance": {
            "generator": "test", "version": "1.0.0", "prompted_by": "x",
            "model": "lmstudio/qwen/qwen4-35b-a3b", "thinking_level": "medium",
            "timestamp": "2026-12-21T00:00:00Z",
        },
    }
    payload_path = clean_env / "payload.json"
    payload_path.write_text(json.dumps(payload), encoding="utf-8")
    assert cli.main(["write", "--payload", str(payload_path)]) == 0

    # The write no longer records managed tags: scoping is intrinsic (a
    # tag is tracked iff the generated family file carries @Associate lines
    # for it), so the persisted rules document carries no managed_tags key...
    rules_file = content / "context" / "npc-phrases" / RULES_FILE_NAME
    assert "managed_tags" not in json.loads(rules_file.read_text(encoding="utf-8"))
    # ...and validate (default target: the generated family file) is clean:
    # the tracked block meets the target.
    assert cli.main(["validate"]) == 0


def test_validate_cli_default_target_is_the_generated_family_file(
    clean_env, monkeypatch, capsys
):
    """The v2 retarget: ``validate`` checks the generated family file by
    default; ``--live`` checks the live custom file.

    A defect in the live file is invisible to the default target and
    surfaces under ``--live``; a defect in the generated family file is
    what the default target reports.
    """
    root = clean_env / "edcopilot"
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))

    # Nothing on disk: both targets are valid empty validations (exit 0).
    assert cli.main(["validate"]) == 0
    assert cli.main(["validate", "--live"]) == 0

    # A clean generated family file validates on its own content; the live
    # file is still missing, so --live is clean too.
    content = write_generated(clean_env, monkeypatch,
                               "@Associate:Greeting=Welcome back, Commander\n"
                               "@Greeting\nWelcome back, Commander\n")
    assert cli.main(["validate"]) == 0
    assert cli.main(["validate", "--live"]) == 0

    # A defect in the live file: the default target ignores it, --live flags it.
    custom_dir = root / "User custom files"
    custom_dir.mkdir(parents=True)
    (custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt").write_text(
        "@Associate:Bad-Tag!=hello\n@Bad-Tag!\nhello\n", encoding="utf-8"
    )
    assert cli.main(["validate"]) == 0, "the default target ignores the live file"
    assert cli.main(["validate", "--live"]) == 1

    # A defect in the generated family file: the default target flags it.
    generated = (
        content / "generated" / "EdCoPilot.SpeechExtensions.Custom"
        / "NPC-Phrases.txt"
    )
    generated.write_text("@Associate:Bad-Tag!=hello\n@Bad-Tag!\nhello\n",
                        encoding="utf-8")
    assert cli.main(["validate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
