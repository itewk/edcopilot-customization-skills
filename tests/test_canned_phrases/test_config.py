"""Hermetic tests for the canned-phrases skill's env and roots resolvers.

The resolvers in ``edcph.common.config`` are pure: they map an environment
mapping to a path and never touch the filesystem. Every env case here goes
through monkeypatch (the ``clean_env`` fixture clears this skill's EDCPH_*
names and the sibling's EDCG_* fallbacks), so the developer's real environment
never leaks into an assertion.
"""

from __future__ import annotations

import os
from pathlib import Path

from edcph.common import config


def test_env_override_wins(clean_env, monkeypatch):
    """EDCPH_EDCOPILOT_ROOT outranks the sibling's EDCG_EDCOPILOT_ROOT."""
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", r"C:\edcph\root")
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", r"C:\edcg\root")
    assert config.edcopilot_root(os.environ) == Path(r"C:\edcph\root")


def test_edcg_fallback_when_edcph_unset(clean_env, monkeypatch):
    """With no EDCPH_* override, the sibling's name supplies the root."""
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", r"C:\edcg\root")
    assert config.edcopilot_root(os.environ) == Path(r"C:\edcg\root")


def test_default_root_when_no_env(clean_env):
    """Nothing configured: the conventional install location, C:\\EDCoPilot."""
    assert config.edcopilot_root(os.environ) == Path("C:/EDCoPilot")


def test_custom_files_dir_is_child_of_root(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))
    assert config.custom_files_dir(os.environ) == (
        clean_env / "edcopilot" / "User custom files"
    )


def test_custom_file_path_is_in_custom_files_dir(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))
    assert config.custom_file_path(os.environ) == (
        config.custom_files_dir(os.environ)
        / "EDCoPilot.SpeechExtensions.Custom.txt"
    )


def test_master_file_path_is_under_working(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))
    assert config.master_file_path(os.environ) == (
        clean_env / "edcopilot" / "working" / "EDCoPilot.SpeechExtensions.txt"
    )


def test_journal_dir_env_override_and_default(clean_env, monkeypatch):
    """The override chain: this skill's name, the sibling's, then the default."""
    monkeypatch.setenv("EDCPH_JOURNAL_DIR", str(clean_env / "journals"))
    assert config.journal_dir(os.environ) == clean_env / "journals"

    monkeypatch.delenv("EDCPH_JOURNAL_DIR")
    monkeypatch.setenv("EDCG_JOURNAL_DIR", str(clean_env / "edcg-journals"))
    assert config.journal_dir(os.environ) == clean_env / "edcg-journals"

    monkeypatch.delenv("EDCG_JOURNAL_DIR")
    monkeypatch.setenv("USERPROFILE", str(clean_env / "home"))
    assert config.journal_dir(os.environ) == (
        clean_env / "home" / "Saved Games" / "Frontier Developments" / "Elite Dangerous"
    )


def test_state_dir_defaults_to_custom_files_dir(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))
    assert config.state_dir(os.environ) == config.custom_files_dir(os.environ)


def test_state_dir_override(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPH_STATE_DIR", str(clean_env / "state"))
    assert config.state_dir(os.environ) == clean_env / "state"


def test_content_root_prefers_edcph_content_root(clean_env, monkeypatch):
    """EDCPH_CONTENT_ROOT outranks the sibling's EDCG_CONTENT_DEFINITIONS_ROOT."""
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(clean_env / "edcph-content"))
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(clean_env / "edcg-content"))
    assert config.content_root(os.environ) == clean_env / "edcph-content"


def test_content_root_falls_back_to_edcg_content_definitions_root(
    clean_env, monkeypatch
):
    """With no EDCPH_CONTENT_ROOT, the sibling's name supplies the root."""
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(clean_env / "edcg-content"))
    assert config.content_root(os.environ) == clean_env / "edcg-content"


