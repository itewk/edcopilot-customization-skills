"""Tests for the derived workflow checklist behind ``edcg status``.

Every state is a real temporary repository: the report may only describe what
the repository and files hold (D4), so each fixture is a state a live run
actually leaves behind. The content rule is strict (D8) and is asserted against
the looser runtime reader it deliberately does not reuse.
"""

from __future__ import annotations

import pytest

from edcg.common.config import CONFIG_FILENAME, Config
from edcg.common.layout import CUSTOM_FILE_NAME, system_colonization_path
from edcg.content.rewrite import get_system_content
from edcg.repo.status import HEADING, build_status
from support import commit_all, run_git

NAME = "Test System"
SLUG = "test-system"

RULES = """[system]
names = ["Test System"]
dossier = "test-system.md"
voices = ["PortAuthority"]
"""

DOSSIER = "# Test System — system dossier\n"


@pytest.fixture(autouse=True)
def _no_ambient_edcopilot_root(monkeypatch):
    """Content is only seen through the root a test sets up itself."""
    monkeypatch.delenv("EDCG_EDCOPILOT_ROOT", raising=False)


@pytest.fixture
def runtime(monkeypatch, tmp_path):
    """EDCoPilot's "User custom files" folder, resolved from the environment."""
    edcopilot_root = tmp_path / "edcopilot-runtime"
    directory = edcopilot_root / "User custom files"
    directory.mkdir(parents=True)
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(edcopilot_root))
    return directory


def _status(root, system=None):
    return build_status(Config(content_definitions_root=root), system)


def _lines(root, system=None):
    return _status(root, system).splitlines()


def _write_definition(root):
    systems = root / "context" / "systems"
    systems.mkdir(parents=True, exist_ok=True)
    (systems / f"{SLUG}.md").write_text(DOSSIER, encoding="utf-8")
    (systems / f"{SLUG}.rules.toml").write_text(RULES, encoding="utf-8")


def _write_custom(runtime, text):
    path = runtime / CUSTOM_FILE_NAME
    path.write_text(text, encoding="utf-8")
    return path


def _write_generated(root, text):
    """The authored source of truth: the generated family file in the root."""
    path = system_colonization_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class TestRepositoryLines:
    """The lines that are the same for every system."""

    def test_blank_repository_reports_every_step_unchecked(self, git_repo):
        root = git_repo(files={"README.md": "# empty\n"})

        lines = _lines(root)

        assert lines[0] == HEADING
        assert f"[x] repository: {root}" in lines
        assert (
            f"[ ] config: no {CONFIG_FILENAME} - run edcg.py init to scaffold "
            "the repository (SKILL.md Setup step 2)"
        ) in lines
        assert (
            "[ ] house rules: no context/systems/all.rules.toml - create it from the "
            "skill's rules example and review each section with the user "
            "(SKILL.md Setup step 3)"
        ) in lines
        assert (
            "systems (the box is the saved definition; each line names what runs next):"
        ) in lines
        assert (
            "  (none yet - read references/new-system-interview.md and run the interview)"
        ) in lines
        assert not any(line.startswith("[x] definition") for line in lines)

    def test_house_rules_only_checks_the_repository_wide_steps(self, git_repo):
        root = git_repo(
            files={
                "README.md": "# empty\n",
                CONFIG_FILENAME: "[roots]\n",
                "context/systems/all.rules.toml": "[rules]\n",
            }
        )

        lines = _lines(root)

        assert f"[x] config: {CONFIG_FILENAME}" in lines
        assert f"[x] house rules: {root / 'context' / 'systems' / 'all.rules.toml'}" in lines
        assert (
            "  (none yet - read references/new-system-interview.md and run the interview)"
        ) in lines


