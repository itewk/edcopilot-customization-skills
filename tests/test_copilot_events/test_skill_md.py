"""Structural tests for the copilot-events skill's SKILL.md.

Mirrors the sibling skills' ``tests/test_*/test_skill_md.py``: valid
frontmatter, a body short enough to load whole, the eleven spine sections in
order, working reference and asset links, and a command surface that cannot
drift away from the CLI's registered subcommands. Activation keywords, the
eleven-step Process and the identity-neutrality guard are pinned too.
"""

import argparse
import functools
import re
from pathlib import Path

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-copilot-events"
)
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"
ASSETS = SKILL_DIR / "assets"

EXPECTED_REFERENCES = [
    "audit.md",
    "format.md",
    "interview.md",
    "lore-sources.md",
    "review.md",
    "workflow.md",
    "writing-brief.md",
]

# The eleven spine sections, in order.
EXPECTED_SECTIONS = [
    "Setup",
    "Process",
    "Resume rule",
    "Interview",
    "Preview gate",
    "Filter report",
    "Independent review",
    "Write and push",
    "Commit conventions",
    "Human gates",
    "References",
]

# Activation keywords the description must carry (compared lowercased).
ACTIVATION_KEYWORDS = [
    "copilot events",
    "ship ai",
    "edie",
    "personality",
    "event phrases",
    "speech extension",
    "speaker filters",
    "filter/silence report",
    "personality profiles",
    "edcopilot",
    "elite dangerous",
    "validate",
    "review",
    "push",
    "replace",
    "update",
    "top-up",
    "custom",
]

# The commands the Process steps must name inline.
PROCESS_COMMANDS = [
    "edcpe.py doctor",
    "edcpe.py profile list",
    "edcpe.py profile new",
    "edcpe.py profile use",
    "edcpe.py rules show",
    "edcpe.py rules set",
    "edcpe.py rules list-set",
    "edcpe.py rules target-add",
    "edcpe.py rules target-remove",
    "edcpe.py rules targets",
    "edcpe.py rules theme-add",
    "edcpe.py rules theme-edit",
    "edcpe.py rules theme-remove",
    "edcpe.py rules filter-add",
    "edcpe.py rules filter-edit",
    "edcpe.py rules filter-remove",
    "edcpe.py status",
    "edcpe.py content",
    "edcpe.py write --payload",
    "edcpe.py validate",
    "edcpe.py validate --live",
    "edcpe.py filter-report",
    "edcpe.py push --co-author",
]

# The step labels of the eleven-step Process, in order.
PROCESS_STEP_LABELS = [
    "resume and check the environment",
    "interview",
    "rules",
    "preview gate",
    "compose",
    "write",
    "validate",
    "filter report",
    "independent review loop",
    "review gate and push",
    "commit, push, restart and test",
]

# The assets the References table must link.
REQUIRED_ASSET_LINKS = [
    "assets/generated-readme.md",
    "assets/rules-example.json",
    "assets/reviewer-prompt.md",
]

# Documented flags the parser must accept.
DOCUMENTED_FLAGS = [
    "--profile",
    "--label",
    "--live",
    "--tag",
    "--payload",
    "--co-author",
    "--description",
    "--lore",
    "--count",
    "--percent",
]

CMDR_NAME_RE = re.compile(r"\bCMDR\s+([A-Za-z][A-Za-z0-9_]*)")
PLACEHOLDER_CMDR_NAMES = frozenset({"Example", "Your"})

REFERENCE_LINK_RE = re.compile(r"\]\((references/[a-z-]+\.md)\)")
ASSET_LINK_RE = re.compile(r"\]\((assets/[a-z-]+\.(?:md|json))\)")

# Command tokens the documents name inline, e.g. ``edcpe.py rules show``.
COMMAND_TOKEN_RE = re.compile(
    r"edcpe\.py\s+([a-z][a-z-]*)(?:\s+([a-z][a-z-]*))?(?:\s+([a-z][a-z-]*))?"
)
# Parser groups whose second token is a subcommand, not a flag argument.
SUBCOMMAND_GROUPS = {"rules", "profile"}

STEP_RE = re.compile(r"^(\d+)\.\s+")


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


