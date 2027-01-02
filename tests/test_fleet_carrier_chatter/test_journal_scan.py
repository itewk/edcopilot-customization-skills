"""Hermetic tests for the fleet-carrier journal service scanner.

Every test writes synthetic ``Journal.*.log`` files under ``tmp_path`` — no
real EDCoPilot folders, no network. The scanner reads ``CarrierStats`` and
``CarrierCrewServices`` events and returns the commander's FleetCarrier service
state in the canonical role order.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from edcfc.scan.journal import (
    JOURNAL_GLOB,
    CarrierServicesResult,
    ServiceStatus,
    find_journal_files,
    scan_carrier_services,
)
from edcfc.state import tags

JOURNAL_NAME = "Journal.2026-12-29T000000.01.log"
CARRIER_ID = 3700000000


def write_journal(directory, events, name=JOURNAL_NAME):
    """Write a synthetic journal file; dicts become JSON lines, strings verbatim."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    lines = []
    for event in events:
        if isinstance(event, str):
            lines.append(event)
        else:
            lines.append(json.dumps(event))
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def stats(
    timestamp,
    *,
    carrier_id=CARRIER_ID,
    carrier_type="FleetCarrier",
    callsign="X1X-1X",
    name="Test Carrier",
    crew=None,
):
    event = {
        "timestamp": timestamp,
        "event": "CarrierStats",
        "CarrierID": carrier_id,
        "CarrierType": carrier_type,
        "Callsign": callsign,
        "Name": name,
        "DockingAccess": "all",
        "SpaceUsage": 0,
        "ShipPacks": [],
        "ModulePacks": [],
    }
    if crew is not None:
        event["Crew"] = crew
    return event


def crew_entry(role, activated=False, crew_name=None):
    entry = {
        "CrewRole": role,
        "Activated": activated,
        "Enabled": activated,
    }
    if crew_name is not None:
        entry["CrewName"] = crew_name
    return entry


def service_event(
    timestamp,
    role,
    operation,
    *,
    carrier_id=CARRIER_ID,
    carrier_type=None,
    crew_name=None,
):
    """One ``CarrierCrewServices`` event; real events carry no ``CarrierType``."""
    event = {
        "timestamp": timestamp,
        "event": "CarrierCrewServices",
        "CarrierID": carrier_id,
        "CrewRole": role,
        "Operation": operation,
    }
    if carrier_type is not None:
        event["CarrierType"] = carrier_type
    if crew_name is not None:
        event["CrewName"] = crew_name
    return event


def by_role(result):
    return {service.role: service for service in result.services}


def test_missing_journal_dir_reports_not_found(tmp_path):
    missing = tmp_path / "no-such-journals"
    result = scan_carrier_services(missing)
    assert isinstance(result, CarrierServicesResult)
    assert result.found is False
    assert result.journal_dir == missing
    assert result.journal_files == 0
    assert result.carrier_id is None
    assert result.carrier_type is None
    assert result.callsign is None
    assert result.name is None
    assert result.services == ()
    assert result.installed_tokens == ()
    assert result.not_installed_tokens == ()


def test_empty_journal_dir_reports_not_found(tmp_path):
    result = scan_carrier_services(tmp_path)
    assert result.found is False
    assert result.journal_dir == tmp_path
    assert result.journal_files == 0
    assert result.services == ()


def test_journal_without_carrier_stats_reports_not_found(tmp_path):
    write_journal(
        tmp_path,
        [
            {
                "timestamp": "2026-12-29T00:00:00Z",
                "event": "Location",
                "StarSystem": "Test System",
            }
        ],
    )
    result = scan_carrier_services(tmp_path)
    assert result.found is False
    assert result.journal_files == 1
    assert result.services == ()


def test_squadron_carrier_stats_ignored(tmp_path):
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T00:00:00Z",
                carrier_type="SquadronCarrier",
                callsign="SQD-1",
                name="Squadron Ship",
                crew=[crew_entry("Captain", True, "Sam")],
            )
        ],
    )
    result = scan_carrier_services(tmp_path)
    assert result.found is False
    assert result.journal_files == 1
    assert result.services == ()


