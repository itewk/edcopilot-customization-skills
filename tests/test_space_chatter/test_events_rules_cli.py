"""Hermetic tests for the ``edcsc events rules ...`` CLI commands.

Every test pins ``EDCSC_CONTENT_ROOT`` to ``tmp_path`` so the events rules
file lands in ``<tmp_path>/context/station-events/`` and the shared Space
Chatter rules file in ``<tmp_path>/context/space-chatter/``, never touching a
real EDCoPilot or content folder. The ``events`` group mirrors the Space
Chatter ``rules`` commands: usage errors exit 2 with nothing on stdout,
refusals exit 1 with ``error:``/``fix:`` (or ``edcsc: <error>`` for corrupt
state) on stderr, and successful edits print one ``edcsc:`` line on stdout.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edcsc import cli
from edcsc.state.events_rules import (
    EVENTS_FILE_KEYS,
    EVENTS_SCALAR_KEYS,
    load_events_rules,
)
from edcsc.state.events_tags import OWNED_TAGS
from edcsc.state.rules import (
    Rules,
    Theme,
    load_rules,
    save_rules,
)

RULES_FILE_NAME = "edcopilot-space-station-chatter.events.rules.json"
SPACE_RULES_FILE_NAME = "edcopilot-space-chatter.rules.json"


def pinned_events_state(tmp_path, monkeypatch):
    """Point EDCSC_CONTENT_ROOT at tmp_path; return the events rules path."""
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    return tmp_path / "context" / "station-events" / RULES_FILE_NAME


def space_rules_path(tmp_path: Path) -> Path:
    return tmp_path / "context" / "space-chatter" / SPACE_RULES_FILE_NAME


def default_document() -> dict:
    return {
        "replace_shipped": False,
        "target_total": None,
        "target_overrides": [],
        "themes": [],
        "tone": [],
        "banned_words": [],
        "lore_sources": [],
        "canon_as_reality": True,
        "language": "English",
    }


def seed_space_rules(path: Path, **overrides) -> Rules:
    """Write a full Space Chatter rules file and return it."""
    rules = Rules(
        total_conversations=10,
        min_turns=2,
        max_turns=4,
        themes=[
            Theme(
                name="station-life",
                description="Everyday station traffic.",
                lore="Station notes.",
                count=4,
                percent=None,
            ),
            Theme(
                name="traffic",
                description="Docking and departures.",
                lore="",
                count=None,
                percent=60,
            ),
        ],
        tone=["procedural, dry station traffic control"],
        banned_words=["game"],
        lore_sources=["context/systems/"],
        canon_as_reality=True,
        language="English",
    )
    for key, value in overrides.items():
        setattr(rules, key, value)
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


# ---------------------------------------------------------------------------
# events / events rules dispatchers
# ---------------------------------------------------------------------------


def test_events_without_subcommand_is_usage_error(tmp_path, monkeypatch, capsys):
    pinned_events_state(tmp_path, monkeypatch)

    assert cli.main(["events"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("edcsc events: a subcommand is required (")
    assert "rules" in captured.err


def test_events_rules_without_subcommand_is_usage_error(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)

    assert cli.main(["events", "rules"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("edcsc events rules: ")


# ---------------------------------------------------------------------------
# events rules show
# ---------------------------------------------------------------------------


def test_events_rules_show_defaults_when_missing(tmp_path, monkeypatch, capsys):
    pinned_events_state(tmp_path, monkeypatch)

    assert cli.main(["events", "rules", "show"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        json.dumps(default_document(), indent=2, ensure_ascii=False) + "\n"
    )
    assert list(json.loads(captured.out)) == list(default_document())


def test_events_rules_show_corrupt_file_exits_1_naming_path(
    tmp_path, monkeypatch, capsys
):
    path = pinned_events_state(tmp_path, monkeypatch)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{broken", encoding="utf-8")

    assert cli.main(["events", "rules", "show"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("edcsc: ")
    assert str(path) in captured.err


def test_events_rules_show_merges_shared_rules_with_five_key_themes(
    tmp_path, monkeypatch, capsys
):
    events_path = pinned_events_state(tmp_path, monkeypatch)
    events_path.parent.mkdir(parents=True, exist_ok=True)
    events_path.write_text(
        json.dumps(
            {
                "replace_shipped": True,
                "target_total": 5,
                "target_overrides": [{"pattern": "SocialSpace*", "count": 2}],
            }
        ),
        encoding="utf-8",
    )
    seed_space_rules(space_rules_path(tmp_path))

    assert cli.main(["events", "rules", "show"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    document = json.loads(captured.out)
    assert list(document) == list(default_document())
    assert document["replace_shipped"] is True
    assert document["target_total"] == 5
    assert document["target_overrides"] == [
        {"pattern": "SocialSpace*", "count": 2}
    ]
    assert document["themes"] == [
        {
            "name": "station-life",
            "description": "Everyday station traffic.",
            "lore": "Station notes.",
            "count": 4,
            "percent": None,
        },
        {
            "name": "traffic",
            "description": "Docking and departures.",
            "lore": "",
            "count": None,
            "percent": 60,
        },
    ]
    assert document["tone"] == ["procedural, dry station traffic control"]
    assert document["banned_words"] == ["game"]
    assert document["lore_sources"] == ["context/systems/"]
    assert document["canon_as_reality"] is True
    assert document["language"] == "English"


def test_events_rules_show_corrupt_shared_rules_is_refused(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    shared.parent.mkdir(parents=True, exist_ok=True)
    shared.write_text("{broken", encoding="utf-8")

    assert cli.main(["events", "rules", "show"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert str(shared) in captured.err
    assert "edcsc.py rules show" in captured.err


# ---------------------------------------------------------------------------
# events rules set
# ---------------------------------------------------------------------------


def test_events_rules_set_events_keys_writes_only_three_key_file(
    tmp_path, monkeypatch, capsys
):
    path = pinned_events_state(tmp_path, monkeypatch)

    assert cli.main(["events", "rules", "set", "replace_shipped", "true"]) == 0
    assert capsys.readouterr().out == "edcsc: replace_shipped = true\n"

    assert cli.main(["events", "rules", "set", "target_total", "12"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcsc: target_total = 12\n"
    assert captured.err == ""

    document = json.loads(path.read_text(encoding="utf-8"))
    assert list(document) == list(EVENTS_FILE_KEYS)
    assert document == {
        "replace_shipped": True,
        "target_total": 12,
        "target_overrides": [],
    }

    # Zero is a valid target_total.
    assert cli.main(["events", "rules", "set", "target_total", "0"]) == 0
    assert capsys.readouterr().out == "edcsc: target_total = 0\n"
    assert load_events_rules(path).target_total == 0


def test_events_rules_set_shared_keys_edit_space_rules_preserving_everything(
    tmp_path, monkeypatch, capsys
):
    events_path = pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    seed_space_rules(shared)
    before_events = json.dumps(
        {
            "replace_shipped": False,
            "target_total": 3,
            "target_overrides": [],
        }
    )
    events_path.parent.mkdir(parents=True, exist_ok=True)
    events_path.write_text(before_events, encoding="utf-8")

    assert (
        cli.main(["events", "rules", "set", "canon_as_reality", "FALSE"]) == 0
    )
    assert capsys.readouterr().out == "edcsc: canon_as_reality = false\n"

    assert cli.main(["events", "rules", "set", "language", "French"]) == 0
    assert capsys.readouterr().out == 'edcsc: language = "French"\n'

    rules = load_rules(shared)
    assert rules.canon_as_reality is False
    assert rules.language == "French"
    assert rules.total_conversations == 10
    assert rules.min_turns == 2
    assert rules.max_turns == 4
    assert [theme.name for theme in rules.themes] == [
        "station-life",
        "traffic",
    ]
    assert rules.tone == ["procedural, dry station traffic control"]
    assert rules.banned_words == ["game"]
    assert rules.lore_sources == ["context/systems/"]
    # The events rules file is untouched and keeps only its three keys.
    assert events_path.read_text(encoding="utf-8") == before_events

    # Space Chatter's own show sees the shared edit.
    assert cli.main(["rules", "show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["canon_as_reality"] is False
    assert shown["language"] == "French"


def test_events_rules_set_shared_key_creates_space_rules_when_missing(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)

    assert cli.main(["events", "rules", "set", "language", "German"]) == 0
    assert capsys.readouterr().out == 'edcsc: language = "German"\n'
    rules = load_rules(shared)
    assert rules.language == "German"
    assert rules.total_conversations is None
    assert rules.min_turns == 2
    assert rules.max_turns == 6


def test_events_rules_set_bad_bool_is_usage_error(tmp_path, monkeypatch, capsys):
    pinned_events_state(tmp_path, monkeypatch)

    for key in ("replace_shipped", "canon_as_reality"):
        assert cli.main(["events", "rules", "set", key, "maybe"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert key in captured.err


def test_events_rules_set_target_total_non_integer_is_usage_error(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)

    for raw in ("ten", "1.5"):
        assert cli.main(["events", "rules", "set", "target_total", raw]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "target_total" in captured.err


def test_events_rules_set_target_total_negative_is_refusal(
    tmp_path, monkeypatch, capsys
):
    path = pinned_events_state(tmp_path, monkeypatch)

    assert cli.main(["events", "rules", "set", "target_total", "-1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "target_total")
    assert not path.exists(), "a refused value must not create the rules file"


def test_events_rules_set_blank_language_is_refusal(tmp_path, monkeypatch, capsys):
    pinned_events_state(tmp_path, monkeypatch)

    for raw in ("", "   "):
        assert cli.main(["events", "rules", "set", "language", raw]) == 1
        captured = capsys.readouterr()
        assert_refused(captured, "language")
    assert not space_rules_path(tmp_path).exists()


def test_events_rules_set_unknown_key_is_usage_error(tmp_path, monkeypatch, capsys):
    pinned_events_state(tmp_path, monkeypatch)

    for key in ("tone", "themes", "target_overrides", "banned_words"):
        assert cli.main(["events", "rules", "set", key, "x"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert key in captured.err
        for allowed in EVENTS_SCALAR_KEYS:
            assert allowed in captured.err


# ---------------------------------------------------------------------------
# events rules list-set
# ---------------------------------------------------------------------------


def test_events_rules_list_set_edits_shared_file_and_prints_json(
    tmp_path, monkeypatch, capsys
):
    events_path = pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    seed_space_rules(shared)
    events_before = '{"replace_shipped": false, "target_total": 2, "target_overrides": []}'
    events_path.parent.mkdir(parents=True, exist_ok=True)
    events_path.write_text(events_before, encoding="utf-8")

    assert (
        cli.main(["events", "rules", "list-set", "tone", "dry", "clipped"])
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == 'edcsc: tone = ["dry", "clipped"]\n'
    assert captured.err == ""

    assert (
        cli.main(
            ["events", "rules", "list-set", "banned_words", "damn", "heck"]
        )
        == 0
    )
    assert capsys.readouterr().out == 'edcsc: banned_words = ["damn", "heck"]\n'

    assert (
        cli.main(
            ["events", "rules", "list-set", "lore_sources", "context/systems/"]
        )
        == 0
    )
    assert capsys.readouterr().out == (
        'edcsc: lore_sources = ["context/systems/"]\n'
    )

    rules = load_rules(shared)
    assert rules.tone == ["dry", "clipped"]
    assert rules.banned_words == ["damn", "heck"]
    assert rules.lore_sources == ["context/systems/"]
    # Other Space Chatter keys survive, and the events file is untouched.
    assert rules.total_conversations == 10
    assert [theme.name for theme in rules.themes] == [
        "station-life",
        "traffic",
    ]
    assert events_path.read_text(encoding="utf-8") == events_before

    assert cli.main(["rules", "show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["tone"] == ["dry", "clipped"]


def test_events_rules_list_set_without_items_clears_list(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    seed_space_rules(shared)

    assert cli.main(["events", "rules", "list-set", "tone", "dry"]) == 0
    capsys.readouterr()

    assert cli.main(["events", "rules", "list-set", "tone"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcsc: tone = []\n"
    assert load_rules(shared).tone == []


def test_events_rules_list_set_blank_item_is_refusal(
    tmp_path, monkeypatch, capsys
):
    events_path = pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)

    assert cli.main(["events", "rules", "list-set", "banned_words", ""]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "banned_words")

    assert (
        cli.main(["events", "rules", "list-set", "lore_sources", "ok", "  "])
        == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "lore_sources")
    assert not shared.exists()
    assert not events_path.exists()


def test_events_rules_list_set_unknown_key_is_usage_error(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)

    for key in ("language", "themes"):
        assert cli.main(["events", "rules", "list-set", key, "x"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert key in captured.err


# ---------------------------------------------------------------------------
# events rules target-add / target-remove
# ---------------------------------------------------------------------------


def test_events_rules_target_add_appends_and_reports(
    tmp_path, monkeypatch, capsys
):
    path = pinned_events_state(tmp_path, monkeypatch)

    assert (
        cli.main(["events", "rules", "target-add", "SocialSpace*", "12"]) == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcsc: target override: SocialSpace* = 12\n"
    assert captured.err == ""

    assert (
        cli.main(
            ["events", "rules", "target-add", "Construction*", "3"]
        )
        == 0
    )
    assert capsys.readouterr().out == (
        "edcsc: target override: Construction* = 3\n"
    )

    rules = load_events_rules(path)
    assert [
        (override.pattern, override.count)
        for override in rules.target_overrides
    ] == [("SocialSpace*", 12), ("Construction*", 3)]
    document = json.loads(path.read_text(encoding="utf-8"))
    assert list(document) == list(EVENTS_FILE_KEYS)


def test_events_rules_target_add_blank_pattern_is_refusal(
    tmp_path, monkeypatch, capsys
):
    path = pinned_events_state(tmp_path, monkeypatch)

    for pattern in ("", "   "):
        assert (
            cli.main(["events", "rules", "target-add", pattern, "2"]) == 1
        )
        captured = capsys.readouterr()
        assert_refused(captured, "pattern")
    assert not path.exists()


def test_events_rules_target_add_non_integer_count_is_usage_error(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)

    for raw in ("abc", "1.5"):
        assert (
            cli.main(["events", "rules", "target-add", "SocialSpace*", raw])
            == 2
        )
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "count" in captured.err


def test_events_rules_target_add_negative_count_is_refusal(
    tmp_path, monkeypatch, capsys
):
    path = pinned_events_state(tmp_path, monkeypatch)

    assert cli.main(["events", "rules", "target-add", "SocialSpace*", "-1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "count")
    assert not path.exists()


def test_events_rules_target_remove_removes_first_match(
    tmp_path, monkeypatch, capsys
):
    path = pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "target-add", "A*", "1"]) == 0
    assert cli.main(["events", "rules", "target-add", "A*", "2"]) == 0
    assert cli.main(["events", "rules", "target-add", "B*", "3"]) == 0
    capsys.readouterr()

    assert cli.main(["events", "rules", "target-remove", "A*"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcsc: removed target override: A*\n"
    assert captured.err == ""
    rules = load_events_rules(path)
    assert [
        (override.pattern, override.count)
        for override in rules.target_overrides
    ] == [("A*", 2), ("B*", 3)]


def test_events_rules_target_remove_unknown_is_refusal(
    tmp_path, monkeypatch, capsys
):
    path = pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "target-add", "A*", "1"]) == 0
    capsys.readouterr()

    assert cli.main(["events", "rules", "target-remove", "Missing*"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "Missing*")
    assert [
        override.pattern for override in load_events_rules(path).target_overrides
    ] == ["A*"]


# ---------------------------------------------------------------------------
# events rules targets
# ---------------------------------------------------------------------------


def seed_two_theme_space_rules(tmp_path):
    """Shared themes alpha (count 1) and beta (count 2)."""
    shared = space_rules_path(tmp_path)
    save_rules(
        shared,
        Rules(
            total_conversations=3,
            themes=[
                Theme(name="alpha", description="a", count=1),
                Theme(name="beta", description="b", count=2),
            ],
        ),
    )
    return shared


def test_events_rules_targets_prints_tags_summary_and_theme_balance(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "set", "target_total", "2"]) == 0
    assert (
        cli.main(["events", "rules", "target-add", "SocialSpace*", "5"]) == 0
    )
    seed_two_theme_space_rules(tmp_path)
    capsys.readouterr()

    assert cli.main(["events", "rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == len(OWNED_TAGS) + 4
    assert lines[0] == "edcsc: StationChatterDockingRequest: 2 (default)"
    assert "edcsc: SocialSpaceChatterAds: 5 (override: SocialSpace*)" in lines
    for tag, line in zip(OWNED_TAGS, lines[: len(OWNED_TAGS)]):
        assert line.startswith(f"edcsc: {tag}: ")
    # 7 SocialSpace* tags at 5 + 27 remaining tags at 2 = 89 phrases.
    assert lines[len(OWNED_TAGS)] == "edcsc: 34 tag(s), 89 phrase(s)"
    # 89 * 1/3 = 29.667 -> 29; 89 * 2/3 = 59.333 -> 59; leftover 1 -> alpha.
    assert lines[-3] == "edcsc: theme alpha: 30 phrase(s) (count 1)"
    assert lines[-2] == "edcsc: theme beta: 59 phrase(s) (count 2)"
    assert lines[-1] == "edcsc: themed phrases: 89/89"


def test_events_rules_targets_counts_only_positive_targets(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "set", "target_total", "1"]) == 0
    assert (
        cli.main(
            ["events", "rules", "target-add", "ConstructionSiteGreeting", "0"]
        )
        == 0
    )
    seed_two_theme_space_rules(tmp_path)
    capsys.readouterr()

    assert cli.main(["events", "rules", "targets"]) == 0
    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert (
        "edcsc: ConstructionSiteGreeting: 0 "
        "(override: ConstructionSiteGreeting)" in lines
    )
    # 33 phrases across themes 1:2 -> 11 and 22 exactly.
    assert lines[-4] == "edcsc: 33 tag(s), 33 phrase(s)"
    assert lines[-3] == "edcsc: theme alpha: 11 phrase(s) (count 1)"
    assert lines[-2] == "edcsc: theme beta: 22 phrase(s) (count 2)"
    assert lines[-1] == "edcsc: themed phrases: 33/33"


def test_events_rules_targets_prints_percent_theme_amount_and_largest_remainder(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "set", "target_total", "10"]) == 0
    shared = space_rules_path(tmp_path)
    save_rules(
        shared,
        Rules(
            total_conversations=100,
            themes=[
                Theme(name="first", description="a", count=1),
                Theme(name="second", description="b", count=1),
                Theme(name="third", description="c", count=1),
            ],
        ),
    )
    capsys.readouterr()

    assert cli.main(["events", "rules", "targets"]) == 0
    lines = capsys.readouterr().out.splitlines()
    phrase_total = 34 * 10
    # Equal weights 1:1:1 over 340 -> floors 113,113,113; leftover 1 to first.
    assert lines[-4] == (
        f"edcsc: theme first: 114 phrase(s) (count 1)"
    )
    assert lines[-3] == (
        f"edcsc: theme second: 113 phrase(s) (count 1)"
    )
    assert lines[-2] == (
        f"edcsc: theme third: 113 phrase(s) (count 1)"
    )
    assert lines[-1] == f"edcsc: themed phrases: {phrase_total}/{phrase_total}"


def test_events_rules_targets_prints_percent_source(tmp_path, monkeypatch, capsys):
    pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "set", "target_total", "10"]) == 0
    shared = space_rules_path(tmp_path)
    save_rules(
        shared,
        Rules(
            total_conversations=100,
            themes=[
                Theme(name="half", description="a", percent=50),
                Theme(name="quarter", description="b", percent=25),
                Theme(name="rest", description="c", percent=25),
            ],
        ),
    )
    capsys.readouterr()

    assert cli.main(["events", "rules", "targets"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-4] == "edcsc: theme half: 170 phrase(s) (percent 50)"
    assert lines[-3] == "edcsc: theme quarter: 85 phrase(s) (percent 25)"
    assert lines[-2] == "edcsc: theme rest: 85 phrase(s) (percent 25)"
    assert lines[-1] == "edcsc: themed phrases: 340/340"


def test_events_rules_targets_unresolved_tags_exit_1_with_error_fix(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)

    # Missing file = defaults with target_total null and no overrides.
    assert cli.main(["events", "rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    errors = [line for line in captured.err.splitlines() if line.startswith("error:")]
    fixes = [line for line in captured.err.splitlines() if line.startswith("fix:")]
    assert len(errors) == len(OWNED_TAGS)
    assert len(fixes) == len(OWNED_TAGS)
    assert (
        f"no effective target for {OWNED_TAGS[0]}" in captured.err
    )


def test_events_rules_targets_missing_themes_is_refused(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "set", "target_total", "1"]) == 0
    capsys.readouterr()

    assert cli.main(["events", "rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(captured, "no shared themes")
    assert "edcsc.py events rules theme-add" in captured.err


def test_events_rules_targets_theme_without_allocation_is_refused(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "set", "target_total", "1"]) == 0
    shared = space_rules_path(tmp_path)
    save_rules(
        shared,
        Rules(
            themes=[
                Theme(name="alpha", description="a", count=1),
                Theme(name="beta", description="b"),
            ]
        ),
    )
    capsys.readouterr()

    assert cli.main(["events", "rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(captured, "neither count nor percent")
    assert "edcsc.py events rules theme-edit beta --count <n>" in captured.err


def test_events_rules_targets_mixed_without_total_conversations_is_refused(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "set", "target_total", "1"]) == 0
    shared = space_rules_path(tmp_path)
    save_rules(
        shared,
        Rules(
            total_conversations=None,
            themes=[
                Theme(name="alpha", description="a", count=1),
                Theme(name="beta", description="b", percent=50),
            ],
        ),
    )
    capsys.readouterr()

    assert cli.main(["events", "rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(captured, "total_conversations")
    assert "edcsc.py rules set total_conversations" in captured.err


def test_events_rules_targets_zero_weights_is_refused(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    assert cli.main(["events", "rules", "set", "target_total", "1"]) == 0
    shared = space_rules_path(tmp_path)
    save_rules(
        shared,
        Rules(
            total_conversations=0,
            themes=[
                Theme(name="alpha", description="a", count=0),
                Theme(name="beta", description="b", count=0),
            ],
        ),
    )
    capsys.readouterr()

    assert cli.main(["events", "rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(captured, "sum to zero")


# ---------------------------------------------------------------------------
# events rules theme-add / theme-edit / theme-remove (shared Space file)
# ---------------------------------------------------------------------------


def test_events_rules_theme_add_saves_to_shared_file_and_reports(
    tmp_path, monkeypatch, capsys
):
    events_path = pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    seed_space_rules(shared)
    before = load_rules(shared)

    assert (
        cli.main(
            [
                "events",
                "rules",
                "theme-add",
                "dock-control",
                "--description",
                "Docking requests.",
                "--lore",
                "Dock notes.",
                "--count",
                "3",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcsc: added theme: dock-control\n"
    assert captured.err == ""

    assert (
        cli.main(
            [
                "events",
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
    assert capsys.readouterr().out == "edcsc: added theme: ads\n"

    rules = load_rules(shared)
    assert [theme.name for theme in rules.themes] == [
        "station-life",
        "traffic",
        "dock-control",
        "ads",
    ]
    added = rules.themes[2]
    assert added.description == "Docking requests."
    assert added.lore == "Dock notes."
    assert added.count == 3
    assert added.percent is None
    percent_added = rules.themes[3]
    assert percent_added.count is None
    assert percent_added.percent == 25
    # Space Chatter-only keys survive; the events rules file is untouched.
    assert rules.total_conversations == before.total_conversations
    assert rules.min_turns == before.min_turns
    assert rules.max_turns == before.max_turns
    assert rules.tone == before.tone
    assert rules.banned_words == before.banned_words
    assert rules.lore_sources == before.lore_sources
    assert rules.canon_as_reality == before.canon_as_reality
    assert rules.language == before.language
    assert not events_path.exists()

    # Space Chatter's own commands see the shared theme.
    assert cli.main(["rules", "show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert [theme["name"] for theme in shown["themes"]] == [
        "station-life",
        "traffic",
        "dock-control",
        "ads",
    ]


def test_events_rules_theme_add_missing_or_both_amount_flags_is_usage_error(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    for argv in (
        ["events", "rules", "theme-add", "x", "--description", "d"],
        [
            "events",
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


def test_events_rules_theme_add_duplicate_name_is_refusal(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    assert (
        cli.main(
            [
                "events",
                "rules",
                "theme-add",
                "Traffic",
                "--description",
                "Routine traffic.",
                "--count",
                "1",
            ]
        )
        == 0
    )
    capsys.readouterr()

    assert (
        cli.main(
            [
                "events",
                "rules",
                "theme-add",
                "traffic",
                "--description",
                "Another one.",
                "--count",
                "1",
            ]
        )
        == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "traffic")
    assert "edcsc.py events rules theme-edit" in captured.err
    assert "edcsc.py events rules theme-remove" in captured.err
    assert len(load_rules(space_rules_path(tmp_path)).themes) == 1


@pytest.mark.parametrize(
    "argv",
    [
        [
            "events",
            "rules",
            "theme-add",
            "",
            "--description",
            "d",
            "--count",
            "1",
        ],
        [
            "events",
            "rules",
            "theme-add",
            "  ",
            "--description",
            "d",
            "--count",
            "1",
        ],
        [
            "events",
            "rules",
            "theme-add",
            "x",
            "--description",
            "   ",
            "--count",
            "1",
        ],
        [
            "events",
            "rules",
            "theme-add",
            "x",
            "--description",
            "d",
            "--count",
            "-1",
        ],
        [
            "events",
            "rules",
            "theme-add",
            "x",
            "--description",
            "d",
            "--percent",
            "0",
        ],
        [
            "events",
            "rules",
            "theme-add",
            "x",
            "--description",
            "d",
            "--percent",
            "101",
        ],
        [
            "events",
            "rules",
            "theme-add",
            "x",
            "--description",
            "d",
            "--percent",
            "-5",
        ],
    ],
)
def test_events_rules_theme_add_invalid_values_are_refused(
    tmp_path, monkeypatch, capsys, argv
):
    events_path = pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)

    assert cli.main(argv) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert not shared.exists()
    assert not events_path.exists()


def test_events_rules_theme_add_non_integer_count_is_usage_error(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as raised:
        cli.main(
            [
                "events",
                "rules",
                "theme-add",
                "x",
                "--description",
                "d",
                "--count",
                "abc",
            ]
        )
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_events_rules_theme_edit_updates_in_place_and_switches_amounts(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    seed_space_rules(shared)
    before = load_rules(shared)

    assert (
        cli.main(
            [
                "events",
                "rules",
                "theme-edit",
                "station-life",
                "--description",
                "Updated description.",
                "--lore",
                "Updated lore.",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcsc: updated theme: station-life\n"
    assert captured.err == ""
    rules = load_rules(shared)
    assert [theme.name for theme in rules.themes] == [
        "station-life",
        "traffic",
    ]
    assert rules.themes[0].description == "Updated description."
    assert rules.themes[0].lore == "Updated lore."
    assert rules.themes[0].count == 4
    assert rules.themes[0].percent is None

    # Lore-only edit leaves description and amount alone.
    assert (
        cli.main(
            ["events", "rules", "theme-edit", "station-life", "--lore", "Only lore."]
        )
        == 0
    )
    assert capsys.readouterr().out == "edcsc: updated theme: station-life\n"
    rules = load_rules(shared)
    assert rules.themes[0].description == "Updated description."
    assert rules.themes[0].lore == "Only lore."
    assert rules.themes[0].count == 4

    # --percent sets percent and clears count.
    assert (
        cli.main(
            ["events", "rules", "theme-edit", "station-life", "--percent", "50"]
        )
        == 0
    )
    capsys.readouterr()
    rules = load_rules(shared)
    assert rules.themes[0].percent == 50
    assert rules.themes[0].count is None
    assert rules.themes[0].description == "Updated description."

    # --count sets count and clears percent.
    assert (
        cli.main(
            ["events", "rules", "theme-edit", "station-life", "--count", "2"]
        )
        == 0
    )
    capsys.readouterr()
    rules = load_rules(shared)
    assert rules.themes[0].count == 2
    assert rules.themes[0].percent is None
    assert rules.themes[1].percent == 60
    # Space Chatter-only keys preserved throughout.
    assert rules.total_conversations == before.total_conversations
    assert rules.min_turns == before.min_turns
    assert rules.max_turns == before.max_turns
    assert rules.tone == before.tone


def test_events_rules_theme_edit_no_options_is_usage_error(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    seed_space_rules(shared)
    capsys.readouterr()

    assert cli.main(["events", "rules", "theme-edit", "station-life"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_events_rules_theme_edit_both_amount_flags_is_usage_error(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    seed_space_rules(space_rules_path(tmp_path))
    capsys.readouterr()

    with pytest.raises(SystemExit) as raised:
        cli.main(
            [
                "events",
                "rules",
                "theme-edit",
                "station-life",
                "--count",
                "2",
                "--percent",
                "50",
            ]
        )
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_events_rules_theme_edit_unknown_name_is_refusal(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    seed_space_rules(space_rules_path(tmp_path))
    capsys.readouterr()

    assert (
        cli.main(
            ["events", "rules", "theme-edit", "nope", "--description", "x"]
        )
        == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "nope")


@pytest.mark.parametrize(
    "argv",
    [
        ["events", "rules", "theme-edit", "station-life", "--description", "  "],
        ["events", "rules", "theme-edit", "station-life", "--count", "-1"],
        ["events", "rules", "theme-edit", "station-life", "--percent", "0"],
        ["events", "rules", "theme-edit", "station-life", "--percent", "101"],
    ],
)
def test_events_rules_theme_edit_invalid_values_are_refused(
    tmp_path, monkeypatch, capsys, argv
):
    pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    seed_space_rules(shared)
    before = load_rules(shared)

    assert cli.main(argv) == 1
    captured = capsys.readouterr()
    assert_refused(captured)
    assert load_rules(shared) == before


def test_events_rules_theme_remove_removes_from_shared_and_reports(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    seed_space_rules(shared)

    assert cli.main(["events", "rules", "theme-remove", "TRAFFIC"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcsc: removed theme: traffic\n"
    assert captured.err == ""
    rules = load_rules(shared)
    assert [theme.name for theme in rules.themes] == ["station-life"]
    assert rules.total_conversations == 10
    assert rules.banned_words == ["game"]


def test_events_rules_theme_remove_unknown_is_refusal(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    seed_space_rules(shared)
    before = load_rules(shared)

    assert cli.main(["events", "rules", "theme-remove", "nope"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "nope")
    assert load_rules(shared) == before


# ---------------------------------------------------------------------------
# Corrupt shared Space Chatter rules file
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "argv",
    [
        ["events", "rules", "show"],
        ["events", "rules", "set", "target_total", "5"],
        ["events", "rules", "set", "canon_as_reality", "false"],
        ["events", "rules", "list-set", "tone", "dry"],
        ["events", "rules", "target-add", "A*", "1"],
        ["events", "rules", "targets"],
        ["events", "rules", "theme-add", "x", "--description", "d", "--count", "1"],
        ["events", "rules", "theme-edit", "x", "--lore", "l"],
        ["events", "rules", "theme-remove", "x"],
    ],
)
def test_corrupt_shared_rules_refuses_every_events_rules_command(
    tmp_path, monkeypatch, capsys, argv
):
    pinned_events_state(tmp_path, monkeypatch)
    shared = space_rules_path(tmp_path)
    shared.parent.mkdir(parents=True, exist_ok=True)
    shared.write_text("{broken", encoding="utf-8")

    assert cli.main(argv) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert str(shared) in captured.err
    assert "edcsc.py rules show" in captured.err


# ---------------------------------------------------------------------------
# Persistence error handling
# ---------------------------------------------------------------------------


def test_events_rules_save_oserror_is_diagnosed(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)

    def boom(*args):
        raise OSError("events state dir is not writable")

    monkeypatch.setattr(cli, "save_events_rules", boom)
    assert cli.main(["events", "rules", "set", "target_total", "5"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert "Traceback" not in captured.err


def test_events_rules_shared_save_oserror_is_diagnosed(
    tmp_path, monkeypatch, capsys
):
    pinned_events_state(tmp_path, monkeypatch)

    def boom(*args):
        raise OSError("space chatter state dir is not writable")

    monkeypatch.setattr(cli, "save_rules", boom)
    assert cli.main(["events", "rules", "set", "language", "French"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert "Traceback" not in captured.err


def test_events_rules_mutation_on_corrupt_file_exits_1_naming_path(
    tmp_path, monkeypatch, capsys
):
    path = pinned_events_state(tmp_path, monkeypatch)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{broken", encoding="utf-8")

    assert cli.main(["events", "rules", "set", "target_total", "5"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("edcsc: ")
    assert str(path) in captured.err