class TestDefinitionState:
    """A definition is the dossier AND rules pair, and it lives in git."""

    def test_a_saved_definition_needs_both_files_and_a_commit(self, git_repo):
        root = git_repo(files={"README.md": "# empty\n"})
        _write_definition(root)
        commit_all(root, "edcg: scaffold Test System — system definition")

        lines = _lines(root, NAME)

        assert (
            f"[x] definition: context/systems/{SLUG}.md and context/systems/{SLUG}.rules.toml "
            "are committed"
        ) in lines

    def test_definition_files_without_a_commit_are_not_a_saved_definition(
        self, git_repo
    ):
        root = git_repo(files={"README.md": "# empty\n"})
        _write_definition(root)

        lines = _lines(root, NAME)

        assert (
            f"[ ] definition: files exist at context/systems/{SLUG}.md and "
            f"context/systems/{SLUG}.rules.toml but no commit touches context/systems/{SLUG} - "
            "run edcg.py save-definition so the pair lands in git "
            "(references/new-system-interview.md Phase 6)"
        ) in lines
        assert not any(line.startswith("[x] definition") for line in lines)

    def test_a_dossier_without_its_rules_file_is_an_incomplete_definition(
        self, git_repo
    ):
        """Half a pair is a new system, the same rule ``is_new`` applies."""
        root = git_repo(files={"README.md": "# empty\n"})
        (root / "context" / "systems").mkdir(parents=True)
        (root / "context" / "systems" / f"{SLUG}.md").write_text(DOSSIER, encoding="utf-8")
        commit_all(root, "dossier only")

        lines = _lines(root, NAME)

        assert (
            f"[ ] definition: incomplete - context/systems/{SLUG}.md exists without "
            f"context/systems/{SLUG}.rules.toml; the dossier and rules pair is the "
            "definition (is_new semantics) - run edcg.py save-definition with "
            "both files (references/new-system-interview.md Phase 5, then Phase 6)"
        ) in lines
        assert not any(line.startswith("[x] definition") for line in lines)

    def test_the_missing_definition_line_says_the_interview_is_invisible(
        self, git_repo
    ):
        """A conversation-only step must never read as a forgotten one."""
        root = git_repo(files={"README.md": "# empty\n"})

        lines = _lines(root, NAME)

        assert (
            "[ ] definition: none - the interview is conversation - status cannot "
            "see it; a missing definition here means the definition steps have "
            "not run yet; read references/new-system-interview.md (Phase 5 "
            "validation, Phase 6 save)"
        ) in lines

    def test_a_sibling_slugs_commit_is_not_this_systems_commit(self, git_repo):
        """``context/systems/sol`` must never match ``context/systems/sol-prime.md``."""
        root = git_repo(files={"README.md": "# empty\n"})
        _write_definition(root)
        sibling = f"context/systems/{SLUG}-2.md"
        (root / sibling).write_text(
            "# Test System 2 — system dossier\n", encoding="utf-8"
        )
        # Only the sibling lands in history; the pair stays uncommitted.
        run_git(root, "add", sibling)
        run_git(root, "commit", "-m", "the sibling's commit only")

        lines = _lines(root, NAME)

        assert (
            f"[ ] definition: files exist at context/systems/{SLUG}.md and "
            f"context/systems/{SLUG}.rules.toml but no commit touches context/systems/{SLUG} - "
            "run edcg.py save-definition so the pair lands in git "
            "(references/new-system-interview.md Phase 6)"
        ) in lines

    def test_a_non_git_directory_reports_an_uncommitted_definition(self, tmp_path):
        """No repository is a state with no history, not a warning or a crash."""
        _write_definition(tmp_path)

        lines = _lines(tmp_path, NAME)

        assert (
            f"[ ] definition: files exist at context/systems/{SLUG}.md and "
            f"context/systems/{SLUG}.rules.toml but no commit touches context/systems/{SLUG} - "
            "run edcg.py save-definition so the pair lands in git "
            "(references/new-system-interview.md Phase 6)"
        ) in lines


