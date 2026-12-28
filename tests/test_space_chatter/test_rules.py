"""Hermetic tests for the space-chatter rules model, target resolution and CLI.

Every environment case goes through monkeypatch: the ``clean_env`` fixture
clears the EDCSC_*/EDCG_* overrides, and each CLI test pins
``EDCSC_CONTENT_ROOT`` to a tmp directory, so the rules file (which lives in
``<content_root>/context/space-chatter/``) never lands in a real EDCoPilot
folder or the developer's working directory.

The schema pinned here is exactly the nine keys of
``skills/edcopilot-space-station-chatter/assets/rules-example.json``:

    total_conversations, min_turns, max_turns, themes, tone, banned_words,
    lore_sources, canon_as_reality, language
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edcsc import cli
from edcsc.state import rules as rules_state
from edcsc.state.rules import (
    SCHEMA_KEYS,
    THEME_KEYS,
    Rules,
    RulesError,
    Theme,
    load_rules,
    resolve_targets,
    rules_problems,
    save_rules,
)

RULES_FILE_NAME = "edcopilot-space-chatter.rules.json"

EXPECTED_SCHEMA_KEYS = (
    "total_conversations",
    "min_turns",
    "max_turns",
    "themes",
    "tone",
    "banned_words",
    "lore_sources",
    "canon_as_reality",
    "language",
)

EXPECTED_THEME_KEYS = ("name", "description", "lore", "count", "percent")


def pinned_state(clean_env, monkeypatch):
    """Point EDCSC_CONTENT_ROOT at a tmp dir; return its rules-file path.

    The rules file lives in ``<content_root>/context/space-chatter/``, so
    pinning the content root keeps every test off the developer's real
    folders. The directory is created here so tests that write the rules
    file directly (rather than through the CLI) have a home for it.
    """
    content = clean_env / "content"
    (content / "context" / "space-chatter").mkdir(parents=True)
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content))
    return content / "context" / "space-chatter" / RULES_FILE_NAME


def default_document() -> dict:
    return {
        "total_conversations": None,
        "min_turns": 2,
        "max_turns": 6,
        "themes": [],
        "tone": [],
        "banned_words": [],
        "lore_sources": [],
        "canon_as_reality": True,
        "language": "English",
    }


def valid_plan(*themes: Theme, total: int | None = 10) -> Rules:
    return Rules(
        total_conversations=total,
        themes=list(themes),
        # Keep the scalar surface valid so tests isolate the plan under test.
        min_turns=2,
        max_turns=6,
        language="English",
    )


# ---------------------------------------------------------------------------
# Schema constants
# ---------------------------------------------------------------------------


def test_schema_and_theme_key_order():
    assert SCHEMA_KEYS == EXPECTED_SCHEMA_KEYS
    assert THEME_KEYS == EXPECTED_THEME_KEYS


# ---------------------------------------------------------------------------
# edcsc.state.rules: load_rules
# ---------------------------------------------------------------------------


def test_load_missing_file_returns_defaults(tmp_path):
    path = tmp_path / "no-such.rules.json"
    rules = load_rules(path)

    assert not hasattr(rules, "replace_shipped")
    assert rules.total_conversations is None
    assert rules.min_turns == 2
    assert rules.max_turns == 6
    assert rules.themes == []
    assert rules.tone == []
    assert rules.banned_words == []
    assert rules.lore_sources == []
    assert rules.canon_as_reality is True
    assert rules.language == "English"
    document = rules.to_dict()
    assert list(document) == list(SCHEMA_KEYS)
    assert document == default_document()


def test_theme_to_dict_key_order():
    theme = Theme(
        name="traffic",
        description="Routine arrivals.",
        lore="",
        count=4,
        percent=None,
    )
    assert list(theme.to_dict()) == list(THEME_KEYS)


def test_load_corrupt_json_raises_rules_error_naming_path(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    path.write_text("{not json at all", encoding="utf-8")

    with pytest.raises(RulesError) as raised:
        load_rules(path)
    message = str(raised.value)
    assert str(path) in message
    assert "line 1" in message


def test_load_rejects_non_object_top_level(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    path.write_text("[1, 2, 3]", encoding="utf-8")

    with pytest.raises(RulesError) as raised:
        load_rules(path)
    assert str(path) in str(raised.value)


@pytest.mark.parametrize(
    "document, fragment",
    [
        ({"total_conversations": "ten"}, "total_conversations"),
        ({"themes": "not-a-list"}, "themes"),
        ({"min_turns": True}, "min_turns"),
        ({"max_turns": False}, "max_turns"),
        ({"canon_as_reality": 1}, "canon_as_reality"),
        ({"tone": "dry"}, "tone"),
        ({"tone": [1]}, "tone"),
        ({"banned_words": [None]}, "banned_words"),
        ({"lore_sources": "context/systems/"}, "lore_sources"),
        ({"language": 5}, "language"),
        ({"themes": ["not-an-object"]}, "themes"),
        ({"themes": [{"description": "d", "count": 1}]}, "name"),
        ({"themes": [{"name": 5, "description": "d", "count": 1}]}, "name"),
        ({"themes": [{"name": "a", "description": 5, "count": 1}]}, "description"),
        (
            {"themes": [{"name": "a", "description": "d", "lore": 5}]},
            "lore",
        ),
        (
            {"themes": [{"name": "a", "description": "d", "count": True}]},
            "count",
        ),
        (
            {"themes": [{"name": "a", "description": "d", "percent": "50"}]},
            "percent",
        ),
        (
            {"themes": [{"name": "a", "description": "d", "percent": True}]},
            "percent",
        ),
        (
            {"themes": [{"name": "a", "description": "d", "count": 1.5}]},
            "count",
        ),
    ],
)
def test_load_rejects_wrong_types(tmp_path, document, fragment):
    path = tmp_path / RULES_FILE_NAME
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(RulesError) as raised:
        load_rules(path)
    message = str(raised.value)
    assert str(path) in message
    assert fragment in message


def test_load_tolerates_bom(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    path.write_bytes(
        b"\xef\xbb\xbf"
        + json.dumps({"total_conversations": 3}).encode("utf-8")
    )
    assert load_rules(path).total_conversations == 3


def test_load_ignores_unknown_keys_and_drops_them_on_save(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    path.write_text(
        json.dumps(
            {
                "total_conversations": 5,
                "mystery": {"anything": True},
                "themes": [
                    {
                        "name": "a",
                        "description": "d",
                        "count": 5,
                        "extra_theme_key": "ignored",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    rules = load_rules(path)
    assert rules.total_conversations == 5
    assert rules.themes[0].name == "a"

    save_rules(path, rules)
    keys = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=lambda pairs: [key for key, _ in pairs],
    )
    assert keys == list(SCHEMA_KEYS)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "mystery" not in saved
    assert list(saved["themes"][0]) == list(THEME_KEYS)
    assert "extra_theme_key" not in saved["themes"][0]


def test_load_ignores_legacy_replace_shipped_and_drops_it_on_save(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    path.write_text(
        json.dumps({"replace_shipped": True, "total_conversations": 5}),
        encoding="utf-8",
    )

    rules = load_rules(path)
    assert rules.total_conversations == 5
    assert not hasattr(rules, "replace_shipped")

    save_rules(path, rules)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "replace_shipped" not in saved
    assert list(saved) == list(SCHEMA_KEYS)


def test_load_ignores_legacy_non_bool_replace_shipped(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    path.write_text(
        json.dumps({"replace_shipped": "yes", "total_conversations": 5}),
        encoding="utf-8",
    )

    rules = load_rules(path)
    assert rules.total_conversations == 5
    assert not hasattr(rules, "replace_shipped")


def test_load_themes_tolerate_omitted_optional_fields(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    path.write_text(
        json.dumps(
            {
                "themes": [
                    {"name": "a", "description": "d", "count": 2},
                    {"name": "b", "description": "e", "percent": 50},
                    {"name": "c", "description": "f"},
                ]
            }
        ),
        encoding="utf-8",
    )

    rules = load_rules(path)
    first, second, third = rules.themes
    assert (first.name, first.description, first.lore, first.count, first.percent) == (
        "a",
        "d",
        "",
        2,
        None,
    )
    assert (second.lore, second.count, second.percent) == ("", None, 50)
    assert (third.lore, third.count, third.percent) == ("", None, None)


def test_load_ignores_missing_top_level_keys_with_defaults(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    path.write_text(json.dumps({"total_conversations": 4}), encoding="utf-8")

    rules = load_rules(path)
    assert rules.total_conversations == 4
    assert rules.min_turns == 2
    assert rules.language == "English"


# ---------------------------------------------------------------------------
# edcsc.state.rules: save_rules
# ---------------------------------------------------------------------------


def sample_rules() -> Rules:
    return Rules(
        total_conversations=10,
        min_turns=2,
        max_turns=6,
        themes=[
            Theme(
                name="traffic",
                description="Routine arrivals.",
                lore="",
                count=4,
                percent=None,
            ),
            Theme(
                name="local",
                description="Local lore.",
                lore="Uses system notes.",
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


def test_save_roundtrip_key_order_and_bytes(tmp_path):
    path = tmp_path / "nested" / RULES_FILE_NAME
    rules = sample_rules()
    save_rules(path, rules)

    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "no BOM may precede the JSON"
    assert b"\r\n" not in raw, "the rules file must stay LF-only"
    assert raw.endswith(b"\n"), "the rules file ends with a newline"

    text = raw.decode("utf-8")
    keys = json.loads(
        text, object_pairs_hook=lambda pairs: [key for key, _ in pairs]
    )
    assert keys == list(SCHEMA_KEYS)
    document = json.loads(text)
    for theme in document["themes"]:
        assert list(theme) == list(THEME_KEYS)
    assert document["themes"][0]["count"] == 4
    assert document["themes"][0]["percent"] is None
    assert document["themes"][1]["count"] is None
    assert document["themes"][1]["percent"] == 60

    assert load_rules(path) == rules


def test_save_is_atomic_and_cleans_up_on_replace_failure(tmp_path, monkeypatch):
    path = tmp_path / RULES_FILE_NAME
    save_rules(path, Rules(total_conversations=1))

    def boom(*args):
        raise OSError("replace failed")

    monkeypatch.setattr(rules_state.os, "replace", boom)
    with pytest.raises(OSError):
        save_rules(path, Rules(total_conversations=99))
    # The original file survived the failed save untouched.
    assert load_rules(path).total_conversations == 1
    # The temporary sibling was cleaned up.
    assert [p.name for p in path.parent.iterdir()] == [RULES_FILE_NAME]


def test_save_leaves_no_temp_files_on_success(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    save_rules(path, sample_rules())
    assert [p.name for p in path.parent.iterdir()] == [RULES_FILE_NAME]


# ---------------------------------------------------------------------------
# assets/rules-example.json
# ---------------------------------------------------------------------------


def test_rules_example_asset_matches_schema_and_resolves():
    example = (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "edcopilot-space-station-chatter"
        / "assets"
        / "rules-example.json"
    )
    raw = example.read_text(encoding="utf-8")
    keys = json.loads(
        raw, object_pairs_hook=lambda pairs: [key for key, _ in pairs]
    )
    assert keys == list(SCHEMA_KEYS)

    document = json.loads(raw)
    assert "replace_shipped" not in document
    assert len(document["themes"]) == 2
    for theme in document["themes"]:
        assert list(theme) == list(THEME_KEYS)

    rules = load_rules(example)
    assert rules_problems(rules) == []
    targets, errors = resolve_targets(rules)
    assert errors == []
    assert targets == {"example-traffic": 4, "example-lore": 6}


# ---------------------------------------------------------------------------
# resolve_targets
# ---------------------------------------------------------------------------


def test_resolve_counts_only():
    rules = valid_plan(
        Theme("a", "d", count=4), Theme("b", "d", count=6)
    )
    targets, errors = resolve_targets(rules)
    assert targets == {"a": 4, "b": 6}
    assert errors == []


def test_resolve_percents_only_30_70():
    rules = valid_plan(
        Theme("a", "d", percent=30), Theme("b", "d", percent=70)
    )
    targets, errors = resolve_targets(rules)
    assert targets == {"a": 3, "b": 7}
    assert errors == []


def test_resolve_percents_largest_remainder_33_3_33_3_33_4():
    rules = valid_plan(
        Theme("a", "d", percent=33.3),
        Theme("b", "d", percent=33.3),
        Theme("c", "d", percent=33.4),
    )
    targets, errors = resolve_targets(rules)
    assert targets == {"a": 3, "b": 3, "c": 4}
    assert errors == []


def test_resolve_remainder_tie_breaks_by_declaration_order():
    rules = valid_plan(
        Theme("first", "d", percent=50),
        Theme("second", "d", percent=50),
        total=5,
    )
    targets, errors = resolve_targets(rules)
    assert targets == {"first": 3, "second": 2}
    assert errors == []


def test_resolve_mixed_count_and_percent():
    rules = valid_plan(
        Theme("fixed", "d", count=4),
        Theme("shared", "d", percent=60),
    )
    targets, errors = resolve_targets(rules)
    assert targets == {"fixed": 4, "shared": 6}
    assert errors == []


@pytest.mark.parametrize(
    "rules, fragment",
    [
        (
            valid_plan(Theme("a", "d", count=10), total=None),
            "total_conversations",
        ),
        (
            valid_plan(Theme("a", "d", count=10), total=0),
            "total_conversations",
        ),
        (valid_plan(total=10), "theme"),
        (
            valid_plan(
                Theme("Traffic", "d", count=5),
                Theme("traffic", "d", count=5),
            ),
            "duplicate",
        ),
        (
            valid_plan(Theme("a", "d", count=4, percent=60)),
            "count",
        ),
        (valid_plan(Theme("a", "d")), "count"),
        (valid_plan(Theme("a", "d", count=-1)), "count"),
        (valid_plan(Theme("a", "d", percent=0)), "percent"),
        (valid_plan(Theme("a", "d", percent=101)), "percent"),
    ],
)
def test_resolve_rejects_invalid_theme_or_total(rules, fragment):
    targets, errors = resolve_targets(rules)
    assert targets == {}
    assert errors, "expected at least one (error, fix) pair"
    for error, fix in errors:
        assert isinstance(error, str) and error.strip()
        assert isinstance(fix, str) and fix.strip()
    assert any(fragment in error for error, _ in errors)


def test_resolve_theme_with_both_amounts_mentions_both_fields():
    rules = valid_plan(Theme("a", "d", count=4, percent=60))
    _, errors = resolve_targets(rules)
    message = " ".join(error for error, _ in errors)
    assert "count" in message and "percent" in message


def test_resolve_theme_with_neither_amount_mentions_both_fields():
    rules = valid_plan(Theme("a", "d"))
    _, errors = resolve_targets(rules)
    message = " ".join(error for error, _ in errors)
    assert "count" in message and "percent" in message


def test_resolve_plan_short_mentions_unallocated():
    rules = valid_plan(
        Theme("fixed", "d", count=4),
        Theme("shared", "d", percent=50),
    )
    targets, errors = resolve_targets(rules)
    assert targets == {}
    assert any("unallocated" in error for error, _ in errors)


def test_resolve_plan_over_mentions_over_allocation():
    rules = valid_plan(
        Theme("fixed", "d", count=8),
        Theme("shared", "d", percent=50),
    )
    targets, errors = resolve_targets(rules)
    assert targets == {}
    assert any("over" in error for error, _ in errors)


def test_resolve_count_only_sum_mismatch_is_error():
    rules = valid_plan(
        Theme("a", "d", count=3),
        Theme("b", "d", count=4),
    )
    targets, errors = resolve_targets(rules)
    assert targets == {}
    assert errors


# ---------------------------------------------------------------------------
# rules_problems
# ---------------------------------------------------------------------------


def test_rules_problems_accepts_valid_rules():
    rules = valid_plan(Theme("a", "d", count=10))
    rules.tone = ["dry"]
    rules.banned_words = ["game"]
    rules.lore_sources = ["context/systems/"]
    assert rules_problems(rules) == []


def test_rules_problems_rejects_min_greater_than_max():
    rules = valid_plan(Theme("a", "d", count=10))
    rules.min_turns = 5
    rules.max_turns = 3
    problems = rules_problems(rules)
    message = " ".join(error for error, _ in problems)
    assert "min_turns" in message and "max_turns" in message
    assert "5" in message and "3" in message


def test_rules_problems_rejects_min_turns_zero():
    rules = valid_plan(Theme("a", "d", count=10))
    rules.min_turns = 0
    problems = rules_problems(rules)
    assert any("min_turns" in error for error, _ in problems)


def test_rules_problems_rejects_empty_language():
    rules = valid_plan(Theme("a", "d", count=10))
    rules.language = ""
    problems = rules_problems(rules)
    assert any("language" in error for error, _ in problems)


def test_rules_problems_rejects_blank_list_items():
    blank_tone = valid_plan(Theme("a", "d", count=10))
    blank_tone.tone = ["dry", ""]
    assert any("tone" in error for error, _ in rules_problems(blank_tone))

    blank_banned = valid_plan(Theme("a", "d", count=10))
    blank_banned.banned_words = ["   "]
    assert any("banned_words" in error for error, _ in rules_problems(blank_banned))

    blank_lore = valid_plan(Theme("a", "d", count=10))
    blank_lore.lore_sources = ["ok", " "]
    assert any("lore_sources" in error for error, _ in rules_problems(blank_lore))


def test_rules_problems_rejects_non_bool_canon():
    rules = valid_plan(Theme("a", "d", count=10))
    rules.canon_as_reality = "yes"
    message = " ".join(error for error, _ in rules_problems(rules))
    assert "canon_as_reality" in message
    assert "replace_shipped" not in message


def test_rules_problems_rejects_blank_theme_name_and_description():
    blank_name = valid_plan(Theme("  ", "d", count=10))
    assert any("name" in error for error, _ in rules_problems(blank_name))

    blank_description = valid_plan(Theme("a", "   ", count=10))
    problems = rules_problems(blank_description)
    assert any("description" in error for error, _ in problems)


def test_rules_problems_has_no_duplicate_target_errors():
    rules = valid_plan(Theme("a", "d", count=10), total=None)
    problems = rules_problems(rules)
    messages = [error for error, _ in problems]
    assert len(messages) == len(set(messages))
    assert sum("total_conversations" in message for message in messages) == 1


def test_rules_problems_theme_list_empty():
    rules = valid_plan(total=10)
    problems = rules_problems(rules)
    assert any("theme" in error for error, _ in problems)


# ---------------------------------------------------------------------------
# edcsc rules CLI
# ---------------------------------------------------------------------------


def test_rules_show_defaults_when_missing(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "show"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    data = json.loads(captured.out)
    assert list(data) == list(SCHEMA_KEYS)
    assert data == default_document()
    # Show uses indent=2 with ensure_ascii=False.
    assert captured.out == (
        json.dumps(default_document(), indent=2, ensure_ascii=False) + "\n"
    )


def test_rules_set_auto_creates_and_persists(clean_env, monkeypatch, capsys):
    content = clean_env / "content"
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content))
    assert not (content / "context" / "space-chatter").exists()

    assert cli.main(["rules", "set", "total_conversations", "20"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcsc: total_conversations = 20\n"
    assert captured.err == ""

    path = content / "context" / "space-chatter" / RULES_FILE_NAME
    assert path.is_file()
    assert load_rules(path).total_conversations == 20


def test_rules_set_bool_and_language_output_json_values(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "canon_as_reality", "FALSE"]) == 0
    assert capsys.readouterr().out == "edcsc: canon_as_reality = false\n"
    assert cli.main(["rules", "set", "language", "French"]) == 0
    assert capsys.readouterr().out == 'edcsc: language = "French"\n'
    assert cli.main(["rules", "set", "min_turns", "3"]) == 0
    assert capsys.readouterr().out == "edcsc: min_turns = 3\n"

    rules = load_rules(path)
    assert not hasattr(rules, "replace_shipped")
    assert rules.canon_as_reality is False
    assert rules.language == "French"
    assert rules.min_turns == 3


def test_rules_set_non_bool_is_usage_error(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "canon_as_reality", "maybe"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "canon_as_reality" in captured.err


def test_rules_set_non_integer_is_usage_error(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    for key in ("total_conversations", "min_turns", "max_turns"):
        assert cli.main(["rules", "set", key, "seven"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert key in captured.err

    assert cli.main(["rules", "set", "total_conversations", "1.5"]) == 2
    assert capsys.readouterr().out == ""


def test_rules_set_total_zero_is_refusal(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)
    path.unlink(missing_ok=True)

    assert cli.main(["rules", "set", "total_conversations", "0"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert "total_conversations" in captured.err
    assert not path.exists(), "a refused value must not create the rules file"


def test_rules_set_negative_total_is_refusal(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "total_conversations", "-5"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())


def test_rules_set_max_below_min_is_refusal(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)
    path.unlink(missing_ok=True)

    assert cli.main(["rules", "set", "max_turns", "1"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert "max_turns" in captured.err and "min_turns" in captured.err
    assert not path.exists()


def test_rules_set_min_turns_zero_is_refusal(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "min_turns", "0"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())


def test_rules_set_min_above_max_is_refusal(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "min_turns", "7"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "min_turns" in captured.err and "max_turns" in captured.err


def test_rules_set_empty_language_is_refusal(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "language", ""]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert "language" in captured.err

    assert cli.main(["rules", "set", "language", "   "]) == 1
    assert capsys.readouterr().out == ""


def test_rules_set_unknown_key_is_usage_error(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "themes", "x"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "themes" in captured.err

    assert cli.main(["rules", "set", "tone", "dry"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "tone" in captured.err

    assert cli.main(["rules", "set", "replace_shipped", "false"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "replace_shipped" in captured.err


def test_rules_list_set_persists_and_prints_json_array(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)
    path.unlink(missing_ok=True)

    assert cli.main(["rules", "list-set", "tone", "dry", "clipped"]) == 0
    captured = capsys.readouterr()
    assert captured.out == 'edcsc: tone = ["dry", "clipped"]\n'
    assert captured.err == ""
    assert load_rules(path).tone == ["dry", "clipped"]

    assert cli.main(["rules", "list-set", "banned_words", "damn", "heck"]) == 0
    assert capsys.readouterr().out == 'edcsc: banned_words = ["damn", "heck"]\n'
    assert cli.main(["rules", "list-set", "lore_sources", "context/systems/"]) == 0
    assert capsys.readouterr().out == 'edcsc: lore_sources = ["context/systems/"]\n'

    rules = load_rules(path)
    assert rules.tone == ["dry", "clipped"]
    assert rules.banned_words == ["damn", "heck"]
    assert rules.lore_sources == ["context/systems/"]


def test_rules_list_set_without_items_clears_list(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "list-set", "tone", "dry", "clipped"]) == 0
    capsys.readouterr()
    assert cli.main(["rules", "list-set", "tone"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcsc: tone = []\n"
    assert load_rules(path).tone == []


def test_rules_list_set_blank_item_is_refusal(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)
    path.unlink(missing_ok=True)

    assert cli.main(["rules", "list-set", "banned_words", ""]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())

    assert cli.main(["rules", "list-set", "lore_sources", "ok", "  "]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert not path.exists()


def test_rules_list_set_unknown_key_is_usage_error(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    for key in ("themes", "language"):
        assert cli.main(["rules", "list-set", key, "x"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert key in captured.err


def test_rules_theme_add_full_flow(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)
    path.unlink(missing_ok=True)

    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "traffic",
                "--description",
                "Routine arrivals, departures and traffic-control exchanges.",
                "--count",
                "4",
                "--lore",
                "Local traffic notes.",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcsc: added theme traffic\n"
    assert captured.err == ""

    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "local-lore",
                "--description",
                "Conversations grounded in a local plot.",
                "--percent",
                "60",
            ]
        )
        == 0
    )
    assert capsys.readouterr().out == "edcsc: added theme local-lore\n"

    rules = load_rules(path)
    assert [theme.name for theme in rules.themes] == ["traffic", "local-lore"]
    first = rules.themes[0]
    assert first.description == (
        "Routine arrivals, departures and traffic-control exchanges."
    )
    assert first.lore == "Local traffic notes."
    assert first.count == 4
    assert first.percent is None
    second = rules.themes[1]
    assert second.count is None
    assert second.percent == 60
    assert second.lore == ""
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["themes"][1]["percent"] == 60


def test_rules_theme_add_duplicate_name_is_refusal(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)

    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "Traffic",
                "--description",
                "Routine traffic.",
                "--count",
                "4",
            ]
        )
        == 0
    )
    capsys.readouterr()

    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "traffic",
                "--description",
                "Another one.",
                "--count",
                "2",
            ]
        )
        == 1
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert len(load_rules(path).themes) == 1


def test_rules_theme_add_bad_count_is_argparse_usage_error(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)

    with pytest.raises(SystemExit) as raised:
        cli.main(
            [
                "rules",
                "theme-add",
                "traffic",
                "--description",
                "Routine traffic.",
                "--count",
                "abc",
            ]
        )
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_rules_theme_add_missing_or_both_amount_flags_is_usage_error(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)

    for argv in (
        ["rules", "theme-add", "traffic", "--description", "d"],
        [
            "rules",
            "theme-add",
            "traffic",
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


@pytest.mark.parametrize(
    "argv",
    [
        ["rules", "theme-add", "", "--description", "d", "--count", "1"],
        ["rules", "theme-add", "  ", "--description", "d", "--count", "1"],
        ["rules", "theme-add", "x", "--description", "  ", "--count", "1"],
        ["rules", "theme-add", "x", "--description", "d", "--count", "-1"],
        ["rules", "theme-add", "x", "--description", "d", "--percent", "0"],
        ["rules", "theme-add", "x", "--description", "d", "--percent", "101"],
        ["rules", "theme-add", "x", "--description", "d", "--percent", "-5"],
    ],
)
def test_rules_theme_add_invalid_values_are_refused(
    clean_env, monkeypatch, capsys, argv
):
    path = pinned_state(clean_env, monkeypatch)
    path.unlink(missing_ok=True)

    assert cli.main(argv) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert not path.exists()


def add_theme(name, amount_flag, amount_value):
    """Add a theme through the CLI; return nothing (or raise)."""
    code = cli.main(
        [
            "rules",
            "theme-add",
            name,
            "--description",
            f"{name} description",
            amount_flag,
            str(amount_value),
        ]
    )
    assert code == 0


def test_rules_theme_edit_changes_description_and_lore_only(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    add_theme("a", "--count", 4)
    add_theme("b", "--percent", 60)
    add_theme("c", "--count", 2)
    capsys.readouterr()

    assert (
        cli.main(
            [
                "rules",
                "theme-edit",
                "a",
                "--description",
                "Updated description.",
                "--lore",
                "Updated lore.",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcsc: edited theme a\n"
    assert captured.err == ""

    rules = load_rules(path)
    edited = rules.themes[0]
    assert edited.name == "a"
    assert edited.description == "Updated description."
    assert edited.lore == "Updated lore."
    assert edited.count == 4
    assert edited.percent is None
    # Declaration order survives the in-place edit.
    assert [theme.name for theme in rules.themes] == ["a", "b", "c"]

    assert cli.main(["rules", "show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert [theme["name"] for theme in shown["themes"]] == ["a", "b", "c"]
    assert shown["themes"][0]["description"] == "Updated description."
    assert shown["themes"][0]["lore"] == "Updated lore."


def test_rules_theme_edit_switches_count_and_percent_clearing_the_other(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    add_theme("a", "--count", 4)
    add_theme("b", "--percent", 60)
    capsys.readouterr()

    assert cli.main(["rules", "theme-edit", "a", "--percent", "50"]) == 0
    assert capsys.readouterr().out == "edcsc: edited theme a\n"
    rules = load_rules(path)
    assert rules.themes[0].percent == 50
    assert rules.themes[0].count is None
    assert rules.themes[0].description == "a description"

    assert cli.main(["rules", "theme-edit", "b", "--count", "2"]) == 0
    assert capsys.readouterr().out == "edcsc: edited theme b\n"
    rules = load_rules(path)
    assert rules.themes[1].count == 2
    assert rules.themes[1].percent is None
    assert rules.themes[1].description == "b description"

    # Lore-only edit leaves the amount untouched.
    assert cli.main(["rules", "theme-edit", "b", "--lore", "System notes."]) == 0
    capsys.readouterr()
    rules = load_rules(path)
    assert rules.themes[1].count == 2
    assert rules.themes[1].percent is None
    assert rules.themes[1].lore == "System notes."


def test_rules_theme_edit_unknown_name_is_refusal(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)
    add_theme("a", "--count", 4)
    capsys.readouterr()

    assert cli.main(["rules", "theme-edit", "nope", "--description", "x"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert load_rules(path).themes[0].description == "a description"


def test_rules_theme_edit_no_options_is_usage_error(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)
    add_theme("a", "--count", 4)
    capsys.readouterr()

    assert cli.main(["rules", "theme-edit", "a"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_rules_theme_edit_both_amount_flags_is_usage_error(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)
    add_theme("a", "--count", 4)
    capsys.readouterr()

    with pytest.raises(SystemExit) as raised:
        cli.main(["rules", "theme-edit", "a", "--count", "2", "--percent", "50"])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


@pytest.mark.parametrize(
    "argv",
    [
        ["rules", "theme-edit", "a", "--description", "  "],
        ["rules", "theme-edit", "a", "--count", "-1"],
        ["rules", "theme-edit", "a", "--percent", "0"],
        ["rules", "theme-edit", "a", "--percent", "101"],
    ],
)
def test_rules_theme_edit_invalid_values_are_refused(
    clean_env, monkeypatch, capsys, argv
):
    path = pinned_state(clean_env, monkeypatch)
    add_theme("a", "--count", 4)
    capsys.readouterr()

    assert cli.main(argv) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    rules = load_rules(path)
    assert rules.themes[0].count == 4
    assert rules.themes[0].percent is None
    assert rules.themes[0].description == "a description"


def test_rules_theme_remove_removes_and_reports(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)
    add_theme("a", "--count", 4)
    add_theme("b", "--count", 6)
    capsys.readouterr()

    assert cli.main(["rules", "theme-remove", "a"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcsc: removed theme a\n"
    assert [theme.name for theme in load_rules(path).themes] == ["b"]


def test_rules_theme_remove_unknown_is_refusal(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)
    add_theme("a", "--count", 4)
    capsys.readouterr()

    assert cli.main(["rules", "theme-remove", "nope"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert [theme.name for theme in load_rules(path).themes] == ["a"]


def test_rules_targets_prints_table_for_valid_plan(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)
    assert cli.main(["rules", "set", "total_conversations", "10"]) == 0
    add_theme("traffic-control", "--count", 4)
    add_theme("local-lore", "--percent", 60)
    capsys.readouterr()

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.splitlines() == [
        "edcsc: traffic-control: 4 (count 4)",
        "edcsc: local-lore: 6 (percent 60)",
        "edcsc: total: 10/10",
    ]


def test_rules_targets_exits_1_for_incomplete_plan(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)
    assert cli.main(["rules", "set", "total_conversations", "10"]) == 0
    add_theme("traffic-control", "--count", 4)
    capsys.readouterr()

    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert "unallocated" in captured.err


def test_rules_targets_on_missing_file_reports_incomplete_defaults(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())


def test_rules_without_subcommand_is_usage_error(clean_env, capsys):
    assert cli.main(["rules"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()


def test_rules_corrupt_file_show_exits_1_naming_path(
    clean_env, monkeypatch, capsys
):
    path = pinned_state(clean_env, monkeypatch)
    path.write_text("{broken", encoding="utf-8")

    assert cli.main(["rules", "show"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert str(path) in captured.err


def test_rules_save_oserror_is_diagnosed(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    def boom(*args):
        raise OSError("state dir is not writable")

    monkeypatch.setattr(cli, "save_rules", boom)
    assert cli.main(["rules", "set", "total_conversations", "5"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(line.startswith("error:") for line in captured.err.splitlines())
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert "Traceback" not in captured.err
