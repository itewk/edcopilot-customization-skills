# Shared Speech-Extension Core Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extract the duplicated Python of the speech-extension skills (attribution, runtime git, file/CLI/config helpers, and the edcpe/edcfc/edcsc-events writer and validator engines) into a canonical stdlib-only `edcshared` package stamped into each skill, with byte-identical behaviour and existing tests unchanged.

**Architecture:** `shared/edcshared/` is the canonical source; `tools/stamp_shared.py` copies it byte-for-byte into `skills/<skill>/scripts/edcshared/` for the four speech-extension skills (`edcph`, `edcpe`, `edcfc`, `edcsc`). Each skill module keeps its import path, public names, signatures, constants and monkeypatch-visible globals and delegates to `edcshared`. A hash-based drift test pins the copies. `edcg` is untouched. No PyPI, no pip dependency, no build step.

**Tech Stack:** Python 3.14 stdlib only; pytest; subprocess `git`.

**Spec:** `docs/superpowers/specs/2026-12-30-shared-speech-core-design.md` (evidence: `docs/reviews/2026-12-30-skill-code-overlap-review.md`)

## Global Constraints

- **Interpreter:** the worktree has no `.venv`; run everything with
  `F:\Users\Ian\Development\EDCoPilot-customization\edcopilot-customization-skills\.venv\Scripts\python.exe`
  (`python` on PATH is the Windows Store stub). All paths below are relative to
  the worktree root `C:\Users\Ian\.local\share\opencode\worktree\91bc86\shared-speech-core`.
- **Existing tests are the compatibility oracle:** do NOT modify any existing test file. All 2,931 hermetic tests in `tests/` (`pytest -q -m "not integration"`) must pass after every task.
- **Behaviour is byte-identical:** preserve every error message, finding code/order/message, exit code, CLI text, commit subject, backup name, newline/BOM rule, and output byte.
- **`edcshared` is stdlib-only:** no third-party imports, no network, no imports of any `edc*` skill package. Canonical and stamped copies are byte-identical.
- **No `assets` in shared code and no parent-counting:** no file under `shared/edcshared/` (or stamped copies) contains the literal `assets` or `parents[`; asset paths stay in skill adapters. (Existing guard: `tests/test_rules_layer/test_data_loading.py` scans edcg only; `tests/test_shared/test_stamp_drift.py` guards shared.)
- **Stamped copies participate in all four speech-extension skills** (`edcopilot-canned-phrases`, `edcopilot-copilot-events`, `edcopilot-fleet-carrier-chatter`, `edcopilot-space-station-chatter`); `edcopilot-system-content` is never touched or stamped.
- **Preserve test-visible names and patch points:** keep every module path, imported symbol and module-level helper name; keep monkeypatch targets live: `writer._utc_stamp`, `writer._atomic_write_bytes`, `writer._backup`, `writer.commit_live_file`, `events_writer._utc_stamp`, `events_writer.commit_live_file`, `runtime_git.subprocess`, `config.tempfile`, `cli.push_family`/`cli.push_events_family`, `cli.save_rules`/`cli.save_events_rules`. Hooks must resolve skill-module globals at call time (lambda/closure), never capture the function at import time.
- **No sibling-skill strings in `edcpe/write/writer.py`:** `tests/test_copilot_events/test_writer.py::test_write_content_has_no_sibling_skill_strings` asserts the file contains neither `edcfc` nor `fleet-carrier` (case-insensitive). Keep it a thin adapter with no sibling names in comments/docstrings.
- **`RELEASE_VERSION` stays `3.2.0`;** no version bumps; `skills-ref validate` still passes; `SKILL.md` bodies stay <500 lines.
- **Commits:** conventional subject; final paragraph separated by one blank line is exactly
  `Co-authored-by: 🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>`.
- **After every shared-package edit:** run `python tools/stamp_shared.py` to re-stamp all four skills before committing.

## Review Focus

1. Tests that monkeypatch skill-module internals (`writer._utc_stamp`, `_atomic_write_bytes`, `_backup`, `commit_live_file`, `runtime_git.subprocess.run`, `config.tempfile.mkstemp`) must still intercept execution after the implementation moves to `edcshared`.
2. `edcsc` has two families: space chatter uses `RUNTIME_COMMIT_SUBJECT`, station events use `EVENTS_RUNTIME_COMMIT_SUBJECT` and back up under `<backup_dir>/backups/`; adapters must bind the right subject/dir per family.
3. `edcph` has no TOML config file, no attribution parser, and no git runtime; shared config helpers must not add the config-file fallback to it, and its direct (non-atomic) writes stay direct.
4. Error messages that embed skill script names (`edcpe.py`, `edcfc.py`, `edcsc.py`), tag-kind wording, owned-tag counts, and attribution skill names must be reproduced verbatim.
5. Windows newline/BOM/encoding behaviour: `dominant_newline` (`os.linesep` for a new file, CRLF when at least as common as LF), one-BOM tolerance on read, no BOM on write, and backup collision suffix `-1`, `-2`, ...

---

### Task 1: Shared package scaffolding, attribution + runtime-git extraction, stamp tooling

**Files:**
- Create: `shared/edcshared/__init__.py`, `shared/edcshared/attribution.py`, `shared/edcshared/runtime_git.py`
- Create: `tools/stamp_shared.py`
- Modify: `skills/edcopilot-copilot-events/scripts/edcpe/common/attribution.py`, `.../edcpe/write/runtime_git.py`
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/common/attribution.py`, `.../edcfc/write/runtime_git.py`
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/common/attribution.py`, `.../edcsc/write/runtime_git.py`
- Create stamped copies: `skills/{edcopilot-canned-phrases,edcopilot-copilot-events,edcopilot-fleet-carrier-chatter,edcopilot-space-station-chatter}/scripts/edcshared/` (generated by the stamp tool)
- Create: `tests/test_shared/__init__.py`, `tests/test_shared/conftest.py`, `tests/test_shared/test_attribution.py`, `tests/test_shared/test_runtime_git.py`, `tests/test_shared/test_stamp_drift.py`

**Interfaces:**
- Produces `edcshared.attribution` (stdlib only):
  - `PROMPTED_BY_PREFIX = "<!-- Prompted-By:"`, `AUTHORED_BY_PREFIX = "<!-- Authored-By:"`
  - `@dataclass(frozen=True) class Attribution: prompted_by: str; model: str; thinking_level: str; skill: str; version: str`
  - `marker_field(value: str | None) -> str` — CR/LF → space, strip, blank/None → `"unknown"`
  - `render_attribution(prompted_by, model, thinking_level, version, *, skill: str) -> tuple[str, str]`
  - `parse_attribution(comment_run: Sequence[str], *, skill: str) -> tuple[str, Attribution | None]`
  - Bodies are the current three copies verbatim with `ATTRIBUTION_SKILL` replaced by the `skill` parameter.
- Produces `edcshared.runtime_git` (stdlib only, `subprocess`):
  - `_GIT_FIX` (current string), `class PushError(Exception)` (`error`, `fix`), `_run_git(repo_root, *args)`, `_detail(result)`, `is_git_repo(path)`, `dirty_entries(repo_root)`, `unstage_live_file(repo_root, live_path)`, `_relative_live_path(live_path, repo_root)`
  - `ensure_clean(repo_root: Path, *, tool: str) -> None`
  - `validate_co_author(co_author: str | None, repo_root: Path, *, tool: str) -> str`
  - `commit_live_file(repo_root: Path, live_path: Path, co_author: str, subject: str, *, tool: str) -> str`
  - `tool` is the script name (`"edcpe.py"`/`"edcfc.py"`/`"edcsc.py"`) and is interpolated into the exact current messages: `"...and push again; {tool} push commits only the live custom file and refuses to sweep other changes"`, `'rerun {tool} push --co-author "<harness> (<models>) <email>" with the Co-authored-by trailer value'`, `'pass one trailer line value with {tool} push --co-author "<harness> (<models>) <email>"'`. Everything else is unchanged from the current copies.
- Skill adapters keep exact public surface:
  - attribution adapter: `ATTRIBUTION_SKILL`, `PROMPTED_BY_PREFIX`, `AUTHORED_BY_PREFIX`, `Attribution`, `_marker_field`, `render_attribution(prompted_by, model, thinking_level, version)`, `parse_attribution(comment_run)` delegating with `skill=ATTRIBUTION_SKILL`.
  - runtime_git adapter: `RUNTIME_COMMIT_SUBJECT` (edcsc also `EVENTS_RUNTIME_COMMIT_SUBJECT = "feat: deploy station events custom file"`), `PushError`, `_GIT_FIX`, `_run_git`, `_detail`, `is_git_repo`, `dirty_entries`, `ensure_clean(repo_root)`, `validate_co_author(co_author, repo_root)`, `_relative_live_path`, `commit_live_file(repo_root, live_path, co_author, subject=RUNTIME_COMMIT_SUBJECT)`, `unstage_live_file`, and `import subprocess` (so `runtime_git.subprocess.run` patching resolves).
- `tools/stamp_shared.py`: stdlib CLI, `--check` mode; canonical `shared/edcshared/`, participants listed above; copies every canonical file (excluding `__pycache__`, `*.pyc`) into `<skill>/scripts/edcshared/`, deletes stale files, prints a summary; `--check` exits 1 on missing/extra/different files and 0 when clean. Path resolution is relative to the script (`Path(__file__).resolve().parents[1]`), never cwd.

