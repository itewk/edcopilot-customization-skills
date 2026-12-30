"""Environment and path resolution for the fleet-carrier-chatter skill.

Everything here is stdlib only: each resolver maps an environment mapping to a
path. Most resolvers never touch the filesystem: the two deliberate
exceptions are :func:`probe_writable` (the writability probe, mirroring the
sibling skills' ``common/config.py``) and the content repository's config file
read behind :func:`edcopilot_root` and :func:`commander_name` (a missing,
corrupt or mistyped config is ignored, never an exception). Call sites pass
``os.environ``.
"""

from __future__ import annotations

import os
import tempfile
import tomllib
from pathlib import Path
from typing import Mapping

from edcshared import config as _shared

SKILL_NAME = "edcopilot-fleet-carrier-chatter"

# EDCoPilot's root, in priority order: this skill's own override, then the
# sibling skill's, then the content repo's config file, then the conventional
# install location.
EDCOPILOT_ROOT_ENV_NAMES = ("EDCFC_EDCOPILOT_ROOT", "EDCG_EDCOPILOT_ROOT")
DEFAULT_EDCOPILOT_ROOT = Path("C:/EDCoPilot")

# Journal directory overrides, same priority pattern. Elite Dangerous writes
# the journals read by the carrier service scanner; journals are read-only.
JOURNAL_DIR_ENV_NAMES = ("EDCFC_JOURNAL_DIR", "EDCPH_JOURNAL_DIR", "EDCG_JOURNAL_DIR")

# The content root's override chain, same priority pattern. The sibling skill
# (edcopilot-system-content) treats the same directory as its source of truth,
# so the rules file can live in a Context repo and be versioned with the
# system dossiers. The last fallback is the process working directory.
CONTENT_ROOT_ENV_NAMES = ("EDCFC_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")

# The content repository's shared generator config file.
CONFIG_FILE_NAME = "edcopilot-customization-generator.toml"

CUSTOM_FILES_DIR_NAME = "User custom files"

# The v2 layout, mirroring the sibling skills: authored sources live under
# ``context/``, deployed artifacts under ``generated/<destination>/``. The
# destination folder's name *is* the live file's basename, so the
# family-to-destination mapping stays structural.
CONTEXT_DIR_FRAGMENT = "context/fleet-carrier-events"
GENERATED_DIR_NAME = "generated"
DESTINATION_DIR_NAME = "EdCoPilot.SpeechExtensions.Custom"
FAMILY_FILE_NAME = "Fleet-Carrier-Events.txt"

RULES_FILE_NAME = "edcopilot-fleet-carrier-chatter.rules.json"

SPEECH_EXTENSIONS_LIVE_FILE_NAME = "EDCoPilot.SpeechExtensions.Custom.txt"
SPEECH_EXTENSIONS_MASTER_FILE_NAME = "EDCoPilot.SpeechExtensions.txt"

# Gates the runtime-repository commit in ``push`` when the live custom file's
# folder is a git repository: absent/blank keeps it on; false/0/no/off (case-
# insensitive, surrounding whitespace ignored) turns it off; anything else
# keeps it on.
AUTO_COMMIT_ENV_NAME = "EDCFC_AUTO_COMMIT"
_AUTO_COMMIT_FALSE_TOKENS = frozenset({"false", "0", "no", "off"})


class ContentRootError(Exception):
    """Raised when the content root cannot be resolved or used."""


# Prefix for the temporary file that proves the content root accepts writes.
_PROBE_PREFIX = ".edcfc_probe_"


def env_value(env: Mapping[str, str], name: str) -> str | None:
    """Case-insensitive environment lookup; ``""`` is treated as unset.

    Mirrors the sibling skills' config helpers: an empty value is as good as
    an absent one, so a stray ``set FOO=`` never shadows a fallback.
    """
    return _shared.env_value(env, name)


def _first_env(env: Mapping[str, str], names: tuple[str, ...]) -> tuple[str, str] | None:
    """The first of ``names`` the environment supplies, with its name."""
    return _shared.first_env(env, names)


def content_root(env: Mapping[str, str]) -> Path:
    """The content root: EDCFC_CONTENT_ROOT, then
    EDCG_CONTENT_DEFINITIONS_ROOT, then the process working directory.

    This is the sibling skill's source-of-truth folder — the directory a
    Context repo points at — so the rules file can be versioned alongside the
    system dossiers.
    """
    return _shared.content_root(env, CONTENT_ROOT_ENV_NAMES)


def content_root_source(env: Mapping[str, str]) -> str:
    """Which source supplied :func:`content_root`: an env name or ``"default"``."""
    return _shared.content_root_source(env, CONTENT_ROOT_ENV_NAMES)


def config_file_path(env: Mapping[str, str]) -> Path:
    """The content repository's shared generator config file."""
    return content_root(env) / CONFIG_FILE_NAME


def _load_config(env: Mapping[str, str]) -> dict:
    """Parse the content repo's config file; faults read as an empty config.

    A missing, unreadable, undecodable or corrupt file, or a file whose top
    level is not a TOML table, is ignored rather than raised: every consumer
    here has a documented fallback (the default root, or ``None`` for the
    commander name).
    """
    return _shared.load_config(config_file_path(env))


