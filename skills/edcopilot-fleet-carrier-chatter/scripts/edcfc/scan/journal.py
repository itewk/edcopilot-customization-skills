"""Journal scanner for the commander's fleet carrier service state.

Pure functions over paths and strings: nothing here imports
:mod:`edcfc.common.config` — the CLI layer resolves the journal directory and
passes it in. Stdlib only (``json``, ``pathlib``, ``dataclasses``). Journals
are read-only; malformed lines, non-object lines and unreadable files are
skipped silently, and a missing directory or absent FleetCarrier stats yield
``found=False`` rather than an exception.

The state comes from the latest ``CarrierStats`` event for the commander's
``FleetCarrier`` (``SquadronCarrier`` and other types are ignored): the
``Crew`` list seeds installed flags and crew names in the canonical
:data:`edcfc.state.tags.SERVICE_ROLE_TOKENS` order, then later
``CarrierCrewServices`` events for the same carrier replay service changes.
Real ``CarrierCrewServices`` events carry only ``CarrierID`` (no
``CarrierType``); replay matches by ``CarrierID`` and checks ``CarrierType``
only when an event happens to include it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

from edcfc.state.tags import SERVICE_ROLE_TOKENS

# Real-world journal names look like Journal.2026-12-18T093829.010000.010100.log.
JOURNAL_GLOB = "Journal.*.log"

_ROLE_INDEX = {
    role.lower(): index for index, (role, _token) in enumerate(SERVICE_ROLE_TOKENS)
}


@dataclass(frozen=True)
class ServiceStatus:
    """One carrier service role and its detected state."""

    role: str
    token: str
    installed: bool
    crew_name: str | None


@dataclass(frozen=True)
class CarrierServicesResult:
    """The detected FleetCarrier service state from the journal directory."""

    found: bool
    journal_dir: Path
    journal_files: int
    carrier_id: int | None = None
    carrier_type: str | None = None
    callsign: str | None = None
    name: str | None = None
    services: tuple[ServiceStatus, ...] = ()

    @property
    def installed_tokens(self) -> tuple[str, ...]:
        """Installed service tokens in canonical order."""
        return tuple(
            service.token for service in self.services if service.installed
        )

    @property
    def not_installed_tokens(self) -> tuple[str, ...]:
        """Not-installed service tokens in canonical order."""
        return tuple(
            service.token for service in self.services if not service.installed
        )


def _safe_mtime(path: Path) -> float:
    """The file's mtime for sorting; a stat() failure counts as oldest (0.0)."""
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def _is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def find_journal_files(journal_dir: Path) -> list[Path]:
    """The ``Journal.*.log`` files in ``journal_dir``, oldest mtime first.

    A missing or unreadable directory yields no files; entries that are not
    files are excluded, and ties in mtime break by file name so the order is
    deterministic. A file that vanishes between the glob and the sort counts
    as oldest rather than raising.
    """
    try:
        files = [path for path in journal_dir.glob(JOURNAL_GLOB) if _is_file(path)]
    except OSError:
        return []
    return sorted(files, key=lambda path: (_safe_mtime(path), path.name))


def _iter_events(files: list[Path]) -> Iterator[dict[str, Any]]:
    """Yield every JSON-object event dict across ``files``, in journal order.

    Malformed JSON lines and non-object lines are skipped silently; a file
    that cannot be opened or read is skipped without aborting the scan.
    """
    for path in files:
        try:
            handle = path.open("r", encoding="utf-8", errors="replace")
        except OSError:
            continue
        try:
            with handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        event = json.loads(line)
                    except (json.JSONDecodeError, ValueError):
                        continue
                    if isinstance(event, dict):
                        yield event
        except (OSError, UnicodeDecodeError):
            continue


def _timestamp(event: dict[str, Any]) -> str:
    value = event.get("timestamp")
    return value if isinstance(value, str) else ""


def _hashable(value: Any) -> Any:
    """Make a JSON value safe as a dict-key component."""
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return repr(value)


def _carrier_key(event: dict[str, Any]) -> tuple[Any, Any]:
    return _hashable(event.get("CarrierID")), _hashable(event.get("CarrierType"))


