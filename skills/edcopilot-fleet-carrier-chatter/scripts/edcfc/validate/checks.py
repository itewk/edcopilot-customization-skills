"""Fleet-carrier-events master observation, allowed sets and file parser.

Pure functions over text and read-only master observation, stdlib only. The
master observation reads EDCoPilot's shipped SpeechExtensions master file and
collects per-owned-tag token/voice observations; missing or unreadable master
files degrade to ``({}, {}, False)``. The parser is pure over the file text
and reports structural findings only in family mode (live mode is deliberately
quiet about foreign blocks: edcg, edcph, edcsc and user content coexist in the
live custom file).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

from edcfc.common.attribution import (
    ATTRIBUTION_SKILL,
    Attribution,
    parse_attribution,
)
from edcfc.state.rules import Rules, effective_target, rules_problems
from edcfc.state.tags import (
    FORCE_TANNOY_TAGS,
    KNOWN_FILTERS,
    OFFICER_TOKENS,
    OFFICER_VOICES,
    OWNED_TAGS,
    OWNER_SIDE_TAGS,
    OWNER_SIDE_TOKENS,
    OWNER_SIDE_VOICES,
    SERVICE_TOKENS,
    SNAPSHOT_TOKENS,
    SNAPSHOT_VOICES,
    WIKI_EVENT_TOKENS,
    WIKI_EVENT_VOICES,
    WIKI_GLOBAL_TOKENS,
)

# The built-in canon meta-terms banned when canon_as_reality is true. Matched
# case-insensitively on word boundaries by the validator; kept here as the
# single source of truth (same 14 terms as edcsc).
CANON_META_TERMS = (
    "Elite Dangerous",
    "game",
    "gamer",
    "gaming",
    "player",
    "players",
    "simulation",
    "simulated",
    "NPC",
    "NPCs",
    "respawn",
    "gameplay",
    "developer",
    "developers",
)

_COMMENT_PREFIX = "<!--"
_REPLACE = "REPLACE"
_UPDATEDB = "UPDATEDB"
_IMG_URL_PREFIX = "img_url="

# A voice tag [<name>] and an identifier-like <token>, with an optional
# leading "$" for tokens such as <$padNum>.
_VOICE_RE = re.compile(r"\[<([^>]+)>\]")
_TOKEN_RE = re.compile(r"<(\$?[A-Za-z][A-Za-z0-9_]*)>")

# Filter and marker patterns copied from edcg's validation module (never
# imported across skills): a filter chunk leads a line or follows a voice tag,
# and each marker inside a chunk is a filter name.
_MARKER_RE = re.compile(r"\(([A-Za-z_]+)\)")
_FILTER_CHUNK_RE = re.compile(r"(?:^|(?<=\]))\s*((?:\([A-Za-z_]+\))+)")
_LEADING_FILTER_RE = re.compile(r"^\s*(?:\([A-Za-z_]+\))+")

# A leading {N} probability prefix. No tag in this family allows one.
_PROBABILITY_RE = re.compile(r"^\s*\{([^{}]*)\}")

# [example] / [\example] are Space Chatter syntax, forbidden here.
_EXAMPLE_RE = re.compile(r"\[example\]|\[\\example\]", re.IGNORECASE)

# A whole-word case-insensitive term pattern (same convention as checks.py).
_WORD_BOUNDARY_TEMPLATE = r"(?<!\w){term}(?!\w)"


@dataclass(frozen=True)
class Finding:
    """One validation finding: an error (exit 1) or a warning (exit 0)."""

    level: str  # "error" or "warning"
    code: str
    message: str


def master_event_observations(
    master_path: Path,
) -> tuple[dict[str, set[str]], dict[str, set[str]], bool]:
    """Per-owned-tag tokens and voices observed in the SpeechExtensions master.

    Returns ``(tokens_by_tag, voices_by_tag, present)``. A missing, unreadable
    or undecodable file yields ``({}, {}, False)``. The read is ``utf-8-sig``
    and CRLF is normalised. An ``@<name>`` line opens a block only when
    ``<name>`` is in :data:`OWNED_TAGS`; any other ``@`` line closes the
    current block. A blank line closes the block; comment, ``UPDATEDB``,
    ``REPLACE`` and ``img_url=`` lines are skipped. Voice names are lowercased;
    token names are kept as observed (resolution is case-insensitive later).
    Every block for a tag is unioned because the master repeats tags.
    """
    try:
        text = master_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return {}, {}, False

    text = text.replace("\r\n", "\n")
    tokens_by_tag: dict[str, set[str]] = {}
    voices_by_tag: dict[str, set[str]] = {}
    current: str | None = None

    for raw_line in text.split("\n"):
        stripped = raw_line.strip()
        if not stripped:
            current = None
            continue
        if stripped.startswith(_COMMENT_PREFIX):
            continue
        if stripped in (_UPDATEDB, _REPLACE):
            continue
        if stripped.startswith(_IMG_URL_PREFIX):
            continue
        if stripped.startswith("@"):
            tag = stripped[1:].strip()
            current = tag if tag in OWNED_TAGS else None
            continue
        if current is None:
            continue
        voices = [match.lower() for match in _VOICE_RE.findall(stripped)]
        if voices:
            voices_by_tag.setdefault(current, set()).update(voices)
        without_voices = _VOICE_RE.sub(" ", stripped)
        tokens = _TOKEN_RE.findall(without_voices)
        if tokens:
            tokens_by_tag.setdefault(current, set()).update(tokens)

    return tokens_by_tag, voices_by_tag, True


def _confirmed_service_tokens(
    installed_services: Iterable[str] | None,
) -> set[str] | None:
    """The lowercased confirmed service set, or None when unrestricted.

    An empty or absent confirmed set means unrestricted, so caller-provided
    ``None`` or an empty iterable both leave the allowed sets untouched.
    """
    if installed_services is None:
        return None
    confirmed = {
        item.strip().lower()
        for item in installed_services
        if isinstance(item, str) and item.strip()
    }
    return confirmed or None


def allowed_event_tokens(
    tag: str,
    master_tokens: Mapping[str, set[str]] | None = None,
    installed_services: Iterable[str] | None = None,
) -> set[str]:
    """The lowercased allowed token set for ``tag``.

    The union of the tag's wiki tokens, the master snapshot tokens, the wiki
    global tokens, and — only when ``tag`` is owner-side — the owner-side base
    token and the owner-side officer tokens, plus any live master observations
    for the tag. On owner-side tags, when ``installed_services`` is given and
    non-empty, service tokens outside that confirmed set are removed after
    the union (master observations cannot re-add them); service tokens are
    ``SERVICE_TOKENS``. Visitor tags are unaffected.
    """
    tokens: set[str] = set()
    for name in WIKI_EVENT_TOKENS.get(tag, ()):
        tokens.add(name.lower())
    for name in SNAPSHOT_TOKENS.get(tag, ()):
        tokens.add(name.lower())
    for name in WIKI_GLOBAL_TOKENS:
        tokens.add(name.lower())
    if tag in OWNER_SIDE_TAGS:
        for name in OWNER_SIDE_TOKENS:
            tokens.add(name.lower())
        for name in OFFICER_TOKENS:
            tokens.add(name.lower())
    if master_tokens is not None:
        for name in master_tokens.get(tag, set()):
            tokens.add(name.lower())
    confirmed = _confirmed_service_tokens(installed_services)
    if confirmed is not None and tag in OWNER_SIDE_TAGS:
        tokens.difference_update(SERVICE_TOKENS - confirmed)
    return tokens


def allowed_event_voices(
    tag: str,
    master_voices: Mapping[str, set[str]] | None = None,
    installed_services: Iterable[str] | None = None,
) -> set[str]:
    """The lowercased allowed voice set for ``tag``.

    The union of the tag's wiki voices, the master snapshot voices, and — only
    when ``tag`` is owner-side — the owner-side base voice and the owner-side
    officer voices, plus any live master observations for the tag. On
    owner-side tags, when ``installed_services`` is given and non-empty,
    service voices outside that confirmed set are removed after the union.
    Visitor tags are unaffected.
    """
    voices: set[str] = set()
    for name in WIKI_EVENT_VOICES.get(tag, ()):
        voices.add(name.lower())
    for name in SNAPSHOT_VOICES.get(tag, ()):
        voices.add(name.lower())
    if tag in OWNER_SIDE_TAGS:
        for name in OWNER_SIDE_VOICES:
            voices.add(name.lower())
        for name in OFFICER_VOICES:
            voices.add(name.lower())
    if master_voices is not None:
        for name in master_voices.get(tag, set()):
            voices.add(name.lower())
    confirmed = _confirmed_service_tokens(installed_services)
    if confirmed is not None and tag in OWNER_SIDE_TAGS:
        voices.difference_update(SERVICE_TOKENS - confirmed)
    return voices


@dataclass
class EventsBlock:
    """One ``@<tag>`` block parsed from an events family or live file.

    ``tag`` is the tag name without the leading ``@``; ``tag_line`` is its
    1-based line number; ``known`` is whether the tag is one of the 43 owned
    tags. ``attribution_state`` is ``"none" | "invalid" | "valid"`` and
    ``attribution`` carries the parsed pair when valid. ``content_lines`` are
    ``(line_number, stripped_line)`` pairs in file order.
    """

    tag: str
    tag_line: int
    known: bool
    attribution_state: str
    attribution: Attribution | None
    content_lines: list[tuple[int, str]]

    @property
    def phrase_lines(self) -> list[tuple[int, str]]:
        """Content lines whose stripped text is not exactly ``REPLACE``."""
        return [
            line for line in self.content_lines if line[1].strip() != _REPLACE
        ]

    @property
    def replace_lines(self) -> list[tuple[int, str]]:
        """Content lines whose stripped text is exactly ``REPLACE``."""
        return [
            line for line in self.content_lines if line[1].strip() == _REPLACE
        ]


@dataclass
class EventsParseResult:
    """Everything the parser observed in an events family or live file."""

    blocks: list[EventsBlock]
    findings: list[Finding]


def parse_events_file(text: str, *, live: bool = False) -> EventsParseResult:
    """Parse fleet-carrier-events file text into blocks and findings.

    CRLF is normalised to LF, lines are numbered 1-based, and a trailing
    empty split element is dropped. A run of consecutive ``<!--`` comment
    lines is tracked as ``comment_run`` and reset by a blank line or any
    non-comment line; an ``@`` line consumes the run to decide its
    attribution state and opens a new block. Any other line is a content line
    of the open block, or an ``outside_block`` finding when no block is open.
    A comment line closes the current block and starts a new comment run.

    In family mode (``live=False``) findings are emitted for ``outside_block``,
    ``tag_unknown`` (unknown tag or a tag carrying ``<~>`` fields),
    ``tag_duplicate`` (a repeated owned tag), ``attribution_missing`` (owned
    block, state ``"none"``) and ``attribution_invalid`` (owned block, state
    ``"invalid"``), each message prefixed ``line <n>: ``. In live mode no
    parser findings are emitted at all.
    """
    normalized = text.replace("\r\n", "\n")
    lines = normalized.split("\n")
    if lines and lines[-1] == "":
        lines.pop()

    blocks: list[EventsBlock] = []
    findings: list[Finding] = []
    comment_run: list[str] = []
    current: EventsBlock | None = None
    seen_owned: dict[str, int] = {}

    def add_error(code: str, message: str) -> None:
        findings.append(Finding("error", code, message))

    for line_number, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped:
            current = None
            comment_run = []
            continue
        if stripped.startswith(_COMMENT_PREFIX):
            current = None
            comment_run.append(stripped)
            continue
        if stripped.startswith("@"):
            tag = stripped[1:].strip()
            known = tag in OWNED_TAGS
            state, attribution = parse_attribution(comment_run)
            block = EventsBlock(
                tag=tag,
                tag_line=line_number,
                known=known,
                attribution_state=state,
                attribution=attribution,
                content_lines=[],
            )
            blocks.append(block)
            current = block
            comment_run = []
            if not live:
                if not known or "<~>" in tag:
                    add_error(
                        "tag_unknown",
                        f"line {line_number}: unknown tag @{tag}",
                    )
                if known:
                    if tag in seen_owned:
                        add_error(
                            "tag_duplicate",
                            f"line {line_number}: duplicate tag @{tag} "
                            f"(first seen at line {seen_owned[tag]})",
                        )
                    else:
                        seen_owned[tag] = line_number
                    if state == "none":
                        add_error(
                            "attribution_missing",
                            f"line {line_number}: block @{tag} has no "
                            "attribution pair directly above its tag",
                        )
                    elif state == "invalid":
                        add_error(
                            "attribution_invalid",
                            f"line {line_number}: block @{tag} has an "
                            "invalid attribution pair",
                        )
            continue

        comment_run = []
        if current is not None:
            current.content_lines.append((line_number, stripped))
        elif not live:
            add_error(
                "outside_block",
                f"line {line_number}: content line outside any tag block: "
                f"{stripped[:60]}",
            )

    return EventsParseResult(blocks=blocks, findings=findings)


# ---------------------------------------------------------------------------
# Content validation
# ---------------------------------------------------------------------------


def _word_pattern(term: str) -> re.Pattern[str]:
    """A case-insensitive whole-word pattern for a banned/meta term."""
    return re.compile(
        _WORD_BOUNDARY_TEMPLATE.format(term=re.escape(term)),
        re.IGNORECASE,
    )


def _at(tag: str, line_number: int, detail: str) -> str:
    """A finding message naming the tag and 1-based line."""
    return f"line {line_number}: @{tag}: {detail}"


def _strip_probability_prefix(line: str) -> str:
    """Remove one leading {N} probability prefix so later scans see the text.

    Without this, a prefix at the start of a line blocks ``_FILTER_CHUNK_RE``
    and ``_LEADING_FILTER_RE`` from recognising filter chunks that follow it.
    """
    return _PROBABILITY_RE.sub("", line, count=1)


def _strip_markup(line: str) -> str:
    """Line text with a leading {N}, filter chunks and voice tags removed."""
    text = _strip_probability_prefix(line)
    text = _FILTER_CHUNK_RE.sub("", text)
    text = _VOICE_RE.sub(" ", text)
    return text


def _strip_for_words(line: str) -> str:
    """Line text with {N}, filter chunks, voice tags and <tokens> removed."""
    return re.sub(r"<[^>]*>", " ", _strip_markup(line))


def _tokens_in(line: str) -> list[str]:
    """Token names in a line after {N}, filters and voices are stripped."""
    return _TOKEN_RE.findall(_strip_markup(line))


def _filter_names(line: str) -> list[str]:
    """Filter marker names from filter chunks in a line, in order."""
    text = _strip_probability_prefix(line)
    return [
        name
        for chunk in _FILTER_CHUNK_RE.findall(text)
        for name in _MARKER_RE.findall(chunk)
    ]


def _voice_led_ok(line: str, allowed_voices: set[str]) -> bool:
    """True when a voice-led line starts with an allowed voice tag.

    A leading {N} prefix and leading filter chunks are stripped first so
    ``(forcetannoy)[<AdVoice1>] x`` is a filter_position finding, not a
    voice_shape finding.
    """
    rest = _strip_probability_prefix(line)
    rest = _LEADING_FILTER_RE.sub("", rest)
    match = _VOICE_RE.match(rest)
    if match is None:
        return False
    name = match.group(1)
    if any(char.isspace() for char in name):
        return False
    return name.lower() in allowed_voices


def _check_replace(block: EventsBlock, rules: Rules) -> list[Finding]:
    """REPLACE must appear exactly once, first, only when replace_shipped."""
    findings: list[Finding] = []
    replaces = block.replace_lines
    if not rules.replace_shipped:
        for line_number, _line in replaces:
            findings.append(
                Finding(
                    "error",
                    "replace_unexpected",
                    _at(
                        block.tag,
                        line_number,
                        "REPLACE is not allowed unless rules.replace_shipped "
                        "is true",
                    ),
                )
            )
        return findings
    if not replaces:
        findings.append(
            Finding(
                "error",
                "replace_missing",
                _at(
                    block.tag,
                    block.tag_line,
                    "rules.replace_shipped is true but the block has no "
                    "REPLACE first content line",
                ),
            )
        )
        return findings
    first_line = (
        block.content_lines[0][0] if block.content_lines else None
    )
    for line_number, _line in replaces:
        if line_number != first_line:
            findings.append(
                Finding(
                    "error",
                    "replace_position",
                    _at(
                        block.tag,
                        line_number,
                        "REPLACE must be the first content line and appear "
                        "only once",
                    ),
                )
            )
    return findings


def _check_probability(
    tag: str,
    line_number: int,
    line: str,
) -> list[Finding]:
    """Any leading {N} prefix is forbidden; the prefix is malformed or not."""
    if not line.lstrip().startswith("{"):
        return []
    return [
        Finding(
            "error",
            "probability_forbidden",
            _at(
                tag,
                line_number,
                "probability prefix is not allowed in fleet-carrier-events "
                "content",
            ),
        )
    ]


def _check_block_lines(
    block: EventsBlock,
    master_tokens: Mapping[str, set[str]] | None,
    master_voices: Mapping[str, set[str]] | None,
    master_present: bool,
    findings: list[Finding],
    installed_services: set[str] | None = None,
) -> None:
    """Per-line content checks for one owned block (in both modes)."""
    tag = block.tag
    allowed_tokens = allowed_event_tokens(
        tag, master_tokens, installed_services
    )
    allowed_voices = allowed_event_voices(
        tag, master_voices, installed_services
    )
    forbidden_level = "error" if master_present else "warning"

    for line_number, line in block.content_lines:
        stripped = line.strip()
        if stripped == _REPLACE:
            continue
        if stripped == _UPDATEDB:
            findings.append(
                Finding(
                    "error",
                    "updatedb_forbidden",
                    _at(
                        tag,
                        line_number,
                        "UPDATEDB is not allowed in the fleet-carrier-events "
                        "file",
                    ),
                )
            )
            continue
        if _EXAMPLE_RE.search(line):
            findings.append(
                Finding(
                    "error",
                    "example_wrapper",
                    _at(
                        tag,
                        line_number,
                        "[example]/[\\example] belongs to Space Chatter, not "
                        "fleet carrier events",
                    ),
                )
            )
            continue

        findings.extend(_check_probability(tag, line_number, line))

        if not _voice_led_ok(line, allowed_voices):
            findings.append(
                Finding(
                    "error",
                    "voice_shape",
                    _at(
                        tag,
                        line_number,
                        "voice-led line must start with an allowed voice "
                        "tag [<voice>]",
                    ),
                )
            )

        for voice in _VOICE_RE.findall(line):
            if any(char.isspace() for char in voice):
                findings.append(
                    Finding(
                        "error",
                        "voice_name",
                        _at(
                            tag,
                            line_number,
                            f"voice name {voice!r} contains whitespace; a "
                            "voice name is one token",
                        ),
                    )
                )
                continue
            if voice.lower() in allowed_voices:
                continue
            findings.append(
                Finding(
                    forbidden_level,
                    "voice_unknown",
                    _at(
                        tag,
                        line_number,
                        f"unknown voice {voice} for @{tag}",
                    ),
                )
            )

        seen_tokens: set[str] = set()
        for token in _tokens_in(line):
            lowered = token.lower()
            if lowered in seen_tokens:
                continue
            seen_tokens.add(lowered)
            if lowered in allowed_tokens:
                continue
            findings.append(
                Finding(
                    forbidden_level,
                    "token_unknown",
                    _at(
                        tag,
                        line_number,
                        f"unknown token <{token}> for @{tag}",
                    ),
                )
            )

        filter_text = _strip_probability_prefix(line)
        names = _filter_names(line)
        for name in dict.fromkeys(names):
            if name not in KNOWN_FILTERS:
                findings.append(
                    Finding(
                        "error",
                        "filter_unknown",
                        _at(
                            tag,
                            line_number,
                            f"unknown filter ({name})",
                        ),
                    )
                )
        if "allbusiness" in names:
            findings.append(
                Finding(
                    "error",
                    "filter_banned",
                    _at(
                        tag,
                        line_number,
                        "(allbusiness) is not allowed in generated "
                        "fleet-carrier content",
                    ),
                )
            )
        if _VOICE_RE.search(filter_text) and _LEADING_FILTER_RE.match(
            filter_text
        ):
            findings.append(
                Finding(
                    "error",
                    "filter_position",
                    _at(
                        tag,
                        line_number,
                        "filter marker before the first voice tag; put "
                        "filters after the voice tag",
                    ),
                )
            )
        if tag in FORCE_TANNOY_TAGS and "forcetannoy" not in names:
            findings.append(
                Finding(
                    "error",
                    "filter_missing",
                    _at(
                        tag,
                        line_number,
                        "line in @%s must carry (forcetannoy)" % tag,
                    ),
                )
            )


def _check_counts(
    rules: Rules,
    parsed: EventsParseResult,
    checked_blocks: list[EventsBlock],
    live: bool,
    findings: list[Finding],
) -> None:
    """Per-tag phrase counts against each tag's effective target."""
    if live:
        for block in checked_blocks:
            target = effective_target(rules, block.tag)
            if target is None:
                continue
            count = len(block.phrase_lines)
            if target == 0:
                findings.append(
                    Finding(
                        "error",
                        "count_tag",
                        _at(
                            block.tag,
                            block.tag_line,
                            "block is present but its effective target is 0",
                        ),
                    )
                )
            elif count != target:
                findings.append(
                    Finding(
                        "error",
                        "count_tag",
                        _at(
                            block.tag,
                            block.tag_line,
                            f"block has {count} phrase line(s), target is "
                            f"{target}",
                        ),
                    )
                )
        return

    blocks_by_tag: dict[str, list[EventsBlock]] = {}
    for block in parsed.blocks:
        if block.known:
            blocks_by_tag.setdefault(block.tag, []).append(block)
    for tag in OWNED_TAGS:
        target = effective_target(rules, tag)
        if target is None:
            continue
        blocks = blocks_by_tag.get(tag, [])
        if not blocks:
            if target > 0:
                findings.append(
                    Finding(
                        "error",
                        "count_tag",
                        f"@{tag}: block is missing, target is {target}",
                    )
                )
            continue
        for block in blocks:
            count = len(block.phrase_lines)
            if target == 0:
                findings.append(
                    Finding(
                        "error",
                        "count_tag",
                        _at(
                            tag,
                            block.tag_line,
                            "block is present but its effective target is 0",
                        ),
                    )
                )
            elif count != target:
                findings.append(
                    Finding(
                        "error",
                        "count_tag",
                        _at(
                            tag,
                            block.tag_line,
                            f"block has {count} phrase line(s), target is "
                            f"{target}",
                        ),
                    )
                )


