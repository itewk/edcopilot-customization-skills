"""Push: the surgical, per-system deploy from the generated family file to the live file.

``edcg.py push --system <name>`` copies one system's authored blocks out of
``generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt`` and into
EDCoPilot's live custom file. It is the only edcg command that touches the live
file, so its contract is the conservative one:

- **Selection** is by the attribution marker: legacy closed markers carrying a
  ``system=<slug>`` field select by exact slug match (slugified with
  ``layout.slugify``); blocks whose marker has no ``system=`` field — including
  every block rendered with the current two-line pair — fall back to tag-name
  matching: the block is a target when its tag line contains the system name
  (case-insensitive substring).
- **Managed region** for a target tag in the live file starts at the tag's
  ``@`` line and ends at the next line that is (a) any ``@``-tag line, (b) a
  comment line (starts with ``<!--``), or (c) EOF. A run of
  provenance/attribution comment lines directly above a managed run is consumed
  with it, mirroring edcph's writer idempotence rule. Every other line is
  preserved verbatim; the dominant newline style is preserved.
- Target tags absent from the live file are appended at EOF (with their
  provenance comment). Target tags present in live but absent from the
  generated file are left untouched: push never drops content.
- The live file is backed up to ``<live folder>/backups/`` before writing
  (same convention as edcph); backups are machine-local and never committed to
  the content repo.
- When the live folder is a git repo and ``config.auto_commit``: commit
  ``edcg: deploy <system>`` with the co-author trailer in the RUNTIME repo.
  The content repo must not gain a commit from push.

The managed-region walk is ported from ``edcph/write/writer.py::_rebuild``
(copied, not imported: skills are self-contained by project rule). The port
differs from edcph in how blank lines interact with a managed region: the
edcg region rule enumerates its boundaries as (a) any ``@``-tag line, (b) a
comment line, (c) EOF, so a blank line *inside* the block content is an
ordinary content line and is replaced with the rendering. A blank line at the
very END of a consumed region (immediately before the next comment, ``@`` tag,
or EOF) is preserved as exactly one blank line when the rendering does not
itself end with a blank line. Blank lines outside a region are still preserved
verbatim.
"""

from __future__ import annotations

import datetime
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from edcg.common import config as config_module
from edcg.common.layout import (
    PROVENANCE_RE,
    _is_provenance_comment_line,
    resolve_custom_file,
    slugify,
    system_colonization_path,
)
from edcg.repo.gitrepo import GitRepo
from edcg.rules.validation import parse_kv

# The backup file's base name (edcph's ruling 5):
# EDCoPilot.SpeechExtensions.Custom.<timestamp>.txt
_BACKUP_BASE = "EDCoPilot.SpeechExtensions.Custom"


@dataclass(frozen=True)
class PushResult:
    """What one push did.

    ``file_path`` is the live custom file that was written; ``commit_hash`` the
    short hash of the runtime-repo deploy commit (None when the live folder is
    not a git repo, auto_commit is off, or there was nothing to commit);
    ``deployed_tags`` the number of distinct target tag lines deployed (each
    replaced in place or appended at EOF); ``backup_path`` the backup of the
    previous live file (None when the live file did not exist).
    """

    file_path: Path
    commit_hash: Optional[str]
    deployed_tags: int
    backup_path: Optional[Path]


# ---------------------------------------------------------------------------
# Line classification (ported from edcph/write/writer.py)
# ---------------------------------------------------------------------------


def _run_ends_above_managed(
    lines: list[str], index: int, target_tags: set[str]
) -> bool:
    """True when the comment run starting at ``index`` ends directly above a managed ``@`` line.

    Looks ahead over the whole consecutive run of provenance/attribution comment
    lines beginning at ``index``; if the line immediately after the run is a
    managed ``@`` line (its tag name is in ``target_tags``), the run belongs to
    that block and is consumed with it. The strict "directly above, no blank
    line between" rule holds: anything else below the run (a blank line, an
    unmanaged tag) breaks the connection, and every line of the run is then
    preserved verbatim.
    """
    end = index
    while end < len(lines) and _is_provenance_comment_line(lines[end].strip()):
        end += 1
    if end >= len(lines):
        return False
    nxt = lines[end].strip()
    if not nxt.startswith("@"):
        return False
    tag = nxt[1:].strip() or None
    return tag is not None and tag in target_tags


