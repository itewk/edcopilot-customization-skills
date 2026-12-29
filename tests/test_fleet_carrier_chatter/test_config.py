"""Hermetic tests for the fleet-carrier-chatter skill's env and path resolvers.

The resolvers in ``edcfc.common.config`` are pure: they map an environment
mapping to a path and (apart from reading the content repository's config
file) never touch the filesystem. Every env case goes through monkeypatch
(the ``clean_env`` fixture clears this skill's EDCFC_* names and the sibling's
EDCG_* fallbacks), so the developer's real environment never leaks into an
assertion.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from edcfc.common import config


def test_rules_file_path_under_context_fleet_carrier_events(
    clean_env, monkeypatch
):
    """EDCFC_CONTENT_ROOT anchors the rules file in context/fleet-carrier-events."""
    content = clean_env / "content"
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(content))

    assert config.rules_file_path(os.environ) == (
        content
        / "context"
        / "fleet-carrier-events"
        / "edcopilot-fleet-carrier-chatter.rules.json"
    )


def test_family_file_path_uses_speech_extensions_destination(
    clean_env, monkeypatch
):
    """The generated family lands under EdCoPilot.SpeechExtensions.Custom."""
    content = clean_env / "content"
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(content))

    assert config.family_file_path(os.environ) == (
        content
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "Fleet-Carrier-Events.txt"
    )


def test_generated_readme_path_is_generated_readme(clean_env, monkeypatch):
    """The shared generated/README.md template copy sits under the content root."""
    content = clean_env / "content"
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(content))

    assert config.generated_readme_path(os.environ) == (
        content / "generated" / "README.md"
    )


def test_speech_extensions_custom_file_path_under_user_custom_files(
    clean_env, monkeypatch
):
    """EDCoPilot's live SpeechExtensions custom file sits in User custom files."""
    root = clean_env / "edcopilot"
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(root))

    assert config.speech_extensions_custom_file_path(os.environ) == (
        root / "User custom files" / "EDCoPilot.SpeechExtensions.Custom.txt"
    )


def test_speech_extensions_master_file_path_under_working(clean_env, monkeypatch):
    """EDCoPilot's shipped master SpeechExtensions file lives under working."""
    root = clean_env / "edcopilot"
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(root))

    assert config.speech_extensions_master_file_path(os.environ) == (
        root / "working" / "EDCoPilot.SpeechExtensions.txt"
    )


def test_content_root_resolution_order_and_empty_values(clean_env, monkeypatch):
    """EDCFC_CONTENT_ROOT outranks EDCG_CONTENT_DEFINITIONS_ROOT, then cwd."""
    edcfc_content = clean_env / "edcfc-content"
    edcg_content = clean_env / "edcg-content"

    # Nothing configured: the process working directory, source "default".
    assert config.content_root(os.environ) == clean_env
    assert config.content_root_source(os.environ) == "default"

    # The sibling's name is the fallback.
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(edcg_content))
    assert config.content_root(os.environ) == edcg_content
    assert config.content_root_source(os.environ) == "EDCG_CONTENT_DEFINITIONS_ROOT"

    # This skill's override wins.
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(edcfc_content))
    assert config.content_root(os.environ) == edcfc_content
    assert config.content_root_source(os.environ) == "EDCFC_CONTENT_ROOT"

    # An empty value is unset and does not shadow the sibling's name.
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", "")
    assert config.content_root(os.environ) == edcg_content
    assert config.content_root_source(os.environ) == "EDCG_CONTENT_DEFINITIONS_ROOT"


def test_edcopilot_root_resolution_order_config_and_default(
    clean_env, monkeypatch
):
    """EDCFC_EDCOPILOT_ROOT > EDCG_EDCOPILOT_ROOT > config [roots] > default."""
    content = clean_env / "content"
    content.mkdir()
    config_path = content / "edcopilot-customization-generator.toml"
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(content))

    # Nothing configured: the conventional install location, source "default".
    assert config.edcopilot_root(os.environ) == Path("C:/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "default"

    # The content config's [roots].edcopilot is the fallback.
    config_path.write_text(
        '[roots]\nedcopilot = "D:/Game/EDCoPilot"\n', encoding="utf-8"
    )
    assert config.edcopilot_root(os.environ) == Path("D:/Game/EDCoPilot")
    assert config.edcopilot_root_source(os.environ) == "config"

    # A relative configured value resolves against the content root.
    config_path.write_text(
        '[roots]\nedcopilot = "game/EDCoPilot"\n', encoding="utf-8"
    )
    assert config.edcopilot_root(os.environ) == content / "game" / "EDCoPilot"
    assert config.edcopilot_root_source(os.environ) == "config"

    # The sibling's env name outranks the config file.
    edcg_root = clean_env / "edcg-root"
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(edcg_root))
    assert config.edcopilot_root(os.environ) == edcg_root
    assert config.edcopilot_root_source(os.environ) == "EDCG_EDCOPILOT_ROOT"

    # This skill's override wins over the sibling's name.
    edcfc_root = clean_env / "edcfc-root"
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(edcfc_root))
    assert config.edcopilot_root(os.environ) == edcfc_root
    assert config.edcopilot_root_source(os.environ) == "EDCFC_EDCOPILOT_ROOT"

    # An empty value is unset and does not shadow the sibling's name.
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", "")
    assert config.edcopilot_root(os.environ) == edcg_root
    assert config.edcopilot_root_source(os.environ) == "EDCG_EDCOPILOT_ROOT"


