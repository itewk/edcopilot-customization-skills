"""Runtime-repository git helpers for the space-chatter ``push`` command.

Thin adapter over :mod:`edcshared.runtime_git` binding this skill's tool
name and commit subjects. This skill is stdlib-only Python: no third-party
packages, no network. The push command deliberately invokes the ``git``
executable through the standard library's ``subprocess`` module (argument
lists only, never ``shell=True``) for three runtime-repository operations:
detecting a dirty tree (``git status``), committing the changed live custom
file (``git add`` and ``git commit``), and reading the new short hash
(``git rev-parse``). A failed staging or commit is rolled back by restoring
the previous live bytes and unstaging the live path with ``git reset`` (best
effort).

The "runtime repository" is the live custom file's own folder
(``<EDCoPilot root>/User custom files``) when that folder directly contains a
``.git`` entry (directory or worktree file); there is no parent-directory
search. These helpers never touch the content repository and never push to a
remote: the agent commits the content repository and pushes both
repositories' commits to their remotes after ``edcsc.py push``. Backups are
never staged or committed here.
"""

from __future__ import annotations

import subprocess  # noqa: F401 - kept resolvable for monkeypatching
from pathlib import Path

from edcshared.runtime_git import (
    _GIT_FIX,
    PushError,
    _detail,
    _relative_live_path,
    _run_git,
    dirty_entries,
    is_git_repo,
    unstage_live_file,
)
from edcshared.runtime_git import commit_live_file as _commit_live_file
from edcshared.runtime_git import ensure_clean as _ensure_clean
from edcshared.runtime_git import validate_co_author as _validate_co_author

# The runtime-repository commit subject for a deployed live custom file.
RUNTIME_COMMIT_SUBJECT = "feat: deploy space chatter custom file"

# The runtime-repository commit subject for a deployed station-events file.
EVENTS_RUNTIME_COMMIT_SUBJECT = "feat: deploy station events custom file"

_TOOL = "edcsc.py"


def ensure_clean(repo_root: Path) -> None:
    """Refuse with :class:`PushError` when the runtime tree has any changes."""
    _ensure_clean(repo_root, tool=_TOOL)


def validate_co_author(co_author: str | None, repo_root: Path) -> str:
    """Return the single-line ``Co-authored-by`` trailer value or refuse."""
    return _validate_co_author(co_author, repo_root, tool=_TOOL)


def commit_live_file(
    repo_root: Path,
    live_path: Path,
    co_author: str,
    subject: str = RUNTIME_COMMIT_SUBJECT,
) -> str:
    """Stage and commit only ``live_path`` in the runtime repo; return the hash."""
    return _commit_live_file(
        repo_root,
        live_path,
        co_author,
        subject,
        tool=_TOOL,
    )
