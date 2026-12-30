"""Personality profile discovery, slug validation and active-pointer state.

A profile is one JSON rules file at
``context/copilot-events/profiles/<slug>.json``; the active profile pointer is
``context/copilot-events/active.txt`` holding one slug line. Resolution
precedence is: the root ``--profile`` flag, then ``EDCPE_PROFILE``, then the
active pointer, then the sole existing profile when exactly one exists.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Mapping

from edcpe.common.config import (
    PROFILE_SLUG_RE,
    active_profile_path,
    profile_flag_value,
    profile_rules_path,
    profiles_dir_path,
)
from edcpe.state.rules import default_rules, save_rules


class ProfileError(Exception):
    """A refused profile operation, carrying an (message, fix) pair."""

    def __init__(self, message: str, fix: str):
        super().__init__(message)
        self.message = message
        self.fix = fix


def validate_slug(slug: str) -> str:
    """Return ``slug`` stripped, refusing anything outside the slug grammar."""
    stripped = slug.strip() if isinstance(slug, str) else slug
    if (
        not isinstance(stripped, str)
        or PROFILE_SLUG_RE.fullmatch(stripped) is None
    ):
        raise ProfileError(
            f"invalid profile slug {slug!r}",
            "use lowercase letters, digits and hyphens, e.g. grumpy-sailor",
        )
    return stripped


def list_profiles(env: Mapping[str, str]) -> list[str]:
    """Sorted valid profile slugs from ``*.json`` files in the profiles dir."""
    directory = profiles_dir_path(env)
    if not directory.is_dir():
        return []
    slugs: list[str] = []
    for entry in directory.iterdir():
        if not entry.is_file() or entry.suffix != ".json":
            continue
        if PROFILE_SLUG_RE.fullmatch(entry.stem):
            slugs.append(entry.stem)
    return sorted(slugs)


def read_active_profile(env: Mapping[str, str]) -> str | None:
    """The first line of the active pointer, stripped; None when missing/blank."""
    path = active_profile_path(env)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise ProfileError(
            f"corrupt active profile pointer {path}: {exc}",
            "fix the file or run: edcpe.py profile use <slug>",
        ) from exc
    lines = text.splitlines()
    value = lines[0].strip() if lines else ""
    if not value:
        return None
    if PROFILE_SLUG_RE.fullmatch(value) is None:
        raise ProfileError(
            f"corrupt active profile pointer {path}: invalid profile slug "
            f"{value!r}",
            "fix the file or run: edcpe.py profile use <slug>",
        )
    return value


def write_active_profile(env: Mapping[str, str], slug: str) -> Path:
    """Point the active profile at ``slug`` atomically (UTF-8 no BOM, LF)."""
    slug = validate_slug(slug)
    path = active_profile_path(env)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temporary = Path(temp_name)
    try:
        with os.fdopen(
            descriptor, "w", encoding="utf-8", newline="\n"
        ) as handle:
            handle.write(f"{slug}\n")
        os.replace(temporary, path)
    except BaseException:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return path


def resolve_profile(env: Mapping[str, str], flag: str | None = None) -> str:
    """Resolve the selected profile slug and confirm its rules file exists."""
    candidate: str | None = None
    if isinstance(flag, str) and flag.strip():
        candidate = flag
    else:
        env_value = profile_flag_value(env)
        if env_value is not None:
            candidate = env_value
        else:
            active = read_active_profile(env)
            if active is not None:
                candidate = active
            else:
                profiles = list_profiles(env)
                if len(profiles) == 1:
                    candidate = profiles[0]

    if candidate is None:
        raise ProfileError(
            "no active profile",
            "create one with: edcpe.py profile new <slug>, "
            "or pass --profile <slug>",
        )

    slug = validate_slug(candidate)
    if not profile_rules_path(env, slug).is_file():
        raise ProfileError(
            f"profile {slug!r} does not exist",
            f"create it with: edcpe.py profile new {slug}",
        )
    return slug


def new_profile(
    env: Mapping[str, str], slug: str, label: str | None = None
) -> Path:
    """Create ``<slug>.json`` from default rules; set active if none is set."""
    slug = validate_slug(slug)
    path = profile_rules_path(env, slug)
    if path.exists():
        raise ProfileError(
            f"profile {slug!r} already exists",
            "choose another slug or edit it with: "
            "edcpe.py --profile <slug> rules ...",
        )
    active = read_active_profile(env)
    rules = default_rules()
    if label is not None and label.strip():
        rules.label = label.strip()
    save_rules(path, rules)
    if active is None:
        write_active_profile(env, slug)
    return path


def use_profile(env: Mapping[str, str], slug: str) -> None:
    """Make the existing profile ``slug`` the active one."""
    slug = validate_slug(slug)
    if not profile_rules_path(env, slug).is_file():
        raise ProfileError(
            f"profile {slug!r} does not exist",
            f"create it with: edcpe.py profile new {slug}",
        )
    write_active_profile(env, slug)


def label_for(slug: str, rules) -> str:
    """The profile's display label, falling back to its slug when blank."""
    label = rules.label.strip() if isinstance(rules.label, str) else ""
    return label or slug
