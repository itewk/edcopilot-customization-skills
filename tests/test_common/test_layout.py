"""Tests for the layout module's single failure answer: resolve_custom_file.

``resolve_custom_file`` raises ``FileNotFoundError`` as its one failure
answer; these tests pin the message contents of its two diagnosis branches -
the old-meaning value (names the custom-files folder itself) and the missing
child (a configured root without its ``User custom files`` folder).
"""

from __future__ import annotations

import pytest

from edcg.common.layout import resolve_custom_file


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
