"""Copilot-events master observation, allowed sets and file parser.

Thin adapter over :mod:`edcshared.events_checks`: the shared engine owns the
parser and validator, while this module binds the skill's tag registry,
rules helpers, attribution parser, finding class and wording. The master
observation reads EDCoPilot's shipped SpeechExtensions master file and
collects per-owned-tag token observations (this family has no voices);
missing or unreadable master files degrade to ``({}, False)``. The parser is
pure over the file text and reports structural findings only in family mode
(live mode is deliberately quiet about foreign blocks: edcg, edcph, edcsc,
edcfc and user content coexist in the live custom file).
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
from edcshared import events_checks as _events_checks
from edcshared.events_checks import (
    CANON_META_TERMS,
    EventFamilySpec,
    EventMessages,
    EventsBlock,
    EventsParseResult,
    MasterScanPolicy,
)

_COMMENT_PREFIX = "<!--"
_REPLACE = "REPLACE"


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


_SPEC = EventFamilySpec(
    finding_cls=Finding,
    parse_attribution=parse_attribution,
    attribution_skill=ATTRIBUTION_SKILL,
    canon_meta_terms=CANON_META_TERMS,
    messages=EventMessages(
        updatedb="UPDATEDB is not allowed in the copilot-events file",
        example_wrapper=(
            "[example]/[\\example] belongs to Space Chatter, not "
            "copilot events"
        ),
        master_missing=(
            "master file not found; token validation is limited to the "
            "shipped baseline sets"
        ),
        probability_forbidden=(
            "probability prefix is not allowed in copilot-events content"
        ),
        filter_position="filter marker must be in the leading filter chain",
        style_tag_forbidden=(
            "<STYLE:...> tags are not allowed in copilot-events content"
        ),
        delivery_token_forbidden=(
            "delivery token <{token}> is not allowed in copilot-events content"
        ),
    ),
    master_policy=MasterScanPolicy(
        tag_name=_master_tag_name,
        collect_voices=False,
        strip_style_tags=True,
        exclude_master_tag_names=True,
        exclude_delivery_tokens=True,
        exclude_none_tokens=True,
        strip_voices_before_tokens=False,
    ),
    owned_tags=OWNED_TAGS,
    event_shapes=EVENT_SHAPES,
    token_re=re.compile(r"<(\$?[A-Za-z][A-Za-z0-9_]*)>"),
    filter_mode="leading_canonical",
    probability_mode="forbid_after_filters",
    probability_tag=None,
    voices_enabled=False,
    filter_plan_enabled=True,
    forbid_style_tags=True,
    known_filters=KNOWN_FILTERS,
    force_tannoy_tags=(),
    wiki_event_tokens=WIKI_EVENT_TOKENS,
    snapshot_tokens=SNAPSHOT_TOKENS,
    wiki_global_tokens=WIKI_GLOBAL_TOKENS,
    wiki_event_voices={},
    snapshot_voices={},
    delivery_tokens=frozenset(DELIVERY_TOKENS),
    owner_side_tags=frozenset(),
    owner_side_tokens=frozenset(),
    officer_tokens=frozenset(),
    owner_side_voices=frozenset(),
    officer_voices=frozenset(),
    service_tokens=frozenset(),
    extract_installed_services=None,
    filter_canonical=filter_canonical,
    effective_target=effective_target,
    rules_problems=lambda rules, tags: rules_problems(rules, tags=tags),
    resolve_filter_balance=resolve_filter_balance,
)


def master_event_observations(
    master_path: Path,
) -> tuple[dict[str, set[str]], bool]:
    """Per-owned-tag tokens observed in the SpeechExtensions master.

    Returns ``(tokens_by_tag, present)``. A missing, unreadable or undecodable
    file yields ``({}, False)``.
    """
    observation = _events_checks.observe_master(master_path, spec=_SPEC)
    return observation.tokens_by_tag, observation.present


def allowed_event_tokens(
    tag: str,
    master_tokens: Mapping[str, set[str]] | None = None,
) -> set[str]:
    """The lowercased allowed token set for ``tag``.

    The union of the tag's wiki tokens, the master snapshot tokens, the wiki
    global tokens, and any live master observations for the tag.
    """
    return _events_checks.allowed_event_tokens(
        tag, master_tokens, spec=_SPEC
    )


def leading_filter_names(line: str) -> list[str]:
    """The canonical filter names in the leading parenthesised filter chain.

    Names appear in chain order without dedupe. Known filters are
    canonicalised case-insensitively; unknown names are kept as written so
    the validator can report them.
    """
    return _events_checks.leading_filter_names(
        line, filter_canonical=filter_canonical
    )


def parse_events_file(text: str, *, live: bool = False) -> EventsParseResult:
    """Parse copilot-events file text into blocks and structural findings.

    CRLF is normalised to LF, lines are numbered 1-based, and a trailing
    empty split element is dropped. In family mode findings are emitted for
    ``outside_block``, ``tag_unknown``, ``tag_duplicate``,
    ``attribution_missing`` and ``attribution_invalid``; in live mode no
    parser findings are emitted at all. A tag line's name may contain spaces.
    """
    return _events_checks.parse_events_file(text, live=live, spec=_SPEC)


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
    """
    return _events_checks.validate_events_content(
        text,
        rules,
        master_tokens=master_tokens,
        master_voices=None,
        master_present=master_present,
        live=live,
        spec=_SPEC,
    )
