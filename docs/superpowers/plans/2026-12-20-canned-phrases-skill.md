# Canned NPC Phrases Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a second shareable skill, `edcopilot-canned-phrases`, that lets any EDCoPilot user generate their own canned NPC phrase overrides (scan journals → report new fixed phrases → interview → generate to a target total → validate → install with backup).

**Architecture:** A self-contained skill under `skills/edcopilot-canned-phrases/` (SKILL.md, references/, assets/, scripts/) following the sibling `edcopilot-system-content`'s house conventions: a thin launcher script, an `edcph` package with argparse subcommands, hermetic pytest tests under `tests/test_canned_phrases/`. Generation is agent prose guided by SKILL.md; scripts do the mechanical parts (scan, classify, diff, validate, install, state).

**Tech Stack:** Python 3.14, stdlib only (no third-party deps), pytest, argparse, JSON rules file, UTF-8 without BOM.

**Spec:** `docs/superpowers/specs/2026-12-20-canned-phrases-skill-design.md`

## Global Constraints

- Windows, EDCoPilot, Python 3.14; scripts are **stdlib only** (no httpx/GitPython/git — the new skill needs no network and no content repo).
- Hermetic tests only: `tmp_path` fixtures, no network, no real EDCoPilot folders, no real journals.
- Conventional commit subjects; exactly one trailer `Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>` in the final paragraph, one blank line above it.
- SKILL.md body under 500 lines (CONTRIBUTING rule); `skills-ref validate` passes for the new skill.
- Output files: UTF-8 **without BOM**; generated phrase lines kept ASCII-safe.
- No personal paths hardcoded; roots resolve via env (with sibling-var fallback) → documented default.
- Fixed canned NPC phrases only; templated/variable families are reported but never generated for.
- N (target total per phrase) is a variable from the rules file; include-original question defaults yes; top-up is additive, never trim.
- Exit codes match the sibling: 0 success, 1 refused/findings, 2 usage error (stderr message, no JSON on stdout).

## Review Focus

The spec implies these input classes; each gets a test in the owning task:

1. **Journals with zero npc `ReceiveText` events** — `scan` must report an empty result gracefully (exit 0, empty lists), never crash or hang. → Task 4.
2. **Custom file with no `@Associate` lines (first run)** — coverage is empty; every scanned fixed phrase is new; install must create the file if absent. → Tasks 4, 7.
3. **Existing custom file with CRLF, LF, or a BOM** — install preserves the dominant newline style and never introduces a BOM; validator flags a BOM as an error finding. → Tasks 6, 7.
4. **A `<token>` used in a generated line that resolves to nothing** (typo, or a pool member containing an unresolvable nested token) — validator errors; nested tokens resolve through master-file tags, custom-file tags, or pools. → Task 6.
5. **Rules file missing or corrupt** — defaults apply (N unset → count check warns, not errors); corrupt JSON is diagnosed, not a traceback. → Task 5.
6. **Master file absent** (EDCoPilot not installed / unusual root) — token inventory is empty; collision and resolution checks degrade to warnings; doctor reports the missing root. → Task 6.
7. **A templated family observed with exactly one expansion** (e.g. the player only ever visited one system) — still classified templated (it contains a digit run) and skipped; the report shows it so the player can eyeball it. → Task 3.
8. **Multiple `@Associate` keys mapping to one tag** — coverage treats them as one covered text each; install replaces the whole run of associate lines + block in place. → Tasks 4, 7.

---

### Task 1: Skill skeleton, package, version, structural tests

**Files:**
- Create: `skills/edcopilot-canned-phrases/SKILL.md`
- Create: `skills/edcopilot-canned-phrases/scripts/edcph.py`
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/__init__.py`
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/cli.py`
- Create: `skills/edcopilot-canned-phrases/assets/rules-example.json`
- Create: `tests/test_canned_phrases/conftest.py`
- Create: `tests/test_canned_phrases/test_skill_md.py`
- Modify: `tests/test_version_alignment.py`

**Interfaces:**
- Produces: `edcph.__version__ == "1.0.0"`; `edcph.cli.build_parser() -> argparse.ArgumentParser`; `edcph.cli.main(argv: list[str] | None) -> int`; the SKILL.md frontmatter shape every later task's structural tests assert.

