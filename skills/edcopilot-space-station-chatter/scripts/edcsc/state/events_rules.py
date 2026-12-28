"""The station-events rules file and its shared creative-direction rules.

The on-disk events rules file stores only the three events quantities, in
this order: ``replace_shipped`` (bool), ``target_total`` (int | null) and
``target_overrides`` (ordered list of ``{"pattern", "count"}`` objects).

The creative-direction keys are shared with the Space Chatter family and live
in the Space Chatter rules file (``context/space-chatter/
edcopilot-space-chatter.rules.json``): ``themes`` (with the five-key shared
shape ``name``, ``description``, ``lore``, ``count``, ``percent``), ``tone``,
``banned_words``, ``lore_sources``, ``canon_as_reality`` and ``language``.
The merged effective document (:class:`EventsRules`) carries all nine keys in
:data:`EVENTS_SCHEMA_KEYS` order, which is what ``events rules show`` prints.

:func:`load_events_rules` turns a missing events file into defaults and a
corrupt events file into an :class:`EventsRulesError` whose message names the
path and the bad key; every other key in the events file is ignored (legacy
tolerance for files written by the pre-revision 2.0.0 draft). When
``space_rules_path`` is given the shared keys are read from that Space Chatter
rules file (a corrupt file raises :class:`RulesError`); without it the shared
keys stay at their defaults. :func:`save_events_rules` writes only the three
events keys atomically (temp file in the same directory + ``os.replace``),
UTF-8 without BOM, LF line endings.

:func:`resolve_events_theme_balance` resolves per-theme event phrase quotas
from the shared theme count/percent balance, and :func:`events_rules_problems`
performs the semantic validation of the merged rules document.
"""

from __future__ import annotations

import fnmatch
import json
import os
import tempfile
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Sequence

from edcsc.state.rules import load_rules

# The on-disk events rules file's key order (the three events quantities).
EVENTS_FILE_KEYS = (
    "replace_shipped",
    "target_total",
    "target_overrides",
)

# The merged effective document's key order (what ``events rules show``
# prints); the single source of truth for stable ordering.
EVENTS_SCHEMA_KEYS = (
    "replace_shipped",
    "target_total",
    "target_overrides",
    "themes",
    "tone",
    "banned_words",
    "lore_sources",
    "canon_as_reality",
    "language",
)

# The target override object's key order.
EVENTS_TARGET_OVERRIDE_KEYS = ("pattern", "count")

# The shared theme object's key order (mirrors the Space Chatter schema).
EVENTS_THEME_KEYS = ("name", "description", "lore", "count", "percent")

# The shared keys whose values are lists of strings persisted through
# ``events rules list-set``.
EVENTS_LIST_KEYS = ("tone", "banned_words", "lore_sources")

# The schema keys persisted through ``events rules set``.
EVENTS_SCALAR_KEYS = (
    "replace_shipped",
    "target_total",
    "canon_as_reality",
    "language",
)


class EventsRulesError(Exception):
    """Corrupt or unreadable events rules state, diagnosed with the path."""


@dataclass
class EventsTheme:
    """One shared theme: name, description, lore and a count-or-percent."""

    name: str
    description: str
    lore: str = ""
    count: int | None = None
    percent: int | float | None = None

    def to_dict(self) -> dict:
        """The theme's JSON object, keys in :data:`EVENTS_THEME_KEYS` order."""
        return {
            "name": self.name,
            "description": self.description,
            "lore": self.lore,
            "count": self.count,
            "percent": self.percent,
        }


@dataclass
class TargetOverride:
    """One per-tag target override: a glob pattern and its count."""

    pattern: str
    count: int

    def to_dict(self) -> dict:
        """The override's JSON object, keys in :data:`EVENTS_TARGET_OVERRIDE_KEYS`."""
        return {
            "pattern": self.pattern,
            "count": self.count,
        }


