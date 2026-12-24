"""Tests for the write_content function in the content layer.

Ported from the old `tests/test_tool_write_content.py`: the calls are sync and
the config is supplied through the environment (the content layer resolves
roots lazily per call). No gate/pause case existed in the old suite.

v2 retarget: write_content now writes to the generated family file
(System-Colonization.txt) and commits in the content repo, not the runtime repo.
"""

import io
import json
import re
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from edcg import cli
from edcg.common import config as config_module
from edcg.common.layout import system_colonization_path
from edcg.content.custom_file import VERSION, write_content
from edcg.content.rewrite import get_system_content, rewrite_tag
from support import run_git


PROVENANCE_LINE_RE = re.compile(r"^<!--\s*provenance:.*-->$", re.MULTILINE)
PROMPTED_BY_PREFIX = "<!-- Prompted-By:"
AUTHORED_BY_PREFIX = "<!-- Authored-By:"


def _set_commander_name(monkeypatch, name):
    """Give the resolved config a commander name.

    The marker reads ``config.commander_name``; Task 5 supplies it from the
    content repo's ``[commander] name`` key, so this injects it at the same
    boundary the marker reads.
    """
    real_get_config = config_module.get_config

    def with_commander(env=None):
        config = real_get_config(env)
        config.commander_name = name
        return config

    monkeypatch.setattr(config_module, "get_config", with_commander)


def _last_marker_pair(content: str) -> tuple[str, str]:
    """The last two-line attribution pair (Prompted-By, Authored-By) rendered."""
    lines = content.splitlines()
    for index in range(len(lines) - 1, 0, -1):
        if lines[index].startswith(AUTHORED_BY_PREFIX):
            return lines[index - 1], lines[index]
    raise AssertionError("no two-line attribution pair found")


# ============================================================
# Test fixtures
# ============================================================

EXISTING_CUSTOM_CONTENT = (
    "# EDCoPilot Speech Extensions\n\n"
    "<!-- provenance: edcopilot_customization_generator 1.0.0-alpha.3 — TestModel — 2024-01-01T00:00:00 -->\n\n"
    "@ExistingTag <~> Existing System\n"
    "[<Voice>] Existing content.\n"
)

# The superseded provenance byte-pin: markers written before 1.0.0-alpha.3 carry
# 0.1.0 and must keep parsing, because PROVENANCE_RE matches the comment's
# format, not its version.
LEGACY_PROVENANCE = (
    "<!-- provenance: edcopilot_customization_generator 0.1.0 "
    "— LegacyModel — 2024-01-01T00:00:00 -->"
)

SAMPLE_CONTENT_BLOCK = """@SystemGreeting<~>Test System
[<Foreman>] Welcome to Test System, <Commander>!
[<Foreman>](allbusiness) Welcome to Test System, <Commander>!

@StationGreeting<~>Test System<~>Primary Improbable Discoveries (ii-42)
[<Welder>] Docking complete at Primary Improbable Discoveries.
[<Welder>](allbusiness) Docking complete at Primary Improbable Discoveries.

@StationFact<~>Test System<~>Primary Improbable Discoveries (ii-42)
img_url=https://example.com/logo.png
Primary Improbable Discoveries
This station was built by Raven Colonial.
"""

SAMPLE_CONTENT_BLOCK_NO_PROVENANCE = SAMPLE_CONTENT_BLOCK  # Same but without provenance marker


