"""Hermetic tests for the journal scanner core.

Every test writes synthetic ``Journal.*.log`` files under ``tmp_path`` — no
real EDCoPilot folders, no network. The classification rule pinned on
``edcph.scan.journal.classify`` (a text is templated iff it contains a
maximal digit run or a comma-separated number) is verified from both sides:
digit-bearing texts classify templated, plain texts classify fixed.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from edcph.scan.journal import (
    channel_counts,
    classify,
    distinct_texts,
    find_journal_files,
    iter_npc_texts,
    shape,
    templated_families,
)

JOURNAL_NAME = "Journal.2026-01-01T000000.01.log"


def write_journal(tmp_path, lines, name=JOURNAL_NAME):
    """Write a synthetic journal file holding one JSON object per line."""
    path = tmp_path / name
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def npc_line(message, localised=None, channel="npc"):
    """One ``ReceiveText`` journal line as JSON."""
    event = {
        "timestamp": "2026-01-01T00:00:00Z",
        "event": "ReceiveText",
        "Channel": channel,
    }
    if message is not None:
        event["Message"] = message
    if localised is not None:
        event["Message_Localised"] = localised
    return json.dumps(event)


def test_iter_npc_texts_yields_localised_text(tmp_path):
    """Message_Localised wins over Message when present and non-empty."""
    path = write_journal(
        tmp_path,
        [npc_line("Raw NPC message", localised="Localised greeting")],
    )
    assert list(iter_npc_texts([path])) == ["Localised greeting"]


def test_iter_npc_texts_falls_back_to_message(tmp_path):
    """No Message_Localised (or an empty one) means Message is the text."""
    path = write_journal(
        tmp_path,
        [
            npc_line("Raw message"),
            npc_line("Raw message", localised=""),
        ],
    )
    assert list(iter_npc_texts([path])) == ["Raw message", "Raw message"]


def test_iter_npc_texts_skips_non_npc_channels(tmp_path):
    """Only the exact, case-sensitive npc channel counts."""
    other_event = json.dumps(
        {"timestamp": "2026-01-01T00:00:00Z", "event": "StartUp"}
    )
    path = write_journal(
        tmp_path,
        [
            npc_line("wing text", channel="wing"),
            npc_line("starsystem text", channel="starsystem"),
            npc_line("player text", channel="player"),
            npc_line("local text", channel="local"),
            npc_line("upper-case channel", channel="NPC"),
            other_event,  # a well-formed event of another type is skipped too
            npc_line("npc text"),
        ],
    )
    assert list(iter_npc_texts([path])) == ["npc text"]


def test_iter_npc_texts_skips_malformed_lines(tmp_path):
    """Bad JSON lines are skipped silently; parsing never crashes."""
    path = write_journal(
        tmp_path,
        [
            "this is not JSON",
            '{"timestamp": "2026-01-01T00:00:00Z", "event": "Receive'
            'Text", "Channel": "npc", "Message": "truncated',
            "",
            json.dumps(["not", "an", "object"]),
            npc_line("good text"),
        ],
    )
    assert list(iter_npc_texts([path])) == ["good text"]


def test_iter_npc_texts_empty_dir(tmp_path):
    """No journal files — and no journal directory at all — yield nothing."""
    assert find_journal_files(tmp_path) == []
    assert list(iter_npc_texts(find_journal_files(tmp_path))) == []
    missing = tmp_path / "no-such-dir"
    assert find_journal_files(missing) == []


def test_iter_npc_texts_excludes_only_channel_join_notifications(tmp_path):
    """Ruling: only ``COMMS_entered`` is a behind-the-scenes mechanical message.

    The channel-join notification (``$COMMS_entered`` -> "Entered Channel: X")
    is the sole exclusion. Every other ``channel=npc`` text is a valid NPC
    speaking to the Commander and must be kept — including station mechanics
    (``$STATION_docking_granted``) and relations chatter
    (``$DockingChatter_Cordial``), which are *not* excluded. The filter keys
    on the raw ``Message`` localization key, not the localised text.
    """
    path = write_journal(
        tmp_path,
        [
            npc_line(
                "$COMMS_entered:#name=HIP 97950;",
                localised="Entered Channel: HIP 97950",
            ),
            npc_line("$STATION_docking_granted", localised="Docking request granted."),
            npc_line("$DockingChatter_Cordial", localised="Welcome back, Commander."),
            npc_line("$Pirate_OnStartScanCargo", localised="Carrying anything nice?"),
            npc_line("Plain NPC dialogue, no localization key"),
        ],
    )
    assert list(iter_npc_texts([path])) == [
        "Docking request granted.",
        "Welcome back, Commander.",
        "Carrying anything nice?",
        "Plain NPC dialogue, no localization key",
    ]


def test_classify_flags_digit_runs():
    assert classify("Entered Channel: HIP 25183") == "templated"
    assert classify("Approaching station 5") == "templated"


def test_classify_flags_comma_numbers():
    assert classify("389,000 Cr") == "templated"
    assert classify("Balance: 1,234,567") == "templated"


def test_classify_fixed_for_plain_text():
    """A comma alone is not a number: plain text stays fixed."""
    assert classify("Docking request granted.") == "fixed"
    assert classify("Welcome back, Commander") == "fixed"


def test_single_expansion_templated_family():
    """Review Focus #7: one expansion is still a templated family."""
    families = templated_families(["Entering HIP 25183 system"])
    assert families == [
        {
            "shape": "Entering HIP # system",
            "occurrences": 1,
            "expansions": 1,
            "samples": ["Entering HIP 25183 system"],
        }
    ]
    # Fixed texts never form a family.
    assert templated_families(["Docking request granted."]) == []


