"""Hermetic tests for ``push_family``, the push CLI and the runtime git helpers.

Covers whole-file replacement of the live custom file with the generated
family file's exact bytes: a git-backed runtime folder (the live file's
folder has its own ``.git``) commits only the changed live file with the
``feat: deploy space chatter custom file`` subject and the ``--co-author``
trailer, refuses a dirty tree or a missing/blank/multiline co-author before
writing, restores and unstages on a failed commit, and honours
``EDCSC_AUTO_COMMIT``; a non-git folder backs up non-empty previous live
bytes under ``<backup_dir>/backups/`` (BOM and CRLF preserved) and skips a
missing or 0-byte live file; an unchanged live file is a no-op. All git
repositories live under ``tmp_path``; no real EDCoPilot folders are touched.
"""

from __future__ import annotations

import re
import subprocess

import pytest
from edcsc import cli
from edcsc.state.rules import Rules, Theme, save_rules
from edcsc.write import runtime_git, writer
from edcsc.write.runtime_git import (
    RUNTIME_COMMIT_SUBJECT,
    dirty_entries,
    ensure_clean,
    is_git_repo,
    validate_co_author,
)
from edcsc.write.writer import PushError, push_family, write_content

LINES_A = [
    "[<ship1>] Requesting docking clearance, <cmdrname>.",
    "[<stationname>] Cleared for pad three, <cmdrname>.",
]
LINES_B = [
    "[<ship2>] Inbound from <starsystem> with a full hold.",
    "[<stationname>] Proceed to pad one and hold for guidance.",
]
PROVENANCE = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high",
}
CO_AUTHOR = (
    "🤖 OpenCode (opencode/deepseek-v4.1-flash#max) <noreply@opencode.ai>"
)
BACKUP_RE = re.compile(
    r"backups[\\/]EDCoPilot\.SpaceChatter\.Custom\.\d{8}T\d{6}\.txt$"
)
LIVE_NAME = "EDCoPilot.SpaceChatter.Custom.txt"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def family_manifest_paths(tmp_path):
    """The generated family and manifest paths under the content root."""
    return (
        tmp_path
        / "generated"
        / "EDCoPilot.SpaceChatter.Custom"
        / "Station-Chatter.txt",
        tmp_path
        / "context"
        / "space-chatter"
        / "edcopilot-space-chatter.manifest.json",
    )


def rules_path(tmp_path):
    return (
        tmp_path
        / "context"
        / "space-chatter"
        / "edcopilot-space-chatter.rules.json"
    )


def live_path(tmp_path):
    return (
        tmp_path
        / "edcopilot"
        / "User custom files"
        / "EDCoPilot.SpaceChatter.Custom.txt"
    )


def backups_dir(tmp_path):
    return tmp_path / "state" / "backups"


def make_rules(*, count=1, total=None):
    if total is None:
        total = count
    return Rules(
        total_conversations=total,
        min_turns=2,
        max_turns=4,
        themes=[Theme("traffic-control", "Routine station traffic.", count=count)],
    )


def set_cli_env(tmp_path, monkeypatch):
    """Pin content, EDCoPilot and state roots under ``tmp_path``."""
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    monkeypatch.setenv("EDCSC_STATE_DIR", str(tmp_path / "state"))


def write_rules_file(tmp_path, rules):
    path = rules_path(tmp_path)
    save_rules(path, rules)
    return path


def write_valid_content(tmp_path, *, lines_list=None):
    """Write a valid family file + manifest via ``write_content``."""
    if lines_list is None:
        lines_list = [LINES_A]
    rules = make_rules(count=len(lines_list))
    write_rules_file(tmp_path, rules)
    family, manifest = family_manifest_paths(tmp_path)
    payload = {
        "blocks": [
            {"theme": "traffic-control", "lines": list(lines)}
            for lines in lines_list
        ],
        "provenance": dict(PROVENANCE),
    }
    write_content(
        payload,
        family_path=family,
        manifest_path=manifest,
        rules=rules,
        master_tokens=set(),
        master_present=True,
        default_prompted_by=None,
    )
    return family, manifest, rules


def set_prior_live(tmp_path, data=b"previous live file\r\n"):
    live = live_path(tmp_path)
    live.parent.mkdir(parents=True, exist_ok=True)
    live.write_bytes(data)
    return live, data


def run_git(repo, *args, check=True):
    """Run git in ``repo`` and return stdout (UTF-8, newline-preserving)."""
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=check,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout


