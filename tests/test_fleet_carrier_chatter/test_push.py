"""Hermetic tests for the fleet-carrier-events surgical push.

Covers reconciling the owned-tag blocks in the shared live custom file while
preserving every other line (header comments, user tokens, edcg, edcsc and
edcph blocks), refusing conflicting owned blocks, backups, dominant newline
preservation and the git-backed runtime deploy flow.
"""

from __future__ import annotations

import os
import re

import pytest
from edcfc.common.attribution import render_attribution
from edcfc.write import writer
from edcfc.write.runtime_git import (
    RUNTIME_COMMIT_SUBJECT,
    PushError,
)
from edcfc.write.writer import (
    EventsPushResult,
    push_events_family,
    render_events_family,
)
from support import run_git

VERSION = "3.1.0"
OLD_VERSION = "1.0.0"
NEW_PROV = ("CMDR Example", "opencode/deepseek-v4.1-flash", "high")
OLD_PROV = ("CMDR Old", "opencode/old-model", "low")
CO_AUTHOR = (
    "🤖 OpenCode (opencode/deepseek-v4.1-flash#high) <noreply@opencode.ai>"
)
LIVE_NAME = "EDCoPilot.SpeechExtensions.Custom.txt"
BACKUP_RE = re.compile(
    r"backups[\\/]EDCoPilot\.SpeechExtensions\.Custom\.\d{8}T\d{6}\.txt$"
)

HEADER = [
    "<!-- EDCoPilot custom file header -->",
    "<!-- keep this header verbatim -->",
]
USER_TOKEN = [
    "@RandomShipName",
    "The Unsinkable II",
]
EDCG_BLOCK = [
    "<!-- Prompted-By: CMDR X",
    "<!-- Authored-By: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b#unknown) "
    "using edcopilot-system-content@2.0.0",
    "@StationGreeting<~>Sys<~>Sta",
    "[<StationGreeting>] Welcome to <stationname>.",
]
EDCSC_BLOCK = [
    "<!-- Prompted-By: CMDR X",
    "<!-- Authored-By: 🤖 OpenCode (opencode/deepseek-v4.1-flash#high) "
    "using edcopilot-space-station-chatter@2.0.0",
    "@StationChatterDockingRequest",
    "[<StationGreeting>] Station chatter phrase.",
]
EDCPH_BLOCK = [
    "@Associate:StationChatterDockingRequest",
    "@SomeEdcphTag",
    "edcph phrase line",
]