def _dominant_newline(text: str) -> str:
    """The file's dominant newline style: CRLF when at least as common as LF.

    A text with no newline at all takes the platform separator (a new file uses
    ``os.linesep``), mirroring edcph's writer.
    """
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    if crlf == 0 and lf == 0:
        return os.linesep
    return "\r\n" if crlf >= lf else "\n"


def _read_lines(path: Path) -> list[str]:
    """One file's lines: BOM stripped, CRLF normalised to LF, no trailing empty element.

    The final newline is a terminator, not a blank line: the writer re-adds it
    in the dominant style.
    """
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[len(b"\xef\xbb\xbf"):]
    text = data.decode("utf-8")
    text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


# ---------------------------------------------------------------------------
# Selection: which generated blocks are this system's targets?
# ---------------------------------------------------------------------------


def _select_target_blocks(
    generated_file: Path, system_name: str
) -> dict[str, list[str]]:
    """The target tag lines of one system in the generated family file.

    Returns an insertion-ordered map of tag name (the text after ``@``, the same
    key the managed-region walk uses) to the rendering that replaces the tag's
    region in the live file: the block's attribution comments (when they sit
    directly above the tag line — the two-line pair in order, or the legacy
    single line), the tag line, and the block's content lines up to the next
    ``@`` line, comment line or EOF — the same boundary rule the walk applies
    to the live file, so a pushed live file reads like the generated one.

    Selection scans the raw lines rather than ``parse_content``'s tag list on
    purpose: parse_content drops tag lines whose kind the rule set does not
    declare, and push must deploy every ``@`` line the generated file authors
    for the system, known kind or not. A legacy block is a target when its
    marker carries ``system=<slug>`` (slug = ``layout.slugify(system_name)``);
    a block whose marker has no ``system=`` field (the current two-line pair
    and pre-v2 content) is a target when its tag line contains the system
    name, case-insensitively.
    """
    lines = _read_lines(generated_file)
    target_slug = slugify(system_name)
    name_lower = system_name.lower()

    renderings: dict[str, list[str]] = {}
    marker_line: Optional[str] = None  # the last-seen provenance marker, raw
    marker_kv: dict = {}  # its parsed fields

    for index, line in enumerate(lines):
        stripped = line.strip()
        match = PROVENANCE_RE.match(stripped)
        if match:
            marker_line = stripped
            marker_kv = parse_kv(match.group("body"))
            continue
        if _is_provenance_comment_line(stripped):
            # The two-line pair shape carries no kv body and no system= field:
            # reset the marker state so the next @ tag falls through to
            # tag-name containment rather than inheriting a stale legacy
            # marker's fields.
            marker_line = None
            marker_kv = {}
            continue
        if not stripped.startswith("@"):
            continue

        # Selection: the marker's system= field wins; the pre-v2 fallback
        # (tag-name containment) applies only when the marker lacks the field.
        if marker_kv.get("system"):
            is_target = marker_kv["system"] == target_slug
        else:
            is_target = name_lower in stripped.lower()

        if not is_target:
            continue
        tag_name = stripped[1:].strip()
        if not tag_name or tag_name in renderings:
            continue

        # The rendering: the attribution comments when they sit directly above
        # the tag line, the tag line, then the content lines up to the next
        # boundary (any @-tag line, a comment line, or EOF). The pair shape's
        # lines are emitted in order (mirroring edcph's _render_block); the
        # legacy single-line marker keeps its original rendering.
        rendering: list[str] = []
        run_start = index
        while run_start > 0 and _is_provenance_comment_line(
            lines[run_start - 1].strip()
        ):
            run_start -= 1
        attribution_run = [lines[k].strip() for k in range(run_start, index)]
        if attribution_run and any(
            PROVENANCE_RE.match(line) is None for line in attribution_run
        ):
            rendering.extend(attribution_run)
        elif marker_line is not None and lines[index - 1].strip() == marker_line:
            rendering.append(marker_line)
        rendering.append(stripped)
        end = index + 1
        while end < len(lines):
            candidate = lines[end].strip()
            if candidate.startswith("@") or candidate.startswith("<!--"):
                break
            end += 1
        rendering.extend(lines[index + 1:end])
        renderings[tag_name] = rendering

    return renderings


# ---------------------------------------------------------------------------
# The managed-region walk (ported from edcph/write/writer.py::_rebuild)
# ---------------------------------------------------------------------------