def _top_subparsers(
    parser: argparse.ArgumentParser,
) -> list[argparse._SubParsersAction]:
    return [
        action
        for action in parser._actions
        if isinstance(action, argparse._SubParsersAction)
    ]


@functools.lru_cache(maxsize=None)
def _group_subcommands(group: str) -> frozenset[str]:
    """The subcommand names the parser registers under ``group``."""
    from edcpe.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    nested = [
        action
        for action in top[group]._actions
        if isinstance(action, argparse._SubParsersAction)
    ][-1].choices
    return frozenset(nested)


def _registered_commands() -> set[str]:
    """Every command string the parser actually registers."""
    from edcpe.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    commands = set(top)
    for group in SUBCOMMAND_GROUPS:
        commands |= {f"{group} {sub}" for sub in _group_subcommands(group)}
    return commands


def _registered_flags() -> set[str]:
    """Every option string the parser registers, at any depth."""
    from edcpe.cli import build_parser

    parser = build_parser()
    flags: set[str] = set()

    def walk(node: argparse.ArgumentParser) -> None:
        for action in node._actions:
            if isinstance(action, argparse._SubParsersAction):
                for sub in action.choices.values():
                    walk(sub)
            else:
                flags.update(
                    opt
                    for opt in getattr(action, "option_strings", [])
                    if opt.startswith("--")
                )

    walk(parser)
    return flags


def _command_name(
    base: str, second: str | None, third: str | None
) -> list[str]:
    if base in SUBCOMMAND_GROUPS and second:
        return [base, second]
    return [base]


def _documented_commands(text: str) -> set[str]:
    """The commands a document names inline, e.g. ``edcpe.py rules show``."""
    found: set[str] = set()
    for base, second, third in COMMAND_TOKEN_RE.findall(_normalised(text)):
        tokens = _command_name(base, second, third)
        found.add(tokens[0])
        if len(tokens) >= 2:
            found.add(" ".join(tokens[:2]))
    return found


def _all_reference_texts() -> list[str]:
    return [
        path.read_text(encoding="utf-8")
        for path in sorted(REFERENCES.glob("*.md"))
    ]


def _section(body: list[str], name: str) -> str:
    """The text between ``## {name}`` and the next expected section."""
    text = "\n".join(body)
    start = text.find(f"## {name}")
    assert start != -1, f"SKILL.md has no ## {name} section"
    position = EXPECTED_SECTIONS.index(name)
    if position + 1 < len(EXPECTED_SECTIONS):
        end = text.find(f"\n## {EXPECTED_SECTIONS[position + 1]}", start)
        assert end != -1, f"## {name} is not followed by the next section"
    else:
        end = len(text)
    return text[start:end]


def _process_steps(body: list[str]) -> list[tuple[int, str]]:
    """The numbered steps of ``## Process``, in order."""
    steps: list[tuple[int, str]] = []
    current: tuple[int, list[str]] | None = None
    for line in _section(body, "Process").splitlines():
        match = STEP_RE.match(line)
        if match:
            if current is not None:
                steps.append((current[0], " ".join(current[1]).strip()))
            current = (int(match.group(1)), [line])
        elif current is not None and line.strip():
            current[1].append(line.strip())
    if current is not None:
        steps.append((current[0], " ".join(current[1]).strip()))
    return steps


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