def test_shape_collapses_digit_runs():
    assert shape("HIP 25183") == "HIP #"
    assert shape("HIP 93456") == "HIP #"
    assert shape("HIP 25183") == shape("HIP 93456")
    assert shape("LP 932-12") == "LP #-#"
    assert shape("LP 932-12") != shape("HIP 25183")
    # Whitespace runs collapse to a single space.
    assert shape("HIP  25183") == "HIP #"


def test_templated_families_groups_by_shape():
    texts = [
        "Entered Channel: HIP 25183",
        "Entered Channel: HIP 25183",  # repeat: occurrences > expansions
        "Entered Channel: HIP 93456",
        "Entered Channel: LP 932-12",
        "Docking request granted.",  # fixed: excluded
    ]
    families = templated_families(texts)
    assert families == [
        {
            # "HIP 25183" twice + "HIP 93456" once: 3 occurrences, 2 distinct.
            "shape": "Entered Channel: HIP #",
            "occurrences": 3,
            "expansions": 2,
            "samples": ["Entered Channel: HIP 25183", "Entered Channel: HIP 93456"],
        },
        {
            "shape": "Entered Channel: LP #-#",
            "occurrences": 1,
            "expansions": 1,
            "samples": ["Entered Channel: LP 932-12"],
        },
    ]

    # Samples cap at 5 distinct texts per family.
    many = [f"Entering HIP {n} system" for n in range(7)]
    (capped,) = templated_families(many)
    assert capped["shape"] == "Entering HIP # system"
    assert capped["occurrences"] == 7
    assert capped["expansions"] == 7
    assert capped["samples"] == [f"Entering HIP {n} system" for n in range(5)]


def test_distinct_texts_counts():
    texts = ["greeting", "farewell", "greeting", "count", "greeting"]
    assert distinct_texts(texts) == {"greeting": 3, "farewell": 1, "count": 1}
    assert distinct_texts([]) == {}


