"""Guards for the copilot-events skill's assets.

The three assets ship to every user: the neutral rules schema example, the
reviewer dispatch prompt, and the shared ``generated/README.md`` template.
No author identity may ship in any skill file, the rules example must be the
exact defaults document under the rules model (no suggested themes, filters
or creative content built in), and the reviewer prompt must carry the
required placeholders, fields, severities, verdicts and checks. The shared
``generated/README.md`` template matches the sibling skills' five-skills
template byte-for-byte and documents the copilot-events family.
"""

import json
import re
from pathlib import Path

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-copilot-events"
)
ASSETS = SKILL_DIR / "assets"
SIBLING_ASSETS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-fleet-carrier-chatter"
    / "assets"
)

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


def test_rules_example_is_the_exact_defaults_document():
    from edcpe.state.rules import (
        SCHEMA_KEYS,
        default_rules,
        load_rules,
    )

    text = (ASSETS / "rules-example.json").read_text(encoding="utf-8")
    data = json.loads(text)
    assert len(SCHEMA_KEYS) == 12
    assert list(data) == list(SCHEMA_KEYS)
    assert data == default_rules().to_dict()
    assert data["label"] == ""
    assert data["personality"] == []
    assert data["tone"] == []
    assert data["themes"] == []
    assert data["filters"] == []
    assert data["target_total"] == 5
    assert data["target_overrides"] == []
    assert data["replace_shipped"] is False
    assert data["banned_words"] == []
    assert data["lore_sources"] == []
    assert data["canon_as_reality"] is True
    assert data["language"] == "English"

    # The file loads back as the defaults and parses cleanly; being the
    # unconfigured default it carries exactly the two expected "not yet
    # configured" findings and no schema, theme, filter or target problems.
    rules = load_rules(ASSETS / "rules-example.json")
    assert rules.to_dict() == data


def test_rules_example_has_no_schema_problems_beyond_unconfigured_defaults():
    from edcpe.state.rules import load_rules, rules_problems

    rules = load_rules(ASSETS / "rules-example.json")
    problems = rules_problems(rules)
    assert sorted(error for error, _ in problems) == [
        "no themes are configured",
        "personality is empty",
    ]


def test_rules_example_has_no_suggested_creative_content():
    data = json.loads(
        (ASSETS / "rules-example.json").read_text(encoding="utf-8")
    )
    assert data["label"] == ""
    assert data["personality"] == []
    assert data["tone"] == []
    assert data["themes"] == []
    assert data["filters"] == []
    assert data["target_overrides"] == []
    assert data["banned_words"] == []
    assert data["lore_sources"] == []


def test_reviewer_prompt_is_a_fill_in_template():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    for placeholder in (
        "<profile-slug>",
        "<rules-file>",
        "<rules-show-output>",
        "<rules-targets-output>",
        "<filter-report-output>",
        "<generated-file>",
        "<format-reference>",
        "<writing-brief-reference>",
        "<lore-sources-reference>",
        "<audit-reference>",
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
        "plain lines",
        "no voice tags",
        "personality",
        "event fit",
        "special shape",
        "token fitness",
        "delivery token",
        "leading filter chain",
        "the 21",
        "filter plan",
        "quota",
        "mix spread",
        "near-duplicates",
        "theme balance",
        "canon as reality",
        "tone",
        "banned words",
        "probability",
        "ascii",
    ):
        assert phrase in lowered, f"reviewer-prompt.md misses {phrase!r}"


def test_reviewer_prompt_requires_the_first_round_sameness_audit():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    flat = " ".join(text.split())
    lowered = flat.lower()
    assert "first-round sameness audit" in lowered
    assert "first round" in lowered or "round 1" in lowered
    assert "distinct idea" in lowered
    assert "one short phrase" in lowered
    assert "samey" in lowered
    assert "same opening" in lowered
    assert "template" in lowered
    assert "swapped" in lowered
    assert "rephrases" in lowered
    assert "must not pass" in lowered
    assert "Sameness audit: all" in text
    assert "Tag | Lines | Distinct ideas | Verdict" in flat
    assert "filler" in lowered or "padding" in lowered
    assert "interchangeable" in lowered
    assert "reduce @" in text
    assert "rules target-add" in text
    for lever in ("personality", "themes", "tone", "filter quotas"):
        assert lever in lowered, f"reviewer prompt misses lever {lever!r}"
    assert "never assume" in lowered
    assert "commander decides" in lowered


def test_reviewer_prompt_covers_filter_rules_and_inputs():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    lowered = " ".join(text.split()).lower()
    assert "rules targets" in lowered
    assert "filter-report" in lowered
    assert "replace_shipped" in lowered
    for key in (
        "personality",
        "themes",
        "filters",
        "target_total",
        "target_overrides",
        "banned_words",
        "lore_sources",
        "canon_as_reality",
    ):
        assert key in lowered, f"reviewer-prompt.md misses rules key {key!r}"
    assert "critical" in lowered and "important" in lowered
    assert "3 review rounds" in lowered or "three review rounds" in lowered
    assert "fallback" in lowered
    assert "capped at 2" in lowered
    assert "default, cap 2" in lowered
    assert "DefaultCommanderAddress" in text
    assert "ConfirmedCommander" in text
    assert "uncapped" in lowered


def test_generated_readme_matches_the_current_shared_template_bytes():
    """The copied asset is the shared five-skills template byte-for-byte and
    documents the copilot-events family, its row and its push command."""
    ours = (ASSETS / "generated-readme.md").read_bytes()
    sibling = (SIBLING_ASSETS / "generated-readme.md").read_bytes()
    assert ours == sibling
    text = ours.decode("utf-8")
    lowered = " ".join(text.split()).lower()
    assert "all five skills" in lowered
    assert "all four skills" not in lowered
    assert "five speech-extension family files" in lowered
    assert "Fleet-Carrier-Events.txt" in text
    assert "Station-Events.txt" in text
    assert "Copilot-Events-<profile>.txt" in text
    assert "edcpe.py push" in text
    assert "context/copilot-events/" in text
    assert "personality profile" in lowered
    assert "profile" in lowered
