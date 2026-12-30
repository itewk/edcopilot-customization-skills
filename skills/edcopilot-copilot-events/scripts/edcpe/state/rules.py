"""The copilot-events rules file: one profile's JSON document of direction.

The schema is exactly twelve keys, in this order (pinned by the design and
``tests/test_copilot_events/test_rules.py``)::

    label, personality, tone, themes, filters, target_total,
    target_overrides, replace_shipped, banned_words, lore_sources,
    canon_as_reality, language

Each override object has keys in :data:`TARGET_OVERRIDE_KEYS` order
(``pattern``, ``count``). Each theme object has keys in :data:`THEME_KEYS`
order (``name``, ``description``, ``lore``, ``count``, ``percent``); each
filter object has keys in :data:`FILTER_KEYS` order (``name``, ``count``,
``percent``). Themes and filters each carry exactly one of ``count`` or
``percent``.

:func:`load_rules` turns a missing file into defaults and a corrupt file into
a :class:`RulesError` whose message names the path and the problem. Unknown
keys are tolerated on load and dropped on the next save; filter names are
canonicalised case-insensitively against :data:`KNOWN_FILTERS`; target
override patterns lose a leading ``@``. :func:`save_rules` writes atomically
(temp sibling + ``os.replace``), UTF-8 without BOM, LF line endings, in the
schema key order, with trailing newline.

:func:`resolve_targets` resolves per-tag phrase targets from ``target_total``
and the ordered ``target_overrides``, with a built-in default target cap of
2 lines (:data:`DEFAULT_TARGET_CAPS`) for the five short name/address/
acknowledgement tags: ``DefaultCommanderAddress``,
``AdditionalCommanderAddressMale``, ``AdditionalCommanderAddressFemale``,
``AdditionalCommanderAddressNonGender`` and ``ConfirmedCommander``. The cap
applies to the ``target_total`` fallback only when ``target_total`` is an
integer greater than 2; a first-matching user override always wins uncapped,
and ``target_total`` 0 still excludes, 1 gives 1 and null gives null.
:func:`resolve_theme_balance` splits a
phrase total across themes (largest fractional remainder, ties in declaration
order, exact ``Fraction`` arithmetic) and :func:`resolve_filter_balance`
computes planned filter lines (count or floored percent, mixed allowed).
"""

from __future__ import annotations

import fnmatch
import json
import os
import tempfile
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Mapping, Sequence

from edcpe.state.tags import KNOWN_FILTERS

# The schema's key order; the single source of truth for stable ordering.
SCHEMA_KEYS = (
    "label",
    "personality",
    "tone",
    "themes",
    "filters",
    "target_total",
    "target_overrides",
    "replace_shipped",
    "banned_words",
    "lore_sources",
    "canon_as_reality",
    "language",
)

# The target override object's key order.
TARGET_OVERRIDE_KEYS = ("pattern", "count")

# The theme object's key order.
THEME_KEYS = ("name", "description", "lore", "count", "percent")

# The filter object's key order.
FILTER_KEYS = ("name", "count", "percent")

# The schema keys whose values are lists of strings.
LIST_KEYS = ("personality", "tone", "banned_words", "lore_sources")

# The schema keys persisted through ``rules set``.
SCALAR_KEYS = (
    "label",
    "target_total",
    "replace_shipped",
    "canon_as_reality",
    "language",
)

DEFAULT_TARGET_TOTAL = 5

# Built-in default target cap per tag: short name/address/acknowledgement
# tags have only so much to say, so the target_total fallback is capped at 2.
DEFAULT_TARGET_CAPS = {
    "DefaultCommanderAddress": 2,
    "AdditionalCommanderAddressMale": 2,
    "AdditionalCommanderAddressFemale": 2,
    "AdditionalCommanderAddressNonGender": 2,
    "ConfirmedCommander": 2,
}

# Advisory variation heuristic: a tag requesting more than 8 lines is a high
# repetition risk unless at least 4 variation levers exist (filter registers
# carrying lines + themes + personality statements), and at least one filter
# register must carry lines at all.
VARIATION_TARGET_WARNING = 8
VARIATION_LEVERS_MIN = 4

# The 21 allowed filter names, sorted, for diagnosis messages.
_ALLOWED_FILTER_NAMES = ", ".join(sorted(KNOWN_FILTERS))


class RulesError(Exception):
    """Corrupt or unreadable rules state, diagnosed with the path at hand."""


