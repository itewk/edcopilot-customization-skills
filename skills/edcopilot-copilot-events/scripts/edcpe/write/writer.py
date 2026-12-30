"""The copilot-events writer and content reader.

The writer turns a payload (the complete copilot-events content set) into the
generated events family file. Rendering is pure and exact::

    <!-- Prompted-By: <commander>
    <!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-copilot-events@<version>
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
:class:`PayloadError`), the payload's tags are checked against the owned-tag
registry (unknown tags, duplicate tags and blocks whose effective target is 0
are refused), and the rendered text is run through
:func:`edcpe.validate.checks.validate_events_content`; any error-level finding
refuses the write with nothing touched. The family file is written atomically
as UTF-8 without BOM, preserving the existing family file's dominant newline
(a new file uses ``os.linesep``), and the shared ``generated/README.md`` is
refreshed beside the generated family folder.

:func:`read_content` is the inverse for maintenance: it parses the family file,
raises :class:`ContentError` for any parser finding, and returns each block's
tag, phrase lines (``REPLACE`` excluded) and attribution provenance plus
per-tag phrase counts.

:func:`push_family` surgically reconciles the owned-tag blocks in the shared
live custom file: it replaces our attributed live regions in place, appends
missing family blocks at EOF, removes our regions for owned tags absent from
the family, refuses a conflicting owned-tag live block without our attribution
or a duplicate attributed block for the same owned tag, and preserves every
other line (header comments, user comments, loose lines after a blank, user
tokens, sibling-skill blocks) verbatim. The runtime git-backed deploy flow
mirrors the sibling skills' push (clean tree, co-author validation, atomic
write, trailer commit with :data:`RUNTIME_COMMIT_SUBJECT`, restore/unstage on
failure), and non-git folders back up non-empty previous live bytes into
``<backup_dir>``.

:func:`refresh_generated_readme` copies the skill's shared ``generated/``
README template into the content root's generated folder.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from edcpe.common.attribution import (
    ATTRIBUTION_SKILL,
    render_attribution,
)
from edcpe.state.rules import Rules, effective_target, rules_problems
from edcpe.state.tags import OWNED_TAGS
from edcpe.validate.checks import (
    Finding,
    parse_events_file,
    validate_events_content,
)
from edcpe.write.runtime_git import (
    RUNTIME_COMMIT_SUBJECT,
    PushError,
    commit_live_file,
    ensure_clean,
    is_git_repo,
    unstage_live_file,
    validate_co_author,
)

# The fix hint paired with every validation error finding on a write refusal.
_CONTENT_FIX = "fix the content or rules so this finding clears"

# The live custom file's basename without extension; backup names derive from it.
_BACKUP_BASE_EVENTS = "EDCoPilot.SpeechExtensions.Custom"

# The UTF-8 BOM: output never writes one, and reads tolerate an input one.
_BOM = b"\xef\xbb\xbf"

# The generated/README.md template this skill ships beside its scripts.
_ASSET = Path(__file__).resolve().parents[3] / "assets" / "generated-readme.md"


class PayloadError(Exception):
    """An invalid events payload or refused write, with ``(error, fix)`` pairs."""

    def __init__(self, errors: list[tuple[str, str]]):
        super().__init__("invalid copilot-events payload")
        self.errors = errors


class ContentError(Exception):
    """An events family file that cannot be parsed, carrying its findings."""

    def __init__(self, findings: list[Finding]):
        super().__init__("cannot read the copilot-events content")
        self.findings = findings


@dataclass
class WriteResult:
    """What ``write_content`` wrote and counted.

    ``warnings`` carries the message of every warning-level finding from the
    write-time content validation (for example ``master_missing``); warnings
    never refuse the write.
    """

    file_path: Path
    blocks_written: int
    tags: dict[str, int]
    warnings: tuple[str, ...] = ()


@dataclass
class ReadBlock:
    """One parsed tag block read back from the events family file."""

    tag: str
    lines: list[str]
    provenance: dict | None


@dataclass
class ContentResult:
    """What ``read_content`` observed in the events family file."""

    present: bool
    family_path: Path
    blocks: list[ReadBlock]
    tags: dict[str, int]


@dataclass
class PushResult:
    """What ``push_family`` deployed, committed or backed up.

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


