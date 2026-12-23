"""Hermetic tests for the scan CLI: coverage diff, channel report, JSON output.

Every test drives the CLI through its public entry points (``edcph.cli.main``
and the raw-argv ``edcph.cli.cmd_scan``) from a tmp journal directory and a
tmp EDCoPilot root, with the environment isolated by the ``clean_env``
fixture — no real EDCoPilot folders, no real journals, no network.

The coverage equation pinned here (controller rulings 3 and 4): templated
texts never reach ``new_fixed_phrases`` (they go to ``templated_families``),
so ``coverage.scanned`` counts the distinct *fixed* npc texts, and
``new == scanned - covered == len(new_fixed_phrases)`` holds in every report.
"""

from __future__ import annotations

import json

import pytest
from edcph import cli
from edcph.scan.coverage import associate_keys, uncovered

JOURNAL_NAME = "Journal.2026-01-01T000000.01.log"


def write_journal(journal_dir, lines, name=JOURNAL_NAME):
    """Write a synthetic journal file holding one JSON object per line."""
    path = journal_dir / name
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


def write_custom_file(root, lines):
    """Write a synthetic EDCoPilot custom file under root; return its path."""
    custom_dir = root / "User custom files"
    custom_dir.mkdir(parents=True, exist_ok=True)
    path = custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt"
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def tmp_roots(clean_env, monkeypatch):
    """Create tmp journal + EDCoPilot-root dirs and point the env at them.

    Both overrides are mandatory in every scan test: without them the resolvers
    fall back to the developer's real profile / ``C:/EDCoPilot``, which would
    make the tests machine-dependent.
    """
    journal = clean_env / "journals"
    journal.mkdir()
    root = clean_env / "edcopilot"
    root.mkdir()
    monkeypatch.setenv("EDCPH_JOURNAL_DIR", str(journal))
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    return journal, root


# ---------------------------------------------------------------------------
# edcph.scan.coverage
# ---------------------------------------------------------------------------


def test_associate_keys_empty_for_missing_file(tmp_path):
    """Review Focus #2: a missing custom file means empty coverage, not a crash."""
    assert associate_keys(tmp_path / "no-such-file.txt") == set()


def test_associate_keys_extracts_values(tmp_path):
    """Multiple @Associate lines yield the set of their key values."""
    path = tmp_path / "EDCoPilot.SpeechExtensions.Custom.txt"
    path.write_text(
        "\n".join(
            [
                "@Associate:Greeting=Welcome back, Commander",
                "@Associate:Docking=Docking request granted.",
                "@Associate:Greeting=Welcome back, Commander",  # duplicate: one set entry
                "not an associate line",
                "@Associate:Malformed",  # no '=' carries no value
                "",
            ]
        ),
        encoding="utf-8",
    )
    assert associate_keys(path) == {
        "Welcome back, Commander",
        "Docking request granted.",
    }


def test_associate_keys_strips_whitespace(tmp_path):
    """Leading/trailing whitespace around a line or its value never matters."""
    path = tmp_path / "custom.txt"
    path.write_text(
        "   @Associate:Greeting=   Welcome back, Commander   \n\t\n",
        encoding="utf-8",
    )
    assert associate_keys(path) == {"Welcome back, Commander"}


def test_associate_keys_tolerates_bom(tmp_path):
    """F-4 ruling: every read is utf-8-sig, so a BOM'd custom file still
    yields its first associate key (a plain utf-8 read would hide it behind
    U+FEFF)."""
    path = tmp_path / "custom.txt"
    path.write_bytes("\ufeff@Associate:Greeting=Welcome back, Commander\n".encode("utf-8"))
    assert associate_keys(path) == {"Welcome back, Commander"}


def test_uncovered_diffs_exact_match():
    """Coverage is an exact literal match on stripped strings, not fuzzy."""
    covered = {"Docking request granted.", "Welcome back, Commander"}
    texts = [
        "Docking request granted",  # near miss (no period): new
        "Docking request granted.",  # exact: covered
        "  Welcome back, Commander  ",  # whitespace variant: covered after strip
        "Docking request granted.",  # repeat: one entry
        "New arrival greeting",  # new
    ]
    # Uncovered texts come back stripped, in first-seen order.
    assert uncovered(texts, covered) == ["Docking request granted", "New arrival greeting"]