- [ ] **Step 1: Write the failing structural tests** — `tests/test_canned_phrases/test_skill_md.py`, mirroring `tests/test_skill/test_skill_md.py`'s patterns:

```python
import re
from pathlib import Path
import yaml  # only if already a dev dep; otherwise parse frontmatter manually

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "edcopilot-canned-phrases"
SKILL_MD = SKILL_DIR / "SKILL.md"

class TestFrontmatter:
    def test_frontmatter_has_the_pinned_fields(self): ...      # name, description, license, compatibility, metadata
    def test_name_matches_the_skill_folder(self): ...            # data["name"] == "edcopilot-canned-phrases" == SKILL_DIR.name
    def test_description_covers_activation_keywords(self): ...   # keywords: canned, npc, phrase, override, edcopilot, elite dangerous, speech extensions, journal, token
    def test_license_is_gpl_3(self): ...                        # == "GPL-3.0"
    def test_compatibility_names_the_runtime_requirements(self):  # "Requires Windows (EDCoPilot), Python 3.14+" and len <= 500
    def test_metadata_carries_the_release_version(self): ...      # == edcph.__version__ == "1.0.0"

class TestBodyShape:
    def test_body_is_under_500_lines(self): ...
    def test_body_has_the_spine_sections_in_order(self): ...      # EXPECTED_SECTIONS list, order asserted
    def test_every_linked_reference_exists(self): ...               # each references/ link resolves to a non-empty file
```

`EXPECTED_SECTIONS = ["Setup", "Interview", "Scan", "Generate", "Validate", "Install", "Report", "References"]` (the eight spine headings, `## ` level, in order).

- [ ] **Step 2: Run to verify failure** — `python -m pytest tests/test_canned_phrases/test_skill_md.py -q` → FAIL (SKILL.md missing).
- [ ] **Step 3: Implement the skeleton**
  - `SKILL.md`: frontmatter (`name: edcopilot-canned-phrases`, description carrying the keywords above, `license: GPL-3.0`, `compatibility: Requires Windows (EDCoPilot), Python 3.14+`, `metadata:` → `version: "1.0.0"`); body with the eight `##` spine sections as stubs (content filled in Task 8).
  - `scripts/edcph.py`: thin launcher — `from edcph.cli import main; raise SystemExit(main())` (mirror `scripts/edcg.py`).
  - `scripts/edcph/__init__.py`: `__version__ = "1.0.0"`.
  - `scripts/edcph/cli.py`: `build_parser()` with subparsers `doctor`, `scan`, `validate`, `install`, `rules`, `version`; `main(argv)` dispatches; `version` prints `edcph.__version__`; usage errors exit 2 with the message on stderr and no JSON on stdout.
  - `assets/rules-example.json`: a valid example rules file (schema pinned in Task 5).
  - `tests/test_canned_phrases/conftest.py`: insert `skills/edcopilot-canned-phrases/scripts` into `sys.path`; fixture `clean_env` that `monkeypatch.delenv`s `EDCPH_EDCOPILOT_ROOT`, `EDCPH_JOURNAL_DIR`, `EDCPH_STATE_DIR`, `EDCG_EDCOPILOT_ROOT`, `EDCG_JOURNAL_DIR` and chdirs to `tmp_path`.
- [ ] **Step 4: Run to verify pass** — structural tests green; `python skills/edcopilot-canned-phrases/scripts/edcph.py version` prints `1.0.0`; `--help` exits 0.
- [ ] **Step 5: Extend version alignment** — add `tests/test_canned_phrases/test_version_alignment.py` (or extend the existing file) asserting the new skill's three strings agree: SKILL.md `metadata.version` == `edcph.__version__` == `"1.0.0"`. Run both alignment tests.
- [ ] **Step 6: Commit** — `feat: add edcopilot-canned-phrases skill skeleton` + trailer.

---

### Task 2: Config and roots resolution

**Files:**
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/common/__init__.py`
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/common/config.py`
- Create: `tests/test_canned_phrases/test_config.py`

