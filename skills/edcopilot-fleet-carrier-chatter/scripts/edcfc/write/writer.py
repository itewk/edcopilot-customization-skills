"""The fleet-carrier-events writer and content reader.

Thin adapter over :mod:`edcshared.events_writer` binding this skill's owned
tags, wording, validators, exception/result classes and runtime-git helpers.
The writer turns a payload (the complete fleet-carrier-events content set)
into the generated events family file. Rendering is pure and exact::

    <!-- Prompted-By: <commander>
    <!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-fleet-carrier-chatter@<version>
    @<OwnedTag>
    REPLACE                (only when rules.replace_shipped is true)
    <phrase line 1>
    <phrase line 2>

Blocks are separated by exactly one blank line; the file ends with exactly one
trailing newline; an empty block list renders as ``""``. The events family has
no manifest: the family file and the rules are the state, and each block's
provenance lives in its two-line attribution pair.

Before anything is written, the payload schema and the configured events rules
are validated (every problem is an ``(error, fix)`` pair in
:class:`EventsPayloadError`), and the rendered text is run through
:func:`edcfc.validate.checks.validate_events_content` (``live=False``); any
error-level finding refuses the write with nothing touched. The family file is
written atomically as UTF-8 without BOM, preserving the existing family file's
dominant newline (a new file uses ``os.linesep``).

:func:`read_events_content` is the inverse for maintenance: it parses the
family file, raises :class:`EventsContentError` for any parser finding, and
returns each block's tag, phrase lines (``REPLACE`` excluded) and attribution
provenance plus per-tag phrase counts.

:func:`push_events_family` surgically reconciles the owned-tag blocks in the
shared live custom file: it replaces our attributed live regions in place,
appends missing family blocks at EOF, removes our regions for owned tags
absent from the family, refuses a conflicting owned-tag live block without
our attribution or a duplicate attributed block for the same owned tag, and
preserves every other line (header comments, user comments, loose lines after
a blank, user tokens, edcg/edcsc/edcph blocks) verbatim. The runtime
git-backed deploy flow mirrors the sibling skills' push (clean tree,
co-author validation, atomic write, trailer commit with
:data:`edcfc.write.runtime_git.RUNTIME_COMMIT_SUBJECT`, restore/unstage on
failure), and non-git folders back up non-empty previous live bytes under
``<backup_dir>/backups/``.

:func:`refresh_generated_readme` copies the skill's shared ``generated/``
README template into the content root's generated folder.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from edcfc.common.attribution import (
    ATTRIBUTION_SKILL,
    render_attribution,
)
from edcfc.state.rules import Rules, rules_problems
from edcfc.state.tags import OWNED_TAGS
from edcfc.validate.checks import (
    Finding,
    parse_events_file,
    validate_events_content,
)
from edcfc.write.runtime_git import (
    RUNTIME_COMMIT_SUBJECT,
    PushError,
    commit_live_file,
    ensure_clean,
    is_git_repo,
    unstage_live_file,
    validate_co_author,
)
from edcshared import events_writer as _events_writer
from edcshared.fileio import (
    atomic_write_bytes,
    backup_bytes,
    dominant_newline,
    existing_file_text,
    normalize_provenance,
    provenance_field,
    refresh_readme,
    utc_stamp,
)

# The fix hint paired with every validation error finding on a write refusal.
_CONTENT_FIX = "fix the fleet-carrier content or rules so this finding clears"

# The live custom file's basename without extension; backup names derive from it.
_BACKUP_BASE_EVENTS = "EDCoPilot.SpeechExtensions.Custom"

# The UTF-8 BOM: output never writes one, and reads tolerate an input one.
_BOM = b"\xef\xbb\xbf"

# The generated/README.md template this skill ships beside its scripts.
_ASSET = Path(__file__).resolve().parents[3] / "assets" / "generated-readme.md"


class EventsPayloadError(Exception):
    """An invalid events payload or refused write, with ``(error, fix)`` pairs."""

    def __init__(self, errors: list[tuple[str, str]]):
        super().__init__("invalid fleet-carrier-events payload")
        self.errors = errors


class EventsContentError(Exception):
    """An events family file that cannot be parsed, carrying its findings."""

    def __init__(self, findings: list[Finding]):
        super().__init__("cannot read the fleet-carrier-events content")
        self.findings = findings


@dataclass
class EventsWriteResult:
    """What ``write_events_content`` wrote and counted."""

    file_path: Path
    blocks_written: int
    tags: dict[str, int]


@dataclass
class EventsPushResult:
    """What ``push_events_family`` deployed, committed or backed up.

    ``backup_path`` is set only for a non-git live folder with non-empty prior
    live content; ``commit_hash`` is the runtime repository's new short hash
    when a runtime commit was made; ``unchanged`` marks a no-op push whose
    rebuilt live bytes already equalled the live file; ``runtime_repo`` reports
    whether the live file's folder is itself a git repository.
    """

    file_path: Path
    backup_path: Path | None
    bytes_written: int
    blocks_written: int
    commit_hash: str | None = None
    unchanged: bool = False
    runtime_repo: bool = False


@dataclass
class ReadEventsBlock:
    """One parsed tag block read back from the events family file."""

    tag: str
    lines: list[str]
    provenance: dict | None


@dataclass
class EventsContentResult:
    """What ``read_events_content`` observed in the events family file."""

    present: bool
    family_path: Path
    blocks: list[ReadEventsBlock]
    tags: dict[str, int]


# ---------------------------------------------------------------------------
# Provenance and file helpers
# ---------------------------------------------------------------------------


# Shared file-io helpers, kept under this module's historical names so callers
# and tests can still resolve (and monkeypatch) them here.
_provenance_field = provenance_field
_normalize_provenance = normalize_provenance
_existing_family_text = existing_file_text
_dominant_newline = dominant_newline
_atomic_write_bytes = atomic_write_bytes


# The backup timestamp: UTC ``YYYYMMDDTHHMMSS`` (sortable, ASCII).
_utc_stamp = utc_stamp


# ---------------------------------------------------------------------------
# Payload validation
# ---------------------------------------------------------------------------


def validate_events_payload(payload) -> list[tuple[str, str]]:
    """Every problem with ``payload`` as an ``(error, fix)`` pair."""
    return _events_writer.validate_payload(payload, spec=_SPEC)


def _validate_tag(block: dict, index: int) -> list[tuple[str, str]]:
    """Schema errors for one block's ``tag`` field."""
    return _events_writer._validate_tag(block, index, spec=_SPEC)


