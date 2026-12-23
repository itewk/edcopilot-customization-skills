"""Journal scanner core: extraction and fixed/templated classification.

Pure functions over paths and strings: nothing here imports
:mod:`edcph.common.config` — the CLI layer resolves the journal directory
and passes it in. Stdlib only (``json``, ``re``, ``pathlib``).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

# Real-world journal names look like Journal.2026-12-18T093829.010000.010100.log.
JOURNAL_GLOB = "Journal.*.log"

# The two halves of the classification rule: a maximal run of ASCII digits,
# and a comma-separated number (thousands grouping).
_DIGITS = re.compile(r"[0-9]+")
_COMMA_NUMBER = re.compile(r"[0-9]{1,3}(?:,[0-9]{3})+")
_WHITESPACE = re.compile(r"\s+")

SAMPLE_LIMIT = 5

# Ruling (2026-12-21): the channel-join notification is the ONLY behind-the-
# scenes mechanical message on the npc channel — localization key
# ``COMMS_entered`` (raw ``Message`` ``$COMMS_entered:#name=...;`` ->
# "Entered Channel: X"). It is not NPC speech, so the scanner drops it. Every
# other ``channel=npc`` text is a valid NPC talking to the Commander —
# including station mechanics (``$STATION_docking_*``) and relations chatter
# (``$DockingChatter_*``) — and is kept. Do not widen this set without a new
# ruling.
_CHANNEL_JOIN_KEY = "COMMS_entered"


def _safe_mtime(path: Path) -> float:
    """The file's mtime for sorting; a stat() failure counts as oldest (0.0).

    Added for the scan CLI's report (ruling 1): EDCoPilot rotates journals
    while the game runs, so a file can vanish between the glob and the sort;
    that must not kill the scan.
    """
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def find_journal_files(journal_dir: Path) -> list[Path]:
    """The ``Journal.*.log`` files in ``journal_dir``, oldest mtime first.

    A missing or unreadable directory simply yields no files; ties in mtime
    break by file name so the order is deterministic. Two filters were added
    for the scan CLI's report (ruling 1): entries that are not files (a
    directory whose name matches the glob) are excluded, and a file that
    vanishes before its stat() sorts as oldest rather than raising.
    """
    files = [path for path in journal_dir.glob(JOURNAL_GLOB) if path.is_file()]
    return sorted(files, key=lambda path: (_safe_mtime(path), path.name))


def _iter_receive_text_events(files: Iterable[Path]) -> Iterator[dict]:
    """Yield every ``ReceiveText`` event dict across ``files``.

    Each journal line is one JSON object; malformed lines and non-object lines
    are skipped silently, and events of other types are ignored. Shared by
    :func:`iter_npc_texts` and :func:`channel_counts` so both see exactly the
    same events.
    """
    for path in files:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(event, dict):
                    continue
                if event.get("event") != "ReceiveText":
                    continue
                yield event


def iter_npc_texts(files: Iterable[Path]) -> Iterator[str]:
    """Yield the spoken text of every ``ReceiveText`` event on the npc channel.

    The spoken text is ``Message_Localised`` when present and non-empty, else
    ``Message``. Only the exact, case-sensitive channel ``"npc"`` counts;
    other channels (wing, starsystem, player, local) are ignored here — use
    :func:`channel_counts` to see what they carry.

    The channel-join notification (localization key ``COMMS_entered``) is a
    behind-the-scenes mechanical message, not NPC speech, and is excluded
    (ruling, 2026-12-21 — see :data:`_CHANNEL_JOIN_KEY`). The exclusion keys
    on the raw ``Message`` key, so it is locale-independent; every other
    npc text is a valid NPC line and is kept.
    """
    for event in _iter_receive_text_events(files):
        if event.get("Channel") != "npc":
            continue
        if event.get("Message", "").startswith("$" + _CHANNEL_JOIN_KEY):
            continue
        text = event.get("Message_Localised") or event.get("Message", "")
        yield text


def channel_counts(files: Iterable[Path]) -> dict[str, int]:
    """Count the ``Channel`` field of every ``ReceiveText`` event in ``files``.

    Added for the scan CLI's report (ruling 1). Keys are the exact,
    case-sensitive channel values observed (npc, wing, starsystem, player,
    local, ...); a missing or empty ``Channel`` counts under ``"<missing>"``.
    Malformed JSON lines are skipped silently, consistent with
    :func:`iter_npc_texts`.
    """
    counts: dict[str, int] = {}
    for event in _iter_receive_text_events(files):
        channel = event.get("Channel") or "<missing>"
        counts[channel] = counts.get(channel, 0) + 1
    return counts


def classify(text: str) -> str:
    """Classify one distinct text as ``"templated"`` or ``"fixed"``.

    Classification rule (pinned — Tasks 4-8 must match): a distinct text is
    ``"templated"`` iff it contains a maximal digit run OR a comma-separated
    number (e.g. ``389,000``); everything else is ``"fixed"``. Shape grouping
    is report-only and never feeds this decision.
    """
    if _DIGITS.search(text) or _COMMA_NUMBER.search(text):
        return "templated"
    return "fixed"


def shape(text: str) -> str:
    """Normalise a text for family grouping: every maximal run of ``[0-9]``
    becomes a single ``#``, and whitespace runs collapse to one space.

    Used only to group templated families in the report — never to match or
    override text.
    """
    return _WHITESPACE.sub(" ", _DIGITS.sub("#", text))


def distinct_texts(texts: Iterable[str]) -> dict[str, int]:
    """Map each distinct text to its occurrence count."""
    return dict(Counter(texts))


def templated_families(texts: Iterable[str]) -> list[dict]:
    """Group the templated texts by :func:`shape`, fixed texts excluded.

    Each family is ``{"shape": str, "occurrences": int, "expansions": int,
    "samples": list[str]}``: ``occurrences`` counts every occurrence of the
    family's texts, ``expansions`` counts the distinct texts, and ``samples``
    holds up to :data:`SAMPLE_LIMIT` distinct texts in first-seen order.
    Families come back in first-seen order.
    """
    families: dict[str, dict] = {}
    seen: dict[str, set[str]] = {}
    for text in texts:
        if classify(text) != "templated":
            continue
        key = shape(text)
        family = families.get(key)
        if family is None:
            family = {
                "shape": key,
                "occurrences": 0,
                "expansions": 0,
                "samples": [],
            }
            families[key] = family
            seen[key] = set()
        family["occurrences"] += 1
        if text not in seen[key]:
            seen[key].add(text)
            family["expansions"] += 1
            if len(family["samples"]) < SAMPLE_LIMIT:
                family["samples"].append(text)
    return list(families.values())
