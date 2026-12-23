"""Coverage diff: which scanned fixed phrases the custom file doesn't cover yet.

Pure functions over paths and strings, stdlib only. EDCoPilot's custom file
associates an exact game-text key with a replacement block via
``@Associate:<tag>=<exact game text>`` lines; the scan CLI diffs the journal's
fixed npc phrases against those keys (exact literal match, per the wiki — no
wildcards, no tokens, no fuzzy matching).
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

# The custom-file association line: @Associate:<tag>=<exact game text>.
_ASSOCIATE_PREFIX = "@Associate:"


def associate_keys(custom_file: Path) -> set[str]:
    """Every ``@Associate:<tag>=<key>`` value in the custom file, stripped.

    A missing file (first run — Review Focus #2) yields the empty set, never
    raises: coverage is empty and every scanned fixed phrase is new. Lines that
    are not association lines (no ``@Associate:`` prefix, or no ``=`` to split
    on) are ignored; structural checking of the file belongs to ``edcph
    validate`` (Task 6). The read is ``utf-8-sig`` (F-4 ruling: tolerant
    everywhere), so a BOM'd custom file still yields its first key.
    """
    keys: set[str] = set()
    try:
        text = custom_file.read_text(encoding="utf-8-sig")
    except OSError:
        return keys
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith(_ASSOCIATE_PREFIX):
            continue
        _, separator, value = line.partition("=")
        if separator:
            keys.add(value.strip())
    return keys


def uncovered(texts: Iterable[str], covered: set[str]) -> list[str]:
    """The distinct texts not exactly in ``covered``, comparing stripped strings.

    Returns the stripped texts in first-seen order. ``covered`` holds the
    stripped :func:`associate_keys` values, so the comparison is stripped on
    both sides.
    """
    result: list[str] = []
    seen: set[str] = set()
    for text in texts:
        stripped = text.strip()
        if stripped in covered or stripped in seen:
            continue
        seen.add(stripped)
        result.append(stripped)
    return result
