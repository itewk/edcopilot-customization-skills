"""Shared events writer and surgical push engine for the speech-extension skills.

This package is stdlib-only Python: no third-party packages, no network, and
no imports of the skill packages. The skill modules keep their own payload,
content and push exception classes, result dataclasses, attribution renderer,
validators, rules helpers and runtime-git bindings; they hand those to this
engine through an :class:`EventsWriterSpec`. Every divergence between the
skills (wording, validation flags, duplicate scope, README refresh, leading
blank removal, commit subject, backup directory convention) is a spec field.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from edcshared.fileio import (
    BOM,
    dominant_newline,
    existing_file_text,
    normalize_provenance,
)


@dataclass(frozen=True)
class EventsWriterSpec:
    """Everything a skill customises in the shared events writer engine."""

    # Identity and wording.
    attribution_skill: str
    tag_kind: str
    owned_tag_count: int | None
    content_fix: str
    duplicate_fix: str
    target_zero_fix: str | None
    runtime_commit_subject: str

    # Behaviour flags.
    require_nonempty_blocks: bool
    validate_owned_tags_in_payload: bool
    precheck_blocks: bool
    collect_warnings: bool
    refresh_readme_after_write: bool
    skip_leading_blank_on_leading_removal: bool

    # Data.
    owned_tags: frozenset[str]

    # Skill-local exception classes and result factories.
    payload_error_cls: type
    content_error_cls: type
    push_error_cls: type
    make_write_result: Callable[..., object]
    make_read_block: Callable[..., object]
    make_content_result: Callable[..., object]
    make_push_result: Callable[..., object]

    # Skill hooks (resolved at call time by the adapters).
    render_attribution: Callable[..., tuple[str, str]]
    parse_events_file: Callable[..., object]
    validate_events_content: Callable[..., list]
    rules_problems: Callable[..., list[tuple[str, str]]]
    effective_target: Callable[..., int | None]
    refresh_readme: Callable[[Path], None] | None
    utc_stamp: Callable[[], str]
    atomic_write_bytes: Callable[[Path, bytes], None]
    backup_bytes: Callable[[bytes, Path], Path]
    is_git_repo: Callable[[Path], bool]
    ensure_clean: Callable[[Path], None]
    validate_co_author: Callable[[str | None, Path], str]
    commit_live_file: Callable[..., str]
    unstage_live_file: Callable[[Path, Path], None]


# ---------------------------------------------------------------------------
# Payload validation
# ---------------------------------------------------------------------------


def validate_payload(payload, *, spec: EventsWriterSpec) -> list[tuple[str, str]]:
    """Every problem with ``payload`` as an ``(error, fix)`` pair.

    Empty means valid. Problems are aggregated, not fail-fast. The payload
    must be a dict with a ``blocks`` list (non-empty when the spec requires
    it); every block is a dict with a non-empty string ``tag``, no duplicate
    tags (every non-empty tag, or only owned tags when the spec validates
    owned tags in the payload), and a non-empty list of non-empty string
    ``lines`` (blank-after-strip lines, embedded CR/LF, comment lines starting
    with ``<!--`` and tag lines starting with ``@`` are rejected).
    ``provenance`` objects may appear at the top level and/or per block; each
    present object is a dict with non-empty string ``model`` and
    ``thinking_level`` and an optional string ``prompted_by`` (null/absent
    means "use the fallback"). Every block must have an effective provenance
    (its own or the top-level one). Unknown keys are ignored for forward
    compatibility.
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
    elif spec.require_nonempty_blocks and not blocks:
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
            errors.extend(_validate_block(block, index, spec=spec))
            if not isinstance(block, dict):
                continue
            tag = block.get("tag")
            if isinstance(tag, str):
                stripped = tag.strip()
                if spec.validate_owned_tags_in_payload:
                    duplicate_eligible = stripped in spec.owned_tags
                else:
                    duplicate_eligible = bool(stripped)
                if duplicate_eligible:
                    if stripped in seen_tags:
                        errors.append(
                            (
                                f'"blocks[{index}]" duplicates tag '
                                f"{stripped!r} (first seen at "
                                f"blocks[{seen_tags[stripped]}])",
                                spec.duplicate_fix,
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


def _validate_tag(
    block: dict, index: int, *, spec: EventsWriterSpec
) -> list[tuple[str, str]]:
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
                f"{spec.tag_kind}",
            )
        ]
    stripped = tag.strip()
    if not stripped:
        return [
            (
                f'{where} "tag" must be a non-empty string',
                f'set "tag" to one of the owned {spec.tag_kind}',
            )
        ]
    if spec.validate_owned_tags_in_payload and stripped not in spec.owned_tags:
        return [
            (
                f'{where} "tag" {stripped!r} is not one of the owned '
                f"{spec.tag_kind}",
                f"use one of the {spec.owned_tag_count} owned {spec.tag_kind} "
                "(the owned-tag rule; see references/events-format.md)",
            )
        ]
    return []


