"""Read EDCoPilot's logs to verify that a restart processed the markers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from edcg.common.config import CUSTOM_FILES_DIR_NAME

FAILURE_RE = re.compile(
    r"skipping UPDATEDB for tag (?P<tag>.+?) as (?P<reason>.+)", re.IGNORECASE
)
NO_CHANGE_RE = re.compile(
    r"Skipping updates or deletes of custom colonisation data, "
    r"as .* has not changed since last update",
    re.IGNORECASE,
)
SUCCESS_RE = re.compile(
    r"updating global database for SpeechExtension tag (?P<tag>.+?)\.",
    re.IGNORECASE,
)
LOG_NAME_RE = re.compile(r"EDCoPilotGUI\.log\.(\d{8})\.(\d{6})\.txt$")
COPILOT_LOG_NAME_RE = re.compile(r"CoPilotLog\.(\d{8})-(\d{6})\.txt$")

_COPILOT_LINE_TIME_RE = re.compile(r"^(\d{2}:\d{2}:\d{2})")
_GUI_LINE_TIME_RE = re.compile(
    r"^(?:#\*:(\d{2}:\d{2}:\d{2})|#\d+:(\d{2}:\d{2}:\d{2})"
    r"|\d{4}-\d{2}-\d{2}\s+(\d{2}:\d{2}:\d{2}))"
)
_SORT_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)

NO_SINCE_SUMMARY = (
    "No custom file found — add the markers first, then restart EDCoPilot."
)
NO_LOG_SUMMARY = (
    "No log found after the marker add — restart EDCoPilot and retry."
)
CLEAN_SUMMARY = "No UPDATEDB failures in the log written after the restart."
NO_CHANGE_SUMMARY = (
    "EDCoPilot did not process a change: the custom file was unchanged "
    "since the last update."
)


def resolve_logs_dir(edcopilot_root: Path, configured: Path | None) -> Path:
    if configured is not None:
        return configured
    candidate = edcopilot_root.parent / "logs"
    if candidate.is_dir():
        return candidate
    return edcopilot_root / "logs"


def resolve_session_summaries_dir(edcopilot_root: Path) -> Path:
    """Locate EDCoPilot's ``Session summaries`` folder.

    Direct callers and tests pass EDCoPilot's root. The CLI passes the derived
    ``User custom files`` folder (a child of the root), so detect that folder
    by name and step up to its parent before looking for ``Session summaries``.
    """
    if edcopilot_root.name.casefold() == CUSTOM_FILES_DIR_NAME.casefold():
        return edcopilot_root.parent / "Session summaries"
    return edcopilot_root / "Session summaries"


def log_launch_time(path: Path) -> datetime | None:
    """When EDCoPilot launched, from the log's name; None if it does not parse."""
    match = LOG_NAME_RE.search(path.name)
    if not match:
        return None
    stamp = datetime.strptime(
        f"{match.group(1)}.{match.group(2)}", "%Y%m%d.%H%M%S"
    )
    return stamp.astimezone()


def _local_mtime(path: Path) -> datetime | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).astimezone()
    except OSError:
        return None


def content_time_to_local(stamp: str, anchor: datetime) -> datetime | None:
    """Interpret HH:MM:SS as UTC on the anchor's UTC date, converted to local."""
    try:
        time_of_day = datetime.strptime(stamp, "%H:%M:%S").time()
    except (TypeError, ValueError):
        return None
    if anchor.tzinfo is None:
        anchor = anchor.astimezone()
    anchor_utc = anchor.astimezone(timezone.utc)
    candidate = datetime.combine(
        anchor_utc.date(), time_of_day, tzinfo=timezone.utc
    )
    if candidate > anchor_utc:
        candidate -= timedelta(days=1)
    return candidate.astimezone(anchor.tzinfo)


