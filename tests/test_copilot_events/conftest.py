"""Shared fixtures for the copilot-events skill's hermetic tests.

Mirrors the sibling skills' ``tests/test_*`` conftest: the skill's scripts
directory goes on ``sys.path`` so tests can import ``edcpe`` directly, and
``clean_env`` isolates CLI tests from the developer's environment. The skill is
stdlib only, so nothing here mocks network or git.
"""

import sys
from pathlib import Path

import pytest

SKILL_SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-copilot-events"
    / "scripts"
)
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    """Run a test from an empty cwd with no configured roots.

    The EDCPE_* names are this skill's own overrides; the EDCG_* names are the
    sibling skill's, removed here because the copilot-events resolvers fall
    back to them, and a leftover from another test run must not leak into a
    hermetic one. The fixture's chdir to tmp_path is the hermetic default
    content root.
    """
    monkeypatch.chdir(tmp_path)
    for name in (
        "EDCPE_EDCOPILOT_ROOT",
        "EDCPE_CONTENT_ROOT",
        "EDCPE_STATE_DIR",
        "EDCPE_AUTO_COMMIT",
        "EDCPE_PROFILE",
        "EDCG_EDCOPILOT_ROOT",
        "EDCG_CONTENT_DEFINITIONS_ROOT",
    ):
        monkeypatch.delenv(name, raising=False)
    return tmp_path