def test_uncovered_empty_when_all_covered():
    assert uncovered(["a", "a", "b"], {"a", "b"}) == []
    assert uncovered([], {"a"}) == []


# ---------------------------------------------------------------------------
# edcph scan CLI
# ---------------------------------------------------------------------------


def test_scan_cli_reports_new_fixed_phrases(clean_env, monkeypatch, capsys):
    """Fixed npc texts not covered by an @Associate key are the report's payload."""
    journal, root = tmp_roots(clean_env, monkeypatch)
    write_custom_file(root, ["@Associate:Greeting=Welcome back, Commander"])
    write_journal(
        journal,
        [
            npc_line("Welcome back, Commander"),  # covered by the custom file
            npc_line("Welcome back, Commander"),  # repeat: counted once
            npc_line("Docking request granted."),  # new
            npc_line("Thargoid detector inactive"),  # new
        ],
    )

    assert cli.main(["scan"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["new_fixed_phrases"] == [
        "Docking request granted.",
        "Thargoid detector inactive",
    ]
    assert report["templated_families"] == []
    assert report["channel_counts"] == {"npc": 4}
    assert report["coverage"] == {"scanned": 3, "covered": 1, "new": 2}


def test_scan_cli_empty_journals_exit_zero(clean_env, monkeypatch, capsys):
    """Review Focus #1: an empty or missing journal dir is a valid, empty result."""
    tmp_roots(clean_env, monkeypatch)
    expected = {
        "new_fixed_phrases": [],
        "templated_families": [],
        "channel_counts": {},
        "coverage": {"scanned": 0, "covered": 0, "new": 0},
    }

    assert cli.main(["scan"]) == 0
    assert json.loads(capsys.readouterr().out) == expected

    # A journal directory that does not exist at all is the same valid result.
    monkeypatch.setenv("EDCPH_JOURNAL_DIR", str(clean_env / "no-such-journals"))
    assert cli.main(["scan"]) == 0
    assert json.loads(capsys.readouterr().out) == expected


def test_scan_cli_reports_templated_families(clean_env, monkeypatch, capsys):
    """Templated texts are grouped by shape and never reach new_fixed_phrases."""
    journal, root = tmp_roots(clean_env, monkeypatch)
    write_journal(
        journal,
        [
            npc_line("Entered Channel: HIP 25183"),
            npc_line("Entered Channel: HIP 25183"),  # repeat: occurrences > expansions
            npc_line("Entered Channel: HIP 93456"),
            npc_line("Entered Channel: LP 932-12"),
            npc_line("Docking request granted."),  # fixed: the only new_fixed entry
        ],
    )

    assert cli.main(["scan"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["templated_families"] == [
        {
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
    assert report["new_fixed_phrases"] == ["Docking request granted."]
    # Templated texts are not scanned, so they stay out of the coverage numbers.
    assert report["coverage"] == {"scanned": 1, "covered": 0, "new": 1}


def test_scan_cli_counts_channels(clean_env, monkeypatch, capsys):
    """Every ReceiveText channel counts under its exact value; npc is not overridden."""
    journal, root = tmp_roots(clean_env, monkeypatch)
    no_channel = json.dumps(
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "event": "ReceiveText",
            "Message": "no channel field",
        }
    )
    write_journal(
        journal,
        [
            npc_line("Entered Channel: HIP 25183"),  # npc, templated
            npc_line("wing text", channel="wing"),
            npc_line("starsystem text", channel="starsystem"),
            npc_line("player text", channel="player"),
            npc_line("local text", channel="local"),
            npc_line("upper-case channel", channel="NPC"),  # case-sensitive: own key
            no_channel,  # "<missing>"
            npc_line("empty channel", channel=""),  # "<missing>"
        ],
    )

    assert cli.main(["scan"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["channel_counts"] == {
        "npc": 1,
        "wing": 1,
        "starsystem": 1,
        "player": 1,
        "local": 1,
        "NPC": 1,
        "<missing>": 2,
    }
    # The only npc text is templated: reported as a family, never overridden.
    assert report["new_fixed_phrases"] == []
    assert report["coverage"] == {"scanned": 0, "covered": 0, "new": 0}


def test_scan_cli_coverage_numbers(clean_env, monkeypatch, capsys):
    """scanned/covered/new stay consistent: new == scanned - covered == len(new_fixed)."""
    journal, root = tmp_roots(clean_env, monkeypatch)
    write_custom_file(root, ["@Associate:Dock=Docking request granted."])
    write_journal(
        journal,
        [
            npc_line("Welcome back, Commander"),  # fixed, uncovered
            npc_line("Docking request granted."),  # fixed, covered
            npc_line("Docking request granted."),  # repeat: counted once
            npc_line("Entered Channel: HIP 25183"),  # templated: not scanned
            npc_line("Entered Channel: HIP 93456"),  # templated: not scanned
            npc_line("wing text", channel="wing"),  # other channel: not npc
        ],
    )

    assert cli.main(["scan"]) == 0
    report = json.loads(capsys.readouterr().out)
    coverage = report["coverage"]
    assert coverage == {"scanned": 2, "covered": 1, "new": 1}
    assert coverage["new"] == len(report["new_fixed_phrases"])
    assert coverage["new"] == coverage["scanned"] - coverage["covered"]
    assert report["new_fixed_phrases"] == ["Welcome back, Commander"]
    assert report["channel_counts"] == {"npc": 5, "wing": 1}


def test_scan_cli_usage_error_exit_2(clean_env, capsys):
    """A bad flag exits 2 with the message on stderr and nothing on stdout."""
    with pytest.raises(SystemExit) as raised:
        cli.main(["scan", "--no-such-flag"])
    assert raised.value.code == 2
    captured = capsys.readouterr()
    assert captured.err.strip(), "a usage error must say something on stderr"
    assert "--no-such-flag" in captured.err
    assert captured.out == "", "stdout must stay empty for a usage error"


def test_scan_cli_flags_match_env_overrides(clean_env, monkeypatch, capsys):
    """--journal-dir/--edcopilot-root behave exactly as if the env var were set.

    Controller ruling 7: a flag feeds the same env mapping the Task 2 resolvers
    read, so flag and env runs must produce identical reports, and a flag must
    override an environment value already present.
    """
    journal, root = tmp_roots(clean_env, monkeypatch)
    write_journal(journal, [npc_line("Docking request granted.")])
    write_custom_file(root, ["@Associate:Dock=Docking request granted."])

    # Flags alone, with the env vars absent, must equal the env-var run.
    monkeypatch.delenv("EDCPH_JOURNAL_DIR")
    monkeypatch.delenv("EDCPH_EDCOPILOT_ROOT")
    assert cli.main(["scan", "--journal-dir", str(journal), "--edcopilot-root", str(root)]) == 0
    via_flags = json.loads(capsys.readouterr().out)

    monkeypatch.setenv("EDCPH_JOURNAL_DIR", str(journal))
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(root))
    assert cli.main(["scan"]) == 0
    via_env = json.loads(capsys.readouterr().out)
    assert via_flags == via_env
    assert via_env["coverage"] == {"scanned": 1, "covered": 1, "new": 0}

    # A flag overrides an env value already present (override semantics).
    monkeypatch.setenv("EDCPH_JOURNAL_DIR", str(clean_env / "no-such-journals"))
    assert cli.main(["scan", "--journal-dir", str(journal)]) == 0
    assert json.loads(capsys.readouterr().out) == via_env


def test_cmd_scan_entry_point(clean_env, monkeypatch, capsys):
    """cli.cmd_scan(argv) is the brief's raw-argv entry; same report as main."""
    journal, root = tmp_roots(clean_env, monkeypatch)
    write_journal(journal, [npc_line("Docking request granted.")])

    assert cli.cmd_scan(["scan", "--journal-dir", str(journal), "--edcopilot-root", str(root)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["new_fixed_phrases"] == ["Docking request granted."]
    assert report["coverage"] == {"scanned": 1, "covered": 0, "new": 1}
