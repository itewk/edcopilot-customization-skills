"""Hermetic tests for the fleet-carrier-chatter rules model, balances and targets.

The schema pinned here is exactly the fifteen keys of the design's rules
model:

    replace_shipped, target_total, target_overrides, own_fc_ads,
    own_fc_chatter, themes, plots, visitor_plots, tone, visitor_tone,
    installed_services, banned_words, lore_sources, canon_as_reality, language

Every test uses ``tmp_path`` so no real EDCoPilot or content folder is touched.
"""

from __future__ import annotations

import json

import pytest

from edcfc.state.tags import SERVICE_TOKENS

from edcfc.state.rules import (
    DEFAULT_TONE_RULE,
    LIST_KEYS,
    OWN_FC_MODES,
    PLOT_KEYS,
    SCALAR_KEYS,
    SCHEMA_KEYS,
    TARGET_OVERRIDE_KEYS,
    THEME_KEYS,
    Plot,
    Rules,
    RulesError,
    TargetOverride,
    Theme,
    default_rules,
    effective_target,
    format_rules_json,
    load_rules,
    matched_override,
    resolve_plot_balance,
    resolve_targets,
    resolve_theme_balance,
    rules_problems,
    save_rules,
)

EXPECTED_SCHEMA_KEYS = (
    "replace_shipped",
    "target_total",
    "target_overrides",
    "own_fc_ads",
    "own_fc_chatter",
    "themes",
    "plots",
    "visitor_plots",
    "tone",
    "visitor_tone",
    "installed_services",
    "banned_words",
    "lore_sources",
    "canon_as_reality",
    "language",
)

EXPECTED_TARGET_OVERRIDE_KEYS = ("pattern", "count")
EXPECTED_THEME_KEYS = ("name", "description", "lore", "count", "percent")
EXPECTED_PLOT_KEYS = ("name", "description", "lore", "count", "percent", "tags")
EXPECTED_LIST_KEYS = (
    "tone",
    "visitor_tone",
    "installed_services",
    "banned_words",
    "lore_sources",
)
EXPECTED_SCALAR_KEYS = (
    "replace_shipped",
    "target_total",
    "own_fc_ads",
    "own_fc_chatter",
    "visitor_plots",
    "canon_as_reality",
    "language",
)
EXPECTED_OWN_FC_MODES = ("exclusive", "additional")

ADS_EXCLUSIVE = "SocialSpaceChatterAdsOwnFCExclusive"
ADS_ADDITIONAL = "SocialSpaceChatterAdsOwnFCAdditional"
CHATTER_EXCLUSIVE = "SocialSpaceChatterOwnFCExclusive"
CHATTER_ADDITIONAL = "SocialSpaceChatterOwnFCAdditional"


def default_document() -> dict:
    return {
        "replace_shipped": False,
        "target_total": None,
        "target_overrides": [],
        "own_fc_ads": "exclusive",
        "own_fc_chatter": "exclusive",
        "themes": [],
        "plots": [],
        "visitor_plots": False,
        "tone": [DEFAULT_TONE_RULE],
        "visitor_tone": [],
        "installed_services": [],
        "banned_words": [],
        "lore_sources": [],
        "canon_as_reality": True,
        "language": "English",
    }


def theme_dict(**overrides) -> dict:
    base = {
        "name": "carrier-life",
        "description": "Everyday life aboard a carrier.",
        "lore": "",
        "count": 4,
        "percent": None,
    }
    base.update(overrides)
    return base


def plot_dict(**overrides) -> dict:
    base = {
        "name": "lost-child",
        "description": "A child keeps getting lost aboard the carrier.",
        "lore": "",
        "count": None,
        "percent": 10,
        "tags": [],
    }
    base.update(overrides)
    return base


def write_json(path, document) -> None:
    path.write_text(json.dumps(document), encoding="utf-8")


def test_schema_key_constants():
    assert SCHEMA_KEYS == EXPECTED_SCHEMA_KEYS
    assert len(SCHEMA_KEYS) == 15
    assert TARGET_OVERRIDE_KEYS == EXPECTED_TARGET_OVERRIDE_KEYS
    assert THEME_KEYS == EXPECTED_THEME_KEYS
    assert PLOT_KEYS == EXPECTED_PLOT_KEYS
    assert LIST_KEYS == EXPECTED_LIST_KEYS
    assert SCALAR_KEYS == EXPECTED_SCALAR_KEYS
    assert OWN_FC_MODES == EXPECTED_OWN_FC_MODES


def test_default_rules_have_15_key_schema_and_new_defaults():
    assert SCHEMA_KEYS == EXPECTED_SCHEMA_KEYS
    assert list(default_rules().to_dict()) == list(EXPECTED_SCHEMA_KEYS)

    rules = default_rules()
    assert rules.replace_shipped is False
    assert rules.target_total is None
    assert rules.target_overrides == []
    assert rules.own_fc_ads == "exclusive"
    assert rules.own_fc_chatter == "exclusive"
    assert rules.themes == []
    assert rules.plots == []
    assert rules.visitor_plots is False
    assert rules.tone == [DEFAULT_TONE_RULE]
    assert rules.visitor_tone == []
    assert rules.installed_services == []
    assert rules.banned_words == []
    assert rules.lore_sources == []
    assert rules.canon_as_reality is True
    assert rules.language == "English"
    assert rules.to_dict() == default_document()
    assert list(rules.to_dict()) == list(SCHEMA_KEYS)

    fresh = default_rules()
    fresh.visitor_tone.append("brisk")
    fresh.installed_services.append("fcrefuel")
    assert default_rules().visitor_tone == []
    assert default_rules().installed_services == []