def _validate_block(block, index: int) -> list[tuple[str, str]]:
    """Schema errors for ``blocks[index]``."""
    return _events_writer._validate_block(block, index, spec=_SPEC)


def _validate_provenance(provenance, where: str) -> list[tuple[str, str]]:
    """Schema errors for one provenance object at ``where``."""
    return _events_writer._validate_provenance(provenance, where)


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def render_events_family(
    blocks: list[dict],
    *,
    replace_shipped: bool,
    version: str,
    newline: str = "\n",
) -> str:
    """Render resolved blocks into the events family file's text."""
    return _events_writer.render_family(
        blocks,
        replace_shipped=replace_shipped,
        version=version,
        newline=newline,
        spec=_SPEC,
    )


# ---------------------------------------------------------------------------
# write_events_content
# ---------------------------------------------------------------------------


def write_events_content(
    payload: dict,
    *,
    family_path: Path,
    rules: Rules,
    master_tokens: Mapping[str, set[str]],
    master_voices: Mapping[str, set[str]],
    master_present: bool,
    default_prompted_by: str | None,
    version: str,
) -> EventsWriteResult:
    """Validate ``payload`` and write the events family file."""
    return _events_writer.write_family(
        payload,
        family_path=family_path,
        rules=rules,
        master_tokens=master_tokens,
        master_voices=master_voices,
        master_present=master_present,
        default_prompted_by=default_prompted_by,
        version=version,
        spec=_SPEC,
    )


# ---------------------------------------------------------------------------
# read_events_content
# ---------------------------------------------------------------------------


def read_events_content(family_path: Path) -> EventsContentResult:
    """Read the generated events family file into structured content."""
    return _events_writer.read_family(family_path, spec=_SPEC)


# ---------------------------------------------------------------------------
# push_events_family
# ---------------------------------------------------------------------------


def _family_renderings(family_text: str) -> dict[str, list[str]]:
    """The owned-tag blocks of the family file, in family-file order."""
    return _events_writer.family_renderings(family_text, spec=_SPEC)


def _is_comment_line(line: str) -> bool:
    return _events_writer._is_comment_line(line)


def _owned_region_span(
    lines: list[str], tag_index: int
) -> tuple[int, int]:
    """The live region of an owned tag: its attribution pair, tag and content."""
    return _events_writer._owned_region_span(lines, tag_index)


def _rebuild_live(
    lines: list[str], renderings: dict[str, list[str]]
) -> list[str]:
    """Reconcile owned-tag regions in place and append the missing blocks."""
    return _events_writer._rebuild_live(lines, renderings, spec=_SPEC)


def _check_live_conflicts(live_text: str) -> None:
    """Refuse an owned-tag live block not attributed to us, or a duplicate."""
    return _events_writer._check_live_conflicts(live_text, spec=_SPEC)


