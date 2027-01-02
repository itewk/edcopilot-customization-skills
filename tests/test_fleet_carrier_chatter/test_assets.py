"""Guards for the fleet-carrier-chatter skill's assets.

The three assets ship to every user: the neutral rules schema example, the
shared ``generated/README.md`` template, and the reviewer dispatch prompt. No
author identity may ship in any skill file, the rules example must not be
written in the author's first person and must be the empty defaults document
under the rules model (no suggested plots or creative content built in), and
the reviewer prompt must carry the required placeholders, checks and verdict
strings. The shared ``generated/README.md`` template now covers all five
skills and the fleet-carrier-events family.
"""

import json
import re
from pathlib import Path

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-fleet-carrier-chatter"
)
ASSETS = SKILL_DIR / "assets"

CMDR_NAME_RE = re.compile(r"\bCMDR\s+([A-Za-z][A-Za-z0-9_]*)")
PLACEHOLDER_CMDR_NAMES = frozenset({"Example", "Your"})
FIRST_PERSON_RE = re.compile(r"\bI\b|\bmy\b|\bI'm\b")

REQUIRED_ASSETS = [
    "rules-example.json",
    "generated-readme.md",
    "reviewer-prompt.md",
]


def _text_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts:
            continue
        try:
            yield path, path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue


def test_required_assets_exist_and_are_non_empty():
    for name in REQUIRED_ASSETS:
        path = ASSETS / name
        assert path.is_file(), f"missing asset: {path}"
        assert path.stat().st_size > 0, f"empty asset: {path}"


def test_no_identity_strings_ship_in_the_skill():
    """No real commander name may appear anywhere in the skill folder."""
    hits = [
        f"{path.relative_to(SKILL_DIR)}: {match.group(0)}"
        for path, text in _text_files(SKILL_DIR)
        for match in CMDR_NAME_RE.finditer(text)
        if match.group(1) not in PLACEHOLDER_CMDR_NAMES
    ]
    assert hits == [], f"personal commander name leaked into: {hits}"


def test_rules_example_is_not_first_person():
    """The example ships as the user's starting point, not the author's diary."""
    text = (ASSETS / "rules-example.json").read_text(encoding="utf-8")
    assert FIRST_PERSON_RE.findall(text) == []


def test_rules_example_is_the_empty_default_schema():
    from edcfc.state.rules import (
        DEFAULT_TONE_RULE,
        SCHEMA_KEYS,
        default_rules,
        load_rules,
        rules_problems,
    )

    text = (ASSETS / "rules-example.json").read_text(encoding="utf-8")
    data = json.loads(text)
    assert len(SCHEMA_KEYS) == 15
    assert list(data) == list(SCHEMA_KEYS)
    assert (
        list(SCHEMA_KEYS).index("installed_services")
        == list(SCHEMA_KEYS).index("visitor_tone") + 1
    )
    assert data == default_rules().to_dict()
    assert data["replace_shipped"] is False
    assert data["target_total"] is None
    assert data["target_overrides"] == []
    assert data["own_fc_ads"] == "exclusive"
    assert data["own_fc_chatter"] == "exclusive"
    assert data["themes"] == []
    assert data["plots"] == []
    assert data["visitor_plots"] is False
    assert data["tone"] == [DEFAULT_TONE_RULE]
    assert data["visitor_tone"] == []
    assert data["installed_services"] == []
    assert data["banned_words"] == []
    assert data["lore_sources"] == []
    assert data["canon_as_reality"] is True
    assert data["language"] == "English"
    rules = load_rules(ASSETS / "rules-example.json")
    assert rules_problems(rules) == []
    lowered = text.lower()
    for example in (
        "lost-child",
        "borrowed-tools",
        "child",
        "borrowed",
        "tools",
    ):
        assert example not in lowered, (
            f"rules-example.json still carries suggested plot content: "
            f"{example!r}"
        )