@dataclass
class EventsRules:
    """The merged effective events rules document, defaults on creation."""

    replace_shipped: bool = False
    target_total: int | None = None
    target_overrides: list[TargetOverride] = field(default_factory=list)
    themes: list[EventsTheme] = field(default_factory=list)
    tone: list[str] = field(default_factory=list)
    banned_words: list[str] = field(default_factory=list)
    lore_sources: list[str] = field(default_factory=list)
    canon_as_reality: bool = True
    language: str = "English"

    def to_dict(self) -> dict:
        """The merged document, keys in :data:`EVENTS_SCHEMA_KEYS` order."""
        return {
            "replace_shipped": self.replace_shipped,
            "target_total": self.target_total,
            "target_overrides": [
                override.to_dict() for override in self.target_overrides
            ],
            "themes": [theme.to_dict() for theme in self.themes],
            "tone": list(self.tone),
            "banned_words": list(self.banned_words),
            "lore_sources": list(self.lore_sources),
            "canon_as_reality": self.canon_as_reality,
            "language": self.language,
        }


def _is_int(value: object) -> bool:
    """True for a real integer value; booleans are not integers here."""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    """True for an int/float number; booleans are not numbers here."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _theme_label(theme: EventsTheme, index: int) -> str:
    """A stable label for a theme in diagnosis messages."""
    if isinstance(theme.name, str) and theme.name.strip():
        return theme.name
    return f"themes[{index}]"


def default_events_rules() -> EventsRules:
    """A fresh merged rules document carrying every documented default."""
    return EventsRules()


def _load_target_overrides(path: Path, value: object) -> list[TargetOverride]:
    """Validate the ``target_overrides`` list; problems raise."""
    if not isinstance(value, list):
        raise EventsRulesError(
            f"corrupt events rules file {path}: target_overrides must be a "
            f"list of objects, got {value!r}"
        )
    overrides: list[TargetOverride] = []
    for index, entry in enumerate(value):
        where = f"target_overrides[{index}]"
        if not isinstance(entry, dict):
            raise EventsRulesError(
                f"corrupt events rules file {path}: {where} must be an object "
                f"with pattern and count, got {entry!r}"
            )
        pattern = entry.get("pattern")
        if not isinstance(pattern, str) or not pattern.strip():
            raise EventsRulesError(
                f"corrupt events rules file {path}: {where} pattern must be a "
                f"non-empty string, got {pattern!r}"
            )
        count = entry.get("count")
        if not _is_int(count) or count < 0:
            raise EventsRulesError(
                f"corrupt events rules file {path}: {where} count must be a "
                f"non-negative integer, got {count!r}"
            )
        overrides.append(TargetOverride(pattern=pattern, count=count))
    return overrides


def load_events_rules(
    path: Path, *, space_rules_path: Path | None = None
) -> EventsRules:
    """The events rules at ``path``, merged with the shared Space Chatter keys.

    A missing events file yields defaults; anything unreadable or structurally
    wrong in the three events keys raises :class:`EventsRulesError` naming the
    path and the bad key. Every other key in the events file is ignored
    (legacy tolerance: files written by the pre-revision 2.0.0 draft carry
    shared keys there, and those are dropped on the next save). The read is
    ``utf-8-sig`` so a BOM'd file still loads.

    When ``space_rules_path`` is given, the Space Chatter rules file is loaded
    with :func:`edcsc.state.rules.load_rules` (a corrupt file raises
    :class:`RulesError`) and fills the shared keys: ``themes`` converted to
    :class:`EventsTheme` keeping ``count``/``percent``, ``tone``,
    ``banned_words``, ``lore_sources``, ``canon_as_reality`` and
    ``language``. Without it the shared keys stay at their defaults.
    """
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        rules = default_events_rules()
    except (OSError, UnicodeDecodeError) as exc:
        raise EventsRulesError(
            f"cannot read events rules file {path}: {exc}"
        ) from exc
    else:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise EventsRulesError(
                f"corrupt events rules file {path}: {exc}"
            ) from exc

        if not isinstance(data, dict):
            raise EventsRulesError(
                f"corrupt events rules file {path}: top level must be a JSON "
                f"object"
            )

        rules = default_events_rules()
        for key, value in data.items():
            if key == "replace_shipped":
                if not isinstance(value, bool):
                    raise EventsRulesError(
                        f"corrupt events rules file {path}: replace_shipped "
                        f"must be a boolean, got {value!r}"
                    )
                rules.replace_shipped = value
            elif key == "target_total":
                if value is not None and (not _is_int(value) or value < 0):
                    raise EventsRulesError(
                        f"corrupt events rules file {path}: target_total must "
                        f"be a non-negative integer or null, got {value!r}"
                    )
                rules.target_total = value
            elif key == "target_overrides":
                rules.target_overrides = _load_target_overrides(path, value)
            # Every other key is ignored: legacy shared keys left by the
            # pre-revision draft are tolerated and dropped on save.

    if space_rules_path is not None:
        shared = load_rules(space_rules_path)
        rules.themes = [
            EventsTheme(
                name=theme.name,
                description=theme.description,
                lore=theme.lore,
                count=theme.count,
                percent=theme.percent,
            )
            for theme in shared.themes
        ]
        rules.tone = list(shared.tone)
        rules.banned_words = list(shared.banned_words)
        rules.lore_sources = list(shared.lore_sources)
        rules.canon_as_reality = shared.canon_as_reality
        rules.language = shared.language
    return rules


def _events_file_dict(rules: EventsRules) -> dict:
    """The on-disk three-key events rules document."""
    return {
        "replace_shipped": rules.replace_shipped,
        "target_total": rules.target_total,
        "target_overrides": [
            override.to_dict() for override in rules.target_overrides
        ],
    }


def format_events_rules_file_json(rules: EventsRules) -> str:
    """The on-disk events rules document as formatted JSON: three keys, LF.

    The returned text ends with one newline, ready for :func:`save_events_rules`.
    """
    return json.dumps(_events_file_dict(rules), indent=2, ensure_ascii=False) + "\n"


def format_events_rules_json(rules: EventsRules) -> str:
    """The merged nine-key document as formatted JSON: indent 2, LF.

    The returned text ends with one newline, ready for ``events rules show``.
    """
    return json.dumps(rules.to_dict(), indent=2, ensure_ascii=False) + "\n"


def save_events_rules(path: Path, rules: EventsRules) -> None:
    """Write ``rules`` to ``path`` atomically, three events keys in order.

    Only :data:`EVENTS_FILE_KEYS` are written (the shared keys live in the
    Space Chatter rules file). The document goes to a temp file in the same
    directory first, then ``os.replace`` moves it into place. The encoding is
    UTF-8 without BOM and the line endings are LF on every platform.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temporary = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(format_events_rules_file_json(rules))
        os.replace(temporary, path)
    except BaseException:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Target resolution
