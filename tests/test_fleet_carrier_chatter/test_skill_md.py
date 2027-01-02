"""Structural tests for the fleet-carrier-chatter skill's SKILL.md.

Mirrors the sibling ``tests/test_space_chatter/test_skill_md.py``: valid
frontmatter, a body short enough to load whole, the ten spine sections in
order, working reference links, a References table that links every reference
and asset on disk, and a command surface that cannot drift away from the CLI's
registered subcommands. Activation keywords, the ten-step Process, the
relationship tiers, the plots/themes rules and the identity-neutrality guard
are pinned here too.

The frontmatter parser is manual string parsing (no pyyaml dependency): the
frontmatter uses a simple ``key: value`` subset with one nested map.
"""

import argparse
import functools
import re
from pathlib import Path

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-fleet-carrier-chatter"
)
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"
ASSETS = SKILL_DIR / "assets"

EXPECTED_REFERENCES = [
    "format.md",
    "interview.md",
    "lore-sources.md",
    "review.md",
    "workflow.md",
    "writing-brief.md",
]

# The ten spine sections, in order.
EXPECTED_SECTIONS = [
    "Setup",
    "Process",
    "Resume rule",
    "Interview",
    "Preview gate",
    "Independent review",
    "Write and push",
    "Commit conventions",
    "Human gates",
    "References",
]

# Activation keywords the description must carry (compared lowercased).
ACTIVATION_KEYWORDS = [
    "fleet carrier",
    "carrier chatter",
    "fleet carrier events",
    "owner",
    "vip",
    "wingman",
    "squadron",
    "faction",
    "standard",
    "speech extension",
    "edcopilot",
    "elite dangerous",
    "fleet-carrier",
    "theme",
    "plot",
    "lore",
    "custom",
    "update",
    "replace",
    "review",
    "push",
]

# The commands the Process steps must name inline.
PROCESS_COMMANDS = [
    "edcfc.py doctor",
    "edcfc.py carrier-services",
    "edcfc.py rules show",
    "edcfc.py rules set",
    "edcfc.py rules list-set",
    "edcfc.py rules target-add",
    "edcfc.py rules target-remove",
    "edcfc.py rules targets",
    "edcfc.py rules theme-add",
    "edcfc.py rules theme-edit",
    "edcfc.py rules theme-remove",
    "edcfc.py rules plot-add",
    "edcfc.py rules plot-edit",
    "edcfc.py rules plot-remove",
    "edcfc.py status",
    "edcfc.py content",
    "edcfc.py validate",
    "edcfc.py validate --live",
    "edcfc.py write --payload",
    "edcfc.py push --co-author",
]

# The assets the References table must link.
REQUIRED_ASSET_LINKS = [
    "assets/generated-readme.md",
    "assets/rules-example.json",
    "assets/reviewer-prompt.md",
]

OFFICER_TOKENS = [
    "fcRefuel",
    "fcRepair",
    "fcRearm",
    "fcCommodities",
    "fcVoucherRedemption",
    "fcExploration",
    "fcShipyard",
    "fcOutfitting",
    "fcCarrierFuel",
    "fcBartender",
    "fcVistaGenomics",
    "fcBlackMarket",
    "fcPioneerSupplies",
]

CMDR_NAME_RE = re.compile(r"\bCMDR\s+([A-Za-z][A-Za-z0-9_]*)")
PLACEHOLDER_CMDR_NAMES = frozenset({"Example", "Your"})

REFERENCE_LINK_RE = re.compile(r"\]\((references/[a-z-]+\.md)\)")
ASSET_LINK_RE = re.compile(r"\]\((assets/[a-z-]+\.(?:md|json))\)")

# Command tokens the documents name inline, e.g. ``edcfc.py rules show``.
COMMAND_TOKEN_RE = re.compile(
    r"edcfc\.py\s+([a-z][a-z-]*)(?:\s+([a-z][a-z-]*))?(?:\s+([a-z][a-z-]*))?"
)
# Parser groups whose second token is a subcommand, not a flag argument.
SUBCOMMAND_GROUPS = {"rules"}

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
    from edcfc.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    nested = [
        action
        for action in top[group]._actions
        if isinstance(action, argparse._SubParsersAction)
    ][-1].choices
    return frozenset(nested)


def _registered_commands() -> set[str]:
    """Every command string the parser actually registers.

    Top-level subcommands (``doctor``, ``status``, ...) plus the nested
    ``rules`` subcommands (``rules show``, ``rules theme-add``, ...), so a
    documented command the parser does not know is caught either way.
    """
    from edcfc.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    commands = set(top)
    for group in SUBCOMMAND_GROUPS:
        commands |= {f"{group} {sub}" for sub in _group_subcommands(group)}
    return commands