def test_fleet_carrier_stats_builds_services_with_installed_and_crew(tmp_path):
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T00:00:00Z",
                carrier_id=CARRIER_ID,
                callsign="ABC-123",
                name="Test Carrier",
                crew=[
                    crew_entry("Captain", True, "Jane Janes"),
                    crew_entry("Refuel", True, "Bob"),
                    crew_entry("Repair", False),
                    crew_entry("PioneerSupplies", True, "Pia"),
                ],
            )
        ],
    )
    result = scan_carrier_services(tmp_path)
    assert result.found is True
    assert result.journal_dir == tmp_path
    assert result.journal_files == 1
    assert result.carrier_id == CARRIER_ID
    assert result.carrier_type == "FleetCarrier"
    assert result.callsign == "ABC-123"
    assert result.name == "Test Carrier"
    assert len(result.services) == 14
    assert tuple(service.role for service in result.services) == tuple(
        role for role, _token in tags.SERVICE_ROLE_TOKENS
    )
    assert tuple(service.token for service in result.services) == tuple(
        token for _role, token in tags.SERVICE_ROLE_TOKENS
    )
    assert all(isinstance(service, ServiceStatus) for service in result.services)

    services = by_role(result)
    assert services["Captain"] == ServiceStatus(
        "Captain", "fccaptain", True, "Jane Janes"
    )
    assert services["Refuel"] == ServiceStatus("Refuel", "fcrefuel", True, "Bob")
    assert services["Repair"] == ServiceStatus("Repair", "fcrepair", False, None)
    assert services["PioneerSupplies"] == ServiceStatus(
        "PioneerSupplies", "fcpioneersupplies", True, "Pia"
    )
    # Missing Crew entries default to not installed with no crew name.
    assert services["Commodities"] == ServiceStatus(
        "Commodities", "fccommodities", False, None
    )
    assert services["Bartender"] == ServiceStatus("Bartender", "fcbartender", False, None)


def test_crew_role_matching_is_case_insensitive(tmp_path):
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T00:00:00Z",
                crew=[
                    crew_entry("captain", True, "Casey"),
                    crew_entry("VISTAGENOMICS", True, "Vera"),
                ],
            )
        ],
    )
    services = by_role(scan_carrier_services(tmp_path))
    assert services["Captain"].installed is True
    assert services["Captain"].crew_name == "Casey"
    assert services["VistaGenomics"].installed is True
    assert services["VistaGenomics"].crew_name == "Vera"


def test_latest_carrier_stats_for_same_carrier_wins(tmp_path):
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T01:00:00Z",
                name="Old Name",
                crew=[crew_entry("Captain", True, "Old Captain")],
            )
        ],
        name="Journal.2026-12-29T010000.01.log",
    )
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T02:00:00Z",
                name="New Name",
                crew=[
                    crew_entry("Captain", True, "New Captain"),
                    crew_entry("Refuel", True, "Nina"),
                ],
            )
        ],
        name="Journal.2026-12-29T020000.01.log",
    )
    result = scan_carrier_services(tmp_path)
    assert result.found is True
    assert result.journal_files == 2
    assert result.name == "New Name"
    services = by_role(result)
    assert services["Captain"] == ServiceStatus(
        "Captain", "fccaptain", True, "New Captain"
    )
    assert services["Refuel"] == ServiceStatus("Refuel", "fcrefuel", True, "Nina")


def test_latest_carrier_stats_across_two_carriers_wins(tmp_path):
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T01:00:00Z",
                carrier_id=1,
                name="One Old",
                crew=[crew_entry("Captain", True, "A")],
            ),
            stats(
                "2026-12-29T01:00:00Z",
                carrier_id=2,
                name="Two Old",
                crew=[crew_entry("Captain", True, "B")],
            ),
            stats(
                "2026-12-29T03:00:00Z",
                carrier_id=2,
                name="Two Mid",
                crew=[crew_entry("Captain", True, "B2")],
            ),
            stats(
                "2026-12-29T04:00:00Z",
                carrier_id=1,
                name="One New",
                crew=[crew_entry("Captain", True, "A2")],
            ),
        ],
    )
    result = scan_carrier_services(tmp_path)
    assert result.found is True
    assert result.carrier_id == 1
    assert result.name == "One New"
    assert by_role(result)["Captain"].crew_name == "A2"