# ---------------------------------------------------------------------------


def effective_target(rules: EventsRules, tag: str) -> int | None:
    """The effective target for ``tag``: first matching override, else total.

    Matching is case-insensitive ``fnmatchcase`` on both sides; the override
    list's order is its precedence. ``None`` means no target is configured.
    """
    for override in rules.target_overrides:
        if not isinstance(override.pattern, str):
            continue
        if fnmatch.fnmatchcase(tag.lower(), override.pattern.lower()):
            return override.count
    return rules.target_total


def matched_override(rules: EventsRules, tag: str) -> str | None:
    """The pattern of the first override matching ``tag``, or None."""
    for override in rules.target_overrides:
        if not isinstance(override.pattern, str):
            continue
        if fnmatch.fnmatchcase(tag.lower(), override.pattern.lower()):
            return override.pattern
    return None


def events_rules_problems(
    rules: EventsRules, tags: Sequence[str] = ()
) -> list[tuple[str, str]]:
    """Semantic validation of merged events rules as ``(error, fix)`` pairs.

    Checks the scalar values, target overrides, shared theme names and
    count/percent amounts, shared list fields and tag targets. When ``tags``
    is given, each tag without an effective target is reported too.
    """
    errors: list[tuple[str, str]] = []
    seen_errors: set[str] = set()

    def add(error: str, fix: str) -> None:
        if error in seen_errors:
            return
        seen_errors.add(error)
        errors.append((error, fix))

    if not isinstance(rules.replace_shipped, bool):
        add(
            f"replace_shipped must be a boolean, got {rules.replace_shipped!r}",
            "set true or false with: edcsc.py events rules set replace_shipped "
            "true",
        )

    if rules.target_total is not None and (
        not _is_int(rules.target_total) or rules.target_total < 0
    ):
        add(
            f"target_total must be a non-negative integer or null, got "
            f"{rules.target_total!r}",
            "set a non-negative integer with: edcsc.py events rules set "
            "target_total <count>",
        )

    if not isinstance(rules.target_overrides, list):
        add(
            "target_overrides must be a list of objects",
            "edit it with: edcsc.py events rules target-add <pattern> <count>",
        )
    else:
        for index, override in enumerate(rules.target_overrides):
            where = f"target_overrides[{index}]"
            pattern = getattr(override, "pattern", None)
            count = getattr(override, "count", None)
            if not isinstance(pattern, str) or not pattern.strip():
                add(
                    f"{where} pattern must be a non-empty string, got "
                    f"{pattern!r}",
                    "give every override a non-empty pattern with: edcsc.py "
                    "events rules target-add <pattern> <count>",
                )
            if not _is_int(count) or count < 0:
                add(
                    f"{where} count must be a non-negative integer, got "
                    f"{count!r}",
                    "use a non-negative integer with: edcsc.py events rules "
                    "target-add <pattern> <count>",
                )

    if not isinstance(rules.themes, list):
        add(
            "themes must be a list of objects",
            "edit them with: edcsc.py events rules theme-add <name> "
            "--description <text> --count <n> (or --percent <p>)",
        )
    else:
        seen_names: dict[str, int] = {}
        for index, theme in enumerate(rules.themes):
            where = f"themes[{index}]"
            label = _theme_label(theme, index)
            name = getattr(theme, "name", None)
            description = getattr(theme, "description", None)
            lore = getattr(theme, "lore", "")
            if not isinstance(name, str) or not name.strip():
                add(
                    f"{where} name must be a non-empty string, got {name!r}",
                    "give every theme a non-empty unique name with: edcsc.py "
                    "events rules theme-add <name> --description <text> "
                    "--count <n>",
                )
            else:
                key = name.strip().lower()
                if key in seen_names:
                    add(
                        f"duplicate theme name {name!r} (already declared at "
                        f"themes[{seen_names[key]}])",
                        "theme names must be unique (case-insensitive); rename "
                        "or remove one with: edcsc.py events rules "
                        "theme-remove <name>",
                    )
                else:
                    seen_names[key] = index
            if not isinstance(description, str) or not description.strip():
                add(
                    f"{where} description must be a non-empty string, got "
                    f"{description!r}",
                    "give every theme a description with: edcsc.py events "
                    "rules theme-edit <name> --description <text>",
                )
            if not isinstance(lore, str):
                add(
                    f"{where} lore must be a string, got {lore!r}",
                    "give every theme string lore with: edcsc.py events rules "
                    "theme-edit <name> --lore <text>",
                )

            count = getattr(theme, "count", None)
            percent = getattr(theme, "percent", None)
            count_set = count is not None
            percent_set = percent is not None
            if count_set and percent_set:
                add(
                    f"{where} ({label}) sets both count and percent",
                    "keep exactly one of count or percent; switch with: "
                    f"edcsc.py events rules theme-edit {label} --count <n> "
                    "(or --percent <p>)",
                )
            elif not count_set and not percent_set:
                add(
                    f"{where} ({label}) sets neither count nor percent",
                    "set exactly one with: "
                    f"edcsc.py events rules theme-edit {label} --count <n> "
                    "(or --percent <p>)",
                )
            elif count_set:
                if not _is_int(count) or count < 0:
                    add(
                        f"{where} ({label}) count must be a non-negative "
                        f"integer, got {count!r}",
                        "set a non-negative integer count with: "
                        f"edcsc.py events rules theme-edit {label} --count <n>",
                    )
            else:
                if not _is_number(percent) or not (0 < percent <= 100):
                    add(
                        f"{where} ({label}) percent must be a number greater "
                        f"than 0 and at most 100, got {percent!r}",
                        "set a percent between 0 and 100 (exclusive of 0) "
                        f"with: edcsc.py events rules theme-edit {label} "
                        "--percent <p>",
                    )

    for key in EVENTS_LIST_KEYS:
        items = getattr(rules, key)
        if not isinstance(items, list):
            add(
                f"{key} must be a list of non-empty strings",
                f"replace it with: edcsc.py events rules list-set {key} <item> "
                "...",
            )
            continue
        for index, item in enumerate(items):
            if not isinstance(item, str) or not item.strip():
                add(
                    f"{key}[{index}] must be a non-empty string, got {item!r}",
                    f"edit the list with: edcsc.py events rules list-set {key} "
                    "<item> ...",
                )

    if not isinstance(rules.canon_as_reality, bool):
        add(
            "canon_as_reality must be a boolean",
            "set true or false with: edcsc.py events rules set "
            "canon_as_reality true",
        )

    if not isinstance(rules.language, str) or not rules.language.strip():
        add(
            "language must be a non-empty string",
            'set it with: edcsc.py events rules set language "English"',
        )

    for tag in tags:
        if effective_target(rules, tag) is None:
            add(
                f"no effective target for {tag}",
                f"set target_total or add a target override matching {tag}",
            )

    return errors