def _validate_block(
    block, index: int, *, spec: EventsWriterSpec
) -> list[tuple[str, str]]:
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
    errors = _validate_tag(block, index, spec=spec)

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
# Rendering
# ---------------------------------------------------------------------------


def render_family(
    blocks: list[dict],
    *,
    replace_shipped: bool,
    version: str,
    newline: str = "\n",
    spec: EventsWriterSpec,
) -> str:
    """Render resolved blocks into the events family file's text.

    Each block supplies its stripped ``tag``, ``lines`` and resolved
    ``provenance`` (``prompted_by``, ``model``, ``thinking_level``). Every
    block opens with the two-line attribution pair from the spec's renderer,
    then ``@<tag>``, then ``REPLACE`` when ``replace_shipped`` is true, then
    the stripped lines. Blocks are separated by one blank line; the text ends
    with one trailing newline; no blocks render as ``""``.
    """
    all_lines: list[str] = []
    for index, block in enumerate(blocks):
        if index > 0:
            all_lines.append("")
        provenance = block.get("provenance") or {}
        prompted_line, authored_line = spec.render_attribution(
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
# write_family
# ---------------------------------------------------------------------------


def write_family(
    payload: dict,
    *,
    family_path: Path,
    rules,
    master_tokens: Mapping[str, set[str]] | None,
    master_voices: Mapping[str, set[str]] | None,
    master_present: bool,
    default_prompted_by: str | None,
    version: str,
    spec: EventsWriterSpec,
):
    """Validate ``payload`` and write the events family file.

    Refuses with the spec's payload error before touching any file when the
    payload schema is invalid, the configured events rules have problems (or
    an owned tag has no effective target), a block fails the optional
    pre-write owned-tag/duplicate/effective-target precheck, or the content
    validator reports any error-level finding on the rendered text;
    warning-level findings are surfaced on the result only when the spec
    collects warnings. Provenance is resolved per block (its own provenance,
    else the top-level provenance) with :func:`normalize_provenance`. The
    file is written atomically as UTF-8 without BOM using the existing family
    file's dominant newline (``os.linesep`` for a new file), then the README
    is refreshed when the spec asks for it.
    """
    errors = validate_payload(payload, spec=spec)
    if errors:
        raise spec.payload_error_cls(errors)
    problems = spec.rules_problems(rules)
    if problems:
        raise spec.payload_error_cls(problems)

    if spec.precheck_blocks:
        block_errors: list[tuple[str, str]] = []
        seen_tags: set[str] = set()
        for block in payload["blocks"]:
            tag = block["tag"].strip()
            if tag not in spec.owned_tags:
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
                        spec.duplicate_fix,
                    )
                )
                continue
            seen_tags.add(tag)
            if spec.effective_target(rules, tag) == 0:
                block_errors.append(
                    (
                        f"tag @{tag} has effective target 0",
                        spec.target_zero_fix,
                    )
                )
        if block_errors:
            raise spec.payload_error_cls(block_errors)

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
                "provenance": normalize_provenance(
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
        spec=spec,
    )
    findings = spec.validate_events_content(
        validation_text,
        rules,
        master_tokens=master_tokens,
        master_voices=master_voices,
        master_present=master_present,
    )
    error_findings = [
        finding for finding in findings if finding.level == "error"
    ]
    if error_findings:
        raise spec.payload_error_cls(
            [(finding.message, spec.content_fix) for finding in error_findings]
        )
    warnings: tuple[str, ...] = ()
    if spec.collect_warnings:
        warnings = tuple(
            finding.message for finding in findings if finding.level == "warning"
        )

    newline = dominant_newline(existing_file_text(family_path))
    text = render_family(
        resolved,
        replace_shipped=rules.replace_shipped,
        version=version,
        newline=newline,
        spec=spec,
    )
    spec.atomic_write_bytes(family_path, text.encode("utf-8"))
    if spec.refresh_readme_after_write:
        spec.refresh_readme(family_path.parent.parent / "README.md")

    return spec.make_write_result(
        file_path=family_path,
        blocks_written=len(resolved),
        tags=tag_counts,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# read_family
# ---------------------------------------------------------------------------


def read_family(family_path: Path, *, spec: EventsWriterSpec):
    """Read the generated events family file into structured content.

    A missing family file yields ``present=False`` with no blocks and no
    tags. The read tolerates a UTF-8 BOM. Any parser finding raises the
    spec's content error carrying the findings. Each returned block carries
    its tag, phrase lines (``REPLACE`` excluded) and provenance dict
    ``{"prompted_by", "model", "thinking_level"}`` from the attribution pair;
    ``tags`` counts phrase lines per tag.
    """
    text = existing_file_text(family_path)
    if text is None:
        return spec.make_content_result(
            present=False,
            family_path=family_path,
            blocks=[],
            tags={},
        )

    parsed = spec.parse_events_file(text)
    if parsed.findings:
        raise spec.content_error_cls(parsed.findings)

    blocks: list = []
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
            spec.make_read_block(
                tag=block.tag,
                lines=lines,
                provenance=provenance,
            )
        )
        tags[block.tag] = tags.get(block.tag, 0) + len(lines)

    return spec.make_content_result(
        present=True,
        family_path=family_path,
        blocks=blocks,
        tags=tags,
    )


