"""Hermetic tests for the copilot-events rules model, balances and targets.

The schema pinned here is exactly the twelve keys of the design's rules model:

    label, personality, tone, themes, filters, target_total, target_overrides,
    replace_shipped, banned_words, lore_sources, canon_as_reality, language

Every filesystem test uses ``tmp_path`` so no real EDCoPilot or content folder
is touched.
"""

from __future__ import annotations

import inspect
import json

import pytest

from edcpe.state.rules import (
    DEFAULT_TARGET_CAPS,
    DEFAULT_TARGET_TOTAL,
    FILTER_KEYS,
    LIST_KEYS,
    SCALAR_KEYS,
    SCHEMA_KEYS,
    TARGET_OVERRIDE_KEYS,
    THEME_KEYS,
    VARIATION_LEVERS_MIN,
    VARIATION_TARGET_WARNING,
    FilterQuota,
    Rules,
    RulesError,
    TargetOverride,
    Theme,
    _filter_problems,
    default_rules,
    default_target_cap,
    default_target_cap_applies,
    effective_target,
    format_rules_json,
    load_rules,
    matched_override,
    resolve_filter_balance,
    resolve_targets,
    resolve_theme_balance,
    rules_problems,
    save_rules,
    variation_warnings,
)

EXPECTED_SCHEMA_KEYS = (
    "label",
    "personality",
    "tone",
    "themes",
    "filters",
    "target_total",
    "target_overrides",
    "replace_shipped",
    "banned_words",
    "lore_sources",
    "canon_as_reality",
    "language",
)
EXPECTED_TARGET_OVERRIDE_KEYS = ("pattern", "count")
EXPECTED_THEME_KEYS = ("name", "description", "lore", "count", "percent")
EXPECTED_FILTER_KEYS = ("name", "count", "percent")
EXPECTED_LIST_KEYS = ("personality", "tone", "banned_words", "lore_sources")
EXPECTED_SCALAR_KEYS = (
    "label",
    "target_total",
    "replace_shipped",
    "canon_as_reality",
    "language",
)


def default_document() -> dict:
    return {
        "label": "",
        "personality": [],
        "tone": [],
        "themes": [],
        "filters": [],
        "target_total": 5,
        "target_overrides": [],
        "replace_shipped": False,
        "banned_words": [],
        "lore_sources": [],
        "canon_as_reality": True,
        "language": "English",
    }


def valid_rules(**overrides) -> Rules:
    """A rules document with the two required non-empty pieces filled in."""
    base = {
        "personality": ["Edie is a salty old spacer."],
        "themes": [
            Theme(name="life", description="Everyday life in the black.", count=2)
        ],
    }
    base.update(overrides)
    return Rules(**base)


def theme_dict(**overrides) -> dict:
    base = {
        "name": "exploration",
        "description": "Strange worlds and deep space.",
        "lore": "",
        "count": 2,
        "percent": None,
    }
    base.update(overrides)
    return base


def filter_dict(**overrides) -> dict:
    base = {"name": "profanity", "count": 2, "percent": None}
    base.update(overrides)
    return base


def write_json(path, document) -> None:
    path.write_text(json.dumps(document), encoding="utf-8")


def test_schema_key_constants():
    assert SCHEMA_KEYS == EXPECTED_SCHEMA_KEYS
    assert len(SCHEMA_KEYS) == 12
    assert TARGET_OVERRIDE_KEYS == EXPECTED_TARGET_OVERRIDE_KEYS
    assert THEME_KEYS == EXPECTED_THEME_KEYS
    assert FILTER_KEYS == EXPECTED_FILTER_KEYS
    assert LIST_KEYS == EXPECTED_LIST_KEYS
    assert SCALAR_KEYS == EXPECTED_SCALAR_KEYS
    assert DEFAULT_TARGET_TOTAL == 5


def test_default_rules_document_and_isolated_lists():
    rules = default_rules()
    assert list(rules.to_dict()) == list(SCHEMA_KEYS)
    assert rules.to_dict() == default_document()
    assert Rules().to_dict() == default_document()

    fresh = default_rules()
    fresh.personality.append("warm")
    fresh.tone.append("dry")
    fresh.filters.append(FilterQuota(name="profanity", count=1))
    assert default_rules().personality == []
    assert default_rules().tone == []
    assert default_rules().filters == []