def _command_name(
    base: str, second: str | None, third: str | None
) -> list[str]:
    """The documented command's token list.

    ``["rules", "show"]`` for a two-token subcommand form, else ``[base]``.
    For a subcommand group the next token is recorded unconditionally, so an
    invented subcommand such as ``rules plot-rename`` reaches the
    registered-command check instead of being masked by the bare group name.
    """
    if base in SUBCOMMAND_GROUPS and second:
        return [base, second]
    return [base]


def _documented_commands(text: str) -> set[str]:
    """The commands a document names inline, e.g. ``edcfc.py rules show``."""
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
    """The numbered steps of ``## Process``, in order.

    Each step's text includes its wrapped continuation lines so contracts
    spread across lines stay visible to assertions.
    """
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
        assert data["name"] == "edcopilot-fleet-carrier-chatter"
        assert data["name"] == SKILL_DIR.name

    def test_description_covers_activation_keywords(self):
        description = _body()[0]["description"].lower()
        for keyword in ACTIVATION_KEYWORDS:
            assert keyword in description, f"description never mentions {keyword!r}"

    def test_license_is_gpl_3(self):
        assert _body()[0]["license"] == "GPL-3.0"

    def test_compatibility_names_the_runtime_requirements(self):
        compatibility = _body()[0]["compatibility"]
        assert compatibility == "Requires Windows (EDCoPilot), Python 3.14+, and git"
        assert len(compatibility) <= 500

    def test_metadata_carries_the_release_version(self):
        from edcfc import __version__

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
        """Every reference on disk is linked, and every link points at one."""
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

    def test_body_describes_the_single_family_and_out_of_scope_families(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        lowered = text.lower()
        assert "43" in text
        for phrase in (
            "fleet carrier events",
            "owner events",
            "visitor events",
            "own-carrier social",
        ):
            assert phrase in lowered, f"SKILL.md never mentions {phrase!r}"
        # Out-of-scope families are other skills' work.
        for family in (
            "station events",
            "station chatter",
            "system content",
            "canned phrases",
        ):
            assert family in lowered, f"SKILL.md never names out-of-scope {family!r}"
        assert "out of scope" in lowered

    def test_body_documents_relationship_tiers_and_precedence(self):
        lowered = _normalised(SKILL_MD.read_text(encoding="utf-8")).lower()
        for tier in ("vip", "wingman", "squadron", "faction", "standard"):
            assert tier in lowered, f"SKILL.md never names tier {tier!r}"
        assert "vip > wingman > squadron > faction > standard" in lowered
        assert "relationship tier" in lowered

    def test_body_documents_the_thirteen_officer_tokens(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        assert "13 officer" in text.lower()
        for token in OFFICER_TOKENS:
            assert token in text, f"SKILL.md never names officer token {token}"

    def test_body_documents_plots_themes_and_quota_balances(self):
        lowered = _normalised(SKILL_MD.read_text(encoding="utf-8")).lower()
        assert "plots" in lowered and "themes" in lowered
        assert "quota" in lowered
        assert "theme balance" in lowered
        assert "plot balance" in lowered
        assert "tag scope" in lowered
        assert "running storyline" in lowered

    def test_body_documents_surgical_push_top_up_and_no_manifest(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        lowered = text.lower()
        assert "surgical" in lowered
        assert "never trim" in lowered
        assert "top-up" in lowered
        assert "attribution comments" in lowered
        assert "Prompted-By" in text
        assert "Authored-By" in text
        assert "no manifest" in lowered
        assert "REPLACE" in text
        assert "global option" in lowered
        assert "conflict" in lowered
        assert "tag_conflict" in lowered
        assert "System-Colonization" in text
        assert "NPC-Phrases" in text
        assert "feat: deploy fleet carrier events custom file" in lowered
        assert "feat: fleet carrier chatter — <summary>" in text
        assert "fix: fleet carrier chatter — <summary>" in text

    def test_body_documents_the_own_fc_social_semantics(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        lowered = text.lower()
        assert "forcetannoy" in lowered
        assert "AdVoice" in text
        for tag in (
            "SocialSpaceChatterAdsOwnFCExclusive",
            "SocialSpaceChatterAdsOwnFCAdditional",
            "SocialSpaceChatterOwnFCExclusive",
            "SocialSpaceChatterOwnFCAdditional",
        ):
            assert tag in text, f"SKILL.md never names {tag}"

    def test_body_documents_the_rules_model_keys(self):
        lowered = _normalised(SKILL_MD.read_text(encoding="utf-8")).lower()
        for key in (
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
        ):
            assert key in lowered, f"SKILL.md never mentions rules key {key!r}"
        for key in ("count", "percent", "tags", "pattern"):
            assert key in lowered

    def test_body_documents_carrier_services_detection_and_confirmation(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        lowered = text.lower()
        assert "edcfc.py carrier-services" in text
        assert "EDCFC_JOURNAL_DIR" in text
        assert "journal" in lowered
        assert "installed_services" in lowered
        assert "carrier services check" in lowered
        assert "confirm" in lowered
        assert "never silently trust" in lowered
        assert "uninstalled" in lowered
        assert "rules list-set installed_services" in lowered

    def test_body_documents_two_lanes_officer_scope_and_visitor_recommendation(self):
        enlarged = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        lowered = enlarged.lower()
        assert "owner-side" in lowered
        assert "visitor" in lowered
        assert "officer roles" in lowered
        assert "owner-side only" in lowered or "only on owner-side" in lowered
        assert "general universe" in lowered
        assert "exclusive" in lowered and "additional" in lowered
        assert "one per set" in lowered or "only one" in lowered
        assert "recommend" in lowered and "5" in enlarged
        assert "visitor plots" in lowered or "visitor_plots" in lowered
        assert "visitor_tone" in lowered


class TestProcess:
    """The Process section is the ordered spine of the whole workflow."""

    def test_process_has_ten_numbered_steps(self):
        _, body = _body()
        steps = _process_steps(body)
        assert [number for number, _ in steps] == list(range(1, 11))

    def test_process_names_every_workflow_command(self):
        _, body = _body()
        process = _normalised(_section(body, "Process"))
        for command in PROCESS_COMMANDS:
            assert command in process, f"Process never names {command!r}"

    def test_process_names_new_rules_keys_and_commands(self):
        _, body = _body()
        process = _normalised(_section(body, "Process"))
        lowered = process.lower()
        for key in (
            "own_fc_ads",
            "own_fc_chatter",
            "visitor_plots",
            "visitor_tone",
            "installed_services",
        ):
            assert key in lowered, f"Process never names rules key {key!r}"
        for form in (
            "edcfc.py rules set own_fc_ads",
            "edcfc.py rules set own_fc_chatter",
            "edcfc.py rules set visitor_plots",
            "edcfc.py rules list-set visitor_tone",
            "edcfc.py rules list-set installed_services",
        ):
            assert form in process, f"Process never names {form!r}"

    def test_process_states_the_top_up_preconditions(self):
        _, body = _body()
        lowered = _normalised("\n".join(body)).lower()
        assert "edcfc.py content" in lowered
        assert "never trim" in lowered
        assert "exceeds a target" in lowered
        assert "removed from the rules" in lowered
        assert "stop and ask the human" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered
        assert "preserve that block's `provenance`" in lowered

    def test_process_says_edcopilot_is_closed_for_push_and_restarted_after(self):
        _, body = _body()
        lowered = _normalised("\n".join(body)).lower()
        assert "edcopilot must be closed" in lowered
        assert "restart" in lowered
        assert "the user's action" in lowered

    def test_process_documents_the_review_and_push_loop(self):
        _, body = _body()
        process = _normalised(_section(body, "Process"))
        lowered = process.lower()
        assert "edcfc.py write --payload" in process
        assert "edcfc.py validate" in process
        assert "edcfc.py validate --live" in process
        assert "edcfc.py push --co-author" in process
        assert "reviewer-prompt.md" in process
        assert "make sense" in lowered

    def test_resume_rule_uses_status_and_content(self):
        _, body = _body()
        resume = _normalised(_section(body, "Resume rule"))
        assert "edcfc.py status" in resume
        assert "edcfc.py content" in resume
        assert "always exits 0" in resume.lower()


class TestCommandList:
    """The commands the documents name and the parser must not drift apart."""

    def test_every_documented_command_is_registered(self):
        texts = [SKILL_MD.read_text(encoding="utf-8"), *_all_reference_texts()]
        documented: set[str] = set()
        for text in texts:
            documented |= _documented_commands(text)
        assert documented, "the skill documents no edcfc.py commands"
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

    def test_invented_rules_subcommand_is_caught_by_the_registration_guard(self):
        """A two-token rules form must be recorded verbatim, not masked by ``rules``."""
        documented = _documented_commands("Run `edcfc.py rules theme-rename`.")
        assert "rules theme-rename" in documented
        assert documented - _registered_commands() == {"rules theme-rename"}

    def test_invented_plot_rename_subcommand_is_caught_by_the_guard(self):
        documented = _documented_commands("Run `edcfc.py rules plot-rename`.")
        assert "rules plot-rename" in documented
        assert documented - _registered_commands() == {"rules plot-rename"}

    def test_registered_rules_subcommands_are_recorded_as_two_tokens(self):
        for subcommand in sorted(_group_subcommands("rules")):
            documented = _documented_commands(f"`edcfc.py rules {subcommand}`")
            assert f"rules {subcommand}" in documented
            assert not documented - _registered_commands()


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
