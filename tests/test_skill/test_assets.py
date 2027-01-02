"""Guards for the assets the skill ships to every new user.

``init`` creates only the skeleton (the config file, ``context/systems/`` and
``generated/``); the agent
copies ``all.rules.toml.example`` into the content repository during setup, and
the dossier template is what the agent starts from, so both must be neutral. An
author's own name, domain or first-person voice baked into either file becomes
every user's default.
"""

import re
from pathlib import Path

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-system-content"
)

CMDR_NAME_RE = re.compile(r"\bCMDR\s+([A-Za-z][A-Za-z0-9_]*)")
PLACEHOLDER_CMDR_NAMES = frozenset({"Example", "Your"})
FIRST_PERSON_RE = re.compile(r"\bI\b|\bmy\b|\bI'm\b")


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


def test_no_author_identity_strings_ship_in_the_skill():
    """No real commander names may ship in any skill file, assets included."""
    hits = [
        f"{path.relative_to(SKILL_DIR)}: {match.group(0)}"
        for path, text in _text_files(SKILL_DIR)
        for match in CMDR_NAME_RE.finditer(text)
        if match.group(1) not in PLACEHOLDER_CMDR_NAMES
    ]
    assert hits == [], f"personal commander name leaked into: {hits}"


def test_house_rules_example_is_not_first_person():
    """The example ships as the user's starting point, not the author's diary."""
    text = (SKILL_DIR / "assets" / "all.rules.toml.example").read_text(
        encoding="utf-8"
    )
    assert FIRST_PERSON_RE.findall(text) == []
