import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from edcg.repo.logs import (
    check_logs, content_time_to_local, copilot_log_start_time, log_launch_time,
    newest_log_after, parse_log, resolve_logs_dir,
    resolve_session_summaries_dir, scope_failures,
)

FAILURE = (
    "#*:00:07:46   INFO - skipping UPDATEDB for tag "
    "StationGreetingBleia Eohn SX-F c12Primary Improbable Discoveries (ii-42) "
    "as station cannot be validated. Check spelling and case and retry."
)
NO_CHANGE = (
    "#*:22:48:38   INFO - Skipping updates or deletes of custom colonisation data, "
    "as EDCoPilot.SpeechExtensions.Custom.txt has not changed since last update."
)


def _log(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text + "\n", encoding="utf-8")
    return path


def test_parse_log_finds_and_dedupes_a_failure(tmp_path):
    path = _log(tmp_path, "EDCoPilotGUI.log.20261031.100000.txt", "\n".join([FAILURE, FAILURE]))
    failures, skipped = parse_log(path)
    assert len(failures) == 1
    assert failures[0]["tag"].startswith("StationGreeting")
    assert "station cannot be validated" in failures[0]["reason"]
    assert skipped is False


def test_parse_log_detects_no_change(tmp_path):
    path = _log(tmp_path, "EDCoPilotGUI.log.20261031.100000.txt", NO_CHANGE)
    failures, skipped = parse_log(path)
    assert failures == []
    assert skipped is True


def test_log_launch_time_comes_from_the_name(tmp_path):
    path = _log(tmp_path, "EDCoPilotGUI.log.20261031.100000.txt", "")
    moment = log_launch_time(path)
    assert moment.year == 2026 and moment.hour == 10


def test_unparsable_log_names_are_ignored(tmp_path):
    path = _log(tmp_path, "EDCoPilotGUI.log.current.txt", "")
    assert log_launch_time(path) is None
    since = datetime(2026, 10, 31, 9, 0, tzinfo=timezone.utc)
    assert newest_log_after(tmp_path, since) is None


def test_newest_log_after_ignores_an_older_running_log(tmp_path):
    old = _log(tmp_path, "EDCoPilotGUI.log.20261031.090000.txt", "")
    new = _log(tmp_path, "EDCoPilotGUI.log.20261031.100000.txt", "")
    # mtime makes the old file look recent, as a running session would.
    import os
    os.utime(old, None)
    since = datetime(2026, 10, 31, 9, 30, tzinfo=timezone.utc)
    assert newest_log_after(tmp_path, since) == new


def test_check_logs_without_a_log_reports_not_checked(tmp_path):
    report = check_logs(tmp_path, datetime(2026, 10, 31, 10, 0, tzinfo=timezone.utc), tmp_path)
    assert report["checked"] is False
    assert report["ok"] is False
    assert "No log found after the marker add" in report["summary"]
    assert "restart EDCoPilot" in report["summary"]


def test_check_logs_without_a_since_name_the_missing_custom_file(tmp_path):
    report = check_logs(tmp_path, None, tmp_path)
    assert report["checked"] is False
    assert "No custom file found" in report["summary"]
    assert "add the markers first" in report["summary"]


def test_check_logs_clean_is_ok(tmp_path):
    _log(tmp_path, "EDCoPilotGUI.log.20261031.100000.txt", "nothing to see")
    report = check_logs(tmp_path, datetime(2026, 10, 31, 9, 0, tzinfo=timezone.utc), tmp_path)
    assert report["checked"] is True
    assert report["ok"] is True


def test_resolve_logs_dir_prefers_the_configured_path(tmp_path):
    assert resolve_logs_dir(tmp_path / "custom", tmp_path / "logs") == tmp_path / "logs"


