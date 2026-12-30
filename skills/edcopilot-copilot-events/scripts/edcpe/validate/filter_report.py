"""Isolated-dimension setting simulation and silence report for copilot-events.

Each Ship AI Personality filter dimension is simulated independently: a line
is eligible for a setting state when every leading filter of the line that
belongs to that dimension maps to the state (or the line carries none of the
dimension's filters). All other dimensions are treated as favourable. The
All Business dimension is the exception: its two states use the wiki
complement rule (``ON`` requires ``(allbusiness)``; ``OFF`` requires its
absence). ``(notranslate)`` belongs to no dimension.

The module also computes actual per-filter line usage, planned filter lines
from the profile rules, warning strings for silent or near-silent states and
the stdout lines of the ``filter-report`` command.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from edcpe.state.rules import (
    Rules,
    effective_target,
    resolve_filter_balance,
)
from edcpe.state.tags import KNOWN_FILTERS, OWNED_TAGS
from edcpe.validate.checks import EventsBlock, leading_filter_names

# The exact row order and labels of the setting simulation.
SETTING_LABELS: tuple[str, ...] = (
    "All Business ON",
    "All Business OFF",
    "Profanity ON",
    "Profanity OFF",
    "Dislikes Mining ON",
    "Dislikes Mining OFF",
    "Sweetheart Mode ON",
    "Sweetheart Mode OFF",
    "Innuendo ON",
    "Innuendo OFF",
    "Alcohol Free OFF",
    "Alcohol Free ON",
    "Vegan OFF",
    "Vegan ON",
    "Tough Love ON",
    "Tough Love OFF",
    "Crime attitude Neutral",
    "Crime attitude Dislikes",
    "Crime attitude Likes",
    "Commander gender Male",
    "Commander gender Female",
    "Commander gender Non-specific",
    "AI gender Male",
    "AI gender Female",
    "AI gender Non-specific",
    "Xeno stance Anti",
    "Xeno stance Peace",
    "Xeno stance Pro",
    "Home system In home system",
    "Home system Not in home system",
)


@dataclass(frozen=True)
class SettingResult:
    """Eligible phrase lines and silenced tags for one setting state."""

    label: str
    eligible: int
    total: int
    silenced_tags: tuple[str, ...]

    @property
    def percent(self) -> int:
        """Integer percentage of eligible lines (floor); 0 when total is 0."""
        return (self.eligible * 100 // self.total) if self.total else 0

    @property
    def percent_frac(self) -> float:
        """Eligible share as a fraction; 0.0 when total is 0."""
        return self.eligible / self.total if self.total else 0.0


# A row rule is ``(kind, dimension, allowed)``:
#   "any"      - every line is eligible (the permissive boolean state);
#   "requires" - the line must carry a filter in ``dimension``;
#   "excludes" - the line must carry no filter in ``dimension``;
#   "state"    - every line filter in ``dimension`` must be in ``allowed``;
#   "none"     - the line must carry no filter in ``dimension``.
_RowRule = tuple[str, frozenset[str], frozenset[str]]

_ANY: _RowRule = ("any", frozenset(), frozenset())

_CRIME = frozenset({"crime_neutral", "crime_dislike", "crime_like"})
_COMMANDER_GENDER = frozenset({"CMDRisMale", "CMDRisFemale"})
_AI_GENDER = frozenset({"AIisMale", "AIisFemale"})
_XENO = frozenset(
    {"XenoStance_Anti", "XenoStance_Peace", "XenoStance_Pro"}
)
_HOME = frozenset({"homesystem", "nothomesystem"})


def _requires(*names: str) -> _RowRule:
    return ("requires", frozenset(names), frozenset())


def _excludes(*names: str) -> _RowRule:
    return ("excludes", frozenset(names), frozenset())


def _state(
    dimension: frozenset[str], *allowed: str
) -> _RowRule:
    return ("state", dimension, frozenset(allowed))


def _none_of(dimension: frozenset[str]) -> _RowRule:
    return ("none", dimension, frozenset())


_ROW_RULES: dict[str, _RowRule] = {
    "All Business ON": _requires("allbusiness"),
    "All Business OFF": _excludes("allbusiness"),
    "Profanity ON": _ANY,
    "Profanity OFF": _excludes("profanity"),
    "Dislikes Mining ON": _ANY,
    "Dislikes Mining OFF": _excludes("dislikesmining"),
    "Sweetheart Mode ON": _ANY,
    "Sweetheart Mode OFF": _excludes("flirt"),
    "Innuendo ON": _ANY,
    "Innuendo OFF": _excludes("innuendo"),
    "Alcohol Free OFF": _ANY,
    "Alcohol Free ON": _excludes("alcohol"),
    "Vegan OFF": _ANY,
    "Vegan ON": _excludes("vegan"),
    "Tough Love ON": _ANY,
    "Tough Love OFF": _excludes("toughlove"),
    "Crime attitude Neutral": _state(_CRIME, "crime_neutral"),
    "Crime attitude Dislikes": _state(_CRIME, "crime_dislike"),
    "Crime attitude Likes": _state(_CRIME, "crime_like"),
    "Commander gender Male": _state(_COMMANDER_GENDER, "CMDRisMale"),
    "Commander gender Female": _state(_COMMANDER_GENDER, "CMDRisFemale"),
    "Commander gender Non-specific": _none_of(_COMMANDER_GENDER),
    "AI gender Male": _state(_AI_GENDER, "AIisMale"),
    "AI gender Female": _state(_AI_GENDER, "AIisFemale"),
    "AI gender Non-specific": _none_of(_AI_GENDER),
    "Xeno stance Anti": _state(_XENO, "XenoStance_Anti"),
    "Xeno stance Peace": _state(_XENO, "XenoStance_Peace"),
    "Xeno stance Pro": _state(_XENO, "XenoStance_Pro"),
    "Home system In home system": _state(_HOME, "homesystem"),
    "Home system Not in home system": _state(_HOME, "nothomesystem"),
}


def _line_eligible(names: frozenset[str], rule: _RowRule) -> bool:
    """Whether a line whose leading filters are ``names`` fits the rule."""
    kind, dimension, allowed = rule
    if kind == "any":
        return True
    line_filters = names & dimension
    if kind == "requires":
        return bool(line_filters)
    if kind == "excludes":
        return not line_filters
    if kind == "state":
        return line_filters <= allowed
    if kind == "none":
        return not line_filters
    raise ValueError(f"unknown setting rule kind {kind!r}")


def simulate_settings(
    blocks: Sequence[EventsBlock], rules: Rules
) -> list[SettingResult]:
    """Simulate every setting state across ``blocks``.

    Returns one :class:`SettingResult` per label in :data:`SETTING_LABELS`
    order. ``total`` is every phrase line across the blocks. A block with at
    least one phrase line and zero eligible lines is reported in
    ``silenced_tags`` (sorted tag names without ``@``). ``rules`` is part of
    the interface for the caller's symmetry but the simulation is driven by
    the lines' leading filters alone.
    """
    del rules
    per_block: list[tuple[str, list[frozenset[str]]]] = [
        (
            block.tag,
            [
                frozenset(leading_filter_names(line))
                for _line_number, line in block.phrase_lines
            ],
        )
        for block in blocks
    ]
    total = sum(len(names) for _tag, names in per_block)

    results: list[SettingResult] = []
    for label in SETTING_LABELS:
        rule = _ROW_RULES[label]
        eligible = 0
        silenced: set[str] = set()
        for tag, lines in per_block:
            block_eligible = 0
            for names in lines:
                if _line_eligible(names, rule):
                    block_eligible += 1
            eligible += block_eligible
            if lines and block_eligible == 0:
                silenced.add(tag)
        results.append(
            SettingResult(
                label=label,
                eligible=eligible,
                total=total,
                silenced_tags=tuple(sorted(silenced)),
            )
        )
    return results


def filter_usage(blocks: Sequence[EventsBlock]) -> dict[str, int]:
    """Phrase lines per known leading filter, counted once per line.

    Each phrase line is counted once for each distinct known filter it leads
    with; unknown names are ignored. Names are canonicalised by
    :func:`leading_filter_names`. The result is sorted by filter name.
    """
    counts: dict[str, int] = {}
    for block in blocks:
        for _line_number, line in block.phrase_lines:
            for name in dict.fromkeys(leading_filter_names(line)):
                if name in KNOWN_FILTERS:
                    counts[name] = counts.get(name, 0) + 1
    return {name: counts[name] for name in sorted(counts)}


def planned_filter_lines(rules: Rules) -> dict[str, int]:
    """Planned filter lines from the filter plan and owned-tag targets."""
    phrase_total = sum(
        effective_target(rules, tag) or 0 for tag in OWNED_TAGS
    )
    planned, _problems = resolve_filter_balance(rules, phrase_total)
    return planned


def _result_warns(result: SettingResult, total: int) -> bool:
    """The silence warning predicate: 0%, <5% or any silenced tag."""
    return total > 0 and (
        result.eligible == 0
        or result.eligible * 20 < total
        or bool(result.silenced_tags)
    )


def filter_report_warnings(
    results: Sequence[SettingResult], total: int
) -> list[str]:
    """Warning strings for every setting state that is silent or near-silent.

    Returns ``[]`` when ``total`` is 0. Otherwise one string per result with
    zero eligible lines, fewer than 5% eligible lines (``eligible * 20 <
    total``), or any silenced tags.
    """
    if total == 0:
        return []
    warnings: list[str] = []
    for result in results:
        if not _result_warns(result, total):
            continue
        message = (
            f"setting {result.label} leaves {result.eligible}/{total} "
            f"line(s) ({result.percent}%)"
        )
        if result.silenced_tags:
            tags = ", ".join("@" + tag for tag in result.silenced_tags)
            message += (
                f" and silences {len(result.silenced_tags)} tag(s): {tags}"
            )
        warnings.append(message)
    return warnings


def render_filter_report(
    slug: str,
    label: str,
    rules: Rules,
    blocks: Sequence[EventsBlock],
    *,
    only_tag: str | None = None,
) -> list[str]:
    """The stdout lines of the ``filter-report`` command.

    The caller filters ``blocks`` to ``only_tag`` before calling; this
    function only notes the tag in the header. Filter usage lists planned
    filters in plan order followed by any extra used filters sorted, and the
    per-setting rows and warnings follow the shared simulation.
    """
    lines: list[str] = []
    header = f"edcpe: filter report: profile {slug} - {label}"
    if only_tag is not None:
        header += f" (tag @{only_tag})"
    lines.append(header)

    total = sum(len(block.phrase_lines) for block in blocks)
    tag_count = len({block.tag for block in blocks})
    lines.append(f"edcpe: lines: {total} across {tag_count} tag(s)")

    planned = planned_filter_lines(rules)
    used = filter_usage(blocks)
    if not planned and not used:
        lines.append("edcpe: filter usage: none")
    else:
        for name, planned_lines in planned.items():
            actual = used.get(name, 0)
            lines.append(
                f"edcpe: filter ({name}): {actual} line(s), planned "
                f"{planned_lines}"
            )
        extras = sorted(name for name in used if name not in planned)
        for name in extras:
            lines.append(
                f"edcpe: filter ({name}): {used[name]} line(s), unplanned"
            )

    results = simulate_settings(blocks, rules)
    for result in results:
        marker = "WARNING" if _result_warns(result, total) else "ok"
        lines.append(
            f"edcpe: setting {result.label}: {result.eligible}/{result.total} "
            f"line(s) ({result.percent}%) - {marker}"
        )

    warnings = filter_report_warnings(results, total)
    if warnings:
        for warning in warnings:
            lines.append(f"edcpe: warning: {warning}")
    else:
        lines.append(
            "edcpe: no silence warnings: every setting state leaves at least "
            "5% of lines eligible and at least one line in every tag with "
            "content"
        )
    return lines