class TestWriteContentTool:
    """Tests for write_content content layer function."""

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
    def temp_edcopilot_root_no_git(self, tmp_path):
        """A plain EDCoPilot root (no git) with the custom file in place."""
        repo_path = tmp_path / "edcopilot_root" / "User custom files"
        repo_path.mkdir(parents=True)
        (repo_path / "EDCoPilot.SpeechExtensions.Custom.txt").write_text(
            EXISTING_CUSTOM_CONTENT, encoding="utf-8", newline="\r\n"
        )
        return repo_path

    @pytest.fixture
    def mock_config(self, temp_edcopilot_root, git_repo, monkeypatch):
        """Point the content layer at a temp EDCoPilot root and content repo.

        v2: the authored content lands in the content repo's generated family
        file, so both roots are supplied: ``live`` is EDCoPilot's root (the
        deployed file, untouched by write_content) and ``content`` is the git
        repository the content commit lands in.
        """
        content = git_repo(name="content", files={"README.md": "# Content Repo"})
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(temp_edcopilot_root.parent))
        monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content))
        monkeypatch.setenv("EDCG_AUTO_COMMIT", "true")
        return SimpleNamespace(live=temp_edcopilot_root, content=content)

    @pytest.fixture
    def mock_config_no_git(self, temp_edcopilot_root_no_git, tmp_path, monkeypatch):
        """As mock_config, with a content root that is not a git repository."""
        content = tmp_path / "content_plain"
        content.mkdir()
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(temp_edcopilot_root_no_git.parent))
        monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content))
        monkeypatch.setenv("EDCG_AUTO_COMMIT", "true")
        return SimpleNamespace(live=temp_edcopilot_root_no_git, content=content)

    def test_write_content_appends_to_file(self, mock_config):
        """Test that write_content appends content to the generated family file."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        # Should return the generated family file that was written
        assert result.file_path.name == "System-Colonization.txt"
        assert result.file_path == system_colonization_path(mock_config.content)

        # The generated family file should exist and contain the new content
        generated_file = result.file_path
        content = generated_file.read_text(encoding="utf-8")

        # New content should be present
        assert "@SystemGreeting<~>Test System" in content
        assert "@StationGreeting<~>Test System<~>Primary Improbable Discoveries (ii-42)" in content
        assert "@StationFact<~>Test System<~>Primary Improbable Discoveries (ii-42)" in content
        assert "Welcome to Test System" in content
        assert "Docking complete" in content
        assert "This station was built by Raven Colonial" in content
        # write_content must not pre-seed the database marker; markdb_add owns it.
        assert "UPDATEDB" not in content

        # The LIVE custom file is deployment state: write_content must not have
        # created or modified it (v2 retarget).
        live_file = mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        assert live_file.read_text(encoding="utf-8") == EXISTING_CUSTOM_CONTENT

    def test_write_content_targets_generated_family_file(self, mock_config):
        """v2: the target is the generated family file, not the live custom file."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        generated = system_colonization_path(mock_config.content)
        assert result.file_path == generated
        assert generated.is_file()

        content = generated.read_text(encoding="utf-8")
        prompted_by, authored_by = _last_marker_pair(content)
        # The marker is the two-line unclosed pair; no system= field at all.
        assert prompted_by == f"{PROMPTED_BY_PREFIX} unknown"
        assert authored_by == (
            f"{AUTHORED_BY_PREFIX} 🤖 OpenCode (unknown#unknown) "
            f"using edcopilot-system-content@{VERSION}"
        )
        assert "system=" not in content
        assert PROVENANCE_LINE_RE.search(content) is None

        # The live custom file was NOT created or modified by this write.
        live_file = mock_config.live / "EDCoPilot.SpeechExtensions.Custom.txt"
        assert live_file.read_text(encoding="utf-8") == EXISTING_CUSTOM_CONTENT

    def test_write_content_commits_content_repo_not_runtime(self, mock_config):
        """v2: the content commit lands in the content repo; the runtime repo is untouched."""
        runtime_head = run_git(mock_config.live, "rev-parse", "HEAD").strip()

        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        assert result.commit_hash is not None
        # The content repo's latest commit is the content commit.
        subject = run_git(
            mock_config.content, "log", "-1", "--format=%s"
        ).strip()
        assert subject == "edcg: content Test System"
        # The runtime repository gained no commit.
        after = run_git(mock_config.live, "rev-parse", "HEAD").strip()
        assert after == runtime_head

    def test_write_content_labels_each_tag_block(self, mock_config):
        """Every tag block carries its own provenance marker."""
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = system_colonization_path(mock_config.content)
        content = custom_file.read_text(encoding="utf-8")

        prompted_markers = re.findall(
            r"^<!-- Prompted-By:.*$", content, re.MULTILINE
        )
        authored_markers = re.findall(
            r"^<!-- Authored-By:.*$", content, re.MULTILINE
        )
        # v2: the generated family file starts empty, so there is no legacy
        # marker; one two-line pair per tag block in the sample.
        tag_count = sum(
            1 for line in SAMPLE_CONTENT_BLOCK.splitlines() if line.strip().startswith("@")
        )
        assert len(prompted_markers) == tag_count
        assert len(authored_markers) == tag_count

        # Every appended Authored-By uses the uniform convention.
        for authored in authored_markers:
            assert authored.startswith(
                f"<!-- Authored-By: 🤖 OpenCode ("
            )
            assert authored.endswith(
                f") using edcopilot-system-content@{VERSION}"
            )

        # Each authored tag is immediately preceded by its own pair, in order.
        lines = [line for line in content.splitlines() if line.strip()]
        for index, line in enumerate(lines):
            if line.strip().startswith("@"):
                assert lines[index - 1].startswith(AUTHORED_BY_PREFIX)
                assert lines[index - 2].startswith(PROMPTED_BY_PREFIX)

        # Consecutive blocks are separated by exactly one blank line.
        normalized = content.replace("\r\n", "\n")
        assert "\n\n\n" not in normalized

    def test_write_content_prepends_provenance_comment(self, mock_config):
        """Test that write_content prepends a provenance comment to the content block."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = system_colonization_path(mock_config.content)
        content = custom_file.read_text(encoding="utf-8")

        # Should have a two-line attribution pair for the new content
        # Format:
        #   <!-- Prompted-By: {commander}
        #   <!-- Authored-By: 🤖 OpenCode ({model}#{thinking_level}) using
        #                      edcopilot-system-content@{version}
        prompted_pattern = r"^<!-- Prompted-By: .*$"
        authored_pattern = (
            rf"^<!-- Authored-By: 🤖 OpenCode \([^)]*#[^)]*\) "
            rf"using edcopilot-system-content@{re.escape(VERSION)}$"
        )
        prompted_matches = re.findall(prompted_pattern, content, re.MULTILINE)
        authored_matches = re.findall(authored_pattern, content, re.MULTILINE)

        # One pair per tag block in the sample (the generated family file
        # starts empty: there is no legacy marker to carry).
        tag_count = sum(
            1 for line in SAMPLE_CONTENT_BLOCK.splitlines() if line.strip().startswith("@")
        )
        assert len(prompted_matches) == tag_count
        assert len(authored_matches) == tag_count

        # The last pair is for our new content and names the release version.
        assert f"edcopilot-system-content@{VERSION}" in authored_matches[-1]
        assert "system=" not in content

    def test_write_content_uses_crlf_line_endings(self, mock_config):
        """Test that write_content uses CRLF line endings."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = system_colonization_path(mock_config.content)
        raw_bytes = custom_file.read_bytes()

        # Should use CRLF line endings
        assert b"\r\n" in raw_bytes
        # Should not have bare LF (except possibly at end)
        # Actually, the file should use CRLF consistently
        lines = raw_bytes.split(b"\r\n")
        # At least some lines should end with CRLF
        assert len(lines) > 1

    def test_write_content_normalises_crlf_in_a_direct_block(
        self, mock_config_no_git
    ):
        """A direct caller's CRLF block must not double its endings (finding E)."""
        crlf_block = SAMPLE_CONTENT_BLOCK.replace("\n", "\r\n")

        write_content(system_name="Test System", content_block=crlf_block)

        raw_bytes = (
            system_colonization_path(mock_config_no_git.content)
        ).read_bytes()
        assert b"\r\n" in raw_bytes
        assert b"\r\r\n" not in raw_bytes
        assert b"Welcome to Test System" in raw_bytes

    def test_write_content_normalises_crlf_through_the_cli_payload(
        self, mock_config_no_git
    ):
        """A CRLF payload through _payload() writes no doubled endings (finding E)."""
        crlf_block = SAMPLE_CONTENT_BLOCK.replace("\n", "\r\n")
        payload = json.dumps(
            {"system_name": "Test System", "content_block": crlf_block}
        )

        with patch("sys.stdin", io.StringIO(payload)):
            code = cli.main(["write-content", "--allow-no-definition"])

        assert code == 0
        raw_bytes = (
            system_colonization_path(mock_config_no_git.content)
        ).read_bytes()
        assert b"\r\n" in raw_bytes
        assert b"\r\r\n" not in raw_bytes
        assert b"Welcome to Test System" in raw_bytes

    def test_write_content_creates_git_commit(self, mock_config):
        """Test that write_content creates a git commit when EDCoPilot root is a repo."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        # Should return commit hash
        assert result.commit_hash is not None
        assert len(result.commit_hash) == 8  # Short hash

        # Check commit message format
        log = subprocess.run(
            ["git", "log", "-1", "--format=%s"],
            cwd=mock_config.content,
            capture_output=True,
            encoding="utf-8",
            check=True,
        )
        commit_msg = log.stdout.strip()
        assert commit_msg == "edcg: content Test System"
        assert "tags" not in commit_msg.lower()

    def test_write_content_commits_staged_edits_with_empty_block(self, mock_config):
        """An empty block is the rewrite-only path: commit what is staged."""
        custom_file = system_colonization_path(mock_config.content)
        # Seed the generated family file with content that carries one provenance
        # marker, then stage an edit on top of it.
        custom_file.parent.mkdir(parents=True, exist_ok=True)
        custom_file.write_text(
            EXISTING_CUSTOM_CONTENT + "\n[<Voice>] A staged line.\n",
            encoding="utf-8",
            newline="\r\n",
        )
        staged = custom_file.read_text(encoding="utf-8")

        result = write_content(
            system_name="Existing System",
            content_block="",
        )

        assert result.commit_hash is not None
        # Nothing is appended on the empty-block path: only the staged edit moves.
        assert custom_file.read_text(encoding="utf-8") == staged
        assert staged.count("<!-- provenance:") == 1
        subject = subprocess.run(
            ["git", "log", "-1", "--format=%s"],
            cwd=mock_config.content,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout.strip()
        assert subject == "edcg: content Existing System"
        changed = subprocess.run(
            ["git", "show", "--format=", "--name-only", "HEAD"],
            cwd=mock_config.content,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout
        assert "generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt" in changed
        assert "A staged line." in custom_file.read_text(encoding="utf-8")

    def test_write_content_empty_block_with_no_changes_makes_no_commit(self, mock_config):
        before = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=mock_config.content,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout.strip()

        result = write_content(
            system_name="Test System",
            content_block="",
        )

        assert result.commit_hash is None
        after = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=mock_config.content,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout.strip()
        assert after == before

    def test_write_content_treats_none_block_as_empty(self, mock_config):
        """A null content_block from a client means 'commit staged edits'."""
        custom_file = system_colonization_path(mock_config.content)
        custom_file.parent.mkdir(parents=True, exist_ok=True)
        custom_file.write_text(
            EXISTING_CUSTOM_CONTENT + "\n[<Voice>] A staged line.\n",
            encoding="utf-8",
            newline="\r\n",
        )
        staged = custom_file.read_text(encoding="utf-8")

        result = write_content(
            system_name="Existing System",
            content_block=None,
        )

        assert result.commit_hash is not None
        assert custom_file.read_text(encoding="utf-8") == staged

    def test_write_content_appends_co_author_trailer(self, mock_config):
        """A supplied co-author is written into the generated commit body."""
        co_author = "🤖 Test Harness (Model One, Model Two) <noreply@example.com>"
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
            commit_co_author=co_author,
        )

        assert result.commit_hash is not None

        log = subprocess.run(
            ["git", "log", "-1", "--format=%B"],
            cwd=mock_config.content,
            capture_output=True,
            encoding="utf-8",
            check=True,
        )
        assert f"Co-authored-by: {co_author}" in log.stdout

    def test_write_content_no_commit_when_not_git_repo(self, mock_config_no_git):
        """Test that write_content returns None commit_hash when not a git repo."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        # No commit is made, but the file is still written
        assert result.commit_hash is None

        # But file should still be written
        custom_file = system_colonization_path(mock_config_no_git.content)
        content = custom_file.read_text(encoding="utf-8")
        assert "@SystemGreeting<~>Test System" in content

    def test_write_content_subject_carries_no_tag_count(self, mock_config):
        """The content commit subject names the system and nothing else."""
        # Content has 3 tags: SystemGreeting, StationGreeting, StationFact
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        log = subprocess.run(
            ["git", "log", "-1", "--format=%s"],
            cwd=mock_config.content,
            capture_output=True,
            encoding="utf-8",
            check=True,
        )
        commit_msg = log.stdout.strip()
        assert commit_msg == "edcg: content Test System"
        assert "tag" not in commit_msg.lower()

    def test_write_content_returns_file_path(self, mock_config):
        """Test that WriteResult includes the file path."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        assert result.file_path == system_colonization_path(mock_config.content)

    def test_write_content_handles_empty_file(self, mock_config):
        """Test write_content works when the target file is empty."""
        # Clear the file
        custom_file = system_colonization_path(mock_config.content)
        custom_file.parent.mkdir(parents=True, exist_ok=True)
        custom_file.write_text("", encoding="utf-8", newline="\r\n")
        generated_rel = "generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt"
        subprocess.run(["git", "add", generated_rel], cwd=mock_config.content, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "Clear file"], cwd=mock_config.content, check=True, capture_output=True)

        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        assert result.commit_hash is not None
        content = custom_file.read_text(encoding="utf-8")
        assert "@SystemGreeting<~>Test System" in content
        # Should have the two-line attribution pair
        assert "<!-- Prompted-By:" in content
        assert "<!-- Authored-By:" in content

    def test_write_content_does_not_overwrite(self, mock_config):
        """Test that write_content appends, not overwrites."""
        # Write first block
        write_content(
            system_name="System A",
            content_block="@SystemGreeting<~>System A\n[<Voice>] Hello A.\n",
        )
        # Write second block
        write_content(
            system_name="System B",
            content_block="@SystemGreeting<~>System B\n[<Voice>] Hello B.\n",
        )

        custom_file = system_colonization_path(mock_config.content)
        content = custom_file.read_text(encoding="utf-8")

        # Both should be present
        assert "Hello A." in content
        assert "Hello B." in content
        assert "@SystemGreeting<~>System A" in content
        assert "@SystemGreeting<~>System B" in content

    def test_write_content_marker_drops_the_legacy_structured_fields(
        self, mock_config
    ):
        """The two-line pair renders no generator/version/system/timestamp fields."""
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = system_colonization_path(mock_config.content)
        content = custom_file.read_text(encoding="utf-8")

        assert "generator=" not in content
        assert "timestamp=" not in content
        assert "system=" not in content
        assert "prompted-by=" not in content

    def test_write_content_provenance_includes_model(self, mock_config):
        """The Authored-By line carries the model and thinking level."""
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
            model="TestModel-1.0",
            thinking_level="medium",
        )

        custom_file = system_colonization_path(mock_config.content)
        content = custom_file.read_text(encoding="utf-8")
        _prompted, authored = _last_marker_pair(content)

        assert "TestModel-1.0" in authored
        assert "#medium" in authored

    def test_provenance_marker_names_the_authors(self, mock_config, monkeypatch):
        """The two-line pair names who prompted and who authored, in the pinned shape."""
        _set_commander_name(monkeypatch, "CMDR Skyrunner42")

        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
            model="test-model",
            thinking_level="medium",
        )

        custom_file = system_colonization_path(mock_config.content)
        content = custom_file.read_text(encoding="utf-8")
        prompted_by, authored_by = _last_marker_pair(content)

        assert prompted_by == "<!-- Prompted-By: CMDR Skyrunner42"
        assert authored_by == (
            f"<!-- Authored-By: 🤖 OpenCode (test-model#medium) "
            f"using edcopilot-system-content@{VERSION}"
        )

    def test_provenance_marker_reads_unknown_without_model_or_commander(
        self, mock_config
    ):
        """Absent commander, model and thinking level report honestly, not invented."""
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = system_colonization_path(mock_config.content)
        content = custom_file.read_text(encoding="utf-8")
        prompted_by, authored_by = _last_marker_pair(content)

        assert prompted_by == "<!-- Prompted-By: unknown"
        assert authored_by == (
            f"<!-- Authored-By: 🤖 OpenCode (unknown#unknown) "
            f"using edcopilot-system-content@{VERSION}"
        )

    def test_provenance_marker_preserves_commas_and_flattens_newlines(
        self, mock_config, monkeypatch
    ):
        """A newline in either field is flattened to a space; commas are kept.

        The two-line unclosed pair is not a kv body, so commas are safe even
        though the marker is still one line: each CR and LF becomes a single
        space, mirroring the edcph convention, and a whitespace-only value
        reads as ``unknown``.
        """
        _set_commander_name(monkeypatch, "CMDR\r\n, Smith")

        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
            model="model,\r\nname",
        )

        custom_file = system_colonization_path(mock_config.content)
        content = custom_file.read_text(encoding="utf-8")
        prompted_by, authored_by = _last_marker_pair(content)

        assert prompted_by == "<!-- Prompted-By: CMDR  , Smith"
        assert authored_by == (
            f"<!-- Authored-By: 🤖 OpenCode (model,  name#unknown) "
            f"using edcopilot-system-content@{VERSION}"
        )

    def test_provenance_marker_reads_whitespace_only_commander_as_unknown(
        self, mock_config, monkeypatch
    ):
        """A commander name that is only whitespace reads as an absence."""
        _set_commander_name(monkeypatch, "   \r\n  ")

        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = system_colonization_path(mock_config.content)
        content = custom_file.read_text(encoding="utf-8")
        prompted_by, authored_by = _last_marker_pair(content)

        assert prompted_by == "<!-- Prompted-By: unknown"
        assert authored_by == (
            f"<!-- Authored-By: 🤖 OpenCode (unknown#unknown) "
            f"using edcopilot-system-content@{VERSION}"
        )

    def test_commit_stages_only_the_custom_file(self, mock_config):
        """An unrelated untracked file in the content repo is never swept in."""
        unrelated = mock_config.content / "unrelated.txt"
        unrelated.write_text("keep me\n", encoding="utf-8")

        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        assert result.commit_hash is not None
        committed = subprocess.run(
            ["git", "show", "--name-only", "--format=", "HEAD"],
            cwd=mock_config.content,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout.split()
        assert committed == [
            "generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt"
        ]
        status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=mock_config.content,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout
        assert "?? unrelated.txt" in status

    def test_a_legacy_provenance_block_still_parses(self, mock_config, monkeypatch):
        """A 0.1.0 marker predates the alignment; the reader matches format."""
        custom_file = system_colonization_path(mock_config.content)
        custom_file.parent.mkdir(parents=True, exist_ok=True)
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n\n"
            f"{LEGACY_PROVENANCE}\n\n"
            "@SystemGreeting<~>Existing System\n"
            "[<Voice>] Legacy line.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        content = get_system_content("Existing System")

        assert [tag["tag"] for tag in content["tags"]] == [
            "@SystemGreeting<~>Existing System"
        ]
        assert content["tags"][0]["lines"] == ["[<Voice>] Legacy line."]

    def test_old_provenance_marker_still_parses(self, mock_config):
        """A v1 marker (no system= field) in a generated family file parses."""
        from edcg.rules.validation import (
            RULE_DATA_DIR,
            load_base_config,
            load_kinds,
            parse_content,
        )
        from edcg.common.layout import PROVENANCE_RE

        custom_file = system_colonization_path(mock_config.content)
        custom_file.parent.mkdir(parents=True, exist_ok=True)
        custom_file.write_text(
            f"{LEGACY_PROVENANCE}\n"
            "@SystemGreeting<~>Existing System\n"
            "[<Voice>] Legacy line.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        base = load_base_config(RULE_DATA_DIR)
        parsed = parse_content(custom_file, PROVENANCE_RE, load_kinds(base))

        authored = parsed.authored_tags()
        assert len(authored) == 1
        assert authored[0].system == "Existing System"

    def test_a_legacy_block_rewrites_and_the_new_marker_is_the_release_version(
        self, mock_config, monkeypatch
    ):
        """The mixed file every upgraded repository starts with."""
        custom_file = system_colonization_path(mock_config.content)
        custom_file.parent.mkdir(parents=True, exist_ok=True)
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n\n"
            f"{LEGACY_PROVENANCE}\n\n"
            "@SystemGreeting<~>Test System\n"
            "[<Voice>] Hello there.\n",
            encoding="utf-8",
            newline="\r\n",
        )
        run_git(mock_config.content, "add", "-A")
        run_git(mock_config.content, "commit", "-m", "legacy content")

        rewritten = rewrite_tag(
            system_name="Test System",
            tag="@SystemGreeting<~>Test System",
            replace={"[<Voice>] Hello there.": "[<Voice>] Hi there."},
        )
        write_content(
            system_name="Test System",
            content_block="@SystemBroadcast<~>Test System\n[<Voice>] Welcome.\n",
        )

        assert rewritten["replaced"] == 1
        content = custom_file.read_text(encoding="utf-8")
        assert "[<Voice>] Hi there." in content
        markers = re.findall(r"<!-- provenance:[^>]*-->", content)
        # The legacy marker is carried forward; the appended block uses the pair.
        assert len(markers) == 1
        assert "0.1.0" in markers[0]
        prompted_by, authored_by = _last_marker_pair(content)
        assert prompted_by == "<!-- Prompted-By: unknown"
        assert authored_by.endswith(
            f") using edcopilot-system-content@{VERSION}"
        )
