"""Hermetic tests for the space-chatter validation engine and validate CLI.

:func:`edcsc.validate.checks.validate_content` is pure: it takes the file's
text, the rules, the master token inventory and the manifest, and returns
:class:`Finding` values with the exact codes and messages the CLI prints.
The CLI tests pin the rules/manifest/family/live files under ``tmp_path`` via
``EDCSC_CONTENT_ROOT`` and ``EDCSC_EDCOPILOT_ROOT``, so no real EDCoPilot
folder is ever touched.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from edcsc import cli
from edcsc.state.manifest import (
    Manifest,
    ManifestBlock,
    block_fingerprint,
    save_manifest,
)
from edcsc.state.rules import Rules, Theme, save_rules
from edcsc.validate.checks import Finding, validate_content

# Two valid dialogue lines: allowed condition, wiki tokens, no banned terms.
CLEAN_LINES = [
    "[<ship1>] (not-station) Requesting docking clearance, <cmdrname>.",
    "[<stationname>] (not-station) Cleared for pad three, <stationname>.",
]


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------


def make_rules(
    *,
    total: int | None = 1,
    min_turns: int = 2,
    max_turns: int = 3,
    themes: list[Theme] | None = None,
    **overrides,
) -> Rules:
    """A valid minimal rules object, overridable per test."""
    if themes is None:
        themes = [Theme("a", "Theme a", count=1)]
    return Rules(
        total_conversations=total,
        min_turns=min_turns,
        max_turns=max_turns,
        themes=list(themes),
        **overrides,
    )


def make_block(speaker_lines: list[str]) -> str:
    """One comment-free conversation block."""
    lines: list[str] = ["[example]"]
    lines.extend(speaker_lines)
    lines.append("[\\example]")
    return "\n".join(lines)


def make_text(*blocks: str) -> str:
    """Join blocks with one blank line."""
    return "\n\n".join(blocks) + "\n"


def replace_forbidden_message(line_number: int) -> str:
    return (
        f"REPLACE is not valid in Space Chatter files at line {line_number} "
        "(EDCoPilot has no replace keyword for Space Chatter); remove the line"
    )


def synced_manifest(*entries: tuple[str, list[str]]) -> Manifest:
    """A manifest whose fingerprints match the given ``(theme, lines)``."""
    return Manifest(
        blocks=[
            ManifestBlock(theme=theme, fingerprint=block_fingerprint(lines))
            for theme, lines in entries
        ]
    )


def clean_rules() -> Rules:
    return make_rules()


def clean_text() -> str:
    return make_text(make_block(CLEAN_LINES))


def clean_manifest() -> Manifest:
    return synced_manifest(("a", CLEAN_LINES))


def run(
    text: str,
    rules: Rules,
    *,
    manifest: Manifest | None = None,
    master_tokens=(),
    master_present: bool = True,
    live: bool = False,
) -> list[Finding]:
    return validate_content(
        text,
        rules,
        master_tokens=set(master_tokens),
        master_present=master_present,
        manifest=manifest,
        live=live,
    )


def by_code(findings: list[Finding], code: str) -> list[Finding]:
    return [finding for finding in findings if finding.code == code]


def codes(findings: list[Finding]) -> list[str]:
    return [finding.code for finding in findings]


def one_line_findings(
    message: str,
    *,
    banned_words=(),
    canon_as_reality: bool = True,
) -> list[Finding]:
    """Findings for a valid one-line block whose dialogue line is line 2."""
    line = f"[<ship1>] {message}"
    text = make_text(make_block([line]))
    rules = make_rules(
        min_turns=1,
        max_turns=3,
        banned_words=list(banned_words),
        canon_as_reality=canon_as_reality,
    )
    manifest = synced_manifest(("a", [line]))
    return run(text, rules, manifest=manifest, master_tokens=set())


# ---------------------------------------------------------------------------
# Clean content
# ---------------------------------------------------------------------------


def test_clean_generated_file_has_no_findings():
    assert "<!--" not in clean_text()
    findings = run(
        clean_text(),
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert findings == []


def test_clean_live_file_with_manifest_has_no_findings():
    findings = run(
        clean_text(),
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
        live=True,
    )

    assert findings == []


# ---------------------------------------------------------------------------
# Clean file start and the forbidden REPLACE keyword
# ---------------------------------------------------------------------------


def test_clean_file_starts_with_example_block_and_has_no_replace():
    text = clean_text()
    assert text.splitlines()[0] == "[example]"
    assert "REPLACE" not in text
    findings = run(
        text,
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert findings == []


def test_replace_line_at_line_one_reports_replace_forbidden():
    text = "REPLACE\n" + clean_text()
    findings = run(
        text,
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert findings == [
        Finding(
            "error",
            "replace_forbidden",
            replace_forbidden_message(1),
        )
    ]


def test_replace_line_later_reports_its_line_number():
    text = "\nREPLACE\n" + make_block(CLEAN_LINES) + "\n"
    findings = run(
        text,
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert findings == [
        Finding(
            "error",
            "replace_forbidden",
            replace_forbidden_message(2),
        )
    ]


def test_replace_line_inside_block_reports_replace_forbidden_without_cascade():
    lines = ["REPLACE", *CLEAN_LINES]
    text = make_text(make_block(lines))
    findings = run(
        text,
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert findings == [
        Finding(
            "error",
            "replace_forbidden",
            replace_forbidden_message(2),
        )
    ]


# ---------------------------------------------------------------------------
# Turns and total
# ---------------------------------------------------------------------------


def test_turn_min_and_max_errors():
    rules = make_rules(
        total=2,
        themes=[Theme("a", "Theme a", count=2)],
    )
    short_lines = ["[<ship1>] Only one line."]
    long_lines = [f"[<ship1>] Line {n}." for n in range(1, 5)]
    text = make_text(make_block(short_lines), make_block(long_lines))
    manifest = synced_manifest(("a", short_lines), ("a", long_lines))

    findings = run(text, rules, manifest=manifest, master_tokens={"callsign"})

    assert findings == [
        Finding(
            "error",
            "turns_min",
            "conversation 1 has 1 line(s), below min_turns 2",
        ),
        Finding(
            "error",
            "turns_max",
            "conversation 2 has 4 line(s), above max_turns 3",
        ),
    ]


def test_total_mismatch_reports_count_total():
    rules = make_rules(total=2, themes=[Theme("a", "Theme a", count=2)])
    findings = run(
        clean_text(),
        rules,
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert Finding(
        "error",
        "count_total",
        "file has 1 conversation(s), rules.total_conversations is 2",
    ) in findings
    assert codes(findings) == ["count_total", "theme_count"]


@pytest.mark.parametrize(
    "min_turns,max_turns",
    [(0, 3), (2, 0), (5, 2), (None, 3), (2, "3")],
)
def test_invalid_turn_bounds_skip_turn_checks(min_turns, max_turns):
    rules = make_rules(
        total=1,
        min_turns=min_turns,
        max_turns=max_turns,
    )
    lines = ["[<ship1>] Single line."]
    text = make_text(make_block(lines))
    manifest = synced_manifest(("a", lines))

    findings = run(text, rules, manifest=manifest, master_tokens={"callsign"})

    assert any(f.code == "rules" and f.level == "error" for f in findings)
    assert "turns_min" not in codes(findings)
    assert "turns_max" not in codes(findings)


# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------


def test_master_token_resolves_case_insensitively():
    lines = ["[<ship1>] Calling <CallSign>.", "[<stationname>] Copy."]
    text = make_text(make_block(lines))
    findings = run(
        text,
        clean_rules(),
        manifest=synced_manifest(("a", lines)),
        master_tokens={"callsign"},
        master_present=True,
    )

    assert findings == []


def test_unknown_token_is_error_when_master_present():
    lines = ["[<ship1>] Calling <omega>.", "[<stationname>] Copy."]
    text = make_text(make_block(lines))
    findings = run(
        text,
        clean_rules(),
        manifest=synced_manifest(("a", lines)),
        master_tokens={"callsign"},
        master_present=True,
    )

    assert findings == [
        Finding(
            "error",
            "token_unknown",
            "unknown token <omega> at line 2 "
            "(not a wiki or master-file token)",
        )
    ]


def test_master_missing_warns_once_and_degrades_tokens_to_warnings():
    lines = [
        "[<ship1>] Calling <omega> and <delta> at <cmdrname>.",
        "[<stationname>] Copy.",
    ]
    text = make_text(make_block(lines))
    findings = run(
        text,
        clean_rules(),
        manifest=synced_manifest(("a", lines)),
        master_tokens=set(),
        master_present=False,
    )

    assert findings == [
        Finding(
            "warning",
            "master_missing",
            "master file not found; token validation is limited to the "
            "wiki token list",
        ),
        Finding("warning", "token_unknown", "unknown token <omega> at line 2"),
        Finding("warning", "token_unknown", "unknown token <delta> at line 2"),
    ]
    assert all(finding.level == "warning" for finding in findings)


# ---------------------------------------------------------------------------
# Banned words and canon meta-terms
# ---------------------------------------------------------------------------


def test_banned_word_matches_whole_words_case_insensitively():
    assert one_line_findings("A class act.", banned_words=["ass"]) == []
    assert one_line_findings("You ass.", banned_words=["ass"]) == [
        Finding("error", "banned_word", 'banned word "ass" at line 2')
    ]
    assert one_line_findings("You ASS.", banned_words=["ass"]) == [
        Finding("error", "banned_word", 'banned word "ass" at line 2')
    ]


def test_banned_word_phrase_and_word_boundary():
    findings = one_line_findings(
        "What a bad word to say.",
        banned_words=["bad word"],
    )
    assert findings == [
        Finding(
            "error",
            "banned_word",
            'banned word "bad word" at line 2',
        )
    ]
    assert (
        one_line_findings("Those bad words hurt.", banned_words=["bad word"])
        == []
    )


def test_canon_meta_term_flagged_when_canon_as_reality_true():
    assert one_line_findings("Welcome to the game.") == [
        Finding(
            "error",
            "canon_meta",
            'canon meta-term "game" at line 2 '
            "(canon must be treated as reality)",
        )
    ]


def test_canon_meta_terms_not_flagged_when_canon_as_reality_false():
    assert one_line_findings("Welcome to the game.", canon_as_reality=False) == []
    assert one_line_findings("Destroy all players.", canon_as_reality=False) == []


def test_canon_meta_multiword_phrase_flagged():
    findings = one_line_findings("This is Elite Dangerous.")
    assert findings == [
        Finding(
            "error",
            "canon_meta",
            'canon meta-term "Elite Dangerous" at line 2 '
            "(canon must be treated as reality)",
        )
    ]


def test_canon_meta_word_boundary_does_not_flag_gamekeeper():
    assert one_line_findings("The gamekeeper waved.") == []


def test_canon_meta_npc_term_flagged():
    findings = one_line_findings("Ask that NPC.")
    assert findings == [
        Finding(
            "error",
            "canon_meta",
            'canon meta-term "NPC" at line 2 '
            "(canon must be treated as reality)",
        )
    ]


# ---------------------------------------------------------------------------
# ASCII
# ---------------------------------------------------------------------------


def test_ascii_emoji_in_dialogue_is_error():
    assert one_line_findings("Hello 🤖.") == [
        Finding(
            "error",
            "ascii",
            "non-ASCII or control character U+1F916 at line 2",
        )
    ]


def test_ascii_reports_first_bad_character_per_line():
    assert one_line_findings("café 🤖.") == [
        Finding(
            "error",
            "ascii",
            "non-ASCII or control character U+00E9 at line 2",
        )
    ]


def test_ascii_tab_is_control_character_error():
    assert one_line_findings("Hello\tworld.") == [
        Finding(
            "error",
            "ascii",
            "non-ASCII or control character U+0009 at line 2",
        )
    ]


def test_comment_line_with_emoji_is_comment_forbidden_not_ascii():
    text = "<!-- 🤖 café — note -->\n" + clean_text()
    findings = run(
        text,
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert findings == [
        Finding(
            "error",
            "comment_forbidden",
            "comment line at line 1 is not allowed in a Space Chatter file "
            "(EDCoPilot rejects comments); remove the comment",
        )
    ]
    assert codes(findings) == ["comment_forbidden"]


# ---------------------------------------------------------------------------
# Duplicates
# ---------------------------------------------------------------------------


def test_duplicate_blocks_are_errors():
    rules = make_rules(total=2, themes=[Theme("a", "Theme a", count=2)])
    block = make_block(CLEAN_LINES)
    text = make_text(block, block)
    manifest = synced_manifest(("a", CLEAN_LINES), ("a", CLEAN_LINES))

    findings = run(text, rules, manifest=manifest, master_tokens={"callsign"})

    assert findings == [
        Finding(
            "error",
            "duplicate",
            "conversation 2 duplicates conversation 1",
        )
    ]


def test_duplicate_detection_normalises_case_and_whitespace():
    first = ["[<ship1>] Docking now.", "[<stationname>] Copy that."]
    second = ["[<Ship1>]   docking   NOW.", "[<StationName>] copy   that."]
    text = make_text(make_block(first), make_block(second))
    rules = make_rules(total=2, themes=[Theme("a", "Theme a", count=2)])
    manifest = synced_manifest(("a", first), ("a", second))

    findings = run(text, rules, manifest=manifest, master_tokens=set())

    assert findings == [
        Finding(
            "error",
            "duplicate",
            "conversation 2 duplicates conversation 1",
        )
    ]


def test_distinct_blocks_are_not_duplicates():
    first = ["[<ship1>] Docking now.", "[<stationname>] Copy that."]
    second = ["[<ship2>] Requesting fuel.", "[<stationname>] Stand by."]
    text = make_text(make_block(first), make_block(second))
    rules = make_rules(total=2, themes=[Theme("a", "Theme a", count=2)])
    manifest = synced_manifest(("a", first), ("a", second))

    findings = run(text, rules, manifest=manifest, master_tokens=set())

    assert findings == []


# ---------------------------------------------------------------------------
# Comments forbidden in both generated and live files
# ---------------------------------------------------------------------------


def test_comment_line_in_generated_text_is_comment_forbidden():
    text = "<!-- note -->\n" + clean_text()
    findings = run(
        text,
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert findings == [
        Finding(
            "error",
            "comment_forbidden",
            "comment line at line 1 is not allowed in a Space Chatter file "
            "(EDCoPilot rejects comments); remove the comment",
        )
    ]


@pytest.mark.parametrize("live", [False, True])
def test_comment_lines_reported_per_line_in_generated_and_live_modes(live):
    text = (
        "<!-- first -->\n"
        + clean_text()
        + "<!-- second 🤖 -->\n"
    )
    findings = run(
        text,
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
        live=live,
    )

    assert findings == [
        Finding(
            "error",
            "comment_forbidden",
            "comment line at line 1 is not allowed in a Space Chatter file "
            "(EDCoPilot rejects comments); remove the comment",
        ),
        Finding(
            "error",
            "comment_forbidden",
            "comment line at line 6 is not allowed in a Space Chatter file "
            "(EDCoPilot rejects comments); remove the comment",
        ),
    ]


def test_comment_line_inside_block_is_forbidden_without_structural_findings():
    block = "\n".join(
        [
            "[example]",
            "<!-- interior note -->",
            *CLEAN_LINES,
            "[\\example]",
        ]
    )
    text = make_text(block)
    findings = run(
        text,
        clean_rules(),
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert findings == [
        Finding(
            "error",
            "comment_forbidden",
            "comment line at line 2 is not allowed in a Space Chatter file "
            "(EDCoPilot rejects comments); remove the comment",
        )
    ]


# ---------------------------------------------------------------------------
# Manifest and theme checks
# ---------------------------------------------------------------------------


def test_manifest_block_count_mismatch():
    rules = make_rules(total=2, themes=[Theme("a", "Theme a", count=2)])
    second_lines = ["[<ship2>] Requesting fuel.", "[<stationname>] Stand by."]
    text = make_text(make_block(CLEAN_LINES), make_block(second_lines))
    manifest = synced_manifest(("a", CLEAN_LINES))

    findings = run(text, rules, manifest=manifest, master_tokens={"callsign"})

    assert Finding(
        "error",
        "manifest_blocks",
        "manifest has 1 block(s), file has 2 conversation(s)",
    ) in findings
    assert Finding(
        "error",
        "theme_count",
        'theme "a" has 1 conversation(s), target is 2',
    ) in findings
    assert codes(findings) == ["manifest_blocks", "theme_count"]


def test_manifest_fingerprint_mismatch():
    other_lines = [
        "[<ship1>] Requesting docking clearance.",
        "[<stationname>] Cleared for pad three.",
    ]
    manifest = synced_manifest(("a", other_lines))

    findings = run(
        clean_text(),
        clean_rules(),
        manifest=manifest,
        master_tokens={"callsign"},
    )

    assert findings == [
        Finding(
            "error",
            "manifest_fingerprint",
            "manifest is out of sync at conversation 1 (line 1); "
            "run write or rewrite",
        )
    ]


def test_manifest_unknown_theme():
    manifest = synced_manifest(("b", CLEAN_LINES))

    findings = run(
        clean_text(),
        clean_rules(),
        manifest=manifest,
        master_tokens={"callsign"},
    )

    assert Finding(
        "error",
        "manifest_theme",
        'manifest theme "b" is not in the rules themes',
    ) in findings
    assert Finding(
        "error",
        "theme_count",
        'theme "a" has 0 conversation(s), target is 1',
    ) in findings
    assert codes(findings) == ["manifest_theme", "theme_count"]


def test_manifest_theme_count_mismatch_both_themes():
    rules = make_rules(
        total=2,
        themes=[
            Theme("a", "Theme a", count=1),
            Theme("b", "Theme b", count=1),
        ],
    )
    second_lines = ["[<ship2>] Requesting fuel.", "[<stationname>] Stand by."]
    text = make_text(make_block(CLEAN_LINES), make_block(second_lines))
    manifest = synced_manifest(("a", CLEAN_LINES), ("a", second_lines))

    findings = run(text, rules, manifest=manifest, master_tokens={"callsign"})

    assert findings == [
        Finding(
            "error",
            "theme_count",
            'theme "a" has 2 conversation(s), target is 1',
        ),
        Finding(
            "error",
            "theme_count",
            'theme "b" has 0 conversation(s), target is 1',
        ),
    ]


def test_manifest_missing_is_error_for_generated_content():
    findings = run(
        clean_text(),
        clean_rules(),
        manifest=None,
        master_tokens={"callsign"},
    )

    assert findings == [
        Finding(
            "error",
            "manifest_missing",
            "manifest is missing; run write to regenerate it",
        )
    ]


def test_manifest_missing_is_warning_for_live_content():
    findings = run(
        clean_text(),
        clean_rules(),
        manifest=None,
        master_tokens={"callsign"},
        live=True,
    )

    assert findings == [
        Finding(
            "warning",
            "manifest_missing",
            "manifest not available; theme distribution not checked",
        )
    ]


def test_theme_count_skipped_when_target_resolution_has_errors():
    rules = make_rules(total=None)

    findings = run(
        clean_text(),
        rules,
        manifest=clean_manifest(),
        master_tokens={"callsign"},
    )

    assert any(f.code == "rules" and f.level == "error" for f in findings)
    assert "theme_count" not in codes(findings)
    assert "count_total" not in codes(findings)


# ---------------------------------------------------------------------------
# Unconfigured rules
# ---------------------------------------------------------------------------


def test_unconfigured_rules_report_rules_errors_without_crashing():
    findings = run(
        clean_text(),
        Rules(),
        manifest=None,
        master_tokens={"callsign"},
    )

    rules_findings = by_code(findings, "rules")
    assert [(f.level, f.message) for f in rules_findings] == [
        ("error", "total_conversations is not set"),
        ("error", "no themes are configured"),
    ]
    assert "count_total" not in codes(findings)
    assert "theme_count" not in codes(findings)
    assert Finding(
        "error",
        "manifest_missing",
        "manifest is missing; run write to regenerate it",
    ) in findings


# ---------------------------------------------------------------------------
# CLI: validate
# ---------------------------------------------------------------------------


@pytest.fixture
def cli_env(clean_env, monkeypatch):
    """Hermetic content and EDCoPilot roots under ``tmp_path``."""
    content = clean_env / "content"
    edcopilot = clean_env / "edcopilot"
    (content / "context" / "space-chatter").mkdir(parents=True)
    (content / "generated" / "EDCoPilot.SpaceChatter.Custom").mkdir(
        parents=True
    )
    (edcopilot / "working").mkdir(parents=True)
    custom_dir = edcopilot / "User custom files"
    custom_dir.mkdir(parents=True)
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(edcopilot))
    env = SimpleNamespace(
        content=content,
        edcopilot=edcopilot,
        rules=content
        / "context"
        / "space-chatter"
        / "edcopilot-space-chatter.rules.json",
        manifest=content
        / "context"
        / "space-chatter"
        / "edcopilot-space-chatter.manifest.json",
        family=content
        / "generated"
        / "EDCoPilot.SpaceChatter.Custom"
        / "Station-Chatter.txt",
        live=custom_dir / "EDCoPilot.SpaceChatter.Custom.txt",
        master=edcopilot / "working" / "EDCoPilot.SpaceChatter.txt",
    )
    # Master present by default so token validation is strict and quiet.
    env.master.write_text(
        "[<ship1>] Calling <callsign>.\n", encoding="utf-8"
    )
    return env


def test_cli_validate_clean_generated_file_exits_0_with_empty_stdout(
    cli_env, capsys
):
    save_rules(cli_env.rules, clean_rules())
    save_manifest(cli_env.manifest, clean_manifest())
    cli_env.family.write_bytes(clean_text().encode("utf-8"))

    assert cli.cmd_validate(["validate"]) == 0

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_cli_validate_prints_error_findings_to_stderr_and_exits_1(
    cli_env, capsys
):
    line = "[<ship1>] You ass."
    rules = make_rules(min_turns=1, max_turns=3, banned_words=["ass"])
    save_rules(cli_env.rules, rules)
    save_manifest(cli_env.manifest, synced_manifest(("a", [line])))
    cli_env.family.write_bytes(
        make_text(make_block([line])).encode("utf-8")
    )

    assert cli.main(["validate"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == 'error: banned word "ass" at line 2\n'


def test_cli_validate_surfaces_parser_findings(cli_env, capsys):
    save_rules(cli_env.rules, clean_rules())
    save_manifest(cli_env.manifest, clean_manifest())
    text = "garbage\n" + clean_text()
    cli_env.family.write_bytes(text.encode("utf-8"))

    assert cli.main(["validate"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "error: unexpected line outside [example] block at line 1: garbage\n"
    )


def test_cli_validate_live_reads_live_custom_file(cli_env, capsys):
    save_rules(cli_env.rules, clean_rules())
    save_manifest(cli_env.manifest, clean_manifest())
    cli_env.live.write_bytes(clean_text().encode("utf-8"))

    assert cli.cmd_validate(["validate", "--live"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""

    # The generated family file is still missing, so default validation fails.
    assert cli.main(["validate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "error: file has 0 conversation(s), rules.total_conversations is 1"
        in captured.err
    )


def test_cli_validate_missing_generated_file_exits_1_with_findings(
    cli_env, capsys
):
    save_rules(cli_env.rules, clean_rules())

    assert cli.main(["validate"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "error: file has 0 conversation(s), rules.total_conversations is 1\n"
        "error: manifest is missing; run write to regenerate it\n"
    )


def test_cli_validate_warning_only_exits_0(cli_env, capsys):
    save_rules(cli_env.rules, clean_rules())
    cli_env.live.write_bytes(clean_text().encode("utf-8"))

    assert cli.main(["validate", "--live"]) == 0

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "warning: manifest not available; theme distribution not checked\n"
    )


def test_cli_validate_corrupt_rules_exits_1_with_edcsc_line(
    cli_env, capsys
):
    cli_env.rules.write_text("{not json", encoding="utf-8")
    cli_env.family.write_bytes(clean_text().encode("utf-8"))

    assert cli.main(["validate"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("edcsc: ")
    assert "corrupt rules file" in lines[0]
    assert str(cli_env.rules) in lines[0]


def test_cli_validate_corrupt_rules_prints_accumulated_findings_first(
    cli_env, capsys
):
    cli_env.rules.write_text("{not json", encoding="utf-8")
    cli_env.family.write_bytes(b"\xff\xfe broken")

    assert cli.main(["validate"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("error: ")
    assert "is not valid UTF-8" in lines[0]
    assert lines[1].startswith("edcsc: ")
    assert "corrupt rules file" in lines[1]


def test_cli_validate_corrupt_manifest_reports_manifest_invalid(
    cli_env, capsys
):
    save_rules(cli_env.rules, clean_rules())
    cli_env.family.write_bytes(clean_text().encode("utf-8"))
    cli_env.manifest.write_text("{not json", encoding="utf-8")

    assert cli.main(["validate"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("error: corrupt manifest file ")
    assert str(cli_env.manifest) in lines[0]
    assert lines[1] == (
        "error: manifest is missing; run write to regenerate it"
    )


def test_cli_validate_bom_prefixed_clean_file_is_accepted(
    cli_env, capsys
):
    save_rules(cli_env.rules, clean_rules())
    save_manifest(cli_env.manifest, clean_manifest())
    cli_env.family.write_bytes(b"\xef\xbb\xbf" + clean_text().encode("utf-8"))

    assert cli.main(["validate"]) == 0

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_cli_validate_replace_line_prints_replace_forbidden_and_exits_1(
    cli_env, capsys
):
    save_rules(cli_env.rules, clean_rules())
    save_manifest(cli_env.manifest, clean_manifest())
    cli_env.family.write_bytes(
        ("REPLACE\n" + clean_text()).encode("utf-8")
    )

    assert cli.main(["validate"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"error: {replace_forbidden_message(1)}\n"


def test_cli_validate_invalid_utf8_reports_encoding_and_skips_parsing(
    cli_env, capsys
):
    save_rules(cli_env.rules, clean_rules())
    cli_env.family.write_bytes(b"\xff\xfe broken")

    assert cli.main(["validate"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith(
        f"error: {cli_env.family} is not valid UTF-8: "
    )


def test_validate_parser_live_flag_defaults_false():
    parser = cli.build_parser()

    assert parser.parse_args(["validate"]).live is False
    assert parser.parse_args(["validate", "--live"]).live is True


def test_cmd_validate_bad_flag_is_usage_error():
    with pytest.raises(SystemExit) as excinfo:
        cli.cmd_validate(["validate", "--bogus"])

    assert excinfo.value.code == 2