def test_missing_file_loads_defaults(tmp_path):
    path = tmp_path / "missing.rules.json"
    rules = load_rules(path)

    assert rules.replace_shipped is False
    assert rules.target_total is None
    assert rules.target_overrides == []
    assert rules.own_fc_ads == "exclusive"
    assert rules.own_fc_chatter == "exclusive"
    assert rules.themes == []
    assert rules.plots == []
    assert rules.visitor_plots is False
    assert rules.tone == [DEFAULT_TONE_RULE]
    assert rules.visitor_tone == []
    assert rules.installed_services == []
    assert rules.banned_words == []
    assert rules.lore_sources == []
    assert rules.canon_as_reality is True
    assert rules.language == "English"
    document = rules.to_dict()
    assert list(document) == list(SCHEMA_KEYS)
    assert document == default_document()

    fresh = default_rules()
    assert fresh.to_dict() == default_document()
    # Fresh defaults are not shared mutable state across calls.
    fresh.themes.append(Theme(name="a", description="d", count=1))
    fresh.tone.append("dry")
    fresh.visitor_tone.append("brisk")
    assert default_rules().themes == []
    assert default_rules().tone == [DEFAULT_TONE_RULE]
    assert default_rules().visitor_tone == []


def test_default_tone_rule_pins_scifi_inspiration_without_direct_reference():
    rule = DEFAULT_TONE_RULE
    assert default_rules().tone == [rule]
    for fragment in (
        "science-fiction",
        "inspiration",
        "never",
        "direct references",
        "The Expanse",
        "Firefly",
        "Star Trek",
        "Battlestar Galactica",
    ):
        assert fragment in rule, f"default tone rule misses {fragment!r}"


def test_save_writes_schema_key_order_lf_no_bom(tmp_path):
    rules = Rules(
        replace_shipped=True,
        target_total=5,
        target_overrides=[TargetOverride(pattern="Welcome*", count=2)],
        own_fc_ads="additional",
        own_fc_chatter="additional",
        themes=[
            Theme(
                name="carrier-life",
                description="Café life aboard a carrier.",
                lore="",
                count=4,
                percent=None,
            )
        ],
        plots=[
            Plot(
                name="lost-child",
                description="A child keeps getting lost.",
                lore="",
                count=None,
                percent=10,
                tags=["WelcomeFleetCarrier*"],
            )
        ],
        visitor_plots=True,
        tone=["warm"],
        visitor_tone=["brisk"],
        installed_services=["fcrefuel", "fccaptain"],
        banned_words=["bleep"],
        lore_sources=["context/"],
        canon_as_reality=False,
        language="Français",
    )
    path = tmp_path / "nested" / "edcopilot-fleet-carrier-chatter.rules.json"
    save_rules(path, rules)

    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in raw
    assert raw.endswith(b"\n")

    text = raw.decode("utf-8")
    assert text == format_rules_json(rules)
    assert "Café" in text
    assert "\\u" not in text

    data = json.loads(text)
    assert list(data) == list(SCHEMA_KEYS)
    assert data["own_fc_ads"] == "additional"
    assert data["own_fc_chatter"] == "additional"
    assert data["visitor_plots"] is True
    assert data["visitor_tone"] == ["brisk"]
    assert data["installed_services"] == ["fcrefuel", "fccaptain"]
    assert list(data).index("installed_services") == list(SCHEMA_KEYS).index(
        "installed_services"
    )
    assert list(data["target_overrides"][0]) == list(TARGET_OVERRIDE_KEYS)
    assert list(data["themes"][0]) == list(THEME_KEYS)
    assert list(data["plots"][0]) == list(PLOT_KEYS)
    assert list(rules.themes[0].to_dict()) == list(THEME_KEYS)
    assert list(rules.plots[0].to_dict()) == list(PLOT_KEYS)


def test_load_old_10_key_file_inherits_new_defaults(tmp_path):
    path = tmp_path / "old.rules.json"
    write_json(
        path,
        {
            "replace_shipped": True,
            "target_total": 5,
            "target_overrides": [
                {"pattern": "FleetCarrierOwner*", "count": 8}
            ],
            "themes": [],
            "plots": [],
            "tone": ["dry"],
            "banned_words": ["heck"],
            "lore_sources": [],
            "canon_as_reality": False,
            "language": "French",
        },
    )

    rules = load_rules(path)
    assert rules.replace_shipped is True
    assert rules.target_total == 5
    assert rules.target_overrides == [
        TargetOverride(pattern="FleetCarrierOwner*", count=8)
    ]
    assert rules.tone == ["dry"]
    assert rules.banned_words == ["heck"]
    assert rules.canon_as_reality is False
    assert rules.language == "French"
    assert rules.own_fc_ads == "exclusive"
    assert rules.own_fc_chatter == "exclusive"
    assert rules.visitor_plots is False
    assert rules.visitor_tone == []
    assert list(rules.to_dict()) == list(SCHEMA_KEYS)


