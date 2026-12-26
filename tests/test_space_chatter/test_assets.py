"""Guards for the space-chatter skill's assets.

The three assets ship to every user: the neutral rules schema example, the
shared ``generated/README.md`` template, and the reviewer dispatch prompt. No
author identity may ship in any skill file, the rules example must not be
written in the author's first person, and the reviewer prompt must carry the
required verdict strings and fill-in placeholders.
"""

import json
import re
from pathlib import Path

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-space-chatter"
)
ASSETS = SKILL_DIR / "assets"

IDENTITY_RE = re.compile(r"skyrunner|ii-?42", re.IGNORECASE)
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
    """No author identity may appear anywhere in the skill folder."""
    hits = [
        str(path.relative_to(SKILL_DIR))
        for path, text in _text_files(SKILL_DIR)
        if IDENTITY_RE.search(text)
    ]
    assert hits == [], f"author identity leaked into: {hits}"


def test_rules_example_is_not_first_person():
    """The example ships as the user's starting point, not the author's diary."""
    text = (ASSETS / "rules-example.json").read_text(encoding="utf-8")
    assert FIRST_PERSON_RE.findall(text) == []


def test_rules_example_parses_with_the_documented_schema_order():
    data = json.loads(
        (ASSETS / "rules-example.json").read_text(encoding="utf-8")
    )
    assert list(data) == [
        "total_conversations",
        "min_turns",
        "max_turns",
        "themes",
        "tone",
        "banned_words",
        "lore_sources",
        "canon_as_reality",
        "language",
    ]
    assert data["themes"], "rules-example.json declares no themes"
    for theme in data["themes"]:
        assert list(theme) == [
            "name",
            "description",
            "lore",
            "count",
            "percent",
        ], "theme keys drifted out of schema order"


def test_reviewer_prompt_is_a_fill_in_template():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    for placeholder in (
        "<rules-file>",
        "<manifest-file>",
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
    assert "every conversation" in lowered


def test_generated_readme_documents_space_chatter_no_comment_rule():
    text = (ASSETS / "generated-readme.md").read_text(encoding="utf-8")
    lowered = " ".join(text.split()).lower()
    assert "no comment lines" in lowered
    assert "no `replace` line" in lowered
    assert "manifest" in lowered
    assert "provenance" in lowered
    assert "copy-pasteable" in lowered
    assert "edcsc.py push" in text
    assert "context/space-chatter/" in text
    assert "attribution comments" in lowered


def test_generated_readme_documents_runtime_git_and_non_git_push():
    text = (ASSETS / "generated-readme.md").read_text(encoding="utf-8")
    lowered = " ".join(text.split()).lower()
    assert "git repository" in lowered
    assert "commits the changed live file there" in lowered
    assert "no timestamped backup" in lowered
    assert "git history is the rollback" in lowered
    assert "<state_dir>/backups/" in text
    assert "previous non-empty live content" in lowered
    assert "after a manual copy" in lowered
    assert "runtime repository" in lowered
    assert "after backing up the previous live file" not in lowered


def test_reviewer_prompt_documents_no_comment_rule():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    lowered = " ".join(text.split()).lower()
    assert "replace_shipped" not in lowered
    assert "two-line attribution" not in lowered
    assert "attribution pair" not in lowered
    assert "no comment lines" in lowered
    assert "provenance is in the manifest" in lowered
    assert "REPLACE" in text


def test_reviewer_prompt_carries_required_verdicts_and_phrases():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    lowered = " ".join(text.split()).lower()
    assert "Verdict: PASS" in text
    assert "Verdict: CHANGES REQUIRED" in text
    assert "makes sense" in lowered
    assert "canon as reality" in lowered
    assert "token" in lowered
    assert "block" in lowered
    assert "line" in lowered


def test_reviewer_prompt_finding_fields_and_severities():
    text = (ASSETS / "reviewer-prompt.md").read_text(encoding="utf-8")
    for field in ("Severity", "Conversation", "Issue", "Fix"):
        assert field in text, f"reviewer-prompt.md misses finding field {field!r}"
    for severity in ("Critical", "Important", "Minor"):
        assert severity in text, f"reviewer-prompt.md misses severity {severity}"
