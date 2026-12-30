"""The release version is one string, not many that drift apart.

Every skill in the bundle ships the same release version: each SKILL.md's
``metadata.version`` matches the skill's ``__version__`` constant, and the
system-content content-layer ``VERSION`` constant matches too.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / "skills"
RELEASE_VERSION = "4.0.0"

SKILL_NAMES = (
    "edcopilot-canned-phrases",
    "edcopilot-space-station-chatter",
    "edcopilot-system-content",
    "edcopilot-fleet-carrier-chatter",
    "edcopilot-copilot-events",
)


def _add_scripts_to_path(skill_name: str) -> None:
    scripts = SKILLS_DIR / skill_name / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))


for _name in SKILL_NAMES:
    _add_scripts_to_path(_name)


def _metadata_version(skill_name: str) -> str:
    """Read ``metadata.version`` out of a SKILL.md's YAML frontmatter."""
    skill_md = SKILLS_DIR / skill_name / "SKILL.md"
    lines = skill_md.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "---", f"{skill_md} does not open with frontmatter"
    in_metadata = False
    for line in lines[1:]:
        if line == "---":
            break
        if line.rstrip() == "metadata:":
            in_metadata = True
            continue
        if in_metadata and line.startswith("  "):
            key, _, value = line.strip().partition(":")
            if key == "version":
                return value.strip().strip('"').strip("'")
        elif in_metadata and line and not line.startswith(" "):
            in_metadata = False
    raise AssertionError(f"{skill_md} frontmatter has no metadata.version")


def test_all_skills_declare_the_same_metadata_version():
    for skill_name in SKILL_NAMES:
        assert _metadata_version(skill_name) == RELEASE_VERSION, skill_name


def test_system_content_version_strings_are_aligned():
    from edcg import __version__
    from edcg.content.custom_file import VERSION

    assert _metadata_version("edcopilot-system-content") == RELEASE_VERSION
    assert __version__ == RELEASE_VERSION
    assert VERSION == RELEASE_VERSION


def test_canned_phrases_version_strings_are_aligned():
    import edcph

    assert _metadata_version("edcopilot-canned-phrases") == RELEASE_VERSION
    assert edcph.__version__ == RELEASE_VERSION


def test_space_chatter_version_strings_are_aligned():
    import edcsc

    assert _metadata_version("edcopilot-space-station-chatter") == RELEASE_VERSION
    assert edcsc.__version__ == RELEASE_VERSION


def test_fleet_carrier_chatter_version_strings_are_aligned():
    import edcfc

    assert _metadata_version("edcopilot-fleet-carrier-chatter") == RELEASE_VERSION
    assert edcfc.__version__ == RELEASE_VERSION


def test_copilot_events_version_strings_are_aligned():
    import edcpe

    assert _metadata_version("edcopilot-copilot-events") == RELEASE_VERSION
    assert edcpe.__version__ == RELEASE_VERSION