def _rebuild(
    lines: list[str], renderings: dict[str, list[str]]
) -> tuple[list[str], set[str]]:
    """Replace the managed regions in place; keep every other line verbatim.

    ``renderings`` maps each managed tag name to the file lines that replace its
    region. A managed region starts at the target tag's ``@`` line and ends at
    the next line that is (a) any ``@``-tag line, (b) a comment line (starts
    with ``<!--``), or (c) EOF; the region is replaced by the rendering at the
    region's original position, and a second region for the same tag is consumed
    (de-duplicated). Everything else — EDCoPilot's header, user tokens, the
    sibling skill's blocks, blank lines outside a region — is preserved
    verbatim. A run of provenance/attribution comment lines sitting directly
    above a managed run is consumed with it, so re-pushing the same system does
    not grow the file's comments (mirrors edcph's writer).

    One or more trailing blank lines at the very end of a consumed region
    (immediately before the terminating boundary) collapse to exactly one
    blank line before that boundary when the rendering does not itself end
    with a blank line. Blank lines inside the block content are still replaced
    by the rendering.

    Returns the rebuilt lines and the set of preserved (unmanaged) tag names.
    """
    out: list[str] = []
    preserved: set[str] = set()
    emitted: set[str] = set()
    target_tags = set(renderings)
    current: Optional[str] = None  # the managed tag whose region we are in
    trailing_blank = False  # a blank line was the last line consumed in current

    def _rendering_ends_with_blank(tag: str) -> bool:
        rendering = renderings.get(tag) or []
        return bool(rendering) and not rendering[-1].strip()

    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("@"):
            if current is not None:
                if trailing_blank and not _rendering_ends_with_blank(current):
                    out.append("")
                current = None
                trailing_blank = False
            tag = stripped[1:].strip() or None
            if tag is not None and tag in target_tags:
                if tag not in emitted:
                    out.extend(renderings[tag])
                    emitted.add(tag)
                # The managed @ line and everything below it up to the next
                # boundary is consumed, not appended.
                current = tag
                trailing_blank = False
            else:
                out.append(line)
                if tag:
                    preserved.add(tag)
            continue
        if current is not None:
            # Inside a managed region: a comment line ends it (the pinned
            # boundary list); every other line (content, blank, UPDATEDB,
            # img_url=) is consumed. A run of provenance/attribution comment
            # lines ending directly above a managed run is consumed with it,
            # exactly as the out-of-region branch does — without that run
            # check, a later block's marker arriving while an earlier block's
            # region is still open would be appended here AND re-emitted inside
            # the later block's rendering, duplicating it on every push.
            if stripped.startswith("<!--"):
                if trailing_blank and not _rendering_ends_with_blank(current):
                    out.append("")
                current = None
                trailing_blank = False
                if _is_provenance_comment_line(stripped) and _run_ends_above_managed(
                    lines, index, target_tags
                ):
                    continue
                out.append(line)
            else:
                trailing_blank = stripped == ""
            continue
        if stripped.startswith("<!--"):
            # A run of provenance/attribution comment lines directly above a
            # managed run belongs to that run and is consumed with it; any other
            # comment is preserved.
            if _is_provenance_comment_line(stripped) and _run_ends_above_managed(
                lines, index, target_tags
            ):
                continue
            out.append(line)
            continue
        out.append(line)

    if current is not None and trailing_blank and not _rendering_ends_with_blank(current):
        out.append("")

    # Append the managed blocks not yet present, in generated-file order.
    for tag, rendering in renderings.items():
        if tag not in emitted:
            out.extend(rendering)
    return out, preserved


def _backup(raw: bytes, live_folder: Path) -> Path:
    """Copy the previous custom file's bytes into ``<live_folder>/backups/``.

    The name is ``EDCoPilot.SpeechExtensions.Custom.<stamp>.txt`` with the
    stamp ``YYYYMMDDTHHMMSS`` in UTC — deterministically sortable and ASCII
    (edcph's ruling 5). A name collision within the same second takes a ``-1``,
    ``-2`` ... suffix rather than overwriting an earlier backup.
    """
    backups = live_folder / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S")
    path = backups / f"{_BACKUP_BASE}.{stamp}.txt"
    counter = 0
    while path.exists():
        counter += 1
        path = backups / f"{_BACKUP_BASE}.{stamp}-{counter}.txt"
    path.write_bytes(raw)
    return path