# ---------------------------------------------------------------------------
# Payload validation
# ---------------------------------------------------------------------------


def validate_payload(payload) -> list[tuple[str, str]]:
    """Every problem with ``payload`` as an ``(error, fix)`` pair.

    Empty means valid. Problems are aggregated, not fail-fast. The payload
    must be a dict with a non-empty list ``blocks``; every block is a dict
    with a non-empty string ``tag``, no duplicate tags, and a non-empty list
    of non-empty string ``lines`` (blank-after-strip lines, embedded CR/LF,
    comment lines starting with ``<!--`` and tag lines starting with ``@``
    are rejected). ``provenance`` objects may appear at the top level and/or
    per block; each present object is a dict with non-empty string ``model``
    and ``thinking_level`` and an optional string ``prompted_by`` (null/absent
    means "use the fallback"). Every block must have an effective provenance
    (its own or the top-level one). Unknown tags are not rejected here: the
    writer checks them against :data:`OWNED_TAGS` with a clear fix. Unknown
    keys are ignored for forward compatibility.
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
                'add "blocks": [] (a list of tag block objects) to the '
                "payload",
            )
        )
    elif not isinstance(blocks, list):
        errors.append(
            (
                f'"blocks" must be a list, got {type(blocks).__name__}',
                '"blocks" must be a JSON array of block objects',
            )
        )
    elif not blocks:
        errors.append(
            (
                '"blocks" must be a non-empty list',
                "add at least one tag block object to the payload",
            )
        )
    else:
        block_list = blocks

    top_provenance = payload.get("provenance")
    has_top = isinstance(top_provenance, dict)
    if top_provenance is not None:
        errors.extend(_validate_provenance(top_provenance, '"provenance"'))

    if block_list is not None:
        seen_tags: dict[str, int] = {}
        for index, block in enumerate(block_list):
            errors.extend(_validate_block(block, index))
            if not isinstance(block, dict):
                continue
            tag = block.get("tag")
            if isinstance(tag, str):
                stripped = tag.strip()
                if stripped:
                    if stripped in seen_tags:
                        errors.append(
                            (
                                f'"blocks[{index}]" duplicates tag '
                                f"{stripped!r} (first seen at "
                                f"blocks[{seen_tags[stripped]}])",
                                "emit exactly one block per tag",
                            )
                        )
                    else:
                        seen_tags[stripped] = index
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


def _validate_tag(block: dict, index: int) -> list[tuple[str, str]]:
    """Schema errors for one block's ``tag`` field."""
    where = f'"blocks[{index}]"'
    if "tag" not in block:
        return [
            (
                f'{where} is missing the required field "tag"',
                f'add "tag": "<owned tag>" to {where}',
            )
        ]
    tag = block["tag"]
    if not isinstance(tag, str):
        return [
            (
                f'{where} "tag" must be a string, got {type(tag).__name__}',
                '"tag" must be a JSON string naming one of the owned '
                "copilot-events tags",
            )
        ]
    stripped = tag.strip()
    if not stripped:
        return [
            (
                f'{where} "tag" must be a non-empty string',
                'set "tag" to one of the owned copilot-events tags',
            )
        ]
    return []