def init_runtime_repo(tmp_path):
    """Initialise the live file's folder as an empty configured git repo."""
    custom_dir = live_path(tmp_path).parent
    custom_dir.mkdir(parents=True, exist_ok=True)
    run_git(custom_dir, "init", "-q", "-b", "main")
    for key, value in (
        ("user.name", "Test User"),
        ("user.email", "test@example.com"),
        ("core.autocrlf", "false"),
        ("commit.gpgsign", "false"),
    ):
        run_git(custom_dir, "config", key, value)
    return custom_dir


def init_git_runtime(
    tmp_path,
    *,
    live_bytes=b"previous live file\r\n",
    with_live=True,
):
    """A committed runtime repo with a tracked sibling and optional live file."""
    custom_dir = init_runtime_repo(tmp_path)
    (custom_dir / "Other.Custom.txt").write_text(
        "other custom file\n", encoding="utf-8"
    )
    if with_live:
        live_path(tmp_path).write_bytes(live_bytes)
    run_git(custom_dir, "add", "-A")
    run_git(custom_dir, "commit", "-q", "-m", "initial")
    return custom_dir


def head(repo):
    return run_git(repo, "rev-parse", "HEAD").strip()


def porcelain_status(repo):
    return run_git(repo, "status", "--porcelain", "--untracked-files=all")


def files_in_last_commit(repo):
    output = run_git(repo, "show", "--name-only", "--format=", "HEAD")
    return [line for line in output.splitlines() if line.strip()]


def commit_message(repo):
    return run_git(repo, "show", "-s", "--format=%B", "HEAD")


def prepare_git_cli(
    tmp_path,
    monkeypatch,
    *,
    live_bytes=b"previous live file\r\n",
    with_live=True,
):
    """Pin the CLI env, write valid content, and init the git runtime repo."""
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    custom_dir = init_git_runtime(
        tmp_path, live_bytes=live_bytes, with_live=with_live
    )
    return family, custom_dir


# ---------------------------------------------------------------------------
# runtime_git helpers
# ---------------------------------------------------------------------------


def test_push_error_reexported_by_writer():
    assert PushError is runtime_git.PushError


def test_is_git_repo_checks_only_the_folder_itself(tmp_path):
    repo = init_git_runtime(tmp_path)
    assert is_git_repo(repo) is True

    nested = repo / "nested"
    nested.mkdir()
    assert is_git_repo(nested) is False

    plain = tmp_path / "plain"
    plain.mkdir()
    assert is_git_repo(plain) is False

    (plain / ".git").write_text("gitdir: somewhere\n", encoding="utf-8")
    assert is_git_repo(plain) is True


def test_dirty_entries_and_ensure_clean(tmp_path):
    repo = init_git_runtime(tmp_path)
    assert dirty_entries(repo) == []
    ensure_clean(repo)

    (repo / "new.txt").write_text("x", encoding="utf-8")
    entries = dirty_entries(repo)
    assert any("new.txt" in entry for entry in entries)
    with pytest.raises(PushError) as raised:
        ensure_clean(repo)
    assert "new.txt" in raised.value.error
    assert str(repo).lower() in raised.value.error.lower()


def test_ensure_clean_lists_at_most_five_entries(tmp_path):
    repo = init_git_runtime(tmp_path)
    for index in range(7):
        (repo / f"extra-{index}.txt").write_text("x", encoding="utf-8")
    with pytest.raises(PushError) as raised:
        ensure_clean(repo)
    assert raised.value.error.count("extra-") == 5


