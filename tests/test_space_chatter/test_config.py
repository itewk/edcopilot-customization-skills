"""Hermetic tests for the space-chatter skill's env and path resolvers.

The resolvers in ``edcsc.common.config`` are pure: they map an environment
mapping to a path and (apart from reading the content repository's config
file) never touch the filesystem. Every env case goes through monkeypatch
(the ``clean_env`` fixture clears this skill's EDCSC_* names and the sibling's
EDCG_* fallbacks), so the developer's real environment never leaks into an
assertion.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from edcsc.common import config


def test_env_value_empty_is_unset_and_lookup_is_case_insensitive():
    """``""`` behaves like an absent variable; lookup is case-insensitive."""
    assert config.env_value({"EDCSC_EDCOPILOT_ROOT": ""}, "EDCSC_EDCOPILOT_ROOT") is None
    assert config.env_value({"edcsc_edcopilot_root": "value"}, "EDCSC_EDCOPILOT_ROOT") == "value"
    assert config.env_value({}, "EDCSC_EDCOPILOT_ROOT") is None


def test_content_root_precedence_and_sources(clean_env, monkeypatch):
    """EDCSC_CONTENT_ROOT outranks EDCG_CONTENT_DEFINITIONS_ROOT, then cwd."""
    edcsc_content = clean_env / "edcsc-content"
    edcg_content = clean_env / "edcg-content"

    # Nothing configured: the process working directory, source "default".
    assert config.content_root(os.environ) == clean_env
    assert config.content_root_source(os.environ) == "default"

    # The sibling's name is the fallback.
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(edcg_content))
    assert config.content_root(os.environ) == edcg_content
    assert config.content_root_source(os.environ) == "EDCG_CONTENT_DEFINITIONS_ROOT"

    # This skill's override wins.
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(edcsc_content))
    assert config.content_root(os.environ) == edcsc_content
    assert config.content_root_source(os.environ) == "EDCSC_CONTENT_ROOT"

    # An empty value is unset and does not shadow the sibling's name.
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", "")
    assert config.content_root(os.environ) == edcg_content
    assert config.content_root_source(os.environ) == "EDCG_CONTENT_DEFINITIONS_ROOT"


def test_edcopilot_root_env_chain_and_source_labels(clean_env, monkeypatch):
    """EDCSC_EDCOPILOT_ROOT wins, then EDCG_EDCOPILOT_ROOT, then the default."""
    # Nothing configured: the conventional install location, source "default".
    assert config.edcopilot_root(os.environ) == Path("C:/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "default"

    # The sibling's name is the fallback.
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(clean_env / "edcg-root"))
    assert config.edcopilot_root(os.environ) == clean_env / "edcg-root"
    assert config.edcopilot_root_source(os.environ) == "EDCG_EDCOPILOT_ROOT"

    # This skill's override wins.
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(clean_env / "edcsc-root"))
    assert config.edcopilot_root(os.environ) == clean_env / "edcsc-root"
    assert config.edcopilot_root_source(os.environ) == "EDCSC_EDCOPILOT_ROOT"

    # An empty value is unset and does not shadow the sibling's name.
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", "")
    assert config.edcopilot_root(os.environ) == clean_env / "edcg-root"
    assert config.edcopilot_root_source(os.environ) == "EDCG_EDCOPILOT_ROOT"


def test_edcopilot_root_falls_back_to_config_toml(clean_env, monkeypatch):
    """No env root: the content config's [roots].edcopilot is the fallback.

    Missing, blank, corrupt, and invalid-type values are ignored and fall all
    the way back to ``C:/EDCoPilot`` with source ``"default"`` — never an
    exception.
    """
    config_path = clean_env / "edcopilot-customization-generator.toml"
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(clean_env))

    # Missing config file.
    assert config.edcopilot_root(os.environ) == Path("C:/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "default"

    # Valid configured root.
    config_path.write_text(
        '[roots]\nedcopilot = "D:/Game/EDCoPilot"\n', encoding="utf-8"
    )
    assert config.edcopilot_root(os.environ) == Path("D:/Game/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "config"

    # An env override still outranks the config file.
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(clean_env / "env-root"))
    assert config.edcopilot_root(os.environ) == clean_env / "env-root"
    assert config.edcopilot_root_source(os.environ) == "EDCSC_EDCOPILOT_ROOT"
    monkeypatch.delenv("EDCSC_EDCOPILOT_ROOT")

    # Blank key.
    config_path.write_text('[roots]\nedcopilot = "   "\n', encoding="utf-8")
    assert config.edcopilot_root(os.environ) == Path("C:/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "default"

    # Corrupt TOML.
    config_path.write_text("this is [ not toml", encoding="utf-8")
    assert config.edcopilot_root(os.environ) == Path("C:/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "default"

    # Invalid type.
    config_path.write_text("[roots]\nedcopilot = 123\n", encoding="utf-8")
    assert config.edcopilot_root(os.environ) == Path("C:/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "default"


def test_state_dir_default_and_override(clean_env, monkeypatch):
    """EDCSC_STATE_DIR overrides the default custom-files folder."""
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(clean_env / "content"))

    assert config.state_dir(os.environ) == (
        clean_env / "edcopilot" / "User custom files"
    )

    monkeypatch.setenv("EDCSC_STATE_DIR", str(clean_env / "state"))
    assert config.state_dir(os.environ) == clean_env / "state"

    monkeypatch.setenv("EDCSC_STATE_DIR", "")
    assert config.state_dir(os.environ) == (
        clean_env / "edcopilot" / "User custom files"
    )


def test_derived_paths(clean_env, monkeypatch):
    """Every derived path resolves against the tmp roots."""
    root = clean_env / "edcopilot"
    content = clean_env / "content"
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(root))
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content))

    assert config.config_file_path(os.environ) == (
        content / "edcopilot-customization-generator.toml"
    )
    assert config.custom_files_dir(os.environ) == root / "User custom files"
    assert config.custom_file_path(os.environ) == (
        root / "User custom files" / "EDCoPilot.SpaceChatter.Custom.txt"
    )
    assert config.master_file_path(os.environ) == (
        root / "working" / "EDCoPilot.SpaceChatter.txt"
    )
    assert config.space_chatter_dir(os.environ) == content / "context" / "space-chatter"
    assert config.rules_file_path(os.environ) == (
        content
        / "context"
        / "space-chatter"
        / "edcopilot-space-chatter.rules.json"
    )
    assert config.manifest_file_path(os.environ) == (
        content
        / "context"
        / "space-chatter"
        / "edcopilot-space-chatter.manifest.json"
    )
    assert config.family_file_path(os.environ) == (
        content
        / "generated"
        / "EDCoPilot.SpaceChatter.Custom"
        / "Station-Chatter.txt"
    )
    assert config.generated_readme_path(os.environ) == content / "generated" / "README.md"


def test_commander_name_from_config_or_none(clean_env, monkeypatch):
    """[commander].name is stripped; missing/blank/corrupt gives None."""
    config_path = clean_env / "edcopilot-customization-generator.toml"
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(clean_env))

    # Missing config file.
    assert config.commander_name(os.environ) is None

    # Valid name is stripped.
    config_path.write_text(
        '[commander]\nname = "  CMDR Example  "\n', encoding="utf-8"
    )
    assert config.commander_name(os.environ) == "CMDR Example"

    # Blank name.
    config_path.write_text('[commander]\nname = "   "\n', encoding="utf-8")
    assert config.commander_name(os.environ) is None

    # Missing key.
    config_path.write_text('[roots]\nedcopilot = "C:/EDCoPilot"\n', encoding="utf-8")
    assert config.commander_name(os.environ) is None

    # Corrupt config.
    config_path.write_text("not [ valid toml", encoding="utf-8")
    assert config.commander_name(os.environ) is None

    # Invalid type.
    config_path.write_text("[commander]\nname = 42\n", encoding="utf-8")
    assert config.commander_name(os.environ) is None


def test_auto_commit_defaults_and_false_token_matrix():
    """EDCSC_AUTO_COMMIT is on by default; false/0/no/off disable it."""
    assert config.AUTO_COMMIT_ENV_NAME == "EDCSC_AUTO_COMMIT"
    for env in (
        {},
        {"EDCSC_AUTO_COMMIT": ""},
        {"EDCSC_AUTO_COMMIT": "   "},
        {"EDCSC_AUTO_COMMIT": "true"},
        {"EDCSC_AUTO_COMMIT": "TRUE"},
        {"EDCSC_AUTO_COMMIT": "1"},
        {"EDCSC_AUTO_COMMIT": "yes"},
        {"EDCSC_AUTO_COMMIT": "on"},
        {"EDCSC_AUTO_COMMIT": "sometimes"},
        {"EDCSC_AUTO_COMMIT": "2"},
    ):
        assert config.auto_commit(env) is True, env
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
        assert config.auto_commit({"EDCSC_AUTO_COMMIT": value}) is False, value


def test_probe_writable_success_and_missing_dir(clean_env):
    """A writable directory passes with no probe left behind; a missing one raises."""
    directory = clean_env / "writable"
    directory.mkdir()

    config.probe_writable(directory)

    assert list(directory.iterdir()) == [], "the probe file was left behind"

    missing = clean_env / "no-such-dir"
    with pytest.raises(config.ContentRootError) as raised:
        config.probe_writable(missing)
    assert str(missing) in str(raised.value)