def _validate_block(block, index: int) -> list[tuple[str, str]]:
    """Schema errors for ``blocks[index]``."""
    where = f'"blocks[{index}]"'
    if not isinstance(block, dict):
        return [
            (
                f"{where} must be a JSON object, got "
                f"{type(block).__name__}",
                'each block is {"tag": str, "lines": [str], '
                '"provenance": {...}}',
            )
        ]
    errors = _validate_tag(block, index)

    if "lines" not in block:
        errors.append(
            (
                f'{where} is missing the required field "lines"',
                f'add "lines": ["<phrase>"] to {where}',
            )
        )
    elif not isinstance(block["lines"], list):
        errors.append(
            (
                f'{where} "lines" must be a list, got '
                f"{type(block['lines']).__name__}",
                '"lines" must be a JSON array of phrase line strings',
            )
        )
    elif not block["lines"]:
        errors.append(
            (
                f'{where} "lines" must not be empty',
                f"add at least one phrase line to {where}",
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
                        f'{where} "lines[{line_index}]" must be one phrase '
                        "line and must not contain CR or LF",
                        'split it into separate block entries in "lines"',
                    )
                )
            elif not line.strip():
                errors.append(
                    (
                        f'{where} "lines[{line_index}]" must be a non-empty '
                        "string",
                        "remove blank lines or fill in the phrase text",
                    )
                )
            elif line.strip().startswith("<!--"):
                errors.append(
                    (
                        f'{where} "lines[{line_index}]" must be a phrase '
                        "line, not a comment line starting with "
                        '"<!--"',
                        "remove the comment line; attribution comments are "
                        "rendered from provenance by the writer",
                    )
                )
            elif line.strip().startswith("@"):
                errors.append(
                    (
                        f'{where} "lines[{line_index}]" must be a phrase '
                        'line, not a tag line starting with "@"',
                        'remove the tag line; blocks are named by the block '
                        '"tag" field',
                    )
                )
    return errors


def _validate_provenance(provenance, where: str) -> list[tuple[str, str]]:
    """Schema errors for one provenance object at ``where``.

    Only the shape matters: ``model`` and ``thinking_level`` are required
    non-empty strings and ``prompted_by`` is an optional string. Values are
    normalized when rendered (CR/LF to a space, strip, blank to ``unknown``).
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
# Provenance and file helpers
# ---------------------------------------------------------------------------


def _provenance_field(value) -> str:
    """Normalize one provenance value: CR/LF -> space, strip, blank -> unknown."""
    if value is None:
        return "unknown"
    cleaned = str(value).replace("\r", " ").replace("\n", " ").strip()
    return cleaned or "unknown"


def _normalize_provenance(
    value: dict | None, default_prompted_by: str | None
) -> dict:
    """Resolve and normalize one block's provenance for rendering.

    ``prompted_by`` comes from the effective provenance, falling back to
    ``default_prompted_by`` and then ``unknown``. Every field is normalized
    with :func:`_provenance_field`; the result has the canonical
    ``prompted_by`` -> ``model`` -> ``thinking_level`` key order.
    """
    source = value if isinstance(value, dict) else {}
    prompted_by = source.get("prompted_by")
    if prompted_by is None:
        prompted_by = default_prompted_by
    return {
        "prompted_by": _provenance_field(prompted_by),
        "model": _provenance_field(source.get("model")),
        "thinking_level": _provenance_field(source.get("thinking_level")),
    }


def _existing_family_text(family_path: Path) -> str | None:
    """The existing family file's text (BOM tolerated), or None when absent."""
    try:
        raw = family_path.read_bytes()
    except FileNotFoundError:
        return None
    return raw.decode("utf-8-sig")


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


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def render_family(
    blocks: list[dict],
    *,
    replace_shipped: bool,
    version: str,
    newline: str = "\n",
) -> str:
    """Render resolved blocks into the events family file's text.

    Each block supplies its stripped ``tag``, ``lines`` and resolved
    ``provenance`` (``prompted_by``, ``model``, ``thinking_level``). Every
    block opens with the two-line attribution pair from
    :func:`render_attribution`, then ``@<tag>``, then ``REPLACE`` when
    ``replace_shipped`` is true, then the stripped lines. Blocks are separated
    by one blank line; the text ends with one trailing newline; no blocks
    render as ``""``.
    """
    all_lines: list[str] = []
    for index, block in enumerate(blocks):
        if index > 0:
            all_lines.append("")
        provenance = block.get("provenance") or {}
        prompted_line, authored_line = render_attribution(
            provenance.get("prompted_by"),
            provenance.get("model"),
            provenance.get("thinking_level"),
            version,
        )
        all_lines.append(prompted_line)
        all_lines.append(authored_line)
        all_lines.append(f"@{block['tag']}")
        if replace_shipped:
            all_lines.append("REPLACE")
        all_lines.extend(str(line).strip() for line in block.get("lines", []))
    if not all_lines:
        return ""
    return newline.join(all_lines) + newline