def test_newer_squadron_carrier_stats_do_not_replace_fleet_carrier(tmp_path):
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T01:00:00Z",
                carrier_id=CARRIER_ID,
                carrier_type="FleetCarrier",
                name="My Carrier",
                crew=[crew_entry("Captain", True, "Jane")],
            ),
            stats(
                "2026-12-29T02:00:00Z",
                carrier_id=CARRIER_ID,
                carrier_type="SquadronCarrier",
                name="Squadron Carrier",
                crew=[crew_entry("Captain", True, "Squad")],
            ),
        ],
    )
    result = scan_carrier_services(tmp_path)
    assert result.found is True
    assert result.carrier_type == "FleetCarrier"
    assert result.name == "My Carrier"
    assert by_role(result)["Captain"].crew_name == "Jane"


def test_later_crew_services_replay_transitions(tmp_path):
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T00:00:00Z",
                crew=[
                    crew_entry("Captain", True, "Jane"),
                    crew_entry("Refuel", True, "Bob"),
                    crew_entry("Repair", False),
                    crew_entry("Rearm", False),
                    crew_entry("Exploration", True, "Alice"),
                ],
            ),
            # Later events for the same carrier replay in chronological order.
            service_event("2026-12-29T01:00:00Z", "Repair", "Activate", crew_name="Rita"),
            service_event("2026-12-29T02:00:00Z", "Refuel", "Deactivate"),
            service_event("2026-12-29T03:00:00Z", "Captain", "Replace", crew_name="Janet"),
            service_event("2026-12-29T04:00:00Z", "Rearm", "Resume", crew_name="Rex"),
            # Replace updates the name without changing installed state.
            service_event("2026-12-29T05:00:00Z", "Shipyard", "Replace", crew_name="Squeak"),
            # Deactivate clears the name; Resume with no name leaves it None.
            service_event("2026-12-29T06:00:00Z", "Exploration", "Deactivate"),
            service_event("2026-12-29T07:00:00Z", "Exploration", "Resume"),
            # Unknown operation is ignored.
            service_event("2026-12-29T08:00:00Z", "Bartender", "Mystery", crew_name="Bart"),
            # Activate with no crew name installs without naming.
            service_event("2026-12-29T09:00:00Z", "Outfitting", "Activate"),
            # Replace without a name leaves the existing name unchanged.
            service_event("2026-12-29T10:00:00Z", "Captain", "Replace"),
            # Events at the stats timestamp or earlier are ignored.
            service_event("2026-12-29T00:00:00Z", "Commodities", "Activate", crew_name="Cora"),
            service_event("2026-12-28T23:59:59Z", "VoucherRedemption", "Activate", crew_name="Vic"),
            # Other carrier (same type) and other type (same id) are ignored.
            service_event(
                "2026-12-29T11:00:00Z",
                "VistaGenomics",
                "Activate",
                carrier_id=CARRIER_ID + 1,
                crew_name="Val",
            ),
            service_event(
                "2026-12-29T11:00:00Z",
                "BlackMarket",
                "Activate",
                carrier_type="SquadronCarrier",
                crew_name="Black",
            ),
        ],
    )
    result = scan_carrier_services(tmp_path)
    assert result.found is True
    assert result.carrier_id == CARRIER_ID
    assert result.carrier_type == "FleetCarrier"
    services = by_role(result)

    expected = {
        "Captain": (True, "Janet"),
        "Refuel": (False, None),
        "Repair": (True, "Rita"),
        "Rearm": (True, "Rex"),
        "Commodities": (False, None),
        "VoucherRedemption": (False, None),
        "Exploration": (True, None),
        "Shipyard": (False, "Squeak"),
        "Outfitting": (True, None),
        "CarrierFuel": (False, None),
        "VistaGenomics": (False, None),
        "PioneerSupplies": (False, None),
        "Bartender": (False, None),
        "BlackMarket": (False, None),
    }
    for role, (installed, crew_name) in expected.items():
        assert services[role].installed is installed, role
        assert services[role].crew_name == crew_name, role