@dataclass
class TargetOverride:
    """One per-tag target override: a glob pattern and its count."""

    pattern: str
    count: int

    def to_dict(self) -> dict:
        """The override's JSON object, keys in schema order."""
        return {
            "pattern": self.pattern,
            "count": self.count,
        }


@dataclass
class Theme:
    """One phrase theme: a name, description and count-or-percent."""

    name: str
    description: str
    lore: str = ""
    count: int | None = None
    percent: int | float | None = None

    def to_dict(self) -> dict:
        """The theme's JSON object, keys in :data:`THEME_KEYS` order."""
        return {
            "name": self.name,
            "description": self.description,
            "lore": self.lore,
            "count": self.count,
            "percent": self.percent,
        }


@dataclass
class FilterQuota:
    """One filter plan entry: a canonical filter name and a count-or-percent."""

    name: str
    count: int | None = None
    percent: int | float | None = None

    def to_dict(self) -> dict:
        """The filter's JSON object, keys in :data:`FILTER_KEYS` order."""
        return {
            "name": self.name,
            "count": self.count,
            "percent": self.percent,
        }


@dataclass
class Rules:
    """The rules document as Python values, with the defaults on creation."""

    label: str = ""
    personality: list[str] = field(default_factory=list)
    tone: list[str] = field(default_factory=list)
    themes: list[Theme] = field(default_factory=list)
    filters: list[FilterQuota] = field(default_factory=list)
    target_total: int | None = DEFAULT_TARGET_TOTAL
    target_overrides: list[TargetOverride] = field(default_factory=list)
    replace_shipped: bool = False
    banned_words: list[str] = field(default_factory=list)
    lore_sources: list[str] = field(default_factory=list)
    canon_as_reality: bool = True
    language: str = "English"

    def to_dict(self) -> dict:
        """The schema's JSON object, keys in :data:`SCHEMA_KEYS` order."""
        return {
            "label": self.label,
            "personality": list(self.personality),
            "tone": list(self.tone),
            "themes": [theme.to_dict() for theme in self.themes],
            "filters": [quota.to_dict() for quota in self.filters],
            "target_total": self.target_total,
            "target_overrides": [
                override.to_dict() for override in self.target_overrides
            ],
            "replace_shipped": self.replace_shipped,
            "banned_words": list(self.banned_words),
            "lore_sources": list(self.lore_sources),
            "canon_as_reality": self.canon_as_reality,
            "language": self.language,
        }


def default_rules() -> Rules:
    """A fresh rules document carrying every documented default."""
    return Rules()