def resolve_events_targets(
    rules: EventsRules, tags: Sequence[str]
) -> tuple[dict[str, int], list[tuple[str, str]]]:
    """Resolve per-tag targets and report problems.

    Returns ``(targets, problems)``: ``targets`` maps each tag that resolved
    to its effective target, and ``problems`` holds the intrinsic rules
    problems plus one pair for each tag with no effective target.
    """
    targets: dict[str, int] = {}
    for tag in tags:
        target = effective_target(rules, tag)
        if target is not None:
            targets[tag] = target
    problems = events_rules_problems(rules, tags)
    return targets, problems


# ---------------------------------------------------------------------------
# Shared theme balance
# ---------------------------------------------------------------------------


def _exact(value: int | float) -> Fraction:
    """An int/float as an exact rational (floats via their decimal text)."""
    if isinstance(value, float):
        return Fraction(str(value))
    return Fraction(value)


def resolve_events_theme_balance(
    rules: EventsRules,
    phrase_total: int,
    *,
    total_conversations: int | None = None,
) -> tuple[dict[str, int], list[tuple[str, str]]]:
    """Resolve per-theme event phrase quotas from the shared theme balance.

    Returns ``(quotas, problems)`` where ``quotas`` maps each shared theme
    name (declaration order) to its phrase quota and ``problems`` is a list of
    ``(error, fix)`` pairs. Weights are each theme's ``count`` when every
    shared theme uses a count, each theme's ``percent`` when every theme uses
    a percent, and for mixed kinds the percent themes convert with
    ``total_conversations * percent / 100`` (requiring ``total_conversations``).
    The weight sum must be positive. Per-theme quota is
    ``floor(phrase_total * weight / sum(weights))`` with the leftover
    distributed one each by largest fractional remainder (ties in declaration
    order), so the quotas sum exactly to ``phrase_total``. When the balance
    cannot be produced, ``quotas`` is empty.
    """
    if not isinstance(rules.themes, list) or not rules.themes:
        return {}, [
            (
                "no shared themes to balance",
                "add a shared theme with: edcsc.py events rules theme-add "
                "<name> --description <text> --count <n> (or --percent <p>)",
            )
        ]
    if not _is_int(phrase_total) or phrase_total < 0:
        return {}, [
            (
                f"phrase total must be a non-negative integer, got "
                f"{phrase_total!r}",
                "check the per-tag targets with: edcsc.py events rules targets",
            )
        ]

    errors: list[tuple[str, str]] = []
    kinds: list[str] = []
    raw_values: list[int | float] = []
    for index, theme in enumerate(rules.themes):
        label = _theme_label(theme, index)
        count = getattr(theme, "count", None)
        percent = getattr(theme, "percent", None)
        count_set = count is not None
        percent_set = percent is not None
        if count_set and percent_set:
            errors.append(
                (
                    f"theme {label!r} sets both count and percent",
                    "keep exactly one of count or percent; switch with: "
                    f"edcsc.py events rules theme-edit {label} --count <n> "
                    "(or --percent <p>)",
                )
            )
            continue
        if not count_set and not percent_set:
            errors.append(
                (
                    f"theme {label!r} sets neither count nor percent",
                    "set exactly one with: edcsc.py events rules theme-edit "
                    f"{label} --count <n> (or --percent <p>)",
                )
            )
            continue
        if count_set:
            if not _is_int(count) or count < 0:
                errors.append(
                    (
                        f"theme {label!r} count must be a non-negative integer, "
                        f"got {count!r}",
                        "set a non-negative integer count with: edcsc.py "
                        f"events rules theme-edit {label} --count <n>",
                    )
                )
                continue
            kinds.append("count")
            raw_values.append(count)
        else:
            if not _is_number(percent) or not (0 < percent <= 100):
                errors.append(
                    (
                        f"theme {label!r} percent must be a number greater "
                        f"than 0 and at most 100, got {percent!r}",
                        "set a percent between 0 and 100 (exclusive of 0) "
                        "with: edcsc.py events rules theme-edit "
                        f"{label} --percent <p>",
                    )
                )
                continue
            kinds.append("percent")
            raw_values.append(percent)
    if errors:
        return {}, errors

    mixed = len(set(kinds)) > 1
    if mixed:
        if total_conversations is None:
            return {}, [
                (
                    "mixed count and percent themes need total_conversations "
                    "to convert the percent shares",
                    "set total_conversations with: edcsc.py rules set "
                    "total_conversations <n> (or use one allocation kind: "
                    "all --count or all --percent)",
                )
            ]
        if not _is_int(total_conversations) or total_conversations <= 0:
            return {}, [
                (
                    "total_conversations must be a positive integer to "
                    f"convert percent themes, got {total_conversations!r}",
                    "set a positive integer with: edcsc.py rules set "
                    "total_conversations <n>",
                )
            ]

    weights: list[Fraction] = []
    for kind, value in zip(kinds, raw_values):
        if kind == "count":
            weights.append(Fraction(value))
        elif mixed:
            weights.append(_exact(value) * Fraction(total_conversations, 100))  # type: ignore[arg-type]
        else:
            weights.append(_exact(value))

    weight_sum = sum(weights, Fraction(0))
    if weight_sum <= 0:
        return {}, [
            (
                "theme weights sum to zero",
                "raise at least one theme's count or percent with: edcsc.py "
                "events rules theme-edit <name> --count <n> (or --percent <p>)",
            )
        ]

    shares = [Fraction(phrase_total) * weight / weight_sum for weight in weights]
    floors = [int(share) for share in shares]
    remainders = [
        share - floor for share, floor in zip(shares, floors)
    ]
    leftover = phrase_total - sum(floors)
    order = sorted(
        range(len(rules.themes)), key=lambda i: (-remainders[i], i)
    )
    for position in range(leftover):
        floors[order[position]] += 1

    quotas = {
        theme.name: floors[index]
        for index, theme in enumerate(rules.themes)
    }
    return quotas, []
