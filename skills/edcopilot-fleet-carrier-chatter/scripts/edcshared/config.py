"""Shared environment and path-resolution helpers for the speech-extension skills.

This package is stdlib-only Python: no third-party packages, no network. Most
helpers map an environment mapping to a path and never touch the filesystem;
the exceptions are :func:`load_config` (reads a TOML config file) and
:func:`probe_writable` (the content-root writability probe). Skill adapters
bind their own constant names and error classes by passing them in.
"""

from __future__ import annotations

import os
import tempfile
import tomllib
from pathlib import Path
from typing import Callable, Mapping

DEFAULT_EDCOPILOT_ROOT = Path("C:/EDCoPilot")
CUSTOM_FILES_DIR_NAME = "User custom files"


def env_value(env: Mapping[str, str], name: str) -> str | None:
    """Case-insensitive environment lookup; ``""`` is treated as unset.

    An empty value is as good as an absent one, so a stray ``set FOO=`` never
    shadows a fallback. Values are not stripped.
    """
    for key, value in env.items():
        if key.upper() == name.upper():
            return value or None
    return None


def first_env(
    env: Mapping[str, str], names: tuple[str, ...]
) -> tuple[str, str] | None:
    """The first of ``names`` the environment supplies, with its name."""
    for name in names:
        value = env_value(env, name)
        if value is not None:
            return name, value
    return None


def first_env_value(
    env: Mapping[str, str], names: tuple[str, ...]
) -> str | None:
    """The first of ``names`` the environment supplies, in order."""
    found = first_env(env, names)
    return found[1] if found is not None else None


def content_root(
    env: Mapping[str, str], names: tuple[str, ...]
) -> Path:
    """The content root: the first env value, else the current directory.

    ``Path.cwd()`` is read at call time, never cached at import time.
    """
    value = first_env_value(env, names)
    return Path(value) if value is not None else Path.cwd()


def content_root_source(
    env: Mapping[str, str], names: tuple[str, ...]
) -> str:
    """Which source supplied :func:`content_root`: an env name or ``"default"``."""
    found = first_env(env, names)
    return found[0] if found is not None else "default"


def load_config(path: Path) -> dict:
    """Parse a TOML config file; faults read as an empty config.

    A missing, unreadable, undecodable or corrupt file is ignored rather than
    raised: every consumer has a documented fallback.
    """
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return {}


def configured_edcopilot_root(
    env: Mapping[str, str],
    *,
    content_root_fn: Callable[[Mapping[str, str]], Path],
    load_config_fn: Callable[[Mapping[str, str]], dict],
) -> Path | None:
    """The config file's ``[roots].edcopilot`` as a path, or None when unusable.

    A relative value resolves against the content root; a blank or non-string
    value is ignored.
    """
    roots = load_config_fn(env).get("roots")
    if not isinstance(roots, dict):
        return None
    value = roots.get("edcopilot")
    if not isinstance(value, str) or not value.strip():
        return None
    candidate = Path(value.strip())
    if not candidate.is_absolute():
        candidate = content_root_fn(env) / candidate
    return candidate


def edcopilot_root(
    env: Mapping[str, str],
    *,
    env_names: tuple[str, ...],
    default_root: Path,
    configured_root_fn: Callable[[Mapping[str, str]], Path | None] | None = None,
) -> Path:
    """EDCoPilot's root: the env chain, then configured root, then default.

    ``configured_root_fn=None`` never consults a config file.
    """
    value = first_env_value(env, env_names)
    if value is not None:
        return Path(value)
    if configured_root_fn is not None:
        configured = configured_root_fn(env)
        if configured is not None:
            return configured
    return default_root


def edcopilot_root_source(
    env: Mapping[str, str],
    *,
    env_names: tuple[str, ...],
    configured_root_fn: Callable[[Mapping[str, str]], Path | None] | None = None,
) -> str:
    """Which source supplied :func:`edcopilot_root`: env name, ``"config"``
    or ``"default"``."""
    found = first_env(env, env_names)
    if found is not None:
        return found[0]
    if configured_root_fn is not None and configured_root_fn(env) is not None:
        return "config"
    return "default"


