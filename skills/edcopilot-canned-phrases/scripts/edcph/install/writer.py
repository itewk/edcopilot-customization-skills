"""The installer: payload validation, surgical replacement, backup, write.

One public entry point, :func:`install`, turns a validated payload into the
custom phrases file. The mechanics (per the plan's rulings):

- **Payload schema** (ruling 1): ``{"blocks": [{"tag": str,
  "associate_keys": [str], "lines": [str]}], "provenance":
  {"generator": str, "version": str, "prompted_by": str,
  "authored_by": str, "timestamp": str}}``. There is no ``replace`` field:
  the ``@Associate`` mechanism already performs the replacement, and the
  wiki's ``REPLACE`` keyword is an event-tag feature outside this skill's
  scope. An invalid payload raises :class:`PayloadError` carrying the
  aggregated ``(error, fix)`` pairs; the CLI prints them and exits 1.
- **Surgical replacement** (Review Focus #2): every non-managed line is
  preserved verbatim — header comments, system-content tags, blank lines.
  Each managed block's region (its run of ``@Associate`` lines, its ``@tag``
  header, and its content lines) is replaced in place, position preserved;
  managed blocks not yet present are appended at end of file.
- **Encoding** (Review Focus #3): output is UTF-8 without BOM, preserving
  the existing file's dominant newline style; a new file uses ``os.linesep``.
- **Multiple associate keys** (Review Focus #8): the whole run of associate
  lines plus the block is replaced in place as one unit.
- **Backup** (ruling 5): the previous custom file is copied to
  ``<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<timestamp>.txt``
  before writing; a missing file is not backed up. The timestamp is
  ``YYYYMMDDTHHMMSS`` in UTC — deterministically sortable, ASCII.
- **Idempotence** (ruling 6): the same payload installed twice produces the
  same managed content. The attribution comments come from the payload (not
  the clock), and a run of attribution comment lines sitting directly above
  a managed run is consumed with it, so comments never grow.
- **Provenance** (ruling 7): two unclosed comment lines per managed block —
  the user's required live-file convention: ``<!-- Prompted-By: <value>``
  followed by ``<!-- Authored-By: <value>``, directly above the block's
  first @ line. Values are preserved verbatim (the 🤖 emoji and commas
  included); only CR and LF are neutralized to a space, and a blank field
  reads ``unknown``. Comments are not managed phrase lines: the validator's
  parser skips ``<!--`` lines, so the emoji never draws an ascii finding.
"""

from __future__ import annotations

import datetime
import os
import re
from dataclasses import dataclass
from pathlib import Path

# The UTF-8 BOM: install never writes one and strips an input one.
_BOM = b"\xef\xbb\xbf"

# The custom-file association line: @Associate:<tag>=<key>.
_ASSOCIATE_PREFIX = "@Associate:"

# A legacy closed provenance comment line (ruling 7): the sibling's
# single-line shape, recognized for backward-compatible consumption of
# installs written before the two-line format.
_PROVENANCE_RE = re.compile(r"^<!--\s*provenance:.*-->\s*$")

# The current attribution line prefixes (ruling 7): the user's two-line
# unclosed convention. Matched case-sensitively, exactly this spelling.
_PROMPTED_BY_PREFIX = "<!-- Prompted-By:"
_AUTHORED_BY_PREFIX = "<!-- Authored-By:"

# The provenance object's required fields, in comment order.
_PROVENANCE_FIELDS = (
    "generator",
    "version",
    "prompted_by",
    "authored_by",
    "timestamp",
)

# The backup file's base name (ruling 5):
# EDCoPilot.SpeechExtensions.Custom.<timestamp>.txt
_BACKUP_BASE = "EDCoPilot.SpeechExtensions.Custom"


class PayloadError(Exception):
    """An invalid install payload, carrying the aggregated (error, fix) pairs."""

    def __init__(self, errors: list[tuple[str, str]]):
        super().__init__("invalid payload")
        self.errors = errors


@dataclass
class InstallResult:
    """What an install did.

    ``backup_path`` is None when the custom file did not exist (nothing to
    back up); ``blocks_written`` counts the managed blocks the payload
    defines (its ``blocks``); ``preserved_tags`` counts
    the distinct unmanaged ``@tag`` headers the install left untouched.
    """

    backup_path: Path | None
    written_path: Path
    blocks_written: int
    preserved_tags: int


# ---------------------------------------------------------------------------
# Payload validation
# ---------------------------------------------------------------------------


