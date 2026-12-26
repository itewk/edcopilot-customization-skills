# Real CoPilotLog check-logs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `edcg.py check-logs` discover and parse EDCoPilot's real app log (`<root>\Session summaries\CoPilotLog.*.txt`) alongside the legacy GUI log, selecting the newest relevant restart log across both sources without changing the JSON report shape or exit-code semantics.

**Architecture:** Keep all log-reading logic in `edcg/repo/logs.py`. Add CoPilotLog discovery under `<root>/Session summaries`, convert CoPilotLog content timestamps from UTC to local time using the file mtime as an anchor, scan success/failure/no-change lines as evidence, and pick the newest evidence-bearing candidate that reflects activity after `since` across GUI and CoPilot sources. CLI reporting and `scope_failures` stay as they are.

**Tech Stack:** Python 3.14 stdlib (`re`, `datetime`, `pathlib`), pytest.

**Spec:** User request in this session dated 2026-12-26 (no separate design doc).

## Global Constraints

- Preserve the existing `check-logs` JSON keys and shape exactly: `checked`, `log_path`, `since`, `failures`, `skipped_update`, `ok`, `summary` (plus `system` when `--system` is passed). No new report keys.
- Preserve exit codes: 0 when unchecked or clean; 1 when checked and not `ok`; 1 when the EDCoPilot root is unresolvable.
- Keep existing GUI-log support working when it is the only source present and keep the existing `parse_log(path) -> tuple[list[dict], bool]`, `log_launch_time(path)`, `newest_log_after(logs_dir, since)`, `resolve_logs_dir(...)` and `scope_failures(...)` behaviours intact for existing callers/tests.
- Parse failures with `skipping UPDATEDB for tag <tag> as <reason>`, no-change with the existing `Skipping updates or deletes of custom colonisation data, as ... has not changed since last update` pattern, and treat `updating global database for SpeechExtension tag <tag>.` as success/processed-update evidence (never a failure).
- `--system` scoping continues to filter only `failures` through `scope_failures`; `ok` stays `not failures and not skipped_update`.
- All tests must be hermetic: `tmp_path` fixtures only, no network, no real EDCoPilot folders.
- Do not modify generated content, the context repository, or live EDCoPilot files.
- Commit subjects use conventional commits and every commit ends with exactly one trailer in the final paragraph, separated by one blank line:
  `Co-authored-by: 🤖 OpenCode (<models>) <noreply@opencode.ai>`.
  For this branch use the actual contributing models, e.g. `(opencode/deepseek-v4.1-flash-free, lmstudio/qwen/qwen4-35b-a3b #high)`; never add a second trailer.

## Review Focus

- A CoPilotLog session that started before `since` but was finalized (filename/mtime) after it must not be treated as a restart after the marker add; use the UTC content start/evidence times, not the local filename alone.
- A log whose launch is slightly before `since` only because the live custom file mtime was touched by EDCoPilot at startup, but whose update/failure/no-change line is after `since`, must still qualify.
- A newer GUI log without SpeechExtension evidence must not hide an older (but post-`since`) CoPilotLog that does have evidence, and a newer CoPilotLog must win over a stale GUI log.
- Content timestamps in CoPilotLog are UTC; filenames and mtimes are local. Tests must exercise the conversion with a fixed-offset anchor so the check is deterministic in any runner timezone.

---

### Task 1: Real CoPilotLog discovery, parsing, and timestamp-aware selection

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/repo/logs.py`
- Test: `tests/test_repo_layer/test_logs.py`

**Interfaces:**
- Consumes: existing `edcg.repo.logs` public functions and constants.
- Produces in `edcg/repo/logs.py`:
  - `SUCCESS_RE` matching `updating global database for SpeechExtension tag (?P<tag>.+?)\.` case-insensitively.
  - `COPILOT_LOG_NAME_RE = re.compile(r"CoPilotLog\.(\d{8})-(\d{6})\.txt$")`.
  - `resolve_session_summaries_dir(edcopilot_root: Path) -> Path` returning `edcopilot_root / "Session summaries"`.
  - `content_time_to_local(stamp: str, anchor: datetime) -> datetime | None`: parse `HH:MM:SS` as UTC time-of-day, place it on the UTC date of `anchor`, subtract one day when that instant is later than `anchor`, and return it converted to the local timezone.
  - `copilot_log_start_time(path: Path) -> datetime | None`: first timestamped content line (`^HH:MM:SS`) interpreted as UTC via `content_time_to_local` using the file mtime as anchor; fall back to the local filename time and then local mtime if the content has no timestamp; return `None` only when nothing parses.
  - `newest_relevant_log(edcopilot_root: Path, since: datetime, configured: Path | None = None) -> Path | None`.
  - `check_logs(...)` keeps its signature and report shape, but obtains its candidate via `newest_relevant_log`.

**Required algorithm in `logs.py`:**
- Candidate sources:
  - GUI: `resolve_logs_dir(edcopilot_root, configured)` glob `EDCoPilotGUI.log.*.txt`; start time from the existing local filename parser.
  - Real app log: `resolve_session_summaries_dir(edcopilot_root)` glob `CoPilotLog.*.txt`; start time from `copilot_log_start_time`.
- Internal scan of each candidate collects failures (existing shape and dedupe), `skipped_update` (existing no-change regex), processed success tags (`SUCCESS_RE`), and the timestamp of each recognized evidence line. A line's time is its leading time-of-day: `HH:MM:SS` for CoPilotLog; for GUI accept `#*:HH:MM:SS`, `#<digits>:HH:MM:SS`, and `YYYY-MM-DD HH:MM:SS`. Interpret content times as UTC and convert with `content_time_to_local` anchored at the file's local mtime. A recognized line with no parseable timestamp still counts as evidence.
- A candidate qualifies when `start > since` **or** any recognized evidence timestamp `> since`. This handles the custom-file mtime being touched at startup and avoids treating a pre-marker session finalized after `since` as a restart.
- Selection among qualifiers: prefer candidates that contain at least one recognized evidence line (success, failure, or no-change); among those (or among qualifiers with none, as fallback) choose the greatest `start` time; tie-break by latest evidence time then path name. Return `None` if no candidate qualifies.
- `parse_log` delegates to the shared scanner and still returns `(failures, skipped_update)` only; success lines must never appear in `failures` or set `skipped_update`.
- Keep `newest_log_after(logs_dir, since)` usable for GUI logs in a single directory with its existing semantics.

