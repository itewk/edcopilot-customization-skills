"""Hermetic tests for the ``edcfc carrier-services`` CLI command.

Every test points ``EDCFC_JOURNAL_DIR`` at a synthetic journal folder under
``tmp_path`` and pins ``EDCFC_CONTENT_ROOT`` there too, so no real journals or
rules file are touched. The command is read-only: it exits 0 for both found
and not-found results and never writes journals or rules.
"""

from __future__ import annotations

import json
from pathlib import Path

from edcfc import cli
from edcfc.common import config

JOURNAL_NAME = "Journal.2026-12-29T000000.01.log"
CARRIER_ID = 3700000000


def write_journal(directory: Path, events, name=JOURNAL_NAME) -> Path:
    """Write a synthetic journal file of JSON event lines."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(
        "".join(json.dumps(event) + "\n" for event in events),
        encoding="utf-8",
    )
    return path


def stats(crew, *, carrier_id=CARRIER_ID, carrier_type="FleetCarrier"):
    return {
        "timestamp": "2026-12-29T00:00:00Z",
        "event": "CarrierStats",
        "CarrierID": carrier_id,
        "CarrierType": carrier_type,
        "Callsign": "X1X-1X",
        "Name": "Test Carrier",
        "DockingAccess": "all",
        "SpaceUsage": 0,
        "ShipPacks": [],
        "ModulePacks": [],
        "Crew": crew,
    }


def crew_entry(role, activated=False, crew_name=None):
    entry = {
        "CrewRole": role,
        "Activated": activated,
        "Enabled": activated,
    }
    if crew_name is not None:
        entry["CrewName"] = crew_name
    return entry


def pin_dirs(tmp_path, monkeypatch) -> Path:
    """Pin the journal and content roots; return the journal dir."""
    journal_dir = tmp_path / "journals"
    monkeypatch.setenv("EDCFC_JOURNAL_DIR", str(journal_dir))
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(tmp_path / "content"))
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    return journal_dir


def test_carrier_services_found_prints_exact_lines(
    tmp_path, monkeypatch, capsys
):
    journal_dir = pin_dirs(tmp_path, monkeypatch)
    journal = write_journal(
        journal_dir,
        [
            stats(
                [
                    crew_entry("Captain", activated=True, crew_name="Captain Ada"),
                    crew_entry("Refuel", activated=True),
                    crew_entry("Repair", activated=False),
                    crew_entry(
                        "Exploration",
                        activated=True,
                        crew_name="Explorer Eve",
                    ),
                ]
            ),
            {
                "timestamp": "2026-12-29T01:00:00Z",
                "event": "CarrierCrewServices",
                "CarrierID": CARRIER_ID,
                "CrewRole": "Shipyard",
                "Operation": "Activate",
                "CrewName": "Shipwright Sue",
            },
        ],
    )
    before_bytes = journal.read_bytes()
    before_mtime = journal.stat().st_mtime_ns
    before_entries = sorted(path.name for path in journal_dir.iterdir())
    rules_path = config.rules_file_path(
        {"EDCFC_CONTENT_ROOT": str(tmp_path / "content")}
    )
    assert not rules_path.exists()

    assert cli.main(["carrier-services"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "edcfc: carrier: Test Carrier "
        "(X1X-1X, FleetCarrier 3700000000)\n"
        "edcfc: installed services: "
        "Captain (fccaptain, Captain Ada), "
        "Refuel (fcrefuel), "
        "Exploration (fcexploration, Explorer Eve), "
        "Shipyard (fcshipyard, Shipwright Sue)\n"
        "edcfc: not installed: "
        "Repair, Rearm, Commodities, VoucherRedemption, Outfitting, "
        "CarrierFuel, VistaGenomics, PioneerSupplies, Bartender, "
        "BlackMarket\n"
        "edcfc: installed tokens: "
        "fccaptain, fcrefuel, fcexploration, fcshipyard\n"
    )

    # Read-only: journals untouched and no rules file created.
    assert journal.read_bytes() == before_bytes
    assert journal.stat().st_mtime_ns == before_mtime
    assert sorted(path.name for path in journal_dir.iterdir()) == before_entries
    assert not rules_path.exists()


def test_carrier_services_all_installed_prints_none_not_installed(
    tmp_path, monkeypatch, capsys
):
    journal_dir = pin_dirs(tmp_path, monkeypatch)
    roles = [
        "Captain",
        "Refuel",
        "Repair",
        "Rearm",
        "Commodities",
        "VoucherRedemption",
        "Exploration",
        "Shipyard",
        "Outfitting",
        "CarrierFuel",
        "VistaGenomics",
        "PioneerSupplies",
        "Bartender",
        "BlackMarket",
    ]
    write_journal(
        journal_dir, [stats([crew_entry(role, activated=True) for role in roles])]
    )

    assert cli.main(["carrier-services"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert len(lines) == 4
    assert lines[0] == (
        "edcfc: carrier: Test Carrier (X1X-1X, FleetCarrier 3700000000)"
    )
    assert lines[1].startswith("edcfc: installed services: Captain (fccaptain)")
    assert lines[2] == "edcfc: not installed: none"
    assert lines[3] == (
        "edcfc: installed tokens: fccaptain, fcrefuel, fcrepair, fcrearm, "
        "fccommodities, fcvoucherredemption, fcexploration, fcshipyard, "
        "fcoutfitting, fccarrierfuel, fcvistagenomics, fcpioneersupplies, "
        "fcbartender, fcblackmarket"
    )


def test_carrier_services_missing_journal_dir_reports_not_found(
    tmp_path, monkeypatch, capsys
):
    journal_dir = pin_dirs(tmp_path, monkeypatch)
    rules_path = config.rules_file_path(
        {"EDCFC_CONTENT_ROOT": str(tmp_path / "content")}
    )

    assert cli.main(["carrier-services"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "edcfc: no fleet carrier services found in journals: "
        f"{journal_dir}\n"
    )
    assert not rules_path.exists()


def test_carrier_services_empty_journal_dir_reports_not_found(
    tmp_path, monkeypatch, capsys
):
    journal_dir = pin_dirs(tmp_path, monkeypatch)
    journal_dir.mkdir(parents=True)
    rules_path = config.rules_file_path(
        {"EDCFC_CONTENT_ROOT": str(tmp_path / "content")}
    )

    assert cli.main(["carrier-services"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        "edcfc: no fleet carrier services found in journals: "
        f"{journal_dir}\n"
    )
    assert list(journal_dir.iterdir()) == []
    assert not rules_path.exists()


def test_help_mentions_carrier_services(clean_env, capsys):
    try:
        cli.main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    top_help = capsys.readouterr().out
    assert "carrier-services" in top_help
    assert "edcfc.py carrier-services" in top_help
    top_help.encode("ascii")

    try:
        cli.main(["carrier-services", "--help"])
    except SystemExit as exc:
        assert exc.code == 0
    command_help = capsys.readouterr().out
    assert "edcfc.py carrier-services" in command_help
    assert "Example:" in command_help
    command_help.encode("ascii")
