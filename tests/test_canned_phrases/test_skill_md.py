"""Structural tests for the canned-phrases skill's SKILL.md.

The sibling skill's structural tests (``tests/test_skill/test_skill_md.py``)
pin the discovery surface: valid frontmatter, a body short enough to load
whole, the spine sections in order, and working reference links. These mirror
that pattern for ``edcopilot-canned-phrases``; the workflow body itself is
filled in by this task, so all contract assertions are live here.

The frontmatter parser is manual string parsing (no pyyaml dependency),
mirroring the sibling skill's structural tests: the frontmatter uses a
simple ``key: value`` subset with one nested map.
"""

import argparse
import functools
import re
from pathlib import Path

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-canned-phrases"
)
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"

# The four reference files, lowercase-dashed (Task 1's ruling 2).
EXPECTED_REFERENCES = [
    "format.md",
    "lore-sources.md",
    "voice.md",
    "workflow.md",
]

# The eight spine sections, in order.
EXPECTED_SECTIONS = [
    "Setup",
    "Interview",
    "Scan",
    "Generate",
    "Validate",
    "Write and push",
    "Report",
    "References",
]

# Activation keywords the description must carry (compared lowercased).
ACTIVATION_KEYWORDS = [
    "canned",
    "npc",
    "phrase",
    "override",
    "edcopilot",
    "elite dangerous",
    "speech extensions",
    "journal",
    "token",
]

REFERENCE_LINK_RE = re.compile(r"\]\((references/[a-z-]+\.md)\)")

# Command tokens the body names inline, e.g. ``edcph.py rules show``.
COMMAND_TOKEN_RE = re.compile(r"edcph\.py\s+([a-z][a-z-]*)(?:\s+([a-z][a-z-]*))?")
# The only parser group whose second token is a subcommand, not a flag argument.
SUBCOMMAND_GROUPS = {"rules"}


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    return value


def _frontmatter(text: str) -> tuple[dict, list[str]]:
    """Parse the simple YAML subset the frontmatter uses."""
    lines = text.splitlines()
    assert lines[0] == "---", "SKILL.md must open with a YAML frontmatter fence"
    end = lines.index("---", 1)
    data: dict = {}
    current = None
    for line in lines[1:end]:
        if not line.strip():
            continue
        if line.startswith((" ", "\t")):
            key, _, value = line.strip().partition(":")
            data.setdefault(current, {})[key.strip()] = _unquote(value)
            continue
        key, _, value = line.partition(":")
        current = key.strip()
        data[current] = _unquote(value) if value.strip() else {}
    return data, lines[end + 1 :]


def _body() -> tuple[dict, list[str]]:
    return _frontmatter(SKILL_MD.read_text(encoding="utf-8"))


def _normalised(text: str) -> str:
    """Prose wraps command forms across lines; match on single spaces."""
    return " ".join(text.split())


def _top_subparsers(parser: argparse.ArgumentParser) -> list[argparse._SubParsersAction]:
    return [
        action
        for action in parser._actions
        if isinstance(action, argparse._SubParsersAction)
    ]


def _registered_commands() -> set[str]:
    """Every command string the parser actually registers.

    Top-level subcommands (``doctor``, ``scan``, ...) plus the nested
    ``rules`` subcommands (``rules show``, ``rules target-add``, ...), so a
    documented command that the parser does not know is caught either way.
    """
    from edcph.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    # The group names themselves are registered commands too (``edcph.py
    # rules`` with no subcommand is a usage error, not an unknown command).
    commands = set(top)
    for group in SUBCOMMAND_GROUPS:
        commands |= {f"{group} {sub}" for sub in _group_subcommands(group)}
    return commands


@functools.lru_cache(maxsize=None)
def _group_subcommands(group: str) -> frozenset[str]:
    """The subcommand names the parser registers under ``group``."""
    from edcph.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    nested = [
        action
        for action in top[group]._actions
        if isinstance(action, argparse._SubParsersAction)
    ][-1].choices
    return frozenset(nested)