FAMILY_BLOCKS = [
    (
        "FleetCarrierOwnerWelcome",
        [
            "[<fccaptain>] (forcetannoy) Welcome aboard, <cmdrname>.",
            "[<fccaptain>] Good to see you at <stationname>.",
        ],
    ),
    (
        "SocialSpaceChatterAdsOwnFCExclusive",
        ["[<fccaptain>] (forcetannoy) Exclusive carrier ads line."],
    ),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def attribution_lines(prov, version=VERSION):
    return list(render_attribution(prov[0], prov[1], prov[2], version))


def render_block(tag, lines, *, prov=NEW_PROV, version=VERSION, replace=False):
    rendered = attribution_lines(prov, version) + [f"@{tag}"]
    if replace:
        rendered.append("REPLACE")
    rendered.extend(lines)
    return rendered


def old_fc_block(tag="FleetCarrierOwnerWelcome", phrase="Old welcome phrase."):
    return render_block(tag, [phrase], prov=OLD_PROV, version=OLD_VERSION)


def family_text(blocks=None, *, replace_shipped=False):
    if blocks is None:
        blocks = FAMILY_BLOCKS
    resolved = [
        {
            "tag": tag,
            "lines": list(lines),
            "provenance": {
                "prompted_by": NEW_PROV[0],
                "model": NEW_PROV[1],
                "thinking_level": NEW_PROV[2],
            },
        }
        for tag, lines in blocks
    ]
    return render_events_family(
        resolved,
        replace_shipped=replace_shipped,
        version=VERSION,
        newline="\n",
    )


def assemble(blocks, newline="\n"):
    """Join blocks with exactly one blank line and a trailing newline."""
    return (newline + newline).join(newline.join(b) for b in blocks) + newline


def base_blocks(*, old_welcome=True, extra=()):
    blocks = [HEADER, USER_TOKEN]
    if old_welcome:
        blocks.append(old_fc_block())
    blocks.extend([EDCG_BLOCK, EDCSC_BLOCK, EDCPH_BLOCK])
    blocks.extend(extra)
    return blocks


def write_family(tmp_path, text=None):
    family = tmp_path / "generated" / "Fleet-Carrier-Events.txt"
    family.parent.mkdir(parents=True, exist_ok=True)
    if text is None:
        text = family_text()
    family.write_bytes(text.encode("utf-8"))
    return family


def live_path(tmp_path):
    return tmp_path / "edcopilot" / "User custom files" / LIVE_NAME


def write_live(tmp_path, text=None):
    live = live_path(tmp_path)
    live.parent.mkdir(parents=True, exist_ok=True)
    if text is None:
        text = assemble(base_blocks())
    live.write_bytes(text.encode("utf-8"))
    return live


def backups_dir(tmp_path):
    return tmp_path / "state" / "backups"


def init_runtime_repo(tmp_path):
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


def init_git_runtime(tmp_path, live_text=None):
    custom_dir = init_runtime_repo(tmp_path)
    (custom_dir / "Other.Custom.txt").write_text(
        "other custom file\n", encoding="utf-8"
    )
    write_live(tmp_path, live_text)
    run_git(custom_dir, "add", "-A")
    run_git(custom_dir, "commit", "-q", "-m", "initial")
    return custom_dir


def commit_message(repo):
    return run_git(repo, "show", "-s", "--format=%B", "HEAD")


def files_in_last_commit(repo):
    output = run_git(repo, "show", "--name-only", "--format=", "HEAD")
    return [line for line in output.splitlines() if line.strip()]


def porcelain_status(repo):
    return run_git(repo, "status", "--porcelain", "--untracked-files=all")


# ---------------------------------------------------------------------------
# Reconciliation
# ---------------------------------------------------------------------------


def test_push_replaces_attributed_block_and_appends_missing_tag(tmp_path):
    family = write_family(tmp_path)
    live = write_live(tmp_path)

    result = push_events_family(family, live, tmp_path / "state")

    assert isinstance(result, EventsPushResult)
    assert result.file_path == live
    assert result.unchanged is False
    assert result.runtime_repo is False
    assert result.commit_hash is None
    assert result.blocks_written == 2
    new_bytes = live.read_bytes()
    assert result.bytes_written == len(new_bytes)
    assert not new_bytes.startswith(b"\xef\xbb\xbf")

    expected_blocks = [
        HEADER,
        USER_TOKEN,
        render_block(*FAMILY_BLOCKS[0]),
        EDCG_BLOCK,
        EDCSC_BLOCK,
        EDCPH_BLOCK,
        render_block(*FAMILY_BLOCKS[1]),
    ]
    expected = assemble(expected_blocks).encode("utf-8")
    assert new_bytes == expected
    for line in HEADER + USER_TOKEN + EDCPH_BLOCK:
        assert line in live.read_text(encoding="utf-8").splitlines()

    backups_before = sorted(backups_dir(tmp_path).iterdir())
    again = push_events_family(family, live, tmp_path / "state")
    assert again.unchanged is True
    assert again.bytes_written == 0
    assert live.read_bytes() == new_bytes
    assert sorted(backups_dir(tmp_path).iterdir()) == backups_before


def test_push_removes_our_block_for_absent_owned_tag(tmp_path):
    absent = old_fc_block(
        "FleetCarrierOwnerReturn", "Old return phrase."
    )
    live = write_live(
        tmp_path,
        assemble([HEADER, absent, old_fc_block(), EDCG_BLOCK]),
    )
    family = write_family(tmp_path, family_text([FAMILY_BLOCKS[0]]))

    result = push_events_family(family, live, tmp_path / "state")

    assert result.blocks_written == 1
    text = live.read_text(encoding="utf-8")
    assert "@FleetCarrierOwnerReturn" not in text
    assert "Old return phrase." not in text
    assert "\n\n\n" not in text
    expected = assemble(
        [HEADER, render_block(*FAMILY_BLOCKS[0]), EDCG_BLOCK]
    )
    assert text == expected

    new_bytes = live.read_bytes()
    again = push_events_family(family, live, tmp_path / "state")
    assert again.unchanged is True
    assert again.bytes_written == 0
    assert live.read_bytes() == new_bytes


def test_push_refuses_foreign_block_on_owned_tag(tmp_path):
    blocks = base_blocks(old_welcome=False)
    # An edcsc attribution pair on an owned tag is not ours.
    blocks.append(
        [
            "<!-- Prompted-By: CMDR X",
            "<!-- Authored-By: 🤖 OpenCode (other/model#high) using "
            "edcopilot-space-station-chatter@2.0.0",
            "@FleetCarrierOwnerWelcome",
            "Foreign phrase.",
        ]
    )
    live = write_live(tmp_path, assemble(blocks))
    original = live.read_bytes()
    family = write_family(tmp_path)
    tag_line = (
        original.decode("utf-8")
        .splitlines()
        .index("@FleetCarrierOwnerWelcome")
        + 1
    )

    with pytest.raises(PushError) as raised:
        push_events_family(family, live, tmp_path / "state")

    assert raised.value.error == (
        f"line {tag_line}: @FleetCarrierOwnerWelcome is owned by this "
        "skill but the live block has no edcopilot-fleet-carrier-chatter "
        "attribution"
    )
    assert raised.value.fix == (
        "remove or rename the conflicting block by hand (or move it to "
        "another tag), then push again"
    )
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()

    # Unattributed owned block is refused too.
    bare_tmp = tmp_path / "bare"
    bare_block = ["@FleetCarrierOwnerWelcome", "Bare phrase."]
    live2 = write_live(
        bare_tmp,
        assemble(base_blocks(old_welcome=False) + [bare_block]),
    )
    original2 = live2.read_bytes()
    family2 = write_family(bare_tmp)
    bare_line = (
        original2.decode("utf-8")
        .splitlines()
        .index("@FleetCarrierOwnerWelcome")
        + 1
    )
    with pytest.raises(PushError) as raised2:
        push_events_family(family2, live2, bare_tmp / "state")
    assert raised2.value.error == (
        f"line {bare_line}: @FleetCarrierOwnerWelcome is owned by this "
        "skill but the live block has no edcopilot-fleet-carrier-chatter "
        "attribution"
    )
    assert live2.read_bytes() == original2
    assert not backups_dir(bare_tmp).exists()


def test_push_refuses_duplicate_attributed_live_blocks(tmp_path):
    blocks = base_blocks(old_welcome=False)
    blocks.append(old_fc_block(phrase="First duplicate."))
    blocks.append(old_fc_block(phrase="Second duplicate."))
    live = write_live(tmp_path, assemble(blocks))
    original = live.read_bytes()
    family = write_family(tmp_path)
    tag_lines = [
        index + 1
        for index, line in enumerate(original.decode("utf-8").splitlines())
        if line.strip() == "@FleetCarrierOwnerWelcome"
    ]
    first_line, duplicate_line = tag_lines

    with pytest.raises(PushError) as raised:
        push_events_family(family, live, tmp_path / "state")

    assert raised.value.error == (
        f"line {duplicate_line}: duplicate attributed live block for "
        f"@FleetCarrierOwnerWelcome (first at line {first_line})"
    )
    assert raised.value.fix == (
        "remove one duplicate block by hand, then push again"
    )
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_push_refuses_duplicate_before_git_commit(tmp_path):
    blocks = base_blocks(old_welcome=False)
    blocks.append(old_fc_block(phrase="First duplicate."))
    blocks.append(old_fc_block(phrase="Second duplicate."))
    custom_dir = init_git_runtime(tmp_path, live_text=assemble(blocks))
    live = live_path(tmp_path)
    original = live.read_bytes()
    before = run_git(custom_dir, "rev-parse", "HEAD").strip()
    family = write_family(tmp_path)

    with pytest.raises(PushError) as raised:
        push_events_family(
            family, live, tmp_path / "state", co_author=CO_AUTHOR
        )

    assert "duplicate attributed live block for @FleetCarrierOwnerWelcome" in (
        raised.value.error
    )
    assert live.read_bytes() == original
    assert run_git(custom_dir, "rev-parse", "HEAD").strip() == before
    assert porcelain_status(custom_dir) == ""
    assert not backups_dir(tmp_path).exists()
    assert not (custom_dir / "backups").exists()


def test_push_leaves_station_events_edcg_and_edcph_blocks_untouched_byte_for_byte(
    tmp_path,
):
    family = write_family(tmp_path)
    live = write_live(tmp_path)

    push_events_family(family, live, tmp_path / "state")

    data = live.read_bytes()
    assert "\n".join(EDCG_BLOCK).encode("utf-8") in data
    assert "\n".join(EDCSC_BLOCK).encode("utf-8") in data
    assert "\n".join(EDCPH_BLOCK).encode("utf-8") in data
    assert "\n".join(HEADER).encode("utf-8") in data
    assert "\n".join(USER_TOKEN).encode("utf-8") in data


def test_push_missing_family_raises_file_not_found(tmp_path):
    family = tmp_path / "missing.txt"
    live = write_live(tmp_path)
    with pytest.raises(FileNotFoundError):
        push_events_family(family, live, tmp_path / "state")


def test_push_preserves_loose_user_line_after_blank_on_replace_and_remove(
    tmp_path,
):
    loose = "Loose user line after a blank."
    live_blocks = [
        HEADER,
        old_fc_block(),
        [loose],
        EDCG_BLOCK,
    ]
    live = write_live(tmp_path, assemble(live_blocks))
    family = write_family(tmp_path, family_text([FAMILY_BLOCKS[0]]))

    push_events_family(family, live, tmp_path / "state")

    assert live.read_text(encoding="utf-8") == assemble(
        [
            HEADER,
            render_block(*FAMILY_BLOCKS[0]),
            [loose],
            EDCG_BLOCK,
        ]
    )

    remove_tmp = tmp_path / "remove"
    live = write_live(remove_tmp, assemble(live_blocks))
    family = write_family(remove_tmp, "")
    push_events_family(family, live, remove_tmp / "state")

    assert live.read_text(encoding="utf-8") == assemble(
        [HEADER, [loose], EDCG_BLOCK]
    )


def test_push_preserves_user_comment_above_attribution_pair(tmp_path):
    user_comment = "<!-- user note kept above the attribution pair -->"
    live_blocks = [
        HEADER,
        [user_comment, *old_fc_block()],
        EDCG_BLOCK,
    ]
    live = write_live(tmp_path, assemble(live_blocks))
    family = write_family(tmp_path, family_text([FAMILY_BLOCKS[0]]))

    push_events_family(family, live, tmp_path / "state")

    expected_replace = "\n".join(
        [
            *HEADER,
            "",
            user_comment,
            *render_block(*FAMILY_BLOCKS[0]),
            "",
            *EDCG_BLOCK,
        ]
    ) + "\n"
    assert live.read_text(encoding="utf-8") == expected_replace

    remove_tmp = tmp_path / "remove"
    live = write_live(remove_tmp, assemble(live_blocks))
    family = write_family(remove_tmp, "")
    push_events_family(family, live, remove_tmp / "state")

    expected_remove = "\n".join(
        [
            *HEADER,
            "",
            user_comment,
            "",
            *EDCG_BLOCK,
        ]
    ) + "\n"
    assert live.read_text(encoding="utf-8") == expected_remove


def test_push_carries_replace_line_from_family(tmp_path):
    family = write_family(
        tmp_path,
        family_text([FAMILY_BLOCKS[0]], replace_shipped=True),
    )
    live = write_live(tmp_path)

    push_events_family(family, live, tmp_path / "state")

    lines = live.read_text(encoding="utf-8").splitlines()
    tag_index = lines.index("@FleetCarrierOwnerWelcome")
    assert lines[tag_index + 1] == "REPLACE"
    assert lines[tag_index + 2] == (
        "[<fccaptain>] (forcetannoy) Welcome aboard, <cmdrname>."
    )


# ---------------------------------------------------------------------------
# Unchanged / no-op
# ---------------------------------------------------------------------------


def test_push_unchanged_is_noop(tmp_path):
    text = family_text()
    family = write_family(tmp_path, text)
    live = write_live(tmp_path, text)
    original = live.read_bytes()

    result = push_events_family(family, live, tmp_path / "state")

    assert result.unchanged is True
    assert result.bytes_written == 0
    assert result.blocks_written == 2
    assert result.backup_path is None
    assert result.commit_hash is None
    assert result.runtime_repo is False
    assert live.read_bytes() == original
    assert not backups_dir(tmp_path).exists()


def test_push_noop_does_not_check_dirty_tree(tmp_path):
    text = family_text()
    family = write_family(tmp_path, text)
    custom_dir = init_git_runtime(tmp_path, live_text=text)
    (custom_dir / "unrelated-dirty.txt").write_text("dirty\n", encoding="utf-8")
    before = run_git(custom_dir, "rev-parse", "HEAD").strip()

    result = push_events_family(family, live_path(tmp_path), tmp_path / "state")

    assert result.unchanged is True
    assert result.bytes_written == 0
    assert result.runtime_repo is True
    assert result.commit_hash is None
    assert run_git(custom_dir, "rev-parse", "HEAD").strip() == before
    assert "unrelated-dirty.txt" in porcelain_status(custom_dir)


# ---------------------------------------------------------------------------
# Git-backed runtime repo
# ---------------------------------------------------------------------------


def test_push_git_backed_commits_with_subject_and_trailer(tmp_path):
    family = write_family(tmp_path)
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    before = run_git(custom_dir, "rev-parse", "HEAD").strip()

    result = push_events_family(
        family, live, tmp_path / "state", co_author=CO_AUTHOR
    )

    assert result.runtime_repo is True
    assert result.backup_path is None
    assert result.unchanged is False
    assert result.bytes_written == len(live.read_bytes())
    assert result.blocks_written == 2
    assert result.commit_hash == run_git(
        custom_dir, "rev-parse", "--short", "HEAD"
    ).strip()
    assert run_git(custom_dir, "rev-parse", "HEAD").strip() != before
    assert run_git(custom_dir, "log", "-1", "--format=%s").strip() == (
        "feat: deploy fleet carrier events custom file"
    )
    assert RUNTIME_COMMIT_SUBJECT == (
        "feat: deploy fleet carrier events custom file"
    )
    message = commit_message(custom_dir)
    assert message.startswith(
        f"{RUNTIME_COMMIT_SUBJECT}\n\nCo-authored-by: {CO_AUTHOR}"
    )
    assert files_in_last_commit(custom_dir) == [LIVE_NAME]
    assert porcelain_status(custom_dir) == ""
    assert not backups_dir(tmp_path).exists()
    assert not (custom_dir / "backups").exists()


def test_push_git_backed_refuses_dirty_tree(tmp_path):
    family = write_family(tmp_path)
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    original = live.read_bytes()
    before = run_git(custom_dir, "rev-parse", "HEAD").strip()
    (custom_dir / "stray-untracked.txt").write_text("x", encoding="utf-8")

    with pytest.raises(PushError) as raised:
        push_events_family(
            family, live, tmp_path / "state", co_author=CO_AUTHOR
        )

    assert "dirty" in raised.value.error.lower()
    assert "stray-untracked.txt" in raised.value.error
    assert live.read_bytes() == original
    assert run_git(custom_dir, "rev-parse", "HEAD").strip() == before
    assert not backups_dir(tmp_path).exists()


@pytest.mark.parametrize("co_author", [None, "", "   ", "a\nb", "a\rb"])
def test_push_git_backed_requires_co_author_when_auto_commit(
    tmp_path, co_author
):
    family = write_family(tmp_path)
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    original = live.read_bytes()
    before = run_git(custom_dir, "rev-parse", "HEAD").strip()

    with pytest.raises(PushError):
        push_events_family(
            family, live, tmp_path / "state", co_author=co_author
        )

    assert live.read_bytes() == original
    assert run_git(custom_dir, "rev-parse", "HEAD").strip() == before
    assert porcelain_status(custom_dir) == ""
    assert not backups_dir(tmp_path).exists()


def test_push_git_backed_auto_commit_off_writes_without_commit(tmp_path):
    family = write_family(tmp_path)
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    before = run_git(custom_dir, "rev-parse", "HEAD").strip()

    result = push_events_family(
        family,
        live,
        tmp_path / "state",
        auto_commit=False,
    )

    assert result.runtime_repo is True
    assert result.commit_hash is None
    assert result.unchanged is False
    assert result.backup_path is None
    assert result.bytes_written == len(live.read_bytes())
    assert run_git(custom_dir, "rev-parse", "HEAD").strip() == before
    status = porcelain_status(custom_dir)
    assert LIVE_NAME in status
    assert not backups_dir(tmp_path).exists()
    assert not (custom_dir / "backups").exists()


def test_push_git_commit_failure_restores_previous_live_and_unstages(
    tmp_path, monkeypatch
):
    family = write_family(tmp_path)
    custom_dir = init_git_runtime(tmp_path)
    live = live_path(tmp_path)
    original = live.read_bytes()
    before = run_git(custom_dir, "rev-parse", "HEAD").strip()

    def fake_commit(repo_root, live_path_arg, co_author, subject=None):
        run_git(repo_root, "add", "--", live_path_arg.name)
        raise PushError("simulated commit failure", "simulated fix")

    monkeypatch.setattr(writer, "commit_live_file", fake_commit)

    with pytest.raises(PushError) as raised:
        push_events_family(
            family, live, tmp_path / "state", co_author=CO_AUTHOR
        )

    assert raised.value.error == "simulated commit failure"
    assert raised.value.fix == "simulated fix"
    assert live.read_bytes() == original
    assert run_git(custom_dir, "rev-parse", "HEAD").strip() == before
    assert porcelain_status(custom_dir) == ""
    assert not backups_dir(tmp_path).exists()


# ---------------------------------------------------------------------------
# Non-git backups, collision, newline
# ---------------------------------------------------------------------------


def test_push_non_git_backs_up_nonempty_live_and_names_backup(tmp_path):
    family = write_family(tmp_path)
    live = write_live(tmp_path)
    original = live.read_bytes()

    result = push_events_family(family, live, tmp_path / "state")

    assert result.backup_path is not None
    assert BACKUP_RE.search(str(result.backup_path))
    assert result.backup_path.read_bytes() == original
    assert result.backup_path.parent == backups_dir(tmp_path)

    # Missing live file: no backup, written with os.linesep.
    missing_tmp = tmp_path / "missing"
    family2 = write_family(missing_tmp)
    live2 = live_path(missing_tmp)
    result2 = push_events_family(family2, live2, missing_tmp / "state")
    assert result2.backup_path is None
    data = live2.read_bytes()
    expected = family_text().replace("\n", os.linesep).encode("utf-8")
    assert data == expected
    assert not (missing_tmp / "state" / "backups").exists()

    # 0-byte live file: no backup.
    empty_tmp = tmp_path / "empty"
    family3 = write_family(empty_tmp)
    live3 = live_path(empty_tmp)
    live3.parent.mkdir(parents=True, exist_ok=True)
    live3.write_bytes(b"")
    result3 = push_events_family(family3, live3, empty_tmp / "state")
    assert result3.backup_path is None
    assert live3.read_bytes() == expected
    assert not (empty_tmp / "state" / "backups").exists()


def test_push_backup_collision_suffix(tmp_path, monkeypatch):
    monkeypatch.setattr(writer, "_utc_stamp", lambda: "20260101T000000")
    family = write_family(tmp_path)
    live = write_live(tmp_path)

    first = push_events_family(family, live, tmp_path / "state")
    write_family(tmp_path, family_text([FAMILY_BLOCKS[0]]))
    second = push_events_family(family, live, tmp_path / "state")

    assert first.backup_path.name == (
        "EDCoPilot.SpeechExtensions.Custom.20260101T000000.txt"
    )
    assert second.backup_path.name == (
        "EDCoPilot.SpeechExtensions.Custom.20260101T000000-1.txt"
    )
    assert second.backup_path.read_bytes() != first.backup_path.read_bytes()
    assert first.backup_path.exists()


def test_push_preserves_dominant_newline(tmp_path):
    # CRLF live stays CRLF.
    crlf_tmp = tmp_path / "crlf"
    family = write_family(crlf_tmp)
    live = write_live(crlf_tmp, assemble(base_blocks(), newline="\r\n"))
    push_events_family(family, live, crlf_tmp / "state")
    data = live.read_bytes()
    assert b"\r\n" in data
    assert data.replace(b"\r\n", b"").count(b"\n") == 0

    # LF live stays LF.
    lf_tmp = tmp_path / "lf"
    family = write_family(lf_tmp)
    live = write_live(lf_tmp)
    push_events_family(family, live, lf_tmp / "state")
    data = live.read_bytes()
    assert b"\r\n" not in data
    assert b"\n" in data