- [ ] **Step 1: Write the failing shared tests.**

`tests/test_shared/__init__.py`: empty.
`tests/test_shared/conftest.py`:

```python
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHARED = REPO_ROOT / "shared"
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))
```

`tests/test_shared/test_attribution.py`:

```python
from edcshared.attribution import Attribution, marker_field, parse_attribution, render_attribution

SKILL = "edcopilot-test-skill"

def test_render_and_parse_round_trip():
    prompted, authored = render_attribution("CMDR Jane", "deepseek-v4.1-flash", "high", "3.2.0", skill=SKILL)
    assert prompted == "<!-- Prompted-By: CMDR Jane"
    assert authored == f"<!-- Authored-By: 🤖 OpenCode (deepseek-v4.1-flash#high) using {SKILL}@3.2.0"
    state, parsed = parse_attribution([prompted, authored], skill=SKILL)
    assert state == "valid"
    assert parsed == Attribution("CMDR Jane", "deepseek-v4.1-flash", "high", SKILL, "3.2.0")

def test_parse_wrong_skill_is_invalid_and_absent_is_none():
    prompted, authored = render_attribution("C", "m", "high", "3.2.0", skill="other-skill")
    assert parse_attribution([prompted, authored], skill=SKILL) == ("invalid", None)
    assert parse_attribution(["<!-- plain comment -->"], skill=SKILL) == ("none", None)

def test_marker_field_normalizes_and_model_hash_round_trips():
    assert marker_field(None) == "unknown"
    assert marker_field("   ") == "unknown"
    assert marker_field("a\r\nb") == "a  b"
    prompted, authored = render_attribution("C", "model#v2", "max", "3.2.0", skill=SKILL)
    state, parsed = parse_attribution([prompted, authored], skill=SKILL)
    assert (state, parsed.model, parsed.thinking_level) == ("valid", "model#v2", "max")
```

`tests/test_shared/test_runtime_git.py`:

```python
import pytest
from edcshared.runtime_git import PushError, dirty_entries, is_git_repo, validate_co_author

def test_is_git_repo_requires_dot_git_in_the_folder(tmp_path):
    assert is_git_repo(tmp_path) is False
    (tmp_path / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    assert is_git_repo(tmp_path) is True

def test_validate_co_author_names_the_tool_and_rejects_multiline(tmp_path):
    with pytest.raises(PushError) as excinfo:
        validate_co_author("  ", tmp_path, tool="edcpe.py")
    assert "edcpe.py push --co-author" in excinfo.value.fix
    with pytest.raises(PushError):
        validate_co_author("a\nb", tmp_path, tool="edcpe.py")
    assert validate_co_author("  🤖 OpenCode (m) <e>  ", tmp_path, tool="edcpe.py") == "🤖 OpenCode (m) <e>"

def test_dirty_entries_outside_a_repo_raises_push_error(tmp_path):
    with pytest.raises(PushError) as excinfo:
        dirty_entries(tmp_path)
    assert "cannot read the git status" in excinfo.value.error
```

`tests/test_shared/test_stamp_drift.py`:

```python
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL = REPO_ROOT / "shared" / "edcshared"
PARTICIPANTS = (
    "edcopilot-canned-phrases",
    "edcopilot-copilot-events",
    "edcopilot-fleet-carrier-chatter",
    "edcopilot-space-station-chatter",
)

def _files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }

def test_canonical_shared_package_exists():
    assert CANONICAL.is_dir()
    assert _files(CANONICAL)

def test_every_stamped_copy_matches_canonical_bytes():
    canonical = _files(CANONICAL)
    for skill in PARTICIPANTS:
        stamped = REPO_ROOT / "skills" / skill / "scripts" / "edcshared"
        assert stamped.is_dir(), stamped
        assert _files(stamped) == canonical, skill

def test_shared_sources_have_no_asset_paths_or_parent_counting():
    for name, data in _files(CANONICAL).items():
        if name.endswith(".py"):
            text = data.decode("utf-8")
            assert "assets" not in text, name
            assert "parents[" not in text, name

def test_stamp_check_mode_passes_on_the_repo():
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "stamp_shared.py"), "--check"],
        cwd=REPO_ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
```

Run: `python -m pytest tests/test_shared -q` — expected FAIL (`ModuleNotFoundError: edcshared` / missing tool).

- [ ] **Step 2: Implement `shared/edcshared/` modules.** Create `__init__.py` (docstring: shared stdlib-only helpers; canonical source is stamped into each skill by `tools/stamp_shared.py`; do not add asset paths or parent-counting). Implement `attribution.py` and `runtime_git.py` with the exact current logic and the interfaces above.

- [ ] **Step 3: Replace the six skill modules with thin adapters** preserving every name/signature listed in Interfaces (keep the module docstring summary where useful; no behaviour left in the adapters besides binding constants and forwarding). For `edcsc` keep both `RUNTIME_COMMIT_SUBJECT` and `EVENTS_RUNTIME_COMMIT_SUBJECT`. Verify with `python -m pytest tests/test_copilot_events/test_attribution.py tests/test_fleet_carrier_chatter/test_attribution.py tests/test_space_chatter/test_events_attribution.py tests/test_space_chatter/test_push.py -q` (and the edcfc/edcpe push suites where relevant).

- [ ] **Step 4: Implement `tools/stamp_shared.py` and stamp.** Run `python tools/stamp_shared.py` then `python tools/stamp_shared.py --check`; expected: check exits 0 and four stamped copies exist.

- [ ] **Step 5: Run the full hermetic suite.** `python -m pytest -q -m "not integration"` — expected: all pass (2931 passed, 1 skipped, 9 deselected + the new shared tests). Output for the new tests must be pristine.

- [ ] **Step 6: Commit.** `git add -A` then `git commit -m "refactor: extract shared attribution and runtime-git helpers"` with the required trailer.

---

### Task 2: Shared `fileio` helpers

