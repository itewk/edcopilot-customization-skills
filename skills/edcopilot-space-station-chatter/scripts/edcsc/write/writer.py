"""The writer: payload validation, rendering, manifest and content reader.

The writer turns a payload (the complete conversation set for the generated
family file) into the generated family file plus its manifest. Rendering is
pure and exact, and the family file carries no comment lines (EDCoPilot
rejects comments; the file is copy-pasteable and its provenance lives in the
manifest):

- Each block is rendered as ``[example]``, the stripped speaker lines, and
  ``[\\example]``::

      [example]
      [<ship1>] ...
      [<ship2>] ...
      [\\example]

- The first line of a non-empty file is the first ``[example]`` block; the
  writer never emits a ``REPLACE`` line (EDCoPilot has no replace keyword
  for Space Chatter; custom content supplements the shipped chatter).
- Blocks are separated by exactly one blank line; the file ends with exactly
  one trailing newline and no trailing blank line.
- Provenance stored in the manifest follows the sibling writer's field
  normalization: each CR and LF becomes a space, the result is stripped, and
  a blank value reads ``unknown``. ``prompted_by`` falls back to
  ``default_prompted_by`` and then ``unknown``; any other characters are kept
  verbatim (provenance values are JSON, not comment text).
- The output is UTF-8 without BOM. The newline style is the existing family
  file's dominant newline (``\\r\\n`` when CRLF count >= LF-only count, else
  ``\\n``); a new file uses ``os.linesep``.

Before anything is written, the payload schema and the configured rules are
validated (every problem is an ``(error, fix)`` pair in :class:`PayloadError`)
and the rendered text is run through
:func:`edcsc.validate.checks.validate_content` with the manifest built from
the rendered block lines and their resolved provenance; any error-level
finding refuses the write with nothing touched. The family file is written
atomically (temp sibling + ``os.replace``) and the manifest through
:func:`save_manifest`.

:func:`read_content` is the inverse for maintenance: it parses the family
file, reports parse errors as :class:`ContentError`, and assigns each block
its theme and provenance from the manifest only when the manifest is present
and every block count and fingerprint matches.

:func:`push_family` deploys the family file verbatim to the live custom file
atomically. When the live file's folder is itself a git repository (the
runtime deployed-output repository), the changed live file is committed
there through :mod:`edcsc.write.runtime_git` with no timestamped backup: a
dirty runtime tree or missing ``--co-author`` trailer value refuses before
writing, only the live file is staged and committed, and a failed commit
restores the previous live bytes and unstages the path. Otherwise the
previous live bytes are backed up under ``<backup_dir>/backups/`` only when
they are non-empty (a missing or 0-byte live file is not backed up). An
unchanged live file is a no-op in either case. This skill owns the whole
Space Chatter custom file, so the push replaces it whole rather than
merging, and the family file is comment-free and copy-pasteable.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from edcsc.state.manifest import (
    Manifest,
    ManifestBlock,
    ManifestError,
    block_fingerprint,
    load_manifest,
    save_manifest,
)
from edcsc.state.rules import Rules, rules_problems
from edcsc.validate.checks import (
    Finding,
    parse_space_chatter,
    validate_content,
)
from edcsc.write.runtime_git import (
    PushError,
    commit_live_file,
    ensure_clean,
    is_git_repo,
    unstage_live_file,
    validate_co_author,
)

# The UTF-8 BOM: output never writes one, and reads tolerate an input one.
_BOM = b"\xef\xbb\xbf"

# The generated/README.md template this skill ships beside its scripts.
_ASSET = Path(__file__).resolve().parents[3] / "assets" / "generated-readme.md"

# The fix hint paired with every validation error finding on a write refusal.
_CONTENT_FIX = "fix the conversation content or rules so this finding clears"

# The live custom file's basename without extension; backup names derive from it.
_BACKUP_BASE = "EDCoPilot.SpaceChatter.Custom"


class PayloadError(Exception):
    """An invalid payload or refused write, carrying aggregated (error, fix) pairs."""

    def __init__(self, errors: list[tuple[str, str]]):
        super().__init__("invalid payload")
        self.errors = errors


class ContentError(Exception):
    """A generated family file that cannot be parsed, carrying its findings."""

    def __init__(self, findings: list[Finding]):
        super().__init__("cannot read the generated content")
        self.findings = findings


@dataclass
class WriteResult:
    """What ``write_content`` wrote and counted."""

    file_path: Path
    manifest_path: Path
    blocks_written: int
    themes: dict[str, int]


@dataclass
class ReadBlock:
    """One parsed conversation block read back from the family file."""

    theme: str | None
    lines: list[str]
    provenance: dict | None


@dataclass
class ContentResult:
    """What ``read_content`` observed in the generated family file."""

    present: bool
    family_path: Path
    blocks: list[ReadBlock]
    themes: dict[str, int]
    manifest_synced: bool


@dataclass
class PushResult:
    """What ``push_family`` deployed, committed or backed up.

    ``backup_path`` is set only for a non-git live folder with non-empty prior
    live content; ``commit_hash`` is the runtime repository's new short hash
    when a runtime commit was made; ``unchanged`` marks a no-op push whose
    live bytes already equalled the family bytes; ``runtime_repo`` reports
    whether the live file's folder is itself a git repository.
    """

    file_path: Path
    backup_path: Path | None
    bytes_written: int
    commit_hash: str | None = None
    unchanged: bool = False
    runtime_repo: bool = False


# ---------------------------------------------------------------------------
# Payload validation
# ---------------------------------------------------------------------------


def validate_payload(payload) -> list[tuple[str, str]]:
    """Every problem with ``payload`` as an ``(error, fix)`` pair.

    Empty means valid. Problems are aggregated, not fail-fast. The payload
    must be a dict with a ``blocks`` list; every block is a dict with a
    non-empty string ``theme`` and a non-empty list of non-empty string
    ``lines`` (blank-after-strip lines are rejected). ``provenance`` objects
    may appear at the top level and/or per block; each present object is a
    dict with non-empty string ``model`` and ``thinking_level`` and an
    optional string ``prompted_by`` (null/absent means "use the fallback").
    Any other characters are accepted in provenance values (they are stored
    in the manifest JSON, not rendered as comment text) and normalized when
    the manifest is built (CR/LF to a space, strip, blank to ``unknown``).
    Every block must have an effective provenance (its own or the top-level
    one). Unknown keys are ignored for forward compatibility.
    """
    errors: list[tuple[str, str]] = []
    if not isinstance(payload, dict):
        return [
            (
                f"the payload must be a JSON object, got "
                f"{type(payload).__name__}",
                'the payload must be an object with a "blocks" list and an '
                'optional "provenance" object',
            )
        ]

    blocks = payload.get("blocks")
    block_list: list | None = None
    if "blocks" not in payload or blocks is None:
        errors.append(
            (
                'the payload is missing the required field "blocks"',
                'add "blocks": [] (a list of conversation block objects) to '
                "the payload",
            )
        )
    elif not isinstance(blocks, list):
        errors.append(
            (
                f'"blocks" must be a list, got {type(blocks).__name__}',
                '"blocks" must be a JSON array of block objects',
            )
        )
    else:
        block_list = blocks

    top_provenance = payload.get("provenance")
    has_top = isinstance(top_provenance, dict)
    if top_provenance is not None:
        errors.extend(_validate_provenance(top_provenance, '"provenance"'))

    if block_list is not None:
        for index, block in enumerate(block_list):
            errors.extend(_validate_block(block, index))
            if not isinstance(block, dict):
                continue
            own_provenance = block.get("provenance")
            if own_provenance is not None:
                errors.extend(
                    _validate_provenance(
                        own_provenance, f'"blocks[{index}].provenance"'
                    )
                )
            if not isinstance(own_provenance, dict) and not has_top:
                errors.append(
                    (
                        f'"blocks[{index}]" has no effective provenance',
                        'add a "provenance" object with "model" and '
                        '"thinking_level" to the block or a top-level '
                        '"provenance" object to the payload',
                    )
                )
    return errors


def _validate_block(block, index: int) -> list[tuple[str, str]]:
    """Schema errors for ``blocks[index]``."""
    where = f'"blocks[{index}]"'
    if not isinstance(block, dict):
        return [
            (
                f"{where} must be a JSON object, got "
                f"{type(block).__name__}",
                'each block is {"theme": str, "lines": [str], '
                '"provenance": {...}}',
            )
        ]
    errors: list[tuple[str, str]] = []
    if "theme" not in block:
        errors.append(
            (
                f'{where} is missing the required field "theme"',
                f'add "theme": "<theme name>" to {where}',
            )
        )
    elif not isinstance(block["theme"], str):
        errors.append(
            (
                f'{where} "theme" must be a string, got '
                f"{type(block['theme']).__name__}",
                '"theme" must be a JSON string',
            )
        )
    elif not block["theme"].strip():
        errors.append(
            (
                f'{where} "theme" must be a non-empty string',
                'set "theme" to one of the configured theme names',
            )
        )

    if "lines" not in block:
        errors.append(
            (
                f'{where} is missing the required field "lines"',
                f'add "lines": ["[<ship1>] ..."] to {where}',
            )
        )
    elif not isinstance(block["lines"], list):
        errors.append(
            (
                f'{where} "lines" must be a list, got '
                f"{type(block['lines']).__name__}",
                '"lines" must be a JSON array of conversation line strings',
            )
        )
    elif not block["lines"]:
        errors.append(
            (
                f'{where} "lines" must not be empty',
                f'add at least one "[<speaker>] message" line to {where}',
            )
        )
    else:
        for line_index, line in enumerate(block["lines"]):
            if not isinstance(line, str):
                errors.append(
                    (
                        f'{where} "lines[{line_index}]" must be a string, '
                        f"got {type(line).__name__}",
                        "every line must be a JSON string",
                    )
                )
            elif "\r" in line or "\n" in line:
                errors.append(
                    (
                        f'{where} "lines[{line_index}]" must be one '
                        '"[<speaker>] message" line and must not contain '
                        "CR or LF",
                        'split it into separate block entries in "lines"',
                    )
                )
            elif not line.strip():
                errors.append(
                    (
                        f'{where} "lines[{line_index}]" must be a non-empty '
                        "string",
                        'remove blank lines or fill in the "[<speaker>] '
                        'message" text',
                    )
                )
    return errors


def _validate_provenance(provenance, where: str) -> list[tuple[str, str]]:
    """Schema errors for one provenance object at ``where``.

    Only the shape matters: ``model`` and ``thinking_level`` are required
    non-empty strings and ``prompted_by`` is an optional string. Values are
    JSON metadata in the manifest, so any characters are accepted.
    """
    if not isinstance(provenance, dict):
        return [
            (
                f"{where} must be a JSON object, got "
                f"{type(provenance).__name__}",
                f'{where} must carry "model" and "thinking_level" strings '
                '(and an optional "prompted_by")',
            )
        ]
    errors: list[tuple[str, str]] = []
    for field in ("model", "thinking_level"):
        if field not in provenance:
            errors.append(
                (
                    f'{where} is missing the required field "{field}"',
                    f'add "{field}": "..." to {where}',
                )
            )
        elif not isinstance(provenance[field], str):
            errors.append(
                (
                    f'{where} "{field}" must be a string, got '
                    f"{type(provenance[field]).__name__}",
                    f'"{field}" must be a JSON string',
                )
            )
        elif not provenance[field].strip():
            errors.append(
                (
                    f'{where} "{field}" must be a non-empty string',
                    f'give {where} a non-empty "{field}" value',
                )
            )
    prompted_by = provenance.get("prompted_by")
    if prompted_by is not None and not isinstance(prompted_by, str):
        errors.append(
            (
                f'{where} "prompted_by" must be a string, got '
                f"{type(prompted_by).__name__}",
                '"prompted_by" must be a JSON string (or omit it to use the '
                "configured commander name)",
            )
        )
    return errors


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _provenance_field(value) -> str:
    """Normalize one provenance value: CR/LF -> space, strip, blank -> unknown.

    Mirrors the sibling writer's comment-field normalization: every character
    of the value survives (emoji and other non-ASCII included) except that
    each CR and each LF becomes a space; the result is stripped and a blank
    value reads ``unknown``.
    """
    if value is None:
        return "unknown"
    cleaned = str(value).replace("\r", " ").replace("\n", " ").strip()
    return cleaned or "unknown"


def _normalize_provenance(
    provenance: dict, default_prompted_by: str | None
) -> dict:
    """Resolve and normalize one block's provenance for the manifest.

    ``prompted_by`` comes from the block's effective provenance, falling back
    to ``default_prompted_by`` and then ``unknown``. Every field is
    normalized with :func:`_provenance_field`; the result has the canonical
    ``prompted_by`` → ``model`` → ``thinking_level`` key order.
    """
    prompted_by = provenance.get("prompted_by")
    if prompted_by is None:
        prompted_by = default_prompted_by
    return {
        "prompted_by": _provenance_field(prompted_by),
        "model": _provenance_field(provenance.get("model")),
        "thinking_level": _provenance_field(provenance.get("thinking_level")),
    }


def render_family(
    blocks: list[dict],
    newline: str = "\n",
) -> str:
    """Render resolved blocks into the generated family file's text.

    Each block supplies its stripped ``lines``. Space Chatter files carry no
    comment lines (EDCoPilot rejects them), so a block is only ``[example]``,
    its lines and ``[\\example]``; per-block provenance lives in the manifest
    instead of in ``blocks``. The first line is the first ``[example]`` (no
    ``REPLACE`` line: EDCoPilot has no replace keyword for Space Chatter);
    blocks are separated by exactly one blank line; the file ends with
    exactly one trailing newline and no trailing blank line.
    """
    all_lines: list[str] = []
    for index, block in enumerate(blocks):
        if index > 0:
            all_lines.append("")
        all_lines.append("[example]")
        all_lines.extend(str(line).strip() for line in block.get("lines", []))
        all_lines.append("[\\example]")
    if not all_lines:
        return ""
    return newline.join(all_lines) + newline


# ---------------------------------------------------------------------------
# write_content
# ---------------------------------------------------------------------------


def _existing_family_text(family_path: Path) -> str | None:
    """The existing family file's text without BOM, or None when absent."""
    try:
        raw = family_path.read_bytes()
    except FileNotFoundError:
        return None
    return raw.removeprefix(_BOM).decode("utf-8")