def test_load_rejects_corrupt_json_and_bad_types(tmp_path):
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
        ({"replace_shipped": "yes"}, "replace_shipped"),
        ({"target_total": -1}, "target_total"),
        ({"target_total": "8"}, "target_total"),
        ({"target_total": True}, "target_total"),
        ({"target_overrides": "nope"}, "target_overrides"),
        ({"target_overrides": ["nope"]}, "target_overrides"),
        (
            {"target_overrides": [{"pattern": "  ", "count": 1}]},
            "pattern",
        ),
        ({"target_overrides": [{"pattern": "X", "count": -1}]}, "count"),
        ({"target_overrides": [{"pattern": "X", "count": True}]}, "count"),
        (
            {"themes": [theme_dict(name="a"), theme_dict(name="A")]},
            "duplicate",
        ),
        ({"themes": [theme_dict(name="  ")]}, "name"),
        ({"themes": [theme_dict(description="  ")]}, "description"),
        ({"themes": [theme_dict(lore=5)]}, "lore"),
        ({"themes": [theme_dict(count=None, percent=None)]}, "count"),
        ({"themes": [theme_dict(count=1, percent=50)]}, "both"),
        ({"themes": [theme_dict(count=-1)]}, "count"),
        ({"themes": [theme_dict(count=None, percent=0)]}, "percent"),
        ({"themes": [theme_dict(count=None, percent=101)]}, "percent"),
        ({"themes": [theme_dict(count=True)]}, "count"),
        (
            {"plots": [plot_dict(name="p"), plot_dict(name="P")]},
            "duplicate",
        ),
        ({"plots": [plot_dict(count=1, percent=10)]}, "both"),
        (
            {"plots": [plot_dict(count=None, percent=None)]},
            "count",
        ),
        ({"plots": [plot_dict(tags=["  "])]}, "tags"),
        ({"plots": [plot_dict(tags="Welcome*")]}, "tags"),
        ({"plots": [plot_dict(tags=[5])]}, "tags"),
        ({"plots": [plot_dict(name="  ")]}, "name"),
        ({"plots": [plot_dict(description="")]}, "description"),
        ({"plots": [plot_dict(lore=5)]}, "lore"),
        ({"plots": [plot_dict(count=None, percent=0)]}, "percent"),
        ({"canon_as_reality": 1}, "canon_as_reality"),
        ({"language": "  "}, "language"),
        ({"language": 5}, "language"),
        ({"tone": "dry"}, "tone"),
        ({"tone": [1]}, "tone"),
        ({"installed_services": "fcrefuel"}, "installed_services"),
        ({"installed_services": [""]}, "installed_services"),
        ({"installed_services": ["  "]}, "installed_services"),
        ({"installed_services": [5]}, "installed_services"),
        ({"banned_words": [""]}, "banned_words"),
        ({"lore_sources": ["   "]}, "lore_sources"),
    ]
    for document, fragment in bad_documents:
        write_json(path, document)
        with pytest.raises(RulesError) as raised:
            load_rules(path)
        message = str(raised.value)
        assert str(path) in message, (document, message)
        assert fragment in message, (document, message)


def test_load_rejects_bad_modes_visitor_plots_and_visitor_tone(tmp_path):
    path = tmp_path / "rules.json"
    bad_documents = [
        ({"own_fc_ads": 5}, "own_fc_ads"),
        ({"own_fc_ads": "both"}, "own_fc_ads"),
        ({"own_fc_ads": "  "}, "own_fc_ads"),
        ({"own_fc_chatter": 1}, "own_fc_chatter"),
        ({"own_fc_chatter": "sometimes"}, "own_fc_chatter"),
        ({"visitor_plots": "true"}, "visitor_plots"),
        ({"visitor_plots": 1}, "visitor_plots"),
        ({"visitor_tone": "brisk"}, "visitor_tone"),
        ({"visitor_tone": [""]}, "visitor_tone"),
        ({"visitor_tone": ["  "]}, "visitor_tone"),
        ({"visitor_tone": [5]}, "visitor_tone"),
    ]
    for document, fragment in bad_documents:
        write_json(path, document)
        with pytest.raises(RulesError) as raised:
            load_rules(path)
        message = str(raised.value)
        assert str(path) in message, (document, message)
        assert fragment in message, (document, message)

    write_json(
        path,
        {
            "own_fc_ads": " EXCLUSIVE ",
            "own_fc_chatter": "Additional",
            "visitor_plots": True,
            "visitor_tone": ["brisk", "dry"],
        },
    )
    rules = load_rules(path)
    assert rules.own_fc_ads == "exclusive"
    assert rules.own_fc_chatter == "additional"
    assert rules.visitor_plots is True
    assert rules.visitor_tone == ["brisk", "dry"]


