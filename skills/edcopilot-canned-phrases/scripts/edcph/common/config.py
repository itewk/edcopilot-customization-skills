"""Environment and path resolution for the canned-phrases skill.

Everything here is stdlib only: each resolver maps an environment mapping to a
path and never touches the filesystem — existence checks belong to the caller
(``edcph doctor``). Two helpers are the deliberate exceptions, because only the
filesystem can answer their question: :func:`probe_writable` (the writability
probe, mirroring the sibling skill's ``edcg.common.config``) and
:func:`old_layout_dirs` (the v1-layout scan). Call sites pass ``os.environ``.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Mapping

# EDCoPilot's root, in priority order: this skill's own override, then the
# sibling skill's, then the conventional install location.
EDCOPILOT_ROOT_ENV_NAMES = ("EDCPH_EDCOPILOT_ROOT", "EDCG_EDCOPILOT_ROOT")
DEFAULT_EDCOPILOT_ROOT = Path("C:/EDCoPilot")

# Journal directory overrides, same priority pattern.
JOURNAL_DIR_ENV_NAMES = ("EDCPH_JOURNAL_DIR", "EDCG_JOURNAL_DIR")

# The content root's override chain, same priority pattern. The sibling skill
# (edcopilot-system-content) treats the same directory as its source of truth,
# so the rules file can live in a Context repo and be versioned with the
# system dossiers. The last fallback is the process working directory.
CONTENT_ROOT_ENV_NAMES = ("EDCPH_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")

CUSTOM_FILES_DIR_NAME = "User custom files"
CUSTOM_FILE_NAME = "EDCoPilot.SpeechExtensions.Custom.txt"
MASTER_FILE_NAME = "EDCoPilot.SpeechExtensions.txt"
RULES_FILE_NAME = "edcopilot-canned-phrases.rules.json"

# The v2 layout, mirroring ``edcg.common.layout``: authored sources live under
# ``context/``, deployed artifacts under ``generated/<destination>/``. The
# destination folder's name *is* the live file's basename, so the family-to-
# destination mapping stays structural rather than a naming convention.
CONTEXT_DIR_NAME = "context"
GENERATED_DIR_NAME = "generated"
DESTINATION_DIR_NAME = "EdCoPilot.SpeechExtensions.Custom"

# The generated family file edcph owns inside the destination folder.
NPC_PHRASES_FILE_NAME = "NPC-Phrases.txt"

# This skill's rules directory, as a path fragment under the content root:
# ``<content_root>/context/npc-phrases``. It is a fragment rather than a single
# name because the v2 layout nests the rules one level deeper than the v1
# top-level ``phrases/`` folder.
PHRASES_DIR_NAME = f"{CONTEXT_DIR_NAME}/npc-phrases"

# The v1 layout kept edcph's rules in a top-level ``phrases/`` and the sibling
# skill's designs in a top-level ``systems/``; either one marks an unmigrated
# content root (see :func:`old_layout_dirs`).
V1_LAYOUT_DIR_NAMES = ("phrases", "systems")


class ContentRootError(Exception):
    """Raised when the content root cannot be resolved or used."""


# Prefix for the temporary file that proves the content root accepts writes.
_PROBE_PREFIX = ".edcph_probe_"


def env_value(env: Mapping[str, str], name: str) -> str | None:
    """Case-insensitive environment lookup; ``""`` is treated as unset.

    Mirrors the sibling skill's ``edcg.common.config``: an empty value is as
    good as an absent one, so a stray ``set FOO=`` never shadows a fallback.
    """
    for key, value in env.items():
        if key.upper() == name.upper():
            return value or None
    return None


def _first_env_value(env: Mapping[str, str], names: tuple[str, ...]) -> str | None:
    """The first of ``names`` the environment supplies, in order."""
    for name in names:
        value = env_value(env, name)
        if value is not None:
            return value
    return None


def edcopilot_root(env: Mapping[str, str]) -> Path:
    """EDCoPilot's root: EDCPH_EDCOPILOT_ROOT, then EDCG_EDCOPILOT_ROOT,
    then ``C:/EDCoPilot``."""
    value = _first_env_value(env, EDCOPILOT_ROOT_ENV_NAMES)
    return Path(value) if value is not None else DEFAULT_EDCOPILOT_ROOT


def custom_files_dir(env: Mapping[str, str]) -> Path:
    """EDCoPilot's "User custom files" folder, a child of its root."""
    return edcopilot_root(env) / CUSTOM_FILES_DIR_NAME


def custom_file_path(env: Mapping[str, str]) -> Path:
    """The custom phrases file EDCoPilot loads on top of the master file."""
    return custom_files_dir(env) / CUSTOM_FILE_NAME