def test_content_root_defaults_to_cwd(clean_env):
    """Nothing configured: the process working directory is the content root."""
    assert config.content_root(os.environ) == Path.cwd()


def test_empty_content_root_value_is_unset(clean_env, monkeypatch):
    """``""`` behaves like an absent variable: it must not shadow a fallback."""
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", "")
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(clean_env / "edcg-content"))
    assert config.content_root(os.environ) == clean_env / "edcg-content"

    monkeypatch.delenv("EDCG_CONTENT_DEFINITIONS_ROOT")
    assert config.content_root(os.environ) == Path.cwd()


def test_phrases_dir_is_under_context_npc_phrases(clean_env, monkeypatch):
    """The v2 rules directory: ``<content_root>/context/npc-phrases``.

    The sibling skill puts its definitions under ``<root>/context/systems``;
    both families share the one ``context/`` directory of the context repo.
    """
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(clean_env / "content"))
    assert config.phrases_dir(os.environ) == (
        clean_env / "content" / "context" / "npc-phrases"
    )


def test_rules_file_path_is_under_context_npc_phrases(clean_env, monkeypatch):
    """The rules file lives in the content root's ``context/npc-phrases/``
    folder — the state directory governs backups only and never moves the
    rules file."""
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(clean_env / "content"))
    monkeypatch.setenv("EDCPH_STATE_DIR", str(clean_env / "state"))
    assert config.rules_file_path(os.environ) == (
        clean_env / "content" / "context" / "npc-phrases"
        / "edcopilot-canned-phrases.rules.json"
    )


def test_npc_phrases_path_is_the_generated_family_file(clean_env, monkeypatch):
    """The generated artifact: ``<content_root>/generated/
    EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt``.

    The folder name *is* the live file's basename, so the family-to-destination
    mapping stays structural; the live file itself stays
    :func:`config.custom_file_path`'s answer.
    """
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(clean_env / "content"))
    assert config.npc_phrases_path(os.environ) == (
        clean_env
        / "content"
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "NPC-Phrases.txt"
    )


def test_destination_dir_name_is_the_live_file_basename():
    """The destination folder mirrors EDCoPilot's live file's basename."""
    assert config.DESTINATION_DIR_NAME == "EdCoPilot.SpeechExtensions.Custom"


def test_old_layout_dirs_lists_both_v1_directories(clean_env, monkeypatch):
    """A top-level ``phrases/`` and ``systems/`` each mark the v1 layout."""
    content = clean_env / "content"
    (content / "phrases").mkdir(parents=True)
    (content / "systems").mkdir(parents=True)
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))

    assert config.old_layout_dirs(os.environ) == [
        content / "phrases",
        content / "systems",
    ]


def test_old_layout_dirs_is_empty_for_a_v2_root(clean_env, monkeypatch):
    """The v2 ``context/npc-phrases/`` directory is not an old-layout marker."""
    content = clean_env / "content"
    (content / "context" / "npc-phrases").mkdir(parents=True)
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))

    assert config.old_layout_dirs(os.environ) == []


def test_old_layout_dirs_reports_a_half_migrated_root(clean_env, monkeypatch):
    """One old directory is enough: a half-migrated root is still v1."""
    content = clean_env / "content"
    (content / "phrases").mkdir(parents=True)
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))

    assert config.old_layout_dirs(os.environ) == [content / "phrases"]


def test_empty_env_value_is_unset(clean_env, monkeypatch):
    """``""`` behaves like an absent variable: it must not shadow a fallback."""
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", "")
    assert config.env_value(os.environ, "EDCPH_EDCOPILOT_ROOT") is None

    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(clean_env / "edcg"))
    assert config.edcopilot_root(os.environ) == clean_env / "edcg"


def test_env_value_lookup_is_case_insensitive():
    assert config.env_value(
        {"edcph_edcopilot_root": "value"}, "EDCPH_EDCOPILOT_ROOT"
    ) == "value"
