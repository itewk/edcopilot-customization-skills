"""The fleet-carrier-chatter rules file: one JSON document of creative direction.

The schema is exactly fifteen keys, in this order (pinned by the design and
``tests/test_fleet_carrier_chatter/test_rules.py``)::

    replace_shipped, target_total, target_overrides, own_fc_ads,
    own_fc_chatter, themes, plots, visitor_plots, tone, visitor_tone,
    installed_services, banned_words, lore_sources, canon_as_reality,
    language

``own_fc_ads`` and ``own_fc_chatter`` are each ``"exclusive"`` or
``"additional"``; the unselected tag of each own-FC pair has effective target
0. ``visitor_plots`` controls whether plot tag scopes may match visitor tags:
when false, plot scopes match only owner-side tags and an empty scope means
all owner-side tags. ``installed_services`` is the confirmed list of service
tokens (from :data:`SERVICE_TOKENS`); an empty list leaves all officer roles
and ``fcCaptain`` allowed, while a non-empty list restricts owner-side content
to the confirmed services.

Each override object has keys in :data:`TARGET_OVERRIDE_KEYS` order
(``pattern``, ``count``). Each theme object has keys in :data:`THEME_KEYS`
order (``name``, ``description``, ``lore``, ``count``, ``percent``); each plot
object has keys in :data:`PLOT_KEYS` order (``name``, ``description``,
``lore``, ``count``, ``percent``, ``tags``). Themes and plots each carry
exactly one of ``count`` or ``percent``.

:func:`load_rules` turns a missing file into defaults and a corrupt file into
a :class:`RulesError` whose message names the path and the problem. Unknown
keys are tolerated on load and dropped on the next save. :func:`save_rules`
writes atomically (temp sibling + ``os.replace``), UTF-8 without BOM, LF line
endings, in the schema key order, with trailing newline.

:func:`resolve_targets` resolves per-tag phrase targets from ``target_total``
and the ordered ``target_overrides``. :func:`resolve_theme_balance` splits a
phrase total across themes (largest fractional remainder, ties in declaration
order, exact ``Fraction`` arithmetic) and :func:`resolve_plot_balance` computes
plot quotas and checks tag-scoped plot budgets.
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

from edcfc.state.tags import (
    OWNER_SIDE_TAGS,
    SERVICE_ROLE_TOKENS,
    SERVICE_TOKENS,
    VISITOR_TAGS,
)

# The schema's key order; the single source of truth for stable ordering.
SCHEMA_KEYS = (
    "replace_shipped",
    "target_total",
    "target_overrides",
    "own_fc_ads",
    "own_fc_chatter",
    "themes",
    "plots",
    "visitor_plots",
    "tone",
    "visitor_tone",
    "installed_services",
    "banned_words",
    "lore_sources",
    "canon_as_reality",
    "language",
)

# The target override object's key order.
TARGET_OVERRIDE_KEYS = ("pattern", "count")

# The theme object's key order.
THEME_KEYS = ("name", "description", "lore", "count", "percent")

# The plot object's key order.
PLOT_KEYS = ("name", "description", "lore", "count", "percent", "tags")

# The built-in tone rule: sci-fi inspiration, never direct reference.
DEFAULT_TONE_RULE = (
    "Use science-fiction shows and books (for example The Expanse, Firefly, "
    "Star Trek and Battlestar Galactica) as inspiration for tone and ideas, "
    "but never make direct references, quotations, character or ship "
    "name-drops, or crossovers with them."
)

# The schema keys whose values are lists of strings.
LIST_KEYS = (
    "tone",
    "visitor_tone",
    "installed_services",
    "banned_words",
    "lore_sources",
)

# The canonical service token names, for diagnosis messages.
_SERVICE_TOKEN_NAMES = ", ".join(
    token for _role, token in SERVICE_ROLE_TOKENS
)

# The schema keys persisted through ``rules set``.
SCALAR_KEYS = (
    "replace_shipped",
    "target_total",
    "own_fc_ads",
    "own_fc_chatter",
    "visitor_plots",
    "canon_as_reality",
    "language",
)

# The allowed own-FC pool modes (selected tag targeted, the other excluded).
OWN_FC_MODES = ("exclusive", "additional")

# The four own-FC social tags, split into the two controlled pairs.
_OWN_FC_ADS_EXCLUSIVE = "SocialSpaceChatterAdsOwnFCExclusive"
_OWN_FC_ADS_ADDITIONAL = "SocialSpaceChatterAdsOwnFCAdditional"
_OWN_FC_CHATTER_EXCLUSIVE = "SocialSpaceChatterOwnFCExclusive"
_OWN_FC_CHATTER_ADDITIONAL = "SocialSpaceChatterOwnFCAdditional"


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
class Plot:
    """One running plot: like a theme plus optional tag-pattern scope."""

    name: str
    description: str
    lore: str = ""
    count: int | None = None
    percent: int | float | None = None
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """The plot's JSON object, keys in :data:`PLOT_KEYS` order."""
        return {
            "name": self.name,
            "description": self.description,
            "lore": self.lore,
            "count": self.count,
            "percent": self.percent,
            "tags": list(self.tags),
        }