def _backup_events(raw: bytes, backup_dir: Path) -> Path:
    """Write previous live bytes into ``<backup_dir>/backups/`` (non-git only).

    The name is ``EDCoPilot.SpeechExtensions.Custom.<stamp>.txt`` with the UTC
    stamp from :func:`_utc_stamp`; a same-second collision takes a ``-1``,
    ``-2`` ... suffix rather than overwriting an earlier backup.
    """
    return backup_bytes(
        raw,
        backup_dir / "backups",
        base_name=_BACKUP_BASE_EVENTS,
        stamp=_utc_stamp(),
    )


def push_events_family(
    family_path: Path,
    live_path: Path,
    backup_dir: Path,
    *,
    auto_commit: bool = True,
    co_author: str | None = None,
) -> EventsPushResult:
    """Surgically deploy owned-tag family blocks into the shared live file."""
    return _events_writer.push_family(
        family_path,
        live_path,
        backup_dir,
        auto_commit=auto_commit,
        co_author=co_author,
        spec=_SPEC,
    )


# ---------------------------------------------------------------------------
# Shared generated/README.md refresh
# ---------------------------------------------------------------------------


def refresh_generated_readme(readme_path: Path) -> None:
    """Refresh ``<content_root>/generated/README.md`` from the shipped asset.

    Copies the skill's ``assets/generated-readme.md`` template byte-for-byte
    into the generated folder, creating parent directories if needed. All
    skills ship the same template, so the last writer wins harmlessly and
    the copy is idempotent.
    """
    refresh_readme(readme_path, _ASSET, atomic=False)


# ---------------------------------------------------------------------------
# Spec factories and hooks
# ---------------------------------------------------------------------------


def _make_write_result(
    *, file_path, blocks_written, tags, warnings
) -> EventsWriteResult:
    del warnings
    return EventsWriteResult(
        file_path=file_path, blocks_written=blocks_written, tags=tags
    )


def _make_read_block(*, tag, lines, provenance) -> ReadEventsBlock:
    return ReadEventsBlock(tag=tag, lines=lines, provenance=provenance)


def _make_content_result(
    *, present, family_path, blocks, tags
) -> EventsContentResult:
    return EventsContentResult(
        present=present, family_path=family_path, blocks=blocks, tags=tags
    )


def _make_push_result(
    *,
    file_path,
    backup_path,
    bytes_written,
    blocks_written,
    commit_hash,
    unchanged,
    runtime_repo,
) -> EventsPushResult:
    return EventsPushResult(
        file_path=file_path,
        backup_path=backup_path,
        bytes_written=bytes_written,
        blocks_written=blocks_written,
        commit_hash=commit_hash,
        unchanged=unchanged,
        runtime_repo=runtime_repo,
    )


_SPEC = _events_writer.EventsWriterSpec(
    attribution_skill=ATTRIBUTION_SKILL,
    tag_kind="fleet-carrier tags",
    owned_tag_count=43,
    content_fix=_CONTENT_FIX,
    duplicate_fix="emit exactly one block per owned tag",
    target_zero_fix=None,
    runtime_commit_subject=RUNTIME_COMMIT_SUBJECT,
    require_nonempty_blocks=False,
    validate_owned_tags_in_payload=True,
    precheck_blocks=False,
    collect_warnings=False,
    refresh_readme_after_write=False,
    skip_leading_blank_on_leading_removal=False,
    owned_tags=frozenset(OWNED_TAGS),
    payload_error_cls=EventsPayloadError,
    content_error_cls=EventsContentError,
    push_error_cls=PushError,
    make_write_result=_make_write_result,
    make_read_block=_make_read_block,
    make_content_result=_make_content_result,
    make_push_result=_make_push_result,
    render_attribution=lambda a, b, c, d: render_attribution(a, b, c, d),
    parse_events_file=lambda text, *, live=False: parse_events_file(
        text, live=live
    ),
    validate_events_content=lambda text, rules, *, master_tokens,
    master_voices, master_present: validate_events_content(
        text,
        rules,
        master_tokens=master_tokens,
        master_voices=master_voices,
        master_present=master_present,
        live=False,
    ),
    rules_problems=lambda rules: rules_problems(rules, tags=OWNED_TAGS),
    effective_target=None,
    refresh_readme=lambda readme_path: refresh_generated_readme(readme_path),
    utc_stamp=lambda: _utc_stamp(),
    atomic_write_bytes=lambda path, data: _atomic_write_bytes(path, data),
    backup_bytes=lambda raw, backup_dir: _backup_events(raw, backup_dir),
    is_git_repo=lambda path: is_git_repo(path),
    ensure_clean=lambda repo_root: ensure_clean(repo_root),
    validate_co_author=lambda co_author, repo_root: validate_co_author(
        co_author, repo_root
    ),
    commit_live_file=lambda *a, **kw: commit_live_file(*a, **kw),
    unstage_live_file=lambda repo_root, live_path: unstage_live_file(
        repo_root, live_path
    ),
)