def test_missing_file_loads_defaults(tmp_path):
    path = tmp_path / "missing.rules.json"
    rules = load_rules(path)
    assert rules.to_dict() == default_document()
    assert list(rules.to_dict()) == list(SCHEMA_KEYS)


def test_round_trip_bom_unknown_keys_and_at_pattern(tmp_path):
    path = tmp_path / "profile.json"
    document = {
        "label": "Grumpy Sailor",
        "personality": ["Salty old spacer.", "Loyal and blunt."],
        "tone": ["dry", "warm"],
        "themes": [theme_dict(lore="Old lore.", extra_theme="ignored")],
        "filters": [filter_dict(name="cmdrismale", count=1, percent=None)],
        "target_total": 5,
        "target_overrides": [
            {"pattern": "@Event*", "count": 0, "extra_override": 1}
        ],
        "replace_shipped": True,
        "banned_words": ["bleep"],
        "lore_sources": ["context/"],
        "canon_as_reality": False,
        "language": "Français",
        "mystery": {"anything": True},
    }
    path.write_text(json.dumps(document), encoding="utf-8-sig")

    rules = load_rules(path)
    assert rules.label == "Grumpy Sailor"
    assert rules.personality == ["Salty old spacer.", "Loyal and blunt."]
    assert rules.tone == ["dry", "warm"]
    assert rules.themes == [
        Theme(
            name="exploration",
            description="Strange worlds and deep space.",
            lore="Old lore.",
            count=2,
            percent=None,
        )
    ]
    assert rules.filters == [
        FilterQuota(name="CMDRisMale", count=1, percent=None)
    ]
    assert rules.target_overrides == [
        TargetOverride(pattern="Event*", count=0)
    ]
    assert rules.replace_shipped is True
    assert rules.banned_words == ["bleep"]
    assert rules.lore_sources == ["context/"]
    assert rules.canon_as_reality is False
    assert rules.language == "Français"

    save_rules(path, rules)
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in raw
    assert raw.endswith(b"\n")
    assert not raw.endswith(b"\n\n")
    text = raw.decode("utf-8")
    assert text == format_rules_json(rules)
    assert "Français" in text
    assert "\\u" not in text

    saved = json.loads(text)
    assert list(saved) == list(SCHEMA_KEYS)
    assert "mystery" not in saved
    assert list(saved["target_overrides"][0]) == list(TARGET_OVERRIDE_KEYS)
    assert "extra_override" not in saved["target_overrides"][0]
    assert saved["target_overrides"][0]["pattern"] == "Event*"
    assert list(saved["themes"][0]) == list(THEME_KEYS)
    assert "extra_theme" not in saved["themes"][0]
    assert list(saved["filters"][0]) == list(FILTER_KEYS)
    assert saved["filters"][0]["name"] == "CMDRisMale"

    assert load_rules(path) == rules


def test_load_target_total_null(tmp_path):
    path = tmp_path / "rules.json"
    write_json(path, {"target_total": None})
    assert load_rules(path).target_total is None