@dataclass
class Rules:
    """The rules document as Python values, with the defaults on creation."""

    replace_shipped: bool = False
    target_total: int | None = None
    target_overrides: list[TargetOverride] = field(default_factory=list)
    own_fc_ads: str = "exclusive"
    own_fc_chatter: str = "exclusive"
    themes: list[Theme] = field(default_factory=list)
    plots: list[Plot] = field(default_factory=list)
    visitor_plots: bool = False
    tone: list[str] = field(default_factory=list)
    visitor_tone: list[str] = field(default_factory=list)
    installed_services: list[str] = field(default_factory=list)
    banned_words: list[str] = field(default_factory=list)
    lore_sources: list[str] = field(default_factory=list)
    canon_as_reality: bool = True
    language: str = "English"

    def to_dict(self) -> dict:
        """The schema's JSON object, keys in :data:`SCHEMA_KEYS` order."""
        return {
            "replace_shipped": self.replace_shipped,
            "target_total": self.target_total,
            "target_overrides": [
                override.to_dict() for override in self.target_overrides
            ],
            "own_fc_ads": self.own_fc_ads,
            "own_fc_chatter": self.own_fc_chatter,
            "themes": [theme.to_dict() for theme in self.themes],
            "plots": [plot.to_dict() for plot in self.plots],
            "visitor_plots": self.visitor_plots,
            "tone": list(self.tone),
            "visitor_tone": list(self.visitor_tone),
            "installed_services": list(self.installed_services),
            "banned_words": list(self.banned_words),
            "lore_sources": list(self.lore_sources),
            "canon_as_reality": self.canon_as_reality,
            "language": self.language,
        }


def default_rules() -> Rules:
    """A fresh rules document carrying every documented default."""
    return Rules(tone=[DEFAULT_TONE_RULE])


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