def test_no_concrete_suggested_plot_example_names_in_docs_or_assets():
    """No suggested plot examples anywhere in the skill folder, scripts too."""
    hits = []
    for path, text in _text_files(SKILL_DIR):
        lowered = text.lower()
        for name in (
            "lost-child",
            "borrowed-tools",
            "child keeps getting lost",
            "tools keep being borrowed",
        ):
            if name in lowered:
                hits.append(f"{path.relative_to(SKILL_DIR)}: {name}")
    assert hits == [], f"suggested plot examples leaked into: {hits}"


def test_reviewer_prompt_is_a_fill_in_template():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    for placeholder in (
        "<rules-file>",
        "<rules-show-output>",
        "<rules-targets-output>",
        "<generated-file>",
        "<format-reference>",
        "<writing-brief-reference>",
        "<lore-sources-reference>",
    ):
        assert placeholder in text, (
            f"reviewer-prompt.md misses placeholder {placeholder}"
        )
    lowered = " ".join(text.split()).lower()
    assert "read" in lowered
    assert "every tag block" in lowered


def test_reviewer_prompt_finding_fields_and_severities():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    for field in ("Severity", "Tag", "Line", "Issue", "Fix"):
        assert field in text, f"reviewer-prompt.md misses finding field {field!r}"
    for severity in ("Critical", "Important", "Minor"):
        assert severity in text, f"reviewer-prompt.md misses severity {severity}"


def test_reviewer_prompt_carries_required_verdicts_and_checks():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    lowered = " ".join(text.split()).lower()
    assert "Verdict: PASS" in text
    assert "Verdict: CHANGES REQUIRED" in text
    for phrase in (
        "every tag block",
        "voice-led",
        "allowed voice",
        "tier",
        "token fitness",
        "near-duplicates",
        "theme balance",
        "plot balance",
        "scope",
        "canon as reality",
        "tone",
        "banned words",
        "probability",
        "forcetannoy",
        "ascii",
    ):
        assert phrase in lowered, f"reviewer-prompt.md misses {phrase!r}"


def test_reviewer_prompt_covers_owner_visitor_lanes_and_new_rules_keys():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    lowered = " ".join(text.split()).lower()
    assert "fifteen-key" in lowered
    for key in (
        "own_fc_ads",
        "own_fc_chatter",
        "visitor_plots",
        "visitor_tone",
        "installed_services",
    ):
        assert key in lowered, f"reviewer-prompt.md misses rules key {key!r}"
    assert "owner-side" in lowered
    assert "officer roles" in lowered
    assert "fccaptain" in lowered
    assert "exclusive" in lowered and "additional" in lowered
    assert "unselected" in lowered
    assert "visitor plot" in lowered
    assert "general universe" in lowered
    assert "rules targets" in lowered


def test_reviewer_prompt_checks_installed_carrier_services():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    lowered = " ".join(text.split()).lower()
    assert "installed_services" in lowered
    assert "confirmed installed" in lowered
    assert "uninstalled" in lowered
    assert "department" in lowered
    assert "empty" in lowered and "no restriction" in lowered
    assert "journals" in lowered
    assert "officer roles" in lowered
    assert "officer voices" in lowered


def test_generated_readme_documents_fleet_carrier_family_and_keeps_sibling_phrases():
    """The shared template covers all five skills and still carries the
    sibling families' required phrases."""
    text = (ASSETS / "generated-readme.md").read_text(encoding="utf-8")
    lowered = " ".join(text.split()).lower()
    assert "all five skills" in lowered
    assert "no comment lines" in lowered
    assert "no `replace` line" in lowered
    assert "manifest" in lowered
    assert "provenance" in lowered
    assert "copy-pasteable" in lowered
    assert "edcsc.py events push" in text
    assert "edcsc.py push" in text
    assert "edcfc.py push" in text
    assert "context/station-events/" in text
    assert "context/fleet-carrier-events/" in text
    assert "Station-Events.txt" in text
    assert "Fleet-Carrier-Events.txt" in text
    assert "Station-Chatter.txt" in text
    assert "NPC-Phrases.txt" in text
    assert "System-Colonization.txt" in text
    assert "attribution comments" in lowered
    assert "five speech-extension family files" in lowered