def test_load_old_14_key_file_inherits_empty_installed_services(tmp_path):
    path = tmp_path / "old14.rules.json"
    document = default_document()
    del document["installed_services"]
    document["target_total"] = 5
    document["visitor_tone"] = ["brisk"]
    write_json(path, document)

    rules = load_rules(path)
    assert rules.installed_services == []
    assert rules.target_total == 5
    assert rules.visitor_tone == ["brisk"]
    assert list(rules.to_dict()) == list(SCHEMA_KEYS)
    saved = rules.to_dict()
    assert saved["installed_services"] == []
    assert list(saved).index("installed_services") == list(SCHEMA_KEYS).index(
        "installed_services"
    )


def test_installed_services_validates_items(tmp_path):
    assert rules_problems(Rules(installed_services=[])) == []
    assert rules_problems(Rules(installed_services=["fcrefuel"])) == []
    assert rules_problems(Rules(installed_services=["FCCaptain"])) == []
    all_valid = sorted(SERVICE_TOKENS)
    assert rules_problems(
        Rules(installed_services=[token.upper() for token in all_valid])
    ) == []

    problems = rules_problems(Rules(installed_services=["bogus"]))
    assert any(
        "installed_services[0]" in error
        and "bogus" in error
        and "fcrefuel" in error
        and "fccaptain" in error
        and "list-set installed_services" in fix
        and "fcrefuel" in fix
        for error, fix in problems
    ), problems

    non_string = rules_problems(Rules(installed_services=["fcrefuel", 5]))
    assert any(
        "installed_services[1]" in error
        and "fcrefuel" in error
        and "list-set installed_services" in fix
        for error, fix in non_string
    ), non_string

    blank = rules_problems(Rules(installed_services=["  "]))
    assert any(
        "installed_services[0]" in error and "fcrefuel" in error
        for error, _ in blank
    ), blank

    not_list = rules_problems(Rules(installed_services="fcrefuel"))
    assert any(
        "installed_services" in error and "list" in error.lower()
        for error, _ in not_list
    ), not_list

    path = tmp_path / "rules.json"
    write_json(path, {"installed_services": ["FcRefuel", "fccaptain"]})
    loaded = load_rules(path)
    assert loaded.installed_services == ["FcRefuel", "fccaptain"]
    assert rules_problems(loaded) == []


def test_unknown_keys_load_and_drop_on_save(tmp_path):
    path = tmp_path / "rules.json"
    write_json(
        path,
        {
            "mystery": {"anything": True},
            "target_total": 5,
            "target_overrides": [
                {"pattern": "Welcome*", "count": 3, "extra_override": 1}
            ],
            "themes": [
                {
                    "name": "a",
                    "description": "d",
                    "count": 2,
                    "extra_theme": "ignored",
                }
            ],
            "plots": [
                {
                    "name": "p",
                    "description": "d",
                    "percent": 10,
                    "extra_plot": "ignored",
                }
            ],
        },
    )

    rules = load_rules(path)
    assert rules.target_total == 5
    assert rules.target_overrides[0].pattern == "Welcome*"
    assert rules.themes[0].name == "a"
    assert rules.plots[0].name == "p"

    save_rules(path, rules)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert list(saved) == list(SCHEMA_KEYS)
    assert "mystery" not in saved
    assert list(saved["target_overrides"][0]) == list(TARGET_OVERRIDE_KEYS)
    assert "extra_override" not in saved["target_overrides"][0]
    assert list(saved["themes"][0]) == list(THEME_KEYS)
    assert "extra_theme" not in saved["themes"][0]
    assert list(saved["plots"][0]) == list(PLOT_KEYS)
    assert "extra_plot" not in saved["plots"][0]


def test_effective_target_precedence_and_glob(tmp_path):
    rules = Rules(
        target_total=5,
        target_overrides=[
            TargetOverride(pattern="WelcomeFleetCarrier*", count=12),
            TargetOverride(pattern="welcomefleetcarriervip", count=99),
        ],
    )
    assert effective_target(rules, "WelcomeFleetCarrierVIP") == 12
    assert effective_target(rules, "FleetCarrierOwnerWelcome") == 5
    assert matched_override(rules, "WelcomeFleetCarrierVIP") == (
        "WelcomeFleetCarrier*"
    )
    assert matched_override(rules, "FleetCarrierOwnerWelcome") is None

    no_targets = Rules()
    assert effective_target(no_targets, "AnyTag") is None
    assert matched_override(no_targets, "AnyTag") is None

    case_insensitive = Rules(
        target_overrides=[TargetOverride(pattern="EXITFIRE*", count=0)]
    )
    assert effective_target(case_insensitive, "ExitFireZoneFleetCarrierVIP") == 0
    assert matched_override(
        case_insensitive, "ExitFireZoneFleetCarrierVIP"
    ) == "EXITFIRE*"


