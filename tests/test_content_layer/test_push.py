"""Tests for the push_system function: surgical per-system deploy from generated to live.

The hermetic test suite builds temporary git repositories, isolates the CLI from
the developer's environment, and mocks the three network clients; those are the
shapes every test module used to re-declare for itself.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from edcg import cli
from edcg.common import config as config_module
from edcg.common.layout import system_colonization_path
from edcg.content.custom_file import write_content
from edcg.content.push import push_system
from support import run_git


SAMPLE_CONTENT_BLOCK = """@SystemGreeting<~>Test System
[<Foreman>] Welcome to Test System, <Commander>!
[<Foreman>](allbusiness) Welcome to Test System, <Commander>!

@StationGreeting<~>Test System<~>Primary Improbable Discoveries (ii-42)
[<Welder>] Docking complete at Primary Improbable Discoveries.
[<Welder>](allbusiness) Docking complete at Primary Improbable Discoveries.
"""


EXISTING_CUSTOM_CONTENT = (
    "# EDCoPilot Speech Extensions\n\n"
    "@RandomShipName<~>TestShip\n"
    "<!-- Prompted-By: CMDR Test -->\n"
    "<!-- Authored-By: 🤖 TestModel -->\n"
    "@ExistingTag <~> Existing System\n"
    "[<Voice>] Existing content.\n"
)


class TestPushSystem:
    """Tests for the push_system content layer function."""

    @pytest.fixture
    def temp_edcopilot_root(self, git_repo):
        """A committed EDCoPilot root with the custom file in place."""
        repo_path = git_repo(
            name="EDCoPilot/User custom files",
            files={"README.md": "# Test EDCoPilot Root"},
        )
        custom_file = repo_path / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text(
            EXISTING_CUSTOM_CONTENT, encoding="utf-8", newline="\r\n"
        )
        run_git(repo_path, "add", "-A")
        run_git(repo_path, "commit", "-m", "Initial content")
        return repo_path

    @pytest.fixture
    def mock_config(self, temp_edcopilot_root, git_repo, monkeypatch):
        """Point the content layer at a temp EDCoPilot root and content repo."""
        content = git_repo(name="content", files={"README.md": "# Content Repo"})
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(temp_edcopilot_root.parent))
        monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content))
        monkeypatch.setenv("EDCG_AUTO_COMMIT", "true")
        return SimpleNamespace(live=temp_edcopilot_root, content=content)

    def test_push_deploys_system_blocks(self, mock_config):
        """Test that push_system deploys system blocks from generated to live."""
        # First, write content to the generated file
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )
        
        config = config_module.get_config()
        result = push_system(config, "Test System")
        
        # Verify the result
        assert result.file_path == mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        assert result.commit_hash is not None
        assert result.deployed_tags == 2  # Two tags in the sample
        assert result.backup_path is not None
        
        # Verify the live file was updated
        live_content = result.file_path.read_text(encoding="utf-8")
        assert "@SystemGreeting<~>Test System" in live_content
        assert "@StationGreeting<~>Test System<~>Primary Improbable Discoveries (ii-42)" in live_content
        assert "Welcome to Test System" in live_content
        assert "Docking complete" in live_content
        
        # Verify non-managed lines were preserved
        assert "@RandomShipName<~>TestShip" in live_content
        assert "@ExistingTag <~> Existing System" in live_content
        assert "[<Voice>] Existing content." in live_content

    def test_push_appends_missing_system(self, mock_config):
        """Test that push_system appends system blocks when they don't exist in live."""
        # Write content for a system that doesn't exist in the live file yet
        write_content(
            system_name="New System",
            content_block="@SystemGreeting<~>New System\n[<Voice>] Hello from New System.\n",
        )
        
        config = config_module.get_config()
        result = push_system(config, "New System")
        
        # Verify the system was appended
        assert result.deployed_tags == 1
        live_content = result.file_path.read_text(encoding="utf-8")
        assert "@SystemGreeting<~>New System" in live_content
        assert "Hello from New System." in live_content

    def test_push_does_not_touch_other_systems(self, mock_config):
        """Test that pushing one system leaves every other system's lines byte-identical."""
        # Write content for two systems
        write_content(
            system_name="System A",
            content_block="@SystemGreeting<~>System A\n[<Voice>] Hello A.\n",
        )
        write_content(
            system_name="System B",
            content_block="@SystemGreeting<~>System B\n[<Voice>] Hello B.\n",
        )
        
        config = config_module.get_config()
        
        # Push only system A
        result_a = push_system(config, "System A")
        
        live_content = result_a.file_path.read_text(encoding="utf-8")
        assert "@SystemGreeting<~>System A" in live_content
        assert "Hello A." in live_content
        # System B should not be present yet
        assert "@SystemGreeting<~>System B" not in live_content
        
        # Now push system B
        result_b = push_system(config, "System B")
        
        live_content = result_b.file_path.read_text(encoding="utf-8")
        assert "@SystemGreeting<~>System A" in live_content
        assert "Hello A." in live_content
        assert "@SystemGreeting<~>System B" in live_content
        assert "Hello B." in live_content

    def test_push_preserves_non_managed_lines(self, mock_config):
        """Test that push preserves EDCoPilot header comments, tokens, and attribution comments."""
        # Write content
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )
        
        config = config_module.get_config()
        result = push_system(config, "Test System")
        
        live_content = result.file_path.read_text(encoding="utf-8")
        
        # Verify all non-managed lines are preserved
        assert "# EDCoPilot Speech Extensions" in live_content
        assert "@RandomShipName<~>TestShip" in live_content
        assert "<!-- Prompted-By: CMDR Test -->" in live_content
        assert "<!-- Authored-By: 🤖 TestModel -->" in live_content
        assert "@ExistingTag <~> Existing System" in live_content
        assert "[<Voice>] Existing content." in live_content

    def test_push_matches_by_tag_without_system_field(self, mock_config):
        """Test that pre-v2 generated content (no system= field) still matches by tag name."""
        # Manually create a generated file with pre-v2 content (no system= field)
        generated_file = system_colonization_path(mock_config.content)
        generated_file.parent.mkdir(parents=True, exist_ok=True)
        generated_file.write_text(
            "@LegacyTag<~>Legacy System\n[<Voice>] Legacy content.\n",
            encoding="utf-8",
            newline="\r\n",
        )
        
        config = config_module.get_config()
        result = push_system(config, "Legacy System")
        
        # Verify the tag was matched by name
        assert result.deployed_tags == 1
        live_content = result.file_path.read_text(encoding="utf-8")
        assert "@LegacyTag<~>Legacy System" in live_content
        assert "Legacy content." in live_content

    def test_push_backs_up_live_file(self, mock_config):
        """Test that push backs up the live file before writing."""
        # Write content
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )
        
        config = config_module.get_config()
        result = push_system(config, "Test System")
        
        # Verify backup was created
        assert result.backup_path is not None
        assert result.backup_path.exists()
        assert result.backup_path.parent.name == "backups"
        assert result.backup_path.name.startswith("EDCoPilot.SpeechExtensions.Custom.")
        assert result.backup_path.name.endswith(".txt")
        
        # Verify backup contains the original content
        backup_content = result.backup_path.read_text(encoding="utf-8")
        assert "@ExistingTag <~> Existing System" in backup_content
        assert "[<Voice>] Existing content." in backup_content

    def test_push_commits_runtime_repo(self, mock_config):
        """Test that push commits in the runtime repo, not the content repo."""
        # Write content
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )
        
        # Capture the content repo HEAD before push
        content_head_before = run_git(mock_config.content, "rev-parse", "HEAD").strip()
        
        config = config_module.get_config()
        result = push_system(config, "Test System")
        
        # Verify commit was made in runtime repo
        assert result.commit_hash is not None
        
        # Verify content repo HEAD did not change
        content_head_after = run_git(mock_config.content, "rev-parse", "HEAD").strip()
        assert content_head_after == content_head_before
        
        # Verify runtime repo has the deploy commit
        runtime_commit = run_git(
            mock_config.live, "log", "-1", "--format=%s"
        ).strip()
        assert runtime_commit == "edcg: deploy Test System"

    def test_push_with_co_author_trailer(self, mock_config):
        """Test that push includes the co-author trailer when provided."""
        # Write content
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )
        
        config = config_module.get_config()
        co_author = "🤖 Test Harness (Model One) <noreply@example.com>"
        result = push_system(config, "Test System", commit_co_author=co_author)
        
        # Verify commit was made
        assert result.commit_hash is not None
        
        # Verify co-author trailer is in the commit message
        commit_body = run_git(
            mock_config.live, "log", "-1", "--format=%B"
        ).strip()
        assert f"Co-authored-by: {co_author}" in commit_body

    def test_push_missing_generated_file_raises_value_error(self, mock_config):
        """Test that push raises ValueError when the generated file is missing."""
        config = config_module.get_config()
        
        with pytest.raises(ValueError, match="generated family file not found"):
            push_system(config, "Nonexistent System")

    def test_push_empty_selection_raises_value_error(self, mock_config):
        """Test that push raises ValueError when no content matches the system."""
        # Write content for a different system
        write_content(
            system_name="Other System",
            content_block="@SystemGreeting<~>Other System\n[<Voice>] Hello.\n",
        )
        
        config = config_module.get_config()
        
        with pytest.raises(ValueError, match="holds no authored content"):
            push_system(config, "Nonexistent System")

    def test_push_consumes_blank_lines_inside_managed_region(self, mock_config):
        """Blank lines inside managed block content are consumed; blank lines outside survive.

        The managed-region boundary list is exhaustive: a region ends at the next
        @-tag line, a comment line, or EOF — blank lines are NOT boundaries, so
        a blank line inside the block content is an ordinary content line,
        replaced by the generated rendering (push.py's module contract). Blank
        lines outside every region are preserved verbatim. A blank line at the
        very END of a consumed region (before the terminating boundary) is
        instead preserved as exactly one blank line when the rendering does not
        itself end with a blank line; the dedicated boundary tests pin that.
        """
        # Generated content for the managed system: no blank lines of its own.
        write_content(
            system_name="Blank Test",
            content_block="@ManagedTag<~>Blank Test\nfresh line one\nfresh line two\n",
        )

        # Seed the live file: the managed region holds blank-line-separated
        # paragraphs; the blank lines OUTSIDE the region (after the header, and
        # between the unmanaged block and the next tag) must survive.
        custom_file = mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n"
            "\n"
            "@ManagedTag<~>Blank Test\n"
            "stale para one\n"
            "\n"
            "stale para two\n"
            "@UnmanagedTag<~>Unmanaged System\n"
            "[<Voice>] Unmanaged content.\n"
            "\n"
            "@RandomShipName<~>TestShip\n",
            encoding="utf-8",
            newline="\r\n",
        )

        config = config_module.get_config()
        result = push_system(config, "Blank Test")

        # (a) The deployed region equals the generated rendering: the block's
        # provenance marker, tag line, and content lines replace the region in
        # place, and the region's blank-line-separated paragraphs are gone.
        generated_lines = system_colonization_path(config).read_text(
            encoding="utf-8"
        ).splitlines()
        live_lines = result.file_path.read_text(encoding="utf-8").splitlines()
        assert live_lines == [
            "# EDCoPilot Speech Extensions",
            "",  # blank line outside the region survives
            generated_lines[0],  # the generated block's Prompted-By line
            generated_lines[1],  # the generated block's Authored-By line
            "@ManagedTag<~>Blank Test",
            "fresh line one",
            "fresh line two",
            "@UnmanagedTag<~>Unmanaged System",
            "[<Voice>] Unmanaged content.",
            "",  # blank line outside the region survives
            "@RandomShipName<~>TestShip",
        ]
        assert "stale para one" not in live_lines
        assert "stale para two" not in live_lines

        # (b) Blank lines outside managed regions survive: exactly the two
        # seeded ones remain.
        assert live_lines.count("") == 2

    def test_push_preserves_blank_before_next_attribution_pair(self, mock_config):
        """A trailing blank before the next block's attribution pair survives.

        The generated family file holds ONE block, so its rendering carries no
        trailing separator blank. The live file has the managed block mid-file,
        followed by a blank line and then another block's attribution pair +
        tag. The consumed region's trailing blank must be re-emitted as exactly
        one blank line before that next attribution pair, which stays untouched;
        a second push is byte-identical.
        """
        write_content(
            system_name="Alpha System",
            content_block=(
                "@SystemGreeting<~>Alpha System\n"
                "[<Voice>] Alpha line.\n"
            ),
        )
        config = config_module.get_config()
        generated_lines = system_colonization_path(config).read_text(
            encoding="utf-8"
        ).splitlines()
        # One block, no trailing blank in the rendering.
        assert generated_lines[-1] == "[<Voice>] Alpha line."

        custom_file = mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n"
            "\n"
            "<!-- Prompted-By: Old Author\n"
            "<!-- Authored-By: 🤖 OldModel\n"
            "@SystemGreeting<~>Alpha System\n"
            "stale line one\n"
            "stale line two\n"
            "\n"
            "<!-- Prompted-By: CMDR Other\n"
            "<!-- Authored-By: 🤖 OtherModel\n"
            "@StationGreeting<~>Other System<~>Other Station\n"
            "[<Voice>] Other content.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        first = push_system(config, "Alpha System")
        live_lines = first.file_path.read_text(encoding="utf-8").splitlines()
        generated_prompt, generated_authored = generated_lines[0], generated_lines[1]
        assert live_lines == [
            "# EDCoPilot Speech Extensions",
            "",
            generated_prompt,
            generated_authored,
            "@SystemGreeting<~>Alpha System",
            "[<Voice>] Alpha line.",
            "",
            "<!-- Prompted-By: CMDR Other",
            "<!-- Authored-By: 🤖 OtherModel",
            "@StationGreeting<~>Other System<~>Other Station",
            "[<Voice>] Other content.",
        ]
        # Exactly one blank line between the new content and the next pair.
        content_index = live_lines.index("[<Voice>] Alpha line.")
        assert live_lines[content_index + 1] == ""
        assert live_lines[content_index + 2] == "<!-- Prompted-By: CMDR Other"
        assert live_lines[content_index + 3] == "<!-- Authored-By: 🤖 OtherModel"

        # Re-pushing is byte-idempotent.
        second = push_system(config, "Alpha System")
        assert second.file_path.read_bytes() == first.file_path.read_bytes()

    def test_push_preserves_blank_before_unmanaged_tag(self, mock_config):
        """A trailing blank before a following unmanaged @ tag survives as one."""
        write_content(
            system_name="Tag Boundary System",
            content_block=(
                "@ManagedTag<~>Tag Boundary System\n"
                "fresh line.\n"
            ),
        )
        config = config_module.get_config()
        generated_lines = system_colonization_path(config).read_text(
            encoding="utf-8"
        ).splitlines()
        assert generated_lines[-1] == "fresh line."

        custom_file = mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n"
            "\n"
            "@ManagedTag<~>Tag Boundary System\n"
            "stale line one\n"
            "stale line two\n"
            "\n"
            "@UnmanagedTag<~>Other System\n"
            "[<Voice>] Unmanaged content.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        first = push_system(config, "Tag Boundary System")
        live_lines = first.file_path.read_text(encoding="utf-8").splitlines()
        assert live_lines == [
            "# EDCoPilot Speech Extensions",
            "",
            generated_lines[0],
            generated_lines[1],
            "@ManagedTag<~>Tag Boundary System",
            "fresh line.",
            "",
            "@UnmanagedTag<~>Other System",
            "[<Voice>] Unmanaged content.",
        ]

        second = push_system(config, "Tag Boundary System")
        assert second.file_path.read_bytes() == first.file_path.read_bytes()

    def test_push_preserves_single_blank_at_eof(self, mock_config):
        """A trailing blank before EOF is preserved as exactly one blank line.

        The pushed block is last in the live file and its consumed region ends
        with a blank line at EOF; the generated rendering has no trailing blank,
        so push must re-emit exactly one blank line at EOF. Re-pushing is
        byte-idempotent.
        """
        write_content(
            system_name="EOF System",
            content_block=(
                "@SystemGreeting<~>EOF System\n"
                "[<Voice>] Fresh EOF line.\n"
            ),
        )
        config = config_module.get_config()
        generated_lines = system_colonization_path(config).read_text(
            encoding="utf-8"
        ).splitlines()
        assert generated_lines[-1] == "[<Voice>] Fresh EOF line."

        custom_file = mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n"
            "\n"
            "@SystemGreeting<~>EOF System\n"
            "stale line\n"
            "\n",
            encoding="utf-8",
            newline="\r\n",
        )

        first = push_system(config, "EOF System")
        live_lines = first.file_path.read_text(encoding="utf-8").splitlines()
        assert live_lines == [
            "# EDCoPilot Speech Extensions",
            "",
            generated_lines[0],
            generated_lines[1],
            "@SystemGreeting<~>EOF System",
            "[<Voice>] Fresh EOF line.",
            "",
        ]
        # The final line is one blank, preceded by the content line.
        assert live_lines[-1] == ""
        assert live_lines[-2] == "[<Voice>] Fresh EOF line."

        second = push_system(config, "EOF System")
        assert second.file_path.read_bytes() == first.file_path.read_bytes()

    def test_push_collapses_multiple_trailing_blanks_to_one(self, mock_config):
        """Multiple trailing blanks before a boundary collapse to exactly one."""
        write_content(
            system_name="Collapse System",
            content_block=(
                "@SystemGreeting<~>Collapse System\n"
                "[<Voice>] Collapsed line.\n"
            ),
        )
        config = config_module.get_config()
        generated_lines = system_colonization_path(config).read_text(
            encoding="utf-8"
        ).splitlines()
        assert generated_lines[-1] == "[<Voice>] Collapsed line."

        custom_file = mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n"
            "\n"
            "@SystemGreeting<~>Collapse System\n"
            "stale line\n"
            "\n"
            "\n"
            "\n"
            "<!-- Prompted-By: CMDR Other\n"
            "<!-- Authored-By: 🤖 OtherModel\n"
            "@StationGreeting<~>Other System<~>Other Station\n"
            "[<Voice>] Other content.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        first = push_system(config, "Collapse System")
        live_lines = first.file_path.read_text(encoding="utf-8").splitlines()
        assert live_lines == [
            "# EDCoPilot Speech Extensions",
            "",
            generated_lines[0],
            generated_lines[1],
            "@SystemGreeting<~>Collapse System",
            "[<Voice>] Collapsed line.",
            "",
            "<!-- Prompted-By: CMDR Other",
            "<!-- Authored-By: 🤖 OtherModel",
            "@StationGreeting<~>Other System<~>Other Station",
            "[<Voice>] Other content.",
        ]
        # Only the header blank and the single collapsed boundary blank remain.
        assert live_lines.count("") == 2
        content_index = live_lines.index("[<Voice>] Collapsed line.")
        assert live_lines[content_index + 1] == ""
        assert live_lines[content_index + 2] == "<!-- Prompted-By: CMDR Other"

        second = push_system(config, "Collapse System")
        assert second.file_path.read_bytes() == first.file_path.read_bytes()

    def test_push_does_not_double_blank_when_rendering_ends_blank(self, mock_config):
        """A rendering that already ends with a blank does not gain another."""
        # Craft the family file with a trailing blank line so the block's
        # rendering genuinely ends with a blank line when pushed.
        config = config_module.get_config()
        generated = system_colonization_path(config)
        generated.parent.mkdir(parents=True, exist_ok=True)
        generated.write_text(
            "<!-- Prompted-By: CMDR Test\n"
            "<!-- Authored-By: 🤖 TestModel\n"
            "@BlockA<~>Alpha System\n"
            "line A\n"
            "\n",
            encoding="utf-8",
            newline="\n",
        )

        custom_file = mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n"
            "\n"
            "@BlockA<~>Alpha System\n"
            "stale line A\n"
            "\n"
            "@UnmanagedTag<~>Unrelated\n"
            "[<Voice>] Unmanaged content.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        first = push_system(config, "Alpha System")
        live_lines = first.file_path.read_text(encoding="utf-8").splitlines()
        assert live_lines == [
            "# EDCoPilot Speech Extensions",
            "",
            "<!-- Prompted-By: CMDR Test",
            "<!-- Authored-By: 🤖 TestModel",
            "@BlockA<~>Alpha System",
            "line A",
            "",
            "@UnmanagedTag<~>Unrelated",
            "[<Voice>] Unmanaged content.",
        ]
        # Exactly one blank between the rendering and the unmanaged tag.
        content_index = live_lines.index("line A")
        assert live_lines[content_index + 1] == ""
        assert live_lines[content_index + 2] == "@UnmanagedTag<~>Unrelated"
        assert live_lines.count("") == 2

        second = push_system(config, "Alpha System")
        assert second.file_path.read_bytes() == first.file_path.read_bytes()

    def test_push_is_idempotent(self, mock_config):
        """Pushing the same generated content twice: identical bytes, no new commit.

        The second push rewrites the live file with the same bytes, so nothing
        is staged in the runtime repo and GitRepo.commit no-ops: commit_hash is
        None and HEAD does not move.

        Covers single-block content (one @-tag block for one system), two-block
        content, and three-block content. Multi-block content must be just as
        byte-stable as single-block: every generated block carries its own
        provenance marker (write_content labels each block), and a marker run
        sitting directly above a managed @ line is consumed with that block, so
        re-pushing the same system does not grow the file's comments. Before the
        fix, multi-block content failed here — the second block's marker was
        duplicated on push 2 (16 -> 17 lines, stable from push 2 on) — because
        the managed-region walk's in-region comment branch appended any comment
        line it found inside a region instead of applying the run check its
        out-of-region sibling applies (edcph's writer applies it ungated).
        """
        # Three generated shapes for three distinct systems, authored into the
        # same generated family file: one @-tag block, two @-tag blocks, and
        # three @-tag blocks. write_content emits one provenance marker per
        # block, so the multi-block shapes carry multiple identical markers.
        write_content(
            system_name="Solo System",
            content_block="@SoloTag<~>Solo System\n[<Voice>] Solo line.\n",
        )
        write_content(
            system_name="Pair System",
            content_block=(
                "@PairTagA<~>Pair System\n"
                "[<Foreman>] Pair line one.\n"
                "@PairTagB<~>Pair System<~>Pair Station\n"
                "[<Welder>] Pair line two.\n"
            ),
        )
        write_content(
            system_name="Trio System",
            content_block=(
                "@TrioTagA<~>Trio System\n"
                "[<Foreman>] Trio line one.\n"
                "@TrioTagB<~>Trio System<~>Trio Station\n"
                "[<Welder>] Trio line two.\n"
                "@TrioTagC<~>Trio System<~>Trio Outpost\n"
                "[<Welder>] Trio line three.\n"
            ),
        )

        config = config_module.get_config()
        baseline_commits = run_git(
            mock_config.live, "rev-list", "--count", "HEAD"
        ).strip()

        def commit_count() -> str:
            return run_git(mock_config.live, "rev-list", "--count", "HEAD").strip()

        def assert_push_twice_is_stable(system_name: str) -> None:
            """Push one system twice; the live file's bytes must not change."""
            first = push_system(config, system_name)
            bytes_after_first = first.file_path.read_bytes()
            commits_after_first = commit_count()
            assert commits_after_first != baseline_commits  # the first push committed
            baseline_commits_set = commits_after_first

            second = push_system(config, system_name)
            bytes_after_second = second.file_path.read_bytes()
            commits_after_second = commit_count()

            # The live file's bytes are identical after each push...
            assert bytes_after_second == bytes_after_first
            # ...the attribution-pair count is stable across the two pushes...
            assert bytes_after_second.count(b"<!-- Prompted-By:") == bytes_after_first.count(
                b"<!-- Prompted-By:"
            )
            assert bytes_after_second.count(b"<!-- Authored-By:") == bytes_after_first.count(
                b"<!-- Authored-By:"
            )
            # ...and the second push produced no new commit: nothing was staged,
            # so GitRepo.commit no-ops (commit_hash None) and HEAD does not move.
            assert second.commit_hash is None
            assert commits_after_second == baseline_commits_set

        assert_push_twice_is_stable("Solo System")
        assert_push_twice_is_stable("Pair System")
        assert_push_twice_is_stable("Trio System")

    def test_push_preserves_preexisting_other_system_byte_identical(self, mock_config):
        """Pushing X leaves a pre-existing Y block in the live file byte-identical.

        The letter of Review Focus #5: the LIVE file already holds a complete
        other-system block — its own provenance marker (system=<slug-of-Y>),
        its @ tag line, and its content. After pushing a different system, every
        Y line is byte-identical before vs after. (The sibling
        test_push_does_not_touch_other_systems keeps its original assertions.)
        """
        custom_file = mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        y_marker = (
            "<!-- provenance: generator=edcopilot_customization_generator, "
            "version=2.0.0, system=alpha-system, prompted-by=CMDR Test, "
            "authored-by=🤖 TestModel using edcopilot-system-content@2.0.0, "
            "timestamp=2026-01-01T00:00:00Z -->"
        )
        y_lines = [
            y_marker,
            "@StationGreeting<~>Alpha System",
            "[<Voice>] Alpha line one.",
            "[<Voice>] Alpha line two.",
        ]
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n"
            "\n"
            + "".join(line + "\n" for line in y_lines)
            + "\n"
            "@RandomShipName<~>TestShip\n",
            encoding="utf-8",
            newline="\r\n",
        )
        before = custom_file.read_bytes()

        # Author and push a different system (X): a different tag line, so its
        # managed region cannot overlap Y's.
        write_content(
            system_name="Beta System",
            content_block="@SystemGreeting<~>Beta System\n[<Voice>] Beta line.\n",
        )
        config = config_module.get_config()
        push_system(config, "Beta System")

        after = custom_file.read_bytes()
        before_lines = before.split(b"\r\n")
        after_lines = after.split(b"\r\n")

        # Every Y line is byte-identical before vs after, at the same position
        # (header, blank line, then the four-line Y block).
        assert after_lines[2:6] == before_lines[2:6]
        assert after_lines[2:6] == [line.encode("utf-8") for line in y_lines]
        # The push appended X's block rather than rewriting any earlier byte.
        assert after.startswith(before.rstrip(b"\r\n"))
        # Sanity: the pushed system did deploy.
        assert "@SystemGreeting<~>Beta System" in after.decode("utf-8")

    def test_push_selection_two_line_pair_shape(self, mock_config):
        """Push selection should recognise the two-line pair attribution shape.

        The pair shape has no ``system=`` field, so selection falls through to
        tag-name containment. This test verifies that a generated file using the
        pair shape is correctly selected by system name.
        """
        # Write a generated file with the pair shape directly
        config = config_module.get_config()
        generated = system_colonization_path(config)
        generated.parent.mkdir(parents=True, exist_ok=True)
        generated.write_text(
            "<!-- Prompted-By: CMDR Test\n"
            "<!-- Authored-By: 🤖 TestModel\n"
            "@SystemGreeting<~>Test System\n"
            "[<Voice>] Hello from Test System.\n",
            encoding="utf-8",
            newline="\n",
        )
        
        result = push_system(config, "Test System")

        assert result.deployed_tags == 1
        live_content = result.file_path.read_text(encoding="utf-8")
        assert "@SystemGreeting<~>Test System" in live_content
        assert "Hello from Test System." in live_content
        # The pair is re-emitted above the deployed block, not dropped.
        assert "<!-- Prompted-By: CMDR Test" in live_content
        assert "<!-- Authored-By: 🤖 TestModel" in live_content

        # Re-pushing the pair-shaped block is idempotent: no pair duplication.
        second = push_system(config, "Test System")
        assert second.file_path.read_bytes() == result.file_path.read_bytes()
        live_lines = result.file_path.read_text(encoding="utf-8").splitlines()
        assert live_lines.count("<!-- Prompted-By: CMDR Test") == 1
        assert live_lines.count("<!-- Authored-By: 🤖 TestModel") == 1

    def test_push_selection_mixed_shapes(self, mock_config):
        """Push selection must not leak a legacy marker's system= into a pair block.

        A generated file may hold a legacy closed marker (with ``system=``) for
        one system followed by a pair-shaped block (no ``system=`` field) for
        another. The pair block must fall through to tag-name containment, not
        inherit the stale legacy ``system=`` field: pushing the pair block's
        system selects it, and the legacy block's system is left alone.
        """
        config = config_module.get_config()
        generated = system_colonization_path(config)
        generated.parent.mkdir(parents=True, exist_ok=True)
        generated.write_text(
            "<!-- provenance: system=alpha-system, version=2.0.0 -->\n"
            "@LegacyTag<~>Alpha System\n"
            "[<Voice>] Alpha content line.\n"
            "\n"
            "<!-- Prompted-By: CMDR Test\n"
            "<!-- Authored-By: 🤖 TestModel\n"
            "@PairTag<~>Beta System\n"
            "[<Voice>] Beta content line.\n",
            encoding="utf-8",
            newline="\n",
        )

        result = push_system(config, "Beta System")

        # Only the pair block is selected: via tag-name containment (the pair
        # shape carries no system= field), not via the stale legacy marker.
        assert result.deployed_tags == 1
        live_content = result.file_path.read_text(encoding="utf-8")
        assert "@PairTag<~>Beta System" in live_content
        assert "@LegacyTag<~>Alpha System" not in live_content
        assert "<!-- Prompted-By: CMDR Test" in live_content
        assert "<!-- Authored-By: 🤖 TestModel" in live_content

    def test_push_legacy_marker_reemitted_and_idempotent(self, mock_config):
        """A legacy marker selects by system=<slug> and re-emits once above its tag.

        The tag line deliberately does NOT contain the pushed system name
        (``Other System``), so tag-name containment cannot select the block:
        the only way it can deploy is the legacy marker's exact ``system=<slug>``
        match (``alpha-system`` for ``Alpha System``). The rendering re-emits
        the single-line marker directly above the tag line (push.py's legacy
        branch), exactly once, and a second push is byte-idempotent.
        """
        config = config_module.get_config()
        generated = system_colonization_path(config)
        generated.parent.mkdir(parents=True, exist_ok=True)
        legacy_marker = (
            "<!-- provenance: generator=edcopilot_customization_generator, "
            "version=2.0.0, system=alpha-system, prompted-by=CMDR Test, "
            "authored-by=🤖 TestModel using edcopilot-system-content@2.0.0, "
            "timestamp=2026-01-01T00:00:00Z -->"
        )
        generated.write_text(
            legacy_marker + "\n"
            "@SystemGreeting<~>Other System\n"
            "[<Voice>] Legacy greeting line.\n",
            encoding="utf-8",
            newline="\n",
        )

        result = push_system(config, "Alpha System")

        assert result.deployed_tags == 1
        live_lines = result.file_path.read_text(encoding="utf-8").splitlines()
        assert "@SystemGreeting<~>Other System" in live_lines
        assert "[<Voice>] Legacy greeting line." in live_lines
        # The legacy marker is re-emitted directly above the tag line, once.
        assert live_lines.count(legacy_marker) == 1
        marker_index = live_lines.index(legacy_marker)
        tag_index = live_lines.index("@SystemGreeting<~>Other System")
        assert tag_index == marker_index + 1
        assert live_lines[tag_index + 1] == "[<Voice>] Legacy greeting line."

        # Re-pushing is byte-idempotent and does not duplicate the marker.
        second = push_system(config, "Alpha System")
        assert second.file_path.read_bytes() == result.file_path.read_bytes()
        second_lines = second.file_path.read_text(encoding="utf-8").splitlines()
        assert second_lines.count(legacy_marker) == 1
        assert (
            second_lines.index("@SystemGreeting<~>Other System")
            == second_lines.index(legacy_marker) + 1
        )


