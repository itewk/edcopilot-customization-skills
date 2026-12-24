# v2.0.0 Generated-Output Separation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make both skills author only into the context repo they run in (`context/` + `generated/`), deploy to EDCoPilot's live file only via an explicit `push`, and release as 2.0.0.

**Architecture:** The content root gains a tracked `context/` (design sources: `context/systems/`, `context/npc-phrases/`) and a tracked `generated/` (deployable family files under `generated/EdCoPilot.SpeechExtensions.Custom/`). Authoring commands read/write the generated family files; the live `<root>\User custom files\EDCoPilot.SpeechExtensions.Custom.txt` changes only via `push` (surgical, preserves every non-managed line) or documented manual copy. The two skills stay self-contained: each re-implements its own path helpers and surgical-replacement engine; nothing is shared as code.

**Tech Stack:** Python 3.14+ (stdlib only for edcph; httpx/GitPython for edcg), pytest, argparse, TOML/JSON, git.

**Spec:** `docs/superpowers/specs/2026-12-23-v2-generated-output-design.md`

## Global Constraints

- Windows, Python 3.14+. edcph stays stdlib-only: no network, no git, no subprocess. edcg may use httpx/GitPython.
- Hermetic tests only: no network, no real EDCoPilot folders, `tmp_path` fixtures (CONTRIBUTING.md). Run `python -m pytest -q -m "not integration"` after every task.
- SKILL.md under 500 lines; no `assets` references under `scripts/`; `skills-ref validate skills/*` passes.
- Commit conventions: conventional subjects; exactly one trailer `Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>` in the final paragraph, one blank line above it.
- Exit codes uniform: 0 success, 1 refused/findings, 2 usage error (usage message on stderr, stdout stays parseable).
- Version 2.0.0 in all five strings: both SKILL.md `metadata.version`, both `__init__.py` `__version__`, `edcg.content.custom_file.VERSION`, `tests/test_version_alignment.py`.
- Generated family layout is fixed: `generated/EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt` (edcph) and `generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt` (edcg). Folder name = destination basename. Never name a generated file `EDCoPilot.SpeechExtensions.Custom.txt`.
- Backups are machine-local (state dir / beside the live file), never committed to the context repo.

## Review Focus

These are the failure modes the spec implies that no single task's happy-path test would catch; each is pinned by a named test in the task that owns the code.