def validate_payload(payload) -> list[tuple[str, str]]:
    """Every problem with ``payload`` as an ``(error, fix)`` pair.

    Empty means valid. Problems are aggregated, not fail-fast: the CLI prints
    them all in one refusal. The schema is ruling 1's; unknown extra keys are
    ignored (a forward-compatible payload stays installable), mirroring the
    rules loader's tolerance.
    """
    errors: list[tuple[str, str]] = []
    if not isinstance(payload, dict):
        return [
            (
                f"the payload must be a JSON object, got {type(payload).__name__}",
                'the payload must be an object with the keys "blocks" '
                'and "provenance"',
            )
        ]

    blocks = payload.get("blocks")
    if blocks is None:
        errors.append(
            (
                'the payload is missing the required field "blocks"',
                'add "blocks": [] (or a list of block objects)',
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
        for index, block in enumerate(blocks):
            errors.extend(_validate_block(block, index))

    provenance = payload.get("provenance")
    if provenance is None:
        errors.append(
            (
                'the payload is missing the required field "provenance"',
                'add "provenance" with generator, version, prompted_by, '
                "authored_by, and timestamp string fields",
            )
        )
    elif not isinstance(provenance, dict):
        errors.append(
            (
                f'"provenance" must be a JSON object, got '
                f"{type(provenance).__name__}",
                '"provenance" must carry generator, version, prompted_by, '
                "authored_by, and timestamp string fields",
            )
        )
    else:
        for field in _PROVENANCE_FIELDS:
            if field not in provenance:
                errors.append(
                    (
                        f'the payload\'s "provenance" is missing the required '
                        f'field "{field}"',
                        f'add "{field}": "..." to the "provenance" object',
                    )
                )
            elif not isinstance(provenance[field], str):
                errors.append(
                    (
                        f'the payload\'s "provenance.{field}" must be a '
                        f"string, got {type(provenance[field]).__name__}",
                        f'"provenance.{field}" must be a JSON string',
                    )
                )
    return errors


def _validate_block(block, index: int) -> list[tuple[str, str]]:
    """The validation errors for ``blocks[index]``."""
    errors: list[tuple[str, str]] = []
    where = f'"blocks[{index}]"'
    if not isinstance(block, dict):
        return [
            (
                f"{where} must be a JSON object, got {type(block).__name__}",
                'each block is {"tag": str, "associate_keys": [str], '
                '"lines": [str]}',
            )
        ]
    if "tag" not in block:
        errors.append(
            (
                f"{where} is missing the required field \"tag\"",
                f'add "tag": "<TagName>" to {where}',
            )
        )
    elif not isinstance(block["tag"], str):
        errors.append(
            (
                f"{where}'s \"tag\" must be a string, got "
                f"{type(block['tag']).__name__}",
                f'"tag" must be a JSON string',
            )
        )
    for key in ("associate_keys", "lines"):
        if key not in block:
            errors.append(
                (
                    f"{where} is missing the required field \"{key}\"",
                    f'add "{key}": [] to {where}',
                )
            )
        elif not isinstance(block[key], list) or not all(
            isinstance(item, str) for item in block[key]
        ):
            errors.append(
                (
                    f"{where}'s \"{key}\" must be a list of strings",
                    f'"{key}" must be a JSON array of strings',
                )
            )
    return errors


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _marker_field(value) -> str:
    """Normalize a provenance field value for its attribution line (ruling 7).

    The two-line unclosed format is the user's required convention, so values
    are preserved verbatim: every character of the value survives — the 🤖
    emoji, commas, and non-ASCII included — except that each CR and LF becomes
    a single space (they would otherwise split the comment line). The result
    is stripped; a blank/empty value reads ``unknown``, never an empty field.
    """
    if value is None:
        return "unknown"
    cleaned = str(value).replace("\r", " ").replace("\n", " ").strip()
    return cleaned or "unknown"


def _provenance_comment(provenance: dict) -> list[str]:
    """The two unclosed attribution comment lines for one managed block.

    The user's live-file convention (ruling 7), in order, directly above the
    block's first @ line::

        <!-- Prompted-By: <prompted_by value>
        <!-- Authored-By: <authored_by value>

    Unclosed (no trailing ``-->``); the generator/version/timestamp payload
    fields stay in the schema and keep validating (ruling 1) but are no
    longer rendered.
    """
    return [
        f"{_PROMPTED_BY_PREFIX} {_marker_field(provenance['prompted_by'])}",
        f"{_AUTHORED_BY_PREFIX} {_marker_field(provenance['authored_by'])}",
    ]


def _render_block(
    tag: str, associate_keys: list[str], lines: list[str], comment: list[str]
) -> list[str]:
    """The file lines for one managed block.

    The two attribution comment lines open the block, then the run of
    ``@Associate`` lines, then the ``@tag`` header, then the phrase lines —
    the exact shape :func:`edcph.validate.checks.parse_custom_file`
    understands, so re-parsing an installed file sees the same blocks
    (comments are not managed phrase lines: the parser skips ``<!--`` lines).
    """
    out = list(comment)
    for key in associate_keys:
        out.append(f"{_ASSOCIATE_PREFIX}{tag}={key}")
    out.append(f"@{tag}")
    out.extend(lines)
    return out


def _line_tag(stripped: str) -> str | None:
    """The tag name an ``@`` line carries, or None when it carries none.

    ``@Associate:<tag>=<key>`` yields ``<tag>``; ``@<tag>`` yields ``<tag>``;
    an associate line without ``=`` carries no parseable tag (the validator's
    parser skips it too), so it yields None.
    """
    if stripped.startswith(_ASSOCIATE_PREFIX):
        rest = stripped[len(_ASSOCIATE_PREFIX):]
        tag, separator, _key = rest.partition("=")
        return tag.strip() if separator else None
    return stripped[1:].strip() or None


def _rebuild(
    lines: list[str], renderings: dict[str, list[str]]
) -> tuple[list[str], set[str]]:
    """Replace the managed blocks in place; keep every other line verbatim.

    ``renderings`` maps each managed tag to the file lines that replace its
    region. A managed block's region is its run of ``@Associate:<tag>=``
    lines, its ``@<tag>`` header, and its content lines up to the next ``@``
    line — the same extent :func:`parse_custom_file` gives the block. The
    region is replaced by the rendering at the region's original position; a
    second region for the same tag is consumed (de-duplicated). Everything
    else — header comments, system-content tags, blank lines (Review Focus
    #2) — is preserved verbatim. A run of attribution comment lines sitting
    directly above a managed run is consumed with it, so re-installing the
    same payload does not grow the file's comments (ruling 6). The run may
    carry either shape: the legacy closed ``<!-- provenance: ... -->`` line
    or the current unclosed ``<!-- Prompted-By: ...`` /
    ``<!-- Authored-By: ...`` pair.

    Returns the rebuilt lines and the set of preserved (unmanaged) tag names.
    """
    out: list[str] = []
    preserved: set[str] = set()
    emitted: set[str] = set()
    current: str | None = None  # the managed tag whose content lines we are in

    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("@"):
            tag = _line_tag(stripped)
            is_associate = stripped.startswith(_ASSOCIATE_PREFIX)
            if tag is not None and tag in renderings:
                if tag not in emitted:
                    out.extend(renderings[tag])
                    emitted.add(tag)
                if not is_associate:
                    current = tag
                # managed lines are consumed, not appended
            else:
                out.append(line)
                if not is_associate:
                    current = None
                    if tag:
                        preserved.add(tag)
            continue
        if not stripped:
            out.append(line)  # blank lines are always preserved (RF#2)
            continue
        if stripped.startswith("<!--"):
            # A run of attribution comment lines directly above a managed run
            # belongs to that run and is consumed with it; any other comment
            # is preserved (ruling 6).
            if _is_provenance_comment_line(stripped) and _run_ends_above_managed(
                lines, index, renderings
            ):
                continue
            out.append(line)
            continue
        # A content line: managed while inside a managed block's region.
        if current is None:
            out.append(line)

    # Append the managed blocks not yet present, in payload order.
    for tag, rendering in renderings.items():
        if tag not in emitted:
            out.extend(rendering)
    return out, preserved


def _is_provenance_comment_line(stripped: str) -> bool:
    """True when the line is an attribution comment line (ruling 7).

    Two shapes qualify: the legacy closed single line
    ``<!-- provenance: ... -->`` (backward-compatible consumption of
    installs written before the two-line format) and the current unclosed
    pair's lines ``<!-- Prompted-By: ...`` / ``<!-- Authored-By: ...``
    (case-sensitive, exactly this spelling).
    """
    return (
        _PROVENANCE_RE.match(stripped) is not None
        or stripped.startswith(_PROMPTED_BY_PREFIX)
        or stripped.startswith(_AUTHORED_BY_PREFIX)
    )


def _run_ends_above_managed(
    lines: list[str], index: int, renderings: dict[str, list[str]]
) -> bool:
    """True when the attribution run starting at ``index`` ends directly above a managed ``@`` line.

    Looks ahead over the whole consecutive run of attribution comment lines
    beginning at ``index``; if the line immediately after the run is a
    managed ``@`` line (its tag is in ``renderings``), the run belongs to
    that block and is consumed with it. The strict "directly above, no
    blank line between" rule holds: anything else below the run (a blank
    line, an unmanaged tag) breaks the connection, and every line of the run
    is then preserved verbatim.
    """
    end = index
    while end < len(lines) and _is_provenance_comment_line(lines[end].strip()):
        end += 1
    if end >= len(lines):
        return False
    nxt = lines[end].strip()
    if not nxt.startswith("@"):
        return False
    tag = _line_tag(nxt)
    return tag is not None and tag in renderings


def _dominant_newline(text: str) -> str:
    """The file's dominant newline style: CRLF when at least as common as LF.

    A text with no newline at all takes the platform separator (a new file
    uses ``os.linesep``, per the plan).
    """
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    if crlf == 0 and lf == 0:
        return os.linesep
    return "\r\n" if crlf >= lf else "\n"


# ---------------------------------------------------------------------------
# The install entry point
# ---------------------------------------------------------------------------


def install(payload: dict, custom_file: Path, state_dir: Path) -> InstallResult:
    """Install ``payload`` into the custom phrases file.

    Reads the existing file (if any), strips a BOM, detects its dominant
    newline, replaces the managed blocks in place, appends the managed blocks
    not yet present, backs the previous file up to
    ``<state_dir>/backups/``, and writes UTF-8 without BOM. An invalid
    payload raises :class:`PayloadError` before anything is touched.

    ``state_dir`` governs backups only; the installer never touches the rules
    state — scoping is intrinsic (a tag is tracked iff the custom file carries
    ``@Associate:`` lines for it).
    """
    errors = validate_payload(payload)
    if errors:
        raise PayloadError(errors)

    blocks: list[dict] = payload["blocks"]
    provenance: dict = payload["provenance"]

    # Read the existing file, if present; strip a BOM (Review Focus #3).
    original: bytes | None = None
    raw: bytes | None = None
    if custom_file.exists():
        original = custom_file.read_bytes()
    if original is not None and original.startswith(_BOM):
        raw = original[len(_BOM):]
    else:
        raw = original
    text = raw.decode("utf-8") if raw is not None else ""
    newline = _dominant_newline(text) if raw is not None else os.linesep

    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()  # the final newline is a terminator, not a blank line

    # Render the payload's managed blocks.
    comment = _provenance_comment(provenance)
    renderings: dict[str, list[str]] = {}
    for block in blocks:
        renderings[block["tag"]] = _render_block(
            block["tag"], block["associate_keys"], block["lines"], comment
        )

    # Surgically replace the managed blocks in place; append the absent ones.
    out, preserved = _rebuild(lines, renderings)

    # Back up the previous file before writing (ruling 5).
    backup_path: Path | None = None
    if original is not None:
        backup_path = _backup(original, state_dir)

    # Write UTF-8 without BOM, in the dominant newline style (ruling 3).
    custom_file.parent.mkdir(parents=True, exist_ok=True)
    data = newline.join(out)
    if out:
        data += newline
    custom_file.write_bytes(data.encode("utf-8"))

    return InstallResult(
        backup_path=backup_path,
        written_path=custom_file,
        blocks_written=len(blocks),
        preserved_tags=len(preserved),
    )


def _backup(raw: bytes, state_dir: Path) -> Path:
    """Copy the previous custom file's bytes into ``<state_dir>/backups/``.

    The name is ``EDCoPilot.SpeechExtensions.Custom.<stamp>.txt`` with the
    stamp ``YYYYMMDDTHHMMSS`` in UTC — deterministically sortable and ASCII
    (ruling 5). A name collision within the same second takes a ``-1``,
    ``-2`` ... suffix rather than overwriting an earlier backup.
    """
    backups = state_dir / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S")
    path = backups / f"{_BACKUP_BASE}.{stamp}.txt"
    counter = 0
    while path.exists():
        counter += 1
        path = backups / f"{_BACKUP_BASE}.{stamp}-{counter}.txt"
    path.write_bytes(raw)
    return path
