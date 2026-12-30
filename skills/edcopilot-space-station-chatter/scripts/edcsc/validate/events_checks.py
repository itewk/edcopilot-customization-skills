"""Station-events registry re-exports, master observation and file parser.

Thin adapter over :mod:`edcshared.events_checks`: the shared engine owns the
parser and validator, while this module binds the skill's tag registry,
rules helpers, attribution parser, finding class and wording. The registry
tables live in :mod:`edcsc.state.events_tags` and are re-exported here so the
validator, CLI and tests import them from one stable module.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Mapping

from edcsc.common.attribution import (
    ATTRIBUTION_SKILL,
    Attribution,
    parse_attribution,
)
from edcsc.state.events_rules import (
    EventsRules,
    effective_target,
    events_rules_problems,
)
from edcsc.state.events_tags import (
    EVENT_SHAPES,
    FORCE_TANNOY_TAGS,
    KNOWN_FILTERS,
    OWNED_TAGS,
    PROBABILITY_TAG,
    SNAPSHOT_TOKENS,
    SNAPSHOT_VOICES,
    WIKI_EVENT_TOKENS,
    WIKI_EVENT_VOICES,
    WIKI_GLOBAL_TOKENS,
)
from edcsc.validate.checks import CANON_META_TERMS, Finding
from edcshared import events_checks as _events_checks
from edcshared.events_checks import (
    EventFamilySpec,
    EventMessages,
    EventsBlock,
    EventsParseResult,
    MasterScanPolicy,
)

__all__ = [
    "EVENT_SHAPES",
    "FORCE_TANNOY_TAGS",
    "KNOWN_FILTERS",
    "OWNED_TAGS",
    "PROBABILITY_TAG",
    "SNAPSHOT_TOKENS",
    "SNAPSHOT_VOICES",
    "WIKI_EVENT_TOKENS",
    "WIKI_EVENT_VOICES",
    "WIKI_GLOBAL_TOKENS",
    "EventsBlock",
    "EventsParseResult",
    "allowed_event_tokens",
    "allowed_event_voices",
    "master_event_observations",
    "parse_events_file",
    "validate_events_content",
]

_SPEC = EventFamilySpec(
    finding_cls=Finding,
    parse_attribution=parse_attribution,
    attribution_skill=ATTRIBUTION_SKILL,
    canon_meta_terms=CANON_META_TERMS,
    messages=EventMessages(
        updatedb="UPDATEDB is not allowed in the station-events file",
        example_wrapper=(
            "[example]/[\\example] belongs to Space Chatter, not "
            "station events"
        ),
        master_missing=(
            "master file not found; token and voice validation is limited "
            "to the shipped baseline sets"
        ),
        probability_forbidden=(
            "probability prefix is not allowed in station-events content"
        ),
        probability_malformed=(
            "malformed probability prefix; expected {N} with N a positive "
            "integer"
        ),
        probability_tag_template="probability prefix is allowed only in @{tag}",
        probability_value_template=(
            "probability prefix {{{value}}} must be a positive integer"
        ),
        filter_banned=(
            "(allbusiness) is not allowed in generated station-events content"
        ),
        filter_position=(
            "filter marker before the first voice tag; put filters after the "
            "voice tag"
        ),
    ),
    master_policy=MasterScanPolicy(
        tag_name=lambda stripped: stripped[1:].strip(),
        collect_voices=True,
        strip_style_tags=False,
        exclude_master_tag_names=False,
        exclude_delivery_tokens=False,
        exclude_none_tokens=False,
        strip_voices_before_tokens=True,
    ),
    owned_tags=OWNED_TAGS,
    event_shapes=EVENT_SHAPES,
    token_re=re.compile(r"<([A-Za-z][A-Za-z0-9_]*)>"),
    filter_mode="chunks",
    probability_mode="tag_and_value",
    probability_tag=PROBABILITY_TAG,
    voices_enabled=True,
    filter_plan_enabled=False,
    forbid_style_tags=False,
    known_filters=KNOWN_FILTERS,
    force_tannoy_tags=FORCE_TANNOY_TAGS,
    wiki_event_tokens=WIKI_EVENT_TOKENS,
    snapshot_tokens=SNAPSHOT_TOKENS,
    wiki_global_tokens=WIKI_GLOBAL_TOKENS,
    wiki_event_voices=WIKI_EVENT_VOICES,
    snapshot_voices=SNAPSHOT_VOICES,
    delivery_tokens=frozenset(),
    owner_side_tags=frozenset(),
    owner_side_tokens=frozenset(),
    officer_tokens=frozenset(),
    owner_side_voices=frozenset(),
    officer_voices=frozenset(),
    service_tokens=frozenset(),
    extract_installed_services=None,
    filter_canonical=None,
    effective_target=effective_target,
    rules_problems=lambda rules, tags: events_rules_problems(rules, tags=tags),
    resolve_filter_balance=None,
)


def master_event_observations(
    master_path: Path,
) -> tuple[dict[str, set[str]], dict[str, set[str]], bool]:
    """Per-owned-tag tokens and voices observed in the SpeechExtensions master.

    Returns ``(tokens_by_tag, voices_by_tag, present)``. A missing, unreadable
    or undecodable file yields ``({}, {}, False)``.
    """
    observation = _events_checks.observe_master(master_path, spec=_SPEC)
    return (
        observation.tokens_by_tag,
        observation.voices_by_tag,
        observation.present,
    )


def allowed_event_tokens(
    tag: str,
    master_tokens: Mapping[str, set[str]] | None = None,
) -> set[str]:
    """The lowercased allowed token set for ``tag``.

    The union of the tag's wiki tokens, the 2026-12 master snapshot tokens,
    the wiki global tokens, and any live master observations for the tag.
    """
    return _events_checks.allowed_event_tokens(
        tag, master_tokens, spec=_SPEC
    )


def allowed_event_voices(
    tag: str,
    master_voices: Mapping[str, set[str]] | None = None,
) -> set[str]:
    """The lowercased allowed voice set for ``tag``.

    The union of the tag's wiki voices, the 2026-12 master snapshot voices,
    and any live master observations for the tag.
    """
    return _events_checks.allowed_event_voices(
        tag, master_voices, spec=_SPEC
    )


def parse_events_file(text: str, *, live: bool = False) -> EventsParseResult:
    """Parse station-events file text into blocks and structural findings.

    CRLF is normalised to LF, lines are numbered 1-based, and a trailing
    empty split element is dropped. In family mode findings are emitted for
    ``outside_block``, ``tag_unknown``, ``tag_duplicate``,
    ``attribution_missing`` and ``attribution_invalid``; in live mode no
    parser findings are emitted at all.
    """
    return _events_checks.parse_events_file(text, live=live, spec=_SPEC)


def validate_events_content(
    text: str,
    rules: EventsRules,
    *,
    master_tokens: Mapping[str, set[str]] | None = None,
    master_voices: Mapping[str, set[str]] | None = None,
    master_present: bool,
    live: bool = False,
) -> list[Finding]:
    """Validate station-events content text and return the findings.

    Findings are ordered: ``master_missing`` warning (when the master file is
    absent), parser findings, ``rules`` problems, per-block findings,
    ``count_tag``, ``duplicate``, ``banned_word``/``canon_meta`` and finally
    ``ascii``. A missing master degrades unknown token/voice findings from
    errors to warnings.
    """
    return _events_checks.validate_events_content(
        text,
        rules,
        master_tokens=master_tokens,
        master_voices=master_voices,
        master_present=master_present,
        live=live,
        spec=_SPEC,
    )