def _check_duplicates(
    checked_blocks: list[EventsBlock],
    findings: list[Finding],
) -> None:
    """Exact duplicate stripped phrase lines within one tag."""
    seen: dict[str, dict[str, int]] = {}
    for block in checked_blocks:
        tag_seen = seen.setdefault(block.tag, {})
        for line_number, line in block.phrase_lines:
            key = line.strip()
            if key == _UPDATEDB:
                continue
            if key in tag_seen:
                findings.append(
                    Finding(
                        "error",
                        "duplicate",
                        _at(
                            block.tag,
                            line_number,
                            f"duplicate phrase line {key!r} (first at line "
                            f"{tag_seen[key]})",
                        ),
                    )
                )
            else:
                tag_seen[key] = line_number


def _check_terms(
    rules: Rules,
    checked_blocks: list[EventsBlock],
    findings: list[Finding],
) -> None:
    """Configured banned words and canon meta-terms in stripped line text."""
    banned_words = (
        rules.banned_words if isinstance(rules.banned_words, list) else []
    )
    banned_patterns = [
        (term, _word_pattern(term))
        for term in banned_words
        if isinstance(term, str) and term.strip()
    ]
    canon_patterns: list[tuple[str, re.Pattern[str]]] = []
    if rules.canon_as_reality:
        canon_patterns = [
            (term, _word_pattern(term)) for term in CANON_META_TERMS
        ]
    for block in checked_blocks:
        for line_number, line in block.phrase_lines:
            key = line.strip()
            if key in (_REPLACE, _UPDATEDB):
                continue
            text = _strip_for_words(line)
            for term, pattern in banned_patterns:
                if pattern.search(text):
                    findings.append(
                        Finding(
                            "error",
                            "banned_word",
                            _at(
                                block.tag,
                                line_number,
                                f'banned word "{term}"',
                            ),
                        )
                    )
            for term, pattern in canon_patterns:
                if pattern.search(text):
                    findings.append(
                        Finding(
                            "error",
                            "canon_meta",
                            _at(
                                block.tag,
                                line_number,
                                f'canon meta-term "{term}" (canon must be '
                                "treated as reality)",
                            ),
                        )
                    )


