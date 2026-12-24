"""Tests for common roots resolution module."""

import os

import pytest

from edcg.common.config import (
    ConfigError,
    ContentRootError,
    resolve_content_root,
    resolve_edcopilot_root
)
from edcg.common.layout import content_root_state


class TestContentRootResolution:
    """Tests for content root resolution logic."""

    def test_blank_dir_requires_init(self, tmp_path):
        """Test that blank directory returns state 'blank'."""
        # Create a blank directory (no systems/ or config file)
        assert content_root_state(tmp_path) == "blank"

    def test_existing_content_root_state(self, tmp_path):
        """Test that a v2 content root returns state 'existing'."""
        # Create a directory with the v2 context/systems/ layout
        systems_dir = tmp_path / "context" / "systems"
        systems_dir.mkdir(parents=True)

        assert content_root_state(tmp_path) == "existing"

    def test_v1_content_root_state(self, tmp_path):
        """The pre-2.0 top-level systems/ or phrases/ directory reads as 'v1'."""
        (tmp_path / "systems").mkdir()
        assert content_root_state(tmp_path) == "v1"

        (tmp_path / "phrases").mkdir()
        assert content_root_state(tmp_path) == "v1"

    def test_existing_content_root_with_config_file(self, tmp_path):
        """Test that existing content root with config file returns state 'existing'."""
        # Create a directory with config file
        config_file = tmp_path / "edcopilot-customization-generator.toml"
        config_file.write_text('[roots]\nedcopilot = "C:/EDCoPilot/User custom files"\n')

        assert content_root_state(tmp_path) == "existing"

    def test_env_content_root_must_exist(self, tmp_path):
        """Test that a missing EDCG_CONTENT_DEFINITIONS_ROOT raises ContentRootError."""
        env = {"EDCG_CONTENT_DEFINITIONS_ROOT": str(tmp_path / "missing")}

        with pytest.raises(ContentRootError):
            resolve_content_root(tmp_path, env)

    def test_env_content_root_used_when_it_exists(self, tmp_path):
        """Test that an existing EDCG_CONTENT_DEFINITIONS_ROOT is used."""
        content = tmp_path / "content"
        content.mkdir()

        env = {"EDCG_CONTENT_DEFINITIONS_ROOT": str(content)}

        assert resolve_content_root(tmp_path, env) == content