**Interfaces:**
- Consumes: nothing (stdlib only).
- Produces (all take `env: Mapping[str, str]`, defaulting to `os.environ` at the call site):
  - `edcopilot_root(env) -> Path` — `EDCPH_EDCOPILOT_ROOT` → fallback `EDCG_EDCOPILOT_ROOT` → default `C:\EDCoPilot`.
  - `custom_files_dir(env) -> Path` — `<root> / "User custom files"` (sibling G1 semantics: the env var names the install root).
  - `custom_file_path(env) -> Path` — `<custom_files_dir> / "EDCoPilot.SpeechExtensions.Custom.txt"`.
  - `master_file_path(env) -> Path` — `<root> / "working" / "EDCoPilot.SpeechExtensions.txt"`.
  - `journal_dir(env) -> Path` — `EDCPH_JOURNAL_DIR` → fallback `EDCG_JOURNAL_DIR` → default `%USERPROFILE%\Saved Games\Frontier Developments\Elite Dangerous`.
  - `state_dir(env) -> Path` — `EDCPH_STATE_DIR` → default `custom_files_dir(env)` (state lives next to the custom file).
  - `rules_file_path(env) -> Path` — `<state_dir> / "edcopilot-canned-phrases.rules.json"`.
  - `env_value(env, name) -> str | None` — case-insensitive, `""` treated as unset (mirror `edcg.common.config`).

- [ ] **Step 1: Write the failing tests** — `tests/test_canned_phrases/test_config.py`:

```python
def test_env_override_wins(clean_env, monkeypatch): ...        # EDCPH_EDCOPILOT_ROOT set → edcopilot_root returns it
def test_edcg_fallback_when_edcph_unset(clean_env, monkeypatch): ...  # only EDCG_EDCOPILOT_ROOT set → same value
def test_default_root_when_no_env(clean_env): ...               # C:\EDCoPilot (monkeypatch pathlib? assert the string form)
def test_custom_files_dir_is_child_of_root(...): ...              # root / "User custom files"
def test_custom_file_path_is_in_custom_files_dir(...): ...
def test_master_file_path_is_under_working(...): ...
def test_journal_dir_env_override_and_default(...): ...
def test_state_dir_defaults_to_custom_files_dir(...): ...
def test_state_dir_override(...): ...
def test_rules_file_path_is_in_state_dir(...): ...
def test_empty_env_value_is_unset(...): ...                       # "" behaves like absent
```

Use `monkeypatch.setenv`/`delenv` for every env case; never touch the real `os.environ` beyond monkeypatch.

- [ ] **Step 2: Run to verify failure** → FAIL (module missing).
- [ ] **Step 3: Implement `edcph/common/config.py`** — the seven resolvers above, stdlib only, case-insensitive env lookup treating `""` as unset.
- [ ] **Step 4: Run to verify pass** — `python -m pytest tests/test_canned_phrases/test_config.py -q` green.
- [ ] **Step 5: Commit** — `feat: add roots and env resolution for canned-phrases skill` + trailer.

---

### Task 3: Journal scanner core — extraction and fixed/templated classification

**Files:**
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/scan/__init__.py`
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/scan/journal.py`
- Create: `tests/test_canned_phrases/test_scan_journal.py`

**Interfaces:**
- Consumes: `edcph.common.config.journal_dir` (Task 2) for the directory; nothing else.
- Produces:
  - `find_journal_files(journal_dir: Path) -> list[Path]` — `Journal.*.log`, sorted by mtime.
  - `iter_npc_texts(files: Iterable[Path]) -> Iterator[str]` — yields the spoken text of every `ReceiveText` event with `Channel == "npc"`; `Message_Localised` when present, else `Message`; skips malformed JSON lines.
  - `classify(text: str) -> str` — `"templated"` if the text contains a maximal digit run or a comma-separated number, else `"fixed"`.
  - `shape(text: str) -> str` — every maximal run of `[0-9]` replaced by a single `#`, whitespace collapsed; used to group templated families in the report.
  - `distinct_texts(texts: Iterable[str]) -> dict[str, int]` — text → occurrence count.
  - `templated_families(texts: Iterable[str]) -> list[dict]` — group templated texts by `shape`; each family: `{"shape": str, "occurrences": int, "expansions": int, "samples": list[str]}` (samples capped at 5).