# ---------------------------------------------------------------------------
# write_content
# ---------------------------------------------------------------------------


def write_content(
    payload: dict,
    *,
    family_path: Path,
    rules: Rules,
    master_tokens: Mapping[str, set[str]] | None,
    master_present: bool,
    default_prompted_by: str | None,
    version: str,
) -> WriteResult:
    """Validate ``payload`` and write the events family file.

    Refuses with :class:`PayloadError` before touching any file when the
    payload schema is invalid, the configured events rules have problems (or
    an owned tag has no effective target), a block names an unknown tag, tag
    blocks repeat, a block's effective target is 0, or
    :func:`validate_events_content` reports any error-level finding on the
    rendered text; warning-level findings are surfaced on
    :attr:`WriteResult.warnings` without refusing the write. Provenance is
    resolved per block (its own provenance, else
    the top-level provenance) with :func:`_normalize_provenance`, so
    ``prompted_by`` falls back to ``default_prompted_by`` and then
    ``unknown``. The file is written atomically as UTF-8 without BOM using the
    existing family file's dominant newline (``os.linesep`` for a new file),
    then the shared ``generated/README.md`` beside the family folder is
    refreshed; no manifest is written.
    """
    errors = validate_payload(payload)
    if errors:
        raise PayloadError(errors)
    problems = rules_problems(rules, tags=OWNED_TAGS)
    if problems:
        raise PayloadError(problems)

    block_errors: list[tuple[str, str]] = []
    seen_tags: set[str] = set()
    for block in payload["blocks"]:
        tag = block["tag"].strip()
        if tag not in OWNED_TAGS:
            block_errors.append(
                (
                    f"unknown tag @{tag}",
                    "use an owned tag from the registry",
                )
            )
            continue
        if tag in seen_tags:
            block_errors.append(
                (
                    f"duplicate tag @{tag}",
                    "emit exactly one block per tag",
                )
            )
            continue
        seen_tags.add(tag)
        if effective_target(rules, tag) == 0:
            block_errors.append(
                (
                    f"tag @{tag} has effective target 0",
                    "remove the block or raise its target with edcpe.py rules "
                    "target-add",
                )
            )
    if block_errors:
        raise PayloadError(block_errors)

    top_provenance = payload.get("provenance")
    resolved: list[dict] = []
    tag_counts: dict[str, int] = {}
    for block in payload["blocks"]:
        tag = block["tag"].strip()
        own = block.get("provenance")
        provenance = own if isinstance(own, dict) else top_provenance
        lines = [line.strip() for line in block["lines"]]
        resolved.append(
            {
                "tag": tag,
                "lines": lines,
                "provenance": _normalize_provenance(
                    provenance, default_prompted_by
                ),
            }
        )
        tag_counts[tag] = tag_counts.get(tag, 0) + len(lines)

    validation_text = render_family(
        resolved,
        replace_shipped=rules.replace_shipped,
        version=version,
        newline="\n",
    )
    findings = validate_events_content(
        validation_text,
        rules,
        master_tokens=master_tokens,
        master_present=master_present,
    )
    error_findings = [
        finding for finding in findings if finding.level == "error"
    ]
    if error_findings:
        raise PayloadError(
            [(finding.message, _CONTENT_FIX) for finding in error_findings]
        )
    warnings = tuple(
        finding.message for finding in findings if finding.level == "warning"
    )

    newline = _dominant_newline(_existing_family_text(family_path))
    text = render_family(
        resolved,
        replace_shipped=rules.replace_shipped,
        version=version,
        newline=newline,
    )
    _atomic_write_bytes(family_path, text.encode("utf-8"))
    refresh_generated_readme(family_path.parents[1] / "README.md")

    return WriteResult(
        file_path=family_path,
        blocks_written=len(resolved),
        tags=tag_counts,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# read_content
# ---------------------------------------------------------------------------


def read_content(family_path: Path) -> ContentResult:
    """Read the generated events family file into structured content.

    A missing family file yields ``present=False`` with no blocks and no
    tags. The read tolerates a UTF-8 BOM. Any parser finding raises
    :class:`ContentError` carrying the findings, so a successful read always
    has owned tags with a valid attribution pair. Each returned block carries
    its tag, phrase lines (``REPLACE`` excluded) and provenance dict
    ``{"prompted_by", "model", "thinking_level"}`` from the attribution pair;
    ``tags`` counts phrase lines per tag.
    """
    text = _existing_family_text(family_path)
    if text is None:
        return ContentResult(
            present=False,
            family_path=family_path,
            blocks=[],
            tags={},
        )

    parsed = parse_events_file(text)
    if parsed.findings:
        raise ContentError(parsed.findings)

    blocks: list[ReadBlock] = []
    tags: dict[str, int] = {}
    for block in parsed.blocks:
        lines = [line for _, line in block.phrase_lines]
        attribution = block.attribution
        provenance = (
            {
                "prompted_by": attribution.prompted_by,
                "model": attribution.model,
                "thinking_level": attribution.thinking_level,
            }
            if attribution is not None
            else None
        )
        blocks.append(
            ReadBlock(
                tag=block.tag,
                lines=lines,
                provenance=provenance,
            )
        )
        tags[block.tag] = tags.get(block.tag, 0) + len(lines)

    return ContentResult(
        present=True,
        family_path=family_path,
        blocks=blocks,
        tags=tags,
    )


# ---------------------------------------------------------------------------
# push_family
# ---------------------------------------------------------------------------


def _utc_stamp() -> str:
    """The backup timestamp: UTC ``YYYYMMDDTHHMMSS`` (sortable, ASCII)."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")


def _family_renderings(family_text: str) -> dict[str, list[str]]:
    """The owned-tag blocks of the family file, in family-file order.

    Each value is the block's rendering: its attribution pair lines (rendered
    from the parsed pair, or the raw comment run when no pair parsed), the tag
    line, and the content lines in order (``REPLACE`` included when present).
    Unknown tags and duplicate tags are ignored (the first block for a tag
    wins), mirroring the parser's owned-tag focus.
    """
    parsed = parse_events_file(family_text)
    family_lines = family_text.replace("\r\n", "\n").split("\n")
    if family_lines and family_lines[-1] == "":
        family_lines.pop()
    renderings: dict[str, list[str]] = {}
    for block in parsed.blocks:
        if not block.known or block.tag in renderings:
            continue
        attribution = block.attribution
        if attribution is not None:
            rendering = list(
                render_attribution(
                    attribution.prompted_by,
                    attribution.model,
                    attribution.thinking_level,
                    attribution.version,
                )
            )
        else:
            tag_index = block.tag_line - 1
            run_start = tag_index
            while (
                run_start > 0
                and family_lines[run_start - 1].strip().startswith("<!--")
            ):
                run_start -= 1
            rendering = list(family_lines[run_start:tag_index])
        rendering.append(f"@{block.tag}")
        rendering.extend(line for _, line in block.content_lines)
        renderings[block.tag] = rendering
    return renderings


def _is_comment_line(line: str) -> bool:
    return line.strip().startswith("<!--")


def _owned_region_span(
    lines: list[str], tag_index: int
) -> tuple[int, int]:
    """The live region of an owned tag: its attribution pair, tag and content.

    The region starts at the attribution pair directly above the tag line
    (``tag_index - 2`` when lines ``tag_index - 2`` and ``tag_index - 1`` are
    comment lines, the validated pair), otherwise at the tag line itself. It
    ends at the first blank line, the next ``@`` tag line, the next comment
    line, or EOF, matching the parser's block boundary: a blank line closes
    the block (so a content line after a blank is outside it), and a comment
    line closes the block and starts the next comment run. A user comment
    above the attribution pair is therefore preserved verbatim.
    """
    if (
        tag_index >= 2
        and _is_comment_line(lines[tag_index - 2])
        and _is_comment_line(lines[tag_index - 1])
    ):
        start = tag_index - 2
    else:
        start = tag_index
    end = tag_index + 1
    while end < len(lines):
        stripped = lines[end].strip()
        if (
            not stripped
            or stripped.startswith("@")
            or stripped.startswith("<!--")
        ):
            break
        end += 1
    return start, end


def _rebuild_live(
    lines: list[str], renderings: dict[str, list[str]]
) -> list[str]:
    """Reconcile owned-tag regions in place and append the missing blocks.

    An owned region is the attribution pair directly above the tag, the tag
    line and its following content lines up to the first blank line, next
    ``@`` line, comment line, or EOF. Every line outside a region - including
    user comments above the pair, blank lines, and any loose content line
    after a blank line - is preserved verbatim. A region for an owned tag
    present in the family is replaced in place, keeping the live file's blank
    separation; a region for an owned tag absent from the family is removed,
    collapsing the doubled blank separation at the removal site (at most one
    blank between surviving neighbours, without adding a blank when the line
    at the region's end is itself a blank that will be copied). When the
    removed region is at the very start of the file, the blank separator that
    followed it is skipped too so the output never starts with a blank line.
    Family blocks with no live region are appended at EOF separated by exactly
    one blank line.
    """
    regions: dict[int, tuple[int, str]] = {}
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.startswith("@"):
            tag = stripped[1:].strip()
            if tag in OWNED_TAGS:
                start, end = _owned_region_span(lines, index)
                regions[start] = (end, tag)
                index = end
                continue
        index += 1

    out: list[str] = []
    emitted: set[str] = set()
    index = 0
    while index < len(lines):
        region = regions.get(index)
        if region is None:
            out.append(lines[index])
            index += 1
            continue
        end, tag = region
        rendering = renderings.get(tag)
        if rendering is not None and tag not in emitted:
            out.extend(rendering)
            emitted.add(tag)
        else:
            # Removing our block: collapse the blank separation at the site so
            # no run of 2+ blank lines appears between surviving neighbours.
            while out and not out[-1].strip():
                out.pop()
            if not out:
                # The removed region was at the start of the file: skip the
                # one blank separator that followed so no leading blank line
                # appears.
                if end < len(lines) and not lines[end].strip():
                    end += 1
            elif end < len(lines) and lines[end].strip():
                out.append("")
        index = end

    for tag, rendering in renderings.items():
        if tag in emitted:
            continue
        while out and not out[-1].strip():
            out.pop()
        if out:
            out.append("")
        out.extend(rendering)
        emitted.add(tag)
    return out


def _check_live_conflicts(live_text: str) -> None:
    """Refuse an owned-tag live block not attributed to us, or a duplicate.

    An owned-tag block without this skill's attribution refuses, and a second
    attributed live block for an owned tag that already appeared refuses
    naming both lines (mirroring the validator's ``tag_conflict`` duplicate).
    """
    parsed = parse_events_file(live_text, live=True)
    seen_owned: dict[str, int] = {}
    for block in parsed.blocks:
        if not block.known:
            continue
        attribution = block.attribution
        if (
            block.attribution_state != "valid"
            or attribution is None
            or attribution.skill != ATTRIBUTION_SKILL
        ):
            raise PushError(
                f"line {block.tag_line}: @{block.tag} is owned by this skill "
                "but the live block has no edcopilot-copilot-events "
                "attribution",
                "remove or rename the conflicting block by hand (or move it "
                "to another tag), then push again",
            )
        if block.tag in seen_owned:
            raise PushError(
                f"line {block.tag_line}: duplicate attributed live block for "
                f"@{block.tag} (first at line {seen_owned[block.tag]})",
                "remove one duplicate block by hand, then push again",
            )
        seen_owned[block.tag] = block.tag_line


def _backup_events(raw: bytes, backup_dir: Path) -> Path:
    """Write previous live bytes into ``backup_dir`` (non-git only).

    The name is ``EDCoPilot.SpeechExtensions.Custom.<stamp>.txt`` with the UTC
    stamp from :func:`_utc_stamp`; a same-second collision takes a ``-1``,
    ``-2`` ... suffix rather than overwriting an earlier backup.
    """
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = _utc_stamp()
    path = backup_dir / f"{_BACKUP_BASE_EVENTS}.{stamp}.txt"
    counter = 0
    while path.exists():
        counter += 1
        path = backup_dir / f"{_BACKUP_BASE_EVENTS}.{stamp}-{counter}.txt"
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
    """Surgically deploy owned-tag family blocks into the shared live file.

    Raises :class:`FileNotFoundError` when the family file is missing and
    :class:`PushError` for conflicts or runtime-repository refusals.

    Only owned-tag regions are reconciled in place. An owned region is the
    attribution pair directly above the tag, the tag line, and its content
    lines up to the first blank line, the next ``@`` line, comment line, or
    EOF. Blocks present in the family replace their live region (or are
    appended at EOF separated by one blank line), and regions for owned tags
    absent from the family are removed with the doubled blank separation
    collapsed. Every other live line (header comments, user comments above the
    pair, loose content lines after a blank, blank lines, user tokens, and
    other skills' blocks) is preserved verbatim. An owned-tag live block
    without this skill's attribution, or a duplicate attributed live block for
    the same owned tag, refuses before any write, backup or commit. The output
    is UTF-8 without BOM in the live file's dominant newline (``os.linesep``
    when the live file is missing).

    When the rebuilt bytes equal the live bytes (or the live file is missing
    and the rebuild is empty) the push is a no-op: no write, backup,
    dirty-tree check or commit. For a git-backed live folder the tree must be
    clean and, with ``auto_commit`` true, a valid single-line ``co_author`` is
    required before writing; the live file is written atomically and committed
    alone with subject :data:`RUNTIME_COMMIT_SUBJECT` and the trailer,
    restoring the previous bytes and unstaging the live path if the commit
    fails. With ``auto_commit`` false the write is left uncommitted and dirty.
    For a non-git folder non-empty previous live bytes are backed up under
    ``backup_dir`` before the atomic write.
    """
    family_text = family_path.read_bytes().decode("utf-8-sig")
    renderings = _family_renderings(family_text)

    try:
        original: bytes | None = live_path.read_bytes()
    except FileNotFoundError:
        original = None
    raw = original
    if raw is not None and raw.startswith(_BOM):
        raw = raw[len(_BOM):]
    text = raw.decode("utf-8") if raw is not None else ""
    newline = _dominant_newline(text if raw is not None else None)

    _check_live_conflicts(text)

    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out = _rebuild_live(lines, renderings)
    data = (newline.join(out) + newline).encode("utf-8") if out else b""

    blocks_written = len(renderings)
    runtime_repo = is_git_repo(live_path.parent)

    if (original is None and not data) or (
        original is not None and data == original
    ):
        return PushResult(
            file_path=live_path,
            backup_path=None,
            bytes_written=0,
            blocks_written=blocks_written,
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
                blocks_written=blocks_written,
                commit_hash=None,
                unchanged=False,
                runtime_repo=True,
            )
        assert validated_co_author is not None
        try:
            commit_hash = commit_live_file(
                repo_root,
                live_path,
                validated_co_author,
                subject=RUNTIME_COMMIT_SUBJECT,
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
            blocks_written=blocks_written,
            commit_hash=commit_hash,
            unchanged=False,
            runtime_repo=True,
        )

    backup_path = (
        _backup_events(original, backup_dir) if original else None
    )
    _atomic_write_bytes(live_path, data)
    return PushResult(
        file_path=live_path,
        backup_path=backup_path,
        bytes_written=len(data),
        blocks_written=blocks_written,
        commit_hash=None,
        unchanged=False,
        runtime_repo=False,
    )


# ---------------------------------------------------------------------------
# Shared generated/README.md refresh
# ---------------------------------------------------------------------------


def refresh_generated_readme(readme_path: Path) -> None:
    """Refresh ``<content_root>/generated/README.md`` from the shipped asset.

    Copies the skill's ``assets/generated-readme.md`` template byte-for-byte
    into the generated folder atomically, creating parent directories if
    needed. All skills ship the same template, so the last writer wins
    harmlessly and the copy is idempotent.
    """
    data = _ASSET.read_bytes()
    _atomic_write_bytes(readme_path, data)