def _check_ascii(
    text: str,
    checked_blocks: list[EventsBlock],
) -> list[Finding]:
    """Content lines are printable ASCII 0x20-0x7E.

    Inspects the raw source lines by line number (not the parser's stripped
    lines) so trailing tabs, form-feeds and NBSP characters stripped from
    ``content_lines`` are still caught. Attribution comment lines are not
    content lines and are exempt (they carry the robot emoji).
    """
    raw_lines = text.replace("\r\n", "\n").split("\n")
    content_tags: dict[int, str] = {}
    for block in checked_blocks:
        for line_number, _line in block.content_lines:
            content_tags.setdefault(line_number, block.tag)
    findings: list[Finding] = []
    for line_number in sorted(content_tags):
        raw = (
            raw_lines[line_number - 1]
            if 1 <= line_number <= len(raw_lines)
            else ""
        )
        for char in raw:
            code = ord(char)
            if 0x20 <= code <= 0x7E:
                continue
            findings.append(
                Finding(
                    "error",
                    "ascii",
                    _at(
                        content_tags[line_number],
                        line_number,
                        "non-ASCII or control character "
                        f"U+{code:04X} in content line",
                    ),
                )
            )
            break
    return findings


def _select_live_blocks(
    parsed: EventsParseResult,
) -> tuple[list[EventsBlock], list[Finding]]:
    """Live mode: valid attributed owned blocks, plus tag_conflict findings.

    Unowned blocks are ignored. An owned block whose attribution is missing,
    invalid or names another skill is ``tag_conflict`` and its content checks
    are skipped. A second attributed block for the same owned tag is also
    ``tag_conflict`` and skipped.
    """
    selected: list[EventsBlock] = []
    findings: list[Finding] = []
    seen: dict[str, EventsBlock] = {}
    for block in parsed.blocks:
        if not block.known:
            continue
        attribution = block.attribution
        if (
            block.attribution_state != "valid"
            or attribution is None
            or attribution.skill != ATTRIBUTION_SKILL
        ):
            findings.append(
                Finding(
                    "error",
                    "tag_conflict",
                    _at(
                        block.tag,
                        block.tag_line,
                        f"live block is not attributed to {ATTRIBUTION_SKILL}; "
                        "resolve the conflict",
                    ),
                )
            )
            continue
        if block.tag in seen:
            findings.append(
                Finding(
                    "error",
                    "tag_conflict",
                    _at(
                        block.tag,
                        block.tag_line,
                        f"duplicate attributed live block for @{block.tag} "
                        f"(first at line {seen[block.tag].tag_line})",
                    ),
                )
            )
            continue
        seen[block.tag] = block
        selected.append(block)
    return selected, findings