def _is_int(value: object) -> bool:
    """True for a real integer value; booleans are not integers here."""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    """True for an int/float number; booleans are not numbers here."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _exact(value: int | float) -> Fraction:
    """An int/float as an exact rational (floats via their decimal text)."""
    if isinstance(value, float):
        return Fraction(str(value))
    return Fraction(value)


def _canonical_filter(name: str) -> str | None:
    """The canonical filter name matching ``name`` case-insensitively, else None."""
    key = name.strip().lower()
    for candidate in KNOWN_FILTERS:
        if candidate.lower() == key:
            return candidate
    return None


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def _load_string_list(path: Path, key: str, value: object) -> list[str]:
    """Validate a list-of-non-blank-strings schema key; problems raise."""
    if not isinstance(value, list):
        raise RulesError(
            f"corrupt rules file {path}: {key} must be a list of strings, "
            f"got {value!r}"
        )
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            raise RulesError(
                f"corrupt rules file {path}: {key}[{index}] must be a "
                f"non-empty string, got {item!r}"
            )
    return list(value)


def _load_target_overrides(path: Path, value: object) -> list[TargetOverride]:
    """Validate the ``target_overrides`` list; every problem raises."""
    if not isinstance(value, list):
        raise RulesError(
            f"corrupt rules file {path}: target_overrides must be a list of "
            f"objects, got {value!r}"
        )
    overrides: list[TargetOverride] = []
    for index, entry in enumerate(value):
        where = f"target_overrides[{index}]"
        if not isinstance(entry, dict):
            raise RulesError(
                f"corrupt rules file {path}: {where} must be an object with "
                f"pattern and count, got {entry!r}"
            )
        pattern = entry.get("pattern")
        if not isinstance(pattern, str) or not pattern.strip():
            raise RulesError(
                f"corrupt rules file {path}: {where} pattern must be a "
                f"non-empty string, got {pattern!r}"
            )
        pattern = pattern.strip()
        if pattern.startswith("@"):
            pattern = pattern[1:]
        if not pattern.strip():
            raise RulesError(
                f"corrupt rules file {path}: {where} pattern must be a "
                f"non-empty string, got {entry.get('pattern')!r}"
            )
        count = entry.get("count")
        if not _is_int(count) or count < 0:
            raise RulesError(
                f"corrupt rules file {path}: {where} count must be a "
                f"non-negative integer, got {count!r}"
            )
        overrides.append(TargetOverride(pattern=pattern, count=count))
    return overrides


def _check_amount_pair(
    path: Path, where: str, label: str, count: object, percent: object
) -> None:
    """Raise when ``count``/``percent`` are invalid or not exactly one."""
    if count is not None and (not _is_int(count) or count < 0):
        raise RulesError(
            f"corrupt rules file {path}: {where} ({label}) count must be a "
            f"non-negative integer, got {count!r}"
        )
    if percent is not None and (
        not _is_number(percent) or not (0 < percent <= 100)
    ):
        raise RulesError(
            f"corrupt rules file {path}: {where} ({label}) percent must be a "
            f"number greater than 0 and at most 100, got {percent!r}"
        )
    if count is not None and percent is not None:
        raise RulesError(
            f"corrupt rules file {path}: {where} ({label}) sets both count "
            f"and percent"
        )
    if count is None and percent is None:
        raise RulesError(
            f"corrupt rules file {path}: {where} ({label}) sets neither "
            f"count nor percent"
        )


def _load_themes(path: Path, value: object) -> list[Theme]:
    """Validate the ``themes`` list; every problem raises."""
    if not isinstance(value, list):
        raise RulesError(
            f"corrupt rules file {path}: themes must be a list of objects, "
            f"got {value!r}"
        )
    themes: list[Theme] = []
    seen: dict[str, int] = {}
    for index, entry in enumerate(value):
        where = f"themes[{index}]"
        if not isinstance(entry, dict):
            raise RulesError(
                f"corrupt rules file {path}: {where} must be an object with "
                f"name, description, lore, count and percent, got {entry!r}"
            )
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise RulesError(
                f"corrupt rules file {path}: {where} name must be a "
                f"non-empty string, got {name!r}"
            )
        key = name.strip().lower()
        if key in seen:
            raise RulesError(
                f"corrupt rules file {path}: duplicate theme name {name!r} "
                f"(already declared at themes[{seen[key]}])"
            )
        seen[key] = index
        description = entry.get("description")
        if not isinstance(description, str) or not description.strip():
            raise RulesError(
                f"corrupt rules file {path}: {where} description must be a "
                f"non-empty string, got {description!r}"
            )
        lore = entry.get("lore", "")
        if not isinstance(lore, str):
            raise RulesError(
                f"corrupt rules file {path}: {where} lore must be a string, "
                f"got {lore!r}"
            )
        count = entry.get("count", None)
        percent = entry.get("percent", None)
        _check_amount_pair(path, where, name, count, percent)
        themes.append(
            Theme(
                name=name,
                description=description,
                lore=lore,
                count=count,
                percent=percent,
            )
        )
    return themes


def _load_filters(path: Path, value: object) -> list[FilterQuota]:
    """Validate the ``filters`` list; every problem raises.

    Known names are canonicalised case-insensitively to :data:`KNOWN_FILTERS`
    and duplicate names (case-insensitive) are rejected. Unknown names are
    kept so :func:`rules_problems` can report them.
    """
    if not isinstance(value, list):
        raise RulesError(
            f"corrupt rules file {path}: filters must be a list of objects, "
            f"got {value!r}"
        )
    filters: list[FilterQuota] = []
    seen: dict[str, int] = {}
    for index, entry in enumerate(value):
        where = f"filters[{index}]"
        if not isinstance(entry, dict):
            raise RulesError(
                f"corrupt rules file {path}: {where} must be an object with "
                f"name, count and percent, got {entry!r}"
            )
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise RulesError(
                f"corrupt rules file {path}: {where} name must be a "
                f"non-empty string, got {name!r}"
            )
        stripped = name.strip()
        canonical = _canonical_filter(stripped)
        stored = canonical if canonical is not None else stripped
        key = stored.lower()
        if key in seen:
            raise RulesError(
                f"corrupt rules file {path}: duplicate filter name "
                f"{stored!r} (already declared at filters[{seen[key]}])"
            )
        seen[key] = index
        count = entry.get("count", None)
        percent = entry.get("percent", None)
        _check_amount_pair(path, where, stored, count, percent)
        filters.append(FilterQuota(name=stored, count=count, percent=percent))
    return filters


def load_rules(path: Path) -> Rules:
    """The rules at ``path``: defaults when missing, :class:`RulesError` when corrupt.

    A missing file is the normal first-run state, so it yields defaults.
    Anything unreadable or structurally wrong raises :class:`RulesError`
    naming the path and the problem. The read is ``utf-8-sig`` so a BOM'd
    state file loads instead of being diagnosed as corrupt. Unknown keys
    (top-level or inside override/theme/filter objects) are ignored and
    dropped on the next save. A leading ``@`` is stripped from target
    override patterns and known filter names are canonicalised.
    """
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return default_rules()
    except (OSError, UnicodeDecodeError) as exc:
        raise RulesError(f"cannot read rules file {path}: {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RulesError(f"corrupt rules file {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise RulesError(
            f"corrupt rules file {path}: top level must be a JSON object"
        )

    rules = default_rules()
    for key, value in data.items():
        if key == "label":
            if not isinstance(value, str):
                raise RulesError(
                    f"corrupt rules file {path}: label must be a string, "
                    f"got {value!r}"
                )
            rules.label = value
        elif key == "replace_shipped":
            if not isinstance(value, bool):
                raise RulesError(
                    f"corrupt rules file {path}: replace_shipped must be a "
                    f"boolean, got {value!r}"
                )
            rules.replace_shipped = value
        elif key == "target_total":
            if value is not None and (not _is_int(value) or value < 0):
                raise RulesError(
                    f"corrupt rules file {path}: target_total must be a "
                    f"non-negative integer or null, got {value!r}"
                )
            rules.target_total = value
        elif key == "target_overrides":
            rules.target_overrides = _load_target_overrides(path, value)
        elif key == "themes":
            rules.themes = _load_themes(path, value)
        elif key == "filters":
            rules.filters = _load_filters(path, value)
        elif key in LIST_KEYS:
            setattr(rules, key, _load_string_list(path, key, value))
        elif key == "canon_as_reality":
            if not isinstance(value, bool):
                raise RulesError(
                    f"corrupt rules file {path}: canon_as_reality must be a "
                    f"boolean, got {value!r}"
                )
            rules.canon_as_reality = value
        elif key == "language":
            if not isinstance(value, str) or not value.strip():
                raise RulesError(
                    f"corrupt rules file {path}: language must be a "
                    f"non-empty string, got {value!r}"
                )
            rules.language = value
        # Unknown keys are ignored: a forward-compatible file stays readable.
    return rules


def format_rules_json(rules: Rules) -> str:
    """The rules document as formatted JSON: schema key order, indent 2, LF.

    The returned text ends with one newline, ready for :func:`save_rules`.
    """
    return json.dumps(rules.to_dict(), indent=2, ensure_ascii=False) + "\n"


def save_rules(path: Path, rules: Rules) -> None:
    """Write ``rules`` to ``path`` atomically, in the schema's key order.

    The document goes to a temp file in the same directory first, then
    ``os.replace`` moves it into place, so a reader never sees a half-written
    file and a failed save leaves the previous one intact. The encoding is
    UTF-8 without BOM and the line endings are LF on every platform.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temporary = Path(temp_name)
    try:
        with os.fdopen(
            descriptor, "w", encoding="utf-8", newline="\n"
        ) as handle:
            handle.write(format_rules_json(rules))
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