def test_effective_target_own_fc_modes_exclude_unselected_pairs():
    overrides = [
        TargetOverride(pattern="*Exclusive*", count=7),
        TargetOverride(pattern="*Additional*", count=9),
    ]

    default = Rules(target_total=5, target_overrides=overrides)
    assert effective_target(default, ADS_EXCLUSIVE) == 7
    assert effective_target(default, ADS_ADDITIONAL) == 0
    assert effective_target(default, CHATTER_EXCLUSIVE) == 7
    assert effective_target(default, CHATTER_ADDITIONAL) == 0

    no_overrides = Rules(target_total=5)
    assert effective_target(no_overrides, ADS_EXCLUSIVE) == 5
    assert effective_target(no_overrides, ADS_ADDITIONAL) == 0
    assert effective_target(no_overrides, CHATTER_EXCLUSIVE) == 5
    assert effective_target(no_overrides, CHATTER_ADDITIONAL) == 0

    ads_additional = Rules(
        target_total=5, target_overrides=overrides, own_fc_ads="additional"
    )
    assert effective_target(ads_additional, ADS_EXCLUSIVE) == 0
    assert effective_target(ads_additional, ADS_ADDITIONAL) == 9
    assert effective_target(ads_additional, CHATTER_EXCLUSIVE) == 7
    assert effective_target(ads_additional, CHATTER_ADDITIONAL) == 0

    chatter_additional = Rules(
        target_total=5,
        target_overrides=overrides,
        own_fc_chatter="additional",
    )
    assert effective_target(chatter_additional, ADS_EXCLUSIVE) == 7
    assert effective_target(chatter_additional, ADS_ADDITIONAL) == 0
    assert effective_target(chatter_additional, CHATTER_EXCLUSIVE) == 0
    assert effective_target(chatter_additional, CHATTER_ADDITIONAL) == 9

    both_additional = Rules(
        target_total=5,
        target_overrides=overrides,
        own_fc_ads="additional",
        own_fc_chatter="additional",
    )
    assert effective_target(both_additional, ADS_EXCLUSIVE) == 0
    assert effective_target(both_additional, ADS_ADDITIONAL) == 9
    assert effective_target(both_additional, CHATTER_EXCLUSIVE) == 0
    assert effective_target(both_additional, CHATTER_ADDITIONAL) == 9


def test_resolve_targets_reports_unresolved_tags():
    rules = Rules(target_total=None)
    targets, problems = resolve_targets(rules, ("A", "B"))
    assert targets == {}
    assert len(problems) == 2
    for tag, (error, fix) in zip(("A", "B"), problems):
        assert tag in error
        assert "target_total" in fix or "target-add" in fix

    rules = Rules(target_total=4)
    targets, problems = resolve_targets(rules, ("A", "B"))
    assert targets == {"A": 4, "B": 4}
    assert problems == []

    rules = Rules(
        target_overrides=[
            TargetOverride(pattern="A*", count=2),
            TargetOverride(pattern="B*", count=3),
        ]
    )
    targets, problems = resolve_targets(rules, ("A1", "B1"))
    assert targets == {"A1": 2, "B1": 3}
    assert problems == []

    rules = Rules(
        target_total=5,
        target_overrides=[TargetOverride(pattern="A", count=0)],
    )
    targets, problems = resolve_targets(rules, ("A",))
    assert targets == {"A": 0}
    assert problems == []


def test_rules_problems_checks_theme_and_plot_rules():
    invalid = Rules(
        replace_shipped="yes",
        target_total=-1,
        target_overrides=[TargetOverride(pattern=" ", count=-2)],
        themes=[
            Theme(name="dup", description="d", count=1),
            Theme(name="DUP", description="", percent=0),
        ],
        plots=[
            Plot(name="p", description="d", count=1, percent=10),
            Plot(name="P", description="", percent=101, tags=[""]),
        ],
        tone=[""],
        banned_words=[3],
        lore_sources="nope",
        canon_as_reality=1,
        language=" ",
    )
    problems = rules_problems(invalid, tags=("A",))
    assert problems
    for pair in problems:
        assert isinstance(pair, tuple) and len(pair) == 2
        error, fix = pair
        assert isinstance(error, str) and error
        assert isinstance(fix, str) and fix
    joined_errors = "\n".join(error for error, _ in problems)
    joined_fixes = "\n".join(fix for _, fix in problems)
    assert "replace_shipped" in joined_errors
    assert "target_total" in joined_errors
    assert "duplicate" in joined_errors.lower()
    assert "theme-edit" in joined_fixes
    assert "plot-edit" in joined_fixes

    valid = Rules(
        target_total=4,
        themes=[
            Theme(name="carrier-life", description="Everyday life.", count=4)
        ],
        plots=[
            Plot(
                name="lost-child",
                description="A child keeps getting lost.",
                percent=10,
                tags=["WelcomeFleetCarrier*"],
            )
        ],
        tone=["warm"],
        language="English",
    )
    assert rules_problems(valid, tags=("WelcomeFleetCarrierVIP",)) == []
    assert rules_problems(valid) == []

    # Invalid theme amount gets the theme-edit fix hint.
    bad_theme = Rules(
        target_total=4,
        themes=[Theme(name="bad", description="d", percent=0)],
    )
    theme_problems = rules_problems(bad_theme)
    assert any(
        "theme-edit" in fix and "percent" in error
        for error, fix in theme_problems
    )

    # Invalid plot amount gets the plot-edit fix hint.
    bad_plot = Rules(
        target_total=4,
        plots=[Plot(name="bad", description="d", count=-1)],
    )
    plot_problems = rules_problems(bad_plot)
    assert any(
        "plot-edit" in fix and "count" in error
        for error, fix in plot_problems
    )


