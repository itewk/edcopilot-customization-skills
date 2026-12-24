"""Tests for the layout module's single failure answer: resolve_custom_file.

``resolve_custom_file`` raises ``FileNotFoundError`` as its one failure
answer; these tests pin the message contents of its two diagnosis branches -
the old-meaning value (names the custom-files folder itself) and the missing
child (a configured root without its ``User custom files`` folder).

The module also owns the v2 layout's path answers (``context/systems``,
``generated/<destination>/``) and the content-root state vocabulary
(``blank``/``existing``/``v1``); those are pinned below.
"""

from __future__ import annotations

import pytest

from edcg.common.layout import (
    content_root_state,
    resolve_custom_file,
    system_colonization_path,
    systems_dir,
)


class TestResolveCustomFile:
    """The FileNotFoundError messages name the fault, not just the failure."""

    def test_old_meaning_value_raises_with_the_diagnosis(
        self, tmp_path, monkeypatch
    ):
        """A value naming the custom-files folder itself is diagnosed by name."""
        custom = tmp_path / "User custom files"
        custom.mkdir()
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(custom))
        monkeypatch.chdir(tmp_path)

        with pytest.raises(FileNotFoundError) as excinfo:
            resolve_custom_file()
        message = str(excinfo.value)
        assert "names the custom-files folder itself" in message
        assert "must name EDCoPilot's root" in message
        assert "EDCG_EDCOPILOT_ROOT" in message
        assert "roots.edcopilot" in message

    def test_missing_child_raises_naming_the_expected_path(
        self, tmp_path, monkeypatch
    ):
        """A configured root without its child reports the expected child path."""
        root = tmp_path / "EDCoPilot"
        root.mkdir()
        monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(root))
        monkeypatch.chdir(tmp_path)

        with pytest.raises(FileNotFoundError) as excinfo:
            resolve_custom_file()
        message = str(excinfo.value)
        assert "expected" in message
        assert str(root / "User custom files") in message
        assert "EDCG_EDCOPILOT_ROOT" in message
        assert "roots.edcopilot" in message


class TestV2LayoutPaths:
    """The v2 layout's path answers: where designs and artifacts live."""

    def test_systems_dir_is_under_context(self, tmp_path):
        assert systems_dir(tmp_path) == tmp_path / "context" / "systems"

    def test_system_colonization_path(self, tmp_path):
        assert system_colonization_path(tmp_path) == (
            tmp_path
            / "generated"
            / "EdCoPilot.SpeechExtensions.Custom"
            / "System-Colonization.txt"
        )

    def test_system_colonization_path_is_never_the_live_file_name(self, tmp_path):
        """A generated file may not masquerade as EDCoPilot's own file."""
        from edcg.common.layout import CUSTOM_FILE_NAME

        assert system_colonization_path(tmp_path).name != CUSTOM_FILE_NAME


class TestContentRootState:
    """The state vocabulary: blank, existing (v2) and v1 (unmigrated)."""

    def test_blank(self, tmp_path):
        assert content_root_state(tmp_path) == "blank"

    def test_v1_when_the_top_level_systems_dir_exists(self, tmp_path):
        (tmp_path / "systems").mkdir()
        assert content_root_state(tmp_path) == "v1"

    def test_v1_when_the_top_level_phrases_dir_exists(self, tmp_path):
        (tmp_path / "phrases").mkdir()
        assert content_root_state(tmp_path) == "v1"

    def test_v1_wins_over_an_existing_config_file(self, tmp_path):
        """A half-migrated root is still the old layout until the move lands."""
        from edcg.common.config import CONFIG_FILENAME

        (tmp_path / CONFIG_FILENAME).write_text("[roots]\n", encoding="utf-8")
        (tmp_path / "systems").mkdir()
        assert content_root_state(tmp_path) == "v1"

    def test_existing_for_the_v2_layout(self, tmp_path):
        (tmp_path / "context" / "systems").mkdir(parents=True)
        assert content_root_state(tmp_path) == "existing"

    def test_existing_for_a_config_file(self, tmp_path):
        from edcg.common.config import CONFIG_FILENAME

        (tmp_path / CONFIG_FILENAME).write_text("[roots]\n", encoding="utf-8")
        assert content_root_state(tmp_path) == "existing"