def default_target_cap(tag: str) -> int | None:
    """The built-in default target cap for ``tag``, or None when uncapped."""
    return DEFAULT_TARGET_CAPS.get(tag)


def default_target_cap_applies(rules: Rules, tag: str) -> bool:
    """True when the cap caps ``tag``'s ``target_total`` fallback.

    The cap applies only when the tag has a cap, no user override matches it,
    and ``target_total`` is an integer greater than the cap.
    """
    cap = default_target_cap(tag)
    if cap is None:
        return False
    if matched_override(rules, tag) is not None:
        return False
    total = rules.target_total
    return _is_int(total) and total > cap


def effective_target(rules: Rules, tag: str) -> int | None:
    """The effective target for ``tag``.

    The count of the first matching override wins uncapped; matching is
    case-insensitive ``fnmatchcase`` on both sides and the override list's
    order is its precedence. Otherwise ``target_total`` applies, capped at
    :func:`default_target_cap` for the short tags in
    :data:`DEFAULT_TARGET_CAPS` when ``target_total`` is an integer greater
    than the cap. ``None`` means no target is configured.
    """
    for override in rules.target_overrides:
        pattern = getattr(override, "pattern", None)
        if not isinstance(pattern, str):
            continue
        if fnmatch.fnmatchcase(tag.lower(), pattern.lower()):
            return getattr(override, "count", None)
    total = rules.target_total
    cap = default_target_cap(tag)
    if cap is not None and _is_int(total) and total > cap:
        return cap
    return total