def test_scope_failures_keeps_this_system_and_unowned_failures():
    """A failure belongs to a system only when its tag names that system."""
    alpha = {
        "tag": "StationGreetingAlpha Station",
        "reason": "cannot be validated",
        "line": "skipping UPDATEDB for tag StationGreetingAlpha Station ...",
    }
    beta = {
        "tag": "StationChatterBeta Station",
        "reason": "cannot be validated",
        "line": "skipping UPDATEDB for tag StationChatterBeta Station ...",
    }
    unowned = {
        "tag": "SystemGreeting",
        "reason": "unknown tag",
        "line": "skipping UPDATEDB for tag SystemGreeting ...",
    }

    assert scope_failures([alpha, beta, unowned], "Alpha", ["Alpha", "Beta"]) == [
        alpha,
        unowned,
    ]
    assert scope_failures([alpha, beta, unowned], "Beta", ["Alpha", "Beta"]) == [
        beta,
        unowned,
    ]


def test_scope_failures_keeps_a_failure_naming_no_open_system():
    unowned = {"tag": "SystemGreeting", "reason": "unknown", "line": "..."}
    assert scope_failures([unowned], "Gamma", ["Alpha", "Beta"]) == [unowned]


def test_scope_failures_owns_a_line_that_names_two_systems():
    shared = {
        "tag": "StationGreetingAlpha Station",
        "reason": "Beta Station also named",
        "line": "Alpha Station and Beta Station",
    }
    assert scope_failures([shared], "Alpha", ["Alpha", "Beta"]) == [shared]
    assert scope_failures([shared], "Gamma", ["Alpha", "Beta"]) == []


COPILOT_SUCCESS = (
    "updating global database for SpeechExtension tag "
    "SystemGreetingAlpha Station."
)
COPILOT_FAILURE = (
    "skipping UPDATEDB for tag StationGreetingAlpha Station "
    "as station cannot be validated."
)
COPILOT_NO_CHANGE = (
    "Skipping updates or deletes of custom colonisation data, as "
    "EDCoPilot.SpeechExtensions.Custom.txt has not changed since last update."
)


def _local(*args) -> datetime:
    """A wall-clock local time, independent of the runner's timezone offset."""
    return datetime(*args).astimezone()