def test_crew_services_without_carrier_type_replay_all_operations(tmp_path):
    """Real CarrierCrewServices events have only CarrierID, not CarrierType.

    Activate, Deactivate, Replace and Resume must all match the chosen carrier
    by CarrierID alone.
    """
    events = [
        stats(
            "2026-12-29T00:00:00Z",
            crew=[
                crew_entry("Captain", True, "Jane"),
                crew_entry("Refuel", True, "Bob"),
                crew_entry("Repair", False),
                crew_entry("Rearm", False),
            ],
        ),
        service_event("2026-12-29T01:00:00Z", "Repair", "Activate", crew_name="Rita"),
        service_event("2026-12-29T02:00:00Z", "Refuel", "Deactivate"),
        service_event("2026-12-29T03:00:00Z", "Captain", "Replace", crew_name="Janet"),
        service_event("2026-12-29T04:00:00Z", "Rearm", "Resume", crew_name="Rex"),
    ]
    for event in events[1:]:
        assert "CarrierType" not in event
    write_journal(tmp_path, events)

    result = scan_carrier_services(tmp_path)
    assert result.found is True
    services = by_role(result)
    assert services["Captain"] == ServiceStatus(
        "Captain", "fccaptain", True, "Janet"
    )
    assert services["Refuel"] == ServiceStatus("Refuel", "fcrefuel", False, None)
    assert services["Repair"] == ServiceStatus("Repair", "fcrepair", True, "Rita")
    assert services["Rearm"] == ServiceStatus("Rearm", "fcrearm", True, "Rex")


def test_crew_services_with_carrier_type_must_match_when_present(tmp_path):
    """An explicit CarrierType on a CrewServices event must match; absent is fine."""
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T00:00:00Z",
                crew=[
                    crew_entry("Captain", True, "Jane"),
                    crew_entry("Repair", False),
                ],
            ),
            # Same CarrierID but wrong explicit CarrierType: ignored.
            service_event(
                "2026-12-29T01:00:00Z",
                "Repair",
                "Activate",
                carrier_type="SquadronCarrier",
                crew_name="Wrong",
            ),
            # Same CarrierID and matching explicit CarrierType: applied.
            service_event(
                "2026-12-29T02:00:00Z",
                "Captain",
                "Deactivate",
                carrier_type="FleetCarrier",
            ),
        ],
    )
    result = scan_carrier_services(tmp_path)
    assert result.found is True
    services = by_role(result)
    assert services["Repair"] == ServiceStatus("Repair", "fcrepair", False, None)
    assert services["Captain"] == ServiceStatus(
        "Captain", "fccaptain", False, None
    )


def test_crew_service_replay_spans_later_journal_files_in_order(tmp_path):
    first = write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T00:00:00Z",
                crew=[crew_entry("Repair", False)],
            )
        ],
        name="Journal.2026-12-29T000000.01.log",
    )
    second = write_journal(
        tmp_path,
        [
            service_event("2026-12-29T02:00:00Z", "Repair", "Activate", crew_name="Rita"),
            service_event("2026-12-29T03:00:00Z", "Repair", "Deactivate"),
        ],
        name="Journal.2026-12-29T010000.01.log",
    )
    os.utime(first, (1000, 100))
    os.utime(second, (1000, 200))

    result = scan_carrier_services(tmp_path)
    assert result.found is True
    assert result.journal_files == 2
    repair = by_role(result)["Repair"]
    assert repair.installed is False
    assert repair.crew_name is None