def test_find_journal_files_sorted(tmp_path):
    """Journals come back sorted by mtime, not by name."""
    first = write_journal(tmp_path, [], name="Journal.2026-01-01T000000.01.log")
    second = write_journal(tmp_path, [], name="Journal.2026-01-02T000000.01.log")
    third = write_journal(tmp_path, [], name="Journal.2026-01-03T000000.01.log")
    os.utime(first, (1000, 300))  # newest mtime
    os.utime(second, (1000, 100))  # oldest mtime
    os.utime(third, (1000, 200))  # middle mtime
    # Non-matching files are ignored.
    (tmp_path / "not-a-journal.log").write_text("x", encoding="utf-8")
    (tmp_path / "Journal.2026-01-04T000000.01.log.bak").write_text(
        "x", encoding="utf-8"
    )
    assert find_journal_files(tmp_path) == [second, third, first]


def test_find_journal_files_skips_directories(tmp_path):
    """A directory whose name matches the journal glob is not a file (ruling 1)."""
    real = write_journal(tmp_path, [npc_line("good text")])
    (tmp_path / "Journal.2026-01-02T000000.01.log").mkdir()
    assert find_journal_files(tmp_path) == [real]


def test_find_journal_files_breaks_mtime_ties_by_name(tmp_path):
    """Colliding mtimes sort deterministically by file name (ruling 10)."""
    later = write_journal(tmp_path, [], name="Journal.2026-01-02T000000.01.log")
    earlier = write_journal(tmp_path, [], name="Journal.2026-01-01T000000.01.log")
    os.utime(later, (1000, 500))
    os.utime(earlier, (1000, 500))  # identical mtimes: the name decides
    assert find_journal_files(tmp_path) == [earlier, later]


def test_find_journal_files_tolerates_vanished_file(tmp_path, monkeypatch):
    """A file that vanishes between glob and sort must not kill the scan (ruling 1).

    EDCoPilot rotates journals while the game runs; the is_file() filter lets
    the doomed file through (it existed at glob time), then its stat() fails
    at sort time. The sort key must treat it as oldest (mtime 0) rather than
    raising, so the scan of the remaining files still completes.
    """
    keep = write_journal(tmp_path, [], name="Journal.2026-01-01T000000.01.log")
    doomed = write_journal(tmp_path, [], name="Journal.2026-01-02T000000.01.log")
    os.utime(keep, (1000, 300))
    os.utime(doomed, (1000, 100))

    real_stat = Path.stat
    stats: dict = {}

    def vanish_after_filter(path, *args, **kwargs):
        if path == doomed:
            stats[path] = stats.get(path, 0) + 1
            if stats[path] > 1:
                # The file is gone by sort time: the realistic errno.
                raise FileNotFoundError(2, "rotated away", path.name)
        return real_stat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", vanish_after_filter)
    # The vanished file sorts as oldest (0.0), before the surviving one.
    assert find_journal_files(tmp_path) == [doomed, keep]


def test_channel_counts_keys_are_exact_channel_values(tmp_path):
    """channel_counts keys on the case-sensitive Channel value of every ReceiveText."""
    path = write_journal(
        tmp_path,
        [
            npc_line("npc text"),
            npc_line("npc text"),
            npc_line("wing text", channel="wing"),
            npc_line("starsystem text", channel="starsystem"),
            npc_line("upper-case channel", channel="NPC"),
            json.dumps({"timestamp": "2026-01-01T00:00:00Z", "event": "StartUp"}),
            "this is not JSON",
        ],
    )
    assert channel_counts([path]) == {"npc": 2, "wing": 1, "starsystem": 1, "NPC": 1}


def test_channel_counts_missing_channel_uses_placeholder(tmp_path):
    """A ReceiveText with no Channel (or an empty one) counts under "<missing>"."""
    no_channel = json.dumps(
        {"timestamp": "2026-01-01T00:00:00Z", "event": "ReceiveText", "Message": "hi"}
    )
    empty_channel = json.dumps(
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "event": "ReceiveText",
            "Channel": "",
            "Message": "hi",
        }
    )
    path = write_journal(tmp_path, [no_channel, empty_channel, npc_line("npc text")])
    assert channel_counts([path]) == {"<missing>": 2, "npc": 1}
    assert channel_counts([]) == {}
