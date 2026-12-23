"""Shared fixtures for the canned-phrases skill's hermetic tests.

Mirrors the root ``tests/conftest.py``: the skill's scripts directory goes on
``sys.path`` so tests can import ``edcph`` directly, and ``clean_env``
isolates CLI tests from the developer's environment. The new skill is stdlib
only, so nothing here mocks network or git.
"""

import sys
from pathlib import Path

import pytest

SKILL_SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-canned-phrases"
    / "scripts"
)
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    """Run a CLI test from an empty cwd with no configured roots.

    The EDCPH_* names are this skill's own overrides; the EDCG_* names are
    the sibling skill's, removed here because the canned-phrases resolvers
    fall back to them (Task 2) and a leftover from another test run must not
    leak into a hermetic one. The content-root pair (EDCPH_CONTENT_ROOT /
    EDCG_CONTENT_DEFINITIONS_ROOT) is cleared for the same reason: the rules
    file resolves through it, and the fixture's chdir to tmp_path is the
    hermetic default.
    """
    monkeypatch.chdir(tmp_path)
    for name in (
        "EDCPH_EDCOPILOT_ROOT",
        "EDCPH_JOURNAL_DIR",
        "EDCPH_STATE_DIR",
        "EDCPH_CONTENT_ROOT",
        "EDCG_EDCOPILOT_ROOT",
        "EDCG_JOURNAL_DIR",
        "EDCG_CONTENT_DEFINITIONS_ROOT",
    ):
        monkeypatch.delenv(name, raising=False)
    return tmp_path