def _dominant_newline(text: str | None) -> str:
    """CRLF when at least as common as LF, else LF; a new file uses os.linesep."""
    if text is None:
        return os.linesep
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    if crlf == 0 and lf == 0:
        return os.linesep
    return "\r\n" if crlf >= lf else "\n"


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path`` atomically via a temp sibling and os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temporary = Path(temp_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        os.replace(temporary, path)
    except BaseException:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def write_content(
    payload: dict,
    *,
    family_path: Path,
    manifest_path: Path,
    rules: Rules,
    master_tokens: set[str],
    master_present: bool,
    default_prompted_by: str | None,
) -> WriteResult:
    """Validate ``payload`` and write the generated family file + manifest.

    Refuses with :class:`PayloadError` before touching any file when the
    payload schema is invalid, the configured rules have problems, or
    :func:`validate_content` reports any error-level finding on the rendered
    text (including over- and under-target theme counts, total and turn
    mismatches, unknown themes/tokens, banned or canon terms, duplicates,
    malformed/ASCII lines and comment or ``REPLACE`` lines). The rendered
    family is comment-free; each manifest block records its theme,
    fingerprint and normalized provenance (effective block provenance, else
    top-level provenance; ``prompted_by`` falls back to
    ``default_prompted_by`` then ``unknown``). The manifest is saved via
    :func:`save_manifest`; the family
    file is written atomically as UTF-8 without BOM.
    """
    errors = validate_payload(payload)
    if errors:
        raise PayloadError(errors)
    problems = rules_problems(rules)
    if problems:
        raise PayloadError(problems)

    top_provenance = payload.get("provenance")
    resolved: list[dict] = []
    manifest_blocks: list[ManifestBlock] = []
    theme_counts: dict[str, int] = {}
    for block in payload["blocks"]:
        theme = block["theme"].strip()
        own = block.get("provenance")
        provenance = own if isinstance(own, dict) else top_provenance
        lines = [line.strip() for line in block["lines"]]
        resolved.append({"theme": theme, "lines": lines})
        manifest_blocks.append(
            ManifestBlock(
                theme=theme,
                fingerprint=block_fingerprint(lines),
                provenance=_normalize_provenance(
                    provenance, default_prompted_by
                ),
            )
        )
        theme_counts[theme] = theme_counts.get(theme, 0) + 1

    manifest = Manifest(blocks=manifest_blocks)

    validation_text = render_family(resolved, newline="\n")
    findings = validate_content(
        validation_text,
        rules,
        master_tokens=master_tokens,
        master_present=master_present,
        manifest=manifest,
        live=False,
    )
    error_findings = [
        finding for finding in findings if finding.level == "error"
    ]
    if error_findings:
        raise PayloadError(
            [(finding.message, _CONTENT_FIX) for finding in error_findings]
        )

    newline = _dominant_newline(_existing_family_text(family_path))
    text = render_family(resolved, newline=newline)
    _atomic_write_bytes(family_path, text.encode("utf-8"))
    save_manifest(manifest_path, manifest)

    return WriteResult(
        file_path=family_path,
        manifest_path=manifest_path,
        blocks_written=len(resolved),
        themes=theme_counts,
    )


# ---------------------------------------------------------------------------
# push_family
# ---------------------------------------------------------------------------


def _utc_stamp() -> str:
    """The backup timestamp: UTC ``YYYYMMDDTHHMMSS`` (sortable, ASCII)."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")


def _backup(raw: bytes, backup_dir: Path) -> Path:
    """Write previous live bytes into ``<backup_dir>/backups/`` (non-git only).

    Used only for a non-git runtime folder; the caller skips this when the
    previous live file is missing or empty (0 bytes). The name is
    ``EDCoPilot.SpaceChatter.Custom.<stamp>.txt`` with the stamp from
    :func:`_utc_stamp` (UTC); a collision within the same second takes a
    ``-1``, ``-2`` ... suffix rather than overwriting an earlier backup.
    """
    backups = backup_dir / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = _utc_stamp()
    path = backups / f"{_BACKUP_BASE}.{stamp}.txt"
    counter = 0
    while path.exists():
        counter += 1
        path = backups / f"{_BACKUP_BASE}.{stamp}-{counter}.txt"
    path.write_bytes(raw)
    return path


def push_family(
    family_path: Path,
    live_path: Path,
    backup_dir: Path,
    *,
    auto_commit: bool = True,
    co_author: str | None = None,
) -> PushResult:
    """Deploy the generated family file's bytes to the live custom file.

    Raises :class:`FileNotFoundError` when the family file is missing and
    :class:`PushError` for the runtime-repository refusals.

    The runtime repository is the live file's own folder when it directly
    contains ``.git`` (no parent search). For a git-backed folder:

    - A dirty runtime tree (``git status --porcelain --untracked-files=all``
      non-empty) refuses before any write.
    - With ``auto_commit`` true, a non-blank single-line ``co_author`` (the
      ``Co-authored-by:`` trailer value) is required before any write; the
      live bytes are written atomically, only the live file is staged and
      committed (subject ``feat: deploy space chatter custom file`` plus the
      trailer), and the new short commit hash is returned. No timestamped
      backup is created. If staging or committing fails, the previous live
      bytes are restored (or a newly created live file removed), the live
      path is unstaged best-effort, and the :class:`PushError` re-raises.
    - With ``auto_commit`` false the live bytes are written with no commit
      and no backup; the runtime repository is left dirty for the agent to
      commit and push.

    For a non-git folder the previous live bytes are backed up under
    ``<backup_dir>/backups/`` only when they are non-empty (missing or 0-byte
    live files are not backed up), then the family bytes are written.

    When the live bytes already equal the family bytes the function returns
    ``unchanged=True`` with ``bytes_written=0`` after no write, backup,
    commit or dirty-tree check. In every case the family bytes are written
    verbatim (temp sibling plus ``os.replace``, parents created) with no
    newline or BOM translation and no comment stripping: the CLI validates
    the comment-free family file before calling this helper.
    """
    data = family_path.read_bytes()
    original: bytes | None
    try:
        original = live_path.read_bytes()
    except FileNotFoundError:
        original = None

    runtime_repo = is_git_repo(live_path.parent)
    if original == data:
        return PushResult(
            file_path=live_path,
            backup_path=None,
            bytes_written=0,
            commit_hash=None,
            unchanged=True,
            runtime_repo=runtime_repo,
        )

    if runtime_repo:
        repo_root = live_path.parent
        ensure_clean(repo_root)
        validated_co_author: str | None = None
        if auto_commit:
            validated_co_author = validate_co_author(co_author, repo_root)
        _atomic_write_bytes(live_path, data)
        if not auto_commit:
            return PushResult(
                file_path=live_path,
                backup_path=None,
                bytes_written=len(data),
                commit_hash=None,
                unchanged=False,
                runtime_repo=True,
            )
        assert validated_co_author is not None
        try:
            commit_hash = commit_live_file(
                repo_root, live_path, validated_co_author
            )
        except PushError:
            try:
                if original is not None:
                    _atomic_write_bytes(live_path, original)
                else:
                    live_path.unlink(missing_ok=True)
            finally:
                unstage_live_file(repo_root, live_path)
            raise
        return PushResult(
            file_path=live_path,
            backup_path=None,
            bytes_written=len(data),
            commit_hash=commit_hash,
            unchanged=False,
            runtime_repo=True,
        )

    backup_path = _backup(original, backup_dir) if original else None
    _atomic_write_bytes(live_path, data)
    return PushResult(
        file_path=live_path,
        backup_path=backup_path,
        bytes_written=len(data),
        commit_hash=None,
        unchanged=False,
        runtime_repo=False,
    )


# ---------------------------------------------------------------------------
# read_content
# ---------------------------------------------------------------------------


def read_content(family_path: Path, manifest_path: Path) -> ContentResult:
    """Read the generated family file and manifest into structured content.

    A missing family file yields ``present=False`` with no blocks and no
    themes. Parse errors raise :class:`ContentError` carrying the parser's
    findings. The manifest is synced only when it is present, has the same
    block count as the file, and every block's fingerprint matches; when
    unsynced every block has ``theme=None``, ``provenance=None`` and
    ``themes={}``. A synced manifest supplies each block's theme, provenance
    (which may be ``None`` for a legacy entry) and the per-theme counts.
    Provenance always comes from the manifest, never from comment parsing.
    """
    text = _existing_family_text(family_path)
    if text is None:
        return ContentResult(
            present=False,
            family_path=family_path,
            blocks=[],
            themes={},
            manifest_synced=False,
        )

    parse = parse_space_chatter(text)
    if parse.findings:
        raise ContentError(parse.findings)

    manifest: Manifest | None
    try:
        manifest = load_manifest(manifest_path)
    except ManifestError:
        manifest = None

    synced = (
        manifest is not None
        and len(manifest.blocks) == len(parse.blocks)
        and all(
            entry.fingerprint.lower() == block_fingerprint(block.raw_lines)
            for entry, block in zip(manifest.blocks, parse.blocks)
        )
    )

    if synced:
        assert manifest is not None, "synced implies a loaded manifest"
        blocks = [
            ReadBlock(
                theme=entry.theme,
                lines=block.raw_lines,
                provenance=entry.provenance,
            )
            for entry, block in zip(manifest.blocks, parse.blocks)
        ]
        themes: dict[str, int] = {}
        for entry in manifest.blocks:
            themes[entry.theme] = themes.get(entry.theme, 0) + 1
    else:
        blocks = [
            ReadBlock(
                theme=None,
                lines=block.raw_lines,
                provenance=None,
            )
            for block in parse.blocks
        ]
        themes = {}

    return ContentResult(
        present=True,
        family_path=family_path,
        blocks=blocks,
        themes=themes,
        manifest_synced=synced,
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
    data = _ASSET.read_bytes()
    readme_path.parent.mkdir(parents=True, exist_ok=True)
    readme_path.write_bytes(data)