# ---------------------------------------------------------------------------
# push_family
# ---------------------------------------------------------------------------


def family_renderings(
    family_text: str, *, spec: EventsWriterSpec
) -> dict[str, list[str]]:
    """The owned-tag blocks of the family file, in family-file order.

    Each value is the block's rendering: its attribution pair lines (rendered
    from the parsed pair, or the raw comment run when no pair parsed), the tag
    line, and the content lines in order (``REPLACE`` included when present).
    Unknown tags and duplicate tags are ignored (the first block for a tag
    wins), mirroring the parser's owned-tag focus.
    """
    parsed = spec.parse_events_file(family_text)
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
                spec.render_attribution(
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
    lines: list[str],
    renderings: dict[str, list[str]],
    *,
    spec: EventsWriterSpec,
) -> list[str]:
    """Reconcile owned-tag regions in place and append the missing blocks.

    An owned region is the attribution pair directly above the tag, the tag
    line and its following content lines up to the first blank line, next
    ``@`` line, comment line, or EOF. Every line outside a region - including
    user comments above the pair, blank lines, and any loose content line
    after a blank line - is preserved verbatim. A region for an owned tag
    present in the family is replaced in place, keeping the live file's blank
    separation; a region for an owned tag absent from the family is removed,
    collapsing the doubled blank separation at the removal site. Family
    blocks with no live region are appended at EOF separated by exactly one
    blank line.
    """
    regions: dict[int, tuple[int, str]] = {}
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.startswith("@"):
            tag = stripped[1:].strip()
            if tag in spec.owned_tags:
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
            if spec.skip_leading_blank_on_leading_removal:
                if not out:
                    # The removed region was at the start of the file: skip
                    # the one blank separator that followed so no leading
                    # blank line appears.
                    if end < len(lines) and not lines[end].strip():
                        end += 1
                elif end < len(lines) and lines[end].strip():
                    out.append("")
            elif out and end < len(lines) and lines[end].strip():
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