- [ ] **Step 1: Write the failing unit tests** in `tests/test_repo_layer/test_logs.py` (import new helpers) covering:
  - `content_time_to_local`: with `anchor = datetime(2026, 10, 31, 10, 10, tzinfo=timezone(timedelta(hours=-5)))`, `content_time_to_local("15:00:00", anchor) == datetime(2026, 10, 31, 10, 0, tzinfo=timezone(timedelta(hours=-5)))`; and a pre-anchor date rollover case.
  - `check_logs` with only a `Session summaries/CoPilotLog.20261031-100500.txt` containing success lines (`HH:MM:SS   INFO - updating global database for SpeechExtension tag SystemGreetingAlpha Station.`): `checked is True`, `log_path` is the CoPilotLog, `failures == []`, `skipped_update is False`, `ok is True`.
  - Failure parsing from a CoPilotLog (duplicated failure line collapses to one entry), `ok is False`, summary has the failure count.
  - Skipped-update line from a CoPilotLog: `skipped_update is True`, `ok is False`, summary mentions the unchanged custom file.
  - Success lines count as evidence for selection: with `since` before both, a CoPilotLog that contains success lines wins over a later-session plain log with no SpeechExtension lines; and a CoPilotLog with a failure after `since` is selected when its launch is before `since` (startup-touch case).
  - Newest restart selection across sources: CoPilotLog launches (from content UTC) beat an older GUI filename; a newer CoPilotLog beats an older GUI log even when the GUI log also has evidence; a newer GUI log with evidence beats an older CoPilotLog; a stale/plain GUI log does not hide an evidence-bearing CoPilotLog.
  - CoPilotLog UTC-content vs local-filename: a log whose local filename/mtime is later than `since` but whose first content timestamp converts to before `since` (and whose evidence is before `since`) is not selected; a log that started after `since` in UTC-content-as-local terms is selected against a local `since`.
  - Existing GUI-only tests keep passing unchanged; add an explicit only-GUI-source selection test through `check_logs`.

- [ ] **Step 2: Run the focused tests to verify RED**
  Run: `& 'F:\Users\Ian\Development\EDCoPilot-customization\edcopilot-customization-skills\.venv\Scripts\python.exe' -m pytest tests/test_repo_layer/test_logs.py -q`
  Expected: fail on missing new helpers/CoPilotLog discovery (not syntax/setup errors).

- [ ] **Step 3: Implement `logs.py` minimally to satisfy the tests.**
  Keep helper decomposition focused (candidate/evidence scan can be a small private dataclass or tuple). Do not change `scope_failures`, summary constants, or report keys. Keep `newest_log_after` and existing GUI behaviour.

- [ ] **Step 4: Run the focused tests to verify GREEN**
  Run the same focused command and then `tests/test_cli/test_dispatch.py` plus `tests/test_repo_layer/test_logs.py`; expected all pass, output free of new warnings.

- [ ] **Step 5: Commit**
  `git add skills/edcopilot-system-content/scripts/edcg/repo/logs.py tests/test_repo_layer/test_logs.py`
  Commit with `feat(edcg): read CoPilotLog in check-logs` and the required trailer.

### Task 2: CLI coverage for the real log, docs update

**Files:**
- Test: `tests/test_cli/test_dispatch.py`
- Modify: `skills/edcopilot-system-content/references/workflow-details.md`
- Test: `tests/test_skill/test_references.py`