def _documented_commands(body: list[str]) -> set[str]:
    """The commands the body names inline, e.g. ``edcph.py rules show``.

    A second token counts as a subcommand only when the first token is a known
    group and the second is one of its registered subcommands, so ordinary
    prose after a command (``edcph.py rules and ...``) never invents one.
    """
    text = _normalised("\n".join(body))
    found: set[str] = set()
    for base, second in COMMAND_TOKEN_RE.findall(text):
        if base in SUBCOMMAND_GROUPS and second in _group_subcommands(base):
            found.add(f"{base} {second}")
        else:
            found.add(base)
    return found


class TestFrontmatter:
    """The discovery surface: only the frontmatter is read before activation."""

    def test_frontmatter_has_the_pinned_fields(self):
        data, _ = _body()
        for field in ("name", "description", "license", "compatibility", "metadata"):
            assert field in data, f"missing frontmatter field: {field}"

    def test_name_matches_the_skill_folder(self):
        data, _ = _body()
        assert data["name"] == "edcopilot-canned-phrases"
        assert data["name"] == SKILL_DIR.name

    def test_description_covers_activation_keywords(self):
        description = _body()[0]["description"].lower()
        for keyword in ACTIVATION_KEYWORDS:
            assert keyword in description, f"description never mentions {keyword!r}"

    def test_license_is_gpl_3(self):
        assert _body()[0]["license"] == "GPL-3.0"

    def test_compatibility_names_the_runtime_requirements(self):
        compatibility = _body()[0]["compatibility"]
        assert compatibility == "Requires Windows (EDCoPilot), Python 3.14+"
        assert len(compatibility) <= 500

    def test_metadata_carries_the_release_version(self):
        from edcph import __version__

        data, _ = _body()
        assert data["metadata"]["version"] == "4.0.1"
        assert data["metadata"]["version"] == __version__


class TestBodyShape:
    """Progressive disclosure only works while the body stays small."""

    def test_body_is_under_500_lines(self):
        _, body = _body()
        assert len(body) < 500, f"SKILL.md body is {len(body)} lines"

    def test_body_has_the_spine_sections_in_order(self):
        _, body = _body()
        headings = [line[3:].strip() for line in body if line.startswith("## ")]
        assert headings == EXPECTED_SECTIONS

    def test_every_linked_reference_exists(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        for relative in REFERENCE_LINK_RE.findall(text):
            path = SKILL_DIR / relative
            assert path.is_file(), f"SKILL.md links to a missing file: {relative}"
            assert path.stat().st_size > 0

    def test_body_lists_the_reference_files(self):
        """Every reference file on disk is linked from the body, and vice versa."""
        text = SKILL_MD.read_text(encoding="utf-8")
        linked = {Path(path).name for path in REFERENCE_LINK_RE.findall(text)}
        on_disk = {path.name for path in REFERENCES.glob("*.md")}
        assert on_disk == set(EXPECTED_REFERENCES), (
            f"references/ holds {sorted(on_disk)}, expected {sorted(EXPECTED_REFERENCES)}"
        )
        assert linked == on_disk, (
            f"SKILL.md links {sorted(linked)} but references/ holds {sorted(on_disk)}"
        )


class TestCommandList:
    """The commands the body names and the parser must not drift apart."""

    def test_every_documented_command_is_registered(self):
        _, body = _body()
        documented = _documented_commands(body)
        assert documented, "the body names no edcph.py commands"
        invented = documented - _registered_commands()
        assert not invented, f"the body invents commands: {sorted(invented)}"


CMDR_NAME_RE = re.compile(r"\bCMDR\s+([A-Za-z][A-Za-z0-9_]*)")
PLACEHOLDER_CMDR_NAMES = frozenset({"Example", "Your"})


class TestIdentityNeutrality:
    """Examples use neutral commander placeholders, never a real name."""

    def test_no_personal_commander_names_ship_in_the_skill(self):
        hits = []
        for path in SKILL_DIR.rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for match in CMDR_NAME_RE.finditer(text):
                if match.group(1) not in PLACEHOLDER_CMDR_NAMES:
                    hits.append(f"{path.relative_to(SKILL_DIR)}: {match.group(0)}")
        assert hits == [], f"personal commander name leaked into: {hits}"
