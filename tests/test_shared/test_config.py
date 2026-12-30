from pathlib import Path

import pytest

from edcshared.config import (
    CUSTOM_FILES_DIR_NAME,
    DEFAULT_EDCOPILOT_ROOT,
    auto_commit,
    commander_name,
    configured_edcopilot_root,
    content_root,
    content_root_source,
    custom_files_dir,
    edcopilot_root,
    edcopilot_root_source,
    env_value,
    first_env,
    first_env_value,
    journal_dir,
    load_config,
    probe_writable,
    state_dir,
)


class Boom(Exception):
    pass


def test_env_value_case_insensitive_empty_unset():
    assert env_value({"edcph_x": "v"}, "EDCPH_X") == "v"
    assert env_value({"X": ""}, "X") is None
    assert first_env({"B": "2"}, ("A", "B")) == ("B", "2")
    assert first_env({}, ("A", "B")) is None
    assert first_env_value({"B": "2"}, ("A", "B")) == "2"
    assert first_env_value({"A": ""}, ("A", "B")) is None


def test_content_root_env_or_cwd(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert content_root({}, ("EDCX_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")) == Path.cwd()
    assert content_root_source({}, ("EDCX_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")) == "default"
    assert content_root({"EDCG_CONTENT_DEFINITIONS_ROOT": str(tmp_path / "x")}, ("EDCX_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")) == tmp_path / "x"
    assert content_root_source({"EDCG_CONTENT_DEFINITIONS_ROOT": str(tmp_path / "x")}, ("EDCX_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")) == "EDCG_CONTENT_DEFINITIONS_ROOT"


def test_state_dir_and_auto_commit_matrix(tmp_path):
    assert state_dir({}, env_name="EDCX_STATE_DIR", default_dir=tmp_path) == tmp_path
    assert state_dir({"EDCX_STATE_DIR": str(tmp_path / "s")}, env_name="EDCX_STATE_DIR", default_dir=tmp_path) == tmp_path / "s"
    for value, expected in (("false", False), ("0", False), ("NO", False), ("off", False), ("", True), ("true", True), ("   ", True)):
        assert auto_commit({"EDCX_AUTO_COMMIT": value}, env_name="EDCX_AUTO_COMMIT") is expected


def test_journal_dir_strip_mode_differs(monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    default = tmp_path / "home" / "Saved Games" / "Frontier Developments" / "Elite Dangerous"
    assert journal_dir({"EDCFC_JOURNAL_DIR": "   "}, env_names=("EDCFC_JOURNAL_DIR",), strip_values=True) == default
    assert journal_dir({"EDCPH_JOURNAL_DIR": "  "}, env_names=("EDCPH_JOURNAL_DIR",), strip_values=False) == Path("  ")


def test_probe_writable_error_class_and_messages(tmp_path):
    with pytest.raises(Boom) as missing:
        probe_writable(tmp_path / "nope", prefix=".p_", error_cls=Boom)
    assert "does not exist or is not a directory" in str(missing.value)
    assert probe_writable(tmp_path, prefix=".p_", error_cls=Boom) is None
    assert list(tmp_path.iterdir()) == []


def test_custom_files_dir_default_and_override(tmp_path):
    assert CUSTOM_FILES_DIR_NAME == "User custom files"
    assert DEFAULT_EDCOPILOT_ROOT == Path("C:/EDCoPilot")
    assert custom_files_dir(tmp_path) == tmp_path / "User custom files"
    assert custom_files_dir(tmp_path, "Other") == tmp_path / "Other"


def test_load_config_valid_missing_corrupt_and_undecodable(tmp_path):
    path = tmp_path / "config.toml"
    assert load_config(path) == {}
    path.write_text('[commander]\nname = "CMDR"\n', encoding="utf-8")
    assert load_config(path) == {"commander": {"name": "CMDR"}}
    path.write_text("not [ valid toml", encoding="utf-8")
    assert load_config(path) == {}
    path.write_bytes(b"\xff\xfe[commander]\nname = 'x'\n")
    assert load_config(path) == {}


def test_configured_edcopilot_root_resolves_relative_and_ignores_invalid(tmp_path):
    content = tmp_path / "content"
    content.mkdir()
    config_path = content / "config.toml"
    env = {"EDCX_CONTENT_ROOT": str(content)}

    assert configured_edcopilot_root(
        env,
        content_root_fn=lambda e: content_root(e, ("EDCX_CONTENT_ROOT",)),
        load_config_fn=lambda e: load_config(config_path),
    ) is None

    config_path.write_text('[roots]\nedcopilot = "D:/Game/EDCoPilot"\n', encoding="utf-8")
    assert configured_edcopilot_root(
        env,
        content_root_fn=lambda e: content_root(e, ("EDCX_CONTENT_ROOT",)),
        load_config_fn=lambda e: load_config(config_path),
    ) == Path("D:/Game/EDCoPilot")

    config_path.write_text('[roots]\nedcopilot = "game/EDCoPilot"\n', encoding="utf-8")
    assert configured_edcopilot_root(
        env,
        content_root_fn=lambda e: content_root(e, ("EDCX_CONTENT_ROOT",)),
        load_config_fn=lambda e: load_config(config_path),
    ) == content / "game" / "EDCoPilot"

    config_path.write_text("[roots]\nedcopilot = 123\n", encoding="utf-8")
    assert configured_edcopilot_root(
        env,
        content_root_fn=lambda e: content_root(e, ("EDCX_CONTENT_ROOT",)),
        load_config_fn=lambda e: load_config(config_path),
    ) is None

    config_path.write_text('[roots]\nedcopilot = "   "\n', encoding="utf-8")
    assert configured_edcopilot_root(
        env,
        content_root_fn=lambda e: content_root(e, ("EDCX_CONTENT_ROOT",)),
        load_config_fn=lambda e: load_config(config_path),
    ) is None


def test_edcopilot_root_env_configured_default_and_source(tmp_path):
    default_root = Path("C:/EDCoPilot")
    names = ("EDCX_EDCOPILOT_ROOT", "EDCG_EDCOPILOT_ROOT")
    configured = tmp_path / "configured"

    assert edcopilot_root({}, env_names=names, default_root=default_root) == default_root
    assert edcopilot_root_source({}, env_names=names) == "default"

    env = {"EDCG_EDCOPILOT_ROOT": str(tmp_path / "env")}
    assert edcopilot_root(env, env_names=names, default_root=default_root, configured_root_fn=lambda e: configured) == tmp_path / "env"
    assert edcopilot_root_source(env, env_names=names, configured_root_fn=lambda e: configured) == "EDCG_EDCOPILOT_ROOT"

    assert edcopilot_root({}, env_names=names, default_root=default_root, configured_root_fn=lambda e: configured) == configured
    assert edcopilot_root_source({}, env_names=names, configured_root_fn=lambda e: configured) == "config"

    # configured_root_fn=None never consults config (edcph behaviour).
    assert edcopilot_root({}, env_names=names, default_root=default_root, configured_root_fn=None) == default_root
    assert edcopilot_root_source({}, env_names=names, configured_root_fn=None) == "default"


def test_commander_name_reads_stripped_or_none(tmp_path):
    config_path = tmp_path / "config.toml"
    load = lambda env: load_config(config_path)

    assert commander_name({}, load_config_fn=load) is None
    config_path.write_text('[commander]\nname = "  CMDR Example  "\n', encoding="utf-8")
    assert commander_name({}, load_config_fn=load) == "CMDR Example"
    config_path.write_text('[commander]\nname = "   "\n', encoding="utf-8")
    assert commander_name({}, load_config_fn=load) is None
    config_path.write_text("[commander]\nname = 42\n", encoding="utf-8")
    assert commander_name({}, load_config_fn=load) is None
    config_path.write_text("not [ valid toml", encoding="utf-8")
    assert commander_name({}, load_config_fn=load) is None