def _matches_carrier(
    event: dict[str, Any], carrier_id: Any, carrier_type: Any
) -> bool:
    """Whether a ``CarrierCrewServices`` event belongs to the chosen carrier.

    Real events carry only ``CarrierID`` and no ``CarrierType``; an event that
    does carry a ``CarrierType`` must still match the chosen stats' type.
    """
    if _hashable(event.get("CarrierID")) != carrier_id:
        return False
    event_type = event.get("CarrierType")
    if event_type is not None and _hashable(event_type) != carrier_type:
        return False
    return True


def _crew_name(event: dict[str, Any]) -> str | None:
    """The event's ``CrewName`` when a non-blank string, else None."""
    value = event.get("CrewName")
    if isinstance(value, str) and value.strip():
        return value
    return None


def _optional_str(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _carrier_id_value(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _empty_result(journal_dir: Path, journal_files: int) -> CarrierServicesResult:
    return CarrierServicesResult(
        found=False,
        journal_dir=journal_dir,
        journal_files=journal_files,
    )


def scan_carrier_services(journal_dir: Path) -> CarrierServicesResult:
    """Detect the commander's FleetCarrier service state from journal files."""
    files = find_journal_files(journal_dir)
    if not files:
        return _empty_result(journal_dir, 0)

    latest_stats: dict[tuple[Any, Any], tuple[str, int, dict[str, Any]]] = {}
    crew_events: list[tuple[str, int, dict[str, Any]]] = []
    sequence = 0
    for event in _iter_events(files):
        event_type = event.get("event")
        if event_type == "CarrierStats":
            key = _carrier_key(event)
            timestamp = _timestamp(event)
            previous = latest_stats.get(key)
            if previous is None or timestamp >= previous[0]:
                latest_stats[key] = (timestamp, sequence, event)
        elif event_type == "CarrierCrewServices":
            crew_events.append((_timestamp(event), sequence, event))
        sequence += 1

    chosen_key: tuple[Any, Any] | None = None
    chosen_entry: tuple[str, int, dict[str, Any]] | None = None
    for key, entry in latest_stats.items():
        if key[1] != "FleetCarrier":
            continue
        if chosen_entry is None or (entry[0], entry[1]) >= (
            chosen_entry[0],
            chosen_entry[1],
        ):
            chosen_key = key
            chosen_entry = entry

    if chosen_entry is None or chosen_key is None:
        return _empty_result(journal_dir, len(files))

    stats_timestamp, _stats_sequence, stats_event = chosen_entry

    installed = [False] * len(SERVICE_ROLE_TOKENS)
    crew_names: list[str | None] = [None] * len(SERVICE_ROLE_TOKENS)
    crew = stats_event.get("Crew")
    if isinstance(crew, list):
        for entry in crew:
            if not isinstance(entry, dict):
                continue
            role_value = entry.get("CrewRole")
            if not isinstance(role_value, str):
                continue
            index = _ROLE_INDEX.get(role_value.lower())
            if index is None:
                continue
            installed[index] = entry.get("Activated") is True
            crew_names[index] = _crew_name(entry)

    replay = [
        (timestamp, event_sequence, event)
        for timestamp, event_sequence, event in crew_events
        if _matches_carrier(event, chosen_key[0], chosen_key[1])
        and timestamp > stats_timestamp
    ]
    replay.sort(key=lambda item: (item[0], item[1]))
    for _timestamp_value, _event_sequence, event in replay:
        role_value = event.get("CrewRole")
        if not isinstance(role_value, str):
            continue
        index = _ROLE_INDEX.get(role_value.lower())
        if index is None:
            continue
        operation = event.get("Operation")
        name = _crew_name(event)
        if operation == "Activate":
            installed[index] = True
            if name is not None:
                crew_names[index] = name
        elif operation == "Deactivate":
            installed[index] = False
            crew_names[index] = None
        elif operation == "Replace":
            if name is not None:
                crew_names[index] = name
        elif operation == "Resume":
            installed[index] = True
            if name is not None:
                crew_names[index] = name
        # Unknown operations are ignored.

    services = tuple(
        ServiceStatus(
            role=role,
            token=token,
            installed=installed[index],
            crew_name=crew_names[index],
        )
        for index, (role, token) in enumerate(SERVICE_ROLE_TOKENS)
    )
    return CarrierServicesResult(
        found=True,
        journal_dir=journal_dir,
        journal_files=len(files),
        carrier_id=_carrier_id_value(stats_event.get("CarrierID")),
        carrier_type="FleetCarrier",
        callsign=_optional_str(stats_event.get("Callsign")),
        name=_optional_str(stats_event.get("Name")),
        services=services,
    )
