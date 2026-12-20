"""Tests for the write_content function in the content layer.

Ported from the old `tests/test_tool_write_content.py`: the calls are sync and
the config is supplied through the environment (the content layer resolves
roots lazily per call). No gate/pause case existed in the old suite.
"""

import io
import json
import re
import subprocess
from unittest.mock import patch

import pytest

from edcg import cli
from edcg.common import config as config_module
from edcg.content.custom_file import VERSION, write_content
from edcg.content.rewrite import get_system_content, rewrite_tag
from support import run_git


PROVENANCE_LINE_RE = re.compile(r"^<!--\s*provenance:.*-->$", re.MULTILINE)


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


def _last_provenance_line(content: str) -> str:
    return PROVENANCE_LINE_RE.findall(content)[-1]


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
    def mock_config(self, temp_edcopilot_root, monkeypatch):
        """Point the content layer at the temp EDCoPilot root (env-based config)."""
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(temp_edcopilot_root.parent))
        monkeypatch.setenv("EDCG_AUTO_COMMIT", "true")
        # Return just the path, since Config no longer has edcopilot_root field
        return temp_edcopilot_root

    @pytest.fixture
    def mock_config_no_git(self, temp_edcopilot_root_no_git, monkeypatch):
        """As mock_config, for a root that is not a git repository."""
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(temp_edcopilot_root_no_git.parent))
        monkeypatch.setenv("EDCG_AUTO_COMMIT", "true")
        # Return just the path, since Config no longer has edcopilot_root field
        return temp_edcopilot_root_no_git

    def test_write_content_appends_to_file(self, mock_config):
        """Test that write_content appends content to the custom file."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        # Should return the file that was written
        assert result.file_path.name == "EDCoPilot.SpeechExtensions.Custom.txt"

        # File should exist and contain both old and new content
        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")

        # Original content should still be there
        assert "@ExistingTag <~> Existing System" in content
        assert "[<Voice>] Existing content." in content

        # New content should be appended
        assert "@SystemGreeting<~>Test System" in content
        assert "@StationGreeting<~>Test System<~>Primary Improbable Discoveries (ii-42)" in content
        assert "@StationFact<~>Test System<~>Primary Improbable Discoveries (ii-42)" in content
        assert "Welcome to Test System" in content
        assert "Docking complete" in content
        assert "This station was built by Raven Colonial" in content
        # write_content must not pre-seed the database marker; markdb_add owns it.
        assert "UPDATEDB" not in content

    def test_write_content_labels_each_tag_block(self, mock_config):
        """Every tag block carries its own provenance marker."""
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")

        markers = re.findall(
            r"^<!--\s*provenance:.*-->\s*$",
            content, re.MULTILINE,
        )
        # One existing (legacy) marker plus one per block in the sample.
        tag_count = sum(
            1 for line in SAMPLE_CONTENT_BLOCK.splitlines() if line.strip().startswith("@")
        )
        assert len(markers) == 1 + tag_count

        # Every appended marker uses the structured body; the first is legacy.
        for marker in markers[1:]:
            assert marker.startswith(
                "<!-- provenance: generator=edcopilot_customization_generator, "
            )

        # Each authored tag is immediately preceded by its own marker.
        lines = [line for line in content.splitlines() if line.strip()]
        for index, line in enumerate(lines):
            if line.strip().startswith("@"):
                assert "provenance:" in lines[index - 1]

    def test_write_content_prepends_provenance_comment(self, mock_config):
        """Test that write_content prepends a provenance comment to the content block."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")

        # Should have a provenance comment for the new content
        # Format: <!-- provenance: generator=..., version=..., prompted-by=...,
        #          authored-by=🤖 {model} using edcopilot-system-content@{version},
        #          timestamp={iso8601Z} -->
        provenance_pattern = (
            r"<!--\s*provenance:\s*generator=edcopilot_customization_generator,\s*"
            r"version=[^,]+,\s*prompted-by=[^,]+,\s*authored-by=[^,]+,\s*"
            r"timestamp=\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[^,]*-->"
        )
        provenance_matches = re.findall(provenance_pattern, content)

        # Should have at least 2 provenance comments (original + new)
        assert len(provenance_matches) >= 2

        # The last one should be for our new content
        last_provenance = provenance_matches[-1]
        assert "edcopilot_customization_generator" in last_provenance
        assert f"version={VERSION}" in last_provenance  # the packaged generator's version

    def test_write_content_uses_crlf_line_endings(self, mock_config):
        """Test that write_content uses CRLF line endings."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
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
            mock_config_no_git / "EDCoPilot.SpeechExtensions.Custom.txt"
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
            mock_config_no_git / "EDCoPilot.SpeechExtensions.Custom.txt"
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
            cwd=mock_config,
            capture_output=True,
            encoding="utf-8",
            check=True,
        )
        commit_msg = log.stdout.strip()
        assert commit_msg == "edcg: content Test System"
        assert "tags" not in commit_msg.lower()

    def test_write_content_commits_staged_edits_with_empty_block(self, mock_config):
        """An empty block is the rewrite-only path: commit what is staged."""
        custom_file = (
            mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        )
        custom_file.write_text(
            custom_file.read_text(encoding="utf-8")
            + "\n[<Voice>] A staged line.\n",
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
            cwd=mock_config,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout.strip()
        assert subject == "edcg: content Existing System"
        changed = subprocess.run(
            ["git", "show", "--format=", "--name-only", "HEAD"],
            cwd=mock_config,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout
        assert "EDCoPilot.SpeechExtensions.Custom.txt" in changed
        assert "A staged line." in custom_file.read_text(encoding="utf-8")

    def test_write_content_empty_block_with_no_changes_makes_no_commit(self, mock_config):
        before = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=mock_config,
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
            cwd=mock_config,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout.strip()
        assert after == before

    def test_write_content_treats_none_block_as_empty(self, mock_config):
        """A null content_block from a client means 'commit staged edits'."""
        custom_file = (
            mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        )
        custom_file.write_text(
            custom_file.read_text(encoding="utf-8") + "\n[<Voice>] A staged line.\n",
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
            cwd=mock_config,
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
        custom_file = mock_config_no_git / "EDCoPilot.SpeechExtensions.Custom.txt"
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
            cwd=mock_config,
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

        assert result.file_path == mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"

    def test_write_content_handles_empty_file(self, mock_config):
        """Test write_content works when the target file is empty."""
        # Clear the file
        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text("", encoding="utf-8", newline="\r\n")
        subprocess.run(["git", "add", "EDCoPilot.SpeechExtensions.Custom.txt"], cwd=mock_config, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "Clear file"], cwd=mock_config, check=True, capture_output=True)

        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        assert result.commit_hash is not None
        content = custom_file.read_text(encoding="utf-8")
        assert "@SystemGreeting<~>Test System" in content
        # Should have provenance comment
        assert "provenance:" in content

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

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")

        # Both should be present
        assert "Hello A." in content
        assert "Hello B." in content
        assert "@SystemGreeting<~>System A" in content
        assert "@SystemGreeting<~>System B" in content

    def test_write_content_provenance_includes_timestamp(self, mock_config):
        """Test that provenance comment includes ISO timestamp."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")

        # Find the last provenance comment
        import re
        provenance_matches = re.findall(r"<!--\s*provenance:([^>]+)-->", content)
        assert len(provenance_matches) >= 2
        last_provenance = provenance_matches[-1].strip()

        # Should have timestamp in ISO format (YYYY-MM-DDTHH:MM:SS)
        import re
        timestamp_match = re.search(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", last_provenance)
        assert timestamp_match is not None, f"No ISO timestamp found in: {last_provenance}"

    def test_write_content_provenance_includes_model(self, mock_config):
        """Test that provenance comment includes model name."""
        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
            model="TestModel-1.0",  # Pass model parameter
        )

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")

        import re
        provenance_matches = re.findall(r"<!--\s*provenance:([^>]+)-->", content)
        last_provenance = provenance_matches[-1].strip()

        # Should include the model name
        assert "TestModel-1.0" in last_provenance

    def test_provenance_marker_names_the_authors(self, mock_config, monkeypatch):
        """The marker names who prompted and who authored, in the pinned shape."""
        _set_commander_name(monkeypatch, "CMDR Skyrunner42")

        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
            model="test-model",
        )

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")
        marker = _last_provenance_line(content)
        timestamp = re.search(r"timestamp=(\S+)", marker).group(1)

        assert marker == (
            "<!-- provenance: generator=edcopilot_customization_generator, "
            f"version={VERSION}, prompted-by=CMDR Skyrunner42, "
            f"authored-by=🤖 test-model using edcopilot-system-content@{VERSION}, "
            f"timestamp={timestamp} -->"
        )

    def test_provenance_marker_reads_unknown_without_model_or_commander(
        self, mock_config
    ):
        """Absent commander and model are reported honestly, not invented."""
        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")
        marker = _last_provenance_line(content)
        timestamp = re.search(r"timestamp=(\S+)", marker).group(1)

        assert marker == (
            "<!-- provenance: generator=edcopilot_customization_generator, "
            f"version={VERSION}, prompted-by=unknown, "
            f"authored-by=🤖 unknown using edcopilot-system-content@{VERSION}, "
            f"timestamp={timestamp} -->"
        )

    def test_provenance_marker_sanitises_commas_and_newlines(
        self, mock_config, monkeypatch
    ):
        """A comma or newline in either field cannot break the marker.

        parse_kv's value class is ``[^,]+`` and the marker's invariant is one
        line, so ``\\r``, ``\\n`` and ``,`` are stripped from both fields, and a
        whitespace-only commander name reads as ``unknown``.
        """
        _set_commander_name(monkeypatch, "CMDR\r\n, Smith")

        write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
            model="model,\r\nname",
        )

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")
        marker = _last_provenance_line(content)
        timestamp = re.search(r"timestamp=(\S+)", marker).group(1)

        assert marker == (
            "<!-- provenance: generator=edcopilot_customization_generator, "
            f"version={VERSION}, prompted-by=CMDR Smith, "
            f"authored-by=🤖 modelname using edcopilot-system-content@{VERSION}, "
            f"timestamp={timestamp} -->"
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

        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        content = custom_file.read_text(encoding="utf-8")
        marker = _last_provenance_line(content)
        timestamp = re.search(r"timestamp=(\S+)", marker).group(1)

        assert marker == (
            "<!-- provenance: generator=edcopilot_customization_generator, "
            f"version={VERSION}, prompted-by=unknown, "
            f"authored-by=🤖 unknown using edcopilot-system-content@{VERSION}, "
            f"timestamp={timestamp} -->"
        )

    def test_commit_stages_only_the_custom_file(self, mock_config):
        """An unrelated untracked file in the runtime repo is never swept in."""
        unrelated = mock_config / "unrelated.txt"
        unrelated.write_text("keep me\n", encoding="utf-8")

        result = write_content(
            system_name="Test System",
            content_block=SAMPLE_CONTENT_BLOCK,
        )

        assert result.commit_hash is not None
        committed = subprocess.run(
            ["git", "show", "--name-only", "--format=", "HEAD"],
            cwd=mock_config,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout.split()
        assert committed == ["EDCoPilot.SpeechExtensions.Custom.txt"]
        status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=mock_config,
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout
        assert "?? unrelated.txt" in status

    def test_a_legacy_provenance_block_still_parses(self, mock_config, monkeypatch):
        """A 0.1.0 marker predates the alignment; the reader matches format."""
        monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(mock_config))
        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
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

    def test_a_legacy_block_rewrites_and_the_new_marker_is_the_release_version(
        self, mock_config, monkeypatch
    ):
        """The mixed file every upgraded repository starts with."""
        monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(mock_config))
        custom_file = mock_config / "EDCoPilot.SpeechExtensions.Custom.txt"
        custom_file.write_text(
            "# EDCoPilot Speech Extensions\n\n"
            f"{LEGACY_PROVENANCE}\n\n"
            "@SystemGreeting<~>Test System\n"
            "[<Voice>] Hello there.\n",
            encoding="utf-8",
            newline="\r\n",
        )
        run_git(mock_config, "add", "-A")
        run_git(mock_config, "commit", "-m", "legacy content")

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
        assert len(markers) == 2
        assert "0.1.0" in markers[0]  # the legacy marker is carried forward
        assert VERSION in markers[-1]  # the appended block carries the release
