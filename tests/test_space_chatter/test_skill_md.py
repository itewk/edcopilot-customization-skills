"""Structural tests for the space-chatter skill's SKILL.md.

The sibling skills' structural tests pin the discovery surface: valid
frontmatter, a body short enough to load whole, the spine sections in order,
working reference links, and a command surface that cannot drift away from the
CLI's registered subcommands. These mirror that pattern for
``edcopilot-space-chatter``: activation keywords, the ten spine sections, the
ten-step Process, all six references and the three assets, and identity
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
    / "edcopilot-space-chatter"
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
    "space chatter",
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
]

# The assets the References table must link.
REQUIRED_ASSET_LINKS = [
    "assets/reviewer-prompt.md",
    "assets/rules-example.json",
    "assets/generated-readme.md",
]

IDENTITY_RE = re.compile(r"skyrunner|ii-?42", re.IGNORECASE)

REFERENCE_LINK_RE = re.compile(r"\]\((references/[a-z-]+\.md)\)")
ASSET_LINK_RE = re.compile(r"\]\((assets/[a-z-]+\.(?:md|json))\)")

# Command tokens the documents name inline, e.g. ``edcsc.py rules show``.
COMMAND_TOKEN_RE = re.compile(
    r"edcsc\.py\s+([a-z][a-z-]*)(?:\s+([a-z][a-z-]*))?"
)
# The only parser group whose second token is a subcommand, not a flag argument.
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
    from edcsc.cli import build_parser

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
    from edcsc.cli import build_parser

    top = _top_subparsers(build_parser())[0].choices
    commands = set(top)
    for group in SUBCOMMAND_GROUPS:
        commands |= {f"{group} {sub}" for sub in _group_subcommands(group)}
    return commands


def _command_name(base: str, second: str | None) -> list[str]:
    """``["rules", "show"]`` for any two-token subcommand form, else ``[base]``.

    For a ``rules`` command the second token is recorded unconditionally, so an
    invented subcommand such as ``rules theme-rename`` reaches the
    registered-command check instead of being masked by the bare group name.
    """
    if base in SUBCOMMAND_GROUPS and second is not None:
        return [base, second]
    return [base]


def _documented_commands(text: str) -> set[str]:
    """The commands a document names inline, e.g. ``edcsc.py rules show``."""
    found: set[str] = set()
    for base, second in COMMAND_TOKEN_RE.findall(_normalised(text)):
        tokens = _command_name(base, second)
        found.add(tokens[0])
        if len(tokens) == 2:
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
        assert data["name"] == "edcopilot-space-chatter"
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
        assert data["metadata"]["version"] == "1.0.0"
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

    def test_body_lists_the_six_reference_files(self):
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
            "replace_shipped",
            "attribution_missing",
            "<!-- prompted-by",
            "<!-- authored-by",
            "append-to-shipped",
            "replace-shipped",
            "two-line attribution",
        ):
            assert stale not in lowered, (
                f"SKILL.md still mentions retired term {stale!r}"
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


class TestIdentityNeutrality:
    """No author identity ships anywhere in the skill folder."""

    def test_no_identity_strings_anywhere_in_the_skill_folder(self):
        hits = [
            str(path.relative_to(SKILL_DIR))
            for path, text in _text_files(SKILL_DIR)
            if IDENTITY_RE.search(text)
        ]
        assert hits == [], f"author identity leaked into: {hits}"
