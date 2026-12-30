"""Shared events master observation, allowed sets, parser and validator engine.

This package is stdlib-only Python: no third-party packages, no network, and
no imports of the skill packages. Each speech-extension skill hands its own
tag registry, rules helpers, attribution parser, finding class and wording to
this engine through an :class:`EventFamilySpec`. Every divergence between the
three events families (token pattern, filter mode, probability mode, voice
checks, delivery tokens, owner-side service tokens, wording) is a spec field.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# The built-in canon meta-terms banned when canon_as_reality is true. Matched
# case-insensitively on word boundaries by the validator; the same 14 terms in
# every speech-extension skill.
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

# A voice tag [<name>] and an identifier-like <token>. The skill supplies the
# token pattern through ``spec.token_re`` because the station family has no
# leading "$" form.
_VOICE_RE = re.compile(r"\[<([^>]+)>\]")

# A <STYLE:...> delivery tag, matched case-insensitively (copilot-events only).
_STYLE_RE = re.compile(r"<STYLE:[^>]*>", re.IGNORECASE)

# Filter marker and leading filter chain. The "leading_canonical" mode (E)
# uses the capture-group pattern; the "chunks" mode (F/S) uses the
# non-capturing leading pattern plus the chunk pattern that also matches
# after a voice tag.
_MARKER_RE = re.compile(r"\(([A-Za-z_]+)\)")
_LEADING_FILTER_RE = re.compile(r"^\s*((?:\([A-Za-z_]+\))+)")
_CHUNK_LEADING_FILTER_RE = re.compile(r"^\s*(?:\([A-Za-z_]+\))+")
_FILTER_CHUNK_RE = re.compile(r"(?:^|(?<=\]))\s*((?:\([A-Za-z_]+\))+)")

# A leading {N} probability prefix.
_PROBABILITY_RE = re.compile(r"^\s*\{([^{}]*)\}")
_PROBABILITY_VALUE_RE = re.compile(r"[1-9][0-9]*")

# [example] / [\example] are Space Chatter syntax, forbidden here.
_EXAMPLE_RE = re.compile(r"\[example\]|\[\\example\]", re.IGNORECASE)

# A whole-word case-insensitive term pattern (same convention as checks.py).
_WORD_BOUNDARY_TEMPLATE = r"(?<!\w){term}(?!\w)"


@dataclass(frozen=True)
class MasterScanPolicy:
    """How ``observe_master`` reads the shipped SpeechExtensions master."""

    tag_name: Callable[[str], str]
    collect_voices: bool
    strip_style_tags: bool
    exclude_master_tag_names: bool
    exclude_delivery_tokens: bool
    exclude_none_tokens: bool
    strip_voices_before_tokens: bool


@dataclass(frozen=True)
class MasterObservation:
    """Per-owned-tag observations from the shipped SpeechExtensions master."""

    tokens_by_tag: dict[str, set[str]]
    voices_by_tag: dict[str, set[str]]
    present: bool


@dataclass(frozen=True)
class EventMessages:
    """The family-specific wording of the shared validator findings."""

    updatedb: str
    example_wrapper: str
    master_missing: str
    probability_forbidden: str
    probability_malformed: str = ""
    probability_tag_template: str = ""
    probability_value_template: str = ""
    filter_banned: str = ""
    filter_position: str = ""
    style_tag_forbidden: str = ""
    delivery_token_forbidden: str = ""


@dataclass(frozen=True)
class EventFamilySpec:
    """Everything a skill customises in the shared events validator engine."""

    # Identity and messages.
    finding_cls: type
    parse_attribution: Callable[[list[str]], tuple[str, Any]]
    attribution_skill: str
    canon_meta_terms: tuple[str, ...]
    messages: EventMessages
    master_policy: MasterScanPolicy

    # Parser data.
    owned_tags: Collection[str]
    event_shapes: Mapping[str, str]

    # Regexes and modes.
    token_re: re.Pattern[str]
    filter_mode: str
    probability_mode: str
    probability_tag: str | None
    voices_enabled: bool
    filter_plan_enabled: bool
    forbid_style_tags: bool

    # Registries.
    known_filters: frozenset[str]
    force_tannoy_tags: Collection[str]
    wiki_event_tokens: Mapping[str, Collection[str]]
    snapshot_tokens: Mapping[str, Collection[str]]
    wiki_global_tokens: Collection[str]
    wiki_event_voices: Mapping[str, Collection[str]]
    snapshot_voices: Mapping[str, Collection[str]]
    delivery_tokens: frozenset[str]

    # Owner-side/service sets (fleet-carrier only; empty elsewhere).
    owner_side_tags: Collection[str]
    owner_side_tokens: Collection[str]
    officer_tokens: Collection[str]
    owner_side_voices: Collection[str]
    officer_voices: Collection[str]
    service_tokens: Collection[str]
    extract_installed_services: Callable[[Any], set[str] | None] | None

    # Filter canonicalization.
    filter_canonical: Callable[[str], str | None] | None

    # Rules callbacks.
    effective_target: Callable[[Any, str], int | None]
    rules_problems: Callable[[Any, Collection[str]], list[tuple[str, str]]]
    resolve_filter_balance: (
        Callable[[Any, int], tuple[dict[str, int], list[tuple[str, str]]]] | None
    )


@dataclass
class EventsBlock:
    """One ``@<tag>`` block parsed from an events family or live file.

    ``tag`` is the tag name without the leading ``@``; ``tag_line`` is its
    1-based line number; ``known`` is whether the tag is one of the owned tags.
    ``attribution_state`` is ``"none" | "invalid" | "valid"`` and
    ``attribution`` carries the parsed pair when valid. ``content_lines`` are
    ``(line_number, stripped_line)`` pairs in file order.
    """

    tag: str
    tag_line: int
    known: bool
    attribution_state: str
    attribution: Any | None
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
    findings: list[Any]


# ---------------------------------------------------------------------------
# Master observation and allowed sets
# ---------------------------------------------------------------------------


def observe_master(
    master_path: Path, *, spec: EventFamilySpec
) -> MasterObservation:
    """Per-owned-tag tokens and voices observed in the SpeechExtensions master.

    A missing, unreadable or undecodable file yields an absent observation.
    The read is ``utf-8-sig`` and CRLF is normalised. An ``@<name>`` line
    opens a block only when the stripped name (following the spec's policy) is
    in :attr:`EventFamilySpec.owned_tags`; any other ``@`` line closes the
    current block. A blank line closes the block; comment, ``UPDATEDB``,
    ``REPLACE`` and ``img_url=`` lines are skipped. Every block for a tag is
    unioned because the master repeats tags.
    """
    try:
        text = master_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return MasterObservation(tokens_by_tag={}, voices_by_tag={}, present=False)

    text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    policy = spec.master_policy

    # Optional first pass: every tag name in the master, so helper-token
    # references such as <CustomWarning1> can be excluded from observations.
    master_tags: set[str] = set()
    if policy.exclude_master_tag_names:
        for raw_line in lines:
            stripped = raw_line.strip()
            if stripped.startswith("@"):
                name = policy.tag_name(stripped)
                if name:
                    master_tags.add(name.lower())

    tokens_by_tag: dict[str, set[str]] = {}
    voices_by_tag: dict[str, set[str]] = {}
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
            tag = policy.tag_name(stripped)
            current = tag if tag in spec.owned_tags else None
            continue
        if current is None:
            continue
        if policy.collect_voices:
            voices = [match.lower() for match in _VOICE_RE.findall(stripped)]
            if voices:
                voices_by_tag.setdefault(current, set()).update(voices)
        worked = stripped
        if policy.strip_style_tags:
            worked = _STYLE_RE.sub(" ", worked)
        if policy.strip_voices_before_tokens:
            worked = _VOICE_RE.sub(" ", worked)
        tokens = spec.token_re.findall(worked)
        if policy.exclude_delivery_tokens:
            tokens = [
                token
                for token in tokens
                if token.upper() not in spec.delivery_tokens
            ]
        if policy.exclude_none_tokens:
            tokens = [
                token for token in tokens if token.lower() not in {"none", "none2"}
            ]
        if policy.exclude_master_tag_names:
            tokens = [
                token for token in tokens if token.lower() not in master_tags
            ]
        if tokens:
            tokens_by_tag.setdefault(current, set()).update(tokens)

    return MasterObservation(
        tokens_by_tag=tokens_by_tag,
        voices_by_tag=voices_by_tag,
        present=True,
    )


def _confirmed_service_tokens(
    installed_services: Collection[str] | None,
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
    *,
    spec: EventFamilySpec,
    installed_services: Collection[str] | None = None,
) -> set[str]:
    """The lowercased allowed token set for ``tag``.

    The union of the tag's wiki tokens, the master snapshot tokens, the wiki
    global tokens, any live master observations for the tag, and — only when
    the tag is owner-side — the owner-side base and officer tokens. On
    owner-side tags, when ``installed_services`` is given and non-empty,
    service tokens outside that confirmed set are removed after the union.
    """
    tokens: set[str] = set()
    for name in spec.wiki_event_tokens.get(tag, ()):
        tokens.add(name.lower())
    for name in spec.snapshot_tokens.get(tag, ()):
        tokens.add(name.lower())
    for name in spec.wiki_global_tokens:
        tokens.add(name.lower())
    if tag in spec.owner_side_tags:
        for name in spec.owner_side_tokens:
            tokens.add(name.lower())
        for name in spec.officer_tokens:
            tokens.add(name.lower())
    if master_tokens is not None:
        for name in master_tokens.get(tag, set()):
            tokens.add(name.lower())
    confirmed = _confirmed_service_tokens(installed_services)
    if confirmed is not None and tag in spec.owner_side_tags:
        tokens.difference_update(spec.service_tokens - confirmed)
    return tokens


def allowed_event_voices(
    tag: str,
    master_voices: Mapping[str, set[str]] | None = None,
    *,
    spec: EventFamilySpec,
    installed_services: Collection[str] | None = None,
) -> set[str]:
    """The lowercased allowed voice set for ``tag``.

    The union of the tag's wiki voices, the master snapshot voices, any live
    master observations for the tag, and — only when the tag is owner-side —
    the owner-side base and officer voices. On owner-side tags, when
    ``installed_services`` is given and non-empty, service voices outside that
    confirmed set are removed after the union.
    """
    voices: set[str] = set()
    for name in spec.wiki_event_voices.get(tag, ()):
        voices.add(name.lower())
    for name in spec.snapshot_voices.get(tag, ()):
        voices.add(name.lower())
    if tag in spec.owner_side_tags:
        for name in spec.owner_side_voices:
            voices.add(name.lower())
        for name in spec.officer_voices:
            voices.add(name.lower())
    if master_voices is not None:
        for name in master_voices.get(tag, set()):
            voices.add(name.lower())
    confirmed = _confirmed_service_tokens(installed_services)
    if confirmed is not None and tag in spec.owner_side_tags:
        voices.difference_update(spec.service_tokens - confirmed)
    return voices


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def parse_events_file(
    text: str, *, live: bool = False, spec: EventFamilySpec
) -> EventsParseResult:
    """Parse events family or live file text into blocks and findings.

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
    findings: list[Any] = []
    comment_run: list[str] = []
    current: EventsBlock | None = None
    seen_owned: dict[str, int] = {}

    def add_error(code: str, message: str) -> None:
        findings.append(spec.finding_cls("error", code, message))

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
            known = tag in spec.owned_tags
            state, attribution = spec.parse_attribution(comment_run)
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

    Without this, a prefix at the start of a line blocks the filter patterns
    from recognising filter chunks that follow it.
    """
    return _PROBABILITY_RE.sub("", line, count=1)


def _strip_markup(line: str, *, spec: EventFamilySpec) -> str:
    """Line text with a leading {N}, filters and voice tags removed."""
    text = _strip_probability_prefix(line)
    if spec.filter_mode == "leading_canonical":
        text = _LEADING_FILTER_RE.sub("", text)
    else:
        text = _FILTER_CHUNK_RE.sub("", text)
    text = _VOICE_RE.sub(" ", text)
    return text


def _strip_for_words(line: str, *, spec: EventFamilySpec) -> str:
    """Line text with {N}, filters, voice tags and <tokens> removed."""
    return re.sub(r"<[^>]*>", " ", _strip_markup(line, spec=spec))


def _tokens_in(line: str, *, spec: EventFamilySpec) -> list[str]:
    """Token names in a line after {N}, filters and voices are stripped."""
    return spec.token_re.findall(_strip_markup(line, spec=spec))


def leading_filter_names(
    line: str, *, filter_canonical: Callable[[str], str | None]
) -> list[str]:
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


def _filter_names(line: str, *, spec: EventFamilySpec) -> list[str]:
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
    rest = _CHUNK_LEADING_FILTER_RE.sub("", rest)
    match = _VOICE_RE.match(rest)
    if match is None:
        return False
    name = match.group(1)
    if any(char.isspace() for char in name):
        return False
    return name.lower() in allowed_voices


def _planned_filter_names(rules: Any, *, spec: EventFamilySpec) -> set[str]:
    """The canonical filter names declared in the profile's filter plan."""
    names: set[str] = set()
    if not isinstance(rules.filters, list):
        return names
    for quota in rules.filters:
        name = getattr(quota, "name", None)
        if not isinstance(name, str) or not name.strip():
            continue
        canonical = spec.filter_canonical(name)
        names.add(canonical if canonical is not None else name.strip())
    return names


def _check_replace(
    block: EventsBlock, rules: Any, *, spec: EventFamilySpec
) -> list[Any]:
    """REPLACE must appear exactly once, first, only when replace_shipped."""
    findings: list[Any] = []
    replaces = block.replace_lines
    if not rules.replace_shipped:
        for line_number, _line in replaces:
            findings.append(
                spec.finding_cls(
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
            spec.finding_cls(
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
                spec.finding_cls(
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
    tag: str, line_number: int, line: str, *, spec: EventFamilySpec
) -> list[Any]:
    """The family's leading {N} probability prefix rule."""
    mode = spec.probability_mode
    if mode == "forbid_after_filters":
        rest = _LEADING_FILTER_RE.sub("", line, count=1)
        if not rest.lstrip().startswith("{"):
            return []
        return [
            spec.finding_cls(
                "error",
                "probability_forbidden",
                _at(tag, line_number, spec.messages.probability_forbidden),
            )
        ]
    if mode == "forbid_raw":
        if not line.lstrip().startswith("{"):
            return []
        return [
            spec.finding_cls(
                "error",
                "probability_forbidden",
                _at(tag, line_number, spec.messages.probability_forbidden),
            )
        ]
    # tag_and_value: a leading {N} prefix is only allowed in probability_tag
    # and its body must be a positive integer without leading zeroes.
    if not line.lstrip().startswith("{"):
        return []
    match = _PROBABILITY_RE.match(line)
    if match is None:
        return [
            spec.finding_cls(
                "error",
                "probability_forbidden",
                _at(tag, line_number, spec.messages.probability_malformed),
            )
        ]
    value = match.group(1)
    if tag != spec.probability_tag:
        return [
            spec.finding_cls(
                "error",
                "probability_forbidden",
                _at(
                    tag,
                    line_number,
                    spec.messages.probability_tag_template.format(
                        tag=spec.probability_tag
                    ),
                ),
            )
        ]
    if _PROBABILITY_VALUE_RE.fullmatch(value) is None:
        return [
            spec.finding_cls(
                "error",
                "probability_forbidden",
                _at(
                    tag,
                    line_number,
                    spec.messages.probability_value_template.format(value=value),
                ),
            )
        ]
    return []


def _check_block_lines(
    block: EventsBlock,
    *,
    spec: EventFamilySpec,
    master_tokens: Mapping[str, set[str]] | None,
    master_voices: Mapping[str, set[str]] | None,
    master_present: bool,
    findings: list[Any],
    rules: Any = None,
    planned_filters: set[str] | None = None,
    installed_services: Collection[str] | None = None,
) -> None:
    """Per-line content checks for one owned block (in both modes)."""
    tag = block.tag
    shape = spec.event_shapes.get(tag)
    allowed_tokens = allowed_event_tokens(
        tag, master_tokens, spec=spec, installed_services=installed_services
    )
    if spec.voices_enabled:
        allowed_voices = allowed_event_voices(
            tag, master_voices, spec=spec, installed_services=installed_services
        )
    else:
        allowed_voices = set()
    forbidden_level = "error" if master_present else "warning"

    for line_number, line in block.content_lines:
        stripped = line.strip()
        if stripped == _REPLACE:
            continue
        if stripped == _UPDATEDB:
            findings.append(
                spec.finding_cls(
                    "error",
                    "updatedb_forbidden",
                    _at(tag, line_number, spec.messages.updatedb),
                )
            )
            continue
        if _EXAMPLE_RE.search(line):
            findings.append(
                spec.finding_cls(
                    "error",
                    "example_wrapper",
                    _at(tag, line_number, spec.messages.example_wrapper),
                )
            )
            continue

        findings.extend(_check_probability(tag, line_number, line, spec=spec))

        if shape == "plain":
            if _VOICE_RE.search(line):
                findings.append(
                    spec.finding_cls(
                        "error",
                        "voice_shape",
                        _at(
                            tag,
                            line_number,
                            "plain tag line must not carry a voice tag",
                        ),
                    )
                )
        elif shape == "voice-led":
            if not _voice_led_ok(line, allowed_voices):
                findings.append(
                    spec.finding_cls(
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

        if spec.voices_enabled:
            for voice in _VOICE_RE.findall(line):
                if any(char.isspace() for char in voice):
                    findings.append(
                        spec.finding_cls(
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
                    spec.finding_cls(
                        forbidden_level,
                        "voice_unknown",
                        _at(
                            tag,
                            line_number,
                            f"unknown voice {voice} for @{tag}",
                        ),
                    )
                )

        seen_delivery: set[str] = set()
        if spec.forbid_style_tags and _STYLE_RE.search(line):
            seen_delivery.add("<STYLE:...>")
            findings.append(
                spec.finding_cls(
                    "error",
                    "delivery_token_forbidden",
                    _at(tag, line_number, spec.messages.style_tag_forbidden),
                )
            )

        seen_tokens: set[str] = set()
        for token in _tokens_in(line, spec=spec):
            lowered = token.lower()
            if token.upper() in spec.delivery_tokens:
                if lowered in seen_delivery:
                    continue
                seen_delivery.add(lowered)
                findings.append(
                    spec.finding_cls(
                        "error",
                        "delivery_token_forbidden",
                        _at(
                            tag,
                            line_number,
                            spec.messages.delivery_token_forbidden.format(
                                token=token
                            ),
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
                spec.finding_cls(
                    forbidden_level,
                    "token_unknown",
                    _at(
                        tag,
                        line_number,
                        f"unknown token <{token}> for @{tag}",
                    ),
                )
            )

        if spec.filter_mode == "leading_canonical":
            names = leading_filter_names(
                line, filter_canonical=spec.filter_canonical
            )
            planned = planned_filters or set()
            for name in dict.fromkeys(names):
                if name not in spec.known_filters:
                    findings.append(
                        spec.finding_cls(
                            "error",
                            "filter_unknown",
                            _at(tag, line_number, f"unknown filter ({name})"),
                        )
                    )
                elif name not in planned:
                    findings.append(
                        spec.finding_cls(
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
                spec.filter_canonical(name) is not None
                for name in _MARKER_RE.findall(rest)
            ):
                findings.append(
                    spec.finding_cls(
                        "error",
                        "filter_position",
                        _at(tag, line_number, spec.messages.filter_position),
                    )
                )
        else:
            filter_text = _strip_probability_prefix(line)
            names = _filter_names(line, spec=spec)
            for name in dict.fromkeys(names):
                if name not in spec.known_filters:
                    findings.append(
                        spec.finding_cls(
                            "error",
                            "filter_unknown",
                            _at(tag, line_number, f"unknown filter ({name})"),
                        )
                    )
            if "allbusiness" in names:
                findings.append(
                    spec.finding_cls(
                        "error",
                        "filter_banned",
                        _at(tag, line_number, spec.messages.filter_banned),
                    )
                )
            if _VOICE_RE.search(filter_text) and _CHUNK_LEADING_FILTER_RE.match(
                filter_text
            ):
                findings.append(
                    spec.finding_cls(
                        "error",
                        "filter_position",
                        _at(tag, line_number, spec.messages.filter_position),
                    )
                )
            if tag in spec.force_tannoy_tags and "forcetannoy" not in names:
                findings.append(
                    spec.finding_cls(
                        "error",
                        "filter_missing",
                        _at(
                            tag,
                            line_number,
                            f"line in @{tag} must carry (forcetannoy)",
                        ),
                    )
                )


def _check_counts(
    rules: Any,
    parsed: EventsParseResult,
    checked_blocks: list[EventsBlock],
    live: bool,
    findings: list[Any],
    *,
    spec: EventFamilySpec,
) -> None:
    """Per-tag phrase counts against each tag's effective target."""
    if live:
        for block in checked_blocks:
            target = spec.effective_target(rules, block.tag)
            if target is None:
                continue
            count = len(block.phrase_lines)
            if target == 0:
                findings.append(
                    spec.finding_cls(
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
                    spec.finding_cls(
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
    for tag in spec.owned_tags:
        target = spec.effective_target(rules, tag)
        if target is None:
            continue
        blocks = blocks_by_tag.get(tag, [])
        if not blocks:
            if target > 0:
                findings.append(
                    spec.finding_cls(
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
                    spec.finding_cls(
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
                    spec.finding_cls(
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
    rules: Any,
    findings: list[Any],
    *,
    spec: EventFamilySpec,
) -> None:
    """Actual lines carrying each planned filter against its planned lines.

    Runs in family and live mode over the checked blocks. Phrase lines only
    (REPLACE excluded); a line carrying several planned filters counts once
    for each. The phrase total is the sum of every owned tag's effective
    target (missing targets count as zero).
    """
    phrase_total = sum(
        spec.effective_target(rules, tag) or 0 for tag in spec.owned_tags
    )
    planned, problems = spec.resolve_filter_balance(rules, phrase_total)
    if problems or not planned:
        return
    actual: dict[str, int] = {name: 0 for name in planned}
    for block in checked_blocks:
        for _line_number, line in block.phrase_lines:
            for name in set(
                leading_filter_names(
                    line, filter_canonical=spec.filter_canonical
                )
            ):
                if name in actual:
                    actual[name] += 1
    for name, planned_lines in planned.items():
        count = actual[name]
        if count != planned_lines:
            findings.append(
                spec.finding_cls(
                    "error",
                    "filter_count",
                    f"filter ({name}): {count} line(s), planned "
                    f"{planned_lines}",
                )
            )


def _check_duplicates(
    checked_blocks: list[EventsBlock],
    findings: list[Any],
    *,
    spec: EventFamilySpec,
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
                    spec.finding_cls(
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
    rules: Any,
    checked_blocks: list[EventsBlock],
    findings: list[Any],
    *,
    spec: EventFamilySpec,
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
            (term, _word_pattern(term)) for term in spec.canon_meta_terms
        ]
    for block in checked_blocks:
        for line_number, line in block.phrase_lines:
            key = line.strip()
            if key in (_REPLACE, _UPDATEDB):
                continue
            text = _strip_for_words(line, spec=spec)
            for term, pattern in banned_patterns:
                if pattern.search(text):
                    findings.append(
                        spec.finding_cls(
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
                        spec.finding_cls(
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
    *,
    spec: EventFamilySpec,
) -> list[Any]:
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
    findings: list[Any] = []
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
                spec.finding_cls(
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
    parsed: EventsParseResult, *, spec: EventFamilySpec
) -> tuple[list[EventsBlock], list[Any]]:
    """Live mode: valid attributed owned blocks, plus tag_conflict findings.

    Unowned blocks are ignored. An owned block whose attribution is missing,
    invalid or names another skill is ``tag_conflict`` and its content checks
    are skipped. A second attributed block for the same owned tag is also
    ``tag_conflict`` and skipped.
    """
    selected: list[EventsBlock] = []
    findings: list[Any] = []
    seen: dict[str, EventsBlock] = {}
    for block in parsed.blocks:
        if not block.known:
            continue
        attribution = block.attribution
        if (
            block.attribution_state != "valid"
            or attribution is None
            or attribution.skill != spec.attribution_skill
        ):
            findings.append(
                spec.finding_cls(
                    "error",
                    "tag_conflict",
                    _at(
                        block.tag,
                        block.tag_line,
                        f"live block is not attributed to {spec.attribution_skill}; "
                        "resolve the conflict",
                    ),
                )
            )
            continue
        if block.tag in seen:
            findings.append(
                spec.finding_cls(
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
    rules: Any,
    *,
    master_tokens: Mapping[str, set[str]] | None = None,
    master_voices: Mapping[str, set[str]] | None = None,
    master_present: bool,
    live: bool = False,
    spec: EventFamilySpec,
) -> list[Any]:
    """Validate events content text and return the findings.

    Findings are ordered: ``master_missing`` warning (when the master file is
    absent), parser findings, ``rules`` problems, live ``tag_conflict``
    findings, per-block findings, ``count_tag``, ``filter_count`` when the
    family has a filter plan, ``duplicate``, ``banned_word``/``canon_meta``
    and finally ``ascii``. A missing master degrades unknown token/voice
    findings from errors to warnings. In live mode only owned blocks
    attributed to this skill are content checked; other owned blocks are
    ``tag_conflict`` and unowned blocks are ignored. Filter counts run in
    both modes over the checked blocks, except that in live mode with no
    attributed blocks checked (nothing deployed yet) they are skipped.
    """
    parsed = parse_events_file(text, live=live, spec=spec)
    findings: list[Any] = []
    if not master_present:
        findings.append(
            spec.finding_cls(
                "warning",
                "master_missing",
                spec.messages.master_missing,
            )
        )
    findings.extend(parsed.findings)
    rule_tags: Collection[str] = () if live else spec.owned_tags
    for error, _fix in spec.rules_problems(rules, rule_tags):
        findings.append(spec.finding_cls("error", "rules", error))

    if live:
        checked_blocks, conflicts = _select_live_blocks(parsed, spec=spec)
        findings.extend(conflicts)
    else:
        checked_blocks = [block for block in parsed.blocks if block.known]

    installed_services: set[str] | None = None
    if spec.extract_installed_services is not None:
        installed_services = spec.extract_installed_services(rules)

    planned_filters: set[str] = set()
    if spec.filter_plan_enabled:
        planned_filters = _planned_filter_names(rules, spec=spec)

    for block in checked_blocks:
        findings.extend(_check_replace(block, rules, spec=spec))
        _check_block_lines(
            block,
            spec=spec,
            master_tokens=master_tokens,
            master_voices=master_voices,
            master_present=master_present,
            findings=findings,
            rules=rules,
            planned_filters=planned_filters,
            installed_services=installed_services,
        )

    _check_counts(rules, parsed, checked_blocks, live, findings, spec=spec)
    if spec.filter_plan_enabled and not (live and not checked_blocks):
        _check_filter_counts(checked_blocks, rules, findings, spec=spec)
    _check_duplicates(checked_blocks, findings, spec=spec)
    _check_terms(rules, checked_blocks, findings, spec=spec)
    findings.extend(_check_ascii(text, checked_blocks, spec=spec))
    return findings