def test_state_dir_and_auto_commit_resolution(clean_env, monkeypatch):
    """EDCFC_STATE_DIR overrides the custom-files folder; auto-commit matrix."""
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(clean_env / "edcopilot"))

    assert config.state_dir(os.environ) == (
        clean_env / "edcopilot" / "User custom files"
    )

    monkeypatch.setenv("EDCFC_STATE_DIR", str(clean_env / "state"))
    assert config.state_dir(os.environ) == clean_env / "state"

    monkeypatch.setenv("EDCFC_STATE_DIR", "")
    assert config.state_dir(os.environ) == (
        clean_env / "edcopilot" / "User custom files"
    )

    assert config.AUTO_COMMIT_ENV_NAME == "EDCFC_AUTO_COMMIT"
    for env in (
        {},
        {"EDCFC_AUTO_COMMIT": ""},
        {"EDCFC_AUTO_COMMIT": "   "},
        {"EDCFC_AUTO_COMMIT": "true"},
        {"EDCFC_AUTO_COMMIT": "TRUE"},
        {"EDCFC_AUTO_COMMIT": "yes"},
        {"EDCFC_AUTO_COMMIT": "YES"},
        {"EDCFC_AUTO_COMMIT": "1"},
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
        assert config.auto_commit({"EDCFC_AUTO_COMMIT": value}) is False, value


def test_commander_name_reads_config_and_ignores_corrupt(clean_env, monkeypatch):
    """[commander].name is stripped; missing/blank/corrupt gives None."""
    config_path = clean_env / "edcopilot-customization-generator.toml"
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(clean_env))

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

    # Corrupt TOML.
    config_path.write_text("not [ valid toml", encoding="utf-8")
    assert config.commander_name(os.environ) is None

    # Invalid UTF-8.
    config_path.write_bytes(b"\xff\xfe[commander]\nname = 'x'\n")
    assert config.commander_name(os.environ) is None


def test_journal_dir_resolution_order_and_default(clean_env, monkeypatch):
    """EDCFC > EDCPH > EDCG > USERPROFILE default > Path.home; empty ignored."""
    assert config.JOURNAL_DIR_ENV_NAMES == (
        "EDCFC_JOURNAL_DIR",
        "EDCPH_JOURNAL_DIR",
        "EDCG_JOURNAL_DIR",
    )

    edcfc_journal = clean_env / "edcfc-journals"
    edcph_journal = clean_env / "edcph-journals"
    edcg_journal = clean_env / "edcg-journals"
    profile = clean_env / "profile"
    monkeypatch.setenv("USERPROFILE", str(profile))

    # Nothing configured: the Saved Games default under USERPROFILE.
    for name in ("EDCFC_JOURNAL_DIR", "EDCPH_JOURNAL_DIR", "EDCG_JOURNAL_DIR"):
        monkeypatch.delenv(name, raising=False)
    assert config.journal_dir(os.environ) == (
        profile / "Saved Games" / "Frontier Developments" / "Elite Dangerous"
    )

    # The sibling's fallback supplies the directory.
    monkeypatch.setenv("EDCG_JOURNAL_DIR", str(edcg_journal))
    assert config.journal_dir(os.environ) == edcg_journal

    # The canned-phrases sibling outranks EDCG.
    monkeypatch.setenv("EDCPH_JOURNAL_DIR", str(edcph_journal))
    assert config.journal_dir(os.environ) == edcph_journal

    # This skill's override wins over both siblings.
    monkeypatch.setenv("EDCFC_JOURNAL_DIR", str(edcfc_journal))
    assert config.journal_dir(os.environ) == edcfc_journal

    # Empty and whitespace-only values are unset and never shadow a fallback.
    monkeypatch.setenv("EDCFC_JOURNAL_DIR", "")
    assert config.journal_dir(os.environ) == edcph_journal
    monkeypatch.setenv("EDCFC_JOURNAL_DIR", "   ")
    assert config.journal_dir(os.environ) == edcph_journal
    monkeypatch.setenv("EDCPH_JOURNAL_DIR", "")
    assert config.journal_dir(os.environ) == edcg_journal
    monkeypatch.setenv("EDCPH_JOURNAL_DIR", "\t")
    assert config.journal_dir(os.environ) == edcg_journal
    monkeypatch.setenv("EDCG_JOURNAL_DIR", "")
    assert config.journal_dir(os.environ) == (
        profile / "Saved Games" / "Frontier Developments" / "Elite Dangerous"
    )
    monkeypatch.setenv("EDCG_JOURNAL_DIR", "   ")
    assert config.journal_dir(os.environ) == (
        profile / "Saved Games" / "Frontier Developments" / "Elite Dangerous"
    )

    # USERPROFILE unset (or empty/whitespace) falls back to Path.home().
    monkeypatch.delenv("USERPROFILE", raising=False)
    assert config.journal_dir(os.environ) == (
        Path.home() / "Saved Games" / "Frontier Developments" / "Elite Dangerous"
    )
    monkeypatch.setenv("USERPROFILE", "")
    assert config.journal_dir(os.environ) == (
        Path.home() / "Saved Games" / "Frontier Developments" / "Elite Dangerous"
    )
    monkeypatch.setenv("USERPROFILE", "   ")
    assert config.journal_dir(os.environ) == (
        Path.home() / "Saved Games" / "Frontier Developments" / "Elite Dangerous"
    )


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