1. **Push drops non-managed live content** (EDCoPilot header, user tokens like `@RandomShipName`, the sibling skill's blocks). A user expects `push` to touch only its own family's region. Pinned by `test_push_preserves_non_managed_lines` (Task 3) and `test_push_preserves_unmanaged_lines` (Task 5).
2. **v1 layout produces a traceback instead of a migration hint.** A user with the old `phrases/`+`systems/` root expects `doctor` to FAIL with actionable steps. Pinned by `test_doctor_fails_on_v1_layout` (Task 1) and `test_doctor_fails_on_v1_layout` (Task 4).
3. **Pre-v2 provenance markers (no `system=` field) break parsing or push matching.** Older live/generated content must still parse and `push --system` must fall back to tag-name matching. Pinned by `test_old_provenance_marker_still_parses` and `test_push_matches_by_tag_without_system_field` (Task 3).
4. **`generated/README.md` differs depending on which skill wrote it last.** Both skills must produce byte-identical content. Pinned by `test_readme_assets_are_identical` and `test_readme_is_idempotent_across_skills` (Task 6).
5. **Per-system push leaks across systems.** Pushing system X must leave system Y's live blocks byte-identical. Pinned by `test_push_does_not_touch_other_systems` (Task 3).

---

### Task 1: edcg layout — `context/systems`, generated paths, v1 refusal, init scaffold

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/common/layout.py`
- Modify: `skills/edcopilot-system-content/scripts/edcg/cli.py` (doctor, init handlers)
- Test: `tests/test_common/test_layout.py`, `tests/test_common/test_roots.py`, `tests/test_cli/test_doctor.py`, `tests/test_cli/test_init.py`

**Interfaces:**
- Produces (used by Tasks 2, 3, 6):
  - `layout.CONTEXT_DIR_NAME = "context"`, `layout.GENERATED_DIR_NAME = "generated"`, `layout.DESTINATION_DIR_NAME = "EdCoPilot.SpeechExtensions.Custom"`
  - `layout.systems_dir(config) -> Path` now returns `<root>/context/systems` (value change only; every consumer already routes through it)
  - `layout.system_colonization_path(config) -> Path` returns `<root>/generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt`
  - `layout.content_root_state(root) -> str` returns `"blank" | "existing" | "v1"` (`"v1"` when top-level `systems/` or `phrases/` exists)
  - `layout.resolve_custom_file(env)` is unchanged (still resolves the **live** file — used by push, markdb, check-logs)

- [ ] **Step 1: Write the failing tests**

In `tests/test_common/test_layout.py`:

```python
def test_systems_dir_is_under_context(tmp_path):
    assert systems_dir(tmp_path) == tmp_path / "context" / "systems"

def test_system_colonization_path(tmp_path):
    cfg = make_config(tmp_path)  # existing helper in the test module
    assert system_colonization_path(cfg) == (
        tmp_path / "generated" / "EdCoPilot.SpeechExtensions.Custom" / "System-Colonization.txt"
    )

def test_content_root_state_v1(tmp_path):
    (tmp_path / "systems").mkdir()
    assert content_root_state(tmp_path) == "v1"
    (tmp_path / "phrases").mkdir()
    assert content_root_state(tmp_path) == "v1"

def test_content_root_state_existing_v2(tmp_path):
    (tmp_path / "context" / "systems").mkdir(parents=True)
    assert content_root_state(tmp_path) == "existing"
```

In `tests/test_cli/test_doctor.py`: a test that a v1-layout root (top-level `systems/` or `phrases/`) makes `doctor` exit 1 with a `FAIL` line whose message contains `git mv systems context/systems` and `git mv phrases context/npc-phrases`.

In `tests/test_cli/test_init.py`: `init` on a blank dir creates `context/systems/` and `generated/` (and the config file as today).

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest tests/test_common/test_layout.py tests/test_cli/test_doctor.py tests/test_cli/test_init.py -q`
Expected: FAIL (AttributeError / assertion mismatches on the new names and paths).

- [ ] **Step 3: Implement**

- `layout.py`: add the three name constants; change `systems_dir` to `Path(root) / CONTEXT_DIR_NAME / SYSTEMS_DIR_NAME`; add `system_colonization_path`; extend `content_root_state` with the `"v1"` branch (top-level `systems/` or `phrases/` wins over `"existing"`).
- `cli.py` doctor: when `content_root_state` is `"v1"`, print `FAIL content root: v1 layout detected` with the two `git mv` hints; exit 1.
- `cli.py` init: scaffold `context/systems/` and `generated/` instead of `systems/`.
- Update every existing test that asserts the old `systems/` path (search `tests/` for `"systems"`); update, do not delete.

- [ ] **Step 4: Run the hermetic suite**

Run: `python -m pytest -q -m "not integration"`
Expected: all pass (remaining v1-path assertions in other test modules fixed in this task).

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-system-content/scripts/edcg tests/
git commit -m "feat: nest edcg definitions under context/ and add generated paths"
```

---

### Task 2: edcg authored source — write-content/get-content/rewrite-tag/status/audit read the generated family file

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/content/custom_file.py` (`write_content`, provenance marker)
- Modify: `skills/edcopilot-system-content/scripts/edcg/content/rewrite.py` (lines ~67, ~134, ~146)
- Modify: `skills/edcopilot-system-content/scripts/edcg/repo/status.py` (line ~159), `skills/edcopilot-system-content/scripts/edcg/repo/audit.py`
- Modify: `skills/edcopilot-system-content/scripts/edcg/cli.py` (get-content handler, if it resolves the file directly)
- Test: `tests/test_content_layer/test_write_content.py`, `tests/test_content_layer/test_content_rewrite.py`, `tests/test_repo_layer/test_status.py`, `tests/test_repo_layer/test_audit.py`

**Interfaces:**
- Consumes: `layout.system_colonization_path`, `layout.slugify` (Task 1)
- Produces (used by Task 3):
  - `write_content(system_name, content_block, model, commit_co_author) -> WriteResult` — same signature; `WriteResult.file_path` now points at the generated family file; the commit lands in the **content** repo (`GitRepo(config.content_definitions_root)`) instead of the runtime repo
  - Provenance marker gains one field: `system=<slug>` (slug from `layout.slugify(system_name)`). Field order: `generator, version, system, prompted-by, authored-by, timestamp`. `PROVENANCE_RE`/`parse_kv` are unchanged (they already accept any key=value body)
  - `get_content`/`rewrite_tag` operate on `system_colonization_path(get_config())`; `status`'s content line derives from the generated file, its marker line from the live file (`resolve_custom_file`)

- [ ] **Step 1: Write the failing tests**

In `tests/test_content_layer/test_write_content.py`:

```python
def test_write_content_targets_generated_family_file(...):
    # after write_content(...): the file at system_colonization_path exists,
    # contains the provenance marker with system=<slug>, and the LIVE custom
    # file (resolve_custom_file) was NOT created/modified.

def test_write_content_commits_content_repo_not_runtime(...):
    # content root is a git repo; runtime folder is a separate git repo.
    # after write_content: git log -1 in the CONTENT root shows
    # "edcg: content <system>"; the runtime repo has no new commit.

def test_old_provenance_marker_still_parses(...):
    # a generated family file containing a v1 marker (no system= field)
    # parses via parse_content without error.
```

In `tests/test_content_layer/test_content_rewrite.py` and `tests/test_repo_layer/test_status.py`/`test_audit.py`: retarget the existing fixtures so authored content lives in the generated family file; `status` content counts come from it while marker counts still come from the live file.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `python -m pytest tests/test_content_layer tests/test_repo_layer -q`
Expected: FAIL on the new assertions.

- [ ] **Step 3: Implement**

- `custom_file.py::write_content`: resolve the target as `system_colonization_path(get_config())` (mkdir parents); build the provenance marker with the new `system=` field; append + write with `newline="\r\n"` (unchanged); commit via `GitRepo(config.content_definitions_root)` when `config.auto_commit and GitRepo.is_repo(...)`, staging the file path relative to the content root (same pattern as `repo/dossier.py::save_definition`). `WriteResult.file_path` returns the generated path.
- `rewrite.py`: replace `resolve_custom_file()` at the three call sites with the generated family file; staged rewrites now stage in the content repo.
- `status.py` (~159) and `audit.py`: content/authored-tag derivation reads `system_colonization_path`; marker derivation keeps `resolve_custom_file`.
- Update docstrings that say "live custom file" where the target is now the generated family file.

- [ ] **Step 4: Run the hermetic suite**

Run: `python -m pytest -q -m "not integration"`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-system-content/scripts/edcg tests/
git commit -m "feat: author edcg content into generated/ family file"
```

---

### Task 3: edcg `push --system`

**Files:**
- Create: `skills/edcopilot-system-content/scripts/edcg/content/push.py`
- Modify: `skills/edcopilot-system-content/scripts/edcg/cli.py` (parser + handler)
- Test: `tests/test_content_layer/test_push.py` (new)

**Interfaces:**
- Consumes: `layout.system_colonization_path`, `layout.resolve_custom_file`, `layout.slugify`, `PROVENANCE_RE` (Tasks 1–2); `edcg.repo.gitrepo.GitRepo`
- Produces (used by Task 7 docs):
  - `push.push_system(config, system_name: str) -> PushResult` where `PushResult` is a frozen dataclass: `file_path: Path` (live custom file), `commit_hash: Optional[str]`, `deployed_tags: int`, `backup_path: Optional[Path]`
  - CLI: `edcg.py push --system <name>` (required); exit 0 success / 1 refusal / 2 usage

**Push semantics (pinned):**
- Target tags = the `@`-tag lines of the system's blocks in the generated family file, selected by `system=<slug>` provenance field; blocks whose marker lacks `system=` (pre-v2 content) match when the tag line contains the system name.
- Managed region for a target tag in the live file: starts at the tag's `@` line; ends at the next line that is (a) any `@`-tag line, (b) a comment line (starts with `<!--`), or (c) EOF. A run of provenance/attribution comment lines directly above a managed run is consumed with it (mirrors edcph's writer). Every other line is preserved **verbatim**; the dominant newline style is preserved.
- Target tags absent from the live file are appended at EOF (with their provenance comment). Target tags present in live but absent from generated are **left untouched** (push never drops content).
- The live file is backed up to `<live folder>/backups/EDCoPilot.SpeechExtensions.Custom.<timestamp>.txt` before writing (same convention as edcph).
- When the live folder is a git repo and `config.auto_commit`: commit `edcg: deploy <system>` with the co-author trailer.

- [ ] **Step 1: Write the failing tests**

`tests/test_content_layer/test_push.py`:

```python
def test_push_deploys_system_blocks(tmp_path, ...):
    # generated family file has blocks for X and Y (system= fields); live file
    # has header + user token + X block + Y block. push_system(config, "X")
    # replaces X's region; header, token, Y stay byte-identical.

def test_push_appends_missing_system(tmp_path, ...):
    # live file lacks X entirely; push_system adds X's blocks at EOF.

def test_push_does_not_touch_other_systems(tmp_path, ...):
    # pushing X leaves every Y line byte-identical (Review Focus #5).

def test_push_preserves_non_managed_lines(tmp_path, ...):
    # EDCoPilot header comments, @RandomShipName token, edcph-style
    # attribution comments all survive verbatim (Review Focus #1).

def test_push_matches_by_tag_without_system_field(tmp_path, ...):
    # pre-v2 generated content (no system= field) still matches by tag name
    # (Review Focus #3).

def test_old_provenance_marker_still_parses(...):  # if not already in Task 2

def test_push_backs_up_live_file(tmp_path, ...):
    # backups/EDCoPilot.SpeechExtensions.Custom.<ts>.txt exists with the
    # previous content.

def test_push_commits_runtime_repo(...):
    # live folder is a git repo -> commit "edcg: deploy <system>";
    # content root untouched.
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_content_layer/test_push.py -q`
Expected: FAIL (module/function does not exist).

- [ ] **Step 3: Implement `content/push.py` + CLI parser/handler**

Port the managed-region walk from `edcph/install/writer.py::_replace_managed_blocks` into edcg (self-contained skills: copy, do not import). Key regions by the target tag set from the generated family file. Wire `push_parser` in `build_parser()` with `--system` (required) and `set_defaults(func=command_push)`; handler mirrors `command_write_content`'s payload/refusal style (exit 1 with `error:`/`fix:` lines, never a traceback).

- [ ] **Step 4: Run the hermetic suite**

Run: `python -m pytest -q -m "not integration"`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-system-content/scripts/edcg tests/
git commit -m "feat: add edcg push --system deploy command"
```

---

### Task 4: edcph layout — `context/npc-phrases` rules, generated path, v1 refusal

**Files:**
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/common/config.py`
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/cli.py` (doctor)
- Test: `tests/test_canned_phrases/test_config.py`, `tests/test_canned_phrases/test_cli.py` (edcph's doctor tests live here, e.g. `test_doctor_exits_0_when_the_roots_exist`)

**Interfaces:**
- Produces (used by Task 5):
  - `config.PHRASES_DIR_NAME` value becomes the path fragment `"context/npc-phrases"` (so `phrases_dir(env)` = `<content_root>/context/npc-phrases`, `rules_file_path` follows unchanged)
  - `config.DESTINATION_DIR_NAME = "EdCoPilot.SpeechExtensions.Custom"`
  - `config.npc_phrases_path(env) -> Path` = `<content_root>/generated/EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt`
  - `config.old_layout_dirs(env) -> list[Path]` — existing top-level `phrases/` and/or `systems/` under the content root
  - `config.custom_file_path`, `master_file_path`, `state_dir`, `content_root`, `journal_dir` unchanged

- [ ] **Step 1: Write the failing tests**

```python
def test_rules_file_path_under_context_npc_phrases(...):
    # rules_file_path(env) == content_root / "context" / "npc-phrases" /
    #     "edcopilot-canned-phrases.rules.json"

def test_npc_phrases_path(...):
    # npc_phrases_path(env) == content_root / "generated" /
    #     "EdCoPilot.SpeechExtensions.Custom" / "NPC-Phrases.txt"

def test_old_layout_dirs(...):
    # content root with top-level phrases/ and systems/ -> both returned

def test_doctor_fails_on_v1_layout(...):
    # edcph doctor exit 1, FAIL line names the migration hints
    # (Review Focus #2)
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_canned_phrases -q`
Expected: FAIL on the new assertions.

- [ ] **Step 3: Implement**

Change the constant, add `DESTINATION_DIR_NAME`, `npc_phrases_path`, `old_layout_dirs`; doctor reports the v1 layout as a FAIL with the two `git mv` hints. Update docstrings. Update existing tests that assert `<root>/phrases/`.

- [ ] **Step 4: Run the hermetic suite**

Run: `python -m pytest -q -m "not integration"`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-canned-phrases/scripts/edcph tests/
git commit -m "feat: move edcph rules under context/ and add generated path"
```

---

### Task 5: edcph `write` + `push`, remove `install`, retarget `validate`

**Files:**
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/install/writer.py`
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/cli.py`
- Test: `tests/test_canned_phrases/test_install.py` (replace with `test_write.py` + `test_push.py`), `tests/test_canned_phrases/test_validate.py`, `tests/test_canned_phrases/test_cli.py`

**Interfaces:**
- Consumes: `config.npc_phrases_path`, `config.custom_file_path`, `config.state_dir` (Task 4); existing `writer._replace_managed_blocks`, `validate.checks.parse_custom_file`, `validate.checks.validate_file`
- Produces (used by Tasks 6–7):
  - `writer.write_family(payload: dict, family_path: Path) -> WriteFamilyResult` — renders the payload's managed blocks into the generated family file (surgical replacement in place; absent blocks appended). `WriteFamilyResult`: `file_path: Path`, `blocks_written: int`, `preserved_tags: int`. **No backup** (the generated file is git-tracked).
  - `writer.push_family(family_path: Path, live_path: Path, backup_dir: Path) -> PushFamilyResult` — parses the generated family file, surgically replaces the managed regions in the live file, backs the previous live file up to `backup_dir`. `PushFamilyResult`: `file_path`, `backup_path`, `blocks_written`, `preserved_tags`.
  - `writer.install` and `InstallResult` are **removed**.
  - CLI: `edcph.py write --payload <file|->`; `edcph.py push` (no flags); `edcph.py validate [--live]` (default target = generated family file; `--live` = live custom file); `install` subcommand removed. Exit codes 0/1/2 unchanged.
  - Missing/empty generated family file: `write` creates it; `push` is a successful no-op (0 blocks deployed) — never a crash.

- [ ] **Step 1: Write the failing tests**

`tests/test_canned_phrases/test_write.py`:

```python
def test_write_creates_family_file(...):        # payload -> NPC-Phrases.txt exists
def test_write_replaces_managed_blocks_in_place(...):  # re-write same payload: no growth
def test_write_rejects_invalid_payload(...):    # exit 1, aggregated error:/fix: lines
```

`tests/test_canned_phrases/test_push.py`:

```python
def test_push_deploys_family_to_live(...):      # generated -> live; backup created
def test_push_preserves_unmanaged_lines(...):   # header, @RandomShipName, edcg
                                               # provenance blocks byte-identical
                                               # (Review Focus #1)
def test_push_noop_when_family_missing(...):   # exit 0, 0 blocks, no live write
def test_push_backup_goes_to_state_dir(...):   # state_dir/backups/<name>
```

`tests/test_canned_phrases/test_validate.py`: default target is the generated family file; `--live` validates the live file. `tests/test_canned_phrases/test_cli.py`: `write`/`push` dispatch, `install` gone (exit 2 usage error naming valid commands).

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_canned_phrases -q`
Expected: FAIL on the new assertions.

- [ ] **Step 3: Implement**

- `writer.py`: split `install()` into `write_family` (payload → generated family file; no backup) and `push_family` (generated → live; backup to `backup_dir`). Both reuse `_replace_managed_blocks`/`_render_block`; the surgical engine is unchanged. Remove `install`/`InstallResult`.
- `cli.py`: replace the `install` parser with `write` (`--payload` required) and `push`; `validate` gains `--live`; handlers mirror the old `_install` refusal style (exit 1 with aggregated `error:`/`fix:`, exit 2 usage via argparse). `push` reads `config.npc_phrases_path(os.environ)` and writes `config.custom_file_path(os.environ)`, backing up into `config.state_dir(os.environ)`.
- Update `tests/test_canned_phrases/test_install.py` → `test_write.py` + `test_push.py` (move engine-level assertions, add the new ones above).

- [ ] **Step 4: Run the hermetic suite**

Run: `python -m pytest -q -m "not integration"`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-canned-phrases/scripts/edcph tests/
git commit -m "feat: add edcph write and push commands, remove install"
```

---

### Task 6: `generated/README.md` template (both skills)

**Files:**
- Create: `skills/edcopilot-canned-phrases/assets/generated-readme.md`
- Create: `skills/edcopilot-system-content/assets/generated-readme.md` (byte-identical to the above)
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/install/writer.py` (or `cli.py`) — refresh on `write`
- Modify: `skills/edcopilot-system-content/scripts/edcg/content/custom_file.py` — refresh on `write_content`
- Modify: `skills/edcopilot-system-content/scripts/edcg/cli.py` — `init` writes it
- Test: `tests/test_assets/test_generated_readme.py` (new)

**Interfaces:**
- Produces: `<content_root>/generated/README.md`, rewritten byte-identically on every family write and on `init`. Required content (substring-asserted): the `context/` vs `generated/` split; the family→destination map (`NPC-Phrases.txt` and `System-Colonization.txt` → `EDCoPilot.SpeechExtensions.Custom.txt`); push instructions; the note that EDCoPilot's header and user-defined tokens stay in the live file and are preserved by push.

- [ ] **Step 1: Write the failing tests**

```python
def test_readme_assets_are_identical():
    # the two assets/generated-readme.md files are byte-identical (Review Focus #4)

def test_readme_is_idempotent_across_skills(tmp_path):
    # edcg write_content then edcph write: README bytes identical each time

def test_readme_documents_mapping_and_push(tmp_path):
    # generated/README.md contains the four required substrings
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_assets/test_generated_readme.py -q`
Expected: FAIL (files do not exist).

- [ ] **Step 3: Implement**

Write the template once; copy it byte-identically into both `assets/`. Wire the refresh: `write_content` and edcph `write` copy their asset to `<content_root>/generated/README.md` (create parent dirs); `edcg.py init` writes it into the scaffold. Reading an asset from a script is allowed; referencing `assets/` from `scripts/` code paths that tests forbid does not apply here — the asset is data copied at runtime, matching how `all.rules.toml.example` is promoted.

- [ ] **Step 4: Run the hermetic suite + `skills-ref validate skills/*`**

Expected: all pass; validation clean.

- [ ] **Step 5: Commit**

```bash
git add skills/ tests/test_assets/test_generated_readme.py
git commit -m "feat: add generated/README.md template refreshed on every write"
```

---

### Task 7: Version 2.0.0, docs sweep, release gate

**Files:**
- Modify: `skills/edcopilot-system-content/SKILL.md`, `skills/edcopilot-canned-phrases/SKILL.md` (frontmatter `metadata.version`, description, process steps, command tables, commit conventions, resume rule)
- Modify: `skills/edcopilot-system-content/scripts/edcg/__init__.py`, `skills/edcopilot-canned-phrases/scripts/edcph/__init__.py`, `skills/edcopilot-system-content/scripts/edcg/content/custom_file.py` (`VERSION`)
- Modify: `tests/test_version_alignment.py` (assert `"2.0.0"`)
- Modify: `skills/edcopilot-system-content/references/workflow-details.md`, `skills/edcopilot-canned-phrases/references/workflow.md`, `skills/edcopilot-canned-phrases/references/format.md`, `README.md`, `CONTRIBUTING.md`, `docs/backlog.md`
- Modify (as the doc-assertion tests require): `tests/test_skill/test_skill_md.py`, `tests/test_skill/test_docs.py`, `tests/test_skill/test_references.py`, `tests/test_skill/trigger_eval_cases.json`

**Interfaces:**
- Consumes: every command surface from Tasks 1–6.

- [ ] **Step 1: Bump the five version strings**

Set both SKILL.md `metadata.version`, both `__init__.py` `__version__`, `edcg.content.custom_file.VERSION` to `2.0.0`; update `tests/test_version_alignment.py` to assert `"2.0.0"`. Run: `python -m pytest tests/test_version_alignment.py -q` → PASS.

- [ ] **Step 2: Update the docs**

- edcg SKILL.md: Process steps — `write-content` now writes the generated family file (step 10); new **push** step at the review gate (step 11 area: `edcg.py push --system <name>` after approval); resume rule reworded ("the generated file shows what is written, the custom file shows what is deployed"); commit conventions — one design cycle leaves the content commit in the **content** repo and `edcg: deploy <system>` + marker add + marker remove in the runtime repo; Setup step 2/4 wording for `context/systems`.
- edcph SKILL.md: description frontmatter ("write and push" replaces "install with backup"); command table (`write`, `push`, `validate [--live]`; `install` removed); Setup table (rules path `context/npc-phrases`); loop wording (scan → interview → generate → validate → **write** → **push** → report); the agent-commit step for `NPC-Phrases.txt` (conventional subject + trailer).
- references: `workflow.md` (edcph loop), `workflow-details.md` (edcg roots/layout), `format.md` (managed-block wording) — sweep for `phrases/`, `systems/`, `install`, "live custom file" and fix.
- `README.md`: Usage section describes the generated/ workflow and push. `CONTRIBUTING.md`: "Adding a new skill" gains the generated-family rule (new family = new file under `generated/<destination>/`; new destination = new folder). `docs/backlog.md`: close/annotate the items this supersedes.

- [ ] **Step 3: Update doc-assertion tests**

Fix `tests/test_skill/*` and `trigger_eval_cases.json` wherever they assert removed/renamed text (`install`, old paths). Run the full hermetic suite.

- [ ] **Step 4: Release gate**

Run: `python -m pytest -q -m "not integration"` → all pass.
Run: `skills-ref validate skills/*` → clean.
Run: `python -m ruff check skills/ tests/` (or the repo's lint command) → clean.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: release 2.0.0 — generated-output separation"
```

---

### Task 8: One-time migration of CMDR-Skyrunner42-EDCoPilot-Customization-Context (manual, extraction-based)

**Not part of the skills.** Run after the 2.0.0 commit exists. Extraction, never regeneration.

**Files (context repo):**
- Move: `phrases/` → `context/npc-phrases/`; `systems/` → `context/systems/`
- Create: `generated/EdCoPilot.SpeechExtensions.Custom/{NPC-Phrases,System-Colonization}.txt`, `generated/README.md`
- Modify: `README.md`, `skills-lock.json`

- [ ] **Step 1: Restructure with git mv**

```powershell
cd F:\Users\Ian\Development\EDCoPilot-customization\CMDR-Skyrunner42-EDCoPilot-Customization-Context
git mv phrases context\npc-phrases
git mv systems context\systems
```

- [ ] **Step 2: Extract from the live file**

Write a throwaway script (run from a temp dir, not committed) that reads `C:\EDCoPilot\User custom files\EDCoPilot.SpeechExtensions.Custom.txt` and splits it:
- edcph-managed blocks (runs opened by `<!-- Prompted-By:` / `<!-- Authored-By:` attribution comments, through their `@Associate` regions) → `generated\EdCoPilot.SpeechExtensions.Custom\NPC-Phrases.txt`
- edcg blocks (each opened by a `<!-- provenance: generator=edcopilot_customization_generator` comment, through the block's tag+lines to the next boundary) → `generated\EdCoPilot.SpeechExtensions.Custom\System-Colonization.txt`
- Everything else (EDCoPilot header, `@RandomShipName` and other user tokens, unmanaged tags) → not extracted; it stays in the live file and push preserves it.
Delete the now-redundant tracked snapshot `context\npc-phrases\EDCoPilot.SpeechExtensions.Custom.txt` (`git rm`) — it lives on in history. The human reviews the split before committing.

- [ ] **Step 3: README + lock + verify**

- `generated\README.md`: copied from the skill asset (or written by the first v2 run).
- `skills-lock.json`: re-pin `edcopilot-system-content` to the 2.0.0 commit; add an `edcopilot-canned-phrases` entry pinned to the same commit.
- Context-repo `README.md`: describe `context/`, `generated/`, the push workflow, and the manual-copy option.
- Verify: `edcg.py doctor` and `edcph.py doctor` pass against the migrated repo; `edcg.py status`/`audit --system <name>` show authored content from `generated/`; an EDCoPilot restart still loads the live file; `git status` clean after committing the migration.

- [ ] **Step 4: Commit the migration (context repo)**

```powershell
git add -A
git commit -m "feat: migrate to v2 context/generated layout"
```

---

## Self-review notes

- Spec coverage: every section of the spec maps to a task — layout (1, 4), authored source (2), push (3, 5), README (6), version+docs (7), migration (8). The spec's "left to the builder" items are decided here: push region classification (Task 3), `validate --live` (Task 5), README wording requirements (Task 6).
- Type consistency: `system_colonization_path`/`npc_phrases_path` names, `PushResult`/`WriteFamilyResult`/`PushFamilyResult` field sets, and the `system=<slug>` marker field are used identically across tasks.
- Proportion: the plan is ~2x the spec; the code-touching detail is confined to signatures, constants, and test names — bodies are left to the implementer.
