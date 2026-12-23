"""The rules file: the skill's persistent state, as one JSON document.

The schema is exactly eight keys, in this order (pinned by
``assets/rules-example.json`` and ``tests/test_canned_phrases/test_rules.py``):

``target_total`` (int | null), ``target_overrides`` (ordered list of
``{"pattern": str, "count": int}`` objects), ``include_original`` (bool),
``themes``, ``references``, ``lore``, ``filters`` (lists of strings),
``content_limits`` (string).

:func:`load_rules` turns a missing file into defaults and a corrupt file into
a :class:`RulesError` whose message names the path and the parse error — a
raw ``JSONDecodeError`` never escapes to the caller. :func:`save_rules`
writes atomically (temp file in the same directory + ``os.replace``), UTF-8
without BOM, in the schema's key order, with LF line endings.

A file written before ``target_overrides`` existed loads with the empty list
and behaves exactly as it did: :meth:`Rules.effective_target` then answers
``target_total`` for every tag. A file written before 1.1.0 may carry a
``managed_tags``, ``pools``, or ``pool_provenance`` key; none of those is a
schema key anymore (scoping is intrinsic — a tag is tracked iff the custom
file carries ``@Associate:`` lines for it — and the custom-token variety
mechanism is descoped), so those keys load through the unknown-key tolerance
and drop out on the next save. No migration code.
"""

from __future__ import annotations

import fnmatch
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

# The schema's key order; the single source of truth for stable ordering.
SCHEMA_KEYS = (
    "target_total",
    "target_overrides",
    "include_original",
    "themes",
    "references",
    "lore",
    "filters",
    "content_limits",
)

# The schema keys whose values are lists of strings.
LIST_KEYS = ("themes", "references", "lore", "filters")


class RulesError(Exception):
    """Corrupt or unreadable rules state, diagnosed with the path at hand."""


@dataclass
class Rules:
    """The rules document as Python values, with the defaults on creation."""

    target_total: int | None = None
    target_overrides: list[dict] = field(default_factory=list)
    include_original: bool = True
    themes: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    lore: list[str] = field(default_factory=list)
    filters: list[str] = field(default_factory=list)
    content_limits: str = ""

    def _resolve(self, tag: str) -> tuple[int | None, str | None]:
        """The count in force for ``tag``, and the pattern that supplied it.

        THE single source of truth for per-tag target counts: the validator's
        count check and any future top-up logic both ask here, so there is
        exactly one place where "how many phrases does this tag want?" is
        answered.

        :data:`target_overrides` is scanned in order — the list's order IS the
        precedence — and the first pattern that case-insensitively globs the
        tag name supplies the count. With no match, ``target_total`` does.
        Case-insensitivity is deterministic cross-platform: both sides are
        lowercased and compared with :func:`fnmatch.fnmatchcase`, never
        ``fnmatch.fnmatch`` (whose ``os.path.normcase`` differs by platform).
        """
        lowered = tag.lower()
        for override in self.target_overrides:
            pattern = override.get("pattern", "")
            if fnmatch.fnmatchcase(lowered, pattern.lower()):
                return override.get("count"), pattern
        return self.target_total, None

    def effective_target(self, tag: str) -> int | None:
        """The count in force for ``tag``: the first matching override, else
        ``target_total``, else None (nothing to check)."""
        return self._resolve(tag)[0]

    def matched_override(self, tag: str) -> str | None:
        """The pattern that supplied ``tag``'s count, or None when no
        override matched (the count then comes from ``target_total``)."""
        return self._resolve(tag)[1]

    def to_dict(self) -> dict:
        """The schema's JSON object, keys in :data:`SCHEMA_KEYS` order."""
        return {
            "target_total": self.target_total,
            "target_overrides": [
                {"pattern": override["pattern"], "count": override["count"]}
                for override in self.target_overrides
            ],
            "include_original": self.include_original,
            "themes": list(self.themes),
            "references": list(self.references),
            "lore": list(self.lore),
            "filters": list(self.filters),
            "content_limits": self.content_limits,
        }


def _load_target_overrides(path: Path, value: list) -> list[dict]:
    """Validate the ``target_overrides`` list; every problem is a :class:`RulesError`.

    Each entry must be an object carrying a non-empty-string ``pattern`` and a
    non-negative-int ``count`` (bools are not counts here, exactly as for
    ``target_total``). Extra keys in an entry are ignored — the same
    forward-compatible tolerance the top level has. The order of the returned
    list is the order of the document: it IS the precedence.
    """
    overrides: list[dict] = []
    for index, entry in enumerate(value):
        where = f"target_overrides[{index}]"
        if not isinstance(entry, dict):
            raise RulesError(
                f"corrupt rules file {path}: {where} must be an object with a "
                f'"pattern" string and a "count" integer, got {entry!r}'
            )
        pattern = entry.get("pattern")
        if not isinstance(pattern, str) or not pattern.strip():
            raise RulesError(
                f"corrupt rules file {path}: {where} pattern must be a "
                f"non-empty string, got {pattern!r}"
            )
        count = entry.get("count")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise RulesError(
                f"corrupt rules file {path}: {where} count must be a "
                f"non-negative integer, got {count!r}"
            )
        overrides.append({"pattern": pattern, "count": count})
    return overrides


def load_rules(path: Path) -> Rules:
    """The rules at ``path``: defaults when missing, :class:`RulesError` when corrupt.

    A missing file is the normal first-run state, so it yields defaults
    (``target_total=None``, ``target_overrides=[]``, ``include_original=True``,
    empty collections).
    Anything unreadable or structurally wrong raises :class:`RulesError`
    naming the path and the problem — the CLI turns that into a stderr
    diagnosis and exit 1, never a traceback. The read is ``utf-8-sig``
    (F-4 ruling: tolerant everywhere), so a BOM'd state file loads instead
    of being diagnosed as corrupt.
    """
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return Rules()
    except OSError as exc:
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
        if key == "target_total":
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int)
            ):
                raise RulesError(
                    f"corrupt rules file {path}: target_total must be an "
                    f"integer or null, got {value!r}"
                )
            rules.target_total = value
        elif key == "target_overrides":
            if not isinstance(value, list):
                raise RulesError(
                    f"corrupt rules file {path}: target_overrides must be a "
                    f"list of objects, got {value!r}"
                )
            rules.target_overrides = _load_target_overrides(path, value)
        elif key == "include_original":
            if not isinstance(value, bool):
                raise RulesError(
                    f"corrupt rules file {path}: include_original must be a "
                    f"boolean, got {value!r}"
                )
            rules.include_original = value
        elif key in LIST_KEYS:
            if not isinstance(value, list) or not all(
                isinstance(item, str) for item in value
            ):
                raise RulesError(
                    f"corrupt rules file {path}: {key} must be a list of "
                    f"strings, got {value!r}"
                )
            setattr(rules, key, list(value))
        elif key == "content_limits":
            if not isinstance(value, str):
                raise RulesError(
                    f"corrupt rules file {path}: content_limits must be a "
                    f"string, got {value!r}"
                )
            rules.content_limits = value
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
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(rules.to_dict(), handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(tmp, path)