def custom_files_dir(
    root: Path, dir_name: str = CUSTOM_FILES_DIR_NAME
) -> Path:
    """EDCoPilot's "User custom files" folder, a child of its root."""
    return root / dir_name


def state_dir(
    env: Mapping[str, str], *, env_name: str, default_dir: Path
) -> Path:
    """Where a skill keeps its backups: the env override or the default."""
    value = env_value(env, env_name)
    if value is not None:
        return Path(value)
    return default_dir


def auto_commit(env: Mapping[str, str], *, env_name: str) -> bool:
    """Whether ``push`` may commit a git-backed runtime repository.

    On by default: absent or blank is true, and the stripped lower-cased
    values ``false``, ``0``, ``no`` and ``off`` are false; every other value
    (including unrecognised text) is true.
    """
    value = env_value(env, env_name)
    if value is None:
        return True
    return value.strip().lower() not in {"false", "0", "no", "off"}


def commander_name(
    env: Mapping[str, str],
    *,
    load_config_fn: Callable[[Mapping[str, str]], dict],
) -> str | None:
    """The content repo's ``[commander].name``, stripped, or None when unset.

    An absent, blank, mistyped or corrupt config is reported as missing, never
    invented, and never an exception.
    """
    commander = load_config_fn(env).get("commander")
    if not isinstance(commander, dict):
        return None
    value = commander.get("name")
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()


def journal_dir(
    env: Mapping[str, str],
    *,
    env_names: tuple[str, ...],
    strip_values: bool = False,
) -> Path:
    """Elite Dangerous's journal directory: the override chain, then the
    ``%USERPROFILE%\\Saved Games\\Frontier Developments\\Elite Dangerous``
    default (``Path.home()`` when ``USERPROFILE`` is unset).

    With ``strip_values=False`` the first non-empty env value is used
    unstripped and a whitespace-only value still counts. With
    ``strip_values=True`` whitespace-only env values are skipped and the
    chosen value is stripped, and ``USERPROFILE`` is used only when non-blank
    after stripping.
    """
    if strip_values:
        for name in env_names:
            value = env_value(env, name)
            if value is not None and value.strip():
                return Path(value.strip())
        profile = env_value(env, "USERPROFILE")
        home = (
            Path(profile.strip())
            if profile is not None and profile.strip()
            else Path.home()
        )
        return home / "Saved Games" / "Frontier Developments" / "Elite Dangerous"

    value = first_env_value(env, env_names)
    if value is not None:
        return Path(value)
    profile = env_value(env, "USERPROFILE")
    home = Path(profile) if profile is not None else Path.home()
    return home / "Saved Games" / "Frontier Developments" / "Elite Dangerous"


def probe_writable(
    directory: Path, *, prefix: str, error_cls: type[Exception]
) -> None:
    """Raise ``error_cls`` unless ``directory`` accepts a new file.

    The probe name comes from ``tempfile.mkstemp`` via module attribute access
    at call time, so it can never collide with, and therefore never overwrite
    or trip over, an existing file. Creating and writing the probe is the
    writability test; removing it afterwards is best-effort cleanup, because
    a probe briefly locked by an antivirus scanner or a sync client says
    nothing about whether the root accepts writes.
    """
    if not directory.is_dir():
        raise error_cls(
            f"Content root does not exist or is not a directory: {directory}"
        )
    try:
        descriptor, probe_name = tempfile.mkstemp(dir=directory, prefix=prefix)
    except OSError as exc:
        raise error_cls(f"Content root is not writable: {directory}") from exc

    probe = Path(probe_name)
    try:
        # mkstemp hands back an open descriptor; close it before writing so
        # the probe is not left open if the write itself fails.
        os.close(descriptor)
        probe.write_text("test", encoding="utf-8")
    except OSError as exc:
        raise error_cls(f"Content root is not writable: {directory}") from exc
    finally:
        try:
            probe.unlink(missing_ok=True)
        except OSError:
            # Cleanup failure is not a writability verdict: reporting it as
            # one would turn a transient lock into a false "unwritable" error.
            pass