def test_rules_problems_checks_new_keys():
    invalid = Rules(
        target_total=4,
        own_fc_ads="both",
        own_fc_chatter=5,
        visitor_plots="yes",
        visitor_tone="x",
    )
    problems = rules_problems(invalid, tags=("A",))
    assert problems
    for pair in problems:
        assert isinstance(pair, tuple) and len(pair) == 2
        error, fix = pair
        assert isinstance(error, str) and error
        assert isinstance(fix, str) and fix
    joined_errors = "\n".join(error for error, _ in problems)
    joined_fixes = "\n".join(fix for _, fix in problems)
    assert "own_fc_ads" in joined_errors
    assert "own_fc_chatter" in joined_errors
    assert "visitor_plots" in joined_errors
    assert "visitor_tone" in joined_errors
    assert "rules set own_fc_ads" in joined_fixes
    assert "rules set own_fc_chatter" in joined_fixes
    assert "rules set visitor_plots" in joined_fixes
    assert "rules list-set visitor_tone" in joined_fixes

    targets, target_problems = resolve_targets(invalid, ("A",))
    assert targets == {"A": 4}
    assert any("own_fc_ads" in error for error, _ in target_problems)
    assert any("visitor_plots" in error for error, _ in target_problems)

    bad_items = Rules(visitor_tone=["ok", "  "])
    item_problems = rules_problems(bad_items)
    assert any(
        "visitor_tone[1]" in error and "list-set visitor_tone" in fix
        for error, fix in item_problems
    )

    non_string = Rules(visitor_tone=["ok", 3])
    assert any(
        "visitor_tone[1]" in error
        for error, _ in rules_problems(non_string)
    )

    valid = Rules(
        target_total=4,
        own_fc_ads="additional",
        own_fc_chatter="exclusive",
        visitor_plots=True,
        visitor_tone=["brisk", "dry"],
    )
    assert rules_problems(valid, tags=("A",)) == []


def test_theme_balance_counts_percents_largest_remainder_and_errors():
    rules = Rules(
        themes=[
            Theme(name="a", description="d", count=1),
            Theme(name="b", description="d", count=1),
            Theme(name="c", description="d", count=1),
        ]
    )
    quotas, problems = resolve_theme_balance(rules, 10)
    assert problems == []
    assert quotas == {"a": 4, "b": 3, "c": 3}
    assert list(quotas) == ["a", "b", "c"]
    assert sum(quotas.values()) == 10

    rules = Rules(
        themes=[
            Theme(name="a", description="d", percent=60),
            Theme(name="b", description="d", percent=40),
        ]
    )
    quotas, problems = resolve_theme_balance(rules, 10)
    assert problems == []
    assert quotas == {"a": 6, "b": 4}

    mixed = Rules(
        themes=[
            Theme(name="a", description="d", count=2),
            Theme(name="b", description="d", percent=50),
        ]
    )
    quotas, problems = resolve_theme_balance(mixed, 10)
    assert quotas == {}
    assert problems
    fixes = " ".join(fix for _, fix in problems)
    assert "use all counts or all percents" in fixes

    zero = Rules(
        themes=[
            Theme(name="a", description="d", count=0),
            Theme(name="b", description="d", count=0),
        ]
    )
    quotas, problems = resolve_theme_balance(zero, 10)
    assert quotas == {}
    assert problems

    quotas, problems = resolve_theme_balance(Rules(), 10)
    assert quotas == {}
    assert problems

    zeros = Rules(
        themes=[
            Theme(name="a", description="d", count=1),
            Theme(name="b", description="d", count=2),
        ]
    )
    quotas, problems = resolve_theme_balance(zeros, 0)
    assert problems == []
    assert quotas == {"a": 0, "b": 0}

    duplicate = Rules(
        themes=[
            Theme(name="a", description="d", count=1),
            Theme(name="A", description="d", count=1),
        ]
    )
    quotas, problems = resolve_theme_balance(duplicate, 10)
    assert quotas == {}
    assert problems