class TestContentState:
    """Authored content is counted with the strict system rule (D8)."""

    def test_content_is_counted_strictly_by_system(
        self, git_repo, runtime, monkeypatch
    ):
        root = git_repo(files={"README.md": "# empty\n"})
        # get_system_content resolves the content root from the environment; the
        # sibling content-layer tests set it the same way rather than relying on
        # the process cwd.
        monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(root))
        _write_definition(root)
        commit_all(root, "edcg: scaffold Test System — system definition")
        # v2: authored content lives in the generated family file; the checklist's
        # content line counts it there, not in the live file.
        _write_generated(
            root,
            "@SystemGreeting<~>Test System\nHello.\n"
            "@StationGreeting<~>Other System<~>Elsewhere\nHi.\n",
        )

        # The looser runtime reader keeps the station-declared tag...
        assert len(get_system_content(NAME)["tags"]) == 2
        # ...and the checklist deliberately does not: an approximate line here
        # would be a checklist that lies.
        lines = _lines(root, NAME)
        assert (
            f"[x] content: 1 authored tag for {NAME} - review with edcg.py "
            "get-content; edit in place with edcg.py rewrite-tag"
        ) in lines

    def test_no_authored_content_names_the_writing_reference(self, git_repo, runtime):
        root = git_repo(files={"README.md": "# empty\n"})
        _write_definition(root)
        commit_all(root, "edcg: scaffold Test System — system definition")

        lines = _lines(root, NAME)

        assert (
            f"[ ] content: no authored tag for {NAME} - run edcg.py "
            "writing-brief-data, validate-content and write-content "
            "(references/writing-brief.md)"
        ) in lines
        assert (
            "[ ] markers: nothing is authored yet, so there is no marker to set"
        ) in lines

    def test_an_undefined_system_points_at_the_definition_first(
        self, git_repo, runtime
    ):
        """The content pointer must not name a command the gate would refuse."""
        root = git_repo(files={"README.md": "# empty\n"})

        lines = _lines(root, NAME)

        assert (
            f"[ ] content: no authored tag for {NAME} - after the definition is "
            "saved, run edcg.py writing-brief-data, validate-content and "
            "write-content (references/writing-brief.md)"
        ) in lines


class TestMarkerState:
    """Markers are read from the parsed tags, never inferred."""

    def _defined_repo(self, git_repo):
        root = git_repo(files={"README.md": "# empty\n"})
        _write_definition(root)
        commit_all(root, "edcg: scaffold Test System — system definition")
        return root

    def test_every_authored_tag_marked_is_a_checked_line(self, git_repo, runtime):
        root = self._defined_repo(git_repo)
        # v2: the content count comes from the generated family file; the marker
        # count from the live file.
        _write_generated(
            root,
            "@SystemGreeting<~>Test System\nHello.\n"
            "@SystemBroadcast<~>Test System\nHi.\n",
        )
        _write_custom(
            runtime,
            "@SystemGreeting<~>Test System\nUPDATEDB\nHello.\n"
            "@SystemBroadcast<~>Test System\nUPDATEDB\nHi.\n",
        )

        lines = _lines(root, NAME)

        assert (
            f"[x] markers: every authored tag for {NAME} is marked for update - "
            "restart EDCoPilot, run edcg.py check-logs, then edcg.py markdb "
            "remove after the in-game upload (SKILL.md Process steps 13-16)"
        ) in lines

    def test_a_partial_marker_pass_is_still_open(self, git_repo, runtime):
        root = self._defined_repo(git_repo)
        _write_generated(
            root,
            "@SystemGreeting<~>Test System\nHello.\n"
            "@SystemBroadcast<~>Test System\nHi.\n",
        )
        _write_custom(
            runtime,
            "@SystemGreeting<~>Test System\nUPDATEDB\nHello.\n"
            "@SystemBroadcast<~>Test System\nHi.\n",
        )

        lines = _lines(root, NAME)

        assert (
            "[ ] markers: 1 authored tag not marked for update - run edcg.py "
            "markdb add for the rest (SKILL.md Process step 12)"
        ) in lines

    def test_no_marker_yet_names_the_marking_step(self, git_repo, runtime):
        root = self._defined_repo(git_repo)
        _write_generated(root, "@SystemGreeting<~>Test System\nHello.\n")
        _write_custom(runtime, "@SystemGreeting<~>Test System\nHello.\n")

        lines = _lines(root, NAME)

        assert (
            "[ ] markers: no authored tag is marked for update - after the "
            "review gate run edcg.py markdb add (SKILL.md Process step 12)"
        ) in lines

    def test_live_with_more_tags_than_generated_never_prints_a_negative_count(
        self, git_repo, runtime
    ):
        """The marker denominator is clamped at zero across the two-file split.

        content_tags comes from the generated family file and marked_tags from
        the live file; when the live file holds more marked tags for the system
        than the generated file authors (stale, hand-added, or pre-push
        divergence), the unmarked count must clamp at 0, never go negative.
        """
        root = self._defined_repo(git_repo)
        # The generated file authors ONE tag; the live file holds TWO marked
        # tags for the same system: content_tags=1, marked_tags=2.
        _write_generated(
            root,
            "@SystemGreeting<~>Test System\nHello.\n",
        )
        _write_custom(
            runtime,
            "@SystemGreeting<~>Test System\nUPDATEDB\nHello.\n"
            "@SystemBroadcast<~>Test System\nUPDATEDB\nHi.\n",
        )

        lines = _lines(root, NAME)
        marker_lines = [line for line in lines if "markers:" in line]

        # No negative count appears anywhere in the report.
        assert not any("-1" in line or "negative" in line.lower() for line in lines)
        # The clamped line reports zero unmarked, and the line stays honest
        # about the marked tags the live file actually carries.
        assert any("0 authored tags not marked for update" in line for line in marker_lines)