def _check_live_conflicts(live_text: str, *, spec: EventsWriterSpec) -> None:
    """Refuse an owned-tag live block not attributed to us, or a duplicate.

    An owned-tag block without this skill's attribution refuses, and a second
    attributed live block for an owned tag that already appeared refuses
    naming both lines (mirroring the validator's ``tag_conflict`` duplicate).
    """
    parsed = spec.parse_events_file(live_text, live=True)
    seen_owned: dict[str, int] = {}
    for block in parsed.blocks:
        if not block.known:
            continue
        attribution = block.attribution
        if (
            block.attribution_state != "valid"
            or attribution is None
            or attribution.skill != spec.attribution_skill
        ):
            raise spec.push_error_cls(
                f"line {block.tag_line}: @{block.tag} is owned by this skill "
                f"but the live block has no {spec.attribution_skill} "
                "attribution",
                "remove or rename the conflicting block by hand (or move it "
                "to another tag), then push again",
            )
        if block.tag in seen_owned:
            raise spec.push_error_cls(
                f"line {block.tag_line}: duplicate attributed live block for "
                f"@{block.tag} (first at line {seen_owned[block.tag]})",
                "remove one duplicate block by hand, then push again",
            )
        seen_owned[block.tag] = block.tag_line


def push_family(
    family_path: Path,
    live_path: Path,
    backup_dir: Path,
    *,
    auto_commit: bool = True,
    co_author: str | None = None,
    spec: EventsWriterSpec,
):
    """Surgically deploy owned-tag family blocks into the shared live file.

    Raises :class:`FileNotFoundError` when the family file is missing and
    the spec's push error for conflicts or runtime-repository refusals.

    Only owned-tag regions are reconciled in place. Blocks present in the
    family replace their live region (or are appended at EOF separated by one
    blank line), and regions for owned tags absent from the family are
    removed with the doubled blank separation collapsed. Every other live
    line is preserved verbatim. An owned-tag live block without this skill's
    attribution, or a duplicate attributed live block for the same owned tag,
    refuses before any write, backup or commit. The output is UTF-8 without
    BOM in the live file's dominant newline (``os.linesep`` when the live
    file is missing).

    When the rebuilt bytes equal the live bytes the push is a no-op: no
    write, backup, dirty-tree check or commit. For a git-backed live folder
    the tree must be clean and, with ``auto_commit`` true, a valid single-line
    ``co_author`` is required before writing; the live file is written
    atomically and committed alone with the spec's runtime commit subject and
    the trailer, restoring the previous bytes and unstaging the live path if
    the commit fails. With ``auto_commit`` false the write is left uncommitted
    and dirty. For a non-git folder non-empty previous live bytes are backed
    up through the spec's backup hook before the atomic write.
    """
    family_text = family_path.read_bytes().decode("utf-8-sig")
    renderings = family_renderings(family_text, spec=spec)

    try:
        original: bytes | None = live_path.read_bytes()
    except FileNotFoundError:
        original = None
    raw = original
    if raw is not None and raw.startswith(BOM):
        raw = raw[len(BOM):]
    text = raw.decode("utf-8") if raw is not None else ""
    newline = dominant_newline(text if raw is not None else None)

    _check_live_conflicts(text, spec=spec)

    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out = _rebuild_live(lines, renderings, spec=spec)
    data = (newline.join(out) + newline).encode("utf-8") if out else b""

    blocks_written = len(renderings)
    runtime_repo = spec.is_git_repo(live_path.parent)

    if (original is None and not data) or (
        original is not None and data == original
    ):
        return spec.make_push_result(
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
        spec.ensure_clean(repo_root)
        validated_co_author: str | None = None
        if auto_commit:
            validated_co_author = spec.validate_co_author(co_author, repo_root)
        spec.atomic_write_bytes(live_path, data)
        if not auto_commit:
            return spec.make_push_result(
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
            commit_hash = spec.commit_live_file(
                repo_root,
                live_path,
                validated_co_author,
                subject=spec.runtime_commit_subject,
            )
        except spec.push_error_cls:
            try:
                if original is not None:
                    spec.atomic_write_bytes(live_path, original)
                else:
                    live_path.unlink(missing_ok=True)
            finally:
                spec.unstage_live_file(repo_root, live_path)
            raise
        return spec.make_push_result(
            file_path=live_path,
            backup_path=None,
            bytes_written=len(data),
            blocks_written=blocks_written,
            commit_hash=commit_hash,
            unchanged=False,
            runtime_repo=True,
        )

    backup_path = (
        spec.backup_bytes(original, backup_dir) if original else None
    )
    spec.atomic_write_bytes(live_path, data)
    return spec.make_push_result(
        file_path=live_path,
        backup_path=backup_path,
        bytes_written=len(data),
        blocks_written=blocks_written,
        commit_hash=None,
        unchanged=False,
        runtime_repo=False,
    )