class TestEddcopilotRootResolution:
    """Tests for EDCoPilot root resolution logic."""

    def test_stale_edcopilot_root_reported_not_overwritten(self, tmp_path):
        """Test that when stored path is nonexistent, result reports stale but doesn't overwrite."""
        # Create a config file with stale path
        config_file = tmp_path / "edcopilot-customization-generator.toml"
        config_file.write_text('[roots]\nedcopilot = "C:/nonexistent/path"\n')

        # Set up env to not override
        os.environ["EDCG_EDCOPILOT_ROOT"] = ""

        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path is None
        assert result.source == "config"
        assert result.stale is not None
        # Compare normalized forms: the separator spelling is platform-dependent
        assert os.path.normcase(os.path.normpath(str(result.stale))) == os.path.normcase(
            os.path.normpath("C:/nonexistent/path")
        )

    def test_env_var_root_must_exist_falls_through(self, tmp_path, monkeypatch):
        """Test that an env var root must exist to win, else the stored path is used."""
        # A stored path that exists, for the fall-through assertions below
        stored_root = tmp_path / "stored_root"
        (stored_root / "User custom files").mkdir(parents=True)
        config_file = tmp_path / "edcopilot-customization-generator.toml"
        config_file.write_text(f'[roots]\nedcopilot = "{stored_root.as_posix()}"\n')

        # An existing env var directory takes precedence over the stored path
        env_root = tmp_path / "env_root"
        (env_root / "User custom files").mkdir(parents=True)
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(env_root))

        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path == env_root / "User custom files"
        assert result.source == "env"
        assert result.stale is None

        # A set-but-nonexistent env var falls through to the stored path
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(tmp_path / "missing_env_root"))

        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path == stored_root / "User custom files"
        assert result.source == "config"
        assert result.stale is None

        # With no usable stored path either, the answer is "ask"
        config_file.unlink()

        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path is None
        assert result.source == "ask"
        assert result.stale is None

    def test_malformed_config_raises_config_error(self, tmp_path):
        """Test that an unparsable config file fails loudly instead of vanishing."""
        config_file = tmp_path / "edcopilot-customization-generator.toml"
        config_file.write_text('[roots\nedcopilot = "C:/x"\n')

        with pytest.raises(ConfigError) as excinfo:
            resolve_edcopilot_root(tmp_path, {})
        assert str(config_file) in str(excinfo.value)

    def test_relative_stored_root_resolves_against_content_root(self, tmp_path, monkeypatch):
        """Test that a relative stored path resolves against the content root."""
        content_root = tmp_path / "A"
        content_root.mkdir()
        stored_root = content_root / "rel_edcopilot"
        (stored_root / "User custom files").mkdir(parents=True)
        config_file = content_root / "edcopilot-customization-generator.toml"
        config_file.write_text('[roots]\nedcopilot = "rel_edcopilot"\n')

        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        monkeypatch.chdir(elsewhere)

        result = resolve_edcopilot_root(content_root, {})
        assert result.path == stored_root / "User custom files"
        assert result.source == "config"
        assert result.stale is None

        # A missing relative entry is reported as the content-root-relative candidate
        config_file.write_text('[roots]\nedcopilot = "missing_rel"\n')

        result = resolve_edcopilot_root(content_root, {})
        assert result.path is None
        assert result.source == "config"
        assert result.stale == content_root / "missing_rel"

    def test_env_root_derives_custom_files_folder(self, tmp_path, monkeypatch):
        """A configured root yields <root>/User custom files, flagged derived."""
        root = tmp_path / "EDCoPilot"
        (root / "User custom files").mkdir(parents=True)
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(root))
        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path == root / "User custom files"
        assert result.source == "env"
        assert result.derived is True
        assert result.missing is None and result.diagnosis is None

    def test_config_root_derives_custom_files_folder(self, tmp_path, monkeypatch):
        root = tmp_path / "root"
        (root / "User custom files").mkdir(parents=True)
        (tmp_path / "edcopilot-customization-generator.toml").write_text(
            f'[roots]\nedcopilot = "{root.as_posix()}"\n')
        result = resolve_edcopilot_root(tmp_path, {})
        assert result.path == root / "User custom files"
        assert result.source == "config"
        assert result.derived is True

    def test_root_without_custom_files_child_is_missing_not_guessed(self, tmp_path, monkeypatch):
        root = tmp_path / "EDCoPilot"
        root.mkdir()
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(root))
        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path is None
        assert result.missing == root / "User custom files"
        assert result.diagnosis is None

    def test_old_meaning_value_is_diagnosed(self, tmp_path, monkeypatch):
        """A value naming the custom-files folder itself is diagnosed, not reinterpreted."""
        custom = tmp_path / "User custom files"
        custom.mkdir()
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(custom))
        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path is None
        assert result.diagnosis is not None
        assert "User custom files" in result.diagnosis

    def test_own_name_diagnosis_is_case_insensitive(self, tmp_path, monkeypatch):
        """A value naming the folder in another case is still diagnosed."""
        custom = tmp_path / "user custom files"
        custom.mkdir()
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(custom))
        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path is None
        assert result.diagnosis is not None
        assert "must name EDCoPilot's root" in result.diagnosis

    def test_trailing_separator_value_is_diagnosed(self, tmp_path, monkeypatch):
        """A value with a trailing separator still names the folder itself."""
        custom = tmp_path / "User custom files"
        custom.mkdir()
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(custom) + os.sep)
        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path is None
        assert result.diagnosis is not None
        assert "must name EDCoPilot's root" in result.diagnosis

    def test_stored_value_naming_the_folder_itself_is_diagnosed(self, tmp_path):
        """The config-source old-meaning value carries the diagnosis, by source."""
        custom = tmp_path / "User custom files"
        custom.mkdir()
        (tmp_path / "edcopilot-customization-generator.toml").write_text(
            f'[roots]\nedcopilot = "{custom.as_posix()}"\n')
        result = resolve_edcopilot_root(tmp_path, {})
        assert result.path is None
        assert result.source == "config"
        assert result.diagnosis is not None
        assert "must name EDCoPilot's root" in result.diagnosis

    def test_stored_root_without_child_reports_missing(self, tmp_path):
        """The config-source root without its child reports the expected child."""
        root = tmp_path / "root"
        root.mkdir()
        (tmp_path / "edcopilot-customization-generator.toml").write_text(
            f'[roots]\nedcopilot = "{root.as_posix()}"\n')
        result = resolve_edcopilot_root(tmp_path, {})
        assert result.path is None
        assert result.source == "config"
        assert result.missing == root / "User custom files"
        assert result.diagnosis is None

    def test_env_root_with_missing_child_does_not_fall_back_to_stored(
        self, tmp_path, monkeypatch
    ):
        """No-fallback: an env root lacking the child reports missing, period.

        A valid stored root must not rescue an env-named root whose child is
        missing: the env var wins only when it names a usable root, and a
        missing child is the answer, not a reason to try the next source.
        """
        stored = tmp_path / "stored"
        (stored / "User custom files").mkdir(parents=True)
        (tmp_path / "edcopilot-customization-generator.toml").write_text(
            f'[roots]\nedcopilot = "{stored.as_posix()}"\n')
        env_root = tmp_path / "env_root"
        env_root.mkdir()
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(env_root))

        result = resolve_edcopilot_root(tmp_path, os.environ)
        assert result.path is None
        assert result.missing == env_root / "User custom files"
        assert result.source == "env"
        assert result.diagnosis is None

    def test_existing_root_not_rescaffolded(self, tmp_path):
        """Test that an existing v2 root returns state 'existing'."""
        # Create a directory with the v2 context/systems/ layout
        systems_dir = tmp_path / "context" / "systems"
        systems_dir.mkdir(parents=True)

        assert content_root_state(tmp_path) == "existing"