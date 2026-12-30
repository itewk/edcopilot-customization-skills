"""Hermetic tests for the ``edcpe rules ...`` CLI commands.

Every test pins ``EDCPE_CONTENT_ROOT`` to ``tmp_path`` so profile rules land in
``<tmp_path>/context/copilot-events/profiles/``, never touching a real content
repo. Usage errors exit 2 with nothing on stdout, refusals exit 1 with
``error:``/``fix:`` (or ``edcpe: <error>`` for corrupt state) on stderr, and
successful edits print one ``edcpe:`` line on stdout.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from edcpe import cli
from edcpe.common import config
from edcpe.state.profiles import new_profile
from edcpe.state.rules import (
    LIST_KEYS,
    SCALAR_KEYS,
    SCHEMA_KEYS,
    FilterQuota,
    Rules,
    TargetOverride,
    Theme,
    default_rules,
    format_rules_json,
    load_rules,
    save_rules,
)
from edcpe.state.tags import OWNED_TAGS, filter_canonical


def pinned_state(clean_env, monkeypatch) -> Path:
    """Point EDCPE_CONTENT_ROOT at tmp_path and create a default profile."""
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))
    new_profile(os.environ, "test", label="Test Profile")
    return config.profile_rules_path(os.environ, "test")


def save_seeded(path: Path, rules: Rules) -> Rules:
    path.parent.mkdir(parents=True, exist_ok=True)
    save_rules(path, rules)
    return rules


def assert_refused(captured, fragment: str | None = None) -> None:
    """A refusal: empty stdout, an error:/fix: pair on stderr."""
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert any(line.startswith("error:") for line in lines)
    assert any(line.startswith("fix:") for line in lines)
    if fragment is not None:
        assert fragment in captured.err


def assert_usage(captured, fragment: str | None = None) -> None:
    """A usage error: empty stdout, an ``edcpe:`` line on stderr."""
    assert captured.out == ""
    assert captured.err.startswith("edcpe: ")
    if fragment is not None:
        assert fragment in captured.err


# ---------------------------------------------------------------------------
# rules dispatcher and show
# ---------------------------------------------------------------------------


def test_rules_without_subcommand_is_usage_error_exit_2(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules"]) == 2
    captured = capsys.readouterr()
    assert_usage(captured)
    assert "show" in captured.err


def test_rules_show_prints_schema_ordered_json_and_refuses_corrupt(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "show"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    document = json.loads(captured.out)
    assert list(document) == list(SCHEMA_KEYS)
    expected = default_rules().to_dict()
    expected["label"] = "Test Profile"
    assert document == expected
    assert captured.out == format_rules_json(load_rules(path))

    path.write_text("{broken", encoding="utf-8")
    assert cli.main(["rules", "show"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("edcpe: ")
    assert str(path) in captured.err


# ---------------------------------------------------------------------------
# rules set
# ---------------------------------------------------------------------------


def test_rules_set_scalars_persist_and_report_errors(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "target_total", "3"]) == 0
    assert capsys.readouterr().out == "edcpe: target_total = 3\n"
    assert cli.main(["rules", "set", "label", "Test"]) == 0
    assert capsys.readouterr().out == 'edcpe: label = "Test"\n'
    assert cli.main(["rules", "set", "replace_shipped", "true"]) == 0
    assert capsys.readouterr().out == "edcpe: replace_shipped = true\n"
    assert cli.main(["rules", "set", "canon_as_reality", "false"]) == 0
    assert capsys.readouterr().out == "edcpe: canon_as_reality = false\n"
    assert cli.main(["rules", "set", "language", "English"]) == 0
    captured = capsys.readouterr()
    assert captured.out == 'edcpe: language = "English"\n'
    assert captured.err == ""

    rules = load_rules(path)
    assert rules.target_total == 3
    assert rules.label == "Test"
    assert rules.replace_shipped is True
    assert rules.canon_as_reality is False
    assert rules.language == "English"

    # Negative is a refusal (exit 1); blank strings refuse too.
    assert cli.main(["rules", "set", "target_total", "-1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "target_total")
    assert cli.main(["rules", "set", "language", "   "]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "language")
    assert cli.main(["rules", "set", "label", "   "]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "label")

    # Non-integer and bad booleans are usage errors (exit 2).
    assert cli.main(["rules", "set", "target_total", "x"]) == 2
    captured = capsys.readouterr()
    assert_usage(captured, "target_total")
    assert cli.main(["rules", "set", "replace_shipped", "maybe"]) == 2
    captured = capsys.readouterr()
    assert_usage(captured, "replace_shipped")

    # Unknown scalar keys are usage errors naming the allowed keys.
    assert cli.main(["rules", "set", "unknown", "1"]) == 2
    captured = capsys.readouterr()
    assert_usage(captured, "unknown")
    for allowed in SCALAR_KEYS:
        assert allowed in captured.err

    # Refused edits left the persisted values unchanged.
    rules = load_rules(path)
    assert rules.target_total == 3
    assert rules.label == "Test"
    assert rules.replace_shipped is True


# ---------------------------------------------------------------------------
# rules list-set
# ---------------------------------------------------------------------------


def test_rules_list_set_replaces_clears_and_refuses_blanks(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)

    assert (
        cli.main(
            [
                "rules",
                "list-set",
                "personality",
                "Statement one",
                "Statement two",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == (
        'edcpe: personality = ["Statement one", "Statement two"]\n'
    )
    assert captured.err == ""
    assert load_rules(path).personality == [
        "Statement one",
        "Statement two",
    ]

    assert cli.main(["rules", "list-set", "personality"]) == 0
    assert capsys.readouterr().out == "edcpe: personality = []\n"
    assert load_rules(path).personality == []

    assert cli.main(["rules", "list-set", "banned_words", " "]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "banned_words")

    assert cli.main(["rules", "list-set", "language", "x"]) == 2
    captured = capsys.readouterr()
    assert_usage(captured, "language")
    for allowed in LIST_KEYS:
        assert allowed in captured.err


# ---------------------------------------------------------------------------
# rules target-add / target-remove
# ---------------------------------------------------------------------------


def test_rules_target_add_strips_at_and_remove_removes(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "@Event*", "0"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcpe: target override: Event* = 0\n"
    assert captured.err == ""
    rules = load_rules(path)
    assert [
        (override.pattern, override.count)
        for override in rules.target_overrides
    ] == [("Event*", 0)]

    assert cli.main(["rules", "target-remove", "Event*"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcpe: removed target override: Event*\n"
    assert load_rules(path).target_overrides == []

    # A leading @ is stripped on removal too.
    assert cli.main(["rules", "target-add", "Event*", "1"]) == 0
    capsys.readouterr()
    assert cli.main(["rules", "target-remove", "@Event*"]) == 0
    assert capsys.readouterr().out == "edcpe: removed target override: Event*\n"
    assert load_rules(path).target_overrides == []

    assert cli.main(["rules", "target-add", "X", "abc"]) == 2
    captured = capsys.readouterr()
    assert_usage(captured, "count")
    assert cli.main(["rules", "target-add", "   ", "1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "pattern")
    assert cli.main(["rules", "target-add", "X", "-1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "count")
    assert cli.main(["rules", "target-remove", "Missing*"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "Missing*")


# ---------------------------------------------------------------------------
# rules targets
# ---------------------------------------------------------------------------


def test_rules_targets_prints_table_theme_and_filter_balance(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(
        path,
        Rules(
            label="Pinned",
            personality=["Dry."],
            target_total=0,
            target_overrides=[
                TargetOverride(
                    pattern="FSSEarthlikeWorldDiscovered", count=6
                ),
                TargetOverride(pattern="DefaultCommanderAddress", count=4),
            ],
            themes=[
                Theme(name="alpha", description="a", count=1),
                Theme(name="beta", description="b", count=1),
            ],
            filters=[
                FilterQuota(name="profanity", count=3),
                FilterQuota(name="CMDRisMale", percent=10),
            ],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    # 333 tag lines + summary + 2 themes + themed + 2 filters + filtered.
    assert len(lines) == len(OWNED_TAGS) + 7
    for tag, line in zip(OWNED_TAGS, lines[: len(OWNED_TAGS)]):
        assert line.startswith(f"edcpe: {tag}: ")
    assert lines[0] == (
        "edcpe: DefaultCommanderAddress: 4 "
        "(override: DefaultCommanderAddress)"
    )
    assert (
        "edcpe: FSSEarthlikeWorldDiscovered: 6 "
        "(override: FSSEarthlikeWorldDiscovered)"
    ) in lines
    assert f"edcpe: {OWNED_TAGS[1]}: 0 (default)" in lines
    assert lines[len(OWNED_TAGS)] == "edcpe: 2 tag(s), 10 phrase(s)"
    assert lines[len(OWNED_TAGS) + 1] == (
        "edcpe: theme alpha: 5 phrase(s) (count 1)"
    )
    assert lines[len(OWNED_TAGS) + 2] == (
        "edcpe: theme beta: 5 phrase(s) (count 1)"
    )
    assert lines[len(OWNED_TAGS) + 3] == "edcpe: themed phrases: 10/10"
    assert lines[len(OWNED_TAGS) + 4] == (
        "edcpe: filter profanity: 3 line(s) (count 3)"
    )
    assert lines[len(OWNED_TAGS) + 5] == (
        "edcpe: filter CMDRisMale: 1 line(s) (percent 10)"
    )
    assert lines[len(OWNED_TAGS) + 6] == (
        "edcpe: filtered lines (filters may overlap): 4/10"
    )


def test_rules_targets_default_total_five(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(
        path,
        Rules(
            personality=["Dry."],
            target_total=5,
            themes=[Theme(name="only", description="d", count=1)],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == len(OWNED_TAGS) + 3
    assert "edcpe: DefaultCommanderAddress: 2 (default, cap 2)" in lines
    assert (
        "edcpe: AdditionalCommanderAddressMale: 2 (default, cap 2)" in lines
    )
    assert (
        "edcpe: AdditionalCommanderAddressFemale: 2 (default, cap 2)" in lines
    )
    assert (
        "edcpe: AdditionalCommanderAddressNonGender: 2 (default, cap 2)"
        in lines
    )
    assert "edcpe: ConfirmedCommander: 2 (default, cap 2)" in lines
    assert "edcpe: FSSEarthlikeWorldDiscovered: 5 (default)" in lines
    assert "edcpe: EventDocked: 5 (default)" in lines
    assert f"edcpe: {OWNED_TAGS[1]}: 2 (default, cap 2)" in lines
    assert lines[-3] == "edcpe: 333 tag(s), 1650 phrase(s)"
    assert lines[-2] == "edcpe: theme only: 1650 phrase(s) (count 1)"
    assert lines[-1] == "edcpe: themed phrases: 1650/1650"
    assert not any("filter" in line for line in lines)


def test_rules_targets_override_wins_over_the_default_cap(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(
        path,
        Rules(
            personality=["Dry."],
            target_total=5,
            target_overrides=[
                TargetOverride(pattern="ConfirmedCommander", count=4),
            ],
            themes=[Theme(name="only", description="d", count=1)],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert "edcpe: ConfirmedCommander: 4 (override: ConfirmedCommander)" in lines
    assert "edcpe: DefaultCommanderAddress: 2 (default, cap 2)" in lines
    assert "edcpe: FSSEarthlikeWorldDiscovered: 5 (default)" in lines
    assert "edcpe: 333 tag(s), 1652 phrase(s)" in lines


def test_rules_targets_missing_personality_and_themes_refuses(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(path, default_rules())

    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err
    assert "no themes are configured" in captured.err
    assert "personality is empty" in captured.err


def test_rules_targets_unresolved_targets_refuse(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(
        path,
        Rules(
            personality=["Dry."],
            target_total=None,
            themes=[Theme(name="only", description="d", count=1)],
        ),
    )

    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(captured, f"no effective target for tag {OWNED_TAGS[0]}")


def test_rules_targets_theme_and_filter_problems_exit_1(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(
        path,
        Rules(
            personality=["Dry."],
            target_total=1,
            themes=[
                Theme(name="alpha", description="a", count=1),
                Theme(name="beta", description="b", percent=50),
            ],
        ),
    )

    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(captured, "themes mix count and percent")


def test_rules_targets_high_target_with_few_levers_warns_on_stderr(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(
        path,
        Rules(
            personality=["Dry."],
            target_total=12,
            themes=[Theme(name="only", description="d", count=1)],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert len(lines) == len(OWNED_TAGS) + 3
    assert "edcpe: FSSEarthlikeWorldDiscovered: 12 (default)" in lines
    assert f"edcpe: {len(OWNED_TAGS)} tag(s), " in lines[-3]
    assert lines[-2] == "edcpe: theme only: 3946 phrase(s) (count 1)"
    assert lines[-1] == "edcpe: themed phrases: 3946/3946"
    err_lines = captured.err.splitlines()
    assert len(err_lines) == 1
    assert err_lines[0].startswith("warning: ")
    assert "tag(s) request more than 8 line(s)" in err_lines[0]
    assert "0 filter register(s) carrying lines" in err_lines[0]
    assert "edcpe.py rules target-add" in err_lines[0]
    assert "error:" not in captured.err
    assert "fix:" not in captured.err


def test_rules_targets_with_enough_levers_has_no_warning(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(
        path,
        Rules(
            personality=["Dry.", "Terse."],
            target_total=12,
            themes=[Theme(name="only", description="d", count=1)],
            filters=[FilterQuota(name="profanity", count=4)],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "edcpe: FSSEarthlikeWorldDiscovered: 12 (default)" in (
        captured.out.splitlines()
    )


def test_rules_targets_default_total_five_prints_no_warning(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(
        path,
        Rules(
            personality=["Dry."],
            target_total=5,
            themes=[Theme(name="only", description="d", count=1)],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""


def test_rules_targets_capped_tag_at_total_two_renders_default(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    save_seeded(
        path,
        Rules(
            personality=["Dry."],
            target_total=2,
            themes=[Theme(name="only", description="d", count=1)],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert "edcpe: DefaultCommanderAddress: 2 (default)" in lines
    assert "edcpe: ConfirmedCommander: 2 (default)" in lines
    assert "edcpe: FSSEarthlikeWorldDiscovered: 2 (default)" in lines
    assert not any("default, cap 2" in line for line in lines)


# ---------------------------------------------------------------------------
# rules theme-add / theme-edit / theme-remove
# ---------------------------------------------------------------------------


def test_rules_theme_add_edit_remove_round_trip(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)

    for argv in (
        ["rules", "theme-add", "x", "--description", "d"],
        [
            "rules",
            "theme-add",
            "x",
            "--description",
            "d",
            "--count",
            "1",
            "--percent",
            "50",
        ],
    ):
        with pytest.raises(SystemExit) as raised:
            cli.main(argv)
        assert raised.value.code == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.strip()

    for argv in (
        ["rules", "theme-add", "", "--description", "d", "--count", "1"],
        ["rules", "theme-add", "x", "--description", "  ", "--count", "1"],
        ["rules", "theme-add", "x", "--description", "d", "--count", "-1"],
        ["rules", "theme-add", "x", "--description", "d", "--percent", "0"],
        ["rules", "theme-add", "x", "--description", "d", "--percent", "101"],
    ):
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert_refused(captured)
    assert load_rules(path).themes == []

    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "traffic",
                "--description",
                "Routine traffic.",
                "--lore",
                "Lore notes.",
                "--count",
                "3",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcpe: added theme: traffic\n"
    assert captured.err == ""
    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "ads",
                "--description",
                "Advertisements.",
                "--percent",
                "25",
            ]
        )
        == 0
    )
    assert capsys.readouterr().out == "edcpe: added theme: ads\n"

    rules = load_rules(path)
    assert [theme.name for theme in rules.themes] == ["traffic", "ads"]
    assert rules.themes[0].count == 3
    assert rules.themes[0].lore == "Lore notes."
    assert rules.themes[1].percent == 25
    assert rules.themes[1].count is None

    # Duplicate name is case-insensitive and hints edit/remove.
    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "TRAFFIC",
                "--description",
                "Another.",
                "--count",
                "1",
            ]
        )
        == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "already exists")
    assert "theme-edit" in captured.err
    assert "theme-remove" in captured.err

    # theme-edit with no options is a usage error.
    assert cli.main(["rules", "theme-edit", "traffic"]) == 2
    captured = capsys.readouterr()
    assert_usage(captured, "theme-edit")

    assert (
        cli.main(
            [
                "rules",
                "theme-edit",
                "traffic",
                "--description",
                "Updated.",
                "--lore",
                "Updated lore.",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcpe: updated theme: traffic\n"
    assert captured.err == ""
    rules = load_rules(path)
    assert rules.themes[0].description == "Updated."
    assert rules.themes[0].lore == "Updated lore."
    assert rules.themes[0].count == 3

    # Switch count -> percent -> count.
    assert (
        cli.main(["rules", "theme-edit", "traffic", "--percent", "50"]) == 0
    )
    assert capsys.readouterr().out == "edcpe: updated theme: traffic\n"
    rules = load_rules(path)
    assert rules.themes[0].percent == 50
    assert rules.themes[0].count is None

    assert cli.main(["rules", "theme-edit", "traffic", "--count", "2"]) == 0
    assert capsys.readouterr().out == "edcpe: updated theme: traffic\n"
    rules = load_rules(path)
    assert rules.themes[0].count == 2
    assert rules.themes[0].percent is None

    assert cli.main(["rules", "theme-edit", "missing", "--lore", "x"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "missing")

    assert cli.main(["rules", "theme-remove", "ads"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcpe: removed theme: ads\n"
    assert [theme.name for theme in load_rules(path).themes] == ["traffic"]

    assert cli.main(["rules", "theme-remove", "ads"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "ads")


# ---------------------------------------------------------------------------
# rules filter-add / filter-edit / filter-remove
# ---------------------------------------------------------------------------


def test_filter_canonical_lookup():
    assert filter_canonical("profanity") == "profanity"
    assert filter_canonical("  PROFANITY ") == "profanity"
    assert filter_canonical("cmdrismale") == "CMDRisMale"
    assert filter_canonical("xenostance_anti") == "XenoStance_Anti"
    assert filter_canonical("not-a-filter") is None


def test_rules_filter_add_edit_remove_round_trip(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)

    for argv in (
        ["rules", "filter-add", "profanity"],
        ["rules", "filter-add", "profanity", "--count", "1", "--percent", "5"],
    ):
        with pytest.raises(SystemExit) as raised:
            cli.main(argv)
        assert raised.value.code == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.strip()

    assert cli.main(["rules", "filter-add", "profanity", "--count", "2"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcpe: added filter: profanity = 2\n"
    assert captured.err == ""
    assert (
        cli.main(["rules", "filter-add", "cmdrismale", "--percent", "10"])
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcpe: added filter: CMDRisMale = 10\n"
    assert captured.err == ""

    rules = load_rules(path)
    assert [
        (quota.name, quota.count, quota.percent) for quota in rules.filters
    ] == [("profanity", 2, None), ("CMDRisMale", None, 10)]

    # Duplicate (case-insensitive) and unknown names refuse.
    assert cli.main(["rules", "filter-add", "PROFANITY", "--count", "1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "profanity")
    assert cli.main(["rules", "filter-add", "bogus", "--count", "1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "bogus")
    assert cli.main(["rules", "filter-add", "bogus", "--percent", "5"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "21 allowed filters")

    # Range refusals.
    for argv in (
        ["rules", "filter-add", "innuendo", "--percent", "0"],
        ["rules", "filter-add", "innuendo", "--percent", "101"],
        ["rules", "filter-add", "innuendo", "--percent", "-5"],
        ["rules", "filter-add", "innuendo", "--count", "-1"],
    ):
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert_refused(captured)
    assert [
        quota.name for quota in load_rules(path).filters
    ] == ["profanity", "CMDRisMale"]

    # Edit switches amount kind and canonicalises the name.
    assert cli.main(["rules", "filter-edit", "PROFANITY", "--percent", "25"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcpe: updated filter: profanity\n"
    assert captured.err == ""
    rules = load_rules(path)
    assert rules.filters[0].percent == 25
    assert rules.filters[0].count is None

    assert (
        cli.main(["rules", "filter-edit", "cmdrismale", "--count", "4"]) == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcpe: updated filter: CMDRisMale\n"
    rules = load_rules(path)
    assert rules.filters[1].count == 4
    assert rules.filters[1].percent is None

    assert cli.main(["rules", "filter-edit", "bogus", "--count", "1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "bogus")
    assert cli.main(["rules", "filter-edit", "vegan", "--count", "1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "vegan")
    assert (
        cli.main(["rules", "filter-edit", "profanity", "--percent", "150"])
        == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "percent")

    with pytest.raises(SystemExit) as raised:
        cli.main(["rules", "filter-edit", "profanity"])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()

    # Remove by case-insensitive canonical name.
    assert cli.main(["rules", "filter-remove", "cmdrismale"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcpe: removed filter: CMDRisMale\n"
    assert [quota.name for quota in load_rules(path).filters] == ["profanity"]

    assert cli.main(["rules", "filter-remove", "CMDRisMale"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "CMDRisMale")
    assert cli.main(["rules", "filter-remove", "bogus"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "bogus")