def test_plot_balance_counts_percents_scope_and_errors():
    base_rules = Rules(target_total=20, themes=[Theme("t", "d", count=1)])
    tags = ("WelcomeFleetCarrierVIP", "FleetCarrierOwnerWelcome")
    targets = {"WelcomeFleetCarrierVIP": 20, "FleetCarrierOwnerWelcome": 20}

    rules = Rules(
        target_total=20,
        plots=[
            Plot(name="counted", description="d", count=2),
            Plot(name="percented", description="d", percent=10),
        ],
    )
    quotas, problems = resolve_plot_balance(rules, tags, targets, 20)
    assert problems == []
    assert quotas == {"counted": 2, "percented": 2}
    assert list(quotas) == ["counted", "percented"]

    # Tag score: target_total 0 with an override matching the scoped plot.
    scoped_rules = Rules(
        target_total=0,
        target_overrides=[
            TargetOverride(pattern="WelcomeFleetCarrier*", count=4)
        ],
        visitor_plots=True,
        plots=[
            Plot(
                name="fits",
                description="d",
                count=3,
                tags=["WelcomeFleetCarrier*"],
            )
        ],
    )
    scoped_targets, target_problems = resolve_targets(scoped_rules, tags)
    assert target_problems == []
    quotas, problems = resolve_plot_balance(
        scoped_rules, tags, scoped_targets, 20
    )
    assert problems == []
    assert quotas == {"fits": 3}

    exceeds = Rules(
        target_total=0,
        target_overrides=[
            TargetOverride(pattern="WelcomeFleetCarrier*", count=4)
        ],
        visitor_plots=True,
        plots=[
            Plot(
                name="too-big",
                description="d",
                count=5,
                tags=["WelcomeFleetCarrier*"],
            )
        ],
    )
    quotas, problems = resolve_plot_balance(
        exceeds, tags, scoped_targets, 20
    )
    assert quotas == {"too-big": 5}
    assert any("too-big" in error for error, _ in problems)

    no_match = Rules(
        target_total=20,
        plots=[
            Plot(
                name="ghost",
                description="d",
                count=1,
                tags=["NoSuchTag*"],
            )
        ],
    )
    _, problems = resolve_plot_balance(no_match, tags, targets, 20)
    assert any("ghost" in error for error, _ in problems)

    oversubscribed = Rules(
        target_total=20,
        plots=[
            Plot(name="one", description="d", count=15),
            Plot(name="two", description="d", count=10),
        ],
    )
    _, problems = resolve_plot_balance(oversubscribed, tags, targets, 20)
    assert problems

    # With visitor_plots true, empty tags scope = all tags; scope budget is
    # the phrase total.
    all_tags = Rules(
        target_total=0,
        visitor_plots=True,
        plots=[Plot(name="all", description="d", count=2, tags=[])],
    )
    quotas, problems = resolve_plot_balance(
        all_tags, tags, {"WelcomeFleetCarrierVIP": 0}, 20
    )
    assert problems == []
    assert quotas == {"all": 2}

    zero_quota = Rules(
        target_total=20,
        plots=[Plot(name="zero", description="d", count=0)],
    )
    quotas, problems = resolve_plot_balance(zero_quota, tags, targets, 20)
    assert problems == []
    assert quotas == {"zero": 0}

    # Mixed count/percent plots are allowed.
    mixed = Rules(
        target_total=20,
        plots=[
            Plot(name="a", description="d", count=2),
            Plot(name="b", description="d", percent=10),
        ],
    )
    quotas, problems = resolve_plot_balance(mixed, tags, targets, 20)
    assert problems == []
    assert quotas == {"a": 2, "b": 2}

    quotas, problems = resolve_plot_balance(
        Rules(target_total=20), tags, targets, 20
    )
    assert (quotas, problems) == ({}, [])

    invalid = Rules(
        target_total=20,
        plots=[Plot(name="bad", description="d", count=-1)],
    )
    quotas, problems = resolve_plot_balance(invalid, tags, targets, 20)
    assert quotas == {}
    assert any("plot-edit" in fix for _, fix in problems)

    # phrase_total 0 zeroes percent quotas.
    zero_total = Rules(
        target_total=0,
        plots=[Plot(name="pct", description="d", percent=50)],
    )
    quotas, problems = resolve_plot_balance(
        zero_total, tags, targets, 0
    )
    assert problems == []
    assert quotas == {"pct": 0}
    assert base_rules.target_total == 20