def _load_plots(path: Path, value: object) -> list[Plot]:
    """Validate the ``plots`` list; every problem raises."""
    if not isinstance(value, list):
        raise RulesError(
            f"corrupt rules file {path}: plots must be a list of objects, "
            f"got {value!r}"
        )
    plots: list[Plot] = []
    seen: dict[str, int] = {}
    for index, entry in enumerate(value):
        where = f"plots[{index}]"
        if not isinstance(entry, dict):
            raise RulesError(
                f"corrupt rules file {path}: {where} must be an object with "
                f"name, description, lore, count, percent and tags, got "
                f"{entry!r}"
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
                f"corrupt rules file {path}: duplicate plot name {name!r} "
                f"(already declared at plots[{seen[key]}])"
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
        tags = entry.get("tags", [])
        if not isinstance(tags, list):
            raise RulesError(
                f"corrupt rules file {path}: {where} tags must be a list of "
                f"non-empty strings, got {tags!r}"
            )
        for tag_index, pattern in enumerate(tags):
            if not isinstance(pattern, str) or not pattern.strip():
                raise RulesError(
                    f"corrupt rules file {path}: {where} tags[{tag_index}] "
                    f"must be a non-empty string, got {pattern!r}"
                )
        plots.append(
            Plot(
                name=name,
                description=description,
                lore=lore,
                count=count,
                percent=percent,
                tags=list(tags),
            )
        )
    return plots


def load_rules(path: Path) -> Rules:
    """The rules at ``path``: defaults when missing, :class:`RulesError` when corrupt.

    A missing file is the normal first-run state, so it yields defaults.
    Anything unreadable or structurally wrong raises :class:`RulesError`
    naming the path and the problem. The read is ``utf-8-sig`` so a BOM'd
    state file loads instead of being diagnosed as corrupt. Unknown keys
    (top-level or inside override/theme/plot objects) are ignored and dropped
    on the next save.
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
        if key == "replace_shipped":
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
        elif key in ("own_fc_ads", "own_fc_chatter"):
            if not isinstance(value, str):
                raise RulesError(
                    f"corrupt rules file {path}: {key} must be "
                    f'"exclusive" or "additional", got {value!r}'
                )
            mode = value.strip().lower()
            if mode not in OWN_FC_MODES:
                raise RulesError(
                    f"corrupt rules file {path}: {key} must be "
                    f'"exclusive" or "additional", got {value!r}'
                )
            setattr(rules, key, mode)
        elif key == "themes":
            rules.themes = _load_themes(path, value)
        elif key == "plots":
            rules.plots = _load_plots(path, value)
        elif key == "visitor_plots":
            if not isinstance(value, bool):
                raise RulesError(
                    f"corrupt rules file {path}: visitor_plots must be a "
                    f"boolean, got {value!r}"
                )
            rules.visitor_plots = value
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


def _own_fc_mode(rules: Rules, key: str) -> str:
    """A normalised own-FC mode, defaulting to ``"exclusive"`` if invalid."""
    value = getattr(rules, key, "exclusive")
    if isinstance(value, str):
        mode = value.strip().lower()
        if mode in OWN_FC_MODES:
            return mode
    return "exclusive"


def _forced_zero_own_fc_tags(rules: Rules) -> set[str]:
    """The unselected tag of each own-FC pair (always target 0)."""
    forced: set[str] = set()
    if _own_fc_mode(rules, "own_fc_ads") == "additional":
        forced.add(_OWN_FC_ADS_EXCLUSIVE)
    else:
        forced.add(_OWN_FC_ADS_ADDITIONAL)
    if _own_fc_mode(rules, "own_fc_chatter") == "additional":
        forced.add(_OWN_FC_CHATTER_EXCLUSIVE)
    else:
        forced.add(_OWN_FC_CHATTER_ADDITIONAL)
    return forced


def effective_target(rules: Rules, tag: str) -> int | None:
    """The effective target for ``tag``: first matching override, else total.

    Matching is case-insensitive ``fnmatchcase`` on both sides; the override
    list's order is its precedence. The unselected tag of each own-FC pair is
    always 0 regardless of overrides or ``target_total``. ``None`` means no
    target is configured.
    """
    if tag in _forced_zero_own_fc_tags(rules):
        return 0
    for override in rules.target_overrides:
        pattern = getattr(override, "pattern", None)
        if not isinstance(pattern, str):
            continue
        if fnmatch.fnmatchcase(tag.lower(), pattern.lower()):
            return getattr(override, "count", None)
    return rules.target_total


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


def _plot_label(plot: object, index: int) -> str:
    """A stable label for a plot in diagnosis messages."""
    name = getattr(plot, "name", None)
    if isinstance(name, str) and name.strip():
        return name
    return f"plots[{index}]"


def _amount_problems(
    where: str,
    label: str,
    count: object,
    percent: object,
    *,
    command: str,
) -> list[tuple[str, str]]:
    """Diagnosis for one theme/plot count-percent pair."""
    edit = f"edcfc.py rules {command}-edit {label}"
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
                "edit them with: edcfc.py rules theme-add <name> "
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
                    "edcfc.py rules theme-add <name> --description <text> "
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
                        "rename or remove one with: edcfc.py rules "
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
                    f"give every theme a description with: edcfc.py rules "
                    f"theme-edit {label} --description <text>",
                )
            )
        if not isinstance(lore, str):
            errors.append(
                (
                    f"{where} lore must be a string, got {lore!r}",
                    f"give every theme string lore with: edcfc.py rules "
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


def _plot_problems(plots: object) -> list[tuple[str, str]]:
    """Diagnosis for a plots list (names, descriptions, amounts, tags)."""
    if not isinstance(plots, list):
        return [
            (
                "plots must be a list of objects",
                "edit them with: edcfc.py rules plot-add <name> "
                "--description <text> --count <n> (or --percent <p>)",
            )
        ]
    errors: list[tuple[str, str]] = []
    seen_names: dict[str, int] = {}
    for index, plot in enumerate(plots):
        where = f"plots[{index}]"
        label = _plot_label(plot, index)
        name = getattr(plot, "name", None)
        description = getattr(plot, "description", None)
        lore = getattr(plot, "lore", "")
        if not isinstance(name, str) or not name.strip():
            errors.append(
                (
                    f"{where} name must be a non-empty string, got {name!r}",
                    "give every plot a non-empty unique name with: "
                    "edcfc.py rules plot-add <name> --description <text> "
                    "--count <n>",
                )
            )
        else:
            key = name.strip().lower()
            if key in seen_names:
                errors.append(
                    (
                        f"duplicate plot name {name!r} (already declared at "
                        f"plots[{seen_names[key]}])",
                        "plot names must be unique (case-insensitive); "
                        "rename or remove one with: edcfc.py rules "
                        "plot-remove <name>",
                    )
                )
            else:
                seen_names[key] = index
        if not isinstance(description, str) or not description.strip():
            errors.append(
                (
                    f"{where} description must be a non-empty string, got "
                    f"{description!r}",
                    f"give every plot a description with: edcfc.py rules "
                    f"plot-edit {label} --description <text>",
                )
            )
        if not isinstance(lore, str):
            errors.append(
                (
                    f"{where} lore must be a string, got {lore!r}",
                    f"give every plot string lore with: edcfc.py rules "
                    f"plot-edit {label} --lore <text>",
                )
            )
        errors.extend(
            _amount_problems(
                where,
                label,
                getattr(plot, "count", None),
                getattr(plot, "percent", None),
                command="plot",
            )
        )
        tags = getattr(plot, "tags", [])
        if not isinstance(tags, list):
            errors.append(
                (
                    f"{where} tags must be a list of non-empty strings, got "
                    f"{tags!r}",
                    f"set the tag scope with: edcfc.py rules plot-edit {label} "
                    "--tag <pattern> (or --all-tags)",
                )
            )
        else:
            for tag_index, pattern in enumerate(tags):
                if not isinstance(pattern, str) or not pattern.strip():
                    errors.append(
                        (
                            f"{where} tags[{tag_index}] must be a non-empty "
                            f"string, got {pattern!r}",
                            f"set a non-empty tag glob with: edcfc.py rules "
                            f"plot-edit {label} --tag <pattern>",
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

    if not isinstance(rules.replace_shipped, bool):
        add(
            f"replace_shipped must be a boolean, got {rules.replace_shipped!r}",
            "set true or false with: edcfc.py rules set replace_shipped true",
        )

    if rules.target_total is not None and (
        not _is_int(rules.target_total) or rules.target_total < 0
    ):
        add(
            f"target_total must be a non-negative integer or null, got "
            f"{rules.target_total!r}",
            "set a non-negative integer with: edcfc.py rules set target_total "
            "<count>",
        )

    for key in ("own_fc_ads", "own_fc_chatter"):
        value = getattr(rules, key)
        mode = value.strip().lower() if isinstance(value, str) else None
        if mode not in OWN_FC_MODES:
            add(
                f"{key} must be \"exclusive\" or \"additional\", got "
                f"{value!r}",
                f"set the mode with: edcfc.py rules set {key} exclusive "
                "(or additional)",
            )

    if not isinstance(rules.target_overrides, list):
        add(
            "target_overrides must be a list of objects",
            "edit it with: edcfc.py rules target-add <pattern> <count>",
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
                    "give every override a non-empty pattern with: edcfc.py "
                    "rules target-add <pattern> <count>",
                )
            if not _is_int(count) or count < 0:
                add(
                    f"{where} count must be a non-negative integer, got "
                    f"{count!r}",
                    "use a non-negative integer with: edcfc.py rules "
                    "target-add <pattern> <count>",
                )

    if not isinstance(rules.visitor_plots, bool):
        add(
            f"visitor_plots must be a boolean, got {rules.visitor_plots!r}",
            "set true or false with: edcfc.py rules set visitor_plots true",
        )

    for error, fix in _theme_problems(rules.themes):
        add(error, fix)
    for error, fix in _plot_problems(rules.plots):
        add(error, fix)

    for key in LIST_KEYS:
        items = getattr(rules, key)
        if not isinstance(items, list):
            if key == "installed_services":
                add(
                    "installed_services must be a list of service tokens",
                    "replace it with: edcfc.py rules list-set installed_services "
                    f"<token> ... (valid service tokens: {_SERVICE_TOKEN_NAMES})",
                )
            else:
                add(
                    f"{key} must be a list of non-empty strings",
                    f"replace it with: edcfc.py rules list-set {key} <item> ...",
                )
            continue
        for index, item in enumerate(items):
            if not isinstance(item, str) or not item.strip():
                if key == "installed_services":
                    add(
                        f"installed_services[{index}] must be a non-empty "
                        f"service token string, got {item!r}; valid service "
                        f"tokens: {_SERVICE_TOKEN_NAMES}",
                        "edit the list with: edcfc.py rules list-set "
                        "installed_services <token> ... (valid service "
                        f"tokens: {_SERVICE_TOKEN_NAMES})",
                    )
                else:
                    add(
                        f"{key}[{index}] must be a non-empty string, got "
                        f"{item!r}",
                        f"edit the list with: edcfc.py rules list-set {key} "
                        "<item> ...",
                    )
                continue
            if (
                key == "installed_services"
                and item.strip().lower() not in SERVICE_TOKENS
            ):
                add(
                    f"installed_services[{index}] is not a service token, "
                    f"got {item!r}; valid service tokens: "
                    f"{_SERVICE_TOKEN_NAMES}",
                    "edit the list with: edcfc.py rules list-set "
                    "installed_services <token> ... (valid service tokens: "
                    f"{_SERVICE_TOKEN_NAMES})",
                )

    if not isinstance(rules.canon_as_reality, bool):
        add(
            f"canon_as_reality must be a boolean, got "
            f"{rules.canon_as_reality!r}",
            "set true or false with: edcfc.py rules set canon_as_reality true",
        )

    if not isinstance(rules.language, str) or not rules.language.strip():
        add(
            f"language must be a non-empty string, got {rules.language!r}",
            'set it with: edcfc.py rules set language "English"',
        )

    return errors


def _tag_problems(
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
        errors.append(
            (
                error,
                "set target_total with: edcfc.py rules set target_total "
                "<count>, or add an override with: edcfc.py rules target-add "
                "<pattern> <count>",
            )
        )
    return errors


def rules_problems(
    rules: Rules, tags: Sequence[str] = ()
) -> list[tuple[str, str]]:
    """Semantic validation of configured rules as ``(error, fix)`` pairs.

    Checks the scalar rules, target overrides, themes, plots, list fields and
    booleans. When ``tags`` is given, each tag without an effective target is
    reported too.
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
    for error, fix in _tag_problems(rules, tags):
        add(error, fix)
    return targets, errors


# ---------------------------------------------------------------------------
# Theme and plot balance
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
                "add a theme with: edcfc.py rules theme-add <name> "
                "--description <text> --count <n> (or --percent <p>)",
            )
        ]
    if not _is_int(phrase_total) or phrase_total < 0:
        return {}, [
            (
                f"phrase total must be a non-negative integer, got "
                f"{phrase_total!r}",
                "check the per-tag targets with: edcfc.py rules targets",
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
                "edcfc.py rules theme-edit <name> --count <n> "
                "(or --percent <p>)",
            )
        ]

    weight_sum = sum(weights, Fraction(0))
    if weight_sum <= 0:
        return {}, [
            (
                "theme weights sum to zero",
                "raise at least one theme's count with: edcfc.py rules "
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


def resolve_plot_balance(
    rules: Rules,
    tags: Sequence[str],
    targets: Mapping[str, int],
    phrase_total: int,
) -> tuple[dict[str, int], list[tuple[str, str]]]:
    """Resolve per-plot phrase quotas and check tag-scoped budgets.

    Plot quota is ``count`` for a count plot and
    ``floor(phrase_total * percent / 100)`` for a percent plot (mixed kinds
    are allowed). When ``visitor_plots`` is false, plot scopes may match only
    owner-side tags, an empty ``tags`` list means all owner-side tags (scope
    budget = their targets), and a pattern matching any visitor tag is an
    error. When ``visitor_plots`` is true, all tags are available and an empty
    ``tags`` list uses the whole phrase total as its scope budget. A
    tag-scoped plot's matching tags (case-insensitive ``fnmatchcase``) must
    exist and their effective targets must cover the quota. The sum of all
    plot quotas must not exceed ``phrase_total`` and, when ``visitor_plots``
    is false, must not exceed the owner-side scope budget (the sum of the
    owner-side tags' effective targets).
    """
    if not isinstance(rules.plots, list):
        return {}, _plot_problems(rules.plots)
    if not rules.plots:
        return {}, []
    if not _is_int(phrase_total) or phrase_total < 0:
        return {}, [
            (
                f"phrase total must be a non-negative integer, got "
                f"{phrase_total!r}",
                "check the per-tag targets with: edcfc.py rules targets",
            )
        ]

    problems = _plot_problems(rules.plots)
    if problems:
        return {}, problems

    quotas: dict[str, int] = {}
    for plot in rules.plots:
        if plot.count is not None:
            quotas[plot.name] = plot.count
        else:
            quotas[plot.name] = int(
                Fraction(phrase_total) * _exact(plot.percent) / 100
            )

    if rules.visitor_plots:
        scope_tags = list(tags)
    else:
        scope_tags = [tag for tag in tags if tag in OWNER_SIDE_TAGS]
    visitor_tags = [tag for tag in tags if tag in VISITOR_TAGS]

    errors: list[tuple[str, str]] = []
    for plot in rules.plots:
        quota = quotas[plot.name]
        if not plot.tags:
            if rules.visitor_plots:
                scope_budget = phrase_total
            else:
                scope_budget = sum(
                    targets.get(tag, 0) for tag in scope_tags
                )
        else:
            if not rules.visitor_plots and any(
                fnmatch.fnmatchcase(tag.lower(), pattern.lower())
                for tag in visitor_tags
                for pattern in plot.tags
            ):
                errors.append(
                    (
                        f"plot {plot.name!r} tag scope matches visitor "
                        "tag(s) but visitor_plots is false",
                        "set visitor_plots true (edcfc.py rules set "
                        "visitor_plots true) or scope the plot to "
                        "FleetCarrierOwner*/SocialSpaceChatter*OwnFC* tags",
                    )
                )
                continue
            matched = [
                tag
                for tag in scope_tags
                if any(
                    fnmatch.fnmatchcase(tag.lower(), pattern.lower())
                    for pattern in plot.tags
                )
            ]
            if not matched:
                errors.append(
                    (
                        f"plot {plot.name!r} tag scope matches no owned tag",
                        f"adjust the plot's tag patterns with: edcfc.py rules "
                        f"plot-edit {plot.name} --tag <pattern> "
                        "(or --all-tags)",
                    )
                )
                continue
            scope_budget = sum(targets.get(tag, 0) for tag in matched)
        if quota > scope_budget:
            errors.append(
                (
                    f"plot {plot.name!r} quota {quota} exceeds its scope "
                    f"budget {scope_budget}",
                    f"lower the plot quota or widen its tag scope with: "
                    f"edcfc.py rules plot-edit {plot.name} --count <n>",
                )
            )

    total_quota = sum(quotas.values())
    if total_quota > phrase_total:
        errors.append(
            (
                f"plot quotas sum to {total_quota}, more than the "
                f"{phrase_total} phrase line(s)",
                "reduce plot counts/percents with: edcfc.py rules plot-edit "
                "<name> --count <n> (or --percent <p>)",
            )
        )
    if not rules.visitor_plots:
        owner_side_budget = sum(
            targets.get(tag, 0) for tag in scope_tags
        )
        if total_quota > owner_side_budget:
            errors.append(
                (
                    f"plot quotas sum to {total_quota}, more than the "
                    f"{owner_side_budget} phrase line(s) of the owner-side "
                    "scope budget",
                    "reduce plot counts/percents with: edcfc.py rules "
                    "plot-edit <name> --count <n> (or --percent <p>), or "
                    "set visitor_plots true (edcfc.py rules set "
                    "visitor_plots true)",
                )
            )
    return quotas, errors
