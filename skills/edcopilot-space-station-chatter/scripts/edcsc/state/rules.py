"""The rules file: the skill's persistent state, as one JSON document.

The schema is exactly nine keys, in this order (pinned by
``assets/rules-example.json`` and ``tests/test_space_chatter/test_rules.py``):

``total_conversations`` (int | null), ``min_turns`` (int), ``max_turns``
(int), ``themes`` (ordered list of theme objects), ``tone``, ``banned_words``,
``lore_sources`` (lists of strings), ``canon_as_reality`` (bool), ``language``
(string).

A legacy document carrying the retired ``replace_shipped`` key still loads
(unknown keys are ignored) and drops the key on the next save.

Each theme object has keys in :data:`THEME_KEYS` order: ``name``,
``description``, ``lore``, ``count`` (int | null), ``percent`` (number |
null). A theme carries exactly one of count or percent.

:func:`load_rules` turns a missing file into defaults and a corrupt file into
a :class:`RulesError` whose message names the path and the problem — a raw
``JSONDecodeError`` never escapes to the caller. :func:`save_rules` writes
atomically (temp file in the same directory + ``os.replace``), UTF-8 without
BOM, in the schema's key order, with LF line endings.

:func:`resolve_targets` resolves the per-theme conversation targets from
fixed counts and percentage shares (floor + largest fractional remainder,
ties by declaration order), and :func:`rules_problems` performs the semantic
validation of a configured rules document (including target resolution).
"""

from __future__ import annotations

import json
import math
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

# The schema's key order; the single source of truth for stable ordering.
SCHEMA_KEYS = (
    "total_conversations",
    "min_turns",
    "max_turns",
    "themes",
    "tone",
    "banned_words",
    "lore_sources",
    "canon_as_reality",
    "language",
)

# The theme object's key order.
THEME_KEYS = ("name", "description", "lore", "count", "percent")

# The schema keys whose values are lists of strings persisted through
# ``rules list-set``.
LIST_KEYS = ("tone", "banned_words", "lore_sources")

# Tolerance for the percentage-share arithmetic in :func:`resolve_targets`.
_TOLERANCE = 1e-9


class RulesError(Exception):
    """Corrupt or unreadable rules state, diagnosed with the path at hand."""