def test_load_rejects_corrupt_json_and_bad_types_naming_path(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(RulesError) as raised:
        load_rules(path)
    assert str(path) in str(raised.value)

    path.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(RulesError) as raised:
        load_rules(path)
    assert str(path) in str(raised.value)

    bad_documents = [
        ({"label": 5}, "label"),
        ({"replace_shipped": "yes"}, "replace_shipped"),
        ({"target_total": -1}, "target_total"),
        ({"target_total": "8"}, "target_total"),
        ({"target_total": True}, "target_total"),
        ({"personality": "x"}, "personality"),
        ({"personality": ["ok", 5]}, "personality"),
        ({"personality": ["  "]}, "personality"),
        ({"tone": "dry"}, "tone"),
        ({"tone": [1]}, "tone"),
        ({"banned_words": [""]}, "banned_words"),
        ({"banned_words": [3]}, "banned_words"),
        ({"lore_sources": ["   "]}, "lore_sources"),
        ({"target_overrides": "nope"}, "target_overrides"),
        ({"target_overrides": ["nope"]}, "target_overrides"),
        ({"target_overrides": [{"pattern": "  ", "count": 1}]}, "pattern"),
        ({"target_overrides": [{"pattern": "@", "count": 1}]}, "pattern"),
        ({"target_overrides": [{"pattern": "X", "count": -1}]}, "count"),
        ({"target_overrides": [{"pattern": "X", "count": True}]}, "count"),
        ({"themes": {}}, "themes"),
        ({"themes": "nope"}, "themes"),
        ({"themes": [theme_dict(name="a"), theme_dict(name="A")]}, "duplicate"),
        ({"themes": [theme_dict(name="  ")]}, "name"),
        ({"themes": [theme_dict(description="  ")]}, "description"),
        ({"themes": [theme_dict(lore=5)]}, "lore"),
        ({"themes": [theme_dict(count=None, percent=None)]}, "count"),
        ({"themes": [theme_dict(count=1, percent=50)]}, "both"),
        ({"themes": [theme_dict(count=-1)]}, "count"),
        ({"themes": [theme_dict(count=True)]}, "count"),
        ({"themes": [theme_dict(count=None, percent=0)]}, "percent"),
        ({"themes": [theme_dict(count=None, percent=101)]}, "percent"),
        ({"filters": {}}, "filters"),
        ({"filters": "nope"}, "filters"),
        ({"filters": ["nope"]}, "filters"),
        ({"filters": [filter_dict(name="  ")]}, "name"),
        (
            {
                "filters": [
                    filter_dict(name="profanity", count=1),
                    filter_dict(name="PROFANITY", count=2),
                ]
            },
            "duplicate",
        ),
        (
            {
                "filters": [
                    filter_dict(name="cmdrismale", count=1),
                    filter_dict(name="CMDRisMale", count=2),
                ]
            },
            "duplicate",
        ),
        ({"filters": [filter_dict(count=None, percent=None)]}, "count"),
        ({"filters": [filter_dict(count=1, percent=50)]}, "both"),
        ({"filters": [filter_dict(count=-1)]}, "count"),
        ({"filters": [filter_dict(count=None, percent=0)]}, "percent"),
        ({"filters": [filter_dict(count=None, percent=101)]}, "percent"),
        ({"canon_as_reality": 1}, "canon_as_reality"),
        ({"language": "  "}, "language"),
        ({"language": 5}, "language"),
    ]
    for document, fragment in bad_documents:
        write_json(path, document)
        with pytest.raises(RulesError) as raised:
            load_rules(path)
        message = str(raised.value)
        assert str(path) in message, (document, message)
        assert fragment in message, (document, message)


def test_load_keeps_unknown_filter_names_for_problems(tmp_path):
    path = tmp_path / "rules.json"
    write_json(path, {"filters": [{"name": "bogusfilter", "count": 1}]})
    rules = load_rules(path)
    assert rules.filters == [
        FilterQuota(name="bogusfilter", count=1, percent=None)
    ]
    problems = rules_problems(rules)
    assert any(
        "filters[0] (bogusfilter) is not one of the 21 allowed filters" in error
        for error, _ in problems
    ), problems


def test_effective_target_precedence_case_insensitive_and_fallback():
    rules = Rules(
        target_total=5,
        target_overrides=[
            TargetOverride(pattern="Event*", count=2),
            TargetOverride(pattern="eventdocked", count=9),
        ],
    )
    assert effective_target(rules, "EventDocked") == 2
    assert matched_override(rules, "EventDocked") == "Event*"
    assert effective_target(rules, "FSSEarthlikeWorldDiscovered") == 5
    assert matched_override(rules, "FSSEarthlikeWorldDiscovered") is None

    case_insensitive = Rules(
        target_overrides=[TargetOverride(pattern="EXITFIRE*", count=0)]
    )
    assert effective_target(case_insensitive, "ExitFireZone") == 0
    assert matched_override(case_insensitive, "ExitFireZone") == "EXITFIRE*"

    no_targets = Rules(target_total=None)
    assert effective_target(no_targets, "AnyTag") is None
    assert matched_override(no_targets, "AnyTag") is None


CAPPED_TAGS = (
    "DefaultCommanderAddress",
    "AdditionalCommanderAddressMale",
    "AdditionalCommanderAddressFemale",
    "AdditionalCommanderAddressNonGender",
    "ConfirmedCommander",
)


def test_default_target_caps_map_and_helpers():
    assert DEFAULT_TARGET_CAPS == {tag: 2 for tag in CAPPED_TAGS}
    for tag in CAPPED_TAGS:
        assert default_target_cap(tag) == 2
    assert default_target_cap("FSSEarthlikeWorldDiscovered") is None
    assert default_target_cap("EventDocked") is None

    rules = default_rules()
    for tag in CAPPED_TAGS:
        assert default_target_cap_applies(rules, tag) is True
    assert default_target_cap_applies(rules, "EventDocked") is False
    # The cap only bites when target_total is an integer greater than the cap.
    assert default_target_cap_applies(Rules(target_total=2), "ConfirmedCommander") is False
    assert default_target_cap_applies(Rules(target_total=1), "ConfirmedCommander") is False
    assert default_target_cap_applies(Rules(target_total=0), "ConfirmedCommander") is False
    assert default_target_cap_applies(Rules(target_total=None), "ConfirmedCommander") is False
    overridden = Rules(
        target_total=5,
        target_overrides=[TargetOverride("ConfirmedCommander", 4)],
    )
    assert default_target_cap_applies(overridden, "ConfirmedCommander") is False
    assert default_target_cap_applies(overridden, "DefaultCommanderAddress") is True


def test_effective_target_caps_short_tags_at_two_by_default():
    rules = default_rules()
    assert rules.target_total == DEFAULT_TARGET_TOTAL == 5
    for tag in CAPPED_TAGS:
        assert effective_target(rules, tag) == 2
    assert effective_target(rules, "FSSEarthlikeWorldDiscovered") == 5
    assert effective_target(rules, "EventDocked") == 5
    assert matched_override(rules, "DefaultCommanderAddress") is None

    one = Rules(target_total=1)
    for tag in CAPPED_TAGS:
        assert effective_target(one, tag) == 1
    assert effective_target(one, "EventDocked") == 1

    zero = Rules(target_total=0)
    for tag in CAPPED_TAGS:
        assert effective_target(zero, tag) == 0
    assert effective_target(zero, "EventDocked") == 0

    no_total = Rules(target_total=None)
    for tag in CAPPED_TAGS:
        assert effective_target(no_total, tag) is None
    assert effective_target(no_total, "EventDocked") is None

    exact = Rules(target_total=2)
    for tag in CAPPED_TAGS:
        assert effective_target(exact, tag) == 2
    assert effective_target(exact, "EventDocked") == 2


def test_effective_target_overrides_win_over_the_default_cap():
    explicit = Rules(
        target_total=5,
        target_overrides=[TargetOverride("ConfirmedCommander", 4)],
    )
    assert effective_target(explicit, "ConfirmedCommander") == 4
    assert effective_target(explicit, "DefaultCommanderAddress") == 2
    assert matched_override(explicit, "ConfirmedCommander") == "ConfirmedCommander"

    broad = Rules(
        target_total=5,
        target_overrides=[TargetOverride("*", 4)],
    )
    for tag in CAPPED_TAGS:
        assert effective_target(broad, tag) == 4
    assert effective_target(broad, "EventDocked") == 4

    excluded = Rules(
        target_total=5,
        target_overrides=[TargetOverride("DefaultCommanderAddress", 0)],
    )
    assert effective_target(excluded, "DefaultCommanderAddress") == 0
    assert effective_target(excluded, "ConfirmedCommander") == 2

    zero_total_override = Rules(
        target_total=0,
        target_overrides=[TargetOverride("ConfirmedCommander", 4)],
    )
    assert effective_target(zero_total_override, "ConfirmedCommander") == 4
    assert effective_target(zero_total_override, "EventDocked") == 0


def test_rules_problems_aggregates_unresolved_tags_once():
    rules = Rules(
        target_total=None,
        personality=["Salty spacer."],
        themes=[Theme(name="life", description="Daily life.", count=2)],
        target_overrides=[TargetOverride(pattern="A", count=1)],
    )
    problems = rules_problems(rules, ("A", "B"))
    unresolved = [
        (error, fix)
        for error, fix in problems
        if "no effective target" in error
    ]
    assert len(unresolved) == 1
    error, fix = unresolved[0]
    assert "1 owned tag(s)" in error
    assert "@B" in error
    assert fix == (
        "set target_total with: edcpe.py rules set target_total <count>, or "
        "add an override with: edcpe.py rules target-add <pattern> <count>"
    )

    several = valid_rules(target_total=None)
    problems = rules_problems(
        several, ("A", "B", "C", "D", "E")
    )
    unresolved = [pair for pair in problems if "no effective target" in pair[0]]
    assert len(unresolved) == 1
    error = unresolved[0][0]
    assert "5 owned tag(s)" in error
    assert "(e.g. @A, @B, @C)" in error
    assert "@D" not in error and "@E" not in error

    no_target_problems = valid_rules(target_total=0)
    assert [
        pair
        for pair in rules_problems(no_target_problems, ("A", "B"))
        if "no effective target" in pair[0]
    ] == []


def test_resolve_targets_maps_targets_and_reports_problems():
    rules = Rules(
        target_total=None,
        personality=["Salty spacer."],
        themes=[Theme(name="life", description="Daily life.", count=2)],
        target_overrides=[
            TargetOverride(pattern="A*", count=2),
            TargetOverride(pattern="B*", count=0),
        ],
    )
    targets, problems = resolve_targets(rules, ("A1", "B1", "C1", "C2"))
    assert targets == {"A1": 2, "B1": 0}
    unresolved = [pair for pair in problems if "no effective target" in pair[0]]
    assert [error for error, _ in unresolved] == [
        "no effective target for tag C1",
        "no effective target for tag C2",
    ]
    for _, fix in unresolved:
        assert fix == (
            "set target_total with: edcpe.py rules set target_total <count>, "
            "or add an override with: edcpe.py rules target-add <pattern> "
            "<count>"
        )

    clean = valid_rules(target_total=4)
    targets, problems = resolve_targets(clean, ("A", "B"))
    assert targets == {"A": 4, "B": 4}
    assert problems == []


def test_theme_balance_counts_percents_remainders_and_errors():
    counts = Rules(
        themes=[
            Theme(name="a", description="d", count=1),
            Theme(name="b", description="d", count=3),
        ]
    )
    quotas, problems = resolve_theme_balance(counts, 8)
    assert problems == []
    assert quotas == {"a": 2, "b": 6}
    assert list(quotas) == ["a", "b"]

    percents = Rules(
        themes=[
            Theme(name="a", description="d", percent=33.3),
            Theme(name="b", description="d", percent=66.7),
        ]
    )
    quotas, problems = resolve_theme_balance(percents, 10)
    assert problems == []
    assert quotas == {"a": 3, "b": 7}

    mixed = Rules(
        themes=[
            Theme(name="a", description="d", count=2),
            Theme(name="b", description="d", percent=50),
        ]
    )
    quotas, problems = resolve_theme_balance(mixed, 10)
    assert quotas == {}
    assert problems
    joined = " ".join(error + " " + fix for error, fix in problems)
    assert "themes mix count and percent allocation" in joined
    assert "use all counts or all percents" in joined
    assert "edcpe.py" in joined

    zero = Rules(
        themes=[
            Theme(name="a", description="d", count=0),
            Theme(name="b", description="d", count=0),
        ]
    )
    quotas, problems = resolve_theme_balance(zero, 10)
    assert quotas == {}
    assert any(
        "theme weights sum to zero" in error for error, _ in problems
    )

    quotas, problems = resolve_theme_balance(Rules(), 10)
    assert quotas == {}
    assert problems[0][0] == "no themes are configured"
    assert "edcpe.py" in problems[0][1]

    quotas, problems = resolve_theme_balance(
        Rules(themes=[Theme(name="a", description="d", count=1)]), -1
    )
    assert quotas == {}
    assert problems and "non-negative integer" in problems[0][0]


def test_rules_problems_empty_themes_reports_once():
    rules = Rules(personality=["Salty spacer."], themes=[])
    problems = rules_problems(rules)
    assert [error for error, _ in problems].count("no themes are configured") == 1
    fix = next(fix for error, fix in problems if error == "no themes are configured")
    assert "edcpe.py" in fix


def test_personality_validation():
    empty = valid_rules(personality=[])
    assert any(
        error == "personality is empty"
        for error, _ in rules_problems(empty)
    )

    good = valid_rules(personality=["Edie is a salty old spacer."])
    assert rules_problems(good) == []

    blank_item = valid_rules(personality=["ok", "  "])
    problems = rules_problems(blank_item)
    assert any("personality[1]" in error for error, _ in problems)
    assert not any(error == "personality is empty" for error, _ in problems)

    non_list = valid_rules(personality="x")
    assert any("personality" in error for error, _ in rules_problems(non_list))


def test_filters_validation_and_canonicalisation():
    valid = valid_rules(
        filters=[
            FilterQuota(name="allbusiness", count=2),
            FilterQuota(name="notranslate", percent=10),
        ]
    )
    assert rules_problems(valid) == []
    assert rules_problems(valid_rules(filters=[])) == []

    unknown = valid_rules(
        filters=[FilterQuota(name="bogusfilter", count=1)]
    )
    problems = rules_problems(unknown)
    match = [
        (error, fix)
        for error, fix in problems
        if "not one of the 21 allowed filters" in error
    ]
    assert len(match) == 1
    error, fix = match[0]
    assert error == (
        "filters[0] (bogusfilter) is not one of the 21 allowed filters"
    )
    assert fix.startswith("use one of: ")
    assert "allbusiness" in fix
    assert "profanity" in fix

    duplicate = valid_rules(
        filters=[
            FilterQuota(name="profanity", count=1),
            FilterQuota(name="PROFANITY", count=2),
        ]
    )
    assert any(
        "duplicate filter name" in error
        for error, _ in rules_problems(duplicate)
    )

    blank = valid_rules(filters=[FilterQuota(name="  ", count=1)])
    assert any(
        "filters[0]" in error and "name must be a non-empty string" in error
        for error, _ in rules_problems(blank)
    )

    bad_percent = valid_rules(
        filters=[FilterQuota(name="profanity", percent=0)]
    )
    problems = rules_problems(bad_percent)
    assert any(
        "percent" in error and "edcpe.py rules filter-edit" in fix
        for error, fix in problems
    )

    not_list = valid_rules(filters={"name": "profanity"})
    problems = rules_problems(not_list)
    assert any(
        "filters must be a list of objects" in error for error, _ in problems
    )


def test_filter_problems_helper_directly():
    assert _filter_problems([]) == []
    assert _filter_problems("nope")[0][0] == "filters must be a list of objects"
    assert any(
        "both count and percent" in error
        for error, _ in _filter_problems(
            [FilterQuota(name="profanity", count=1, percent=10)]
        )
    )
    assert any(
        "percent" in error
        for error, _ in _filter_problems(
            [FilterQuota(name="profanity", percent=101)]
        )
    )


def test_resolve_filter_balance_counts_percents_and_errors():
    quotas, problems = resolve_filter_balance(
        valid_rules(filters=[FilterQuota(name="profanity", count=2)]), 10
    )
    assert problems == []
    assert quotas == {"profanity": 2}

    quotas, problems = resolve_filter_balance(
        valid_rules(filters=[FilterQuota(name="profanity", percent=15)]), 10
    )
    assert problems == []
    assert quotas == {"profanity": 1}

    quotas, problems = resolve_filter_balance(
        valid_rules(
            filters=[
                FilterQuota(name="profanity", count=3),
                FilterQuota(name="alcohol", percent=20),
            ]
        ),
        10,
    )
    assert problems == []
    assert quotas == {"profanity": 3, "alcohol": 2}
    assert list(quotas) == ["profanity", "alcohol"]

    quotas, problems = resolve_filter_balance(
        valid_rules(filters=[FilterQuota(name="profanity", count=0)]), 10
    )
    assert problems == []
    assert quotas == {"profanity": 0}

    quotas, problems = resolve_filter_balance(valid_rules(filters=[]), 10)
    assert (quotas, problems) == ({}, [])

    for percent in (0, 101):
        quotas, problems = resolve_filter_balance(
            valid_rules(
                filters=[FilterQuota(name="profanity", percent=percent)]
            ),
            10,
        )
        assert quotas == {}
        assert any(
            "percent" in error for error, _ in problems
        ), (percent, problems)

    quotas, problems = resolve_filter_balance(
        valid_rules(filters=[FilterQuota(name="profanity", count=1)]), -1
    )
    assert quotas == {}
    assert problems and "non-negative integer" in problems[0][0]

    # No sum cap: overlapping filters may each exceed half the total.
    quotas, problems = resolve_filter_balance(
        valid_rules(
            filters=[
                FilterQuota(name="profanity", percent=80),
                FilterQuota(name="alcohol", percent=80),
            ]
        ),
        10,
    )
    assert problems == []
    assert quotas == {"profanity": 8, "alcohol": 8}

    # Keys are canonicalised case-insensitively.
    quotas, problems = resolve_filter_balance(
        valid_rules(filters=[FilterQuota(name="cmdrismale", count=1)]), 10
    )
    assert problems == []
    assert quotas == {"CMDRisMale": 1}

    quotas, problems = resolve_filter_balance(
        valid_rules(filters=[FilterQuota(name="bogusfilter", count=1)]), 10
    )
    assert quotas == {}
    assert any("not one of the 21 allowed filters" in error for error, _ in problems)


def test_variation_warning_constants():
    assert VARIATION_TARGET_WARNING == 8
    assert VARIATION_LEVERS_MIN == 4


def test_variation_warnings_default_rules_and_targets_pass():
    assert variation_warnings(default_rules(), {"TagA": 5, "TagB": 5}) == []


def test_variation_warnings_target_at_the_threshold_is_quiet():
    # 1 positive filter + 1 theme + 1 personality = 3 levers would warn,
    # but 8 is not greater than the warning threshold.
    rules = valid_rules(filters=[FilterQuota(name="profanity", count=1)])
    assert variation_warnings(rules, {"TagA": 8}) == []


def test_variation_warnings_target_nine_warns_when_levers_are_short():
    rules = valid_rules(filters=[FilterQuota(name="profanity", count=1)])
    warnings = variation_warnings(rules, {"TagA": 9})
    assert len(warnings) == 1
    text = warnings[0]
    assert text.startswith("1 tag(s) request more than 8 line(s)")
    assert "(e.g. @TagA=9)" in text
    assert (
        "with 1 filter register(s) carrying lines, 1 theme(s) and 1 "
        "personality statement(s)" in text
    )


def test_variation_warnings_target_twelve_names_tag_and_command():
    rules = Rules(
        personality=["Edie is salty."],
        themes=[Theme(name="life", description="Daily life.", count=1)],
    )
    warnings = variation_warnings(rules, {"TagA": 12})
    assert len(warnings) == 1
    text = warnings[0]
    assert "1 tag(s) request more than 8 line(s)" in text
    assert "(e.g. @TagA=12)" in text
    assert (
        "with 0 filter register(s) carrying lines, 1 theme(s) and 1 "
        "personality statement(s)" in text
    )
    assert "lines are likely to repeat" in text
    assert "edcpe.py rules target-add <pattern> <count>" in text


def test_variation_warnings_zero_filters_warn_despite_many_themes():
    rules = Rules(
        personality=["a", "b", "c", "d"],
        themes=[
            Theme(name=f"t{index}", description="d", count=1)
            for index in range(4)
        ],
    )
    warnings = variation_warnings(rules, {"TagA": 12})
    assert len(warnings) == 1
    assert "0 filter register(s) carrying lines" in warnings[0]


def test_variation_warnings_four_levers_are_enough():
    rules = Rules(
        personality=["a", "b"],
        themes=[Theme(name="life", description="d", count=1)],
        filters=[FilterQuota(name="profanity", count=1)],
    )
    assert variation_warnings(rules, {"TagA": 12}) == []


def test_variation_warnings_three_levers_warn():
    rules = Rules(
        personality=["a"],
        themes=[Theme(name="life", description="d", count=1)],
        filters=[FilterQuota(name="profanity", count=1)],
    )
    warnings = variation_warnings(rules, {"TagA": 12})
    assert len(warnings) == 1
    assert (
        "1 filter register(s) carrying lines, 1 theme(s) and 1 "
        "personality statement(s)" in warnings[0]
    )


def test_variation_warnings_zero_planned_filter_is_not_a_lever():
    # 1 positive filter + 1 theme + 1 personality = 3 levers; the alcohol
    # filter plans 0 lines so it must not count as a fourth lever.
    rules = Rules(
        personality=["a"],
        themes=[Theme(name="life", description="d", count=1)],
        filters=[
            FilterQuota(name="profanity", count=1),
            FilterQuota(name="alcohol", count=0),
        ],
    )
    warnings = variation_warnings(rules, {"TagA": 12})
    assert len(warnings) == 1
    assert "1 filter register(s) carrying lines" in warnings[0]


def test_variation_warnings_percent_filter_flooring_to_zero_is_not_a_lever():
    # 1% of 12 floors to 0 planned lines, so it is not a positive filter
    # register and does not add a fourth lever (1 count filter + 1 theme +
    # 1 personality = 3 levers would warn).
    rules = Rules(
        personality=["a"],
        themes=[Theme(name="life", description="d", count=1)],
        filters=[
            FilterQuota(name="profanity", count=1),
            FilterQuota(name="alcohol", percent=1),
        ],
    )
    warnings = variation_warnings(rules, {"TagA": 12})
    assert len(warnings) == 1
    assert "1 filter register(s) carrying lines" in warnings[0]


def test_variation_warnings_many_high_tags_show_five_examples_then_rest():
    targets = {f"Tag{index}": 12 for index in range(1, 8)}
    rules = Rules(
        personality=["a"],
        themes=[Theme(name="life", description="d", count=1)],
    )
    warnings = variation_warnings(rules, targets)
    assert len(warnings) == 1
    text = warnings[0]
    assert "7 tag(s) request more than 8 line(s)" in text
    assert (
        "(e.g. @Tag1=12, @Tag2=12, @Tag3=12, @Tag4=12, @Tag5=12, "
        "and 2 more)" in text
    )
    assert "@Tag6" not in text and "@Tag7" not in text


def test_variation_warnings_returns_at_most_one_warning_string():
    targets = {f"Tag{index}": 12 for index in range(10)}
    rules = Rules(
        personality=["a"],
        themes=[Theme(name="life", description="d", count=1)],
    )
    warnings = variation_warnings(rules, targets)
    assert len(warnings) == 1
    assert isinstance(warnings[0], str)


def test_variation_warnings_skips_an_invalid_filter_plan():
    rules = Rules(
        personality=["a"],
        themes=[Theme(name="life", description="d", count=1)],
        filters=[FilterQuota(name="profanity", count=1, percent=10)],
    )
    assert variation_warnings(rules, {"TagA": 12}) == []


def test_validation_messages_use_edcpe_not_edcfc():
    bad_rules = valid_rules(
        themes=[Theme(name="bad", description="d", percent=0)],
        filters=[FilterQuota(name="profanity", percent=0)],
    )
    fixes = "\n".join(fix for _, fix in rules_problems(bad_rules))
    assert "edcpe.py" in fixes
    assert "edcpe.py rules theme-edit" in fixes
    assert "edcpe.py rules filter-edit" in fixes

    source = inspect.getsource(
        inspect.getmodule(rules_problems)
    )
    assert "edcfc" not in source.lower()