def master_file_path(env: Mapping[str, str]) -> Path:
    """EDCoPilot's master speech-extensions file, under its ``working`` folder."""
    return edcopilot_root(env) / "working" / MASTER_FILE_NAME


def journal_dir(env: Mapping[str, str]) -> Path:
    """Elite Dangerous's journal directory: the override chain, then the
    ``%USERPROFILE%\\Saved Games\\Frontier Developments\\Elite Dangerous``
    default."""
    value = _first_env_value(env, JOURNAL_DIR_ENV_NAMES)
    if value is not None:
        return Path(value)
    profile = env_value(env, "USERPROFILE")
    home = Path(profile) if profile is not None else Path.home()
    return home / "Saved Games" / "Frontier Developments" / "Elite Dangerous"


def state_dir(env: Mapping[str, str]) -> Path:
    """Where this skill keeps its backups: EDCPH_STATE_DIR, or beside the
    custom file by default. The rules file no longer lives here — it belongs
    to the content root (:func:`content_root`)."""
    value = env_value(env, "EDCPH_STATE_DIR")
    if value is not None:
        return Path(value)
    return custom_files_dir(env)


def content_root(env: Mapping[str, str]) -> Path:
    """The content root: EDCPH_CONTENT_ROOT, then
    EDCG_CONTENT_DEFINITIONS_ROOT, then the process working directory.

    This is the sibling skill's source-of-truth folder — the directory a
    Context repo points at — so the rules file can be versioned alongside
    the system dossiers.
    """
    value = _first_env_value(env, CONTENT_ROOT_ENV_NAMES)
    return Path(value) if value is not None else Path.cwd()


def phrases_dir(env: Mapping[str, str]) -> Path:
    """The directory holding this skill's rules inside the content root:
    ``<content_root>/context/npc-phrases``.

    Under the v2 layout the authored rules live under ``context/``, alongside
    the sibling skill's ``context/systems``; the v1 top-level ``phrases/``
    folder is detected by :func:`old_layout_dirs` and refused, never read.
    """
    return content_root(env) / PHRASES_DIR_NAME


def rules_file_path(env: Mapping[str, str]) -> Path:
    """The canned-phrases rules file inside the content root's
    ``context/npc-phrases/`` folder."""
    return phrases_dir(env) / RULES_FILE_NAME


def npc_phrases_path(env: Mapping[str, str]) -> Path:
    """The generated family file edcph authors into.

    ``<content_root>/generated/EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt``
    — the deployable artifact, not EDCoPilot's live file (that stays
    :func:`custom_file_path`'s answer). The destination folder's name is the
    live file's basename, so the mapping stays structural.
    """
    return (
        content_root(env)
        / GENERATED_DIR_NAME
        / DESTINATION_DIR_NAME
        / NPC_PHRASES_FILE_NAME
    )


def old_layout_dirs(env: Mapping[str, str]) -> list[Path]:
    """The v1-layout directories that exist under the content root.

    The pre-2.0 layout kept this skill's rules in a top-level ``phrases/`` and
    the sibling skill's designs in a top-level ``systems/``; either one marks
    an unmigrated content root, which the v2 commands refuse with migration
    hints rather than reading or migrating automatically. Empty when neither
    exists — the usual v2 state.
    """
    root = content_root(env)
    return [root / name for name in V1_LAYOUT_DIR_NAMES if (root / name).is_dir()]


def probe_writable(directory: Path) -> None:
    """Raise :class:`ContentRootError` unless ``directory`` accepts a new file.

    Mirrors the sibling skill's ``edcg.common.config._probe_writable``: the
    probe name comes from ``tempfile.mkstemp``, so it can never collide with,
    and therefore never overwrite or trip over, an existing file. Creating
    and writing the probe is the writability test; removing it afterwards is
    best-effort cleanup, because a probe briefly locked by an antivirus
    scanner or a sync client says nothing about whether the root accepts
    writes.
    """
    if not directory.is_dir():
        raise ContentRootError(
            f"Content root does not exist or is not a directory: {directory}"
        )
    try:
        descriptor, probe_name = tempfile.mkstemp(dir=directory, prefix=_PROBE_PREFIX)
    except OSError as exc:
        raise ContentRootError(f"Content root is not writable: {directory}") from exc

    probe = Path(probe_name)
    try:
        # mkstemp hands back an open descriptor; close it before writing so
        # the probe is not left open if the write itself fails.
        os.close(descriptor)
        probe.write_text("test", encoding="utf-8")
    except OSError as exc:
        raise ContentRootError(f"Content root is not writable: {directory}") from exc
    finally:
        try:
            probe.unlink(missing_ok=True)
        except OSError:
            # Cleanup failure is not a writability verdict: reporting it as
            # one would turn a transient lock into a false "unwritable" error.
            pass