class TestUnreadableCustomFile:
    """A probe that cannot run is reported, never guessed at."""

    def test_an_unconfigured_edcopilot_root_is_named(self, git_repo):
        root = git_repo(files={"README.md": "# empty\n"})

        lines = _lines(root, NAME)

        # v2: the content line derives from the generated family file (which is
        # simply absent here, not a problem); the marker line carries the probe
        # failure because markers live in the live file.
        assert (
            f"[ ] content: no authored tag for {NAME} - after the definition is "
            "saved, run edcg.py writing-brief-data, validate-content and "
            "write-content (references/writing-brief.md)"
        ) in lines
        assert (
            "[ ] markers: unknown - EDCoPilot's root is not configured - run "
            "edcg.py doctor (SKILL.md Setup step 4)"
        ) in lines

    def test_a_stale_configured_root_is_named_with_its_path(self, git_repo):
        """A configured-but-gone root is not the same state as "unconfigured"."""
        root = git_repo(files={"README.md": "# empty\n"})
        gone = root / "moved-away"
        (root / CONFIG_FILENAME).write_text(
            f'[roots]\nedcopilot = "{gone.as_posix()}"\n', encoding="utf-8"
        )

        lines = _lines(root, NAME)

        assert (
            f"[ ] markers: unknown - EDCoPilot's root is configured but no "
            f"longer exists ({gone}) - run edcg.py doctor "
            "(SKILL.md Setup step 4)"
        ) in lines

    def test_a_non_utf8_custom_file_is_reported_not_crashed(
        self, git_repo, runtime
    ):
        """UnicodeDecodeError is a ValueError: unguarded it turns into exit 1."""
        root = git_repo(files={"README.md": "# empty\n"})
        (runtime / CUSTOM_FILE_NAME).write_bytes(
            "@SystemGreeting<~>Test System\nHello.\n".encode("utf-16")
        )

        lines = _lines(root, NAME)

        assert (
            "[ ] markers: unknown - the custom file cannot be read (not valid "
            "UTF-8) - run edcg.py doctor (SKILL.md Setup step 4)"
        ) in lines
        assert not any(
            line.startswith("[x] content") or line.startswith("[x] markers")
            for line in lines
        )

    def test_a_locked_custom_file_is_reported_not_crashed(
        self, git_repo, runtime, monkeypatch
    ):
        """A file EDCoPilot holds open is a probe that failed, not exit 1."""
        root = git_repo(files={"README.md": "# empty\n"})
        _write_custom(runtime, "@SystemGreeting<~>Test System\nHello.\n")

        def locked(*args, **kwargs):
            raise OSError(13, "Permission denied")

        monkeypatch.setattr("edcg.repo.status.parse_content", locked)

        lines = _lines(root, NAME)

        assert (
            "[ ] markers: unknown - the custom file cannot be read (Permission "
            "denied) - run edcg.py doctor (SKILL.md Setup step 4)"
        ) in lines
        assert not any(
            line.startswith("[x] content") or line.startswith("[x] markers")
            for line in lines
        )