**Files:**
- Create: `shared/edcshared/fileio.py`
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/write/writer.py`
- Modify: `skills/edcopilot-copilot-events/scripts/edcpe/write/writer.py`
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/write/writer.py`
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/write/writer.py` and `.../edcsc/write/events_writer.py` (backup call, or keep its current form: it must use the shared `backup_bytes`)
- Create: `tests/test_shared/test_fileio.py`
- Re-stamp (4 skills)

**Interfaces:**
- Produces `edcshared.fileio` (stdlib only):
  - `BOM = b"\xef\xbb\xbf"`
  - `provenance_field(value) -> str` (same body as current `_provenance_field`/`_marker_field`)
  - `normalize_provenance(value: dict | None, default_prompted_by: str | None) -> dict` — the edcpe/edcfc body (with `isinstance` guard), key order `prompted_by`, `model`, `thinking_level`
  - `existing_file_text(path: Path) -> str | None` — `path.read_bytes().decode("utf-8-sig")`, `FileNotFoundError → None` (equivalent to edcsc's BOM removeprefix)
  - `dominant_newline(text: str | None) -> str` — `None`/no newlines → `os.linesep`; `"\r\n"` if `crlf >= lf` else `"\n"`
  - `atomic_write_bytes(path: Path, data: bytes) -> None` — exact current temp-sibling + `os.replace` body
  - `utc_stamp() -> str` — `datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")`
  - `backup_bytes(raw: bytes, backup_dir: Path, *, base_name: str, stamp: str) -> Path` — `mkdir(parents=True, exist_ok=True)`, path `{base_name}.{stamp}.txt`, collision suffix `-1`, `-2`, ... (counter starts at 1), `write_bytes(raw)`, return path. `backup_dir` is the final directory (the caller's wrapper adds `"backups"` where the skill currently does).
  - `refresh_readme(readme_path: Path, template_path: Path, *, atomic: bool = False) -> None` — read template bytes; `atomic=True` → `atomic_write_bytes`; `atomic=False` → `mkdir(parents=True, exist_ok=True)` + `write_bytes`.
- Skill writer changes (keep every name, signature, constant and monkeypatch point; existing tests must pass unchanged):
  - `edcph/write/writer.py`: `_marker_field = provenance_field`; `_dominant_newline = dominant_newline`; `_backup(raw, state_dir)` wrapper → `backup_bytes(raw, state_dir / "backups", base_name=_BACKUP_BASE, stamp=utc_stamp())`; `refresh_generated_readme(readme_path)` → `refresh_readme(readme_path, _ASSET, atomic=False)`; direct `write_bytes` calls stay direct.
  - `edcpe/write/writer.py`: aliases `_provenance_field = provenance_field`, `_normalize_provenance = normalize_provenance`, `_existing_family_text = existing_file_text`, `_dominant_newline = dominant_newline`, `_atomic_write_bytes = atomic_write_bytes`, `_utc_stamp = utc_stamp`; `_backup_events(raw, backup_dir)` → `backup_bytes(raw, backup_dir, base_name=_BACKUP_BASE_EVENTS, stamp=_utc_stamp())` (no `"backups"` subdir — callers pass `<state>/backups`); `refresh_generated_readme(readme_path)` → `refresh_readme(readme_path, _ASSET, atomic=True)`.
  - `edcfc/write/writer.py`: same aliases; `_backup_events(raw, backup_dir)` → `backup_bytes(raw, backup_dir / "backups", base_name=_BACKUP_BASE_EVENTS, stamp=_utc_stamp())`; `refresh_generated_readme` → `refresh_readme(readme_path, _ASSET, atomic=False)`.
  - `edcsc/write/writer.py`: same aliases; `_backup(raw, backup_dir)` → `backup_bytes(raw, backup_dir / "backups", base_name=_BACKUP_BASE, stamp=_utc_stamp())`; `refresh_generated_readme` → `refresh_readme(readme_path, _ASSET, atomic=False)`.
  - `edcsc/write/events_writer.py`: keep its imported names (`_atomic_write_bytes`, `_dominant_newline`, `_existing_family_text`, `_normalize_provenance`, `_utc_stamp` from `edcsc.write.writer`) and change `_backup_events(raw, backup_dir)` to `backup_bytes(raw, backup_dir / "backups", base_name=_BACKUP_BASE_EVENTS, stamp=_utc_stamp())`, importing `backup_bytes` from `edcshared.fileio`. Do NOT replace `_utc_stamp` references with `edcsc.write.writer._utc_stamp()` — keep the module-global lookup so `monkeypatch.setattr(events_writer, "_utc_stamp", ...)` still works.
  - Keep `_ASSET = Path(__file__).resolve().parents[3] / "assets" / "generated-readme.md"` and `_BOM`/`_BACKUP_BASE*` constants in the skill modules.

- [ ] **Step 1: Write `tests/test_shared/test_fileio.py`** with these assertions:

```python
import os
from edcshared.fileio import (
    atomic_write_bytes, backup_bytes, dominant_newline, existing_file_text,
    normalize_provenance, provenance_field, refresh_readme, utc_stamp,
)

def test_dominant_newline_rules():
    assert dominant_newline(None) == os.linesep
    assert dominant_newline("no newline") == os.linesep
    assert dominant_newline("a\r\nb\r\nc\n") == "\r\n"
    assert dominant_newline("a\nb\nc\r\n") == "\n"

def test_existing_file_text_strips_one_bom_and_missing_is_none(tmp_path):
    path = tmp_path / "f.txt"
    path.write_bytes(b"\xef\xbb\xbfhi")
    assert existing_file_text(path) == "hi"
    assert existing_file_text(tmp_path / "missing") is None

def test_atomic_write_bytes_writes_and_leaves_no_temp(tmp_path):
    target = tmp_path / "sub" / "out.txt"
    atomic_write_bytes(target, b"data")
    assert target.read_bytes() == b"data"
    assert sorted(p.name for p in (tmp_path / "sub").iterdir()) == ["out.txt"]

def test_backup_bytes_stamp_and_collision_suffix(tmp_path):
    first = backup_bytes(b"one", tmp_path, base_name="X", stamp="20260101T000000")
    second = backup_bytes(b"two", tmp_path, base_name="X", stamp="20260101T000000")
    assert first.name == "X.20260101T000000.txt" and first.read_bytes() == b"one"
    assert second.name == "X.20260101T000000-1.txt" and second.read_bytes() == b"two"

def test_refresh_readme_plain_and_atomic(tmp_path):
    template = tmp_path / "tpl.md"
    template.write_bytes(b"# tpl\n")
    plain = tmp_path / "plain" / "README.md"
    refresh_readme(plain, template)
    assert plain.read_bytes() == b"# tpl\n"
    atomic = tmp_path / "atomic" / "README.md"
    refresh_readme(atomic, template, atomic=True)
    assert atomic.read_bytes() == b"# tpl\n"

def test_provenance_helpers():
    assert provenance_field(None) == "unknown"
    assert normalize_provenance({"model": "m"}, "CMDR") == {
        "prompted_by": "CMDR", "model": "m", "thinking_level": "unknown",
    }

def test_utc_stamp_shape():
    stamp = utc_stamp()
    assert len(stamp) == 15 and stamp[8] == "T" and stamp.isalnum()
```

Run: `python -m pytest tests/test_shared/test_fileio.py -q` — expected FAIL (module missing).

- [ ] **Step 2: Implement `shared/edcshared/fileio.py`** exactly as in Interfaces; re-stamp.

- [ ] **Step 3: Update the four writers + edcsc events_writer** as detailed in Interfaces; re-stamp; run targeted suites:
  `python -m pytest tests/test_canned_phrases/test_write.py tests/test_canned_phrases/test_push.py tests/test_copilot_events/test_writer.py tests/test_copilot_events/test_push.py tests/test_fleet_carrier_chatter/test_writer.py tests/test_fleet_carrier_chatter/test_push.py tests/test_space_chatter/test_writer.py tests/test_space_chatter/test_push.py tests/test_space_chatter/test_events_writer.py tests/test_space_chatter/test_events_push.py tests/test_assets/test_generated_readme.py -q`.
  Expected: all pass (monkeypatch tests included: `test_push_backup_collision_suffix`, `test_push_family_unchanged_live_is_noop`).

- [ ] **Step 4: Run the full hermetic suite** (`python -m pytest -q -m "not integration"`); expected all pass.

- [ ] **Step 5: Commit**: `refactor: extract shared file-io helpers` + trailer.

---

### Task 3: Shared `config` helpers

**Files:**
- Create: `shared/edcshared/config.py`
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/common/config.py`
- Modify: `skills/edcopilot-copilot-events/scripts/edcpe/common/config.py`
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/common/config.py`
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/common/config.py`
- Create: `tests/test_shared/test_config.py`
- Re-stamp (4 skills)

**Interfaces:**
- Produces `edcshared.config` (stdlib only: `os`, `tempfile`, `tomllib`, `pathlib`, typing):
  - `DEFAULT_EDCOPILOT_ROOT = Path("C:/EDCoPilot")`, `CUSTOM_FILES_DIR_NAME = "User custom files"`
  - `env_value(env, name) -> str | None` — case-insensitive key match, `value or None` (empty string unset; no strip)
  - `first_env(env, names: tuple[str, ...]) -> tuple[str, str] | None`; `first_env_value(env, names) -> str | None`
  - `content_root(env, names) -> Path` — first env value as Path else `Path.cwd()` (cwd at call time)
  - `content_root_source(env, names) -> str` — matching env name else `"default"`
  - `load_config(path: Path) -> dict` — `tomllib.loads(path.read_text(encoding="utf-8"))`, catching `(OSError, tomllib.TOMLDecodeError, UnicodeDecodeError)` → `{}`
  - `configured_edcopilot_root(env, *, content_root_fn, load_config_fn) -> Path | None` — exact current body; relative paths joined onto `content_root_fn(env)`
  - `edcopilot_root(env, *, env_names, default_root, configured_root_fn=None) -> Path` — env value; else `configured_root_fn(env)` when not None; else `default_root`
  - `edcopilot_root_source(env, *, env_names, configured_root_fn=None) -> str` — env name, else `"config"` when `configured_root_fn(env)` is not None, else `"default"`
  - `custom_files_dir(root: Path, dir_name: str = CUSTOM_FILES_DIR_NAME) -> Path` → `root / dir_name`
  - `state_dir(env, *, env_name, default_dir: Path) -> Path` — env value as Path else `default_dir`
  - `auto_commit(env, *, env_name) -> bool` — `env_value`; None → True; else `strip().lower() not in {"false","0","no","off"}`
  - `commander_name(env, *, load_config_fn) -> str | None` — config `[commander].name`; non-dict/blank/non-str → None; else `strip()`
  - `journal_dir(env, *, env_names, strip_values: bool = False) -> Path` — exact two current behaviours: `strip_values=False` (edcph: first env value unstripped else `USERPROFILE`/`Path.home()` unstripped); `strip_values=True` (edcfc: iterate names, use first non-blank stripped; `USERPROFILE` stripped when non-blank else `Path.home()`); both append `Saved Games / Frontier Developments / Elite Dangerous`
  - `probe_writable(directory: Path, *, prefix: str, error_cls: type[Exception]) -> None` — exact current body/messages: non-dir → `error_cls(f"Content root does not exist or is not a directory: {directory}")`; `tempfile.mkstemp(dir=directory, prefix=prefix)` OSError → `error_cls(f"Content root is not writable: {directory}") from exc`; `os.close`; `probe.write_text("test", encoding="utf-8")` OSError → same message from exc; `finally: probe.unlink(missing_ok=True)` swallowing OSError. Must call `tempfile.mkstemp` via module attribute access at call time (monkeypatch `config.tempfile.mkstemp` mutates the shared module object) and each skill config keeps `import tempfile` so the dotted patch resolves.
- Skill adapters keep all constants (`DEFAULT_EDCOPILOT_ROOT`, `CUSTOM_FILES_DIR_NAME`, env-name tuples, `CONFIG_FILE_NAME`, `SKILL_NAME`, `_PROBE_PREFIX`, `AUTO_COMMIT_ENV_NAME`, `_AUTO_COMMIT_FALSE_TOKENS`, `ContentRootError`) and every public function/signature:
  - `edcph`: `env_value`, `_first_env_value`, `content_root`, `edcopilot_root` (pass `configured_root_fn=None` — never read TOML), `custom_files_dir`, `custom_file_path`, `master_file_path`, `state_dir`, `journal_dir(strip_values=False)`, `probe_writable`, plus layout helpers unchanged.
  - `edcpe`/`edcfc`/`edcsc`: `env_value`, `_first_env`, `content_root`, `content_root_source`, `config_file_path`, `_load_config`, `_configured_edcopilot_root`, `edcopilot_root`, `edcopilot_root_source`, `custom_files_dir`, `state_dir`, `auto_commit`, `commander_name`, `probe_writable`; `edcfc` also `journal_dir(strip_values=True)`; all keep their own path helpers unchanged.
  - Adapter functions pass skill constants into the shared helpers and keep original signatures.

- [ ] **Step 1: Write `tests/test_shared/test_config.py`** covering:

```python
from pathlib import Path
import pytest
from edcshared.config import (
    auto_commit, content_root, env_value, first_env, journal_dir,
    probe_writable, state_dir,
)

class Boom(Exception):
    pass

def test_env_value_case_insensitive_empty_unset():
    assert env_value({"edcph_x": "v"}, "EDCPH_X") == "v"
    assert env_value({"X": ""}, "X") is None
    assert first_env({"B": "2"}, ("A", "B")) == ("B", "2")

def test_content_root_env_or_cwd(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert content_root({}, ("EDCX_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")) == Path.cwd()
    assert content_root({"EDCG_CONTENT_DEFINITIONS_ROOT": str(tmp_path / "x")}, ("EDCX_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")) == tmp_path / "x"

def test_state_dir_and_auto_commit_matrix(tmp_path):
    assert state_dir({}, env_name="EDCX_STATE_DIR", default_dir=tmp_path) == tmp_path
    assert state_dir({"EDCX_STATE_DIR": str(tmp_path / "s")}, env_name="EDCX_STATE_DIR", default_dir=tmp_path) == tmp_path / "s"
    for value, expected in (("false", False), ("0", False), ("NO", False), ("off", False), ("", True), ("true", True), ("   ", True)):
        assert auto_commit({"EDCX_AUTO_COMMIT": value}, env_name="EDCX_AUTO_COMMIT") is expected

def test_journal_dir_strip_mode_differs(monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    default = tmp_path / "home" / "Saved Games" / "Frontier Developments" / "Elite Dangerous"
    assert journal_dir({"EDCFC_JOURNAL_DIR": "   "}, env_names=("EDCFC_JOURNAL_DIR",), strip_values=True) == default
    assert journal_dir({"EDCPH_JOURNAL_DIR": "  "}, env_names=("EDCPH_JOURNAL_DIR",), strip_values=False) == Path("  ")

def test_probe_writable_error_class_and_messages(tmp_path):
    with pytest.raises(Boom) as missing:
        probe_writable(tmp_path / "nope", prefix=".p_", error_cls=Boom)
    assert "does not exist or is not a directory" in str(missing.value)
    assert probe_writable(tmp_path, prefix=".p_", error_cls=Boom) is None
    assert list(tmp_path.iterdir()) == []
```

Run: `python -m pytest tests/test_shared/test_config.py -q` — expected FAIL.

- [ ] **Step 2: Implement `shared/edcshared/config.py`**; re-stamp.

- [ ] **Step 3: Rewrite the four `common/config.py` files as adapters** (constants + layouts stay; helpers delegate); run targeted suites:
  `python -m pytest tests/test_canned_phrases/test_config.py tests/test_copilot_events/test_config.py tests/test_fleet_carrier_chatter/test_config.py tests/test_space_chatter/test_config.py tests/test_space_chatter/test_events_config.py tests/test_common/test_write_probe.py -q`.
  Expected: all pass (including `edcpe.common.config.tempfile.mkstemp` patch test and edcfc journal whitespace tests).

- [ ] **Step 4: Run full hermetic suite**; expected all pass.

- [ ] **Step 5: Commit**: `refactor: extract shared config helpers` + trailer.

---

### Task 4: Shared `cli_support` helpers

**Files:**
- Create: `shared/edcshared/cli_support.py`
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/cli.py`
- Modify: `skills/edcopilot-copilot-events/scripts/edcpe/cli.py`
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/cli.py`
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/cli.py`
- Create: `tests/test_shared/test_cli_support.py`
- Re-stamp (4 skills)

**Interfaces:**
- Produces `edcshared.cli_support` (stdlib only):
  - `command_version(args, version: str) -> int` — `print(version); return 0`
  - `report_line(label, ok, detail, hint=None) -> bool` — `f"{'OK  ' if ok else 'FAIL'} {label}: {detail}"`; on failure with hint also `f"     fix: {hint}"`; returns `ok`
  - `warn_line(label, detail) -> None` — `f"WARN {label}: {detail}"`
  - `diagnose(error, fix) -> int` — stderr `f"error: {error}"`, `f"fix: {fix}"`, return 1
  - `usage_error(prefix, message) -> int` — stderr `f"{prefix}{message}"`, return 2
  - `parse_bool(text) -> bool | None` — `strip().lower()`; `"true"`/`"false"` only; else None
  - `parse_int(text) -> int | None` — `_INT_RE = re.compile(r"-?\d+\Z")`; no match → None else `int(text)`
  - `normalize_percent(value) -> int | float` — `int(value)` when `float(value).is_integer()` else `float(value)`
  - `format_percent(value) -> str` — `str(int(value))` when `isinstance(value, float) and value.is_integer()` else `str(value)`
  - `read_payload(source: str) -> str | None` — exact current body: `source == "-"` → `sys.stdin.read()`; else `Path(source).read_text(encoding="utf-8-sig")`; `(OSError, UnicodeDecodeError)` → exact current stderr `error:`/`fix:` lines and None. `sys.stdin` resolved through the `sys` module at call time.
  - `run_main(build_parser, argv=None) -> int` — exact current `main` body (parse args; no command → `parser.print_help(); return 0`; else `args.func(args)`)
- Skill adapters keep function names/signatures:
  - All four: `command_version(args)` → `command_version(args, __version__)`; `_report_line`, `_warn_line`, `_read_payload`, `main(argv=None)` → `run_main(build_parser, argv)` (build_parser resolved at call time); `_rules_usage`/`_events_usage`/`_events_rules_usage` → `usage_error("<prefix>", message)` with the exact prefix: edcph `"edcph rules: "`, edcpe `"edcpe: "`, edcfc `"edcfc rules: "`, edcsc `"edcsc rules: "` / `"edcsc events: "` / `"edcsc events rules: "`.
  - edcpe/edcfc/edcsc: `_diagnose = diagnose`-style wrapper, `_parse_bool`, `_parse_int`, `_normalize_percent`, `_format_percent` (edcsc may keep delegating to `format_number`).
  - edcph: do NOT adopt shared `parse_bool`/`parse_int`/`normalize_percent`/`format_percent` (its `include_original` accepts `true/1` + `false/0`; its target ints use its own strict regexes and negative-value refusal) and does NOT gain `_diagnose`. Share only `command_version`, `_report_line`, `_warn_line`, `_read_payload`, `main`, and `_rules_usage` prefix.
  - Keep `build_parser`, command handlers, epilog/help text and all CLI private handler logic in the skill modules.

- [ ] **Step 1: Write `tests/test_shared/test_cli_support.py`**:

```python
import argparse
import io
import sys
from edcshared.cli_support import (
    command_version, diagnose, format_percent, normalize_percent, parse_bool,
    parse_int, read_payload, report_line, run_main, usage_error, warn_line,
)

def test_report_warn_diagnose_lines(capsys):
    assert report_line("python", True, "3.14") is True
    assert report_line("git", False, "missing", "install git") is False
    warn_line("logs", "not found")
    assert capsys.readouterr().out.splitlines() == [
        "OK   python: 3.14", "FAIL git: missing", "     fix: install git", "WARN logs: not found",
    ]
    assert diagnose("bad", "fix it") == 1
    assert capsys.readouterr().err.splitlines() == ["error: bad", "fix: fix it"]
    assert usage_error("edcpe: ", "nope") == 2
    assert capsys.readouterr().err.splitlines() == ["edcpe: nope"]

def test_parsers_and_percent_formatting():
    assert parse_bool(" TRUE ") is True and parse_bool("no") is None
    assert parse_int("-12") == -12 and parse_int("1_0") is None
    assert normalize_percent(5.0) == 5 and isinstance(normalize_percent(5.5), float)
    assert format_percent(5.0) == "5" and format_percent(5.5) == "5.5"

def test_read_payload_file_stdin_and_refusal(tmp_path, monkeypatch, capsys):
    path = tmp_path / "p.json"
    path.write_text("\ufeff{}", encoding="utf-8")
    assert read_payload(str(path)) == "{}"
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"a": 1}'))
    assert read_payload("-") == '{"a": 1}'
    assert read_payload(str(tmp_path / "missing")) is None
    err = capsys.readouterr().err
    assert err.startswith("error: cannot read the payload:")

def test_command_version_and_run_main(capsys):
    assert command_version(object(), "9.9.9") == 0
    assert capsys.readouterr().out.strip() == "9.9.9"
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command")
    p = sub.add_parser("hi")
    p.set_defaults(func=lambda args: 7)
    assert run_main(lambda: parser, ["hi"]) == 7
    assert run_main(lambda: parser, []) == 0
```

Run: `python -m pytest tests/test_shared/test_cli_support.py -q` — expected FAIL.

- [ ] **Step 2: Implement `shared/edcshared/cli_support.py`**; re-stamp.
- [ ] **Step 3: Update the four `cli.py` files** as adapters; run `python -m pytest tests/test_canned_phrases/test_cli.py tests/test_canned_phrases/test_rules.py tests/test_canned_phrases/test_write.py tests/test_copilot_events/test_cli.py tests/test_copilot_events/test_cli_basic.py tests/test_copilot_events/test_doctor.py tests/test_fleet_carrier_chatter/test_cli.py tests/test_fleet_carrier_chatter/test_cli_basic.py tests/test_fleet_carrier_chatter/test_doctor.py tests/test_space_chatter/test_cli_basic.py tests/test_space_chatter/test_doctor.py tests/test_space_chatter/test_events_cli.py tests/test_space_chatter/test_events_rules_cli.py tests/test_space_chatter/test_writer.py -q`; expected all pass.
- [ ] **Step 4: Run full hermetic suite**; expected all pass.
- [ ] **Step 5: Commit**: `refactor: extract shared CLI support helpers` + trailer.

---

### Task 5: Shared events writer/push engine (edcpe, edcfc, edcsc events)

**Files:**
- Create: `shared/edcshared/events_writer.py`
- Modify: `skills/edcopilot-copilot-events/scripts/edcpe/write/writer.py` (becomes adapter)
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/write/writer.py` (becomes adapter)
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/write/events_writer.py` (becomes adapter)
- Create: `tests/test_shared/test_events_writer.py`
- Re-stamp (4 skills)

**Interfaces (shared engine):**
- `@dataclass(frozen=True) class EventsWriterSpec` with fields:
  - identity/wording: `attribution_skill: str`; `tag_kind: str` (`"copilot-events tags"` | `"fleet-carrier tags"` | `"station-events tags"`); `owned_tag_count: int | None` (`None` | `43` | `34`); `content_fix: str`; `duplicate_fix: str` (`"emit exactly one block per tag"` for PE, `"emit exactly one block per owned tag"` for FC/SC); `target_zero_fix: str | None` (PE: `"remove the block or raise its target with edcpe.py rules target-add"`); `runtime_commit_subject: str`
  - flags: `require_nonempty_blocks: bool` (PE True, FC/SC False); `validate_owned_tags_in_payload: bool` (PE False, FC/SC True); `precheck_blocks: bool` (PE True, FC/SC False); `collect_warnings: bool` (PE True, FC/SC False); `refresh_readme_after_write: bool` (PE True, FC/SC False); `skip_leading_blank_on_leading_removal: bool` (PE True, FC/SC False)
  - data: `owned_tags: frozenset[str]`
  - classes/factories: `payload_error_cls`, `content_error_cls`, `push_error_cls`; `make_write_result(*, file_path, blocks_written, tags, warnings)`; `make_read_block(*, tag, lines, provenance)`; `make_content_result(*, present, family_path, blocks, tags)`; `make_push_result(*, file_path, backup_path, bytes_written, blocks_written, commit_hash, unchanged, runtime_repo)`
  - hooks: `render_attribution(prompted_by, model, thinking_level, version)`; `parse_events_file(text, *, live=False)`; `validate_events_content(text, rules, *, master_tokens, master_voices, master_present)`; `rules_problems(rules)`; `effective_target(rules, tag) | None`; `refresh_readme(readme_path) | None`; `utc_stamp()`; `atomic_write_bytes(path, data)`; `backup_bytes(raw, backup_dir)`; `is_git_repo(path)`; `ensure_clean(repo_root)`; `validate_co_author(co_author, repo_root)`; `commit_live_file(repo_root, live_path, co_author, subject=...)`; `unstage_live_file(repo_root, live_path)`
- Shared functions (all take `spec: EventsWriterSpec` keyword-only):
  - `validate_payload(payload, *, spec) -> list[tuple[str, str]]` — the common skeleton with: `require_nonempty_blocks` (PE rejects empty `blocks` with `('"blocks" must be a non-empty list', 'add at least one tag block object to the payload')`; FC/SC accept) and duplicate check: PE checks every non-empty stripped tag with fix `duplicate_fix`; FC/SC only check tags in `owned_tags` with fix `duplicate_fix`; `_validate_tag` uses `tag_kind`/`owned_tag_count`: string-type fix `'"tag" must be a JSON string naming one of the owned {tag_kind}'`; blank fix `'set "tag" to one of the owned {tag_kind}'`; when `validate_owned_tags_in_payload` and stripped not in `owned_tags`: `(f'{where} "tag" {stripped!r} is not one of the owned {tag_kind}', f"use one of the {owned_tag_count} owned {tag_kind} (the owned-tag rule; see references/events-format.md)")`.
  - `_validate_block` and `_validate_provenance` — exact current bodies (unchanged messages).
  - `render_family(blocks, *, replace_shipped, version, newline="\n", spec) -> str` — exact current body calling `spec.render_attribution(...)`.
  - `write_family(payload, *, family_path, rules, master_tokens, master_voices, master_present, default_prompted_by, version, spec)` — exact current PE sequence: `validate_payload` → `rules_problems` → optional PE precheck (unknown tag fix `"use an owned tag from the registry"`, duplicate tag fix `duplicate_fix`, `effective_target(rules, tag) == 0` → fix `target_zero_fix`) → resolve blocks via `normalize_provenance` from `edcshared.fileio` → validation text with `newline="\n"` → `spec.validate_events_content(...)` → error findings raise `payload_error_cls([(message, content_fix) ...])` → warnings only if `collect_warnings` → final newline via `dominant_newline(existing_file_text(family_path))` → `atomic_write_bytes` hook (`spec.atomic_write_bytes`) → if `refresh_readme_after_write`: `spec.refresh_readme(family_path.parents[1] / "README.md")` → `spec.make_write_result(...)`.
  - `read_family(family_path, *, spec)` — exact current body using `existing_file_text`, `spec.parse_events_file`, `spec.content_error_cls`, `spec.make_read_block`, `spec.make_content_result`.
  - `family_renderings(family_text, *, spec) -> dict[str, list[str]]` — exact current body: `spec.parse_events_file(family_text)`, `spec.render_attribution(...)`.
  - `_is_comment_line(line)`, `_owned_region_span(lines, tag_index)` — exact current bodies.
  - `_rebuild_live(lines, renderings, *, spec)` — exact current body; leading removal branch: when `not out` and `spec.skip_leading_blank_on_leading_removal` skip the following blank separator; otherwise only add blank when `out and end < len(lines) and lines[end].strip()`.
  - `_check_live_conflicts(live_text, *, spec)` — current body with `f"...the live block has no {spec.attribution_skill} attribution"` and `spec.push_error_cls` for raises.
  - `push_family(family_path, live_path, backup_dir, *, auto_commit=True, co_author=None, spec)` — exact current PE push body with spec hooks: `spec.is_git_repo`, `spec.ensure_clean`, `spec.validate_co_author`, `spec.atomic_write_bytes`, `spec.commit_live_file(..., subject=spec.runtime_commit_subject)`, `spec.push_error_cls` catch/restore/`spec.unstage_live_file`, `spec.backup_bytes(original, backup_dir)` for non-git, `spec.make_push_result(...)`.
- Skill adapters keep exact public surface and build a module-level `_SPEC`:
  - `edcpe/write/writer.py`: keep `PayloadError`, `ContentError`, `WriteResult`, `ReadBlock`, `ContentResult`, `PushResult`, `_CONTENT_FIX`, `_BACKUP_BASE_EVENTS`, `_BOM`, `_ASSET`, `_validate_tag`? (tests don't import private names, but keep helper names if cheap), `validate_payload(payload)`, `render_family(blocks, *, replace_shipped, version, newline="\n")`, `write_content(payload, *, family_path, rules, master_tokens, master_present, default_prompted_by, version) -> WriteResult`, `read_content(family_path) -> ContentResult`, `_utc_stamp`, `_family_renderings(family_text)`, `_is_comment_line`, `_owned_region_span`, `_rebuild_live`, `_check_live_conflicts`, `_backup_events`, `push_family(family_path, live_path, backup_dir, *, auto_commit=True, co_author=None) -> PushResult`, `refresh_generated_readme(readme_path)`. Spec values: `attribution_skill=ATTRIBUTION_SKILL`, `tag_kind="copilot-events tags"`, `owned_tag_count=None`, `content_fix=_CONTENT_FIX`, `duplicate_fix="emit exactly one block per tag"`, `target_zero_fix="remove the block or raise its target with edcpe.py rules target-add"`, `runtime_commit_subject=RUNTIME_COMMIT_SUBJECT`, flags `require_nonempty_blocks=True, validate_owned_tags_in_payload=False, precheck_blocks=True, collect_warnings=True, refresh_readme_after_write=True, skip_leading_blank_on_leading_removal=True`; `owned_tags=frozenset(OWNED_TAGS)`.
  - `edcfc/write/writer.py`: keep `EventsPayloadError`, `EventsContentError`, `EventsWriteResult`, `EventsPushResult`, `ReadEventsBlock`, `EventsContentResult`, `validate_events_payload(payload)`, `render_events_family(...)`, `write_events_content(... master_voices ...) -> EventsWriteResult`, `read_events_content(family_path) -> EventsContentResult`, `_utc_stamp`, `_family_renderings`, `_backup_events`, `push_events_family(...) -> EventsPushResult`, `refresh_generated_readme(readme_path)`. Spec: `tag_kind="fleet-carrier tags"`, `owned_tag_count=43`, `duplicate_fix="emit exactly one block per owned tag"`, `target_zero_fix=None`, flags `require_nonempty_blocks=False, validate_owned_tags_in_payload=True, precheck_blocks=False, collect_warnings=False, refresh_readme_after_write=False, skip_leading_blank_on_leading_removal=False`.
  - `edcsc/write/events_writer.py`: keep `EventsPayloadError`, `EventsContentError`, `EventsWriteResult`, `EventsPushResult`, `ReadEventsBlock`, `EventsContentResult`, `validate_events_payload`, `render_events_family`, `write_events_content`, `read_events_content`, `_family_renderings`, `_utc_stamp` (module global), `_atomic_write_bytes`, `_dominant_newline`, `_existing_family_text`, `_normalize_provenance`, `_backup_events`, `push_events_family`, and `PushError` (re-export, used by `edcsc.write.writer` tests? keep on events_writer too). Spec: `tag_kind="station-events tags"`, `owned_tag_count=34`, `duplicate_fix="emit exactly one block per owned tag"`, `runtime_commit_subject=EVENTS_RUNTIME_COMMIT_SUBJECT`, same flags as FC; `validate_events_content` hook calls `edcsc.validate.events_checks.validate_events_content(..., live=False)`; `refresh_readme_after_write=False`.
  - **Hooks must be lambdas/defs that look up the adapter module's globals at call time** (e.g. `utc_stamp=lambda: _utc_stamp()`, `backup_bytes=lambda raw, backup_dir: _backup_events(raw, backup_dir)`, `commit_live_file=lambda *a, **kw: commit_live_file(*a, **kw)`, `atomic_write_bytes=lambda path, data: _atomic_write_bytes(path, data)`), so monkeypatches on the skill module still intercept. `edcsc.write.events_writer` keeps its own `_utc_stamp` module global (import from `edcsc.write.writer` as today).
  - `edcpe` writer must contain no `edcfc`/`fleet-carrier` strings. `_family_renderings` must stay exported (CLIs import it). Do not add README refresh to FC/SC write paths.
  - Adapters may delegate `validate_payload`/`render_family`/`read_*`/`family_renderings`/`_rebuild_live`/`_check_live_conflicts` directly to shared with `spec=_SPEC`; result classes remain skill-local and are constructed via the factories.

- [ ] **Step 1: Add `tests/test_shared/test_events_writer.py`** (minimal parameterization checks):

```python
from types import SimpleNamespace
from edcshared.events_writer import render_family, validate_payload

def _spec(**overrides):
    base = dict(
        owned_tags=frozenset({"Alpha"}), require_nonempty_blocks=False,
        validate_owned_tags_in_payload=False, duplicate_fix="one",
        tag_kind="test tags", owned_tag_count=None,
        render_attribution=lambda a, b, c, d: ("P", "A"),
    )
    base.update(overrides)
    return SimpleNamespace(**base)

def test_render_family_uses_the_supplied_attribution():
    text = render_family(
        [{"tag": "Alpha", "lines": ["Hi"], "provenance": {"prompted_by": "C", "model": "m", "thinking_level": "h"}}],
        replace_shipped=False, version="1.0", newline="\n", spec=_spec(),
    )
    assert text == "P\nA\n@Alpha\nHi\n"

def test_validate_payload_empty_blocks_follows_the_flag():
    assert validate_payload({"blocks": []}, spec=_spec(require_nonempty_blocks=False)) == []
    assert validate_payload({"blocks": []}, spec=_spec(require_nonempty_blocks=True)) != []
```

Run: `python -m pytest tests/test_shared/test_events_writer.py -q` — expected FAIL.

- [ ] **Step 2: Implement `shared/edcshared/events_writer.py`** with the exact behaviour (copy the three source implementations and parameterize only the divergences listed above; do not "fix" any divergence). Import no `edc*` packages; use `edcshared.fileio` for `dominant_newline`, `existing_file_text`, `normalize_provenance`.

- [ ] **Step 3: Rewrite the three writer modules as adapters** per Interfaces; re-stamp; run targeted suites:
  `python -m pytest tests/test_copilot_events/test_writer.py tests/test_copilot_events/test_push.py tests/test_copilot_events/test_content.py tests/test_fleet_carrier_chatter/test_writer.py tests/test_fleet_carrier_chatter/test_push.py tests/test_fleet_carrier_chatter/test_content.py tests/test_space_chatter/test_events_writer.py tests/test_space_chatter/test_events_push.py tests/test_space_chatter/test_events_content.py tests/test_space_chatter/test_events_status.py tests/test_copilot_events/test_status.py tests/test_fleet_carrier_chatter/test_status.py tests/test_copilot_events/test_end_to_end.py tests/test_fleet_carrier_chatter/test_end_to_end.py -q`.
  Expected: all pass (including exact message/subject/backup-path/leading-blank/monkeypatch tests).

- [ ] **Step 4: Run full hermetic suite**; expected all pass.

- [ ] **Step 5: Commit**: `refactor: extract shared events writer engine` + trailer.

---

### Task 6: Shared events parser/validator engine (edcpe, edcfc, edcsc events)

**Files:**
- Create: `shared/edcshared/events_checks.py`
- Modify: `skills/edcopilot-copilot-events/scripts/edcpe/validate/checks.py` (becomes adapter)
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/validate/checks.py` (becomes adapter)
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/validate/events_checks.py` (becomes adapter)
- Create: `tests/test_shared/test_events_checks.py`
- Re-stamp (4 skills)

**Interfaces (shared engine):**
- Shared types/constants: `CANON_META_TERMS` (the 14 pinned terms), `@dataclass class EventsBlock` (fields `tag`, `tag_line`, `known`, `attribution_state`, `attribution`, `content_lines`; properties `phrase_lines` and `replace_lines`, exact current bodies), `@dataclass class EventsParseResult` (`blocks`, `findings`), `@dataclass(frozen=True) class MasterObservation` (`tokens_by_tag`, `voices_by_tag`, `present`), `@dataclass(frozen=True) class MasterScanPolicy` (`tag_name: Callable[[str], str]`, `collect_voices: bool`, `strip_style_tags: bool`, `exclude_master_tag_names: bool`, `exclude_delivery_tokens: bool`, `exclude_none_tokens: bool`, `strip_voices_before_tokens: bool`), `@dataclass(frozen=True) class EventMessages` (at minimum: `updatedb`, `example_wrapper`, `master_missing`, `probability_forbidden`, `probability_malformed`, `probability_tag_template`, `probability_value_template`, `filter_banned`, `filter_position`, `style_tag_forbidden`, `delivery_token_forbidden`).
- `@dataclass(frozen=True) class EventFamilySpec`:
  - identity/messages: `finding_cls: type`, `parse_attribution`, `attribution_skill: str`, `canon_meta_terms: tuple[str, ...]`, `messages: EventMessages`, `master_policy: MasterScanPolicy`
  - parser data: `owned_tags: tuple[str, ...]`, `event_shapes: Mapping[str, str]`
  - regex/modes: `token_re: re.Pattern[str]`, `filter_mode: "leading_canonical" | "chunks"`, `probability_mode: "forbid_after_filters" | "forbid_raw" | "tag_and_value"`, `probability_tag: str | None`, `voices_enabled: bool`, `filter_plan_enabled: bool`, `forbid_style_tags: bool`
  - registries: `known_filters: frozenset[str]`, `force_tannoy_tags: Collection[str]`, `wiki_event_tokens`, `snapshot_tokens`, `wiki_global_tokens`, `wiki_event_voices`, `snapshot_voices`, `delivery_tokens: frozenset[str]`
  - owner-side/service (FC only; empty elsewhere): `owner_side_tags`, `owner_side_tokens`, `officer_tokens`, `owner_side_voices`, `officer_voices`, `service_tokens`, `extract_installed_services: Callable[[Any], set[str] | None] | None`
  - filter canonicalization: `filter_canonical: Callable[[str], str | None] | None`
  - rules callbacks: `effective_target`, `rules_problems`, `resolve_filter_balance | None`
- Shared functions (all take `spec` keyword-only):
  - `observe_master(master_path, *, spec) -> MasterObservation` — the union of the two current implementations, gated by `spec.master_policy`:
    - E policy: `tag_name=_master_tag_name` (strips `<!--` suffix and trailing `REPLACE`), `collect_voices=False`, `strip_style_tags=True`, `exclude_master_tag_names=True`, `exclude_delivery_tokens=True`, `exclude_none_tokens=True`, `strip_voices_before_tokens=False`, returns tokens only (adapter returns 2-tuple);
    - F/S policy: `tag_name=lambda s: s[1:].strip()`, `collect_voices=True`, all flags False except `strip_voices_before_tokens=True`, collects lowercase voices into `voices_by_tag`, returns tokens+voices (adapter returns 3-tuple).
    - Exact `_master_tag_name` body: `name = line.split(_COMMENT_PREFIX, 1)[0]`; strip; if ends with ` REPLACE` drop last token; matches current E:99-108.
  - `allowed_event_tokens(tag, master_tokens=None, *, spec, installed_services=None) -> set[str]` — base union `WIKI_EVENT_TOKENS[tag]`, `SNAPSHOT_TOKENS[tag]`, `WIKI_GLOBAL_TOKENS`, `master_tokens[tag]` (all lowercased); FC extras when `tag in owner_side_tags`: add `owner_side_tokens` + `officer_tokens`; confirmed services (`_confirmed_service_tokens(installed_services)`) → `difference_update(service_tokens - confirmed)` on owner-side tags. `_confirmed_service_tokens(None)` → None; else lowercased stripped nonblank; empty → None.
  - `allowed_event_voices(tag, master_voices=None, *, spec, installed_services=None) -> set[str]` — base union `WIKI_EVENT_VOICES[tag]`, `SNAPSHOT_VOICES[tag]`, `master_voices[tag]` lowercased; FC extras: owner-side voices + officer voices when `tag in owner_side_tags`; same `service_tokens - confirmed` subtraction on owner-side tags; S plain union when no owner-side sets.
  - `leading_filter_names(line, *, filter_canonical) -> list[str]` — E-only public helper: leading chain markers, canonicalize each via `filter_canonical` (unknown kept verbatim), order preserved, no dedupe.
  - `parse_events_file(text, *, live=False, spec) -> EventsParseResult` — byte-identical parser body with `spec.owned_tags` (membership), `spec.parse_attribution(comment_run)`, `spec.finding_cls`, shared `EventsBlock`. Tag-line names may contain spaces; unknown `@` lines close the block; messages unchanged (`line {n}: ...`).
  - `validate_events_content(text, rules, *, master_tokens=None, master_voices=None, master_present, live=False, spec) -> list[Any]` — exact current orchestrator order: parser findings; `master_missing` warning when `not master_present` (detail from `spec.messages.master_missing`); `parsed.findings`; `spec.rules_problems(rules, ())` when live else `spec.rules_problems(rules, spec.owned_tags)`; live selection via `_select_live_blocks(spec=spec)` (conflict findings first) or `[b for b in parsed.blocks if b.known]`; per-block replace + block-lines; `_check_counts`; E-only `_check_filter_counts` when `filter_plan_enabled` (skip when `live and not checked_blocks`); `_check_duplicates`; `_check_terms`; `_check_ascii`.
  - Internal shared helpers with spec-gated behaviour:
    - `_word_pattern`, `_at`, `_strip_probability_prefix` exact current bodies.
    - `_strip_markup(line, *, spec)`: strips probability prefix then voices; `filter_mode == "leading_canonical"` removes only a leading chain (`_LEADING_FILTER_RE`, E); `"chunks"` removes all `_FILTER_CHUNK_RE` chunks (F/S).
    - `_strip_for_words`, `_tokens_in` (uses `spec.token_re`).
    - `_filter_names(line, *, spec)` (F/S chunks: strip probability prefix, all chunk markers in order, raw spelling, no canonicalization).
    - `_voice_led_ok(line, allowed_voices)` exact current F/S body.
    - `_check_probability(tag, line_number, line, *, spec)`: E mode `forbid_after_filters` (strip leading filter chain; if rest starts `{` → `probability_forbidden` with E detail); F mode `forbid_raw` (if line starts `{` → `probability_forbidden` with F detail); S mode `tag_and_value` (matches `_PROBABILITY_RE`; `None` → `probability_malformed`; tag != `probability_tag` → `probability_tag_template`; value not `[1-9][0-9]*` → `probability_value_template`; exact order).
    - `_check_block_lines(block, *, spec, master_tokens, master_voices, master_present, findings, rules=None, planned_filters=None, installed_services=None)`: common skeleton: skip `REPLACE`, `UPDATEDB` error with `messages.updatedb` and continue, `_EXAMPLE_RE` error with `messages.example_wrapper` and continue, `_check_probability`, `forbidden_level = "error" if master_present else "warning"`, shape dispatch:
      - `shape == "plain"` → if `_VOICE_RE.search(line)` emit `voice_shape` `"plain tag line must not carry a voice tag"`; E has all plain.
      - `shape == "voice-led"` → if `not _voice_led_ok(line, allowed_voices)` emit `voice_shape` `"voice-led line must start with an allowed voice tag [<voice>]"`.
      - `mixed` (or missing) → no shape check.
      - when `spec.voices_enabled`: loop `_VOICE_RE.findall(line)`: whitespace name → `voice_name` `f"voice name {voice!r} contains whitespace; a voice name is one token"`; unknown → `voice_unknown` at forbidden_level `f"unknown voice {voice} for @{tag}"`.
      - token loop: E (`forbid_style_tags` True / `delivery_tokens` non-empty): `_STYLE_RE.search(line)` → add `"<STYLE:...>"` to `seen_delivery` and emit `delivery_token_forbidden` with `messages.style_tag_forbidden`; tokens: if `token.upper() in spec.delivery_tokens` → dedupe by lowercase in `seen_delivery`, emit `messages.delivery_token_forbidden` template, `continue`; other tokens dedupe + allowed check `token_unknown` at forbidden_level `f"unknown token <{token}> for @{tag}"`. F/S: no delivery/style branches.
      - filter strategy: `filter_mode == "leading_canonical"` (E): `leading_filter_names(line, filter_canonical=spec.filter_canonical)`; for unique names: unknown → `filter_unknown` `f"unknown filter ({name})"`; elif `name not in planned_filters` → `filter_unplanned` `f"filter ({name}) is not in the profile filter plan"`; then position check: remainder after leading match; if any `filter_canonical(name) is not None` for `_MARKER_RE.findall(rest)` → `filter_position` with `messages.filter_position`.
      - `filter_mode == "chunks"` (F/S): `filter_text = _strip_probability_prefix(line)`; `names = _filter_names(line, spec=spec)`; for unique names: unknown → `filter_unknown` `f"unknown filter ({name})"`; if `"allbusiness" in names` → `filter_banned` with `messages.filter_banned`; if `_VOICE_RE.search(filter_text) and _LEADING_FILTER_RE.match(filter_text)` → `filter_position` with `messages.filter_position`; if `tag in spec.force_tannoy_tags and "forcetannoy" not in names` → `filter_missing` `f"line in @{tag} must carry (forcetannoy)"`.
    - `_check_replace` (identical), `_check_counts` (identical; uses `spec.owned_tags` + `spec.effective_target`), `_check_filter_counts` (E-only body: phrase_total sum of `effective_target(rules, tag) or 0`, `planned, problems = spec.resolve_filter_balance(rules, phrase_total)`, skip if `problems or not planned`, count distinct leading names per phrase line, emit `filter_count` `f"filter ({name}): {actual[name]} line(s), planned {planned_lines}"`), `_check_duplicates` (byte-identical), `_check_terms` (uses `spec.canon_meta_terms` and spec-bound `_strip_for_words`), `_check_ascii` (byte-identical), `_select_live_blocks(parsed, *, spec)` (byte-identical except uses `spec.attribution_skill` and `spec.finding_cls`; verify exact current body).
- Skill adapters keep exact module surface:
  - `edcpe/validate/checks.py`: keep local `@dataclass(frozen=True) class Finding` exactly (same fields); keep names `CANON_META_TERMS`, `EventsBlock`, `EventsParseResult`, `Finding`, `leading_filter_names`, `allowed_event_tokens`, `master_event_observations(master_path) -> tuple[dict[str, set[str]], bool]`, `parse_events_file(text, *, live=False)`, `validate_events_content(text, rules, *, master_tokens=None, master_present, live=False)` (no `master_voices` parameter), plus `_master_tag_name`/`_planned_filter_names` if referenced locally (they may move to shared or stay local). Spec: `token_re=re.compile(r"<(\$?[A-Za-z][A-Za-z0-9_]*)>")`, `filter_mode="leading_canonical"`, `probability_mode="forbid_after_filters"`, `probability_tag=None`, `voices_enabled=False`, `filter_plan_enabled=True`, `forbid_style_tags=True`, `delivery_tokens=frozenset(DELIVERY_TOKENS)`, `filter_canonical=filter_canonical`, registries from `edcpe.state.tags`, `rules_problems=lambda rules, tags: rules_problems(rules, tags=tags)`, `effective_target=effective_target`, `resolve_filter_balance=resolve_filter_balance`, `master_policy=MasterScanPolicy(tag_name=_master_tag_name, collect_voices=False, strip_style_tags=True, exclude_master_tag_names=True, exclude_delivery_tokens=True, exclude_none_tokens=True, strip_voices_before_tokens=False)`, messages: `updatedb="UPDATEDB is not allowed in the copilot-events file"`, `example_wrapper="[example]/[\\example] belongs to Space Chatter, not copilot events"`, `master_missing="master file not found; token validation is limited to the shipped baseline sets"`, `probability_forbidden="probability prefix is not allowed in copilot-events content"`, `filter_position="filter marker must be in the leading filter chain"`, `style_tag_forbidden="<STYLE:...> tags are not allowed in copilot-events content"`, `delivery_token_forbidden="delivery token <{token}> is not allowed in copilot-events content"`.
  - `edcfc/validate/checks.py`: keep local `@dataclass(frozen=True) class Finding`; keep `master_event_observations -> 3-tuple`, `allowed_event_tokens(tag, master_tokens=None, installed_services=None)`, `allowed_event_voices(tag, master_voices=None, installed_services=None)`, `parse_events_file`, `validate_events_content(text, rules, *, master_tokens=None, master_voices=None, master_present, live=False)`. Spec: `token_re` with `$`; `filter_mode="chunks"`, `probability_mode="forbid_raw"`, `voices_enabled=True`, `filter_plan_enabled=False`, `forbid_style_tags=False`, `delivery_tokens=frozenset()`; registers from `edcfc.state.tags` including owner-side/service sets; `extract_installed_services` replicates the current `rules.installed_services` list→confirmed-set extraction; `rules_problems=lambda rules, tags: rules_problems(rules, tags=tags)`; messages: `updatedb="UPDATEDB is not allowed in the fleet-carrier-events file"`, `example_wrapper="[example]/[\\example] belongs to Space Chatter, not fleet carrier events"`, `master_missing="master file not found; token and voice validation is limited to the shipped baseline sets"`, `probability_forbidden="probability prefix is not allowed in fleet-carrier-events content"`, `filter_banned="(allbusiness) is not allowed in generated fleet-carrier content"`, `filter_position="filter marker before the first voice tag; put filters after the voice tag"`; master policy collect_voices=True, strip_voices_before_tokens=True, all other flags False.
  - `edcsc/validate/events_checks.py`: keep all re-exports from `edcsc.state.events_tags` (`EVENT_SHAPES`, `FORCE_TANNOY_TAGS`, `KNOWN_FILTERS`, `OWNED_TAGS`, `PROBABILITY_TAG`, `SNAPSHOT_TOKENS`, `SNAPSHOT_VOICES`, `WIKI_EVENT_TOKENS`, `WIKI_EVENT_VOICES`, `WIKI_GLOBAL_TOKENS`) and the existing `__all__`; keep `from edcsc.validate.checks import CANON_META_TERMS, Finding` (do not replace the non-frozen `Finding` class); keep signatures `master_event_observations -> 3-tuple`, `allowed_event_tokens(tag, master_tokens=None)` (no installed_services), `allowed_event_voices(tag, master_voices=None)`, `parse_events_file`, `validate_events_content(text, rules, *, master_tokens=None, master_voices=None, master_present, live=False)`; `EventsBlock`/`EventsParseResult` aliases to shared classes. Spec: `token_re=re.compile(r"<([A-Za-z][A-Za-z0-9_]*)>")` (no `$`), `filter_mode="chunks"`, `probability_mode="tag_and_value"`, `probability_tag=PROBABILITY_TAG`, `voices_enabled=True`, `filter_plan_enabled=False`, `forbid_style_tags=False`, `delivery_tokens=frozenset()`; `rules_problems=lambda rules, tags: events_rules_problems(rules, tags=tags)`; messages: `updatedb="UPDATEDB is not allowed in the station-events file"`, `example_wrapper="[example]/[\\example] belongs to Space Chatter, not station events"`, `master_missing="master file not found; token and voice validation is limited to the shipped baseline sets"`, `probability_forbidden="probability prefix is not allowed in station-events content"` (not used by S mode), `probability_malformed="malformed probability prefix; expected {N} with N a positive integer"`, `probability_tag_template="probability prefix is allowed only in @{tag}"`, `probability_value_template="probability prefix {{{value}}} must be a positive integer"`, `filter_banned="(allbusiness) is not allowed in generated station-events content"`, `filter_position="filter marker before the first voice tag; put filters after the voice tag"`; master policy as FC.
  - **Finding identity:** engine constructs all findings via `spec.finding_cls(level, code, message)`; never mutates findings. `EventsBlock` is the shared class aliased everywhere (tests construct it from skill modules). `edcsc.validate.checks.Finding` stays unchanged.
  - Messages/codes for shared checks must be copied verbatim from the three current files: `voice_shape` details, `voice_name`, `voice_unknown`, `token_unknown`, `filter_unknown`, `filter_missing`, `tag_conflict`, `replace_forbidden`, `count` messages, `duplicate_*`, `banned_word`, `ascii`, `rules`, `master_missing` — verify by diffing the three implementations as you go (do not rely on this summary for shared-identical branches; copy them from the source).

- [ ] **Step 1: Add `tests/test_shared/test_events_checks.py`** (minimal):

```python
from types import SimpleNamespace
from edcshared.events_checks import parse_events_file

class Finding:
    def __init__(self, level, code, message):
        self.level, self.code, self.message = level, code, message
    def __eq__(self, other):
        return (self.level, self.code, self.message) == (other.level, other.code, other.message)

def test_parse_events_file_uses_supplied_registry_and_attribution_hook():
    spec = SimpleNamespace(
        owned_tags=("Alpha",),
        parse_attribution=lambda run: ("none", None),
        finding_cls=Finding,
    )
    result = parse_events_file("@Alpha\nHello\n", spec=spec)
    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert (block.tag, block.known, block.attribution_state) == ("Alpha", True, "none")
    assert [line for _, line in block.phrase_lines] == ["Hello"]
    assert result.findings == []
```

Run: `python -m pytest tests/test_shared/test_events_checks.py -q` — expected FAIL.

- [ ] **Step 2: Implement `shared/edcshared/events_checks.py`** with the exact behaviour; re-stamp. Do not import skill packages. Copy shared-identical branches verbatim from the source files and branch only on spec fields.
- [ ] **Step 3: Rewrite the three validator modules as adapters**; re-stamp; run targeted suites:
  `python -m pytest tests/test_copilot_events/test_parser.py tests/test_copilot_events/test_validate.py tests/test_copilot_events/test_filter_report.py tests/test_copilot_events/test_references.py tests/test_fleet_carrier_chatter/test_parser.py tests/test_fleet_carrier_chatter/test_validate.py tests/test_fleet_carrier_chatter/test_references.py tests/test_space_chatter/test_events_parser.py tests/test_space_chatter/test_events_validate.py tests/test_space_chatter/test_events_rules.py tests/test_space_chatter/test_events_content.py tests/test_space_chatter/test_references.py -q`.
  Expected all pass (including exact finding order/messages/codes, `Finding` identity, `EventsBlock` construction).
- [ ] **Step 4: Run full hermetic suite**; expected all pass.
- [ ] **Step 5: Commit**: `refactor: extract shared events validator engine` + trailer.

---

### Task 7: Documentation, decision record, CI drift check

**Files:**
- Modify: `README.md`, `CONTRIBUTING.md`, `docs/backlog.md`, `docs/superpowers/specs/2026-11-10-repo-design.md`
- Modify: `.github/workflows/ci.yml` (add `python tools/stamp_shared.py --check` to the Smoke checks step)
- (Review/spec/plan docs already committed on this branch: `docs/reviews/2026-12-30-skill-code-overlap-review.md`, `docs/superpowers/specs/2026-12-30-shared-speech-core-design.md`, `docs/superpowers/plans/2026-12-30-shared-speech-core.md`.)

**Edits:**
- `README.md`: in "Skill structure", add `shared/edcshared/` (canonical shared stdlib-only helpers) and `tools/stamp_shared.py`; add one sentence under Usage/Requirements that each speech-extension skill ships a stamped byte-identical copy of `edcshared` in `scripts/edcshared/`, so skills remain self-contained with no install step; note `edcg` is unchanged/not stamped.
- `CONTRIBUTING.md`: qualify "Each skill is completely self-contained": installed skill folders remain self-contained; the four speech-extension skills' shared helpers live canonically in `shared/edcshared/` and are stamped into `skills/<skill>/scripts/edcshared/` with `python tools/stamp_shared.py` (never edit a stamped copy; `tests/test_shared/test_stamp_drift.py` enforces byte-identity). Add the rule: "After changing `shared/edcshared/`, run `python tools/stamp_shared.py` and commit the stamped copies." Also mention the no-`assets`/no-parent-counting rule for shared code. Do not add hardcoded suite counts (test_docs guard).
- `docs/backlog.md`: under item 19 (Additional skills), append a dated resolution note: "Extended, 2026-12-30: the overlap review justified a shared library for the edcpe/edcfc/edcsc-events triad plus utilities; implemented as canonical `shared/edcshared/` stamped into the four speech-extension skills (no PyPI, no pip dependency); design `docs/superpowers/specs/2026-12-30-shared-speech-core-design.md`, review `docs/reviews/2026-12-30-skill-code-overlap-review.md`." In "Accepted decisions", amend the self-contained/no-build-step bullet with a note that the 2026-12-30 change re-opened sharing on new evidence: shared code is stamped into each skill (skills still self-contained and build-free for users).
- `docs/superpowers/specs/2026-11-10-repo-design.md`: add a one-line "Updated (2026-12-30)" note near "Scripts are not shared between skills": shared stdlib helpers live in `shared/edcshared/` and are stamped into the four speech-extension skills; the sharing decision was made on the overlap review's evidence (link).
- `.github/workflows/ci.yml`: in the `Smoke checks` step, add `python tools/stamp_shared.py --check`.

- [ ] **Step 1: Make the edits** above.
- [ ] **Step 2: Run the documentation/contract tests**: `python -m pytest tests/test_skill/test_docs.py tests/test_skill/test_skill_md.py tests/test_skill_md.py -q` (and the five per-skill `test_skill_md.py` + `test_references.py` if any are affected); expected all pass.
- [ ] **Step 3: Run full hermetic suite**; expected all pass.
- [ ] **Step 4: Commit**: `docs: record the shared speech-extension core decision` + trailer.

---

## Post-plan verification (controller)

- `python tools/stamp_shared.py --check` exits 0.
- `python -m pytest -q -m "not integration"` is green with existing tests unmodified.
- `skills-ref validate skills/*` passes (run if the tool is available in the venv; otherwise rely on CI/unchanged SKILL.md).
- Final whole-branch review with the branch diff from `3094dfa` to HEAD.