def test_malformed_and_non_object_lines_are_skipped(tmp_path):
    write_journal(
        tmp_path,
        [
            "this is not JSON",
            '{"timestamp": "2026-12-29T00:00:00Z", "event": "CarrierStats"',
            "",
            json.dumps(["not", "an", "object"]),
            json.dumps("not an object"),
            stats(
                "2026-12-29T00:00:00Z",
                name="Good Carrier",
                crew=[crew_entry("Captain", True, "Jane")],
            ),
        ],
    )
    result = scan_carrier_services(tmp_path)
    assert result.found is True
    assert result.name == "Good Carrier"
    assert by_role(result)["Captain"].installed is True


def test_canonical_order_and_installed_token_properties(tmp_path):
    write_journal(
        tmp_path,
        [
            stats(
                "2026-12-29T00:00:00Z",
                crew=[
                    crew_entry("Repair", True, "Rita"),
                    crew_entry("Captain", True, "Jane"),
                ],
            )
        ],
    )
    result = scan_carrier_services(tmp_path)
    expected_roles = tuple(role for role, _token in tags.SERVICE_ROLE_TOKENS)
    expected_tokens = tuple(token for _role, token in tags.SERVICE_ROLE_TOKENS)
    assert tuple(service.role for service in result.services) == expected_roles
    assert tuple(service.token for service in result.services) == expected_tokens
    assert result.installed_tokens == ("fccaptain", "fcrepair")
    assert result.not_installed_tokens == tuple(
        token for token in expected_tokens if token not in {"fccaptain", "fcrepair"}
    )
    assert set(result.installed_tokens).isdisjoint(result.not_installed_tokens)
    assert frozenset(result.installed_tokens) | frozenset(
        result.not_installed_tokens
    ) == tags.SERVICE_TOKENS


def test_all_services_installed_leaves_empty_not_installed_tokens(tmp_path):
    crew = [
        crew_entry(role, True, f"Crew {index}")
        for index, (role, _token) in enumerate(tags.SERVICE_ROLE_TOKENS)
    ]
    write_journal(tmp_path, [stats("2026-12-29T00:00:00Z", crew=crew)])
    result = scan_carrier_services(tmp_path)
    assert result.installed_tokens == tuple(
        token for _role, token in tags.SERVICE_ROLE_TOKENS
    )
    assert result.not_installed_tokens == ()


def test_find_journal_files_sorted_and_filtered(tmp_path):
    assert JOURNAL_GLOB == "Journal.*.log"
    assert find_journal_files(tmp_path / "missing") == []

    first = write_journal(tmp_path, [], name="Journal.2026-12-29T000000.01.log")
    second = write_journal(tmp_path, [], name="Journal.2026-12-29T010000.01.log")
    third = write_journal(tmp_path, [], name="Journal.2026-12-29T020000.01.log")
    os.utime(first, (1000, 300))  # newest mtime
    os.utime(second, (1000, 100))  # oldest mtime
    os.utime(third, (1000, 200))  # middle mtime

    (tmp_path / "not-a-journal.log").write_text("x", encoding="utf-8")
    (tmp_path / "Journal.2026-12-29T030000.01.log.bak").write_text(
        "x", encoding="utf-8"
    )
    (tmp_path / "Journal.2026-12-29T040000.01.log").mkdir()

    assert find_journal_files(tmp_path) == [second, third, first]


def test_unreadable_journal_file_is_skipped(tmp_path, monkeypatch):
    bad = write_journal(
        tmp_path,
        [stats("2026-12-29T00:00:00Z", name="Bad Carrier")],
        name="Journal.2026-12-29T000000.01.log",
    )
    write_journal(
        tmp_path,
        [stats("2026-12-29T01:00:00Z", name="Good Carrier")],
        name="Journal.2026-12-29T010000.01.log",
    )
    real_open = Path.open

    def fake_open(self, *args, **kwargs):
        if self == bad:
            raise PermissionError("locked by the game")
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", fake_open)
    result = scan_carrier_services(tmp_path)
    assert result.found is True
    assert result.journal_files == 2
    assert result.name == "Good Carrier"
