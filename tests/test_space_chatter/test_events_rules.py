"""Hermetic tests for the station-events rules model and registry module."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edcsc.state import events_tags
from edcsc.state.events_rules import (
    EVENTS_FILE_KEYS,
    EVENTS_LIST_KEYS,
    EVENTS_SCALAR_KEYS,
    EVENTS_SCHEMA_KEYS,
    EVENTS_TARGET_OVERRIDE_KEYS,
    EVENTS_THEME_KEYS,
    EventsRules,
    EventsRulesError,
    EventsTheme,
    TargetOverride,
    default_events_rules,
    effective_target,
    events_rules_problems,
    format_events_rules_file_json,
    format_events_rules_json,
    load_events_rules,
    matched_override,
    resolve_events_targets,
    resolve_events_theme_balance,
    save_events_rules,
)
from edcsc.state.rules import (
    Rules,
    RulesError,
    Theme,
    load_rules,
    save_rules,
)

RULES_FILE_NAME = "edcopilot-space-station-chatter.events.rules.json"
SPACE_RULES_FILE_NAME = "edcopilot-space-chatter.rules.json"

EXPECTED_FILE_KEYS = (
    "replace_shipped",
    "target_total",
    "target_overrides",
)

EXPECTED_SCHEMA_KEYS = (
    "replace_shipped",
    "target_total",
    "target_overrides",
    "themes",
    "tone",
    "banned_words",
    "lore_sources",
    "canon_as_reality",
    "language",
)


def _space_path(tmp_path: Path) -> Path:
    return tmp_path / "space" / SPACE_RULES_FILE_NAME


def _events_path(tmp_path: Path) -> Path:
    return tmp_path / "events" / RULES_FILE_NAME


def _seed_space_rules(path: Path, **overrides) -> Rules:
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
        canon_as_reality=False,
        language="French",
    )
    for key, value in overrides.items():
        setattr(rules, key, value)
    save_rules(path, rules)
    return rules


def test_missing_file_loads_defaults(clean_env, tmp_path):
    path = tmp_path / "missing" / RULES_FILE_NAME
    rules = load_events_rules(path)

    assert rules.replace_shipped is False
    assert rules.target_total is None
    assert rules.target_overrides == []
    assert rules.themes == []
    assert rules.tone == []
    assert rules.banned_words == []
    assert rules.lore_sources == []
    assert rules.canon_as_reality is True
    assert rules.language == "English"
    document = rules.to_dict()
    assert list(document) == list(EVENTS_SCHEMA_KEYS)
    assert EVENTS_SCHEMA_KEYS == EXPECTED_SCHEMA_KEYS
    assert EVENTS_FILE_KEYS == EXPECTED_FILE_KEYS
    assert EVENTS_TARGET_OVERRIDE_KEYS == ("pattern", "count")
    assert EVENTS_THEME_KEYS == (
        "name",
        "description",
        "lore",
        "count",
        "percent",
    )
    assert EVENTS_LIST_KEYS == ("tone", "banned_words", "lore_sources")
    assert EVENTS_SCALAR_KEYS == (
        "replace_shipped",
        "target_total",
        "canon_as_reality",
        "language",
    )


def test_save_writes_file_key_order_lf_no_bom(tmp_path):
    path = tmp_path / "nested" / RULES_FILE_NAME
    rules = EventsRules(
        replace_shipped=True,
        target_total=8,
        target_overrides=[TargetOverride(pattern="SocialSpace*", count=12)],
        themes=[
            EventsTheme(
                name="station-life",
                description="Everyday station traffic.",
                lore="",
                count=4,
                percent=None,
            )
        ],
        tone=["procedural"],
        banned_words=["game"],
        lore_sources=["context/systems/"],
        canon_as_reality=False,
        language="French",
    )
    save_events_rules(path, rules)

    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "no BOM may precede the JSON"
    assert b"\r" not in raw, "the events rules file must stay LF-only"
    assert raw.endswith(b"\n"), "the events rules file ends with a newline"

    text = raw.decode("utf-8")
    keys = json.loads(text, object_pairs_hook=lambda pairs: [k for k, _ in pairs])
    assert list(keys) == list(EVENTS_FILE_KEYS)
    document = json.loads(text)
    assert list(document["target_overrides"][0]) == list(
        EVENTS_TARGET_OVERRIDE_KEYS
    )
    # The on-disk file stores only the three events quantities.
    for shared_key in (
        "themes",
        "tone",
        "banned_words",
        "lore_sources",
        "canon_as_reality",
        "language",
    ):
        assert shared_key not in document

    reloaded = load_events_rules(path)
    assert reloaded.replace_shipped is True
    assert reloaded.target_total == 8
    assert reloaded.target_overrides == [
        TargetOverride(pattern="SocialSpace*", count=12)
    ]
    # Without space_rules_path the shared keys stay at their defaults.
    assert reloaded.themes == []
    assert reloaded.tone == []
    assert reloaded.banned_words == []
    assert reloaded.lore_sources == []
    assert reloaded.canon_as_reality is True
    assert reloaded.language == "English"

    assert format_events_rules_file_json(rules) == (
        json.dumps(
            {
                "replace_shipped": True,
                "target_total": 8,
                "target_overrides": [{"pattern": "SocialSpace*", "count": 12}],
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )
    assert format_events_rules_json(rules) == (
        json.dumps(rules.to_dict(), indent=2, ensure_ascii=False) + "\n"
    )


def test_load_rejects_corrupt_json_and_bad_events_types(tmp_path):
    corrupt = tmp_path / RULES_FILE_NAME
    corrupt.write_text("{not json", encoding="utf-8")
    with pytest.raises(EventsRulesError) as raised:
        load_events_rules(corrupt)
    assert str(corrupt) in str(raised.value)

    cases = [
        ({"replace_shipped": "yes"}, "replace_shipped"),
        ({"target_total": -1}, "target_total"),
        ({"target_total": "8"}, "target_total"),
        ({"target_total": True}, "target_total"),
        (
            {"target_overrides": [{"pattern": "", "count": 1}]},
            "pattern",
        ),
        (
            {"target_overrides": [{"pattern": "X", "count": -1}]},
            "count",
        ),
        ({"target_overrides": "nope"}, "target_overrides"),
    ]
    for index, (document, fragment) in enumerate(cases):
        # Neutral filename: the fragment can only appear via the message
        # text, never because it is part of the path.
        path = tmp_path / f"case-{index}.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        with pytest.raises(EventsRulesError) as raised:
            load_events_rules(path)
        message = str(raised.value)
        assert str(path) in message
        assert fragment in message.replace(str(path), "")


def test_legacy_shared_keys_in_events_file_are_ignored_and_dropped(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    path.write_text(
        json.dumps(
            {
                "replace_shipped": False,
                "target_total": 5,
                "legacy_key": 1,
                "themes": [
                    {
                        "name": "t",
                        "description": "d",
                        "lore": "l",
                        "extra": True,
                    }
                ],
                "tone": ["dry"],
                "banned_words": ["game"],
                "lore_sources": ["context/systems/"],
                "canon_as_reality": False,
                "language": "French",
                "target_overrides": [
                    {"pattern": "X*", "count": 2, "extra": "ignored"}
                ],
            }
        ),
        encoding="utf-8",
    )

    rules = load_events_rules(path)
    assert rules.target_total == 5
    assert rules.target_overrides == [TargetOverride(pattern="X*", count=2)]
    # Legacy shared keys left by the earlier draft are ignored.
    assert rules.themes == []
    assert rules.tone == []
    assert rules.banned_words == []
    assert rules.lore_sources == []
    assert rules.canon_as_reality is True
    assert rules.language == "English"

    # Even invalid legacy shared values do not fail an events-file load.
    legacy_bad = tmp_path / "legacy-bad.json"
    legacy_bad.write_text(
        json.dumps({"themes": "not-a-list", "banned_words": 5}),
        encoding="utf-8",
    )
    loaded = load_events_rules(legacy_bad)
    assert loaded.themes == []
    assert loaded.banned_words == []

    save_events_rules(path, rules)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "legacy_key" not in saved
    assert "extra" not in saved["target_overrides"][0]
    assert list(saved) == list(EVENTS_FILE_KEYS)


def test_load_merges_shared_keys_from_space_chatter_rules(tmp_path):
    space_path = _space_path(tmp_path)
    _seed_space_rules(space_path)
    events_path = _events_path(tmp_path)
    events_path.parent.mkdir(parents=True, exist_ok=True)
    events_path.write_text(
        json.dumps(
            {
                "replace_shipped": True,
                "target_total": 3,
                "target_overrides": [
                    {"pattern": "SocialSpace*", "count": 5}
                ],
            }
        ),
        encoding="utf-8",
    )

    rules = load_events_rules(events_path, space_rules_path=space_path)

    assert rules.replace_shipped is True
    assert rules.target_total == 3
    assert rules.target_overrides == [
        TargetOverride(pattern="SocialSpace*", count=5)
    ]
    assert rules.themes == [
        EventsTheme(
            name="station-life",
            description="Everyday station traffic.",
            lore="Station notes.",
            count=4,
            percent=None,
        ),
        EventsTheme(
            name="traffic",
            description="Docking and departures.",
            lore="",
            count=None,
            percent=60,
        ),
    ]
    assert rules.tone == ["procedural, dry station traffic control"]
    assert rules.banned_words == ["game"]
    assert rules.lore_sources == ["context/systems/"]
    assert rules.canon_as_reality is False
    assert rules.language == "French"

    document = rules.to_dict()
    assert list(document) == list(EVENTS_SCHEMA_KEYS)
    assert list(document["themes"][0]) == list(EVENTS_THEME_KEYS)
    assert document["themes"][0]["count"] == 4
    assert document["themes"][0]["percent"] is None
    assert document["themes"][1]["count"] is None
    assert document["themes"][1]["percent"] == 60


def test_load_missing_events_file_still_merges_shared_rules(tmp_path):
    space_path = _space_path(tmp_path)
    _seed_space_rules(space_path)

    rules = load_events_rules(
        tmp_path / "missing.json", space_rules_path=space_path
    )
    assert rules.replace_shipped is False
    assert rules.target_total is None
    assert rules.target_overrides == []
    assert [theme.name for theme in rules.themes] == [
        "station-life",
        "traffic",
    ]
    assert rules.language == "French"


def test_load_missing_space_rules_gives_shared_defaults(tmp_path):
    space_path = tmp_path / "missing-space.json"
    events_path = _events_path(tmp_path)
    events_path.parent.mkdir(parents=True, exist_ok=True)
    events_path.write_text(
        json.dumps({"replace_shipped": False, "target_total": 2}),
        encoding="utf-8",
    )

    rules = load_events_rules(events_path, space_rules_path=space_path)
    assert rules.target_total == 2
    assert rules.themes == []
    assert rules.tone == []
    assert rules.banned_words == []
    assert rules.lore_sources == []
    assert rules.canon_as_reality is True
    assert rules.language == "English"


def test_load_corrupt_space_rules_raises_rules_error(tmp_path):
    space_path = _space_path(tmp_path)
    space_path.parent.mkdir(parents=True, exist_ok=True)
    space_path.write_text("{broken", encoding="utf-8")
    events_path = _events_path(tmp_path)

    with pytest.raises(RulesError) as raised:
        load_events_rules(events_path, space_rules_path=space_path)
    assert str(space_path) in str(raised.value)


def test_events_rules_problems_checks_theme_rules():
    valid = EventsRules(
        themes=[
            EventsTheme(
                name="station-life",
                description="Everyday traffic.",
                count=1,
            )
        ]
    )
    assert events_rules_problems(valid) == []

    empty_name = EventsRules(
        themes=[
            EventsTheme(name="  ", description="d", count=1)
        ]
    )
    assert any("name" in error for error, _ in events_rules_problems(empty_name))

    duplicate = EventsRules(
        themes=[
            EventsTheme(name="Theme", description="d", count=1),
            EventsTheme(name="theme", description="e", count=1),
        ]
    )
    assert any(
        "duplicate" in error for error, _ in events_rules_problems(duplicate)
    )

    bad_lore = EventsRules(
        themes=[
            EventsTheme(name="t", description="d", lore=5, count=1)  # type: ignore[arg-type]
        ]
    )
    assert any("lore" in error for error, _ in events_rules_problems(bad_lore))

    bad_description = EventsRules(
        themes=[
            EventsTheme(name="t", description="  ", count=1)
        ]
    )
    assert any(
        "description" in error
        for error, _ in events_rules_problems(bad_description)
    )

    missing_amount = EventsRules(
        themes=[EventsTheme(name="t", description="d")]
    )
    problems = events_rules_problems(missing_amount)
    assert any("neither count nor percent" in error for error, _ in problems)
    fixes = " ".join(fix for _, fix in problems)
    assert "edcsc.py events rules theme-edit t --count <n>" in fixes
    assert "--percent <p>" in fixes

    both_amounts = EventsRules(
        themes=[
            EventsTheme(name="t", description="d", count=1, percent=50)
        ]
    )
    problems = events_rules_problems(both_amounts)
    assert any("both count and percent" in error for error, _ in problems)
    fixes = " ".join(fix for _, fix in problems)
    assert "edcsc.py events rules theme-edit t --count <n>" in fixes
    assert "--percent <p>" in fixes

    bad_count = EventsRules(
        themes=[EventsTheme(name="t", description="d", count=-1)]
    )
    problems = events_rules_problems(bad_count)
    assert any("count" in error for error, _ in problems)
    assert any(
        "edcsc.py events rules theme-edit t --count <n>" in fix
        for _, fix in problems
    )

    bool_count = EventsRules(
        themes=[EventsTheme(name="t", description="d", count=True)]  # type: ignore[arg-type]
    )
    assert any("count" in error for error, _ in events_rules_problems(bool_count))

    for bad_percent in (0, -5, 101):
        invalid_percent = EventsRules(
            themes=[EventsTheme(name="t", description="d", percent=bad_percent)]
        )
        problems = events_rules_problems(invalid_percent)
        assert any("percent" in error for error, _ in problems)
        assert any(
            "edcsc.py events rules theme-edit t --percent <p>" in fix
            for _, fix in problems
        )


# ---------------------------------------------------------------------------
# Theme balance
# ---------------------------------------------------------------------------


def test_theme_balance_reports_missing_themes():
    quotas, problems = resolve_events_theme_balance(EventsRules(), 10)
    assert quotas == {}
    assert len(problems) == 1
    error, fix = problems[0]
    assert "no shared themes" in error
    assert "edcsc.py events rules theme-add" in fix
    assert "--count <n>" in fix
    assert "--percent <p>" in fix


def test_theme_balance_uses_count_weights_and_largest_remainder():
    rules = EventsRules(
        themes=[
            EventsTheme(name="alpha", description="a", count=1),
            EventsTheme(name="beta", description="b", count=2),
        ]
    )
    quotas, problems = resolve_events_theme_balance(rules, 89)
    assert problems == []
    # 89 * 1/3 = 29.667 -> floor 29; 89 * 2/3 = 59.333 -> floor 59;
    # leftover 1 goes to the largest remainder (alpha).
    assert quotas == {"alpha": 30, "beta": 59}
    assert sum(quotas.values()) == 89


def test_theme_balance_uses_percent_weights():
    rules = EventsRules(
        themes=[
            EventsTheme(name="alpha", description="a", percent=50),
            EventsTheme(name="beta", description="b", percent=30),
            EventsTheme(name="gamma", description="c", percent=20),
        ]
    )
    quotas, problems = resolve_events_theme_balance(rules, 10)
    assert problems == []
    assert quotas == {"alpha": 5, "beta": 3, "gamma": 2}


def test_theme_balance_ties_go_to_declaration_order():
    rules = EventsRules(
        themes=[
            EventsTheme(name="first", description="a", count=1),
            EventsTheme(name="second", description="b", count=1),
            EventsTheme(name="third", description="c", count=1),
        ]
    )
    quotas, problems = resolve_events_theme_balance(rules, 10)
    assert problems == []
    assert quotas == {"first": 4, "second": 3, "third": 3}

    # Weights 1, 2, 3 at total 10: floors 1, 3, 5; leftover 1 goes to the
    # largest fractional remainder (theme "one", 0.667).
    rules = EventsRules(
        themes=[
            EventsTheme(name="one", description="a", count=1),
            EventsTheme(name="two", description="b", count=2),
            EventsTheme(name="three", description="c", count=3),
        ]
    )
    quotas, problems = resolve_events_theme_balance(rules, 10)
    assert problems == []
    assert quotas == {"one": 2, "two": 3, "three": 5}


def test_theme_balance_handles_zero_phrase_total():
    rules = EventsRules(
        themes=[
            EventsTheme(name="alpha", description="a", count=1),
            EventsTheme(name="beta", description="b", count=2),
        ]
    )
    quotas, problems = resolve_events_theme_balance(rules, 0)
    assert problems == []
    assert quotas == {"alpha": 0, "beta": 0}


def test_theme_balance_mixes_counts_and_percents_with_total_conversations():
    rules = EventsRules(
        themes=[
            EventsTheme(name="fixed", description="a", count=4),
            EventsTheme(name="share", description="b", percent=60),
        ]
    )
    quotas, problems = resolve_events_theme_balance(
        rules, 10, total_conversations=10
    )
    assert problems == []
    # Percent converts to 10 * 60 / 100 = 6; weights 4 and 6.
    assert quotas == {"fixed": 4, "share": 6}

    quotas, problems = resolve_events_theme_balance(rules, 100)
    assert quotas == {}
    assert len(problems) == 1
    error, fix = problems[0]
    assert "total_conversations" in error
    assert "edcsc.py rules set total_conversations" in fix


def test_theme_balance_zero_weights_is_a_problem():
    rules = EventsRules(
        themes=[
            EventsTheme(name="alpha", description="a", count=0),
            EventsTheme(name="beta", description="b", count=0),
        ]
    )
    quotas, problems = resolve_events_theme_balance(rules, 10)
    assert quotas == {}
    assert len(problems) == 1
    error, fix = problems[0]
    assert "sum to zero" in error
    assert "edcsc.py events rules theme-edit" in fix


def test_theme_balance_theme_without_allocation_is_a_problem():
    rules = EventsRules(
        themes=[
            EventsTheme(name="alpha", description="a", count=1),
            EventsTheme(name="beta", description="b"),
        ]
    )
    quotas, problems = resolve_events_theme_balance(rules, 10)
    assert quotas == {}
    assert any("neither count nor percent" in error for error, _ in problems)


def test_events_tags_registry_tables_are_aligned():
    assert len(events_tags.OWNED_TAGS) == 34
    assert len(set(events_tags.OWNED_TAGS)) == 34
    assert set(events_tags.EVENT_SHAPES) == set(events_tags.OWNED_TAGS)
    assert set(events_tags.WIKI_EVENT_TOKENS) == set(events_tags.OWNED_TAGS)
    assert set(events_tags.WIKI_EVENT_VOICES) == set(events_tags.OWNED_TAGS)
    assert set(events_tags.SNAPSHOT_TOKENS) == set(events_tags.OWNED_TAGS)
    assert set(events_tags.SNAPSHOT_VOICES) == set(events_tags.OWNED_TAGS)
    assert events_tags.PROBABILITY_TAG == "StationChatterMisc"
    assert set(events_tags.FORCE_TANNOY_TAGS) <= set(events_tags.OWNED_TAGS)


def test_effective_target_precedence_and_glob():
    rules = EventsRules(
        target_total=5,
        target_overrides=[
            TargetOverride(pattern="SocialSpace*", count=12),
            TargetOverride(pattern="socialspacechatterads", count=99),
        ],
    )
    assert effective_target(rules, "SocialSpaceChatterAds") == 12
    assert effective_target(rules, "StationChatterMisc") == 5
    assert matched_override(rules, "SocialSpaceChatterAds") == "SocialSpace*"
    assert matched_override(rules, "StationChatterMisc") is None


def test_resolve_events_targets_reports_unresolved_tags():
    rules = EventsRules()
    targets, problems = resolve_events_targets(rules, ("A", "B"))
    assert targets == {}
    assert problems == [
        (
            "no effective target for A",
            "set target_total or add a target override matching A",
        ),
        (
            "no effective target for B",
            "set target_total or add a target override matching B",
        ),
    ]

    resolved = EventsRules(
        target_overrides=[
            TargetOverride(pattern="A", count=3),
            TargetOverride(pattern="B", count=0),
        ]
    )
    targets, problems = resolve_events_targets(resolved, ("A", "B"))
    assert problems == []
    assert targets == {"A": 3, "B": 0}


def test_load_rules_still_validates_space_chatter_file(tmp_path):
    path = tmp_path / SPACE_RULES_FILE_NAME
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(RulesError):
        load_rules(path)
