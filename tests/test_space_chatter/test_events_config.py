"""Hermetic tests for the station-events config path resolvers."""

from __future__ import annotations

import os

from edcsc.common import config


def test_events_rules_file_path_is_under_context_station_events(
    clean_env, monkeypatch
):
    content = clean_env / "content"
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content))

    assert config.events_dir(os.environ) == content / "context" / "station-events"
    assert config.events_rules_file_path(os.environ) == (
        content
        / "context"
        / "station-events"
        / "edcopilot-space-station-chatter.events.rules.json"
    )


def test_events_family_file_path_uses_speech_extensions_destination(
    clean_env, monkeypatch
):
    content = clean_env / "content"
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content))

    assert config.events_family_file_path(os.environ) == (
        content
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "Station-Events.txt"
    )


def test_speech_extensions_custom_file_path_under_user_custom_files(
    clean_env, monkeypatch
):
    root = clean_env / "edcopilot"
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(root))

    assert config.speech_extensions_custom_file_path(os.environ) == (
        root / "User custom files" / "EDCoPilot.SpeechExtensions.Custom.txt"
    )


def test_speech_extensions_master_file_path_under_working(clean_env, monkeypatch):
    root = clean_env / "edcopilot"
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(root))

    assert config.speech_extensions_master_file_path(os.environ) == (
        root / "working" / "EDCoPilot.SpeechExtensions.txt"
    )


def test_existing_space_chatter_paths_are_unchanged(clean_env, monkeypatch):
    root = clean_env / "edcopilot"
    content = clean_env / "content"
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(root))
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content))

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
    assert config.custom_file_path(os.environ) == (
        root / "User custom files" / "EDCoPilot.SpaceChatter.Custom.txt"
    )
    assert config.master_file_path(os.environ) == (
        root / "working" / "EDCoPilot.SpaceChatter.txt"
    )
