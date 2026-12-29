"""Hermetic tests for the ``edcfc rules ...`` CLI commands.

Every test pins ``EDCFC_CONTENT_ROOT`` to ``tmp_path`` so the rules file lands
in ``<tmp_path>/context/fleet-carrier-events/``, never touching a real
EDCoPilot or content folder. Usage errors exit 2 with nothing on stdout,
refusals exit 1 with ``error:``/``fix:`` (or ``edcfc: <error>`` for corrupt
state) on stderr, and successful edits print one ``edcfc:`` line on stdout.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edcfc import cli
from edcfc.state.rules import (
    DEFAULT_TONE_RULE,
    LIST_KEYS,
    SCALAR_KEYS,
    Plot,
    Rules,
    TargetOverride,
    Theme,
    load_rules,
    save_rules,
)
from edcfc.state.tags import OWNED_TAGS

RULES_FILE_NAME = "edcopilot-fleet-carrier-chatter.rules.json"


def pinned_state(tmp_path, monkeypatch):
    """Point EDCFC_CONTENT_ROOT at tmp_path; return the rules file path."""
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(tmp_path))
    return tmp_path / "context" / "fleet-carrier-events" / RULES_FILE_NAME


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


def save_seeded(path: Path, rules: Rules) -> Rules:
    """Write a complete rules file and return the rules."""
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


# ---------------------------------------------------------------------------
# rules dispatcher
# ---------------------------------------------------------------------------


def test_rules_without_subcommand_is_usage_error_exit_2(
    tmp_path, monkeypatch, capsys
):
    pinned_state(tmp_path, monkeypatch)

    assert cli.main(["rules"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith(
        "edcfc rules: a subcommand is required ("
    )
    assert "show" in captured.err


# ---------------------------------------------------------------------------
# rules show
# ---------------------------------------------------------------------------


def test_rules_show_defaults_and_corrupt_rules(tmp_path, monkeypatch, capsys):
    path = pinned_state(tmp_path, monkeypatch)

    assert cli.main(["rules", "show"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        json.dumps(default_document(), indent=2, ensure_ascii=False) + "\n"
    )
    assert list(json.loads(captured.out)) == list(default_document())

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{broken", encoding="utf-8")
    assert cli.main(["rules", "show"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("edcfc: ")
    assert str(path) in captured.err


@pytest.mark.parametrize(
    "argv",
    [
        ["rules", "show"],
        ["rules", "set", "target_total", "5"],
        ["rules", "set", "replace_shipped", "true"],
        ["rules", "list-set", "tone", "dry"],
        ["rules", "target-add", "A*", "1"],
        ["rules", "target-remove", "A*"],
        ["rules", "targets"],
        ["rules", "theme-add", "x", "--description", "d", "--count", "1"],
        ["rules", "theme-edit", "x", "--lore", "l"],
        ["rules", "theme-remove", "x"],
        ["rules", "plot-add", "x", "--description", "d", "--count", "1"],
        ["rules", "plot-edit", "x", "--lore", "l"],
        ["rules", "plot-remove", "x"],
    ],
)
def test_rules_commands_refuse_corrupt_rules(
    tmp_path, monkeypatch, capsys, argv
):
    path = pinned_state(tmp_path, monkeypatch)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{broken", encoding="utf-8")

    assert cli.main(argv) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("edcfc: ")
    assert str(path) in captured.err


# ---------------------------------------------------------------------------
# rules set
# ---------------------------------------------------------------------------


def test_rules_set_scalars_and_errors(tmp_path, monkeypatch, capsys):
    path = pinned_state(tmp_path, monkeypatch)

    for key in ("replace_shipped", "canon_as_reality"):
        assert cli.main(["rules", "set", key, "maybe"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert key in captured.err

    for raw in ("ten", "1.5"):
        assert cli.main(["rules", "set", "target_total", raw]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "target_total" in captured.err

    assert cli.main(["rules", "set", "target_total", "-1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "target_total")

    for raw in ("", "   "):
        assert cli.main(["rules", "set", "language", raw]) == 1
        captured = capsys.readouterr()
        assert_refused(captured, "language")
    assert not path.exists(), "a refused value must not create the rules file"

    assert cli.main(["rules", "set", "replace_shipped", "true"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcfc: replace_shipped = true\n"
    assert captured.err == ""
    assert path.exists()
    document = json.loads(path.read_text(encoding="utf-8"))
    assert list(document) == list(default_document())

    assert cli.main(["rules", "set", "target_total", "12"]) == 0
    assert capsys.readouterr().out == "edcfc: target_total = 12\n"
    assert cli.main(["rules", "set", "target_total", "0"]) == 0
    assert capsys.readouterr().out == "edcfc: target_total = 0\n"
    assert cli.main(["rules", "set", "canon_as_reality", "FALSE"]) == 0
    assert capsys.readouterr().out == "edcfc: canon_as_reality = false\n"
    assert cli.main(["rules", "set", "language", "French"]) == 0
    assert capsys.readouterr().out == 'edcfc: language = "French"\n'

    rules = load_rules(path)
    assert rules.replace_shipped is True
    assert rules.target_total == 0
    assert rules.canon_as_reality is False
    assert rules.language == "French"
    assert rules.themes == []
    assert rules.plots == []


def test_rules_set_own_fc_modes_visitor_plots_and_errors(
    tmp_path, monkeypatch, capsys
):
    path = pinned_state(tmp_path, monkeypatch)

    # Bad boolean usage exits 2 and creates nothing.
    for raw in ("maybe", "", "  "):
        assert cli.main(["rules", "set", "visitor_plots", raw]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "visitor_plots" in captured.err

    # Invalid modes are refusals (exit 1) and create nothing.
    for key in ("own_fc_ads", "own_fc_chatter"):
        for raw in ("sometimes", ""):
            assert cli.main(["rules", "set", key, raw]) == 1
            captured = capsys.readouterr()
            assert_refused(captured, key)
        assert not path.exists(), (
            "a refused mode must not create the rules file"
        )

    # First successful edit creates the file from full 15-key defaults.
    assert cli.main(["rules", "set", "own_fc_ads", "  ADDITIONAL  "]) == 0
    captured = capsys.readouterr()
    assert captured.out == 'edcfc: own_fc_ads = "additional"\n'
    assert captured.err == ""
    assert path.exists()
    document = json.loads(path.read_text(encoding="utf-8"))
    assert list(document) == list(default_document())
    assert document == {**default_document(), "own_fc_ads": "additional"}
    assert load_rules(path).own_fc_ads == "additional"

    assert cli.main(["rules", "set", "own_fc_chatter", "Exclusive"]) == 0
    captured = capsys.readouterr()
    assert captured.out == 'edcfc: own_fc_chatter = "exclusive"\n'
    assert load_rules(path).own_fc_chatter == "exclusive"

    assert cli.main(["rules", "set", "own_fc_ads", "exclusive"]) == 0
    captured = capsys.readouterr()
    assert captured.out == 'edcfc: own_fc_ads = "exclusive"\n'
    assert load_rules(path).own_fc_ads == "exclusive"

    assert cli.main(["rules", "set", "visitor_plots", "TRUE"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcfc: visitor_plots = true\n"
    assert captured.err == ""
    assert load_rules(path).visitor_plots is True

    assert cli.main(["rules", "set", "visitor_plots", "False"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcfc: visitor_plots = false\n"
    assert load_rules(path).visitor_plots is False


def test_rules_set_unknown_key_is_usage_error(tmp_path, monkeypatch, capsys):
    pinned_state(tmp_path, monkeypatch)

    for key in ("tone", "themes", "target_overrides", "plots", "banned_words"):
        assert cli.main(["rules", "set", key, "x"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert key in captured.err
        for allowed in SCALAR_KEYS:
            assert allowed in captured.err


# ---------------------------------------------------------------------------
# rules list-set
# ---------------------------------------------------------------------------


def test_rules_list_set_replaces_clears_and_refuses_blanks(
    tmp_path, monkeypatch, capsys
):
    path = pinned_state(tmp_path, monkeypatch)

    for key in ("language", "themes"):
        assert cli.main(["rules", "list-set", key, "x"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert key in captured.err
        for allowed in LIST_KEYS:
            assert allowed in captured.err

    assert cli.main(["rules", "list-set", "banned_words", ""]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "banned_words")
    assert cli.main(["rules", "list-set", "lore_sources", "ok", "  "]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "lore_sources")
    assert not path.exists()

    assert cli.main(["rules", "list-set", "tone", "dry", "clipped"]) == 0
    captured = capsys.readouterr()
    assert captured.out == 'edcfc: tone = ["dry", "clipped"]\n'
    assert captured.err == ""
    assert cli.main(["rules", "list-set", "banned_words", "damn", "heck"]) == 0
    assert capsys.readouterr().out == (
        'edcfc: banned_words = ["damn", "heck"]\n'
    )
    assert (
        cli.main(["rules", "list-set", "lore_sources", "context/systems/"])
        == 0
    )
    assert capsys.readouterr().out == (
        'edcfc: lore_sources = ["context/systems/"]\n'
    )

    rules = load_rules(path)
    assert rules.tone == ["dry", "clipped"]
    assert rules.banned_words == ["damn", "heck"]
    assert rules.lore_sources == ["context/systems/"]

    assert cli.main(["rules", "list-set", "tone"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcfc: tone = []\n"
    assert load_rules(path).tone == []

    before = load_rules(path)
    assert cli.main(["rules", "list-set", "banned_words", "damn", "   "]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "banned_words")
    assert load_rules(path) == before


def test_rules_list_set_visitor_tone_replaces_clears_and_refuses_blanks(
    tmp_path, monkeypatch, capsys
):
    path = pinned_state(tmp_path, monkeypatch)

    assert cli.main(["rules", "list-set", "visitor_tone", ""]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "visitor_tone")
    assert cli.main(["rules", "list-set", "visitor_tone", "ok", "  "]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "visitor_tone")
    assert not path.exists()

    assert (
        cli.main(
            [
                "rules",
                "list-set",
                "visitor_tone",
                "Arrived?",
                "  Safe travels.  ",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == (
        'edcfc: visitor_tone = ["Arrived?", "Safe travels."]\n'
    )
    assert captured.err == ""
    rules = load_rules(path)
    assert rules.visitor_tone == ["Arrived?", "Safe travels."]
    assert list(rules.to_dict()) == list(default_document())

    assert cli.main(["rules", "list-set", "visitor_tone"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcfc: visitor_tone = []\n"
    assert load_rules(path).visitor_tone == []

    before = load_rules(path)
    assert cli.main(["rules", "list-set", "visitor_tone", "ok", "  "]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "visitor_tone")
    assert load_rules(path) == before


def test_rules_list_set_installed_services_set_clear_and_blanks(
    tmp_path, monkeypatch, capsys
):
    path = pinned_state(tmp_path, monkeypatch)

    # Unknown-key usage message names installed_services.
    assert cli.main(["rules", "list-set", "services", "fcrefuel"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "services" in captured.err
    assert "installed_services" in captured.err

    # Blank items refuse before creating the rules file.
    for argv in (
        ["rules", "list-set", "installed_services", ""],
        ["rules", "list-set", "installed_services", "fcrefuel", "   "],
    ):
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert_refused(captured, "installed_services")
    assert not path.exists()

    assert (
        cli.main(
            [
                "rules",
                "list-set",
                "installed_services",
                " fcRefuel ",
                "fcRepair",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == (
        'edcfc: installed_services = ["fcRefuel", "fcRepair"]\n'
    )
    assert captured.err == ""
    rules = load_rules(path)
    assert rules.installed_services == ["fcRefuel", "fcRepair"]
    assert list(rules.to_dict()) == list(default_document())

    assert cli.main(["rules", "show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["installed_services"] == ["fcRefuel", "fcRepair"]
    assert list(shown) == list(default_document())

    # No items clears the list (back to unrestricted).
    assert cli.main(["rules", "list-set", "installed_services"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcfc: installed_services = []\n"
    assert load_rules(path).installed_services == []

    before = load_rules(path)
    assert (
        cli.main(["rules", "list-set", "installed_services", "ok", ""]) == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "installed_services")
    assert load_rules(path) == before


def test_rules_targets_reports_invalid_installed_service(
    tmp_path, monkeypatch, capsys
):
    path = pinned_state(tmp_path, monkeypatch)
    save_seeded(
        path,
        Rules(
            target_total=1,
            themes=[Theme(name="only", description="d", count=1)],
        ),
    )
    assert (
        cli.main(["rules", "list-set", "installed_services", "fcrefuel", "nope"])
        == 0
    )
    assert capsys.readouterr().out == (
        'edcfc: installed_services = ["fcrefuel", "nope"]\n'
    )

    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(
        captured,
        "installed_services[1] is not a service token, got 'nope'",
    )
    assert "fcrefuel" in captured.err


# ---------------------------------------------------------------------------
# rules target-add / target-remove
# ---------------------------------------------------------------------------


def test_rules_target_add_remove_and_errors(tmp_path, monkeypatch, capsys):
    path = pinned_state(tmp_path, monkeypatch)

    for pattern in ("", "   "):
        assert cli.main(["rules", "target-add", pattern, "2"]) == 1
        captured = capsys.readouterr()
        assert_refused(captured, "pattern")

    for raw in ("abc", "1.5"):
        assert cli.main(["rules", "target-add", "SocialSpace*", raw]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "count" in captured.err

    assert cli.main(["rules", "target-add", "SocialSpace*", "-1"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "count")
    assert not path.exists()

    assert (
        cli.main(["rules", "target-add", "SocialSpace*", "12"]) == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcfc: target override: SocialSpace* = 12\n"
    assert captured.err == ""
    assert cli.main(["rules", "target-add", "Construction*", "3"]) == 0
    assert capsys.readouterr().out == (
        "edcfc: target override: Construction* = 3\n"
    )
    rules = load_rules(path)
    assert [
        (override.pattern, override.count)
        for override in rules.target_overrides
    ] == [("SocialSpace*", 12), ("Construction*", 3)]

    assert cli.main(["rules", "target-add", "A*", "1"]) == 0
    assert cli.main(["rules", "target-add", "A*", "2"]) == 0
    assert cli.main(["rules", "target-add", "B*", "3"]) == 0
    capsys.readouterr()

    assert cli.main(["rules", "target-remove", "A*"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcfc: removed target override: A*\n"
    assert captured.err == ""
    rules = load_rules(path)
    assert [
        (override.pattern, override.count)
        for override in rules.target_overrides
    ] == [
        ("SocialSpace*", 12),
        ("Construction*", 3),
        ("A*", 2),
        ("B*", 3),
    ]

    before = load_rules(path)
    assert cli.main(["rules", "target-remove", "Missing*"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "Missing*")
    assert load_rules(path) == before


# ---------------------------------------------------------------------------
# rules targets
# ---------------------------------------------------------------------------


def test_rules_targets_prints_table_theme_and_plot_balance(
    tmp_path, monkeypatch, capsys
):
    path = pinned_state(tmp_path, monkeypatch)
    save_seeded(
        path,
        Rules(
            target_total=2,
            target_overrides=[
                TargetOverride(pattern="FleetCarrierOwner*", count=5)
            ],
            themes=[
                Theme(name="alpha", description="a", count=1),
                Theme(name="beta", description="b", count=2),
            ],
            plots=[
                Plot(name="home", description="h", count=3),
                Plot(
                    name="owner",
                    description="o",
                    percent=10,
                    tags=["FleetCarrierOwner*"],
                ),
            ],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    # 43 tag lines + summary + 2 themes + themed + 2 plots + plotted.
    assert len(lines) == len(OWNED_TAGS) + 7
    assert lines[0] == (
        "edcfc: FleetCarrierOwnerWelcome: 5 "
        "(override: FleetCarrierOwner*)"
    )
    for tag, line in zip(OWNED_TAGS, lines[: len(OWNED_TAGS)]):
        assert line.startswith(f"edcfc: {tag}: ")
    assert "edcfc: WelcomeFleetCarrierVIP: 2 (default)" in lines
    # 41 targetable tags: 9 owner tags at 5 + 32 remaining at 2 = 109 phrases.
    assert lines[len(OWNED_TAGS)] == "edcfc: 41 tag(s), 109 phrase(s)"
    # 109 * 1/3 = 36.333 -> 36; 109 * 2/3 = 72.667 -> 72; leftover -> beta.
    assert lines[len(OWNED_TAGS) + 1] == (
        "edcfc: theme alpha: 36 phrase(s) (count 1)"
    )
    assert lines[len(OWNED_TAGS) + 2] == (
        "edcfc: theme beta: 73 phrase(s) (count 2)"
    )
    assert lines[len(OWNED_TAGS) + 3] == "edcfc: themed phrases: 109/109"
    assert lines[len(OWNED_TAGS) + 4] == (
        "edcfc: plot home: 3 phrase(s) (count 3)"
    )
    assert lines[len(OWNED_TAGS) + 5] == (
        "edcfc: plot owner: 10 phrase(s) (percent 10); "
        "tags: FleetCarrierOwner*"
    )
    assert lines[len(OWNED_TAGS) + 6] == "edcfc: plotted phrases: 13/109"


def test_rules_targets_prints_percent_amounts(tmp_path, monkeypatch, capsys):
    path = pinned_state(tmp_path, monkeypatch)
    save_seeded(
        path,
        Rules(
            target_total=10,
            themes=[
                Theme(name="half", description="a", percent=50.0),
                Theme(name="quarter", description="b", percent=25),
                Theme(name="rest", description="c", percent=25),
            ],
            plots=[Plot(name="tenth", description="d", percent=10.0)],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    # 41 targetable tags * 10 = 410 phrases.
    assert "edcfc: theme half: 205 phrase(s) (percent 50)" in lines
    assert "edcfc: theme quarter: 103 phrase(s) (percent 25)" in lines
    assert "edcfc: theme rest: 102 phrase(s) (percent 25)" in lines
    assert lines[-3] == "edcfc: themed phrases: 410/410"
    assert "edcfc: plot tenth: 41 phrase(s) (percent 10)" in lines
    assert lines[-1] == "edcfc: plotted phrases: 41/410"


def test_rules_targets_omits_plot_lines_when_no_plots(
    tmp_path, monkeypatch, capsys
):
    path = pinned_state(tmp_path, monkeypatch)
    save_seeded(
        path,
        Rules(
            target_total=1,
            themes=[Theme(name="only", description="d", count=1)],
        ),
    )

    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[-2] == "edcfc: theme only: 41 phrase(s) (count 1)"
    assert lines[-1] == "edcfc: themed phrases: 41/41"
    assert not any("plot" in line for line in lines)


def test_rules_targets_problems_exit_1(tmp_path, monkeypatch, capsys):
    path = pinned_state(tmp_path, monkeypatch)

    # Unresolved targets: missing file = defaults with no target_total.
    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    errors = [
        line
        for line in captured.err.splitlines()
        if line.startswith("error:")
    ]
    fixes = [
        line for line in captured.err.splitlines() if line.startswith("fix:")
    ]
    # Default Exclusive modes zero out the two own-FC Additional tags.
    assert len(errors) == len(OWNED_TAGS) - 2
    assert len(fixes) == len(OWNED_TAGS) - 2
    assert (
        f"no effective target for tag {OWNED_TAGS[0]}" in captured.err
    )
    assert "SocialSpaceChatterAdsOwnFCAdditional" not in captured.err
    assert "SocialSpaceChatterOwnFCAdditional" not in captured.err

    # No themes configured.
    assert cli.main(["rules", "set", "target_total", "1"]) == 0
    capsys.readouterr()
    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(captured, "no themes are configured")
    assert "edcfc.py rules theme-add" in captured.err

    # Mixed theme kinds.
    save_seeded(
        path,
        Rules(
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
    assert "edcfc.py rules theme-edit" in captured.err

    # Plot quota over its tag-scope budget.
    save_seeded(
        path,
        Rules(
            target_total=2,
            themes=[Theme(name="only", description="d", count=1)],
            plots=[
                Plot(
                    name="scoped",
                    description="d",
                    count=5,
                    tags=["FleetCarrierOwnerWelcome"],
                )
            ],
        ),
    )
    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(captured, "exceeds its scope budget 2")
    assert "edcfc.py rules plot-edit scoped" in captured.err

    # Plot quotas over the total phrase line.
    save_seeded(
        path,
        Rules(
            target_total=2,
            themes=[Theme(name="only", description="d", count=1)],
            plots=[
                Plot(name="p1", description="d", count=30),
                Plot(name="p2", description="d", count=30),
                Plot(name="p3", description="d", count=30),
            ],
        ),
    )
    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(
        captured, "plot quotas sum to 90, more than the 82 phrase line(s)"
    )


def test_rules_targets_reflects_own_fc_modes_and_visitor_plots(
    tmp_path, monkeypatch, capsys
):
    path = pinned_state(tmp_path, monkeypatch)
    save_seeded(
        path,
        Rules(
            target_total=2,
            target_overrides=[
                TargetOverride(
                    pattern="SocialSpaceChatterAdsOwnFCAdditional", count=5
                ),
                TargetOverride(
                    pattern="SocialSpaceChatterAdsOwnFCExclusive", count=4
                ),
            ],
            themes=[Theme(name="only", description="d", count=1)],
        ),
    )

    # Default own_fc_ads = exclusive zeroes the Additional tag despite its
    # override; the Exclusive tag keeps its override.
    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCAdditional: 0 "
        "(override: SocialSpaceChatterAdsOwnFCAdditional)"
    ) in lines
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCExclusive: 4 "
        "(override: SocialSpaceChatterAdsOwnFCExclusive)"
    ) in lines
    assert "edcfc: SocialSpaceChatterOwnFCExclusive: 2 (default)" in lines
    assert "edcfc: SocialSpaceChatterOwnFCAdditional: 0 (default)" in lines

    # Setting own_fc_ads additional flips which of the pair is zeroed.
    assert cli.main(["rules", "set", "own_fc_ads", "additional"]) == 0
    assert capsys.readouterr().out == (
        'edcfc: own_fc_ads = "additional"\n'
    )
    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCAdditional: 5 "
        "(override: SocialSpaceChatterAdsOwnFCAdditional)"
    ) in lines
    assert (
        "edcfc: SocialSpaceChatterAdsOwnFCExclusive: 0 "
        "(override: SocialSpaceChatterAdsOwnFCExclusive)"
    ) in lines
    # 39 other tags * 2 + 5 + 2 = 85 phrases.
    assert "edcfc: 41 tag(s), 85 phrase(s)" in lines

    # A plot scoped to visitor tags refuses while visitor_plots is false.
    assert (
        cli.main(
            [
                "rules",
                "plot-add",
                "hails",
                "--description",
                "Visitor hails.",
                "--count",
                "2",
                "--tag",
                "WelcomeFleetCarrier*",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert cli.main(["rules", "targets"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert_refused(captured, "visitor_plots is false")
    assert "edcfc.py rules set visitor_plots true" in captured.err

    # Turning visitor_plots on lets the visitor-scoped plot resolve.
    assert cli.main(["rules", "set", "visitor_plots", "true"]) == 0
    assert capsys.readouterr().out == "edcfc: visitor_plots = true\n"
    assert cli.main(["rules", "targets"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert (
        "edcfc: plot hails: 2 phrase(s) (count 2); "
        "tags: WelcomeFleetCarrier*"
    ) in lines
    assert "edcfc: plotted phrases: 2/85" in lines


# ---------------------------------------------------------------------------
# rules theme-add / theme-edit / theme-remove
# ---------------------------------------------------------------------------


def test_rules_theme_add_edit_remove(tmp_path, monkeypatch, capsys):
    path = pinned_state(tmp_path, monkeypatch)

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
        ["rules", "theme-add", "  ", "--description", "d", "--count", "1"],
        ["rules", "theme-add", "x", "--description", "   ", "--count", "1"],
        ["rules", "theme-add", "x", "--description", "d", "--count", "-1"],
        ["rules", "theme-add", "x", "--description", "d", "--percent", "0"],
        ["rules", "theme-add", "x", "--description", "d", "--percent", "101"],
        ["rules", "theme-add", "x", "--description", "d", "--percent", "-5"],
    ):
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert_refused(captured)
    assert not path.exists()

    assert (
        cli.main(
            [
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
    assert captured.out == "edcfc: added theme: dock-control\n"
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
    assert capsys.readouterr().out == "edcfc: added theme: ads\n"
    assert (
        cli.main(
            [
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

    rules = load_rules(path)
    assert [theme.name for theme in rules.themes] == [
        "dock-control",
        "ads",
        "Traffic",
    ]
    added = rules.themes[0]
    assert added.description == "Docking requests."
    assert added.lore == "Dock notes."
    assert added.count == 3
    assert added.percent is None
    percent_added = rules.themes[1]
    assert percent_added.count is None
    assert percent_added.percent == 25

    # Duplicate name is case-insensitive and hints edit/remove.
    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "traffic",
                "--description",
                "Another.",
                "--count",
                "1",
            ]
        )
        == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "traffic")
    assert "edcfc rules theme-edit" in captured.err
    assert "edcfc rules theme-remove" in captured.err
    assert len(load_rules(path).themes) == 3

    # Edit in place: description, lore, then amount switches.
    assert (
        cli.main(
            [
                "rules",
                "theme-edit",
                "dock-control",
                "--description",
                "Updated description.",
                "--lore",
                "Updated lore.",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcfc: updated theme: dock-control\n"
    assert captured.err == ""
    rules = load_rules(path)
    assert [theme.name for theme in rules.themes] == [
        "dock-control",
        "ads",
        "Traffic",
    ]
    assert rules.themes[0].description == "Updated description."
    assert rules.themes[0].lore == "Updated lore."
    assert rules.themes[0].count == 3
    assert rules.themes[0].percent is None

    assert (
        cli.main(
            ["rules", "theme-edit", "ads", "--lore", "Only lore."]
        )
        == 0
    )
    capsys.readouterr()
    rules = load_rules(path)
    assert rules.themes[1].lore == "Only lore."
    assert rules.themes[1].percent == 25
    assert rules.themes[1].description == "Advertisements."

    assert (
        cli.main(
            [
                "rules",
                "theme-edit",
                "dock-control",
                "--percent",
                "50",
            ]
        )
        == 0
    )
    capsys.readouterr()
    rules = load_rules(path)
    assert rules.themes[0].percent == 50
    assert rules.themes[0].count is None
    assert rules.themes[0].description == "Updated description."

    assert (
        cli.main(
            ["rules", "theme-edit", "dock-control", "--count", "2"]
        )
        == 0
    )
    capsys.readouterr()
    rules = load_rules(path)
    assert rules.themes[0].count == 2
    assert rules.themes[0].percent is None
    assert rules.themes[1].percent == 25

    # theme-edit requires an option.
    assert cli.main(["rules", "theme-edit", "dock-control"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()

    # Both amount flags is an argparse usage error.
    with pytest.raises(SystemExit) as raised:
        cli.main(
            [
                "rules",
                "theme-edit",
                "dock-control",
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

    # Unknown name is a refusal.
    assert (
        cli.main(
            ["rules", "theme-edit", "nope", "--description", "x"]
        )
        == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "nope")

    # Invalid edit values are refused and leave the file untouched.
    before = load_rules(path)
    for argv in (
        ["rules", "theme-edit", "dock-control", "--description", "  "],
        ["rules", "theme-edit", "dock-control", "--count", "-1"],
        ["rules", "theme-edit", "dock-control", "--percent", "0"],
        ["rules", "theme-edit", "dock-control", "--percent", "101"],
    ):
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert_refused(captured)
    assert load_rules(path) == before

    # Remove is case-insensitive and preserves the rest.
    assert cli.main(["rules", "theme-remove", "TRAFFIC"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcfc: removed theme: Traffic\n"
    assert captured.err == ""
    rules = load_rules(path)
    assert [theme.name for theme in rules.themes] == ["dock-control", "ads"]

    before = load_rules(path)
    assert cli.main(["rules", "theme-remove", "nope"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "nope")
    assert load_rules(path) == before


# ---------------------------------------------------------------------------
# rules plot-add / plot-edit / plot-remove
# ---------------------------------------------------------------------------


def test_rules_plot_add_edit_remove_and_tag_scope(
    tmp_path, monkeypatch, capsys
):
    path = pinned_state(tmp_path, monkeypatch)

    for argv in (
        ["rules", "plot-add", "x", "--description", "d"],
        [
            "rules",
            "plot-add",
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

    with pytest.raises(SystemExit) as raised:
        cli.main(
            [
                "rules",
                "plot-add",
                "x",
                "--description",
                "d",
                "--count",
                "abc",
            ]
        )
    assert raised.value.code == 2
    capsys.readouterr()

    for argv in (
        ["rules", "plot-add", "", "--description", "d", "--count", "1"],
        ["rules", "plot-add", "  ", "--description", "d", "--count", "1"],
        ["rules", "plot-add", "x", "--description", "  ", "--count", "1"],
        ["rules", "plot-add", "x", "--description", "d", "--count", "-1"],
        ["rules", "plot-add", "x", "--description", "d", "--percent", "0"],
        ["rules", "plot-add", "x", "--description", "d", "--percent", "101"],
        [
            "rules",
            "plot-add",
            "x",
            "--description",
            "d",
            "--count",
            "1",
            "--tag",
            "",
        ],
        [
            "rules",
            "plot-add",
            "x",
            "--description",
            "d",
            "--count",
            "1",
            "--tag",
            "   ",
        ],
    ):
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert_refused(captured)
    assert not path.exists()

    assert (
        cli.main(
            [
                "rules",
                "plot-add",
                "lost-child",
                "--description",
                "A child keeps getting lost.",
                "--lore",
                "Recurring bit.",
                "--count",
                "2",
                "--tag",
                "FleetCarrierOwner*",
                "--tag",
                "Welcome*",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcfc: added plot: lost-child\n"
    assert captured.err == ""
    assert (
        cli.main(
            [
                "rules",
                "plot-add",
                "side-plot",
                "--description",
                "Side plot.",
                "--percent",
                "10",
            ]
        )
        == 0
    )
    assert capsys.readouterr().out == "edcfc: added plot: side-plot\n"

    rules = load_rules(path)
    assert [plot.name for plot in rules.plots] == ["lost-child", "side-plot"]
    added = rules.plots[0]
    assert added.description == "A child keeps getting lost."
    assert added.lore == "Recurring bit."
    assert added.count == 2
    assert added.percent is None
    assert added.tags == ["FleetCarrierOwner*", "Welcome*"]
    percent_added = rules.plots[1]
    assert percent_added.count is None
    assert percent_added.percent == 10
    assert percent_added.tags == []
    assert percent_added.lore == ""

    # Duplicate name is case-insensitive and hints edit/remove.
    assert (
        cli.main(
            [
                "rules",
                "plot-add",
                "LOST-CHILD",
                "--description",
                "Another.",
                "--count",
                "1",
            ]
        )
        == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "LOST-CHILD")
    assert "edcfc rules plot-edit" in captured.err
    assert "edcfc rules plot-remove" in captured.err
    assert len(load_rules(path).plots) == 2

    # plot-edit requires an option.
    assert cli.main(["rules", "plot-edit", "lost-child"]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()

    # --all-tags together with --tag is a usage error.
    assert (
        cli.main(
            [
                "rules",
                "plot-edit",
                "lost-child",
                "--tag",
                "A*",
                "--all-tags",
            ]
        )
        == 2
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip()

    # Edit description/lore preserves tags and amount.
    assert (
        cli.main(
            [
                "rules",
                "plot-edit",
                "lost-child",
                "--description",
                "Updated description.",
                "--lore",
                "Updated lore.",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcfc: updated plot: lost-child\n"
    assert captured.err == ""
    rules = load_rules(path)
    assert [plot.name for plot in rules.plots] == ["lost-child", "side-plot"]
    assert rules.plots[0].description == "Updated description."
    assert rules.plots[0].lore == "Updated lore."
    assert rules.plots[0].count == 2
    assert rules.plots[0].tags == ["FleetCarrierOwner*", "Welcome*"]

    # --percent sets percent and clears count; --count does the reverse.
    assert (
        cli.main(
            ["rules", "plot-edit", "lost-child", "--percent", "40"]
        )
        == 0
    )
    capsys.readouterr()
    rules = load_rules(path)
    assert rules.plots[0].percent == 40
    assert rules.plots[0].count is None
    assert rules.plots[0].tags == ["FleetCarrierOwner*", "Welcome*"]

    assert (
        cli.main(["rules", "plot-edit", "lost-child", "--count", "3"])
        == 0
    )
    capsys.readouterr()
    rules = load_rules(path)
    assert rules.plots[0].count == 3
    assert rules.plots[0].percent is None
    assert rules.plots[1].percent == 10

    # --tag replaces the scope.
    assert (
        cli.main(
            [
                "rules",
                "plot-edit",
                "lost-child",
                "--tag",
                "FleetCarrierOwner*",
            ]
        )
        == 0
    )
    assert capsys.readouterr().out == "edcfc: updated plot: lost-child\n"
    assert load_rules(path).plots[0].tags == ["FleetCarrierOwner*"]

    assert (
        cli.main(
            [
                "rules",
                "plot-edit",
                "lost-child",
                "--tag",
                "A*",
                "--tag",
                "B*",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert load_rules(path).plots[0].tags == ["A*", "B*"]

    # --all-tags clears the scope.
    assert (
        cli.main(["rules", "plot-edit", "lost-child", "--all-tags"]) == 0
    )
    assert capsys.readouterr().out == "edcfc: updated plot: lost-child\n"
    assert load_rules(path).plots[0].tags == []

    # Unknown name is a refusal.
    assert (
        cli.main(["rules", "plot-edit", "nope", "--lore", "l"]) == 1
    )
    captured = capsys.readouterr()
    assert_refused(captured, "no such plot: nope")

    # Invalid edit values are refused and leave the file untouched.
    before = load_rules(path)
    for argv in (
        ["rules", "plot-edit", "lost-child", "--description", "  "],
        ["rules", "plot-edit", "lost-child", "--tag", "  "],
        ["rules", "plot-edit", "lost-child", "--count", "-1"],
        ["rules", "plot-edit", "lost-child", "--percent", "0"],
        ["rules", "plot-edit", "lost-child", "--percent", "101"],
    ):
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert_refused(captured)
    assert load_rules(path) == before

    # Remove is case-insensitive and preserves the rest.
    assert cli.main(["rules", "plot-remove", "LOST-CHILD"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcfc: removed plot: lost-child\n"
    assert captured.err == ""
    rules = load_rules(path)
    assert [plot.name for plot in rules.plots] == ["side-plot"]

    before = load_rules(path)
    assert cli.main(["rules", "plot-remove", "nope"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "no such plot: nope")
    assert load_rules(path) == before


# ---------------------------------------------------------------------------
# Persistence error handling
# ---------------------------------------------------------------------------


def test_rules_save_oserror_is_diagnosed(tmp_path, monkeypatch, capsys):
    pinned_state(tmp_path, monkeypatch)

    def boom(*args):
        raise OSError("rules state dir is not writable")

    monkeypatch.setattr(cli, "save_rules", boom)
    assert cli.main(["rules", "set", "target_total", "5"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(
        line.startswith("error:") for line in captured.err.splitlines()
    )
    assert any(line.startswith("fix:") for line in captured.err.splitlines())
    assert "Traceback" not in captured.err