def copilot_log_start_time(path: Path) -> datetime | None:
    """Session start for a CoPilotLog, preferring UTC content over local names."""
    anchor = _local_mtime(path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    for raw in text.splitlines():
        match = _COPILOT_LINE_TIME_RE.match(raw)
        if not match:
            continue
        if anchor is not None:
            moment = content_time_to_local(match.group(1), anchor)
            if moment is not None:
                return moment
    name_match = COPILOT_LOG_NAME_RE.search(path.name)
    if name_match:
        try:
            stamp = datetime.strptime(
                f"{name_match.group(1)}{name_match.group(2)}",
                "%Y%m%d%H%M%S",
            )
        except ValueError:
            stamp = None
        if stamp is not None:
            return stamp.astimezone()
    return anchor


def _line_time_of_day(raw: str, copilot: bool) -> str | None:
    if copilot:
        match = _COPILOT_LINE_TIME_RE.match(raw)
        return match.group(1) if match else None
    match = _GUI_LINE_TIME_RE.match(raw)
    if not match:
        return None
    return next((group for group in match.groups() if group), None)


@dataclass
class _LogScan:
    failures: list[dict]
    skipped_update: bool
    success_tags: list[str]
    evidence_times: list[datetime]
    has_evidence: bool

    @property
    def latest_evidence(self) -> datetime | None:
        return max(self.evidence_times) if self.evidence_times else None


def _scan_log(path: Path) -> _LogScan:
    failures: dict[tuple[str, str], dict] = {}
    skipped_update = False
    success_tags: list[str] = []
    evidence_times: list[datetime] = []
    has_evidence = False
    copilot = path.name.startswith("CoPilotLog.")
    anchor = _local_mtime(path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    for raw in text.splitlines():
        failure_match = FAILURE_RE.search(raw)
        no_change_match = NO_CHANGE_RE.search(raw)
        success_match = SUCCESS_RE.search(raw)
        if failure_match:
            tag = failure_match.group("tag").strip()
            reason = failure_match.group("reason").strip()
            key = (tag, reason)
            if key not in failures:
                failures[key] = {"tag": tag, "reason": reason, "line": raw.strip()}
        elif no_change_match:
            skipped_update = True
        elif success_match:
            success_tags.append(success_match.group("tag").strip())
        else:
            continue
        has_evidence = True
        stamp = _line_time_of_day(raw, copilot)
        if stamp is not None and anchor is not None:
            moment = content_time_to_local(stamp, anchor)
            if moment is not None:
                evidence_times.append(moment)
    return _LogScan(
        failures=list(failures.values()),
        skipped_update=skipped_update,
        success_tags=success_tags,
        evidence_times=evidence_times,
        has_evidence=has_evidence,
    )


def newest_log_after(logs_dir: Path, since: datetime) -> Path | None:
    best: tuple[datetime, Path] | None = None
    if not logs_dir.is_dir():
        return None
    for path in logs_dir.glob("EDCoPilotGUI.log.*.txt"):
        moment = log_launch_time(path)
        if moment is None or moment <= since:
            continue
        if best is None or moment > best[0]:
            best = (moment, path)
    return best[1] if best else None


@dataclass
class _Candidate:
    path: Path
    start: datetime | None
    scan: _LogScan


def _candidate_sort_key(candidate: _Candidate) -> tuple[datetime, datetime, str]:
    return (
        candidate.start if candidate.start is not None else _SORT_EPOCH,
        (
            candidate.scan.latest_evidence
            if candidate.scan.latest_evidence is not None
            else _SORT_EPOCH
        ),
        candidate.path.name,
    )


def newest_relevant_log(
    edcopilot_root: Path,
    since: datetime,
    configured: Path | None = None,
) -> Path | None:
    candidates: list[_Candidate] = []
    logs_dir = resolve_logs_dir(edcopilot_root, configured)
    if logs_dir.is_dir():
        for path in logs_dir.glob("EDCoPilotGUI.log.*.txt"):
            moment = log_launch_time(path)
            if moment is None:
                continue
            candidates.append(_Candidate(path, moment, _scan_log(path)))
    summaries_dir = resolve_session_summaries_dir(edcopilot_root)
    if summaries_dir.is_dir():
        for path in summaries_dir.glob("CoPilotLog.*.txt"):
            candidates.append(
                _Candidate(path, copilot_log_start_time(path), _scan_log(path))
            )
    qualifiers: list[_Candidate] = []
    for candidate in candidates:
        start_after = candidate.start is not None and candidate.start > since
        evidence_after = any(
            moment > since for moment in candidate.scan.evidence_times
        )
        if start_after or evidence_after:
            qualifiers.append(candidate)
    if not qualifiers:
        return None
    with_evidence = [c for c in qualifiers if c.scan.has_evidence]
    pool = with_evidence or qualifiers
    return max(pool, key=_candidate_sort_key).path


def parse_log(path: Path) -> tuple[list[dict], bool]:
    """Failure entries and the no-change flag, with repeated copies collapsed."""
    scan = _scan_log(path)
    return scan.failures, scan.skipped_update


def check_logs(
    edcopilot_root: Path,
    since: datetime | None,
    configured: Path | None = None,
) -> dict:
    """Find a log created after ``since`` and report what it says."""
    base = {
        "checked": False,
        "log_path": None,
        "since": None,
        "failures": [],
        "skipped_update": False,
        "ok": False,
    }
    if since is None:
        return {**base, "summary": NO_SINCE_SUMMARY}

    path = newest_relevant_log(edcopilot_root, since, configured)
    if path is None:
        return {**base, "summary": NO_LOG_SUMMARY}

    failures, skipped_update = parse_log(path)
    report = {
        "checked": True,
        "log_path": str(path),
        "since": since.astimezone(timezone.utc).isoformat(),
        "failures": failures,
        "skipped_update": skipped_update,
        "ok": not failures and not skipped_update,
    }
    if failures:
        report["summary"] = f"{len(failures)} UPDATEDB failure(s) in the new log."
    elif skipped_update:
        report["summary"] = NO_CHANGE_SUMMARY
    else:
        report["summary"] = CLEAN_SUMMARY
    return report


def _failure_text(failure: dict) -> str:
    return f"{failure.get('tag', '')} {failure.get('line', '')}"


def scope_failures(
    failures: list[dict], system_name: str, systems: list[str]
) -> list[dict]:
    """Keep this system's failures and failures that name no open system."""
    scoped: list[dict] = []
    for failure in failures:
        text = _failure_text(failure)
        owners = [name for name in systems if name and name in text]
        if not owners or system_name in owners:
            scoped.append(failure)
    return scoped


# ``check_cycle_logs`` is not ported: it reads and records content-cycle state
# (core.workflow), and spec D2 removes the gate/cycle surface. The pure
# log-reading functions above are the whole remaining behaviour.