def matched_override(rules: Rules, tag: str) -> str | None:
    """The pattern of the first override matching ``tag``, or None."""
    for override in rules.target_overrides:
        pattern = getattr(override, "pattern", None)
        if not isinstance(pattern, str):
            continue
        if fnmatch.fnmatchcase(tag.lower(), pattern.lower()):
            return pattern
    return None


# ---------------------------------------------------------------------------
# Semantic validation
# ---------------------------------------------------------------------------


def _theme_label(theme: object, index: int) -> str:
    """A stable label for a theme in diagnosis messages."""
    name = getattr(theme, "name", None)
    if isinstance(name, str) and name.strip():
        return name
    return f"themes[{index}]"


def _filter_label(filter_quota: object, index: int) -> str:
    """A stable label for a filter in diagnosis messages."""
    name = getattr(filter_quota, "name", None)
    if isinstance(name, str) and name.strip():
        return name.strip()
    return f"filters[{index}]"


def _amount_problems(
    where: str,
    label: str,
    count: object,
    percent: object,
    *,
    command: str,
) -> list[tuple[str, str]]:
    """Diagnosis for one theme/filter count-percent pair."""
    edit = f"edcpe.py rules {command}-edit {label}"
    count_set = count is not None
    percent_set = percent is not None
    if count_set and percent_set:
        return [
            (
                f"{where} ({label}) sets both count and percent",
                f"keep exactly one of count or percent; switch with: "
                f"{edit} --count <n> (or --percent <p>)",
            )
        ]
    if not count_set and not percent_set:
        return [
            (
                f"{where} ({label}) sets neither count nor percent",
                f"set exactly one with: {edit} --count <n> "
                "(or --percent <p>)",
            )
        ]
    if count_set:
        if not _is_int(count) or count < 0:
            return [
                (
                    f"{where} ({label}) count must be a non-negative integer, "
                    f"got {count!r}",
                    f"set a non-negative integer count with: {edit} "
                    "--count <n>",
                )
            ]
        return []
    if not _is_number(percent) or not (0 < percent <= 100):
        return [
            (
                f"{where} ({label}) percent must be a number greater than 0 "
                f"and at most 100, got {percent!r}",
                f"set a percent between 0 and 100 (exclusive of 0) with: "
                f"{edit} --percent <p>",
            )
        ]
    return []


def _theme_problems(themes: object) -> list[tuple[str, str]]:
    """Diagnosis for a themes list (names, descriptions, amounts)."""
    if not isinstance(themes, list):
        return [
            (
                "themes must be a list of objects",
                "edit them with: edcpe.py rules theme-add <name> "
                "--description <text> --count <n> (or --percent <p>)",
            )
        ]
    errors: list[tuple[str, str]] = []
    seen_names: dict[str, int] = {}
    for index, theme in enumerate(themes):
        where = f"themes[{index}]"
        label = _theme_label(theme, index)
        name = getattr(theme, "name", None)
        description = getattr(theme, "description", None)
        lore = getattr(theme, "lore", "")
        if not isinstance(name, str) or not name.strip():
            errors.append(
                (
                    f"{where} name must be a non-empty string, got {name!r}",
                    "give every theme a non-empty unique name with: "
                    "edcpe.py rules theme-add <name> --description <text> "
                    "--count <n>",
                )
            )
        else:
            key = name.strip().lower()
            if key in seen_names:
                errors.append(
                    (
                        f"duplicate theme name {name!r} (already declared at "
                        f"themes[{seen_names[key]}])",
                        "theme names must be unique (case-insensitive); "
                        "rename or remove one with: edcpe.py rules "
                        "theme-remove <name>",
                    )
                )
            else:
                seen_names[key] = index
        if not isinstance(description, str) or not description.strip():
            errors.append(
                (
                    f"{where} description must be a non-empty string, got "
                    f"{description!r}",
                    f"give every theme a description with: edcpe.py rules "
                    f"theme-edit {label} --description <text>",
                )
            )
        if not isinstance(lore, str):
            errors.append(
                (
                    f"{where} lore must be a string, got {lore!r}",
                    f"give every theme string lore with: edcpe.py rules "
                    f"theme-edit {label} --lore <text>",
                )
            )
        errors.extend(
            _amount_problems(
                where,
                label,
                getattr(theme, "count", None),
                getattr(theme, "percent", None),
                command="theme",
            )
        )
    return errors