class TestFrontmatter:
    """The discovery surface: only the frontmatter is read before activation."""

    def test_frontmatter_has_the_pinned_fields(self):
        data, _ = _body()
        for field in ("name", "description", "license", "compatibility", "metadata"):
            assert field in data, f"missing frontmatter field: {field}"

    def test_name_matches_the_skill_folder(self):
        data, _ = _body()
        assert data["name"] == "edcopilot-copilot-events"
        assert data["name"] == SKILL_DIR.name

    def test_description_covers_activation_keywords(self):
        description = _body()[0]["description"].lower()
        for keyword in ACTIVATION_KEYWORDS:
            assert keyword in description, f"description never mentions {keyword!r}"

    def test_description_is_third_person_triggering_conditions(self):
        description = _body()[0]["description"]
        assert description.lower().startswith("use when")
        assert not re.match(r"^(I|You)\b", description)

    def test_license_is_gpl_3(self):
        assert _body()[0]["license"] == "GPL-3.0"

    def test_compatibility_names_the_runtime_requirements(self):
        compatibility = _body()[0]["compatibility"]
        assert compatibility == "Requires Windows (EDCoPilot), Python 3.14+, and git"
        assert len(compatibility) <= 500

    def test_metadata_carries_the_release_version(self):
        from edcpe import __version__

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

    def test_body_lists_every_reference_file(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        linked = {Path(path).name for path in REFERENCE_LINK_RE.findall(text)}
        on_disk = {path.name for path in REFERENCES.glob("*.md")}
        assert on_disk == set(EXPECTED_REFERENCES), (
            f"references/ holds {sorted(on_disk)}, expected "
            f"{sorted(EXPECTED_REFERENCES)}"
        )
        assert linked == on_disk, (
            f"SKILL.md links {sorted(linked)} but references/ holds "
            f"{sorted(on_disk)}"
        )

    def test_references_section_links_the_assets(self):
        _, body = _body()
        references = _section(body, "References")
        linked = set(ASSET_LINK_RE.findall(references))
        missing = set(REQUIRED_ASSET_LINKS) - linked
        assert not missing, f"References table omits assets: {sorted(missing)}"
        for relative in linked:
            path = SKILL_DIR / relative
            assert path.is_file(), f"References links a missing asset: {relative}"
            assert path.stat().st_size > 0

    def test_body_describes_the_family_and_333_tags(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        lowered = text.lower()
        assert "333" in text
        for phrase in (
            "copilot events",
            "ship ai",
            "edie",
            "personality",
            "event phrases",
            "speech extensions",
            "filter/silence report",
            "personality profile",
        ):
            assert phrase in lowered, f"SKILL.md never mentions {phrase!r}"
        assert "out of scope" in lowered
        assert "edcopilot-copilot-events" in text

    def test_body_documents_the_rules_model_keys(self):
        lowered = _normalised(SKILL_MD.read_text(encoding="utf-8")).lower()
        for key in (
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
        ):
            assert key in lowered, f"SKILL.md never mentions rules key {key!r}"

    def test_body_notes_the_default_cap_on_short_tags(self):
        lowered = _normalised(SKILL_MD.read_text(encoding="utf-8")).lower()
        assert "capped at 2 by default" in lowered
        assert "default, cap 2" in lowered
        assert "uncapped" in lowered

    def test_body_documents_top_up_and_provenance(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        lowered = text.lower()
        assert "top-up" in lowered
        assert "never trim" in lowered
        assert "provenance" in lowered
        assert "Prompted-By" in text
        assert "Authored-By" in text
        assert "REPLACE" in text
        assert "tag_conflict" in text
        assert "surgical" in lowered


class TestProcess:
    """The Process section is the ordered spine of the whole workflow."""

    def test_process_has_eleven_numbered_steps(self):
        _, body = _body()
        steps = _process_steps(body)
        assert [number for number, _ in steps] == list(range(1, 12))

    def test_process_step_labels_are_in_order(self):
        _, body = _body()
        steps = _process_steps(body)
        for (number, text), label in zip(steps, PROCESS_STEP_LABELS):
            assert label in text.lower(), (
                f"Process step {number} never names {label!r}"
            )

    def test_process_names_every_workflow_command(self):
        _, body = _body()
        process = _normalised(_section(body, "Process"))
        for command in PROCESS_COMMANDS:
            assert command in process, f"Process never names {command!r}"

    def test_process_documents_the_review_and_push_loop(self):
        _, body = _body()
        process = _normalised(_section(body, "Process"))
        lowered = process.lower()
        assert "reviewer-prompt.md" in process
        assert "filter-report" in process
        assert "warning:" in process
        assert "make sense" in lowered
        assert "3 review rounds" in lowered or "three review rounds" in lowered
        assert "close edcopilot" in lowered or "closed" in lowered
        assert "restart" in lowered

    def test_process_relays_variation_warnings_never_pads_and_audits(self):
        _, body = _body()
        steps = dict(_process_steps(body))
        rules = steps[3].lower()
        assert "warning:" in rules
        assert "repetition risk" in rules
        assert "variation levers" in rules
        compose = steps[5].lower()
        assert "never pad" in compose
        assert "sameness gate" in compose
        review = steps[9].lower()
        assert "sameness audit" in review
        assert "first review pass" in review
        assert "variation levers" in review or "add-levers" in review

    def test_human_gates_document_the_sameness_gate(self):
        _, body = _body()
        gates = _normalised(_section(body, "Human gates"))
        lowered = gates.lower()
        assert "sameness gate" in lowered
        assert "edcpe.py rules target-add" in gates
        assert "lower the affected tags' targets" in lowered
        assert (
            "trimming those tags is allowed only with this explicit choice"
            in lowered
        )
        assert "add variation levers" in lowered
        assert "accept" in lowered
        assert "never pad" in lowered

    def test_resume_rule_uses_status_and_content(self):
        _, body = _body()
        resume = _normalised(_section(body, "Resume rule"))
        assert "edcpe.py status" in resume
        assert "edcpe.py content" in resume
        assert "always exits 0" in resume.lower()
        assert "fresh content root" in resume.lower()
        assert "profile: null" in resume

    def test_independent_review_documents_unreachable_fallback(self):
        _, body = _body()
        review = _normalised(_section(body, "Independent review")).lower()
        assert "unreachable" in review
        assert "fallback" in review
        assert "say which fallback was used" in review
        assert "fresh session" in review
        assert "model fallback chain" in review
        assert "explicit checklist" in review
        assert "never silent self-approval" in review


class TestCommandList:
    """The commands the documents name and the parser must not drift apart."""

    def test_every_documented_command_is_registered(self):
        texts = [SKILL_MD.read_text(encoding="utf-8"), *_all_reference_texts()]
        documented: set[str] = set()
        for text in texts:
            documented |= _documented_commands(text)
        assert documented, "the skill documents no edcpe.py commands"
        invented = documented - _registered_commands()
        assert not invented, f"the skill invents commands: {sorted(invented)}"

    def test_every_registered_command_except_version_is_documented(self):
        texts = [SKILL_MD.read_text(encoding="utf-8"), *_all_reference_texts()]
        documented: set[str] = set()
        for text in texts:
            documented |= _documented_commands(text)
        missing = _registered_commands() - documented - {"version"}
        assert not missing, (
            f"no skill document names these commands: {sorted(missing)}"
        )

    def test_process_names_only_registered_commands(self):
        _, body = _body()
        documented = _documented_commands(_section(body, "Process"))
        invented = documented - _registered_commands()
        assert not invented, f"Process invents commands: {sorted(invented)}"

    def test_invented_rules_subcommand_is_caught_by_the_guard(self):
        documented = _documented_commands("Run `edcpe.py rules filter-rename`.")
        assert "rules filter-rename" in documented
        assert documented - _registered_commands() == {"rules filter-rename"}

    def test_invented_profile_subcommand_is_caught_by_the_guard(self):
        documented = _documented_commands("Run `edcpe.py profile delete`.")
        assert "profile delete" in documented
        assert documented - _registered_commands() == {"profile delete"}

    def test_registered_subcommands_are_recorded_as_two_tokens(self):
        for group in sorted(SUBCOMMAND_GROUPS):
            for subcommand in sorted(_group_subcommands(group)):
                documented = _documented_commands(
                    f"`edcpe.py {group} {subcommand}`"
                )
                assert f"{group} {subcommand}" in documented
                assert not documented - _registered_commands()

    def test_documented_flags_are_accepted_by_the_parser(self):
        registered = _registered_flags()
        for flag in DOCUMENTED_FLAGS:
            assert flag in registered, f"parser does not accept --flag {flag}"


class TestIdentityNeutrality:
    """No real commander name ships anywhere in the skill folder."""

    def test_no_identity_strings_anywhere_in_the_skill_folder(self):
        hits = [
            f"{path.relative_to(SKILL_DIR)}: {match.group(0)}"
            for path, text in _text_files(SKILL_DIR)
            for match in CMDR_NAME_RE.finditer(text)
            if match.group(1) not in PLACEHOLDER_CMDR_NAMES
        ]
        assert hits == [], f"personal commander name leaked into: {hits}"
