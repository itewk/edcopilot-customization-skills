"""Hermetic tests for profile discovery, slug validation and active pointer."""

from __future__ import annotations

import json
import os

import pytest

from edcpe.common import config
from edcpe.state.profiles import (
    ProfileError,
    label_for,
    list_profiles,
    new_profile,
    read_active_profile,
    resolve_profile,
    use_profile,
    validate_slug,
    write_active_profile,
)
from edcpe.state.rules import default_rules


def _write_profile_file(env, slug: str, label: str = "") -> None:
    path = config.profile_rules_path(env, slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"label": label}, indent=2) + "\n", encoding="utf-8"
    )


def test_validate_slug_accepts_and_rejects():
    assert validate_slug("a") == "a"
    assert validate_slug("grumpy-sailor") == "grumpy-sailor"
    assert validate_slug("a1-b2") == "a1-b2"
    assert validate_slug("  padded  ") == "padded"

    for bad in ("Bad", "a_b", "-a", "a-", "", "   ", "a" * 49, "a b"):
        with pytest.raises(ProfileError) as raised:
            validate_slug(bad)
        assert raised.value.message == f"invalid profile slug {bad!r}"
        assert raised.value.fix == (
            "use lowercase letters, digits and hyphens, e.g. grumpy-sailor"
        )


def test_list_profiles_sorted_ignores_non_json_and_invalid(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))
    profiles = config.profiles_dir_path(os.environ)
    assert list_profiles(os.environ) == []

    profiles.mkdir(parents=True)
    (profiles / "zeta.json").write_text("{}\n", encoding="utf-8")
    (profiles / "alpha.json").write_text("{}\n", encoding="utf-8")
    (profiles / "Bad.json").write_text("{}\n", encoding="utf-8")
    (profiles / "notes.txt").write_text("x", encoding="utf-8")
    (profiles / "subdir.json").mkdir()

    assert list_profiles(os.environ) == ["alpha", "zeta"]


def test_read_active_profile_missing_blank_and_corrupt(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))
    active = config.active_profile_path(os.environ)

    assert read_active_profile(os.environ) is None

    active.parent.mkdir(parents=True)
    active.write_text("\n", encoding="utf-8")
    assert read_active_profile(os.environ) is None

    active.write_text("   \n", encoding="utf-8")
    assert read_active_profile(os.environ) is None

    active.write_text("  grumpy-sailor  \nextra\n", encoding="utf-8")
    assert read_active_profile(os.environ) == "grumpy-sailor"

    active.write_text("Bad\n", encoding="utf-8")
    with pytest.raises(ProfileError) as raised:
        read_active_profile(os.environ)
    assert raised.value.message.startswith(
        f"corrupt active profile pointer {active}:"
    )
    assert raised.value.fix == (
        "fix the file or run: edcpe.py profile use <slug>"
    )


def test_write_active_profile_lf_no_bom_and_returns_path(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))

    path = write_active_profile(os.environ, "grumpy-sailor")

    assert path == config.active_profile_path(os.environ)
    assert path.read_bytes() == b"grumpy-sailor\n"

    with pytest.raises(ProfileError):
        write_active_profile(os.environ, "Bad")


def test_resolve_profile_precedence(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))

    # No profiles at all: refuse.
    with pytest.raises(ProfileError) as raised:
        resolve_profile(os.environ)
    assert raised.value.message == "no active profile"
    assert raised.value.fix == (
        "create one with: edcpe.py profile new <slug>, "
        "or pass --profile <slug>"
    )

    # Sole profile fallback when nothing else is set.
    _write_profile_file(os.environ, "alpha")
    assert resolve_profile(os.environ) == "alpha"

    # No active pointer and multiple profiles: refuse.
    _write_profile_file(os.environ, "beta")
    with pytest.raises(ProfileError) as raised:
        resolve_profile(os.environ)
    assert raised.value.message == "no active profile"

    # Active pointer resolves the multiple-profile ambiguity.
    write_active_profile(os.environ, "alpha")
    assert resolve_profile(os.environ) == "alpha"

    # Env override wins over the active pointer.
    _write_profile_file(os.environ, "gamma")
    monkeypatch.setenv("EDCPE_PROFILE", " beta ")
    assert resolve_profile(os.environ) == "beta"

    # Flag override wins over env; blank flag falls through to env.
    assert resolve_profile(os.environ, "gamma") == "gamma"
    assert resolve_profile(os.environ, "  beta  ") == "beta"
    assert resolve_profile(os.environ, "   ") == "beta"