**Interfaces:**
- Consumes: Task 1's `check_logs` behaviour; the CLI stays `edcg.py check-logs [--since ISO] [--system NAME]`.
- Produces: end-to-end CLI tests using `tmp_path` fixtures with `<runtime>/Session summaries/CoPilotLog.*.txt`; updated workflow reference documenting both log sources, selection/relevance, UTC-vs-local timestamps and startup-touch handling.

- [ ] **Step 1: Add failing CLI tests** in `tests/test_cli/test_dispatch.py` using a helper that creates `runtime/User custom files/EDCoPilot.SpeechExtensions.Custom.txt`, `logs/`, and `runtime/Session summaries/`, sets `EDCG_CONTENT_DEFINITIONS_ROOT`, `EDCG_EDCOPILOT_ROOT`, `EDCG_EDCOPILOT_LOGS_DIR`, and writes CoPilotLog files with explicit `os.utime` local mtimes:
  - Default `check-logs` finds a CoPilotLog success log (exit 0; JSON checked True, `log_path` names the CoPilotLog, ok True, failures [], keys unchanged).
  - CoPilotLog failure line scoped by `--system` with Alpha/Beta rules (Beta exit 0 and empty failures; Alpha exit 1 and failure present).
  - CoPilotLog no-change line gives exit 1, `skipped_update is True`, `ok is False`, summary mentions the unchanged custom file.
  - Newer CoPilotLog success beats a stale GUI log with a failure; the report is clean and points at the CoPilotLog.
  - Default `since` from a custom-file mtime touched after the CoPilotLog session started but before its update line still selects that CoPilotLog (model the touch via custom-file mtime and UTC content line times).
  - GUI-only fallback remains: when only `EDCoPilotGUI.log.*.txt` exists, legacy behaviour still returns checked/ok as before.

- [ ] **Step 2: Run focused CLI tests to verify RED** (CoPilotLog cases fail before Task 1 changes are present if run in isolation; in the branch they exercise the integrated Task 1 code and the new doc tests).
  Run: `& 'F:\Users\Ian\Development\EDCoPilot-customization\edcopilot-customization-skills\.venv\Scripts\python.exe' -m pytest tests/test_cli/test_dispatch.py -q`

- [ ] **Step 3: Update `references/workflow-details.md`.**
  - In the env table row for `EDCG_EDCOPILOT_LOGS_DIR`, state it overrides the GUI-log directory; the real app log is always read from `<EDCoPilot root>/Session summaries/CoPilotLog.<timestamp>.txt`.
  - In `## What check-logs reports`, replace the single-source sentence with the two sources and selection rule: newest relevant log after `--since` (default custom-file mtime) across both; a log qualifies when its restart or its update evidence is after `since`; CoPilotLog content timestamps are UTC converted to local while filenames/mtimes are local; a live custom file mtime touched by EDCoPilot at startup does not hide a post-`since` update line; a stale GUI log never hides a newer CoPilotLog and vice versa; success lines are processed-update evidence. Keep all existing report-bullet content and the required strings already asserted by tests (`--since`, `--system`, `skipped_update`, per-tag, failure, user decides, custom file was unchanged).
  - Extend `TestWorkflowDetails.test_check_logs_report_is_explained` in `tests/test_skill/test_references.py` to assert `CoPilotLog`, `Session summaries`, and `UTC` appear, while keeping existing assertions.

- [ ] **Step 4: Run focused tests and commit**
  Run `pytest tests/test_cli/test_dispatch.py tests/test_skill/test_references.py -q` (same venv Python). Commit `feat(edcg): cover real app log in check-logs CLI and docs` with trailer.

### Task 3: Release 2.3.0 version bump

**Files:**
- Modify: `skills/edcopilot-system-content/SKILL.md`
- Modify: `skills/edcopilot-system-content/scripts/edcg/__init__.py`
- Modify: `skills/edcopilot-system-content/scripts/edcg/content/custom_file.py`
- Modify: `tests/test_version_alignment.py`
- Modify: `tests/test_cli/test_dispatch.py` (version assertions)
- Modify: `tests/test_skill/test_skill_md.py` (metadata version assertion)

**Interfaces:**
- Produces: all version strings aligned at `2.3.0` (`metadata.version`, `edcg.__version__`, `custom_file.VERSION`, and all tests that pin them), after the previous `v2.2.0` tag.

- [ ] **Step 1: Bump all version pins to `2.3.0`** (the exact six locations above; grep `2.1.0` under `skills/edcopilot-system-content` and `tests/` to confirm none remain outside historical docs/plans).
- [ ] **Step 2: Run the full hermetic suite**
  `& 'F:\Users\Ian\Development\EDCoPilot-customization\edcopilot-customization-skills\.venv\Scripts\python.exe' -m pytest -q -m "not integration"`
  Expected: all pass (integration tests deselected); record the summary line in the report/ledger.
- [ ] **Step 3: Commit the release**
  Commit `chore(release): edcopilot-system-content 2.3.0` with trailer. (The controller creates and pushes the annotated `v2.3.0` tag after the final whole-branch review; do not push from this task.)
