"""Runtime-repository git helpers for the space-chatter ``push`` command.

This skill is stdlib-only Python: no third-party packages, no network. The
push command deliberately invokes the ``git`` executable through the standard
library's ``subprocess`` module (argument lists only, never ``shell=True``)
for three runtime-repository operations: detecting a dirty tree
(``git status``), committing the changed live custom file (``git add`` and
``git commit``), and reading the new short hash (``git rev-parse``). A failed
staging or commit is rolled back by restoring the previous live bytes and
unstaging the live path with ``git reset`` (best effort).

The "runtime repository" is the live custom file's own folder
(``<EDCoPilot root>/User custom files``) when that folder directly contains a
``.git`` entry (directory or worktree file); there is no parent-directory
search. These helpers never touch the content repository and never push to a
remote: the agent commits the content repository and pushes both
repositories' commits to their remotes after ``edcsc.py push``. Backups are
never staged or committed here.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

# The runtime-repository commit subject for a deployed live custom file.
RUNTIME_COMMIT_SUBJECT = "feat: deploy space chatter custom file"

# The runtime-repository commit subject for a deployed station-events file.
EVENTS_RUNTIME_COMMIT_SUBJECT = "feat: deploy station events custom file"

# The fix hint when git itself cannot run or a status/commit step fails for a
# git-level reason.
_GIT_FIX = (
    "check that git is installed and on PATH and that git user.name and "
    "user.email are configured for the runtime repository, then push again"
)


class PushError(Exception):
    """A refused runtime-repository push, carrying an (error, fix) pair."""

    def __init__(self, error: str, fix: str):
        super().__init__(error)
        self.error = error
        self.fix = fix


def _run_git(repo_root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run ``git -C <repo_root> <args>`` without a shell; never raises OSError.

    A missing ``git`` executable or another launch failure becomes a
    :class:`PushError`, so callers get the same refusal shape as a non-zero
    git exit.
    """
    try:
        return subprocess.run(
            ["git", "-C", str(repo_root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as exc:
        raise PushError(
            f"cannot run git in {repo_root}: {exc}",
            _GIT_FIX,
        ) from exc


def _detail(result: subprocess.CompletedProcess[str]) -> str:
    """The git error detail: stderr, else stdout, else the exit status."""
    stderr = (result.stderr or "").strip()
    if stderr:
        return stderr
    stdout = (result.stdout or "").strip()
    if stdout:
        return stdout
    return f"git exited with code {result.returncode}"


def is_git_repo(path: Path) -> bool:
    """True iff ``path`` itself contains a ``.git`` entry (no parent search).

    A ``.git`` directory or a ``.git`` file (worktree/submodule style) both
    count; a subdirectory of a repository is not itself a runtime repository.
    """
    return (path / ".git").exists()


def dirty_entries(repo_root: Path) -> list[str]:
    """The non-empty lines of ``git status --porcelain --untracked-files=all``.

    An empty list means the runtime tree is clean. A git failure raises
    :class:`PushError` carrying the git stderr detail and a fix naming git
    availability and identity.
    """
    result = _run_git(
        repo_root, "status", "--porcelain", "--untracked-files=all"
    )
    if result.returncode != 0:
        raise PushError(
            f"cannot read the git status of the runtime repository "
            f"{repo_root}: {_detail(result)}",
            _GIT_FIX,
        )
    return [line for line in result.stdout.splitlines() if line.strip()]


def ensure_clean(repo_root: Path) -> None:
    """Refuse with :class:`PushError` when the runtime tree has any changes.

    The error names the repository and up to the first 5 status entries; the
    fix tells the user to commit, stash or remove those changes and push
    again, because push commits only the live custom file and refuses to
    sweep other changes into its commit.
    """
    entries = dirty_entries(repo_root)
    if not entries:
        return
    shown = entries[:5]
    listing = "; ".join(entry.strip() for entry in shown)
    if len(entries) > len(shown):
        listing += f"; ... ({len(entries) - len(shown)} more)"
    raise PushError(
        f"the runtime repository {repo_root} is dirty with uncommitted "
        f"changes: {listing}",
        "commit, stash or remove those changes in the runtime repository "
        "and push again; edcsc.py push commits only the live custom file "
        "and refuses to sweep other changes",
    )


def validate_co_author(co_author: str | None, repo_root: Path) -> str:
    """Return the single-line ``Co-authored-by`` trailer value or refuse.

    ``repo_root`` is git-backed, so a runtime commit needs the trailer value
    passed with ``--co-author``. None or a blank value refuses with an error
    and fix naming ``--co-author`` and the expected ASCII format; a value
    containing CR or LF refuses too (the commit message must stay a single
    trailer line). The accepted value is returned stripped.
    """
    if co_author is None or not co_author.strip():
        raise PushError(
            f"the runtime repository {repo_root} is git-backed and push "
            "needs --co-author to commit the live custom file",
            'rerun edcsc.py push --co-author "<harness> (<models>) <email>" '
            "with the Co-authored-by trailer value",
        )
    if "\r" in co_author or "\n" in co_author:
        raise PushError(
            "the --co-author value must be a single line and must not "
            "contain CR or LF",
            'pass one trailer line value with '
            'edcsc.py push --co-author "<harness> (<models>) <email>"',
        )
    return co_author.strip()


def _relative_live_path(live_path: Path, repo_root: Path) -> str:
    """The live file's POSIX path relative to the runtime repository root."""
    try:
        return live_path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError as exc:
        raise PushError(
            f"the live custom file {live_path} is not inside the runtime "
            f"repository {repo_root}",
            "check that the live custom file's folder is the runtime "
            "repository root, then push again",
        ) from exc


def commit_live_file(
    repo_root: Path,
    live_path: Path,
    co_author: str,
    subject: str = RUNTIME_COMMIT_SUBJECT,
) -> str:
    """Stage and commit only ``live_path`` in the runtime repo; return the hash.

    The commit message is ``subject`` (default :data:`RUNTIME_COMMIT_SUBJECT`),
    a blank line, then ``Co-authored-by: <co_author>`` (the flag value is the
    trailer after ``Co-authored-by: ``, carried verbatim including any
    non-ASCII characters). Any non-zero git exit raises :class:`PushError`
    with the git stderr detail and a fix (for example configuring git
    identity).
    """
    relative = _relative_live_path(live_path, repo_root)
    result = _run_git(repo_root, "add", "--", relative)
    if result.returncode != 0:
        raise PushError(
            f"cannot stage the live custom file {relative} in the runtime "
            f"repository {repo_root}: {_detail(result)}",
            _GIT_FIX,
        )
    message = f"{subject}\n\nCo-authored-by: {co_author}"
    result = _run_git(repo_root, "commit", "-m", message)
    if result.returncode != 0:
        raise PushError(
            f"cannot commit the live custom file in the runtime repository "
            f"{repo_root}: {_detail(result)}",
            "check that git user.name and user.email are configured for the "
            "runtime repository and that the runtime tree has no conflicting "
            "hooks or locks, then push again",
        )
    result = _run_git(repo_root, "rev-parse", "--short", "HEAD")
    if result.returncode != 0:
        raise PushError(
            f"cannot read the new runtime commit hash in {repo_root}: "
            f"{_detail(result)}",
            _GIT_FIX,
        )
    return result.stdout.strip()


def unstage_live_file(repo_root: Path, live_path: Path) -> None:
    """Best-effort ``git reset -q -- <relative>`` after a failed commit.

    Failures (including a missing git or a path outside the repository) are
    ignored: this only tidies the index after push_family has already
    restored the previous live bytes and is about to re-raise the original
    commit error.
    """
    try:
        relative = _relative_live_path(live_path, repo_root)
        subprocess.run(
            ["git", "-C", str(repo_root), "reset", "-q", "--", relative],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except (OSError, PushError):
        pass
