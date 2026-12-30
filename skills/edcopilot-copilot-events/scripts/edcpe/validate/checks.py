"""Copilot-events master observation, allowed sets and file parser.

Pure functions over text and read-only master observation, stdlib only. The
master observation reads EDCoPilot's shipped SpeechExtensions master file and
collects per-owned-tag token observations (tokens only: this family has no
voices); missing or unreadable master files degrade to ``({}, False)``. The
parser is pure over the file text and reports structural findings only in
family mode (live mode is deliberately quiet about foreign blocks: edcg,
edcph, edcsc, edcfc and user content coexist in the live custom file).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from edcpe.common.attribution import (
    ATTRIBUTION_SKILL,
    Attribution,
    parse_attribution,
)
from edcpe.state.rules import (
    Rules,
    effective_target,
    resolve_filter_balance,
    rules_problems,
)
from edcpe.state.tags import (
    DELIVERY_TOKENS,
    EVENT_SHAPES,
    KNOWN_FILTERS,
    OWNED_TAGS,
    SNAPSHOT_TOKENS,
    WIKI_EVENT_TOKENS,
    WIKI_GLOBAL_TOKENS,
    filter_canonical,
)

# The built-in canon meta-terms banned when canon_as_reality is true. Matched
# case-insensitively on word boundaries by the validator; kept here as the
# single source of truth (same 14 terms as the sibling skills).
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
# leading "$" for tokens such as <$coreMaterial>. There are no voices in this
# family: any [<...>] tag is a voice_shape finding.
_VOICE_RE = re.compile(r"\[<([^>]+)>\]")
_TOKEN_RE = re.compile(r"<(\$?[A-Za-z][A-Za-z0-9_]*)>")

# A <STYLE:...> delivery tag, matched case-insensitively.
_STYLE_RE = re.compile(r"<STYLE:[^>]*>", re.IGNORECASE)

# Filter marker and leading filter chain. Filters lead the line in one
# contiguous chain, e.g. (profanity)(innuendo)...
_MARKER_RE = re.compile(r"\(([A-Za-z_]+)\)")
_LEADING_FILTER_RE = re.compile(r"^\s*((?:\([A-Za-z_]+\))+)")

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


def _master_tag_name(stripped_line: str) -> str:
    """The tag name on an ``@`` line, comments and trailing REPLACE removed."""
    name = stripped_line[1:]
    if _COMMENT_PREFIX in name:
        name = name.split(_COMMENT_PREFIX, 1)[0]
    name = name.strip()
    parts = name.rsplit(None, 1)
    if len(parts) == 2 and parts[1] == _REPLACE:
        name = parts[0].strip()
    return name


def master_event_observations(
    master_path: Path,
) -> tuple[dict[str, set[str]], bool]:
    """Per-owned-tag tokens observed in the SpeechExtensions master.

    Returns ``(tokens_by_tag, present)``. A missing, unreadable or undecodable
    file yields ``({}, False)``. The read is ``utf-8-sig`` and CRLF is
    normalised. An ``@<name>`` line opens a block only when the stripped name
    (after removing ``<!--...`` comments and a trailing ``REPLACE``) is in
    :data:`OWNED_TAGS`; any other ``@`` line closes the current block. A blank
    line closes the block; comment, ``UPDATEDB``, ``REPLACE`` and
    ``img_url=`` lines are skipped. Token extraction strips ``<STYLE:...>``
    tags and keeps tokens except delivery tokens, ``none``/``none2`` and
    tokens equal (case-insensitively) to any tag name found in the master
    file. Token names are kept as observed (resolution is case-insensitive
    later). Every block for a tag is unioned because the master repeats tags.
    """
    try:
        text = master_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return {}, False

    text = text.replace("\r\n", "\n")
    lines = text.split("\n")

    # First pass: every tag name in the master, so helper-token references
    # such as <CustomWarning1> can be excluded from observations.
    master_tags: set[str] = set()
    for raw_line in lines:
        stripped = raw_line.strip()
        if stripped.startswith("@"):
            name = _master_tag_name(stripped)
            if name:
                master_tags.add(name.lower())

    tokens_by_tag: dict[str, set[str]] = {}
    current: str | None = None

    for raw_line in lines:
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
            tag = _master_tag_name(stripped)
            current = tag if tag in OWNED_TAGS else None
            continue
        if current is None:
            continue
        without_style = _STYLE_RE.sub(" ", stripped)
        tokens = [
            token
            for token in _TOKEN_RE.findall(without_style)
            if token.upper() not in DELIVERY_TOKENS
            and token.lower() not in {"none", "none2"}
            and token.lower() not in master_tags
        ]
        if tokens:
            tokens_by_tag.setdefault(current, set()).update(tokens)

    return tokens_by_tag, True


def allowed_event_tokens(
    tag: str,
    master_tokens: Mapping[str, set[str]] | None = None,
) -> set[str]:
    """The lowercased allowed token set for ``tag``.

    The union of the tag's wiki tokens, the master snapshot tokens, the wiki
    global tokens, and any live master observations for the tag.
    """
    tokens: set[str] = set()
    for name in WIKI_EVENT_TOKENS.get(tag, ()):
        tokens.add(name.lower())
    for name in SNAPSHOT_TOKENS.get(tag, ()):
        tokens.add(name.lower())
    for name in WIKI_GLOBAL_TOKENS:
        tokens.add(name.lower())
    if master_tokens is not None:
        for name in master_tokens.get(tag, set()):
            tokens.add(name.lower())
    return tokens


@dataclass
class EventsBlock:
    """One ``@<tag>`` block parsed from an events family or live file.

    ``tag`` is the tag name without the leading ``@``; ``tag_line`` is its
    1-based line number; ``known`` is whether the tag is one of the 333 owned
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
    """Parse copilot-events file text into blocks and structural findings.

    CRLF is normalised to LF, lines are numbered 1-based, and a trailing
    empty split element is dropped. A run of consecutive ``<!--`` comment
    lines is tracked as ``comment_run`` and reset by a blank line or any
    non-comment line; an ``@`` line consumes the run to decide its
    attribution state and opens a new block. Any other line is a content line
    of the open block, or an ``outside_block`` finding when no block is open.
    A comment line closes the current block and starts a new comment run. A
    tag line's name may contain spaces.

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
    """Remove one leading {N} probability prefix so later scans see the text."""
    return _PROBABILITY_RE.sub("", line, count=1)


def _strip_markup(line: str) -> str:
    """Line text with a leading {N}, filter chain and voice tags removed."""
    text = _strip_probability_prefix(line)
    text = _LEADING_FILTER_RE.sub("", text)
    text = _VOICE_RE.sub(" ", text)
    return text


def _strip_for_words(line: str) -> str:
    """Line text with {N}, filter chain, voice tags and <tokens> removed."""
    return re.sub(r"<[^>]*>", " ", _strip_markup(line))


def _tokens_in(line: str) -> list[str]:
    """Token names in a line after {N}, filters and voices are stripped."""
    return _TOKEN_RE.findall(_strip_markup(line))


def leading_filter_names(line: str) -> list[str]:
    """The canonical filter names in the leading parenthesised filter chain.

    Names appear in chain order without dedupe. Known filters are
    canonicalised case-insensitively; unknown names are kept as written so
    the validator can report them.
    """
    match = _LEADING_FILTER_RE.match(line)
    if match is None:
        return []
    names: list[str] = []
    for name in _MARKER_RE.findall(match.group(1)):
        canonical = filter_canonical(name)
        names.append(canonical if canonical is not None else name)
    return names


def _planned_filter_names(rules: Rules) -> set[str]:
    """The canonical filter names declared in the profile's filter plan."""
    names: set[str] = set()
    if not isinstance(rules.filters, list):
        return names
    for quota in rules.filters:
        name = getattr(quota, "name", None)
        if not isinstance(name, str) or not name.strip():
            continue
        canonical = filter_canonical(name)
        names.add(canonical if canonical is not None else name.strip())
    return names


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
    """Any leading {N} prefix is forbidden; the prefix malformed or not.

    The leading filter chain is stripped first so ``(profanity){50}Hi`` (a
    probability prefix after the filters) is caught like an unfiltered one.
    """
    rest = _LEADING_FILTER_RE.sub("", line, count=1)
    if not rest.lstrip().startswith("{"):
        return []
    return [
        Finding(
            "error",
            "probability_forbidden",
            _at(
                tag,
                line_number,
                "probability prefix is not allowed in copilot-events content",
            ),
        )
    ]