def test_resolve_profile_refuses_missing_selected_slug(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))
    _write_profile_file(os.environ, "exists")

    with pytest.raises(ProfileError) as raised:
        resolve_profile(os.environ, "missing")
    assert raised.value.message == "profile 'missing' does not exist"
    assert raised.value.fix == (
        "create it with: edcpe.py profile new missing"
    )

    # Multiple profiles with no pointer refuses "no active profile".
    _write_profile_file(os.environ, "second")
    with pytest.raises(ProfileError) as raised:
        resolve_profile(os.environ)
    assert raised.value.message == "no active profile"


def test_new_profile_writes_defaults_sets_active_only_when_unset(
    clean_env, monkeypatch
):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))

    path = new_profile(os.environ, "grumpy-sailor", label="Grumpy Sailor")

    assert path == config.profile_rules_path(os.environ, "grumpy-sailor")
    data = json.loads(path.read_text(encoding="utf-8"))
    expected = default_rules().to_dict()
    expected["label"] = "Grumpy Sailor"
    assert data == expected
    assert path.read_bytes().endswith(b"\n")
    assert not path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert read_active_profile(os.environ) == "grumpy-sailor"

    # Existing slug is refused.
    with pytest.raises(ProfileError) as raised:
        new_profile(os.environ, "grumpy-sailor")
    assert raised.value.message == "profile 'grumpy-sailor' already exists"
    assert raised.value.fix == (
        "choose another slug or edit it with: "
        "edcpe.py --profile <slug> rules ..."
    )

    # Blank label leaves the default "".
    path2 = new_profile(os.environ, "quiet")
    assert json.loads(path2.read_text(encoding="utf-8"))["label"] == ""
    # Active pointer is unchanged when one already exists.
    assert read_active_profile(os.environ) == "grumpy-sailor"

    with pytest.raises(ProfileError):
        new_profile(os.environ, "Bad")


def test_new_profile_refuses_corrupt_active_pointer_without_writing(
    clean_env, monkeypatch
):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))
    active = config.active_profile_path(os.environ)
    active.parent.mkdir(parents=True)
    active.write_text("Bad\n", encoding="utf-8")

    with pytest.raises(ProfileError) as raised:
        new_profile(os.environ, "fresh")

    assert raised.value.message.startswith(
        f"corrupt active profile pointer {active}:"
    )
    assert not config.profile_rules_path(os.environ, "fresh").exists()
    assert active.read_text(encoding="utf-8") == "Bad\n"


def test_use_profile_writes_active_and_refuses_missing(clean_env, monkeypatch):
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(clean_env))
    _write_profile_file(os.environ, "grumpy-sailor")

    use_profile(os.environ, "grumpy-sailor")

    assert read_active_profile(os.environ) == "grumpy-sailor"
    assert config.active_profile_path(os.environ).read_bytes() == (
        b"grumpy-sailor\n"
    )

    with pytest.raises(ProfileError) as raised:
        use_profile(os.environ, "missing")
    assert raised.value.message == "profile 'missing' does not exist"
    assert raised.value.fix == "create it with: edcpe.py profile new missing"

    with pytest.raises(ProfileError):
        use_profile(os.environ, "Bad")


def test_label_for_falls_back_to_slug():
    rules = default_rules()
    rules.label = "  Grumpy Drunk Sailor  "
    assert label_for("grumpy-sailor", rules) == "Grumpy Drunk Sailor"

    rules.label = "   "
    assert label_for("grumpy-sailor", rules) == "grumpy-sailor"