def validate_events_content(
    text: str,
    rules: Rules,
    *,
    master_tokens: Mapping[str, set[str]] | None = None,
    master_voices: Mapping[str, set[str]] | None = None,
    master_present: bool,
    live: bool = False,
) -> list[Finding]:
    """Validate fleet-carrier-events content text and return the findings.

    Findings are ordered: ``master_missing`` warning (when the master file is
    absent), parser findings, ``rules`` problems, per-block findings,
    ``count_tag``, ``duplicate``, ``banned_word``/``canon_meta`` and finally
    ``ascii``. A missing master degrades unknown token/voice findings from
    errors to warnings. In live mode only owned blocks attributed to this
    skill are content-checked; other owned blocks are ``tag_conflict`` and
    unowned blocks are ignored.
    """
    parsed = parse_events_file(text, live=live)
    findings: list[Finding] = []
    if not master_present:
        findings.append(
            Finding(
                "warning",
                "master_missing",
                "master file not found; token and voice validation is limited "
                "to the shipped baseline sets",
            )
        )
    findings.extend(parsed.findings)
    rule_tags = () if live else OWNED_TAGS
    for error, _fix in rules_problems(rules, rule_tags):
        findings.append(Finding("error", "rules", error))

    if live:
        checked_blocks, conflicts = _select_live_blocks(parsed)
        findings.extend(conflicts)
    else:
        checked_blocks = [block for block in parsed.blocks if block.known]

    installed_services = getattr(rules, "installed_services", None)
    confirmed: set[str] | None = None
    if isinstance(installed_services, list) and installed_services:
        confirmed = {
            item.strip().lower()
            for item in installed_services
            if isinstance(item, str) and item.strip()
        }

    for block in checked_blocks:
        findings.extend(_check_replace(block, rules))
        _check_block_lines(
            block,
            master_tokens,
            master_voices,
            master_present,
            findings,
            confirmed,
        )

    _check_counts(rules, parsed, checked_blocks, live, findings)
    _check_duplicates(checked_blocks, findings)
    _check_terms(rules, checked_blocks, findings)
    findings.extend(_check_ascii(text, checked_blocks))
    return findings
