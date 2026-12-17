# Live-run gate findings (alpha.4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the five findings from the first full gate run: one root value with a derived custom-files folder, a mandatory branch offer, a marker that names its authors, exact-path runtime commits, and idempotent payload line endings.

**Architecture:** The root semantic flips once, in `common/config.py`: `EDCG_EDCOPILOT_ROOT` / `roots.edcopilot` name EDCoPilot's root (the install directory), and the resolver derives `<root>\User custom files` as the custom-files folder, reporting a named error when it is missing. Every consumer already routes through `resolve_edcopilot_root` / `resolve_custom_file`, so the derivation lands once and propagates. The marker format change is confined to `content/custom_file.py` (writer) plus one character class in `rules/validation.py` (`parse_kv`).

**Tech Stack:** Python 3.14, stdlib + GitPython + httpx, pytest hermetic suite (tmp_path fixtures only), TOML via tomllib.

**Spec:** `docs/superpowers/specs/2026-12-17-live-run-gate-findings-design.md`

## Global Constraints

- Python 3.14; hermetic tests only (no network, no real EDCoPilot folders; `tmp_path` fixtures).
- Founding invariants: advisory gates never pause; no state file; no MCP; scripts refuse invalid operations.
- Every task ends with the full hermetic suite green and no weakened assertions; the baseline is **938 passed / 1 skipped / 9 deselected** (re-baseline once at Task 1's end and record the new number in the progress ledger).
- Commit convention: conventional subject; exactly one trailer `Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`.
- Version alignment (D6): all three version strings land on `1.0.0-alpha.4` in Task 6 only — `skills/edcopilot-system-content/SKILL.md` frontmatter `metadata.version`, `edcg/__init__.py` `__version__`, `edcg/content/custom_file.py` `VERSION`. `tests/test_version_alignment.py` asserts the triple equals `"1.0.0-alpha.4"` after that task.
- Existing behaviour outside the five findings must remain unchanged.

## Review Focus

- **Old-meaning configured value:** a user upgrading from alpha.3 has `roots.edcopilot = "C:/EDCoPilot/User custom files"` (or an env var) pointing at the custom-files folder. Under the new semantic that value is the install root's *child*; the resolver must diagnose it by name, never silently reinterpret or double-derive. Pinned in Task 1 (resolver) and Task 2 (doctor).
- **Missing derived folder:** root configured and existing but `<root>\User custom files` absent → every runtime-touching command errors with the expected path named; doctor FAILs. Pinned in Task 1 + Task 2.
- **Payload carrying CRLF:** a payload whose text preserves `\r` from an on-disk CRLF file must not produce `\r\r\n` in written files. Pinned in Task 5.
- **Unrelated files in the runtime repo:** `write_content`'s commit must not sweep them in (exact-path staging). Pinned in Task 4.
- **Branch offer visibility:** the offer must surface through tool output (init's `next:` hint, start_branch's stderr `warning:`), not spine prose alone. Pinned in Task 3.

---

### Task 1: Root semantic flip — configure the root, derive the custom-files folder

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/common/config.py` (`EdcopilotRootResult`, `resolve_edcopilot_root`, `load_config`, `Config`)
- Modify: `skills/edcopilot-system-content/scripts/edcg/common/layout.py` (`resolve_custom_file`)
- Modify: `skills/edcopilot-system-content/scripts/edcg/repo/branches.py` (`resolve_runtime_root` — message only if it names the wrong meaning)
- Test: `tests/test_common/test_roots.py` (extend `TestEddcopilotRootResolution`)
- Test: `tests/test_common/test_config.py` (extend)

**Interfaces:**
- Consumes: nothing (first task).
- Produces: `resolve_edcopilot_root(root: Path, env) -> EdcopilotRootResult` where `path` is the **custom-files folder** (`<configured>\User custom files`) when the configured root exists and its child exists; `source` stays `"env"|"config"|"ask"`; a new field `derived: bool` is True when the returned path was derived from a configured root. `resolve_custom_file()` keeps returning `(custom_file_path, config)` — the path now comes from the derived folder. `load_config` derives `edcopilot_logs_dir` as `environment_root / "logs"` when the env root exists and has a `logs` child, else `environment_root.parent / "logs"` when that exists, else None (the old heuristic survives only as a fallback for a root configured to point *at* the custom-files folder — which Task 1 diagnoses, see below). **D5 boundary:** `_payload()` in `cli.py` normalises every received text field (`\r\n` → `\n`) for all stdin payload commands (validate-definition, save-definition, validate-content, write-content, rewrite-tag) — the single reader boundary; Task 5's tests pin it.

**Design rulings inside this task (builder decisions D1/D2):**
- A configured value (env or config file) that names an existing directory is treated as the **root**. The resolver derives `<value>\User custom files`. When that child does not exist, the result carries `path=None`, `stale=None`, and a new field `missing: Optional[Path]` naming the expected child — callers report it by name. **No automatic fallback**: a root whose child is missing is an error, never a guess.
- The old-meaning value (a configured value that *is* a custom-files folder — detectable because its parent directory is named `User custom files`) is diagnosed, not reinterpreted: `path=None`, and a new field `diagnosis: Optional[str]` carrying the message "EDCG_EDCOPILOT_ROOT/roots.edcopilot names the custom-files folder itself; under the new semantic it must name EDCoPilot's root (the directory containing 'User custom files')". Doctor (Task 2) turns this into a FAIL line; runtime commands refuse through the existing ConfigError channel.
- `EdcopilotRootResult` gains `derived: bool = False`, `missing: Optional[Path] = None`, `diagnosis: Optional[str] = None`. Keep the dataclass field order append-only; update every construction site.

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_common/test_roots.py::TestEddcopilotRootResolution`:

```python
def test_env_root_derives_custom_files_folder(self, tmp_path, monkeypatch):
    """A configured root yields <root>/User custom files, flagged derived."""
    root = tmp_path / "EDCoPilot"
    (root / "User custom files").mkdir(parents=True)
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(root))
    result = resolve_edcopilot_root(tmp_path, os.environ)
    assert result.path == root / "User custom files"
    assert result.source == "env"
    assert result.derived is True
    assert result.missing is None and result.diagnosis is None

def test_config_root_derives_custom_files_folder(self, tmp_path, monkeypatch):
    root = tmp_path / "root"
    (root / "User custom files").mkdir(parents=True)
    (tmp_path / "edcopilot-customization-generator.toml").write_text(
        f'[roots]\nedcopilot = "{root.as_posix()}"\n')
    result = resolve_edcopilot_root(tmp_path, {})
    assert result.path == root / "User custom files"
    assert result.source == "config"
    assert result.derived is True

def test_root_without_custom_files_child_is_missing_not_guessed(self, tmp_path, monkeypatch):
    root = tmp_path / "EDCoPilot"
    root.mkdir()
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(root))
    result = resolve_edcopilot_root(tmp_path, os.environ)
    assert result.path is None
    assert result.missing == root / "User custom files"
    assert result.diagnosis is None

def test_old_meaning_value_is_diagnosed(self, tmp_path, monkeypatch):
    """A value naming the custom-files folder itself is diagnosed, not reinterpreted."""
    custom = tmp_path / "User custom files"
    custom.mkdir()
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(custom))
    result = resolve_edcopilot_root(tmp_path, os.environ)
    assert result.path is None
    assert result.diagnosis is not None
    assert "User custom files" in result.diagnosis
```

Also extend `tests/test_common/test_config.py` with a logs-derivation test: env root `<root>` having `<root>\logs` → `edcopilot_logs_dir == <root>\logs`; env root without a logs child but whose parent has one → the parent's logs dir (old heuristic fallback).

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `F:\Users\Ian\Development\EDCoPilot-customization\edcopilot-customization-skills\.venv\Scripts\python.exe -m pytest tests\test_common\test_roots.py tests\test_common\test_config.py -q`
Expected: the new tests FAIL (old semantic: env path used as-is).

- [ ] **Step 3: Implement the derivation in `common/config.py`**

In `resolve_edcopilot_root`: after obtaining a configured existing directory (env or stored), apply the derivation — if the value's own directory name is `User custom files` (case-insensitive), set `diagnosis`; else if `<value>\User custom files` is an existing directory, return it with `derived=True`; else set `missing`. Keep the precedence rules (env wins when it names an existing directory; stale stored path still reported via `stale`). Update `load_config`'s logs derivation per the Interfaces block. Update `EdcopilotRootResult` (append fields with defaults).

- [ ] **Step 4: Propagate through `layout.resolve_custom_file` and `branches.resolve_runtime_root`**

`resolve_custom_file` must raise `FileNotFoundError` naming the expected child when `missing` is set, and the diagnosis message when `diagnosis` is set (the existing single failure answer; message text pinned by Task 2's doctor tests, containment here). `branches.resolve_runtime_root` messages keep naming the env var and the config key; adjust wording only where it asserts the old meaning.

- [ ] **Step 5: Fix the fallout across the suite**

Run the full suite; every test that configured `EDCG_EDCOPILOT_ROOT` to a folder *containing* the custom file directly (e.g. `test_write_content.py` fixtures, `test_roots.py` existing tests, `test_status.py`, `test_doctor.py`) must be updated to the new semantic: the env var names the root and the custom file lives in `<root>\User custom files`. Do not weaken any assertion — re-point the fixture, keep the assertion.

- [ ] **Step 6: Verify and commit**

Run: full suite `...\python.exe -m pytest tests\ -q -m "not integration"` — 0 failed; record the new count in `.sdd/progress.md`.
Commit: `feat: configure the EDCoPilot root and derive the custom-files folder` with the attribution trailer.

---

### Task 2: Doctor reports the root honestly (FAIL, not WARN)

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/cli.py` (`command_doctor`, `_looks_like_edcopilot_root` — replace, do not extend)
- Test: `tests/test_cli/test_doctor.py`

**Interfaces:**
- Consumes: `EdcopilotRootResult.derived/missing/diagnosis` from Task 1.
- Produces: doctor's EDCoPilot-root line: `OK` with the resolved custom-files folder and source when healthy; `FAIL` naming the expected child when `missing`; `FAIL` carrying the diagnosis when `diagnosis`; unchanged `FAIL` for stale/unconfigured.

- [ ] **Step 1: Write the failing tests**

In `tests/test_cli/test_doctor.py`: (a) root configured with the child present → `OK` line names the derived folder and source; (b) root configured, child missing → `FAIL` and the output contains the expected child path; (c) old-meaning value → `FAIL` containing the diagnosis; (d) delete or re-point the existing `test_doctor.py:208` WARN-expectation test to the new FAIL behaviour (it asserted the weak heuristic's wording — the assertion is replaced, not weakened: the new test asserts a stronger property).

- [ ] **Step 2: Run to verify failure**, then implement: replace `_looks_like_edcopilot_root`'s role in `command_doctor` with the result-field-driven reporting above. Keep every other doctor check untouched.

- [ ] **Step 3: Verify and commit**

Full suite green; commit: `feat: doctor fails loudly on a root whose custom-files folder is missing`.

---

### Task 3: The branch offer is mandatory — tool-surfaced

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/cli.py` (`command_init` — extend the existing `_emit_next_hint`; the non-repo runtime branch of `start_branch` — surface the warning on stderr)
- Test: `tests/test_cli/test_next_hints.py`, `tests/test_cli/test_branch_e2e.py`

**Interfaces:**
- Consumes: nothing new.
- Produces: init's stderr hint text (pinned literally in `test_next_hints.py`) naming the branch offer; `branch start` printing `warning: runtime root is not a git repository` on stderr when the runtime root is not a repo (the JSON payload keeps the warnings list unchanged).

- [ ] **Step 1: Write the failing tests**

(a) `test_next_hints.py`: after `init`, stderr contains the pinned offer sentence — exact text: `next: offer a feature branch for review - edcg.py branch start "<description>"; run it only if the human accepts` (pin literally; adjust wording to the spine's voice if the implementer prefers, but pin whatever lands). (b) `test_branch_e2e.py`: `branch start` with a non-repo runtime root prints the `warning:` line on stderr and the JSON `warnings` list still contains the entry.

- [ ] **Step 2: Run to verify failure**, then implement both surfaces.

- [ ] **Step 3: Verify and commit**

Full suite green; commit: `feat: surface the branch-for-review offer through tool output`.

---

### Task 4: Exact-path runtime commits + marker format

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/content/custom_file.py` (`write_content` — staging and marker)
- Modify: `skills/edcopilot-system-content/scripts/edcg/rules/validation.py` (`parse_kv` key class)
- Modify: `skills/edcopilot-system-content/scripts/edcg/cli.py` (write-content `--help` example: document `model`; `_payload()`: D5 line-ending normalisation at the reader boundary)
- Test: `tests/test_content_layer/test_write_content.py`, `tests/test_rules_layer/test_validation.py` (parse_kv), `tests/test_cli/test_payload_validation.py` (help example)

**Interfaces:**
- Consumes: `[commander] name` config value (Task 5 supplies the Config field; Task 4 may land first if the implementer sequences it that way — the marker reads it through `config`, so define the `Config` field in Task 4 and let Task 5 populate it, or vice versa; the plan sequences Task 5 after Task 4, so Task 4 adds the `Config.commander_name: Optional[str] = None` field and reads it).
- Produces: marker line format (pinned): `<!-- provenance: generator=edcopilot_customization_generator, version={VERSION}, prompted-by={commander}, authored-by=🤖 {model} using edcopilot-system-content@{VERSION}, timestamp={iso8601Z} -->` — `prompted-by` reads `unknown` when the config key is absent; `authored-by` reads `🤖 unknown using edcopilot-system-content@{VERSION}` when the payload omits `model`. `parse_kv` accepts keys matching `[A-Za-z_-]+`.

- [ ] **Step 1: Write the failing tests**

(a) `test_write_content.py`: marker line equality for a write with `model="test-model"` and a configured commander name; `unknown` for both when absent; a write whose runtime repo holds an unrelated untracked file → the commit contains only the custom file (`git show --stat` names exactly one file). (b) `test_validation.py`: `parse_kv("prompted-by=CMDR X, authored-by=🤖 Y")` returns both keys. (c) The legacy positional marker (`LEGACY_PROVENANCE`) still parses (existing test stays green).

- [ ] **Step 2: Run to verify failure**, then implement: replace `repo.add_all()` with `repo.add(CUSTOM_FILE_NAME)` in `write_content`; build the new marker; extend `parse_kv`'s key regex to `[A-Za-z_-]+`; add the `commander_name` Config field; document `model` in the write-content help example; normalise received text fields in `_payload()` (D5).

- [ ] **Step 3: Verify and commit**

Full suite green; commit: `feat: name the authors in the provenance marker and stage only the custom file`.

---

### Task 5: Commander name plumbing + payload line-ending normalisation

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/common/config.py` (`Config`, `load_config` — read `[commander] name`)
- Modify: `skills/edcopilot-system-content/scripts/edcg/cli.py` (`CONFIG_TEMPLATE` — add the commented `[commander]` section; doctor warn line)
- Modify: `skills/edcopilot-system-content/scripts/edcg/content/custom_file.py` (defensive normalisation of `content_block`, belt-and-braces behind the `_payload()` boundary fix)
- Test: `tests/test_common/test_config.py`, `tests/test_cli/test_doctor.py`, `tests/test_content_layer/test_write_content.py`

**Interfaces:**
- Consumes: Task 4's `Config.commander_name`.
- Produces: `load_config` populates `commander_name` from `[commander] name`; doctor prints one warn line when absent; `write_content` normalises its `content_block` defensively (`\r\n` → `\n`) — the primary D5 boundary is `_payload()` in Task 4, this is the belt-and-braces layer for direct function callers.

- [ ] **Step 1: Write the failing tests**

(a) config file with `[commander] name = "CMDR Skyrunner42"` → `load_config(...).commander_name` equals it; absent → None. (b) doctor warns when absent (new line in the doctor output; pin the wording). (c) write_content with a `content_block` carrying `\r\n` produces a CRLF file with no doubled endings (the `\r\r\n` regression test for finding E) — pinned at both the CLI boundary (payload through `_payload()`) and the function boundary.

- [ ] **Step 2: Run to verify failure**, then implement.

- [ ] **Step 3: Verify and commit**

Full suite green; commit: `feat: commander name in the config and idempotent payload line endings`.

---

### Task 6: Version alignment, docs, and the live-run checklist

**Files:**
- Modify: `skills/edcopilot-system-content/SKILL.md` (frontmatter version, Process steps naming the root semantic + marker fields)
- Modify: `skills/edcopilot-system-content/scripts/edcg/__init__.py`, `content/custom_file.py` (`VERSION` → `1.0.0-alpha.4`)
- Modify: `tests/test_version_alignment.py` (expected triple)
- Modify: `docs/live-run-checklist.md` (§A root step: the env var names EDCoPilot's root; §B marker expectations)
- Modify: `docs/backlog.md` (shipped notes: alpha.4 batch; the env-var provenance question recorded as open until the human answers)
- Modify: `skills/edcopilot-system-content/references/workflow-details.md` (the `EDCG_EDCOPILOT_ROOT` row: new meaning)

**Interfaces:**
- Consumes: everything above.
- Produces: the release-ready alpha.4 surface.

- [ ] **Step 1: Write the failing tests** — update `test_version_alignment.py` to expect `1.0.0-alpha.4`; any skill-doc test pinning the old root meaning.

- [ ] **Step 2: Run to verify failure**, then implement all doc + version changes; run `skills-ref validate skills/edcopilot-system-content`.

- [ ] **Step 3: Verify and commit**

Full suite green; commit: `chore: version 1.0.0-alpha.4 and document the root semantic`.

---

## Execution notes

- Work in a worktree (`using-git-worktrees`), branch `alpha4-gate-findings`; subagent sessions must be `session_move`d onto the worktree before dispatch (standing rule).
- Tasks 1→2→3→4→5→6 are sequential by interface; no parallelisation wins here — each task's tests pin the previous task's output.
- The human's app restart (stale process env) is a prerequisite for the live gate run, not for these tasks.
