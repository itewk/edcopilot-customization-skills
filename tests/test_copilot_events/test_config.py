"""Hermetic tests for the copilot-events skill's env and path resolvers.

The resolvers in ``edcpe.common.config`` are pure: they map an environment
mapping to a path and (apart from reading the content repository's config
file) never touch the filesystem. Every env case goes through monkeypatch
(the ``clean_env`` fixture clears this skill's EDCPE_* names and the sibling's
EDCG_* fallbacks), so the developer's real environment never leaks into an
assertion.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from edcpe.common import config


def test_constants_pin_skill_names_and_env_chain():
    assert config.SKILL_NAME == "edcopilot-copilot-events"
    assert config.EDCOPILOT_ROOT_ENV_NAMES == (
        "EDCPE_EDCOPILOT_ROOT",
        "EDCG_EDCOPILOT_ROOT",
    )
    assert config.CONTENT_ROOT_ENV_NAMES == (
        "EDCPE_CONTENT_ROOT",
        "EDCG_CONTENT_DEFINITIONS_ROOT",
    )
    assert config.PROFILE_ENV_NAME == "EDCPE_PROFILE"
    assert config.AUTO_COMMIT_ENV_NAME == "EDCPE_AUTO_COMMIT"
    assert config.DEFAULT_EDCOPILOT_ROOT == Path("C:/EDCoPilot")
    assert config.CONFIG_FILE_NAME == "edcopilot-customization-generator.toml"
    assert config.CUSTOM_FILES_DIR_NAME == "User custom files"
    assert config.CONTEXT_DIR_FRAGMENT == "context/copilot-events"
    assert config.PROFILES_DIR_NAME == "profiles"
    assert config.ACTIVE_FILE_NAME == "active.txt"
    assert config.GENERATED_DIR_NAME == "generated"
    assert config.DESTINATION_DIR_NAME == "EdCoPilot.SpeechExtensions.Custom"
    assert config.FAMILY_FILE_PREFIX == "Copilot-Events"
    assert (
        config.SPEECH_EXTENSIONS_LIVE_FILE_NAME
        == "EDCoPilot.SpeechExtensions.Custom.txt"
    )
    assert (
        config.SPEECH_EXTENSIONS_MASTER_FILE_NAME
        == "EDCoPilot.SpeechExtensions.txt"
    )


def test_profile_slug_re_grammar():
    """The slug regex rejects leading/trailing hyphens and accepts 1-48 chars."""
    for good in ("a", "grumpy-sailor", "a1-b2", "a" * 48):
        assert config.PROFILE_SLUG_RE.fullmatch(good), good
    for bad in ("a-", "-a", "a_b", "Bad", "", "a" * 49, "a--", "a b"):
        assert config.PROFILE_SLUG_RE.fullmatch(bad) is None, bad


def test_content_root_resolution_order_and_empty_values(clean_env, monkeypatch):
    """EDCPE_CONTENT_ROOT outranks EDCG_CONTENT_DEFINITIONS_ROOT, then cwd."""
    edcpe_content = clean_env / "edcpe-content"
    edcg_content = clean_env / "edcg-content"

    assert config.content_root(os.environ) == clean_env
    assert config.content_root_source(os.environ) == "default"

    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(edcg_content))
    assert config.content_root(os.environ) == edcg_content
    assert config.content_root_source(os.environ) == "EDCG_CONTENT_DEFINITIONS_ROOT"

    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(edcpe_content))
    assert config.content_root(os.environ) == edcpe_content
    assert config.content_root_source(os.environ) == "EDCPE_CONTENT_ROOT"

    monkeypatch.setenv("EDCPE_CONTENT_ROOT", "")
    assert config.content_root(os.environ) == edcg_content
    assert config.content_root_source(os.environ) == "EDCG_CONTENT_DEFINITIONS_ROOT"


def test_edcopilot_root_resolution_order_config_and_default(
    clean_env, monkeypatch
):
    """EDCPE_EDCOPILOT_ROOT > EDCG_EDCOPILOT_ROOT > config [roots] > default."""
    content = clean_env / "content"
    content.mkdir()
    config_path = content / "edcopilot-customization-generator.toml"
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(content))

    assert config.edcopilot_root(os.environ) == Path("C:/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "default"

    config_path.write_text(
        '[roots]\nedcopilot = "D:/Game/EDCoPilot"\n', encoding="utf-8"
    )
    assert config.edcopilot_root(os.environ) == Path("D:/Game/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "config"

    config_path.write_text(
        '[roots]\nedcopilot = "game/EDCoPilot"\n', encoding="utf-8"
    )
    assert config.edcopilot_root(os.environ) == content / "game" / "EDCoPilot"
    assert config.edcopilot_root_source(os.environ) == "config"

    edcg_root = clean_env / "edcg-root"
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(edcg_root))
    assert config.edcopilot_root(os.environ) == edcg_root
    assert config.edcopilot_root_source(os.environ) == "EDCG_EDCOPILOT_ROOT"

    edcpe_root = clean_env / "edcpe-root"
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(edcpe_root))
    assert config.edcopilot_root(os.environ) == edcpe_root
    assert config.edcopilot_root_source(os.environ) == "EDCPE_EDCOPILOT_ROOT"

    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", "")
    assert config.edcopilot_root(os.environ) == edcg_root
    assert config.edcopilot_root_source(os.environ) == "EDCG_EDCOPILOT_ROOT"


def test_state_dir_and_auto_commit_resolution(clean_env, monkeypatch):
    """EDCPE_STATE_DIR overrides the custom-files folder; auto-commit matrix."""
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))

    assert config.state_dir(os.environ) == (
        clean_env / "edcopilot" / "User custom files"
    )

    monkeypatch.setenv("EDCPE_STATE_DIR", str(clean_env / "state"))
    assert config.state_dir(os.environ) == clean_env / "state"

    monkeypatch.setenv("EDCPE_STATE_DIR", "")
    assert config.state_dir(os.environ) == (
        clean_env / "edcopilot" / "User custom files"
    )

    assert config.auto_commit({}) is True
    assert config.auto_commit({"EDCPE_AUTO_COMMIT": ""}) is True
    assert config.auto_commit({"EDCPE_AUTO_COMMIT": "   "}) is True
    assert config.auto_commit({"EDCPE_AUTO_COMMIT": "true"}) is True
    assert config.auto_commit({"EDCPE_AUTO_COMMIT": "yes"}) is True
    assert config.auto_commit({"EDCPE_AUTO_COMMIT": "1"}) is True
    for value in (
        "false",
        "FALSE",
        "False",
        "0",
        "no",
        "NO",
        "off",
        "Off",
        " off ",
        "\tfalse\n",
    ):
        assert config.auto_commit({"EDCPE_AUTO_COMMIT": value}) is False, value


def test_profile_and_family_paths(clean_env, monkeypatch):
    """Profiles, active pointer and the slug-parameterised family path."""
    content = clean_env / "content"
    root = clean_env / "edcopilot"
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(content))
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(root))

    assert config.profiles_dir_path(os.environ) == (
        content / "context" / "copilot-events" / "profiles"
    )
    assert config.active_profile_path(os.environ) == (
        content / "context" / "copilot-events" / "active.txt"
    )
    assert config.profile_rules_path(os.environ, "x") == (
        content / "context" / "copilot-events" / "profiles" / "x.json"
    )
    assert config.family_file_path(os.environ, "x") == (
        content
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "Copilot-Events-x.txt"
    )
    assert config.generated_readme_path(os.environ) == (
        content / "generated" / "README.md"
    )
    assert config.speech_extensions_custom_file_path(os.environ) == (
        root / "User custom files" / "EDCoPilot.SpeechExtensions.Custom.txt"
    )
    assert config.speech_extensions_master_file_path(os.environ) == (
        root / "working" / "EDCoPilot.SpeechExtensions.txt"
    )
    assert config.config_file_path(os.environ) == (
        content / "edcopilot-customization-generator.toml"
    )
    assert config.custom_files_dir(os.environ) == (
        root / "User custom files"
    )


def test_commander_name_reads_config_and_ignores_corrupt(clean_env, monkeypatch):
    """[commander].name is stripped; missing/blank/corrupt gives None."""
    config_path = clean_env / "edcopilot-customization-generator.toml"
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))

    assert config.commander_name(os.environ) is None

    config_path.write_text(
        '[commander]\nname = "  CMDR Example  "\n', encoding="utf-8"
    )
    assert config.commander_name(os.environ) == "CMDR Example"

    config_path.write_text('[commander]\nname = "   "\n', encoding="utf-8")
    assert config.commander_name(os.environ) is None

    config_path.write_text("not [ valid toml", encoding="utf-8")
    assert config.commander_name(os.environ) is None

    config_path.write_bytes(b"\xff\xfe[commander]\nname = 'x'\n")
    assert config.commander_name(os.environ) is None


def test_profile_flag_value_trims_and_treats_empty_as_none(
    clean_env, monkeypatch
):
    assert config.profile_flag_value(os.environ) is None

    monkeypatch.setenv("EDCPE_PROFILE", "  grumpy-sailor  ")
    assert config.profile_flag_value(os.environ) == "grumpy-sailor"

    monkeypatch.setenv("EDCPE_PROFILE", "   ")
    assert config.profile_flag_value(os.environ) is None

    monkeypatch.setenv("EDCPE_PROFILE", "")
    assert config.profile_flag_value(os.environ) is None


def test_probe_writable_success_missing_and_unwritable(clean_env, monkeypatch):
    """A writable directory passes with no probe left behind; failures raise."""
    directory = clean_env / "writable"
    directory.mkdir()

    config.probe_writable(directory)

    assert list(directory.iterdir()) == [], "the probe file was left behind"

    missing = clean_env / "no-such-dir"
    with pytest.raises(config.ContentRootError) as raised:
        config.probe_writable(missing)
    assert str(missing) in str(raised.value)

    not_a_dir = clean_env / "a-file"
    not_a_dir.write_text("x", encoding="utf-8")
    with pytest.raises(config.ContentRootError):
        config.probe_writable(not_a_dir)

    def deny(*args, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr("edcpe.common.config.tempfile.mkstemp", deny)
    with pytest.raises(config.ContentRootError):
        config.probe_writable(directory)