def test_plot_balance_visitor_plots_false_owner_side_scope_and_errors():
    tags = (
        "FleetCarrierOwnerWelcome",
        "FleetCarrierOwnerOnDeck",
        "SocialSpaceChatterOwnFCExclusive",
        "WelcomeFleetCarrierVIP",
        "FleetVIPOnDeck",
        "FleetStandardOnDeck",
    )
    targets = {
        "FleetCarrierOwnerWelcome": 10,
        "FleetCarrierOwnerOnDeck": 4,
        "SocialSpaceChatterOwnFCExclusive": 2,
        "WelcomeFleetCarrierVIP": 7,
        "FleetVIPOnDeck": 8,
        "FleetStandardOnDeck": 9,
    }
    # Owner-side budget is 10 + 4 + 2 = 16, visitor budget is 24.
    phrase_total = 40

    empty_ok = Rules(
        target_total=40,
        plots=[Plot(name="empty", description="d", count=16, tags=[])],
    )
    quotas, problems = resolve_plot_balance(
        empty_ok, tags, targets, phrase_total
    )
    assert problems == []
    assert quotas == {"empty": 16}

    empty_over = Rules(
        target_total=40,
        plots=[Plot(name="empty", description="d", count=20, tags=[])],
    )
    quotas, problems = resolve_plot_balance(
        empty_over, tags, targets, phrase_total
    )
    assert quotas == {"empty": 20}
    assert any(
        "empty" in error and "exceeds its scope budget 16" in error
        for error, _ in problems
    )

    owner_only = Rules(
        target_total=40,
        plots=[
            Plot(
                name="owner",
                description="d",
                count=14,
                tags=["FleetCarrierOwner*"],
            ),
            Plot(
                name="ownfc",
                description="d",
                count=2,
                tags=["SocialSpaceChatter*OwnFC*"],
            ),
        ],
    )
    quotas, problems = resolve_plot_balance(
        owner_only, tags, targets, phrase_total
    )
    assert problems == []
    assert quotas == {"owner": 14, "ownfc": 2}

    owner_over = Rules(
        target_total=40,
        plots=[
            Plot(
                name="owner",
                description="d",
                count=15,
                tags=["FleetCarrierOwner*"],
            )
        ],
    )
    _, problems = resolve_plot_balance(
        owner_over, tags, targets, phrase_total
    )
    assert any(
        "owner" in error and "exceeds its scope budget 14" in error
        for error, _ in problems
    )

    visitor_only = Rules(
        target_total=40,
        plots=[
            Plot(
                name="visitor",
                description="d",
                count=1,
                tags=["WelcomeFleetCarrier*"],
            )
        ],
    )
    quotas, problems = resolve_plot_balance(
        visitor_only, tags, targets, phrase_total
    )
    assert quotas == {"visitor": 1}
    assert len(problems) == 1
    error, fix = problems[0]
    assert error == (
        "plot 'visitor' tag scope matches visitor tag(s) but visitor_plots "
        "is false"
    )
    assert "edcfc.py rules set visitor_plots true" in fix
    assert "FleetCarrierOwner*/SocialSpaceChatter*OwnFC*" in fix

    on_deck_visitor = Rules(
        target_total=40,
        plots=[
            Plot(
                name="ondeck",
                description="d",
                count=1,
                tags=["Fleet*OnDeck"],
            )
        ],
    )
    _, problems = resolve_plot_balance(
        on_deck_visitor, tags, targets, phrase_total
    )
    assert any(
        "matches visitor tag(s) but visitor_plots is false" in error
        for error, _ in problems
    )

    no_match = Rules(
        target_total=40,
        plots=[
            Plot(
                name="ghost",
                description="d",
                count=1,
                tags=["NoSuchTag*"],
            )
        ],
    )
    _, problems = resolve_plot_balance(
        no_match, tags, targets, phrase_total
    )
    assert any(
        "plot 'ghost' tag scope matches no owned tag" in error
        for error, _ in problems
    )
    assert not any("visitor_plots" in error for error, _ in problems)

    # Two unscoped plots each fit the owner-side scope (16) on their own but
    # together exceed the owner-side budget even though 20 <= phrase_total 40.
    two_plots_over = Rules(
        target_total=40,
        plots=[
            Plot(name="one", description="d", count=10, tags=[]),
            Plot(name="two", description="d", count=10, tags=[]),
        ],
    )
    quotas, problems = resolve_plot_balance(
        two_plots_over, tags, targets, phrase_total
    )
    assert quotas == {"one": 10, "two": 10}
    assert len(problems) == 1
    error, fix = problems[0]
    assert "owner-side scope budget" in error
    assert "20" in error and "16" in error
    assert "edcfc.py rules set visitor_plots true" in fix

    two_plots_ok = Rules(
        target_total=40,
        plots=[
            Plot(name="one", description="d", count=8, tags=[]),
            Plot(name="two", description="d", count=8, tags=[]),
        ],
    )
    quotas, problems = resolve_plot_balance(
        two_plots_ok, tags, targets, phrase_total
    )
    assert problems == []
    assert quotas == {"one": 8, "two": 8}

    all_visitor_tags = ("WelcomeFleetCarrierVIP", "FleetVIPOnDeck")
    visitor_targets = {
        "WelcomeFleetCarrierVIP": 7,
        "FleetVIPOnDeck": 8,
    }
    empty_no_owner = Rules(
        target_total=40,
        plots=[Plot(name="empty", description="d", count=1, tags=[])],
    )
    quotas, problems = resolve_plot_balance(
        empty_no_owner, all_visitor_tags, visitor_targets, phrase_total
    )
    assert quotas == {"empty": 1}
    assert any(
        "exceeds its scope budget 0" in error for error, _ in problems
    )

    visitor_allowed = Rules(
        target_total=40,
        visitor_plots=True,
        plots=[
            Plot(
                name="visitor",
                description="d",
                count=7,
                tags=["WelcomeFleetCarrier*"],
            )
        ],
    )
    quotas, problems = resolve_plot_balance(
        visitor_allowed, tags, targets, phrase_total
    )
    assert problems == []
    assert quotas == {"visitor": 7}

    visitor_allowed_over = Rules(
        target_total=40,
        visitor_plots=True,
        plots=[
            Plot(
                name="visitor",
                description="d",
                count=8,
                tags=["WelcomeFleetCarrier*"],
            )
        ],
    )
    _, problems = resolve_plot_balance(
        visitor_allowed_over, tags, targets, phrase_total
    )
    assert any(
        "visitor" in error and "exceeds its scope budget 7" in error
        for error, _ in problems
    )

    all_allowed = Rules(
        target_total=40,
        visitor_plots=True,
        plots=[Plot(name="all", description="d", count=40, tags=[])],
    )
    quotas, problems = resolve_plot_balance(
        all_allowed, tags, targets, phrase_total
    )
    assert problems == []
    assert quotas == {"all": 40}

    mixed_lanes = Rules(
        target_total=40,
        visitor_plots=True,
        plots=[
            Plot(
                name="both",
                description="d",
                count=21,
                tags=["Fleet*OnDeck"],
            )
        ],
    )
    quotas, problems = resolve_plot_balance(
        mixed_lanes, tags, targets, phrase_total
    )
    assert problems == []
    assert quotas == {"both": 21}