def format_number(value: int | float) -> str:
    """A JSON number as compact display text (``60.0`` shows as ``60``)."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


@dataclass
class Theme:
    """One conversation theme: a name, description and count-or-percent."""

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
class Rules:
    """The rules document as Python values, with the defaults on creation."""

    total_conversations: int | None = None
    min_turns: int = 2
    max_turns: int = 6
    themes: list[Theme] = field(default_factory=list)
    tone: list[str] = field(default_factory=list)
    banned_words: list[str] = field(default_factory=list)
    lore_sources: list[str] = field(default_factory=list)
    canon_as_reality: bool = True
    language: str = "English"

    def to_dict(self) -> dict:
        """The schema's JSON object, keys in :data:`SCHEMA_KEYS` order."""
        return {
            "total_conversations": self.total_conversations,
            "min_turns": self.min_turns,
            "max_turns": self.max_turns,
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


def _load_themes(path: Path, value: object) -> list[Theme]:
    """Validate the ``themes`` list; every problem is a :class:`RulesError`.

    ``name`` and ``description`` are required strings; ``lore``, ``count``
    and ``percent`` are optional and default to ``""``, ``None`` and ``None``.
    Booleans are rejected wherever an integer or number is expected. Unknown
    keys inside a theme object are ignored, mirroring the top-level tolerance.
    """
    if not isinstance(value, list):
        raise RulesError(
            f"corrupt rules file {path}: themes must be a list of objects, "
            f"got {value!r}"
        )
    themes: list[Theme] = []
    for index, entry in enumerate(value):
        where = f"themes[{index}]"
        if not isinstance(entry, dict):
            raise RulesError(
                f"corrupt rules file {path}: {where} must be an object with "
                f"name, description, lore, count and percent, got {entry!r}"
            )
        name = entry.get("name")
        if not isinstance(name, str):
            raise RulesError(
                f"corrupt rules file {path}: {where} name must be a string, "
                f"got {name!r}"
            )
        description = entry.get("description")
        if not isinstance(description, str):
            raise RulesError(
                f"corrupt rules file {path}: {where} description must be a "
                f"string, got {description!r}"
            )
        lore = entry.get("lore", "")
        if not isinstance(lore, str):
            raise RulesError(
                f"corrupt rules file {path}: {where} lore must be a string, "
                f"got {lore!r}"
            )
        count = entry.get("count", None)
        if count is not None and not _is_int(count):
            raise RulesError(
                f"corrupt rules file {path}: {where} count must be an "
                f"integer or null, got {count!r}"
            )
        percent = entry.get("percent", None)
        if percent is not None and not _is_number(percent):
            raise RulesError(
                f"corrupt rules file {path}: {where} percent must be a "
                f"number or null, got {percent!r}"
            )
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


def load_rules(path: Path) -> Rules:
    """The rules at ``path``: defaults when missing, :class:`RulesError` when corrupt.

    A missing file is the normal first-run state, so it yields defaults.
    Anything unreadable or structurally wrong raises :class:`RulesError`
    naming the path and the problem — the CLI turns that into a stderr
    diagnosis and exit 1, never a traceback. The read is ``utf-8-sig`` so a
    BOM'd state file loads instead of being diagnosed as corrupt.
    """
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return Rules()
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

    rules = Rules()
    for key, value in data.items():
        if key == "total_conversations":
            if value is not None and not _is_int(value):
                raise RulesError(
                    f"corrupt rules file {path}: total_conversations must be "
                    f"an integer or null, got {value!r}"
                )
            rules.total_conversations = value
        elif key == "min_turns":
            if not _is_int(value):
                raise RulesError(
                    f"corrupt rules file {path}: min_turns must be an "
                    f"integer, got {value!r}"
                )
            rules.min_turns = value
        elif key == "max_turns":
            if not _is_int(value):
                raise RulesError(
                    f"corrupt rules file {path}: max_turns must be an "
                    f"integer, got {value!r}"
                )
            rules.max_turns = value
        elif key == "themes":
            rules.themes = _load_themes(path, value)
        elif key in LIST_KEYS:
            if not isinstance(value, list) or not all(
                isinstance(item, str) for item in value
            ):
                raise RulesError(
                    f"corrupt rules file {path}: {key} must be a list of "
                    f"strings, got {value!r}"
                )
            setattr(rules, key, list(value))
        elif key == "canon_as_reality":
            if not isinstance(value, bool):
                raise RulesError(
                    f"corrupt rules file {path}: canon_as_reality must be a "
                    f"boolean, got {value!r}"
                )
            rules.canon_as_reality = value
        elif key == "language":
            if not isinstance(value, str):
                raise RulesError(
                    f"corrupt rules file {path}: language must be a string, "
                    f"got {value!r}"
                )
            rules.language = value
        # Unknown keys are ignored: a forward-compatible file stays readable.
    return rules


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
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(rules.to_dict(), handle, indent=2, ensure_ascii=False)
            handle.write("\n")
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


def _total_errors(total: object) -> list[tuple[str, str]]:
    """Diagnosis for ``total_conversations`` when it is not a positive int."""
    if total is None:
        return [
            (
                "total_conversations is not set",
                "set it with: edcsc rules set total_conversations <count>",
            )
        ]
    if not _is_int(total) or total <= 0:
        return [
            (
                f"total_conversations must be a positive integer, got {total!r}",
                "set a positive integer with: "
                "edcsc rules set total_conversations <count>",
            )
        ]
    return []


def _theme_label(theme: Theme, index: int) -> str:
    """A stable label for a theme in diagnosis messages."""
    if isinstance(theme.name, str) and theme.name.strip():
        return theme.name
    return f"themes[{index}]"


def _theme_errors(rules: Rules) -> list[tuple[str, str]]:
    """Diagnosis for the theme list's names and count/percent amounts."""
    if not rules.themes:
        return [
            (
                "no themes are configured",
                "add a theme with: edcsc rules theme-add <name> "
                "--description <text> --count <n>",
            )
        ]

    errors: list[tuple[str, str]] = []
    seen: dict[str, int] = {}
    for index, theme in enumerate(rules.themes):
        where = f"themes[{index}]"
        label = _theme_label(theme, index)
        if not isinstance(theme.name, str) or not theme.name.strip():
            errors.append(
                (
                    f"{where} name must be a non-empty string, got "
                    f"{theme.name!r}",
                    "give every theme a non-empty unique name with: "
                    "edcsc rules theme-add <name> --description <text> "
                    "--count <n>",
                )
            )
        else:
            key = theme.name.strip().lower()
            if key in seen:
                errors.append(
                    (
                        f"duplicate theme name {theme.name!r} "
                        f"(already declared at themes[{seen[key]}])",
                        "theme names must be unique (case-insensitive); "
                        "rename or remove one with: "
                        "edcsc rules theme-remove <name>",
                    )
                )
            else:
                seen[key] = index

        count_set = theme.count is not None
        percent_set = theme.percent is not None
        if count_set and percent_set:
            errors.append(
                (
                    f"{where} ({label}) sets both count and percent",
                    "keep exactly one of count or percent; switch with: "
                    f"edcsc rules theme-edit {label} --count <n> "
                    "(or --percent <p>)",
                )
            )
        elif not count_set and not percent_set:
            errors.append(
                (
                    f"{where} ({label}) sets neither count nor percent",
                    "set exactly one with: "
                    f"edcsc rules theme-edit {label} --count <n> "
                    "(or --percent <p>)",
                )
            )
        elif count_set:
            if not _is_int(theme.count) or theme.count < 0:
                errors.append(
                    (
                        f"{where} ({label}) count must be a non-negative "
                        f"integer, got {theme.count!r}",
                        "set a non-negative integer count with: "
                        f"edcsc rules theme-edit {label} --count <n>",
                    )
                )
        else:
            if not _is_number(theme.percent) or not (
                0 < theme.percent <= 100
            ):
                errors.append(
                    (
                        f"{where} ({label}) percent must be a number greater "
                        f"than 0 and at most 100, got {theme.percent!r}",
                        "set a percent between 0 and 100 (exclusive of 0) "
                        f"with: edcsc rules theme-edit {label} --percent <p>",
                    )
                )
    return errors


def resolve_targets(rules: Rules) -> tuple[dict[str, int], list[tuple[str, str]]]:
    """Resolve per-theme conversation targets and diagnose an invalid plan.

    Fixed counts take their number; percent themes take
    ``total_conversations * percent / 100`` floored, and the remaining slots
    are distributed one each by largest fractional remainder (ties by
    declaration order). The plan is valid only when the fixed counts plus the
    exact percentage shares equal ``total_conversations`` (tolerance 1e-9) and
    the allocation is exact (leftover 0).

    Returns ``(targets, errors)`` where ``errors`` is a list of
    ``(error, fix)`` pairs. When the plan is invalid, ``targets`` is empty.
    """
    errors: list[tuple[str, str]] = []
    errors.extend(_total_errors(rules.total_conversations))
    errors.extend(_theme_errors(rules))
    if errors:
        return {}, errors

    total = rules.total_conversations
    assert isinstance(total, int), "validated above"

    fixed_count = sum(
        theme.count for theme in rules.themes if theme.count is not None
    )
    percent_total = sum(
        theme.percent for theme in rules.themes if theme.percent is not None
    )
    exact_share = total * percent_total / 100.0
    allocated = fixed_count + exact_share
    difference = allocated - total

    if abs(difference) > _TOLERANCE:
        if difference < 0:
            unallocated = total - allocated
            errors.append(
                (
                    f"targets leave {format_number(unallocated)} "
                    f"conversation(s) unallocated: {total} total, fixed "
                    f"counts {fixed_count}, percent shares "
                    f"{format_number(percent_total)}% "
                    f"(= {format_number(exact_share)})",
                    f"adjust counts/percents or total_conversations so the "
                    f"plan adds up to exactly {total}",
                )
            )
        else:
            errors.append(
                (
                    f"targets are over-allocated by "
                    f"{format_number(difference)}: {total} total, fixed "
                    f"counts {fixed_count}, percent shares "
                    f"{format_number(percent_total)}% "
                    f"(= {format_number(exact_share)})",
                    f"reduce counts/percents or raise total_conversations so "
                    f"the plan adds up to exactly {total}",
                )
            )
        return {}, errors

    floors: dict[int, int] = {}
    remainders: list[tuple[float, int]] = []
    for index, theme in enumerate(rules.themes):
        if theme.percent is None:
            continue
        raw = total * theme.percent / 100.0
        floor = math.floor(raw)
        floors[index] = floor
        remainders.append((raw - floor, index))

    leftover = total - fixed_count - sum(floors.values())
    if leftover < 0 or leftover > len(remainders):
        errors.append(
            (
                "target allocation could not distribute the remaining slots "
                f"exactly (leftover {leftover} across "
                f"{len(remainders)} percent theme(s))",
                "adjust counts/percents or total_conversations so the plan "
                "adds up exactly",
            )
        )
        return {}, errors

    # Largest fractional remainder first; ties keep declaration order.
    order = sorted(remainders, key=lambda item: (-item[0], item[1]))
    for position in range(leftover):
        _, index = order[position]
        floors[index] += 1

    targets: dict[str, int] = {}
    for index, theme in enumerate(rules.themes):
        if theme.count is not None:
            targets[theme.name] = theme.count
        else:
            targets[theme.name] = floors[index]

    if sum(targets.values()) != total:
        errors.append(
            (
                f"target allocation does not sum to total_conversations: got "
                f"{sum(targets.values())}, expected {total}",
                "adjust counts/percents or total_conversations so the plan "
                "adds up exactly",
            )
        )
        return {}, errors

    return targets, errors


# ---------------------------------------------------------------------------
# Full rules validation
# ---------------------------------------------------------------------------


def rules_problems(rules: Rules) -> list[tuple[str, str]]:
    """Semantic validation of configured rules as ``(error, fix)`` pairs.

    Checks the scalar rules (total, turn bounds, language, list fields,
    booleans), the themes (non-empty, unique case-insensitive names, non-empty
    name/description, exactly one valid count or percent) and exact target
    resolution. Target-related messages are included once (no duplicates).
    """
    errors: list[tuple[str, str]] = []
    seen_errors: set[str] = set()

    def add(error: str, fix: str) -> None:
        if error in seen_errors:
            return
        seen_errors.add(error)
        errors.append((error, fix))

    for error, fix in _total_errors(rules.total_conversations):
        add(error, fix)

    min_valid = _is_int(rules.min_turns) and rules.min_turns >= 1
    max_valid = _is_int(rules.max_turns) and rules.max_turns >= 1
    if not min_valid:
        add(
            f"min_turns must be an integer of at least 1, got "
            f"{rules.min_turns!r}",
            "set a positive minimum with: edcsc rules set min_turns <n>",
        )
    if not max_valid:
        add(
            f"max_turns must be an integer of at least 1, got "
            f"{rules.max_turns!r}",
            "set a positive maximum with: edcsc rules set max_turns <n>",
        )
    if min_valid and max_valid and rules.min_turns > rules.max_turns:
        add(
            f"min_turns ({rules.min_turns}) must not exceed max_turns "
            f"({rules.max_turns})",
            "raise max_turns or lower min_turns with: "
            "edcsc rules set max_turns <n>",
        )

    if not isinstance(rules.language, str) or not rules.language.strip():
        add(
            "language must be a non-empty string",
            'set it with: edcsc rules set language "English"',
        )

    for key in LIST_KEYS:
        items = getattr(rules, key)
        if not isinstance(items, list):
            add(
                f"{key} must be a list of non-empty strings",
                f"replace it with: edcsc rules list-set {key} <item> ...",
            )
            continue
        for index, item in enumerate(items):
            if not isinstance(item, str) or not item.strip():
                add(
                    f"{key}[{index}] must be a non-empty string, got {item!r}",
                    f"edit the list with: edcsc rules list-set {key} <item> ...",
                )

    if not isinstance(rules.canon_as_reality, bool):
        add(
            "canon_as_reality must be a boolean",
            "set true or false with: edcsc rules set canon_as_reality true",
        )

    # Theme names/amounts and empty-themes checks come from resolve_targets;
    # only the description text (not needed for target arithmetic) is added
    # here. The dedupe set keeps target-related messages from appearing twice.
    for index, theme in enumerate(rules.themes):
        label = _theme_label(theme, index)
        if not isinstance(theme.description, str) or not theme.description.strip():
            add(
                f"theme {label!r} description must be a non-empty string",
                f"set it with: edcsc rules theme-edit {label} "
                "--description <text>",
            )

    _, target_errors = resolve_targets(rules)
    for error, fix in target_errors:
        add(error, fix)

    return errors