def _filter_problems(filters: object) -> list[tuple[str, str]]:
    """Diagnosis for a filters list (names, duplicates, amounts)."""
    if not isinstance(filters, list):
        return [
            (
                "filters must be a list of objects",
                "edit them with: edcpe.py rules filter-add <name> "
                "--count <n> (or --percent <p>)",
            )
        ]
    errors: list[tuple[str, str]] = []
    seen_names: dict[str, int] = {}
    for index, entry in enumerate(filters):
        where = f"filters[{index}]"
        label = _filter_label(entry, index)
        name = getattr(entry, "name", None)
        if not isinstance(name, str) or not name.strip():
            errors.append(
                (
                    f"{where} name must be a non-empty string, got {name!r}",
                    "give every filter a non-empty unique name with: "
                    "edcpe.py rules filter-add <name> --count <n>",
                )
            )
        else:
            stripped = name.strip()
            canonical = _canonical_filter(stripped)
            if canonical is None:
                errors.append(
                    (
                        f"{where} ({stripped}) is not one of the 21 allowed "
                        "filters",
                        f"use one of: {_ALLOWED_FILTER_NAMES}",
                    )
                )
                key = stripped.lower()
            else:
                key = canonical.lower()
            if key in seen_names:
                errors.append(
                    (
                        f"duplicate filter name {stripped!r} (already declared "
                        f"at filters[{seen_names[key]}])",
                        "filter names must be unique (case-insensitive); "
                        "rename or remove one with: edcpe.py rules "
                        "filter-remove <name>",
                    )
                )
            else:
                seen_names[key] = index
        errors.extend(
            _amount_problems(
                where,
                label,
                getattr(entry, "count", None),
                getattr(entry, "percent", None),
                command="filter",
            )
        )
    return errors


def _intrinsic_problems(rules: Rules) -> list[tuple[str, str]]:
    """Validation of the rules document itself (no tag target checks)."""
    errors: list[tuple[str, str]] = []
    seen_errors: set[str] = set()

    def add(error: str, fix: str) -> None:
        if error in seen_errors:
            return
        seen_errors.add(error)
        errors.append((error, fix))

    if not isinstance(rules.label, str):
        add(
            f"label must be a string, got {rules.label!r}",
            'set it with: edcpe.py rules set label "<text>"',
        )

    if not isinstance(rules.replace_shipped, bool):
        add(
            f"replace_shipped must be a boolean, got {rules.replace_shipped!r}",
            "set true or false with: edcpe.py rules set replace_shipped true",
        )

    if rules.target_total is not None and (
        not _is_int(rules.target_total) or rules.target_total < 0
    ):
        add(
            f"target_total must be a non-negative integer or null, got "
            f"{rules.target_total!r}",
            "set a non-negative integer with: edcpe.py rules set target_total "
            "<count>",
        )

    if not isinstance(rules.target_overrides, list):
        add(
            "target_overrides must be a list of objects",
            "edit it with: edcpe.py rules target-add <pattern> <count>",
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
                    "give every override a non-empty pattern with: edcpe.py "
                    "rules target-add <pattern> <count>",
                )
            if not _is_int(count) or count < 0:
                add(
                    f"{where} count must be a non-negative integer, got "
                    f"{count!r}",
                    "use a non-negative integer with: edcpe.py rules "
                    "target-add <pattern> <count>",
                )

    if isinstance(rules.themes, list) and not rules.themes:
        add(
            "no themes are configured",
            "add a theme with: edcpe.py rules theme-add <name> "
            "--description <text> --count <n> (or --percent <p>)",
        )
    for error, fix in _theme_problems(rules.themes):
        add(error, fix)
    for error, fix in _filter_problems(rules.filters):
        add(error, fix)

    for key in LIST_KEYS:
        items = getattr(rules, key)
        if not isinstance(items, list):
            add(
                f"{key} must be a list of non-empty strings",
                f"replace it with: edcpe.py rules list-set {key} <item> ...",
            )
            continue
        for index, item in enumerate(items):
            if not isinstance(item, str) or not item.strip():
                add(
                    f"{key}[{index}] must be a non-empty string, got "
                    f"{item!r}",
                    f"edit the list with: edcpe.py rules list-set {key} "
                    "<item> ...",
                )
        if key == "personality" and not items:
            add(
                "personality is empty",
                "describe the personality with: edcpe.py rules list-set "
                "personality <statement> ...",
            )

    if not isinstance(rules.canon_as_reality, bool):
        add(
            f"canon_as_reality must be a boolean, got "
            f"{rules.canon_as_reality!r}",
            "set true or false with: edcpe.py rules set canon_as_reality true",
        )

    if not isinstance(rules.language, str) or not rules.language.strip():
        add(
            f"language must be a non-empty string, got {rules.language!r}",
            'set it with: edcpe.py rules set language "English"',
        )

    return errors