class TestPushCLI:
    """Tests for the push CLI command."""

    @pytest.fixture
    def temp_edcopilot_root(self, git_repo):
        """A committed EDCoPilot root with the custom file in place."""
        repo_path = git_repo(
            name="EDCoPilot/User custom files",
            files={"README.md": "# Test EDCoPilot Root"},
        )
        custom_file = repo_path / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text(
            EXISTING_CUSTOM_CONTENT, encoding="utf-8", newline="\r\n"
        )
        run_git(repo_path, "add", "-A")
        run_git(repo_path, "commit", "-m", "Initial content")
        return repo_path

    @pytest.fixture
    def mock_config(self, temp_edcopilot_root, git_repo, monkeypatch):
        """Point the content layer at a temp EDCoPilot root and content repo."""
        content = git_repo(name="content", files={"README.md": "# Content Repo"})
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(temp_edcopilot_root.parent))
        monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content))
        monkeypatch.setenv("EDCG_AUTO_COMMIT", "true")
        return SimpleNamespace(live=temp_edcopilot_root, content=content)

    def test_push_cli_success(self, mock_config):
        """Test that the push CLI command succeeds with valid input."""
        # Write content first
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )
        
        code = cli.main(["push", "--system", "Test System"])
        
        assert code == 0
        
        # Verify the live file was updated
        live_content = (mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt").read_text(
            encoding="utf-8"
        )
        assert "@SystemGreeting<~>Test System" in live_content

    def test_push_cli_missing_system_arg(self, mock_config):
        """Test that push CLI requires --system argument."""
        with pytest.raises(SystemExit) as excinfo:
            cli.main(["push"])
        
        # argparse exits with 2 for missing required argument
        assert excinfo.value.code == 2

    def test_push_cli_missing_generated_file(self, mock_config):
        """Test that push CLI exits with 1 when generated file is missing."""
        code = cli.main(["push", "--system", "Nonexistent System"])
        
        # Should exit with 1 (check failure)
        assert code == 1