def test_dirty_entries_missing_git_raises_push_error(tmp_path, monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(runtime_git.subprocess, "run", missing)
    with pytest.raises(PushError) as raised:
        dirty_entries(tmp_path)
    combined = (raised.value.error + " " + raised.value.fix).lower()
    assert "git" in combined


def test_validate_co_author_accepts_single_line_and_trims(tmp_path):
    assert (
        validate_co_author("  🤖 OpenCode (x) <y@example.com>  ", tmp_path)
        == "🤖 OpenCode (x) <y@example.com>"
    )
    for bad in (None, "", "   ", "a\nb", "a\rb"):
        with pytest.raises(PushError) as raised:
            validate_co_author(bad, tmp_path)
        assert "--co-author" in (raised.value.error + raised.value.fix)


# ---------------------------------------------------------------------------
# push_family: non-git runtime folder
# ---------------------------------------------------------------------------


def test_push_family_creates_live_with_exact_family_bytes(tmp_path):
    family = tmp_path / "family.txt"
    family_bytes = b"[example]\r\n[<ship1>] hi\r\n[\\example]\r\n"
    family.write_bytes(family_bytes)
    live = tmp_path / "edcopilot" / "User custom files" / "custom.txt"
    backup_dir = tmp_path / "state"

    result = push_family(family, live, backup_dir)

    assert result.file_path == live
    assert result.backup_path is None
    assert result.bytes_written == len(family_bytes)
    assert result.commit_hash is None
    assert result.unchanged is False
    assert result.runtime_repo is False
    assert live.read_bytes() == family_bytes
    assert not (backup_dir / "backups").exists()


def test_push_family_backs_up_existing_live_exact_bytes(tmp_path):
    family = tmp_path / "family.txt"
    family_bytes = b"[example]\r\n[<ship1>] new\r\n[\\example]\r\n"
    family.write_bytes(family_bytes)
    original = (
        b"\xef\xbb\xbf[example]\r\n[<ship1>] old\r\n[\\example]\r\n"
    )
    live = tmp_path / "edcopilot" / "User custom files" / "custom.txt"
    live.parent.mkdir(parents=True)
    live.write_bytes(original)
    backup_dir = tmp_path / "state"

    result = push_family(family, live, backup_dir)

    assert result.backup_path is not None
    assert BACKUP_RE.search(str(result.backup_path))
    assert result.backup_path.read_bytes() == original
    assert result.bytes_written == len(family_bytes)
    assert result.commit_hash is None
    assert result.unchanged is False
    assert result.runtime_repo is False
    assert live.read_bytes() == family_bytes


def test_push_family_zero_byte_live_creates_no_backup(tmp_path):
    family = tmp_path / "family.txt"
    family_bytes = b"[example]\n[<ship1>] hi\n[\\example]\n"
    family.write_bytes(family_bytes)
    live = tmp_path / "edcopilot" / "User custom files" / "custom.txt"
    live.parent.mkdir(parents=True)
    live.write_bytes(b"")
    backup_dir = tmp_path / "state"

    result = push_family(family, live, backup_dir)

    assert result.backup_path is None
    assert result.bytes_written == len(family_bytes)
    assert result.runtime_repo is False
    assert live.read_bytes() == family_bytes
    assert not (backup_dir / "backups").exists()


def test_push_family_copies_comment_bytes_verbatim(tmp_path):
    family = tmp_path / "family.txt"
    family_bytes = (
        b"<!-- a comment -->\r\n"
        b"[example]\r\n"
        b"[<ship1>] hi\r\n"
        b"[\\example]\r\n"
    )
    family.write_bytes(family_bytes)
    live = tmp_path / "edcopilot" / "User custom files" / "custom.txt"
    backup_dir = tmp_path / "state"

    result = push_family(family, live, backup_dir)

    assert result.bytes_written == len(family_bytes)
    assert live.read_bytes() == family_bytes


def test_push_family_collision_suffix_keeps_both_backups(tmp_path, monkeypatch):
    monkeypatch.setattr(writer, "_utc_stamp", lambda: "20261225T120000")
    family = tmp_path / "family.txt"
    live = tmp_path / "edcopilot" / "User custom files" / "custom.txt"
    live.parent.mkdir(parents=True)
    original = b"original live\r\n"
    live.write_bytes(original)
    backup_dir = tmp_path / "state"

    family.write_bytes(b"first family\r\n")
    first = push_family(family, live, backup_dir)
    family.write_bytes(b"second family\r\n")
    second = push_family(family, live, backup_dir)

    backups = backup_dir / "backups"
    assert first.backup_path == backups / (
        "EDCoPilot.SpaceChatter.Custom.20261225T120000.txt"
    )
    assert second.backup_path == backups / (
        "EDCoPilot.SpaceChatter.Custom.20261225T120000-1.txt"
    )
    assert first.backup_path.read_bytes() == original
    assert second.backup_path.read_bytes() == b"first family\r\n"
    assert live.read_bytes() == b"second family\r\n"


def test_push_family_missing_family_raises_file_not_found(tmp_path):
    live = tmp_path / "edcopilot" / "User custom files" / "custom.txt"
    backup_dir = tmp_path / "state"

    with pytest.raises(FileNotFoundError):
        push_family(tmp_path / "missing.txt", live, backup_dir)

    assert not live.exists()
    assert not (backup_dir / "backups").exists()


def test_push_family_unchanged_live_is_noop(tmp_path, monkeypatch):
    family = tmp_path / "family.txt"
    family_bytes = b"[example]\n[<ship1>] hi\n[\\example]\n"
    family.write_bytes(family_bytes)
    live = tmp_path / "edcopilot" / "User custom files" / "custom.txt"
    live.parent.mkdir(parents=True)
    live.write_bytes(family_bytes)
    backup_dir = tmp_path / "state"

    def fail_write(*args, **kwargs):
        raise AssertionError("unchanged push must not write")

    def fail_backup(*args, **kwargs):
        raise AssertionError("unchanged push must not back up")

    monkeypatch.setattr(writer, "_atomic_write_bytes", fail_write)
    monkeypatch.setattr(writer, "_backup", fail_backup)

    result = push_family(family, live, backup_dir)

    assert result.file_path == live
    assert result.backup_path is None
    assert result.bytes_written == 0
    assert result.commit_hash is None
    assert result.unchanged is True
    assert result.runtime_repo is False
    assert live.read_bytes() == family_bytes
    assert not (backup_dir / "backups").exists()


def test_push_family_unchanged_live_in_dirty_git_repo_is_noop(tmp_path):
    family_bytes = b"[example]\n[<ship1>] hi\n[\\example]\n"
    family = tmp_path / "family.txt"
    family.write_bytes(family_bytes)
    custom_dir = init_git_runtime(tmp_path, live_bytes=family_bytes)
    (custom_dir / "stray-untracked.txt").write_text("x", encoding="utf-8")
    live = live_path(tmp_path)
    before = head(custom_dir)

    result = push_family(family, live, tmp_path / "state")

    assert result.unchanged is True
    assert result.bytes_written == 0
    assert result.backup_path is None
    assert result.commit_hash is None
    assert result.runtime_repo is True
    assert result.file_path == live
    assert head(custom_dir) == before
    assert live.read_bytes() == family_bytes
    assert not (tmp_path / "state" / "backups").exists()
    assert not (custom_dir / "backups").exists()


# ---------------------------------------------------------------------------
# push_family: git-backed runtime folder
# ---------------------------------------------------------------------------


def test_push_family_git_backed_commits_only_live_file(tmp_path):
    family_bytes = b"[example]\n[<ship1>] new\n[\\example]\n"
    family = tmp_path / "family.txt"
    family.write_bytes(family_bytes)
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    before = head(custom_dir)
    backup_dir = tmp_path / "state"

    result = push_family(family, live, backup_dir, co_author=CO_AUTHOR)

    assert result.file_path == live
    assert result.backup_path is None
    assert result.bytes_written == len(family_bytes)
    assert result.commit_hash == run_git(
        custom_dir, "rev-parse", "--short", "HEAD"
    ).strip()
    assert result.unchanged is False
    assert result.runtime_repo is True
    assert live.read_bytes() == family_bytes
    assert head(custom_dir) != before
    assert run_git(custom_dir, "log", "-1", "--format=%s").strip() == (
        RUNTIME_COMMIT_SUBJECT
    )
    message = commit_message(custom_dir)
    assert message.startswith(
        f"{RUNTIME_COMMIT_SUBJECT}\n\nCo-authored-by: {CO_AUTHOR}"
    )
    assert files_in_last_commit(custom_dir) == [LIVE_NAME]
    assert porcelain_status(custom_dir) == ""
    assert not (backup_dir / "backups").exists()
    assert not (custom_dir / "backups").exists()


def test_push_family_git_backed_missing_live_commits_new_file(tmp_path):
    family_bytes = b"[example]\n[<ship1>] new\n[\\example]\n"
    family = tmp_path / "family.txt"
    family.write_bytes(family_bytes)
    custom_dir = init_git_runtime(tmp_path, with_live=False)
    live = live_path(tmp_path)
    assert not live.exists()

    result = push_family(family, live, tmp_path / "state", co_author=CO_AUTHOR)

    assert result.runtime_repo is True
    assert result.backup_path is None
    assert result.commit_hash == run_git(
        custom_dir, "rev-parse", "--short", "HEAD"
    ).strip()
    assert live.read_bytes() == family_bytes
    assert files_in_last_commit(custom_dir) == [LIVE_NAME]
    assert LIVE_NAME in run_git(custom_dir, "ls-files").splitlines()
    assert porcelain_status(custom_dir) == ""
    assert not (tmp_path / "state" / "backups").exists()
    assert not (custom_dir / "backups").exists()


def test_push_family_git_backed_zero_byte_tracked_live_commits_no_backup(tmp_path):
    family_bytes = b"[example]\n[<ship1>] new\n[\\example]\n"
    family = tmp_path / "family.txt"
    family.write_bytes(family_bytes)
    custom_dir = init_git_runtime(tmp_path, live_bytes=b"")
    live = live_path(tmp_path)
    before = head(custom_dir)

    result = push_family(family, live, tmp_path / "state", co_author=CO_AUTHOR)

    assert result.runtime_repo is True
    assert result.backup_path is None
    assert live.read_bytes() == family_bytes
    assert head(custom_dir) != before
    assert files_in_last_commit(custom_dir) == [LIVE_NAME]
    assert porcelain_status(custom_dir) == ""
    assert not (tmp_path / "state" / "backups").exists()
    assert not (custom_dir / "backups").exists()


@pytest.mark.parametrize(
    "dirty_kind", ["modified-sibling", "untracked-file", "modified-live"]
)
def test_push_family_git_backed_dirty_tree_refuses_before_write(
    tmp_path, dirty_kind
):
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    if dirty_kind == "modified-sibling":
        (custom_dir / "Other.Custom.txt").write_text(
            "changed\n", encoding="utf-8"
        )
        expected_entry = "Other.Custom.txt"
        expected_live = b"previous live file\r\n"
    elif dirty_kind == "untracked-file":
        (custom_dir / "untracked-notes.txt").write_text(
            "notes\n", encoding="utf-8"
        )
        expected_entry = "untracked-notes.txt"
        expected_live = b"previous live file\r\n"
    else:
        expected_live = b"modified live bytes\r\n"
        live.write_bytes(expected_live)
        expected_entry = LIVE_NAME

    family = tmp_path / "family.txt"
    family.write_bytes(b"[example]\n[<ship1>] new\n[\\example]\n")
    before = head(custom_dir)

    with pytest.raises(PushError) as raised:
        push_family(family, live, tmp_path / "state", co_author=CO_AUTHOR)

    error = raised.value.error
    fix = raised.value.fix
    assert "dirty" in error.lower()
    assert str(custom_dir).lower() in error.lower()
    assert expected_entry in error
    assert "commit" in fix.lower()
    assert "stash" in fix.lower()
    assert "remove" in fix.lower()
    assert "only the live" in fix.lower()
    assert live.read_bytes() == expected_live
    assert head(custom_dir) == before
    assert not (tmp_path / "state" / "backups").exists()
    assert not (custom_dir / "backups").exists()


@pytest.mark.parametrize(
    "bad_co_author",
    [None, "", "   ", "line one\nline two", "line one\rline two"],
)
def test_push_family_git_backed_bad_co_author_refuses_before_write(
    tmp_path, bad_co_author
):
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    family = tmp_path / "family.txt"
    family.write_bytes(b"[example]\n[<ship1>] new\n[\\example]\n")
    before = head(custom_dir)

    with pytest.raises(PushError) as raised:
        push_family(
            family, live, tmp_path / "state", co_author=bad_co_author
        )

    assert "--co-author" in raised.value.error
    assert "--co-author" in raised.value.fix
    assert live.read_bytes() == b"previous live file\r\n"
    assert head(custom_dir) == before
    assert porcelain_status(custom_dir) == ""
    assert not (tmp_path / "state" / "backups").exists()
    assert not (custom_dir / "backups").exists()


def test_push_family_git_backed_auto_commit_false_writes_without_commit(tmp_path):
    family_bytes = b"[example]\n[<ship1>] new\n[\\example]\n"
    family = tmp_path / "family.txt"
    family.write_bytes(family_bytes)
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    before = head(custom_dir)

    result = push_family(
        family, live, tmp_path / "state", auto_commit=False
    )

    assert result.file_path == live
    assert result.backup_path is None
    assert result.bytes_written == len(family_bytes)
    assert result.commit_hash is None
    assert result.unchanged is False
    assert result.runtime_repo is True
    assert live.read_bytes() == family_bytes
    assert head(custom_dir) == before
    status = porcelain_status(custom_dir)
    assert LIVE_NAME in status
    assert not (tmp_path / "state" / "backups").exists()
    assert not (custom_dir / "backups").exists()


def test_push_family_git_backed_never_stages_ignored_backups(tmp_path):
    custom_dir = init_runtime_repo(tmp_path)
    (custom_dir / ".gitignore").write_text("backups/\n", encoding="utf-8")
    (custom_dir / "Other.Custom.txt").write_text(
        "other\n", encoding="utf-8"
    )
    live_path(tmp_path).write_bytes(b"previous live\r\n")
    run_git(custom_dir, "add", "-A")
    run_git(custom_dir, "commit", "-q", "-m", "initial")
    old_backup = custom_dir / "backups" / "old.txt"
    old_backup.parent.mkdir(parents=True)
    old_backup.write_bytes(b"old backup\n")
    assert porcelain_status(custom_dir) == ""

    family = tmp_path / "family.txt"
    family.write_bytes(b"[example]\n[<ship1>] new\n[\\example]\n")

    result = push_family(
        family, live_path(tmp_path), tmp_path / "state", co_author=CO_AUTHOR
    )

    assert result.commit_hash == run_git(
        custom_dir, "rev-parse", "--short", "HEAD"
    ).strip()
    assert files_in_last_commit(custom_dir) == [LIVE_NAME]
    assert run_git(custom_dir, "ls-files", "backups") == ""
    assert old_backup.read_bytes() == b"old backup\n"
    assert sorted(path.name for path in (custom_dir / "backups").iterdir()) == [
        "old.txt"
    ]
    assert not (tmp_path / "state" / "backups").exists()
    assert porcelain_status(custom_dir) == ""


def test_push_family_restores_live_and_unstages_when_commit_fails(
    tmp_path, monkeypatch
):
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    family = tmp_path / "family.txt"
    family.write_bytes(b"[example]\n[<ship1>] new\n[\\example]\n")
    before = head(custom_dir)

    def fake_commit(repo_root, live_path_arg, co_author):
        run_git(repo_root, "add", "--", live_path_arg.name)
        raise PushError("simulated commit failure", "simulated fix")

    monkeypatch.setattr(writer, "commit_live_file", fake_commit)

    with pytest.raises(PushError) as raised:
        push_family(family, live, tmp_path / "state", co_author=CO_AUTHOR)

    assert raised.value.error == "simulated commit failure"
    assert raised.value.fix == "simulated fix"
    assert live.read_bytes() == b"previous live file\r\n"
    assert head(custom_dir) == before
    assert porcelain_status(custom_dir) == ""
    assert not (tmp_path / "state" / "backups").exists()
    assert not (custom_dir / "backups").exists()


def test_push_family_removes_new_live_and_unstages_when_commit_fails(
    tmp_path, monkeypatch
):
    custom_dir = init_git_runtime(tmp_path, with_live=False)
    live = live_path(tmp_path)
    family = tmp_path / "family.txt"
    family.write_bytes(b"[example]\n[<ship1>] new\n[\\example]\n")

    def fake_commit(repo_root, live_path_arg, co_author):
        run_git(repo_root, "add", "--", live_path_arg.name)
        raise PushError("simulated commit failure", "simulated fix")

    monkeypatch.setattr(writer, "commit_live_file", fake_commit)

    with pytest.raises(PushError):
        push_family(family, live, tmp_path / "state", co_author=CO_AUTHOR)

    assert not live.exists()
    assert porcelain_status(custom_dir) == ""
    assert not (tmp_path / "state" / "backups").exists()
    assert not (custom_dir / "backups").exists()


# ---------------------------------------------------------------------------
# CLI push
# ---------------------------------------------------------------------------


def test_cli_push_valid_family_no_prior_live(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    family_bytes = family.read_bytes()
    assert b"<!--" not in family_bytes

    assert cli.main(["push"]) == 0

    captured = capsys.readouterr()
    assert captured.out == (
        "edcsc: pushed 1 conversation(s); no previous live content to back "
        "up\n"
    )
    assert captured.err == ""
    assert live_path(tmp_path).read_bytes() == family_bytes
    assert not backups_dir(tmp_path).exists()


def test_cli_push_valid_family_backs_up_prior_live(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 0

    captured = capsys.readouterr()
    backups = sorted(backups_dir(tmp_path).iterdir())
    assert len(backups) == 1
    assert backups[0].read_bytes() == original
    assert BACKUP_RE.search(str(backups[0]))
    assert captured.out == (
        f"edcsc: pushed 1 conversation(s); backup: {backups[0]}\n"
    )
    assert captured.err == ""
    assert live.read_bytes() == family.read_bytes()


def test_cli_push_second_push_backs_up_previous_live(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    first_bytes = family.read_bytes()

    assert cli.main(["push"]) == 0
    capsys.readouterr()

    write_valid_content(tmp_path, lines_list=[LINES_A, LINES_B])
    second_bytes = family.read_bytes()
    assert second_bytes != first_bytes

    assert cli.main(["push"]) == 0

    captured = capsys.readouterr()
    backups = sorted(backups_dir(tmp_path).iterdir())
    assert len(backups) == 1
    assert backups[0].read_bytes() == first_bytes
    assert captured.out == (
        f"edcsc: pushed 2 conversation(s); backup: {backups[0]}\n"
    )
    assert captured.err == ""
    assert live_path(tmp_path).read_bytes() == second_bytes


def test_cli_push_unchanged_live_reports_up_to_date(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    live, _original = set_prior_live(tmp_path, data=family.read_bytes())

    assert cli.main(["push"]) == 0

    captured = capsys.readouterr()
    assert captured.out == (
        "edcsc: live file already up to date (1 conversation(s)); no backup "
        "or commit\n"
    )
    assert captured.err == ""
    assert live.read_bytes() == family.read_bytes()
    assert not backups_dir(tmp_path).exists()


def test_cli_push_git_runtime_commits_with_co_author(
    tmp_path, clean_env, monkeypatch, capsys
):
    family, custom_dir = prepare_git_cli(tmp_path, monkeypatch)
    live = live_path(tmp_path)
    before = head(custom_dir)

    assert cli.main(["push", "--co-author", CO_AUTHOR]) == 0

    captured = capsys.readouterr()
    short = run_git(custom_dir, "rev-parse", "--short", "HEAD").strip()
    assert captured.out == (
        f"edcsc: pushed 1 conversation(s); runtime commit: {short}\n"
    )
    assert captured.err == ""
    assert live.read_bytes() == family.read_bytes()
    assert head(custom_dir) != before
    assert run_git(custom_dir, "log", "-1", "--format=%s").strip() == (
        RUNTIME_COMMIT_SUBJECT
    )
    message = commit_message(custom_dir)
    assert message.startswith(
        f"{RUNTIME_COMMIT_SUBJECT}\n\nCo-authored-by: {CO_AUTHOR}"
    )
    assert files_in_last_commit(custom_dir) == [LIVE_NAME]
    assert porcelain_status(custom_dir) == ""
    assert not backups_dir(tmp_path).exists()
    assert not (custom_dir / "backups").exists()


def test_cli_push_git_runtime_missing_co_author_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    _family, custom_dir = prepare_git_cli(tmp_path, monkeypatch)
    live = live_path(tmp_path)
    original = live.read_bytes()
    before = head(custom_dir)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err
    assert "--co-author" in captured.err
    assert live.read_bytes() == original
    assert head(custom_dir) == before
    assert porcelain_status(custom_dir) == ""
    assert not backups_dir(tmp_path).exists()
    assert not (custom_dir / "backups").exists()


def test_cli_push_git_runtime_dirty_tree_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    _family, custom_dir = prepare_git_cli(tmp_path, monkeypatch)
    live, original = set_prior_live(tmp_path)
    (custom_dir / "stray-untracked.txt").write_text("x", encoding="utf-8")
    before = head(custom_dir)

    assert cli.main(["push", "--co-author", CO_AUTHOR]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err
    assert "dirty" in captured.err.lower()
    assert "stray-untracked.txt" in captured.err
    assert live.read_bytes() == original
    assert head(custom_dir) == before
    assert not backups_dir(tmp_path).exists()
    assert not (custom_dir / "backups").exists()


def test_cli_push_git_runtime_validation_refusal_leaves_repo_untouched(
    tmp_path, clean_env, monkeypatch, capsys
):
    family, custom_dir = prepare_git_cli(tmp_path, monkeypatch)
    live, original = set_prior_live(tmp_path)
    family.write_bytes(b"<!-- a comment -->\n" + family.read_bytes())
    before = head(custom_dir)

    assert cli.main(["push", "--co-author", CO_AUTHOR]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "comment line at line 1" in captured.err
    assert (
        "error: refusing to push: the generated family file does not validate"
        in captured.err
    )
    assert "fix:" in captured.err
    assert live.read_bytes() == original
    assert head(custom_dir) == before
    assert porcelain_status(custom_dir) == ""
    assert not backups_dir(tmp_path).exists()
    assert not (custom_dir / "backups").exists()


def test_cli_push_git_runtime_auto_commit_false(
    tmp_path, clean_env, monkeypatch, capsys
):
    family, custom_dir = prepare_git_cli(tmp_path, monkeypatch)
    live = live_path(tmp_path)
    before = head(custom_dir)
    monkeypatch.setenv("EDCSC_AUTO_COMMIT", "false")

    assert cli.main(["push"]) == 0

    captured = capsys.readouterr()
    assert captured.out == (
        "edcsc: pushed 1 conversation(s); auto-commit disabled: commit the "
        "live file in the runtime repository\n"
    )
    assert captured.err == ""
    assert live.read_bytes() == family.read_bytes()
    assert head(custom_dir) == before
    assert LIVE_NAME in porcelain_status(custom_dir)
    assert not backups_dir(tmp_path).exists()
    assert not (custom_dir / "backups").exists()


def test_cli_push_unchanged_live_in_git_repo_is_noop_without_co_author(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    custom_dir = init_git_runtime(
        tmp_path, live_bytes=family.read_bytes()
    )
    (custom_dir / "stray-untracked.txt").write_text("x", encoding="utf-8")
    live = live_path(tmp_path)
    before = head(custom_dir)

    assert cli.main(["push"]) == 0

    captured = capsys.readouterr()
    assert captured.out == (
        "edcsc: live file already up to date (1 conversation(s)); no backup "
        "or commit\n"
    )
    assert captured.err == ""
    assert live.read_bytes() == family.read_bytes()
    assert head(custom_dir) == before
    assert not backups_dir(tmp_path).exists()
    assert not (custom_dir / "backups").exists()


def test_cli_push_help_documents_co_author_and_git_behaviour(clean_env, capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["push", "--help"])
    assert excinfo.value.code == 0
    captured = capsys.readouterr()
    out = captured.out
    assert "--co-author" in out
    assert "git" in out.lower()
    assert "runtime" in out.lower()
    assert "EDCSC_AUTO_COMMIT" in out
    assert "backup" in out.lower()
    assert captured.err == ""
    out.encode("ascii")  # help text must stay ASCII-safe for cp1252 stdout


def test_cli_push_missing_family_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    write_rules_file(tmp_path, make_rules())
    family, _manifest = family_manifest_paths(tmp_path)
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert f"error: generated family file not found: {family}" in captured.err
    assert "fix:" in captured.err
    assert "write" in captured.err
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_cli_push_refuses_invalid_family_wrong_count(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    # Change the rules so the generated file no longer meets the targets.
    write_rules_file(tmp_path, make_rules(count=2, total=2))
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error: " in captured.err
    assert "target is 2" in captured.err
    assert (
        "error: refusing to push: the generated family file does not validate"
        in captured.err
    )
    assert "fix:" in captured.err
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_cli_push_refuses_invalid_family_unknown_token(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    text = family.read_text(encoding="utf-8")
    family.write_text(
        text.replace("<cmdrname>", "<mysterytoken>"), encoding="utf-8"
    )
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "mysterytoken" in captured.err
    assert (
        "error: refusing to push: the generated family file does not validate"
        in captured.err
    )
    assert "fix:" in captured.err
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_cli_push_refuses_missing_manifest(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, manifest, _rules = write_valid_content(tmp_path)
    manifest.unlink()
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "manifest" in captured.err
    assert (
        "error: refusing to push: the generated family file does not validate"
        in captured.err
    )
    assert "fix:" in captured.err
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_cli_push_refuses_corrupt_rules(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    write_valid_content(tmp_path)
    rules_path(tmp_path).write_text("{not json", encoding="utf-8")
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error: corrupt rules file" in captured.err
    assert "fix:" in captured.err
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_cli_push_refuses_family_not_utf8(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    family.write_bytes(b"\xff\xfe not utf-8")
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "UTF-8" in captured.err
    assert "fix:" in captured.err
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_cli_push_refuses_corrupt_manifest(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    _family, manifest, _rules = write_valid_content(tmp_path)
    manifest.write_text("{not json", encoding="utf-8")
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "corrupt manifest file" in captured.err
    assert "fix:" in captured.err
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_cli_push_refuses_family_with_comment_line(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    family.write_bytes(b"<!-- a comment -->\n" + family.read_bytes())
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "error: comment line at line 1 is not allowed in a Space Chatter file"
        in captured.err
    )
    assert (
        "error: refusing to push: the generated family file does not validate"
        in captured.err
    )
    assert "fix:" in captured.err
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_cli_push_refuses_family_starting_with_replace_line(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    family, _manifest, _rules = write_valid_content(tmp_path)
    family.write_bytes(b"REPLACE\n" + family.read_bytes())
    live, original = set_prior_live(tmp_path)

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "error: REPLACE is not valid in Space Chatter files at line 1 "
        "(EDCoPilot has no replace keyword for Space Chatter); remove the line"
        in captured.err
    )
    assert (
        "error: refusing to push: the generated family file does not validate"
        in captured.err
    )
    assert "fix:" in captured.err
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_cli_push_os_error_exit_1(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    write_valid_content(tmp_path)
    live, _original = set_prior_live(tmp_path)
    # Replace the live file with a directory so the push write fails.
    live.unlink()
    live.mkdir()

    assert cli.main(["push"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err
    assert "fix:" in captured.err
    assert live.is_dir()
    assert not backups_dir(tmp_path).exists()


def test_cmd_push_helper_parses_argv(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_cli_env(tmp_path, monkeypatch)
    write_valid_content(tmp_path)

    assert cli.cmd_push(["push"]) == 0
    assert live_path(tmp_path).is_file()
