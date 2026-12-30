"""Fleet-carrier-events master observation, allowed sets and file parser.

Thin adapter over :mod:`edcshared.events_checks`: the shared engine owns the
parser and validator, while this module binds the skill's tag registry,
owner-side service sets, rules helpers, attribution parser, finding class and
wording. The master observation reads EDCoPilot's shipped SpeechExtensions
master file and collects per-owned-tag token/voice observations; missing or
unreadable master files degrade to ``({}, {}, False)``. The parser is pure
over the file text and reports structural findings only in family mode (live
mode is deliberately quiet about foreign blocks: edcg, edcph, edcsc and user
content coexist in the live custom file).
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
    EVENT_SHAPES,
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
from edcshared import events_checks as _events_checks
from edcshared.events_checks import (
    CANON_META_TERMS,
    EventFamilySpec,
    EventMessages,
    EventsBlock,
    EventsParseResult,
    MasterScanPolicy,
)


@dataclass(frozen=True)
class Finding:
    """One validation finding: an error (exit 1) or a warning (exit 0)."""

    level: str  # "error" or "warning"
    code: str
    message: str


def _extract_installed_services(rules: Rules) -> set[str] | None:
    """The lowercased installed service set, or None when unrestricted.

    Only a non-empty list of non-blank strings confirms services; anything
    else leaves the allowed sets unrestricted.
    """
    installed_services = getattr(rules, "installed_services", None)
    if isinstance(installed_services, list) and installed_services:
        return {
            item.strip().lower()
            for item in installed_services
            if isinstance(item, str) and item.strip()
        }
    return None


_SPEC = EventFamilySpec(
    finding_cls=Finding,
    parse_attribution=parse_attribution,
    attribution_skill=ATTRIBUTION_SKILL,
    canon_meta_terms=CANON_META_TERMS,
    messages=EventMessages(
        updatedb="UPDATEDB is not allowed in the fleet-carrier-events file",
        example_wrapper=(
            "[example]/[\\example] belongs to Space Chatter, not "
            "fleet carrier events"
        ),
        master_missing=(
            "master file not found; token and voice validation is limited "
            "to the shipped baseline sets"
        ),
        probability_forbidden=(
            "probability prefix is not allowed in fleet-carrier-events content"
        ),
        filter_banned=(
            "(allbusiness) is not allowed in generated fleet-carrier content"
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
    token_re=re.compile(r"<(\$?[A-Za-z][A-Za-z0-9_]*)>"),
    filter_mode="chunks",
    probability_mode="forbid_raw",
    probability_tag=None,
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
    owner_side_tags=OWNER_SIDE_TAGS,
    owner_side_tokens=OWNER_SIDE_TOKENS,
    officer_tokens=OFFICER_TOKENS,
    owner_side_voices=OWNER_SIDE_VOICES,
    officer_voices=OFFICER_VOICES,
    service_tokens=SERVICE_TOKENS,
    extract_installed_services=_extract_installed_services,
    filter_canonical=None,
    effective_target=effective_target,
    rules_problems=lambda rules, tags: rules_problems(rules, tags=tags),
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
    installed_services: Iterable[str] | None = None,
) -> set[str]:
    """The lowercased allowed token set for ``tag``.

    The union of the tag's wiki tokens, the master snapshot tokens, the wiki
    global tokens, any live master observations for the tag, and — only when
    ``tag`` is owner-side — the owner-side base token and officer tokens. On
    owner-side tags, when ``installed_services`` is given and non-empty,
    service tokens outside that confirmed set are removed.
    """
    return _events_checks.allowed_event_tokens(
        tag,
        master_tokens,
        spec=_SPEC,
        installed_services=installed_services,
    )


def allowed_event_voices(
    tag: str,
    master_voices: Mapping[str, set[str]] | None = None,
    installed_services: Iterable[str] | None = None,
) -> set[str]:
    """The lowercased allowed voice set for ``tag``.

    The union of the tag's wiki voices, the master snapshot voices, any live
    master observations for the tag, and — only when ``tag`` is owner-side —
    the owner-side base voice and officer voices. On owner-side tags, when
    ``installed_services`` is given and non-empty, service voices outside that
    confirmed set are removed.
    """
    return _events_checks.allowed_event_voices(
        tag,
        master_voices,
        spec=_SPEC,
        installed_services=installed_services,
    )


def parse_events_file(text: str, *, live: bool = False) -> EventsParseResult:
    """Parse fleet-carrier-events file text into blocks and findings.

    CRLF is normalised to LF, lines are numbered 1-based, and a trailing
    empty split element is dropped. In family mode findings are emitted for
    ``outside_block``, ``tag_unknown``, ``tag_duplicate``,
    ``attribution_missing`` and ``attribution_invalid``; in live mode no
    parser findings are emitted at all.
    """
    return _events_checks.parse_events_file(text, live=live, spec=_SPEC)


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