- [ ] **Step 1: Write the failing tests** — `tests/test_canned_phrases/test_scan_journal.py`:

```python
def write_journal(tmp_path, lines): ...   # helper: write Journal.2026-01-01T000000.01.log

def test_iter_npc_texts_yields_localised_text(...): ...        # Message_Localised preferred
def test_iter_npc_texts_falls_back_to_message(...): ...         # no Message_Localised → Message
def test_iter_npc_texts_skips_non_npc_channels(...): ...        # Channel wing/starsystem/player/local excluded
def test_iter_npc_texts_skips_malformed_lines(...): ...          # bad JSON ignored, no crash
def test_iter_npc_texts_empty_dir(...): ...                      # no journal files → empty iterator
def test_classify_flags_digit_runs(...): ...                     # "Entered Channel: HIP 25183" → templated
def test_classify_flags_comma_numbers(...): ...                   # "389,000 Cr" → templated
def test_classify_fixed_for_plain_text(...): ...                  # "Docking request granted." → fixed
def test_single_expansion_templated_family(...): ...               # Review Focus #7: one expansion → still templated shape, reported
def test_shape_collapses_digit_runs(...): ...                      # "HIP 25183"/"HIP 93456" → same shape "HIP #"; "LP 932-12" → distinct shape "LP #-#"
def test_templated_families_groups_by_shape(...): ...              # counts + samples
def test_distinct_texts_counts(...): ...
def test_find_journal_files_sorted(...): ...
```

- [ ] **Step 2: Run to verify failure** → FAIL.
- [ ] **Step 3: Implement `edcph/scan/journal.py`** — stdlib `json` + `glob`; the classification rule is exactly "contains a maximal digit run OR a comma-separated number" (pin it in a docstring so later tasks match).
- [ ] **Step 4: Run to verify pass** → green.
- [ ] **Step 5: Commit** — `feat: add journal scanner core for canned-phrases skill` + trailer.

---

### Task 4: Scan CLI — coverage diff, channel report, JSON output

**Files:**
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/scan/coverage.py`
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/cli.py` (wire `scan`)
- Create: `tests/test_canned_phrases/test_scan_coverage.py`