def _check_block_lines(
    block: EventsBlock,
    master_tokens: Mapping[str, set[str]] | None,
    master_present: bool,
    planned_filters: set[str],
    findings: list[Finding],
) -> None:
    """Per-line content checks for one owned block (in both modes)."""
    tag = block.tag
    shape = EVENT_SHAPES.get(tag)
    allowed_tokens = allowed_event_tokens(tag, master_tokens)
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
                        "UPDATEDB is not allowed in the copilot-events file",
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
                        "copilot events",
                    ),
                )
            )
            continue

        findings.extend(_check_probability(tag, line_number, line))

        if shape == "plain" and _VOICE_RE.search(line):
            findings.append(
                Finding(
                    "error",
                    "voice_shape",
                    _at(
                        tag,
                        line_number,
                        "plain tag line must not carry a voice tag",
                    ),
                )
            )

        seen_delivery: set[str] = set()
        if _STYLE_RE.search(line):
            seen_delivery.add("<STYLE:...>")
            findings.append(
                Finding(
                    "error",
                    "delivery_token_forbidden",
                    _at(
                        tag,
                        line_number,
                        "<STYLE:...> tags are not allowed in copilot-events "
                        "content",
                    ),
                )
            )

        seen_tokens: set[str] = set()
        for token in _tokens_in(line):
            lowered = token.lower()
            if token.upper() in DELIVERY_TOKENS:
                if lowered in seen_delivery:
                    continue
                seen_delivery.add(lowered)
                findings.append(
                    Finding(
                        "error",
                        "delivery_token_forbidden",
                        _at(
                            tag,
                            line_number,
                            f"delivery token <{token}> is not allowed in "
                            "copilot-events content",
                        ),
                    )
                )
                continue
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

        names = leading_filter_names(line)
        for name in dict.fromkeys(names):
            if name not in KNOWN_FILTERS:
                findings.append(
                    Finding(
                        "error",
                        "filter_unknown",
                        _at(tag, line_number, f"unknown filter ({name})"),
                    )
                )
            elif name not in planned_filters:
                findings.append(
                    Finding(
                        "error",
                        "filter_unplanned",
                        _at(
                            tag,
                            line_number,
                            f"filter ({name}) is not in the profile filter "
                            "plan",
                        ),
                    )
                )

        leading_match = _LEADING_FILTER_RE.match(line)
        rest = line[leading_match.end():] if leading_match else line
        if any(
            filter_canonical(name) is not None
            for name in _MARKER_RE.findall(rest)
        ):
            findings.append(
                Finding(
                    "error",
                    "filter_position",
                    _at(
                        tag,
                        line_number,
                        "filter marker must be in the leading filter chain",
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


def _check_filter_counts(
    checked_blocks: list[EventsBlock],
    rules: Rules,
    findings: list[Finding],
) -> None:
    """Actual lines carrying each planned filter against its planned lines.

    Runs in family and live mode over the checked blocks. Phrase lines only
    (REPLACE excluded); a line carrying several planned filters counts once
    for each. The phrase total is the sum of every owned tag's effective
    target (missing targets count as zero).
    """
    phrase_total = sum(
        effective_target(rules, tag) or 0 for tag in OWNED_TAGS
    )
    planned, problems = resolve_filter_balance(rules, phrase_total)
    if problems or not planned:
        return
    actual: dict[str, int] = {name: 0 for name in planned}
    for block in checked_blocks:
        for _line_number, line in block.phrase_lines:
            for name in set(leading_filter_names(line)):
                if name in actual:
                    actual[name] += 1
    for name, planned_lines in planned.items():
        count = actual[name]
        if count != planned_lines:
            findings.append(
                Finding(
                    "error",
                    "filter_count",
                    f"filter ({name}): {count} line(s), planned "
                    f"{planned_lines}",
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
    master_present: bool,
    live: bool = False,
) -> list[Finding]:
    """Validate copilot-events content text and return the findings.

    Findings are ordered: ``master_missing`` warning (when the master file is
    absent), parser findings, ``rules`` problems, live ``tag_conflict``
    findings, per-block findings, ``count_tag``, ``filter_count``,
    ``duplicate``, ``banned_word``/``canon_meta`` and finally ``ascii``. A
    missing master degrades unknown token findings from errors to warnings.
    In live mode only owned blocks attributed to this skill are content
    checked; other owned blocks are ``tag_conflict`` and unowned blocks are
    ignored. Filter counts run in both modes over the checked blocks, except
    that in live mode with no attributed blocks checked (nothing deployed yet)
    they are skipped: the planned lines come from the full profile targets and
    would never match an empty live set.
    """
    parsed = parse_events_file(text, live=live)
    findings: list[Finding] = []
    if not master_present:
        findings.append(
            Finding(
                "warning",
                "master_missing",
                "master file not found; token validation is limited to the "
                "shipped baseline sets",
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

    planned_filters = _planned_filter_names(rules)
    for block in checked_blocks:
        findings.extend(_check_replace(block, rules))
        _check_block_lines(
            block,
            master_tokens,
            master_present,
            planned_filters,
            findings,
        )

    _check_counts(rules, parsed, checked_blocks, live, findings)
    if not (live and not checked_blocks):
        _check_filter_counts(checked_blocks, rules, findings)
    _check_duplicates(checked_blocks, findings)
    _check_terms(rules, checked_blocks, findings)
    findings.extend(_check_ascii(text, checked_blocks))
    return findings