def _utc_tod(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%H:%M:%S")


def _write_copilot_log(
    root: Path,
    start_local: datetime,
    end_local: datetime,
    events: list[tuple[datetime, str]],
) -> Path:
    directory = root / "Session summaries"
    directory.mkdir(parents=True, exist_ok=True)
    lines = [f"{_utc_tod(start_local)}   INFO - session start"]
    for when, message in events:
        lines.append(f"{_utc_tod(when)}   INFO - {message}")
    stamp = end_local.strftime("%Y%m%d-%H%M%S")
    path = directory / f"CoPilotLog.{stamp}.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ts = end_local.timestamp()
    os.utime(path, (ts, ts))
    return path


def _write_gui_log(
    root: Path,
    launch_local: datetime,
    end_local: datetime,
    lines: list[str],
) -> Path:
    stamp = launch_local.strftime("%Y%m%d.%H%M%S")
    path = root / f"EDCoPilotGUI.log.{stamp}.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ts = end_local.timestamp()
    os.utime(path, (ts, ts))
    return path


def _write_unparsable_gui_log(
    root: Path,
    end_local: datetime,
    evidence_local: datetime,
) -> Path:
    path = root / "EDCoPilotGUI.log.current.txt"
    line = f"#*:{_utc_tod(evidence_local)}   INFO - {COPILOT_FAILURE}"
    path.write_text(line + "\n", encoding="utf-8")
    ts = end_local.timestamp()
    os.utime(path, (ts, ts))
    return path


def test_content_time_to_local_uses_the_anchor_offset():
    anchor = datetime(2026, 10, 31, 10, 10, tzinfo=timezone(timedelta(hours=-5)))
    assert content_time_to_local("15:00:00", anchor) == datetime(
        2026, 10, 31, 10, 0, tzinfo=timezone(timedelta(hours=-5))
    )


def test_content_time_to_local_rolls_back_a_day_after_the_anchor():
    anchor = datetime(2026, 10, 31, 10, 10, tzinfo=timezone(timedelta(hours=-5)))
    assert content_time_to_local("16:00:00", anchor) == datetime(
        2026, 10, 30, 11, 0, tzinfo=timezone(timedelta(hours=-5))
    )


def test_resolve_session_summaries_dir(tmp_path):
    assert resolve_session_summaries_dir(tmp_path) == tmp_path / "Session summaries"


def test_resolve_session_summaries_dir_steps_up_from_custom_files_folder(tmp_path):
    custom_files = tmp_path / "User custom files"
    assert resolve_session_summaries_dir(custom_files) == tmp_path / "Session summaries"


def test_resolve_session_summaries_dir_detects_custom_files_folder_case_insensitively(tmp_path):
    custom_files = tmp_path / "user custom FILES"
    assert resolve_session_summaries_dir(custom_files) == tmp_path / "Session summaries"


def test_check_logs_from_custom_files_folder_finds_copilot_log_under_root(tmp_path):
    start = _local(2026, 10, 31, 10, 0)
    end = _local(2026, 10, 31, 10, 5)
    since = _local(2026, 10, 31, 9, 30)
    custom_files = tmp_path / "User custom files"
    custom_files.mkdir()
    path = _write_copilot_log(
        tmp_path,
        start,
        end,
        [(start + timedelta(minutes=1), COPILOT_SUCCESS)],
    )

    report = check_logs(custom_files, since, custom_files)
    assert report["checked"] is True
    assert Path(report["log_path"]) == path
    assert report["ok"] is True


def test_copilot_log_start_time_falls_back_to_the_filename(tmp_path):
    path = tmp_path / "CoPilotLog.20261031-100500.txt"
    path.write_text("no timestamped line here\n", encoding="utf-8")
    moment = copilot_log_start_time(path)
    assert moment is not None
    assert moment.hour == 10
    assert moment.minute == 5


def test_check_logs_with_only_a_copilot_success_log_is_ok(tmp_path):
    start = _local(2026, 10, 31, 10, 0)
    end = _local(2026, 10, 31, 10, 5)
    since = _local(2026, 10, 31, 9, 30)
    path = _write_copilot_log(
        tmp_path,
        start,
        end,
        [
            (start + timedelta(minutes=1), COPILOT_SUCCESS),
            (start + timedelta(minutes=2), COPILOT_SUCCESS),
        ],
    )
    assert path.name == "CoPilotLog.20261031-100500.txt"

    report = check_logs(tmp_path, since, tmp_path)
    assert report["checked"] is True
    assert Path(report["log_path"]) == path
    assert report["failures"] == []
    assert report["skipped_update"] is False
    assert report["ok"] is True


def test_check_logs_parses_a_copilot_failure_once(tmp_path):
    start = _local(2026, 10, 31, 10, 0)
    end = _local(2026, 10, 31, 10, 5)
    since = _local(2026, 10, 31, 9, 30)
    path = _write_copilot_log(
        tmp_path,
        start,
        end,
        [
            (start + timedelta(minutes=1), COPILOT_FAILURE),
            (start + timedelta(minutes=2), COPILOT_FAILURE),
        ],
    )

    report = check_logs(tmp_path, since, tmp_path)
    assert report["checked"] is True
    assert Path(report["log_path"]) == path
    assert len(report["failures"]) == 1
    assert report["skipped_update"] is False
    assert report["ok"] is False
    assert "1 UPDATEDB failure" in report["summary"]


def test_check_logs_detects_skipped_update_in_a_copilot_log(tmp_path):
    start = _local(2026, 10, 31, 10, 0)
    end = _local(2026, 10, 31, 10, 5)
    since = _local(2026, 10, 31, 9, 30)
    path = _write_copilot_log(
        tmp_path,
        start,
        end,
        [(start + timedelta(minutes=1), COPILOT_NO_CHANGE)],
    )

    report = check_logs(tmp_path, since, tmp_path)
    assert report["checked"] is True
    assert Path(report["log_path"]) == path
    assert report["skipped_update"] is True
    assert report["failures"] == []
    assert report["ok"] is False
    assert "custom file was unchanged" in report["summary"]


def test_copilot_success_lines_count_as_evidence_when_selecting(tmp_path):
    early_start = _local(2026, 10, 31, 10, 0)
    early_end = _local(2026, 10, 31, 10, 5)
    late_start = _local(2026, 10, 31, 10, 30)
    late_end = _local(2026, 10, 31, 10, 35)
    since = _local(2026, 10, 31, 9, 30)
    evidence = _write_copilot_log(
        tmp_path,
        early_start,
        early_end,
        [(early_start + timedelta(minutes=1), COPILOT_SUCCESS)],
    )
    _write_copilot_log(tmp_path, late_start, late_end, [])

    report = check_logs(tmp_path, since, tmp_path)
    assert Path(report["log_path"]) == evidence
    assert report["ok"] is True


def test_copilot_failure_after_since_qualifies_even_when_launch_is_before_since(tmp_path):
    start = _local(2026, 10, 31, 10, 0)
    failure_time = _local(2026, 10, 31, 10, 5)
    end = _local(2026, 10, 31, 10, 6)
    since = _local(2026, 10, 31, 10, 2)
    path = _write_copilot_log(
        tmp_path,
        start,
        end,
        [(failure_time, COPILOT_FAILURE)],
    )

    report = check_logs(tmp_path, since, tmp_path)
    assert report["checked"] is True
    assert Path(report["log_path"]) == path
    assert len(report["failures"]) == 1


def test_copilot_log_launch_beats_an_older_gui_filename(tmp_path):
    gui_start = _local(2026, 10, 31, 10, 0)
    gui_end = _local(2026, 10, 31, 10, 5)
    cp_start = _local(2026, 10, 31, 10, 30)
    cp_end = _local(2026, 10, 31, 10, 35)
    since = _local(2026, 10, 31, 9, 30)
    _write_gui_log(tmp_path, gui_start, gui_end, ["nothing to see"])
    cp = _write_copilot_log(tmp_path, cp_start, cp_end, [])

    report = check_logs(tmp_path, since, tmp_path)
    assert Path(report["log_path"]) == cp
    assert report["ok"] is True


def test_newer_copilot_log_beats_older_gui_log_even_with_gui_evidence(tmp_path):
    gui_start = _local(2026, 10, 31, 10, 0)
    gui_end = _local(2026, 10, 31, 10, 5)
    cp_start = _local(2026, 10, 31, 10, 30)
    cp_end = _local(2026, 10, 31, 10, 35)
    since = _local(2026, 10, 31, 9, 30)
    _write_gui_log(
        tmp_path,
        gui_start,
        gui_end,
        [
            f"#*:{_utc_tod(gui_start + timedelta(minutes=1))}   INFO - "
            f"{COPILOT_FAILURE}"
        ],
    )
    cp = _write_copilot_log(
        tmp_path,
        cp_start,
        cp_end,
        [(cp_start + timedelta(minutes=1), COPILOT_SUCCESS)],
    )

    report = check_logs(tmp_path, since, tmp_path)
    assert Path(report["log_path"]) == cp
    assert report["failures"] == []
    assert report["ok"] is True


def test_newer_gui_log_with_evidence_beats_an_older_copilot_log(tmp_path):
    cp_start = _local(2026, 10, 31, 10, 0)
    cp_end = _local(2026, 10, 31, 10, 5)
    gui_start = _local(2026, 10, 31, 10, 30)
    gui_end = _local(2026, 10, 31, 10, 35)
    since = _local(2026, 10, 31, 9, 30)
    _write_copilot_log(
        tmp_path,
        cp_start,
        cp_end,
        [(cp_start + timedelta(minutes=1), COPILOT_SUCCESS)],
    )
    gui = _write_gui_log(
        tmp_path,
        gui_start,
        gui_end,
        [
            f"#*:{_utc_tod(gui_start + timedelta(minutes=1))}   INFO - "
            f"{COPILOT_FAILURE}"
        ],
    )

    report = check_logs(tmp_path, since, tmp_path)
    assert Path(report["log_path"]) == gui
    assert len(report["failures"]) == 1
    assert report["ok"] is False


def test_plain_gui_log_does_not_hide_an_evidence_bearing_copilot_log(tmp_path):
    cp_start = _local(2026, 10, 31, 10, 0)
    cp_end = _local(2026, 10, 31, 10, 5)
    gui_start = _local(2026, 10, 31, 10, 40)
    gui_end = _local(2026, 10, 31, 10, 45)
    since = _local(2026, 10, 31, 9, 30)
    cp = _write_copilot_log(
        tmp_path,
        cp_start,
        cp_end,
        [(cp_start + timedelta(minutes=1), COPILOT_SUCCESS)],
    )
    _write_gui_log(tmp_path, gui_start, gui_end, ["nothing to see"])

    report = check_logs(tmp_path, since, tmp_path)
    assert Path(report["log_path"]) == cp
    assert report["ok"] is True


def test_copilot_log_finalized_after_since_but_started_before_is_not_selected(tmp_path):
    start = _local(2026, 10, 31, 10, 0)
    failure_time = _local(2026, 10, 31, 10, 5)
    end = _local(2026, 10, 31, 10, 20)
    since = _local(2026, 10, 31, 10, 10)
    _write_copilot_log(
        tmp_path,
        start,
        end,
        [(failure_time, COPILOT_FAILURE)],
    )

    report = check_logs(tmp_path, since, tmp_path)
    assert report["checked"] is False
    assert "No log found after the marker add" in report["summary"]


def test_copilot_log_content_start_after_since_is_selected(tmp_path):
    start = _local(2026, 10, 31, 10, 20)
    end = _local(2026, 10, 31, 10, 25)
    since = _local(2026, 10, 31, 10, 10)
    path = _write_copilot_log(
        tmp_path,
        start,
        end,
        [(start + timedelta(minutes=1), COPILOT_FAILURE)],
    )

    report = check_logs(tmp_path, since, tmp_path)
    assert report["checked"] is True
    assert Path(report["log_path"]) == path


def test_check_logs_selects_a_gui_log_when_it_is_the_only_source(tmp_path):
    start = _local(2026, 10, 31, 10, 0)
    end = _local(2026, 10, 31, 10, 5)
    since = _local(2026, 10, 31, 9, 30)
    line = (
        f"#*:{_utc_tod(start + timedelta(minutes=1))}   INFO - "
        f"{COPILOT_FAILURE}"
    )
    path = _write_gui_log(tmp_path, start, end, [line])

    report = check_logs(tmp_path, since, tmp_path)
    assert report["checked"] is True
    assert Path(report["log_path"]) == path
    assert len(report["failures"]) == 1
    assert report["ok"] is False


def test_unparsable_gui_log_is_ignored_by_check_logs(tmp_path):
    evidence = _local(2026, 10, 31, 10, 5)
    end = _local(2026, 10, 31, 10, 10)
    since = _local(2026, 10, 31, 9, 30)
    _write_unparsable_gui_log(tmp_path, end, evidence)

    report = check_logs(tmp_path, since, tmp_path)
    assert report["checked"] is False
    assert report["ok"] is False
    assert "No log found after the marker add" in report["summary"]


def test_unparsable_gui_log_does_not_win_over_a_valid_gui_log(tmp_path):
    valid_start = _local(2026, 10, 31, 10, 0)
    valid_end = _local(2026, 10, 31, 10, 5)
    bad_evidence = _local(2026, 10, 31, 10, 15)
    bad_end = _local(2026, 10, 31, 10, 20)
    since = _local(2026, 10, 31, 9, 30)
    valid = _write_gui_log(tmp_path, valid_start, valid_end, ["nothing to see"])
    _write_unparsable_gui_log(tmp_path, bad_end, bad_evidence)

    report = check_logs(tmp_path, since, tmp_path)
    assert report["checked"] is True
    assert Path(report["log_path"]) == valid
    assert report["failures"] == []
    assert report["ok"] is True