_TARGET_FIX = (
    "set target_total with: edcpe.py rules set target_total <count>, "
    "or add an override with: edcpe.py rules target-add <pattern> <count>"
)


def _tag_problems(
    rules: Rules, tags: Sequence[str]
) -> list[tuple[str, str]]:
    """One aggregated problem pair when any tag has no effective target."""
    unmatched: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        if effective_target(rules, tag) is not None:
            continue
        if tag in seen:
            continue
        seen.add(tag)
        unmatched.append(tag)
    if not unmatched:
        return []
    examples = ", ".join(f"@{tag}" for tag in unmatched[:3])
    return [
        (
            f"no effective target for {len(unmatched)} owned tag(s) "
            f"(e.g. {examples})",
            _TARGET_FIX,
        )
    ]


def _unresolved_tag_problems(
    rules: Rules, tags: Sequence[str]
) -> list[tuple[str, str]]:
    """One problem pair for each tag with no effective target."""
    errors: list[tuple[str, str]] = []
    seen: set[str] = set()
    for tag in tags:
        if effective_target(rules, tag) is not None:
            continue
        error = f"no effective target for tag {tag}"
        if error in seen:
            continue
        seen.add(error)
        errors.append((error, _TARGET_FIX))
    return errors


def rules_problems(
    rules: Rules, tags: Sequence[str] = ()
) -> list[tuple[str, str]]:
    """Semantic validation of configured rules as ``(error, fix)`` pairs.

    Checks the scalar rules, target overrides, themes, filters, list fields
    and booleans. When ``tags`` is given, any owned tags without an effective
    target are reported as one aggregated pair.
    """
    errors: list[tuple[str, str]] = []
    seen_errors: set[str] = set()

    def add(error: str, fix: str) -> None:
        if error in seen_errors:
            return
        seen_errors.add(error)
        errors.append((error, fix))

    for error, fix in _intrinsic_problems(rules):
        add(error, fix)
    if tags:
        for error, fix in _tag_problems(rules, tags):
            add(error, fix)
    return errors


def resolve_targets(
    rules: Rules, tags: Sequence[str]
) -> tuple[dict[str, int], list[tuple[str, str]]]:
    """Resolve per-tag targets and report problems.

    Returns ``(targets, problems)``: ``targets`` maps each tag with a
    resolvable effective target to that target, and ``problems`` holds the
    intrinsic rules problems plus one pair per unresolved tag.
    """
    targets: dict[str, int] = {}
    for tag in tags:
        target = effective_target(rules, tag)
        if target is not None:
            targets[tag] = target
    errors: list[tuple[str, str]] = []
    seen_errors: set[str] = set()

    def add(error: str, fix: str) -> None:
        if error in seen_errors:
            return
        seen_errors.add(error)
        errors.append((error, fix))

    for error, fix in _intrinsic_problems(rules):
        add(error, fix)
    for error, fix in _unresolved_tag_problems(rules, tags):
        add(error, fix)
    return targets, errors


# ---------------------------------------------------------------------------
# Theme and filter balance
# ---------------------------------------------------------------------------


def resolve_theme_balance(
    rules: Rules, phrase_total: int
) -> tuple[dict[str, int], list[tuple[str, str]]]:
    """Resolve per-theme phrase quotas and diagnose an invalid balance.

    Every theme must be valid and unique; all themes must use the same kind
    (all counts or all percents); the weights must sum to more than zero. A
    quota is ``floor(phrase_total * weight / sum(weights))`` with the leftover
    distributed one each by largest fractional remainder (ties in declaration
    order), so the quotas sum exactly to ``phrase_total``. Returns
    ``(quotas, problems)`` with quotas in declaration order; when the balance
    cannot be produced, ``quotas`` is empty.
    """
    if not isinstance(rules.themes, list) or not rules.themes:
        return {}, [
            (
                "no themes are configured",
                "add a theme with: edcpe.py rules theme-add <name> "
                "--description <text> --count <n> (or --percent <p>)",
            )
        ]
    if not _is_int(phrase_total) or phrase_total < 0:
        return {}, [
            (
                f"phrase total must be a non-negative integer, got "
                f"{phrase_total!r}",
                "check the per-tag targets with: edcpe.py rules targets",
            )
        ]

    problems = _theme_problems(rules.themes)
    if problems:
        return {}, problems

    kinds: list[str] = []
    weights: list[Fraction] = []
    for theme in rules.themes:
        if theme.count is not None:
            kinds.append("count")
            weights.append(Fraction(theme.count))
        else:
            kinds.append("percent")
            weights.append(_exact(theme.percent))
    if len(set(kinds)) > 1:
        return {}, [
            (
                "themes mix count and percent allocation",
                "use all counts or all percents: switch each theme with: "
                "edcpe.py rules theme-edit <name> --count <n> "
                "(or --percent <p>)",
            )
        ]

    weight_sum = sum(weights, Fraction(0))
    if weight_sum <= 0:
        return {}, [
            (
                "theme weights sum to zero",
                "raise at least one theme's count with: edcpe.py rules "
                "theme-edit <name> --count <n>",
            )
        ]

    shares = [Fraction(phrase_total) * weight / weight_sum for weight in weights]
    floors = [int(share) for share in shares]
    remainders = [share - floor for share, floor in zip(shares, floors)]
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