def _append_co_author_trailer(message: str, co_author: Optional[str]) -> str:
    """Append a Co-authored-by trailer naming the harness and model(s)."""
    if not co_author:
        return message
    trailer = co_author.strip()
    if not trailer:
        return message
    return f"{message}\n\nCo-authored-by: {trailer}"


# ---------------------------------------------------------------------------
# The push entry point
# ---------------------------------------------------------------------------


def push_system(
    config: config_module.Config,
    system_name: str,
    commit_co_author: Optional[str] = None,
) -> PushResult:
    """Deploy one system's authored blocks from the generated family file into the live custom file.

    Args:
        config: The content repository's configuration; its root supplies the
            generated family file, and its ``auto_commit`` flag governs the
            runtime-repo commit.
        system_name: The system to push. Slugified (``layout.slugify``) for a
            legacy marker's ``system=<slug>`` match; blocks without the field
            (the current two-line pair and pre-v2 content) match when their tag
            line contains this name.
        commit_co_author: Optional trailer value naming the harness and model(s)
            that produced the content; the function prefixes it with
            ``Co-authored-by: ``.

    Returns:
        PushResult (see :class:`PushResult`).

    Raises:
        ValueError: When the generated family file is missing or holds no block
            for the system — both refusals carry an ``error:``/``fix:`` pair.
        FileNotFoundError: When EDCoPilot's custom-files folder cannot be
            resolved (``layout.resolve_custom_file``'s single failure answer).
    """
    generated_file = system_colonization_path(config)
    if not generated_file.is_file():
        raise ValueError(
            f"error: generated family file not found: {generated_file}\n"
            "fix: author the system's content first (edcg.py write-content); "
            "the generated family file is what push deploys"
        )

    renderings = _select_target_blocks(generated_file, system_name)
    if not renderings:
        raise ValueError(
            f"error: the generated family file holds no authored content for "
            f"system {system_name!r}\n"
            "fix: run edcg.py write-content for this system, or check the "
            "system name's spelling (push matches the tag line for the "
            "two-line pair, or a legacy marker's system=<slug> field)"
        )

    # The live file: resolve_custom_file's answer, reached through the same
    # environment the config was loaded from. A missing folder is its
    # FileNotFoundError, which the CLI reports as a refusal, never a traceback.
    live_file, _ = resolve_custom_file()

    # Read the existing file, if present; strip a BOM (edcph's Review Focus #3).
    original: Optional[bytes] = None
    if live_file.exists():
        original = live_file.read_bytes()
    raw: Optional[bytes] = original
    if raw is not None and raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[len(b"\xef\xbb\xbf"):]
    text = raw.decode("utf-8") if raw is not None else ""
    newline = _dominant_newline(text) if raw is not None else os.linesep

    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()  # the final newline is a terminator, not a blank line

    # Surgically replace the managed regions in place; append the absent ones.
    out, _preserved = _rebuild(lines, renderings)

    # Back up the previous file before writing (edcph's ruling 5). Backups are
    # machine-local: they live beside the live file, never in the content repo.
    backup_path: Optional[Path] = None
    if original is not None:
        backup_path = _backup(original, live_file.parent)

    # Write UTF-8 without BOM, in the dominant newline style.
    live_file.parent.mkdir(parents=True, exist_ok=True)
    data = newline.join(out)
    if out:
        data += newline
    live_file.write_bytes(data.encode("utf-8"))

    # Commit in the RUNTIME repo when it is a repo and auto_commit is on. The
    # content repo must not gain a commit from push: staging is scoped to the
    # live file alone, exactly as write_content scopes its own add.
    commit_hash = None
    if config.auto_commit and GitRepo.is_repo(live_file.parent):
        with GitRepo(live_file.parent) as repo:
            repo.add(str(live_file.resolve().relative_to(repo.path)))
            commit_message = f"edcg: deploy {system_name}"
            commit_message = _append_co_author_trailer(
                commit_message, commit_co_author
            )
            commit_hash = repo.commit(commit_message)

    return PushResult(
        file_path=live_file,
        commit_hash=commit_hash,
        deployed_tags=len(renderings),
        backup_path=backup_path,
    )


__all__ = ["PushResult", "push_system"]