def _configured_edcopilot_root(env: Mapping[str, str]) -> Path | None:
    """The config file's ``[roots].edcopilot`` as a path, or None when unusable.

    A relative value resolves against the content root, mirroring the sibling
    skill's stored-path handling; a blank or non-string value is ignored.
    """
    return _shared.configured_edcopilot_root(
        env, content_root_fn=content_root, load_config_fn=_load_config
    )


def edcopilot_root(env: Mapping[str, str]) -> Path:
    """EDCoPilot's root: the env chain, then the content config's
    ``[roots].edcopilot``, then ``C:/EDCoPilot``."""
    return _shared.edcopilot_root(
        env,
        env_names=EDCOPILOT_ROOT_ENV_NAMES,
        default_root=DEFAULT_EDCOPILOT_ROOT,
        configured_root_fn=_configured_edcopilot_root,
    )


def edcopilot_root_source(env: Mapping[str, str]) -> str:
    """Which source supplied :func:`edcopilot_root`: an env name, ``"config"``
    or ``"default"``."""
    return _shared.edcopilot_root_source(
        env,
        env_names=EDCOPILOT_ROOT_ENV_NAMES,
        configured_root_fn=_configured_edcopilot_root,
    )


def custom_files_dir(env: Mapping[str, str]) -> Path:
    """EDCoPilot's "User custom files" folder, a child of its root."""
    return _shared.custom_files_dir(edcopilot_root(env), CUSTOM_FILES_DIR_NAME)


def journal_dir(env: Mapping[str, str]) -> Path:
    """Elite Dangerous's journal directory: the override chain, then the
    ``%USERPROFILE%\\Saved Games\\Frontier Developments\\Elite Dangerous``
    default (``Path.home()`` when ``USERPROFILE`` is unset or empty)."""
    return _shared.journal_dir(
        env, env_names=JOURNAL_DIR_ENV_NAMES, strip_values=True
    )


def state_dir(env: Mapping[str, str]) -> Path:
    """Where this skill keeps its backups: EDCFC_STATE_DIR, or beside the
    custom file by default."""
    return _shared.state_dir(
        env, env_name="EDCFC_STATE_DIR", default_dir=custom_files_dir(env)
    )


def auto_commit(env: Mapping[str, str]) -> bool:
    """Whether ``push`` may commit a git-backed runtime repository.

    ``EDCFC_AUTO_COMMIT`` is on by default: absent or blank is true, and the
    stripped lower-cased values ``false``, ``0``, ``no`` and ``off`` are
    false; every other value (including unrecognised text) is true.
    """
    return _shared.auto_commit(env, env_name=AUTO_COMMIT_ENV_NAME)


def rules_file_path(env: Mapping[str, str]) -> Path:
    """The fleet-carrier-chatter rules file inside
    ``context/fleet-carrier-events/``."""
    return content_root(env) / CONTEXT_DIR_FRAGMENT / RULES_FILE_NAME


def family_file_path(env: Mapping[str, str]) -> Path:
    """The generated family file: ``<content_root>/generated/
    EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt``.

    The deployable artifact, not EDCoPilot's live file (that stays
    :func:`speech_extensions_custom_file_path`'s answer).
    """
    return (
        content_root(env)
        / GENERATED_DIR_NAME
        / DESTINATION_DIR_NAME
        / FAMILY_FILE_NAME
    )


def generated_readme_path(env: Mapping[str, str]) -> Path:
    """The shared generated/README.md template copy in the content root."""
    return content_root(env) / GENERATED_DIR_NAME / "README.md"


def speech_extensions_custom_file_path(env: Mapping[str, str]) -> Path:
    """EDCoPilot's live SpeechExtensions custom file."""
    return custom_files_dir(env) / SPEECH_EXTENSIONS_LIVE_FILE_NAME


def speech_extensions_master_file_path(env: Mapping[str, str]) -> Path:
    """EDCoPilot's shipped master SpeechExtensions file, under ``working``."""
    return edcopilot_root(env) / "working" / SPEECH_EXTENSIONS_MASTER_FILE_NAME


def commander_name(env: Mapping[str, str]) -> str | None:
    """The content repo's ``[commander].name``, stripped, or None when unset.

    An absent, blank, mistyped or corrupt config is reported as missing, never
    invented, and never an exception.
    """
    return _shared.commander_name(env, load_config_fn=_load_config)


def probe_writable(directory: Path) -> None:
    """Raise :class:`ContentRootError` unless ``directory`` accepts a new file.

    Mirrors the sibling skills' ``probe_writable``: the probe name comes from
    ``tempfile.mkstemp``, so it can never collide with, and therefore never
    overwrite or trip over, an existing file. Creating and writing the probe
    is the writability test; removing it afterwards is best-effort cleanup,
    because a probe briefly locked by an antivirus scanner or a sync client
    says nothing about whether the root accepts writes.
    """
    _shared.probe_writable(
        directory, prefix=_PROBE_PREFIX, error_cls=ContentRootError
    )