def resolve_filter_balance(
    rules: Rules, phrase_total: int
) -> tuple[dict[str, int], list[tuple[str, str]]]:
    """Resolve planned filter lines and diagnose an invalid filter plan.

    Each filter's planned lines are its ``count`` or
    ``floor(phrase_total * percent / 100)`` (exact ``Fraction`` arithmetic);
    count and percent entries may mix and quotas may sum over the total.
    Returns ``(planned, problems)`` with canonical filter names in
    declaration order; when the plan is invalid, ``planned`` is empty.
    """
    if not isinstance(rules.filters, list):
        return {}, _filter_problems(rules.filters)
    if not rules.filters:
        return {}, []
    if not _is_int(phrase_total) or phrase_total < 0:
        return {}, [
            (
                f"phrase total must be a non-negative integer, got "
                f"{phrase_total!r}",
                "check the per-tag targets with: edcpe.py rules targets",
            )
        ]

    problems = _filter_problems(rules.filters)
    if problems:
        return {}, problems

    planned: dict[str, int] = {}
    for quota in rules.filters:
        canonical = _canonical_filter(quota.name)
        name = canonical if canonical is not None else quota.name.strip()
        if quota.count is not None:
            planned[name] = quota.count
        else:
            planned[name] = int(
                Fraction(phrase_total) * _exact(quota.percent) / 100
            )
    return planned, []


# ---------------------------------------------------------------------------
# Variation heuristic
# ---------------------------------------------------------------------------


def variation_warnings(
    rules: Rules, targets: Mapping[str, int]
) -> list[str]:
    """Advisory warnings when high tag targets are likely to repeat.

    The heuristic is advisory, never a rules error: the commands that print
    these warnings still exit 0. A tag is high-count when its target is
    greater than :data:`VARIATION_TARGET_WARNING` (8 lines). With no
    high-count tag, or when the filter plan cannot be resolved, there is no
    warning.

    Variation levers are the filter registers whose planned lines are greater
    than 0, plus every configured theme and every personality statement. A
    warning fires when no filter register carries lines at all (so there is
    no filter register to vary the voice), or when the levers are fewer than
    :data:`VARIATION_LEVERS_MIN` (4). Otherwise the tags are likely varied
    enough and no warning is returned.

    Returns at most one warning string, naming up to 5 high-count tags.
    """
    high = [
        (tag, count)
        for tag, count in targets.items()
        if count > VARIATION_TARGET_WARNING
    ]
    if not high:
        return []

    phrase_total = sum(targets.values())
    planned, problems = resolve_filter_balance(rules, phrase_total)
    if problems:
        return []

    positive_filters = sum(1 for lines in planned.values() if lines > 0)
    levers = positive_filters + len(rules.themes) + len(rules.personality)
    if positive_filters != 0 and levers >= VARIATION_LEVERS_MIN:
        return []

    examples = ", ".join(f"@{tag}={count}" for tag, count in high[:5])
    if len(high) > 5:
        examples += f", and {len(high) - 5} more"
    return [
        f"{len(high)} tag(s) request more than {VARIATION_TARGET_WARNING} "
        f"line(s) (e.g. {examples}) with {positive_filters} filter "
        f"register(s) carrying lines, {len(rules.themes)} theme(s) and "
        f"{len(rules.personality)} personality statement(s); lines are "
        "likely to repeat. Add variation levers (filter quotas that carry "
        "lines, more themes, more personality statements or a broader tone) "
        "or lower those tags' targets with: edcpe.py rules target-add "
        "<pattern> <count>"
    ]