class TestRepositoryWideListing:
    """Without ``--system``: one line per system, naming what runs next."""

    def test_one_line_per_system_names_the_next_action(self, git_repo, runtime):
        root = git_repo(files={"README.md": "# empty\n"})
        _write_definition(root)
        (root / "context" / "systems" / "half-done.md").write_text(
            "# Half Done — system dossier\n", encoding="utf-8"
        )
        commit_all(root, "edcg: scaffold Test System — system definition")
        # v2: the content count comes from the generated family file; the marker
        # count from the live file.
        _write_generated(root, "@SystemGreeting<~>Test System\nHello.\n")
        _write_custom(
            runtime, "@SystemGreeting<~>Test System\nUPDATEDB\nHello.\n"
        )

        lines = _lines(root)

        assert (
            f"  [x] {NAME} - definition committed, 1 authored tag, all marked for "
            "update; next: restart EDCoPilot, check-logs, then markdb remove "
            "after the in-game upload"
        ) in lines
        assert (
            "  [ ] half-done - no readable rules file names this system; next: "
            "save the dossier and rules pair (references/new-system-interview.md "
            "Phase 5)"
        ) in lines

    def test_content_written_without_a_definition_still_appears(
        self, git_repo, runtime
    ):
        """The generated family file is derived state too (D4): silence would hide a skip."""
        root = git_repo(files={"README.md": "# empty\n"})
        _write_generated(
            root, "@SystemGreeting<~>Ghost System\nUPDATEDB\nHello.\n"
        )

        lines = _lines(root)

        assert (
            "  [ ] Ghost System - no definition; next: the new-system interview "
            "(references/new-system-interview.md)"
        ) in lines

    def test_a_defined_system_without_content_names_the_writing_step(
        self, git_repo, runtime
    ):
        root = git_repo(files={"README.md": "# empty\n"})
        _write_definition(root)
        commit_all(root, "edcg: scaffold Test System — system definition")

        lines = _lines(root)

        assert (
            f"  [x] {NAME} - definition committed, no content; next: edcg.py "
            "writing-brief-data, then validate-content and write-content "
            "(references/writing-brief.md)"
        ) in lines

    def test_an_uncommitted_definition_names_the_save_step(self, git_repo):
        root = git_repo(files={"README.md": "# empty\n"})
        _write_definition(root)

        lines = _lines(root)

        assert (
            f"  [ ] {NAME} - definition files are uncommitted; next: run edcg.py "
            "save-definition so the pair lands in git"
        ) in lines

    def test_a_non_table_system_key_is_unnamed_not_a_crash(self, git_repo):
        """`system = 5` is valid TOML and names no system."""
        root = git_repo(files={"README.md": "# empty\n"})
        (root / "context" / "systems").mkdir(parents=True)
        (root / "context" / "systems" / "odd.md").write_text(DOSSIER, encoding="utf-8")
        (root / "context" / "systems" / "odd.rules.toml").write_text(
            "system = 5\n", encoding="utf-8"
        )
        commit_all(root, "odd rules")

        lines = _lines(root)

        assert (
            "  [ ] odd - no readable rules file names this system; next: save "
            "the dossier and rules pair (references/new-system-interview.md "
            "Phase 5)"
        ) in lines

    def test_a_non_utf8_rules_file_is_unnamed_not_a_crash(self, git_repo):
        """The same D9 rule as the custom file, one file over."""
        root = git_repo(files={"README.md": "# empty\n"})
        (root / "context" / "systems").mkdir(parents=True)
        (root / "context" / "systems" / "odd.md").write_text(DOSSIER, encoding="utf-8")
        (root / "context" / "systems" / "odd.rules.toml").write_bytes(
            RULES.encode("utf-16")
        )
        commit_all(root, "odd rules")

        lines = _lines(root)

        assert (
            "  [ ] odd - no readable rules file names this system; next: save "
            "the dossier and rules pair (references/new-system-interview.md "
            "Phase 5)"
        ) in lines