**Interfaces:**
- Consumes: Task 3 (`iter_npc_texts`, `classify`, `shape`, `templated_families`, `distinct_texts`), Task 2 (`journal_dir`, `custom_file_path`).
- Produces:
  - `edcph.scan.coverage.associate_keys(custom_file: Path) -> set[str]` — every `@Associate:<tag>=<key>` value, stripped; empty set when the file is absent or has none.
  - `edcph.scan.coverage.uncovered(texts: Iterable[str], covered: set[str]) -> list[str]` — distinct texts not exactly in `covered` (compare stripped strings).
  - `edcph.cli.cmd_scan(argv) -> int` — resolves roots, scans, prints a JSON report to stdout: `{"new_fixed_phrases": [str], "templated_families": [dict], "channel_counts": {str: int}, "coverage": {"scanned": int, "covered": int, "new": int}}`; exit 0 always (an empty scan is a valid result — Review Focus #1); usage errors exit 2.

- [ ] **Step 1: Write the failing tests** — `tests/test_canned_phrases/test_scan_coverage.py`:

```python
def test_associate_keys_empty_for_missing_file(...): ...        # Review Focus #2
def test_associate_keys_extracts_values(...): ...                 # multiple @Associate lines → set of keys
def test_associate_keys_strips_whitespace(...): ...
def test_uncovered_diffs_exact_match(...): ...
def test_uncovered_empty_when_all_covered(...): ...
def test_scan_cli_reports_new_fixed_phrases(...): ...             # tmp journal dir + custom file via env override; JSON on stdout, exit 0
def test_scan_cli_empty_journals_exit_zero(...): ...              # Review Focus #1: no npc events → empty lists, exit 0
def test_scan_cli_reports_templated_families(...): ...            # families grouped, not in new_fixed_phrases
def test_scan_cli_counts_channels(...): ...                       # wing/starsystem/etc. counted, npc excluded from new_fixed
def test_scan_cli_coverage_numbers(...): ...                      # scanned/covered/new consistent
def test_scan_cli_usage_error_exit_2(...): ...                     # bad flag → exit 2, stderr message, no stdout JSON
```

- [ ] **Step 2: Run to verify failure** → FAIL.
- [ ] **Step 3: Implement `coverage.py` and wire `cmd_scan`** into `cli.py`'s `scan` subparser (`--journal-dir`, `--edcopilot-root` optional overrides feeding the env mapping; defaults from Task 2).
- [ ] **Step 4: Run to verify pass** → green; full hermetic suite still green (`python -m pytest -q -m "not integration"`).
- [ ] **Step 5: Commit** — `feat: add scan command with coverage diff` + trailer.

---

### Task 5: Rules file (persistent state)

**Files:**
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/state/__init__.py`
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/state/rules.py`
- Create: `tests/test_canned_phrases/test_rules.py`
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/cli.py` (wire `rules`)

**Interfaces:**
- Consumes: Task 2 (`rules_file_path`), Task 1 (cli wiring pattern).
- Produces:
  - `edcph.state.rules.Rules` — dataclass: `target_total: int | None`, `include_original: bool = True`, `themes: list[str]`, `references: list[str]`, `lore: list[str]`, `filters: list[str]`, `content_limits: str`, `pools: dict[str, list[str]]`, `pool_provenance: dict[str, str]`, `managed_tags: list[str]`.
  - `RulesError(Exception)` — raised with a diagnosis message on corrupt/unreadable state (Review Focus #5).
  - `load_rules(path: Path) -> Rules` — missing file → defaults (`target_total=None`, `include_original=True`, empty lists); corrupt JSON → `RulesError` naming the path and the parse error, never a traceback.
  - `save_rules(path: Path, rules: Rules) -> None` — atomic (write temp + `os.replace`), UTF-8 without BOM, stable key order, `\n` endings.
  - `edcph.cli.cmd_rules(argv) -> int` — subcommands: `show` (print the rules JSON), `set <key> <value>` (validate the key against the schema; `target_total` parses as int, `include_original` as bool), `pool-add <tag> <member>...`, `pool-remove <tag> <member>...`, `pools` (inventory with provenance). Usage errors exit 2.

Rules file schema (JSON — pinned by `assets/rules-example.json` and the tests):

```json
{
  "target_total": 5,
  "include_original": true,
  "themes": [], "references": [], "lore": [], "filters": [],
  "content_limits": "",
  "pools": {"SomewhereSpecial": ["place1", "place2"]},
  "pool_provenance": {"SomewhereSpecial": "auto"},
  "managed_tags": []
}
```

- [ ] **Step 1: Write the failing tests** — `tests/test_canned_phrases/test_rules.py`:

```python
def test_load_missing_file_returns_defaults(...): ...        # Review Focus #5: target_total None, include_original True
def test_load_corrupt_file_raises_rules_error(...): ...      # diagnosis names path, no traceback
def test_save_load_roundtrip(...): ...
def test_save_is_atomic_and_utf8_no_bom(...): ...             # no BOM bytes; content survives
def test_save_stable_key_order(...): ...
def test_set_target_total_parses_int(...): ...
def test_set_target_total_rejects_non_int(...): ...           # exit 2, stderr message
def test_set_include_original_parses_bool(...): ...
def test_set_unknown_key_rejected(...): ...
def test_pool_add_records_auto_provenance(...): ...
def test_pool_remove_drops_members_and_provenance(...): ...
def test_pools_inventory_shows_provenance(...): ...
def test_rules_cli_show_roundtrips(...): ...                  # via cmd_rules with env-overridden state dir
```

- [ ] **Step 2: Run to verify failure** → FAIL.
- [ ] **Step 3: Implement `edcph/state/rules.py`** and wire `cmd_rules` into `cli.py`.
- [ ] **Step 4: Run to verify pass** → green; full hermetic suite green.
- [ ] **Step 5: Commit** — `feat: add rules state file for canned-phrases skill` + trailer.

---

### Task 6: Validator

**Files:**
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/validate/__init__.py`
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/validate/checks.py`
- Create: `tests/test_canned_phrases/test_validate.py`
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/cli.py` (wire `validate`)

**Interfaces:**
- Consumes: Task 5 (`Rules` — target_total, include_original, pools), Task 2 (`custom_file_path`, `master_file_path`), Task 3 (`classify` is NOT used here — the validator checks structure/tokens/counts, not fixed-vs-templated).
- Produces:
  - `edcph.validate.checks.Block` — dataclass: `tag: str`, `associate_keys: list[str]`, `lines: list[str]`, `has_replace: bool`.
  - `parse_custom_file(text: str) -> list[Block]` — splits the file into blocks; a managed block = the run of `@Associate:<tag>=<key>` lines followed by the `@<tag>` line and its phrase lines.
  - `Finding` — dataclass: `level: str` (`"error"`/`"warning"`), `code: str`, `message: str`.
  - `master_token_names(master_file: Path) -> set[str]` — tag names defined in the master file (read-only; empty set when the file is missing — Review Focus #6).
  - `validate_file(blocks: list[Block], rules: Rules, master_tokens: set[str], custom_file_tags: set[str]) -> list[Finding]` — checks:
    - **structure**: every `@Associate:<tag>=` key has a matching `@<tag>` block; tag names match `[A-Za-z0-9_]+`; a `REPLACE` line only appears as the first line of a block.
    - **counts**: each managed block's phrase-line count (excluding comments, `@Associate`/`@tag` headers, `REPLACE`, blanks) is `>= rules.target_total` when set; when `target_total` is None → one warning, not an error (Review Focus #5).
    - **ascii**: managed-block phrase lines are ASCII (error); preserved/non-managed content is not checked.
    - **encoding**: the file is UTF-8 and carries no BOM (error on BOM — Review Focus #3).
    - **token resolution**: every `<token>` in a managed line resolves to a master-file token, a custom-file tag, or a pool — **including nested tokens inside pool member lines** (error on an unresolvable token — Review Focus #4).
    - **collisions**: a pool tag name that collides with a master-file tag or another custom-file tag is an error.
  - `edcph.cli.cmd_validate(argv) -> int` — prints aggregated `error:`/`warning:` lines to stderr; exit 1 if any error-level finding, else 0; usage errors exit 2.

- [ ] **Step 1: Write the failing tests** — `tests/test_canned_phrases/test_validate.py`:

```python
def test_parse_custom_file_blocks(...): ...                     # associate run + tag block grouped
def test_validate_structure_missing_block_for_associate(...): ...
def test_validate_structure_bad_tag_name(...): ...
def test_validate_structure_replace_misplaced(...): ...
def test_validate_counts_below_target_errors(...): ...            # target_total=5, block has 3 → error
def test_validate_counts_at_target_passes(...): ...
def test_validate_counts_warns_when_target_unset(...): ...        # Review Focus #5
def test_validate_ascii_error_on_non_ascii_managed_line(...): ...
def test_validate_ignores_non_ascii_in_preserved_content(...): ...
def test_validate_bom_is_error(...): ...                         # Review Focus #3
def test_validate_token_resolves_via_master(...): ...
def test_validate_token_resolves_via_pool(...): ...
def test_validate_nested_token_in_pool_member_resolves(...): ...   # Review Focus #4
def test_validate_unresolvable_token_errors(...): ...
def test_validate_pool_collision_with_master_errors(...): ...
def test_validate_pool_collision_with_custom_tag_errors(...): ...
def test_validate_master_missing_degrades_to_warning(...): ...     # Review Focus #6
def test_validate_cli_exit_codes(...): ...                        # 1 with errors, 0 clean, 2 usage
```

- [ ] **Step 2: Run to verify failure** → FAIL.
- [ ] **Step 3: Implement `edcph/validate/checks.py`** and wire `cmd_validate`.
- [ ] **Step 4: Run to verify pass** → green; full hermetic suite green.
- [ ] **Step 5: Commit** — `feat: add validator for canned-phrases skill` + trailer.

---

### Task 7: Installer

**Files:**
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/install/__init__.py`
- Create: `skills/edcopilot-canned-phrases/scripts/edcph/install/writer.py`
- Create: `tests/test_canned_phrases/test_install.py`
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/cli.py` (wire `install`)

**Interfaces:**
- Consumes: Task 5 (`Rules` — managed_tags, pools), Task 2 (`custom_file_path`, `state_dir`), Task 6 (`parse_custom_file`).
- Produces:
  - Payload schema (JSON, read from `--payload <file>` or stdin `-`): `{"blocks": [{"tag": str, "associate_keys": [str], "lines": [str]}], "pools": {tag: [members]}, "provenance": {"generator": str, "version": str, "prompted_by": str, "authored_by": str, "timestamp": str}}`. No `replace` field: the `@Associate` mechanism already performs the replacement; the wiki's `REPLACE` keyword is an event-tag feature outside this skill's scope (YAGNI).
  - `edcph.install.writer.InstallResult` — dataclass: `backup_path: Path | None`, `written_path: Path`, `blocks_written: int`, `preserved_tags: int`.
  - `edcph.install.writer.install(payload: dict, custom_file: Path, state_dir: Path) -> InstallResult` — mechanics:
    - Read the existing custom file if present; detect its dominant newline (`\r\n` vs `\n`); a new file uses `os.linesep`.
    - Parse into blocks; **surgically replace** each managed block in place (the run of `@Associate` lines + `@<tag>` block); append managed blocks not yet present at end of file.
    - Write pools as `@<tag>` blocks (append or replace by name).
    - Preserve every non-managed line verbatim (header comments, system-content tags, blank lines) — Review Focus #2.
    - Write one provenance comment line per managed block (UTF-8, structured: generator, version, prompted-by, authored-by, timestamp — mirror the sibling's G3 shape, no emoji mojibake).
    - Back up the previous custom file to `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<timestamp>.txt` before writing (skip when the file does not exist).
    - Write UTF-8 **without BOM**, preserving the dominant newline.
  - `edcph.cli.cmd_install(argv) -> int` — `--payload <file>` or `-` for stdin; exit 0 on success, 1 on refusal (invalid payload: missing required fields → aggregated `error:`/`fix:` message on stderr, no traceback), 2 on usage error.

- [ ] **Step 1: Write the failing tests** — `tests/test_canned_phrases/test_install.py`:

```python
def test_install_creates_missing_file(...): ...                   # Review Focus #2
def test_install_preserves_non_managed_verbatim(...): ...          # system-content tags untouched
def test_install_replaces_managed_block_in_place(...): ...         # position preserved
def test_install_appends_new_managed_blocks(...): ...
def test_install_replaces_multiple_associate_keys_for_one_tag(...): ...  # Review Focus #8
def test_install_writes_pools_as_tag_blocks(...): ...
def test_install_backs_up_previous_file(...): ...
def test_install_skips_backup_for_new_file(...): ...
def test_install_utf8_no_bom(...): ...                            # Review Focus #3
def test_install_preserves_crlf(...): ...
def test_install_provenance_comment_per_block(...): ...             # structured, ASCII-safe fields
def test_install_invalid_payload_refuses_exit_1(...): ...            # aggregated error:/fix:, no traceback
def test_install_cli_exit_codes(...): ...                           # 0 success, 1 refusal, 2 usage
def test_install_idempotent_second_run(...): ...                     # same payload twice → same managed content
```

- [ ] **Step 2: Run to verify failure** → FAIL.
- [ ] **Step 3: Implement `edcph/install/writer.py`** and wire `cmd_install`.
- [ ] **Step 4: Run to verify pass** → green; full hermetic suite green.
- [ ] **Step 5: Commit** — `feat: add installer for canned-phrases skill` + trailer.

---

### Task 8: References and SKILL.md body

**Files:**
- Create: `skills/edcopilot-canned-phrases/references/format.md`
- Create: `skills/edcopilot-canned-phrases/references/voice.md`
- Create: `skills/edcopilot-canned-phrases/references/lore-sources.md`
- Create: `skills/edcopilot-canned-phrases/references/workflow.md`
- Modify: `skills/edcopilot-canned-phrases/SKILL.md` (fill the eight spine sections)
- Modify: `tests/test_canned_phrases/test_skill_md.py` (spine sections, reference links, documented commands)

**Interfaces:**
- Consumes: Tasks 1–7 (the CLI surface the body documents; the format rules the references capture).
- Produces: the agent-facing workflow — SKILL.md body + four references.

Content pins:
- `references/format.md` — the file format from the EDCoPilot wiki (captured, not fetched at runtime): `@Associate:<tag>=<exact game text>`, `@<tag>` blocks, `<token>` substitution, `(filter)` prefixes, the `REPLACE` keyword, the suppression trick (`@@Associate` + undefined dummy token), nested tokens (a pool member line may contain `<tokens>`), encoding rules (UTF-8 without BOM; ASCII-safe generated lines), and the translation consideration for non-English users.
- `references/voice.md` — the worked voice example: gritty, serious, wry, sarcastic, humorous; grounded in Elite Dangerous lore treating the game as canon; subtle sci-fi references (Star Trek, Star Wars, BSG, HHGTTG) not overt; no sexual or alcohol content. Presented as an example the player can adjust in the interview, not a hardwired rule.
- `references/lore-sources.md` — the ED lore sources: elite-academy, ED news, Wikipedia, edastro, the Fandom wiki.
- `references/workflow.md` — the loop: scan → report new fixed phrases (templated families reported, skipped) → interview (lore/rules/themes, N, include-original, pools) → generate (batching guidance for large runs) → validate → install with backup → report.
- `SKILL.md` body — the eight spine sections in order (`Setup`, `Interview`, `Scan`, `Generate`, `Validate`, `Install`, `Report`, `References`), under 500 lines, linking the four references, documenting every CLI command with its exit codes, and stating the fixed-phrase-only rule and the N/include-original semantics.

- [ ] **Step 1: Extend the structural tests** — add to `tests/test_canned_phrases/test_skill_md.py`: `test_body_has_the_spine_sections_in_order` (asserts `EXPECTED_SECTIONS`), `test_body_lists_the_reference_files` (every `references/` file is linked and exists), `test_every_documented_command_is_registered` (each command named in SKILL.md exists in `build_parser()`), `test_body_is_under_500_lines`. Run → FAIL.
- [ ] **Step 2: Write the references and fill the SKILL.md body** per the content pins above.
- [ ] **Step 3: Run to verify pass** → structural tests green; `skills-ref validate skills/edcopilot-canned-phrases` passes.
- [ ] **Step 4: Commit** — `docs: add canned-phrases skill references and workflow body` + trailer.

---

### Task 9: Repo integration

**Files:**
- Modify: `README.md` (new skill section)
- Modify: `docs/backlog.md` (item 19 resolution note)
- Modify: `.github/workflows/ci.yml` (smoke step for the new skill)

**Interfaces:**
- Consumes: everything above.

- [ ] **Step 1: README** — add an `### edcopilot-canned-phrases` section (use-when bullets: generate canned NPC phrase overrides, scan journals for new NPC phrases, add token pools for variety) and update the skill-structure diagram to show both skills.
- [ ] **Step 2: Backlog** — annotate item 19: the second skill arrived; the script-sharing decision for this skill is **self-contained** per CONTRIBUTING ("each skill is completely self-contained"); the canned-phrases skill is stdlib-only and shares no code with `edcg`.
- [ ] **Step 3: CI** — extend the Smoke checks step with `python skills/edcopilot-canned-phrases/scripts/edcph.py version` and `--help`. The existing `skills-ref validate` loop already covers the new directory.
- [ ] **Step 4: Verify** — `python -m pytest -q -m "not integration"` fully green (baseline 976 passed / 1 skipped / 9 deselected, plus the new tests); `skills-ref validate skills/edcopilot-canned-phrases` passes; `python skills/edcopilot-canned-phrases/scripts/edcph.py --help` exits 0.
- [ ] **Step 5: Commit** — `feat: integrate canned-phrases skill into repo docs and CI` + trailer. Push to `main` only after the user confirms (the release flow force-pushed `main`; do not push without asking).
