"""Structural tests for the space-chatter skill's SKILL.md.

The sibling skills' structural tests pin the discovery surface: valid
frontmatter, a body short enough to load whole, the spine sections in order,
working reference links, and a command surface that cannot drift away from the
CLI's registered subcommands. These mirror that pattern for
``edcopilot-space-station-chatter``: activation keywords, the ten spine sections, the
ten-step Process, all ten references and the five assets, and identity
neutrality across the whole skill folder.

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
    / "edcopilot-space-station-chatter"
)
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"
ASSETS = SKILL_DIR / "assets"

EXPECTED_REFERENCES = [
    "events-format.md",
    "events-interview.md",
    "events-workflow.md",
    "events-writing-brief.md",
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
    "space chatter",
    "station chatter",
    "social chatter",
    "construction chatter",
    "speech extension",
    "events",
    "edcopilot",
    "elite dangerous",
    "conversation",
    "station",
    "custom",
    "update",
    "replace",
    "theme",
    "review",
]

# The commands the Process steps must name inline.
PROCESS_COMMANDS = [
    "edcsc.py doctor",
    "edcsc.py status",
    "edcsc.py rules show",
    "edcsc.py rules set",
    "edcsc.py rules list-set",
    "edcsc.py rules theme-add",
    "edcsc.py rules theme-edit",
    "edcsc.py rules theme-remove",
    "edcsc.py rules targets",
    "edcsc.py content",
    "edcsc.py write",
    "edcsc.py validate",
    "edcsc.py push",
    "edcsc.py events status",
    "edcsc.py events content",
    "edcsc.py events rules show",
    "edcsc.py events rules set",
    "edcsc.py events rules list-set",
    "edcsc.py events rules target-add",
    "edcsc.py events rules target-remove",
    "edcsc.py events rules targets",
    "edcsc.py events rules theme-add",
    "edcsc.py events rules theme-edit",
    "edcsc.py events rules theme-remove",
    "edcsc.py events write",
    "edcsc.py events validate",
    "edcsc.py events push",
]

# The assets the References table must link.
REQUIRED_ASSET_LINKS = [
    "assets/reviewer-prompt.md",
    "assets/rules-example.json",
    "assets/generated-readme.md",
    "assets/events-reviewer-prompt.md",
    "assets/events-rules-example.json",
]

CMDR_NAME_RE = re.compile(r"\bCMDR\s+([A-Za-z][A-Za-z0-9_]*)")
PLACEHOLDER_CMDR_NAMES = frozenset({"Example", "Your"})

REFERENCE_LINK_RE = re.compile(r"\]\((references/[a-z-]+\.md)\)")
ASSET_LINK_RE = re.compile(r"\]\((assets/[a-z-]+\.(?:md|json))\)")

# Command tokens the documents name inline, e.g. ``edcsc.py rules show`` and
# the nested three-token form ``edcsc.py events rules show``.
COMMAND_TOKEN_RE = re.compile(
    r"edcsc\.py\s+([a-z][a-z-]*)(?:\s+([a-z][a-z-]*))?(?:\s+([a-z][a-z-]*))?"
)
# Parser groups whose second token is a subcommand, not a flag argument.
SUBCOMMAND_GROUPS = {"rules", "events"}
# Nested subcommand groups: `events rules <sub>` takes a third token.
NESTED_SUBCOMMAND_GROUPS = {("events", "rules")}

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
    from edcsc.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    nested = [
        action
        for action in top[group]._actions
        if isinstance(action, argparse._SubParsersAction)
    ][-1].choices
    return frozenset(nested)


@functools.lru_cache(maxsize=None)
def _nested_group_subcommands(group: str, nested_name: str) -> frozenset[str]:
    """The subcommand names registered under ``group nested_name``."""
    from edcsc.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    group_commands = [
        action
        for action in top[group]._actions
        if isinstance(action, argparse._SubParsersAction)
    ][-1].choices
    nested = [
        action
        for action in group_commands[nested_name]._actions
        if isinstance(action, argparse._SubParsersAction)
    ][-1].choices
    return frozenset(nested)


def _registered_commands() -> set[str]:
    """Every command string the parser actually registers.

    Top-level subcommands (``doctor``, ``status``, ...), the nested ``rules``
    subcommands (``rules show``, ``rules theme-add``, ...), the ``events``
    subcommands (``events write``, ``events validate``, ...) and the nested
    ``events rules`` subcommands (``events rules show``, ...), so a documented
    command the parser does not know is caught either way.
    """
    from edcsc.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    commands = set(top)
    for group in SUBCOMMAND_GROUPS:
        commands |= {f"{group} {sub}" for sub in _group_subcommands(group)}
    for group, nested_name in NESTED_SUBCOMMAND_GROUPS:
        commands |= {
            f"{group} {nested_name} {sub}"
            for sub in _nested_group_subcommands(group, nested_name)
        }
    return commands


def _command_name(
    base: str, second: str | None, third: str | None
) -> list[str]:
    """The documented command's token list.

    ``["rules", "show"]`` for a two-token subcommand form,
    ``["events", "rules", "show"]`` for the nested three-token form, else
    ``[base]``. For a subcommand group the next token is recorded
    unconditionally, so an invented subcommand such as ``rules theme-rename``
    or ``events rules theme-rename`` reaches the registered-command check
    instead of being masked by the bare group name.
    """
    if base == "events" and second:
        if second == "rules":
            if third:
                return [base, "rules", third]
            return [base, "rules"]
        return [base, second]
    if base in SUBCOMMAND_GROUPS and second:
        return [base, second]
    return [base]


def _documented_commands(text: str) -> set[str]:
    """The commands a document names inline, e.g. ``edcsc.py rules show``."""
    found: set[str] = set()
    for base, second, third in COMMAND_TOKEN_RE.findall(_normalised(text)):
        tokens = _command_name(base, second, third)
        found.add(tokens[0])
        if len(tokens) >= 2:
            found.add(" ".join(tokens[:2]))
        if len(tokens) == 3:
            found.add(" ".join(tokens))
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
        assert data["name"] == "edcopilot-space-station-chatter"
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
        from edcsc import __version__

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

    def test_body_documents_no_comment_rule_and_manifest_provenance(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        lowered = _normalised(text).lower()
        assert "provenance lives in the manifest" in lowered
        assert "no comment lines" in lowered
        assert "comment_forbidden" in text
        assert "replace_forbidden" in text
        assert "prompted_by" in text
        assert "thinking_level" in text
        assert "supplement" in lowered
        assert "copy-pasteable" in lowered
        for stale in (
            "<!-- prompted-by",
            "<!-- authored-by",
            "append-to-shipped",
            "replace-shipped",
            "two-line attribution",
            "using edcopilot-space-chatter@",
            "replace_in_block",
            "replace_misplaced",
        ):
            assert stale not in lowered, (
                f"SKILL.md still mentions retired term {stale!r}"
            )
        # The station-events family genuinely uses replace_shipped and the
        # parser attribution findings, and attribution comment lines and
        # REPLACE; those terms must appear only in an events-family context,
        # never as a Space Chatter claim.
        for paragraph in re.split(r"\n\s*\n", text):
            flat = _normalised(paragraph).lower()
            for genuine in (
                "replace_shipped",
                "attribution_missing",
                "attribution_invalid",
                "attribution comments",
            ):
                if genuine in flat:
                    assert "events" in flat, (
                        f"SKILL.md mentions {genuine!r} outside an "
                        f"events-family context: {flat[:120]!r}"
                    )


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

    def test_process_states_the_top_up_preconditions(self):
        _, body = _body()
        lowered = _normalised("\n".join(body)).lower()
        assert "edcsc.py content" in lowered
        assert "never trim" in lowered
        assert "exceeds a target" in lowered
        assert "removed from the rules" in lowered
        assert "stop and ask the human" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered
        assert (
            "preserve that block's `provenance` from `edcsc.py content`"
            in lowered
        )
        assert "legacy manifest" in lowered
        assert "silently stamp" in lowered

    def test_process_says_edcopilot_is_closed_for_push_and_restarted_after(self):
        _, body = _body()
        lowered = _normalised("\n".join(body)).lower()
        assert "edcopilot must be closed" in lowered
        assert "restart" in lowered
        assert "the user's action" in lowered

    def test_resume_rule_uses_status_and_content(self):
        _, body = _body()
        resume = _normalised(_section(body, "Resume rule"))
        assert "edcsc.py status" in resume
        assert "edcsc.py content" in resume
        assert "always exits 0" in resume.lower()

    def test_process_routes_the_two_families_at_the_top(self):
        _, body = _body()
        process = _normalised(_section(body, "Process")).lower()
        assert "family" in process
        assert "space chatter" in process
        assert "station events" in process
        assert "shared" in process
        # Routing precedes the numbered steps.
        section = _section(body, "Process")
        routing_end = section.find("1. **")
        assert routing_end != -1
        assert "station events" in section[:routing_end].lower()

    def test_process_documents_the_events_write_validate_and_push_loop(self):
        _, body = _body()
        process = _normalised(_section(body, "Process")).lower()
        assert "edcsc.py events write --payload" in process
        assert "edcsc.py events validate" in process
        assert "edcsc.py events push --co-author" in process
        assert "events-reviewer-prompt.md" in process
        assert "events-rules-example.json" not in process


class TestEventsFamily:
    """The station-events family documented inside SKILL.md."""

    def test_body_summarises_the_events_rules_model(self):
        lowered = _normalised(
            SKILL_MD.read_text(encoding="utf-8")
        ).lower()
        for key in (
            "replace_shipped",
            "target_total",
            "target_overrides",
            "themes",
            "tone",
            "banned_words",
            "lore_sources",
            "canon_as_reality",
            "language",
        ):
            assert key in lowered, f"SKILL.md never mentions {key!r}"
        assert "supplement" in lowered
        assert "target 0" in lowered or "target of 0" in lowered

    def test_body_documents_shared_creative_direction_rules_and_theme_balance(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        lowered = text.lower()
        assert "creative-direction rules" in lowered
        assert "shared" in lowered
        assert "theme balance" in lowered
        assert "shared themes" in lowered
        assert "--count" in text
        assert "--percent" in text
        assert "edcsc.py events rules theme-add" in text
        assert "edcsc.py events rules theme-edit" in text
        assert "space-chatter/edcopilot-space-chatter.rules.json" in text
        assert (
            "only the three events" in lowered
            or "three events quantities" in lowered
        )

    def test_body_documents_attribution_comments_and_replace_option(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8"))
        lowered = text.lower()
        assert "attribution comment" in lowered
        assert "Prompted-By" in text
        assert "Authored-By" in text
        assert "REPLACE" in text
        assert "replace_shipped" in lowered
        assert "global option" in lowered

    def test_body_documents_surgical_push_and_conflict_refusal(self):
        lowered = _normalised(
            SKILL_MD.read_text(encoding="utf-8")
        ).lower()
        assert "surgical" in lowered
        assert "conflict" in lowered
        assert "refuse" in lowered
        assert "tag_conflict" in lowered
        assert "System-Colonization" in _normalised(
            SKILL_MD.read_text(encoding="utf-8")
        )
        assert "NPC-Phrases" in _normalised(
            SKILL_MD.read_text(encoding="utf-8")
        )
        assert "preserved verbatim" in lowered or "preserves" in lowered
        assert "feat: deploy station events custom file" in lowered

    def test_body_documents_events_state_paths_and_doctor(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        assert (
            "context/station-events/"
            "edcopilot-space-station-chatter.events.rules.json" in text
        )
        assert (
            "generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt"
            in text
        )
        assert "edcsc.py doctor" in text

    def test_preview_and_review_gates_cover_both_families(self):
        _, body = _body()
        preview = _normalised(_section(body, "Preview gate")).lower()
        assert "major tag" in preview
        assert "events" in preview
        assert "shared themes" in preview
        assert "theme balance" in preview
        assert "quota" in preview
        assert "edcsc.py events rules targets" in preview
        review = _normalised(_section(body, "Independent review"))
        assert "events-reviewer-prompt.md" in review
        assert "events" in review.lower()
        lowered = review.lower()
        assert (
            "context/space-chatter/edcopilot-space-chatter.rules.json"
            in review
        )
        assert "edcsc.py events rules targets" in review
        assert "theme balance" in lowered
        assert "quotas" in lowered
        assert "without a shell" in lowered

    def test_commit_guidance_stages_shared_rules_after_events_edits(self):
        _, body = _body()
        commit = _normalised(_section(body, "Commit conventions"))
        assert (
            "context/space-chatter/edcopilot-space-chatter.rules.json"
            in commit
        )
        assert "shared-edit events command" in commit
        assert "Space Chatter's own edits" in commit
        steps = dict(_process_steps(body))
        step10 = _normalised(steps[10])
        assert (
            "context/space-chatter/edcopilot-space-chatter.rules.json"
            in step10
        )
        assert "events rules command" in step10.lower()

    def test_process_steps_document_events_push_and_two_repo_push(self):
        _, body = _body()
        steps = dict(_process_steps(body))
        step9 = _normalised(steps[9]).lower()
        step10 = _normalised(steps[10]).lower()
        assert "edcsc.py events push --co-author" in step9
        assert "feat: deploy station events custom file" in step9
        assert "surgical" in step9
        assert "conflict" in step9 or "tag_conflict" in step9
        assert "test station events in game" in step10
        assert "context/station-events" in step10

    def test_write_and_push_documents_events_surgical_merge(self):
        _, body = _body()
        section = _normalised(_section(body, "Write and push"))
        lowered = section.lower()
        assert "surgical" in lowered
        assert "System-Colonization" in section
        assert "NPC-Phrases" in section
        assert "tag_conflict" in section
        assert "preserved verbatim" in lowered
        assert "EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt" in section
        assert "feat: deploy station events custom file" in section
        assert "edcsc.py events push --co-author" in section

    def test_commit_conventions_cover_events_family(self):
        _, body = _body()
        section = _normalised(_section(body, "Commit conventions"))
        lowered = section.lower()
        assert "feat: station events — <summary>" in section
        assert "fix: station events — <summary>" in section
        assert "context/station-events/*" in section
        assert "generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt" in section
        assert "edcsc.py events push" in section

    def test_human_gates_cover_events_family(self):
        _, body = _body()
        gates = _normalised(_section(body, "Human gates")).lower()
        assert "never run `edcsc.py events push` before the review gate" in gates
        assert "conflict" in gates
        assert "preview" in gates
        assert "full rewrite" in gates


class TestRuntimeGitWorkflow:
    """Push distinguishes the content repository from the runtime repo."""

    def test_description_and_intro_qualify_the_backup_behaviour(self):
        data, body = _body()
        blob = _normalised(" ".join([data["description"], *body])).lower()
        assert "with a backup" not in blob
        assert (
            "committing the git-backed runtime repository when applicable, "
            "else keeping a timestamped backup"
        ) in blob

    def test_setup_documents_auto_commit_and_both_repositories(self):
        _, body = _body()
        setup = _normalised(_section(body, "Setup"))
        lowered = setup.lower()
        assert "EDCSC_AUTO_COMMIT" in setup
        assert "default true" in lowered
        for token in ("false", "0", "no", "off"):
            assert token in lowered
        assert "disables the runtime-repository commit" in lowered
        assert "non-git runtime folder" in lowered
        assert "content repository" in lowered
        assert "runtime deployed-output repository" in lowered
        assert "user custom files" in lowered
        assert ".git" in setup
        assert "no parent-directory search" in lowered

    def test_process_steps_document_co_author_runtime_commit_and_two_repo_push(
        self,
    ):
        _, body = _body()
        steps = dict(_process_steps(body))
        step9 = _normalised(steps[9]).lower()
        step10 = _normalised(steps[10]).lower()
        assert "edcsc.py push --co-author" in step9
        assert "trailer text after `co-authored-by: `" in step9
        assert "🤖 opencode (<model(s)>) <noreply@opencode.ai>" in step9
        assert "feat: deploy space chatter custom file" in step9
        assert "dirty runtime tree" in step9
        assert "--co-author" in step9
        assert "no backup" in step9
        assert "non-git folder" in step9
        assert "previous non-empty live content" in step9
        assert "content repository" in step10
        assert "push the content repository's commits to its remote" in step10
        assert "runtime repository's commit" in step10
        assert "edcsc_auto_commit" in step10
        assert "git history" in step10
        assert "<state_dir>/backups/" in step10
        assert "restart edcopilot" in step10
        assert "test station chatter in game" in step10

    def test_write_and_push_documents_the_runtime_git_contract(self):
        _, body = _body()
        section = _normalised(_section(body, "Write and push"))
        lowered = section.lower()
        assert "no write, no backup, no commit" in lowered
        assert "git status --porcelain --untracked-files=all" in section
        assert "stages only the live file" in lowered
        assert "feat: deploy space chatter custom file" in section
        assert "co-authored-by: <value>" in lowered
        assert "EDCSC_AUTO_COMMIT" in section
        assert "missing or 0-byte live file is not backed up" in lowered
        assert "restores the previous live bytes" in lowered
        assert "unstages" in lowered
        assert "never commit the content repository" in lowered
        assert "subprocess" in lowered
        assert "stdlib" in lowered
        assert (
            "<state_dir>/backups/EDCoPilot.SpaceChatter.Custom."
            "<YYYYMMDDTHHMMSS>.txt"
        ) in section

    def test_commit_conventions_cover_both_repositories(self):
        _, body = _body()
        section = _normalised(_section(body, "Commit conventions"))
        lowered = section.lower()
        assert "content repository" in lowered
        assert "runtime deployed-output repository" in lowered
        assert "feat: space chatter — <summary>" in section
        assert "fix: space chatter — <summary>" in section
        assert (
            "Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>"
            in section
        )
        assert "feat: deploy space chatter custom file" in section
        assert "--co-author" in section
        assert "git history is the rollback" in lowered
        assert "clean before push" in lowered
        assert "backups are never staged or committed" in lowered
        assert "edcsc_auto_commit=false" in lowered
        assert (
            "push the content repository's commits to its remote" in lowered
        )
        assert "push the runtime repository's commit to its remote" in lowered
        assert (
            "never commit the live custom file or `<state_dir>/backups/` "
            "to the content repository" in lowered
        )

    def test_human_gates_push_bullet_and_references_row(self):
        _, body = _body()
        gates = _normalised(_section(body, "Human gates")).lower()
        assert "never run `edcsc.py push` before the review gate" in gates
        assert "push both repositories' commits to their remotes" in gates
        assert "never bypass a refusal" in gates
        refs = _normalised(_section(body, "References")).lower()
        assert "runtime-repo commit and backup" in refs
        assert "git flow" in refs

    def test_retired_push_and_git_claims_are_absent(self):
        text = _normalised(SKILL_MD.read_text(encoding="utf-8")).lower()
        for stale in (
            "never commit the live edcopilot file",
            "never touch git",
            "backs up the previous live file",
            "no previous live file to back up",
        ):
            assert stale not in text, f"SKILL.md still claims {stale!r}"


class TestCommandList:
    """The commands the documents name and the parser must not drift apart."""

    def test_every_documented_command_is_registered(self):
        texts = [SKILL_MD.read_text(encoding="utf-8"), *_all_reference_texts()]
        documented: set[str] = set()
        for text in texts:
            documented |= _documented_commands(text)
        assert documented, "the skill documents no edcsc.py commands"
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
        documented = _documented_commands("Run `edcsc.py rules theme-rename`.")
        assert "rules theme-rename" in documented
        assert documented - _registered_commands() == {"rules theme-rename"}

    def test_registered_rules_subcommands_are_recorded_as_two_tokens(self):
        for subcommand in sorted(_group_subcommands("rules")):
            documented = _documented_commands(f"`edcsc.py rules {subcommand}`")
            assert f"rules {subcommand}" in documented
            assert not documented - _registered_commands()

    def test_invented_events_rules_subcommand_is_caught_by_the_guard(self):
        """A three-token events rules form is recorded verbatim, not masked."""
        documented = _documented_commands(
            "Run `edcsc.py events rules theme-rename`."
        )
        assert "events rules theme-rename" in documented
        assert documented - _registered_commands() == {
            "events rules theme-rename"
        }

    def test_invented_events_subcommand_is_caught_by_the_guard(self):
        documented = _documented_commands("Run `edcsc.py events theme-rename`.")
        assert "events theme-rename" in documented
        assert documented - _registered_commands() == {"events theme-rename"}

    def test_registered_events_commands_are_recorded_verbatim(self):
        for subcommand in sorted(_group_subcommands("events")):
            documented = _documented_commands(f"`edcsc.py events {subcommand}`")
            assert f"events {subcommand}" in documented
            assert not documented - _registered_commands()
        for subcommand in sorted(
            _nested_group_subcommands("events", "rules")
        ):
            documented = _documented_commands(
                f"`edcsc.py events rules {subcommand}`"
            )
            assert f"events rules {subcommand}" in documented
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
