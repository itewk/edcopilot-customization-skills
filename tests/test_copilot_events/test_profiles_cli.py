"""Hermetic tests for the ``edcpe profile ...`` CLI commands.

Every test pins ``EDCPE_CONTENT_ROOT`` to ``tmp_path`` so profiles land in
``<tmp_path>/context/copilot-events/``, never touching a real content repo.
"""

from __future__ import annotations

import json
import os

from edcpe import cli
from edcpe.common import config
from edcpe.state.profiles import read_active_profile
from edcpe.state.rules import default_rules


def pinned_state(clean_env, monkeypatch):
    """Point EDCPE_CONTENT_ROOT at tmp_path and return it."""
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))
    return clean_env


def assert_refused(captured, fragment: str | None = None) -> None:
    """A refusal: empty stdout, an error:/fix: pair on stderr."""
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert any(line.startswith("error:") for line in lines)
    assert any(line.startswith("fix:") for line in lines)
    if fragment is not None:
        assert fragment in captured.err


def test_profile_new_creates_defaults_label_and_sets_active(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)

    assert (
        cli.main(
            ["profile", "new", "grumpy-sailor", "--label", "Grumpy Sailor"]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == "edcpe: created profile: grumpy-sailor\n"
    assert captured.err == ""

    env = os.environ
    path = config.profile_rules_path(env, "grumpy-sailor")
    assert path == (
        clean_env
        / "context"
        / "copilot-events"
        / "profiles"
        / "grumpy-sailor.json"
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    expected = default_rules().to_dict()
    expected["label"] = "Grumpy Sailor"
    assert data == expected
    assert config.active_profile_path(env).read_bytes() == b"grumpy-sailor\n"
    assert read_active_profile(env) == "grumpy-sailor"


def test_profile_new_duplicate_and_invalid_slug_refused(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)
    assert cli.main(["profile", "new", "grumpy-sailor"]) == 0
    capsys.readouterr()

    assert cli.main(["profile", "new", "grumpy-sailor"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "already exists")

    assert cli.main(["profile", "new", "Bad"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "invalid profile slug")


def test_profile_list_marks_active_and_shows_labels(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["profile", "list"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcpe: no profiles\n"
    assert captured.err == ""

    assert (
        cli.main(
            ["profile", "new", "grumpy-sailor", "--label", "Grumpy Sailor"]
        )
        == 0
    )
    capsys.readouterr()
    assert cli.main(["profile", "new", "calm-edie", "--label", "Calm Edie"]) == 0
    capsys.readouterr()
    # Creating a second profile leaves the active pointer alone.
    assert read_active_profile(os.environ) == "grumpy-sailor"

    assert cli.main(["profile", "list"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.splitlines() == [
        "  calm-edie - Calm Edie",
        "* grumpy-sailor - Grumpy Sailor",
    ]


def test_profile_use_updates_active_and_refuses_missing_and_invalid(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)
    assert cli.main(["profile", "new", "grumpy-sailor"]) == 0
    capsys.readouterr()
    assert cli.main(["profile", "new", "calm-edie"]) == 0
    capsys.readouterr()

    assert cli.main(["profile", "use", "calm-edie"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "edcpe: active profile: calm-edie\n"
    assert captured.err == ""
    assert config.active_profile_path(os.environ).read_bytes() == b"calm-edie\n"

    assert cli.main(["profile", "use", "missing"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "does not exist")

    assert cli.main(["profile", "use", "Bad"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "invalid profile slug")

    # The failed attempts left the pointer untouched.
    assert read_active_profile(os.environ) == "calm-edie"


def test_profile_flag_and_env_select_other_profile_without_moving_pointer(
    clean_env, monkeypatch, capsys
):
    pinned_state(clean_env, monkeypatch)
    assert (
        cli.main(
            ["profile", "new", "grumpy-sailor", "--label", "Grumpy Sailor"]
        )
        == 0
    )
    capsys.readouterr()
    assert cli.main(["profile", "new", "calm-edie", "--label", "Calm Edie"]) == 0
    capsys.readouterr()

    assert cli.main(["--profile", "calm-edie", "rules", "show"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out)["label"] == "Calm Edie"
    assert read_active_profile(os.environ) == "grumpy-sailor"

    monkeypatch.setenv("EDCPE_PROFILE", "calm-edie")
    assert cli.main(["rules", "show"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out)["label"] == "Calm Edie"
    assert read_active_profile(os.environ) == "grumpy-sailor"


def test_rules_show_without_profiles_refuses(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "show"]) == 1
    captured = capsys.readouterr()
    assert_refused(captured, "no active profile")


def test_corrupt_active_pointer_refuses(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)
    assert cli.main(["profile", "new", "grumpy-sailor"]) == 0
    capsys.readouterr()
    config.active_profile_path(os.environ).write_text(
        "Bad\n", encoding="utf-8"
    )

    for argv in (["rules", "show"], ["profile", "list"]):
        assert cli.main(argv) == 1
        captured = capsys.readouterr()
        assert_refused(captured, "corrupt active profile pointer")
