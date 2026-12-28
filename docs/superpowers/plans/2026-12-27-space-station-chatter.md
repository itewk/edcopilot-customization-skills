# EDCoPilot space station chatter (rename + station events family) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rename the `edcopilot-space-chatter` skill to `edcopilot-space-station-chatter` (2.0.0) and add the SpeechExtensions station events family (34 owned event tags in `Station-Events.txt`, surgical push into `EDCoPilot.SpeechExtensions.Custom.txt`) inside the same self-contained skill.

**Architecture:** Two families in one stdlib-only Python skill (`edcsc`): (A) the existing Space Chatter family, unchanged behaviour, paths and env vars; (B) a new events family with its own rules model (`state/events_rules.py`), tag registry/validator (`validate/events_checks.py`), attribution helpers (`common/attribution.py`), writer/reader/push (`write/events_writer.py`), and a parallel `edcsc.py events …` CLI group sharing `doctor`. SpeechExtensions syntax rules are copied/adapted from edcg (self-contained skill rule), not imported across skills.

**Tech Stack:** Python 3.14 stdlib only (`argparse`, `json`, `re`, `pathlib`, `subprocess` for git in push), pytest 9 hermetic tests under `tests/test_space_chatter/`, `skills-ref validate`.

**Spec:** `docs/superpowers/specs/2026-12-27-space-station-chatter-design.md`

## Global Constraints

- Python 3.14+ stdlib only in skill scripts (no third-party imports; `git` via stdlib `subprocess` only in runtime-repo push). Scripts never commit the content repository.
- Skill folder `skills/edcopilot-space-station-chatter`; launcher `scripts/edcsc.py`; package `edcsc`; env vars `EDCSC_*` unchanged; existing Space Chatter paths/state/behaviour byte-compatible (`context/space-chatter/*`, `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`, `EDCoPilot.SpaceChatter.Custom.txt`).
- Version `2.0.0` in SKILL.md `metadata.version`, `edcsc.__version__`, and the events attribution line `using edcopilot-space-station-chatter@2.0.0`.
- Exit codes: 0 success, 1 refused/findings, 2 usage error (usage message on stderr, nothing on stdout).
- Events rules file: `context/station-events/edcopilot-space-station-chatter.events.rules.json`; events family file: `generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`; live: `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt`; master (read-only): `<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt`; non-git backups: `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`.
- Events file output UTF-8 without BOM, dominant newline preserved; reads `utf-8-sig`; content lines printable ASCII 0x20–0x7E; attribution comment lines may carry 🤖; writes atomic (temp sibling + `os.replace`); rules JSON LF UTF-8 no BOM in schema order, indent 2.
- 34 owned tags, shapes, per-event tokens/voices, filters, `{N}` and `REPLACE` rules exactly as the spec and Task 4's registry data.
- No author identity strings (`skyrunner`, `ii-42`, case-insensitive) anywhere in the skill folder. SKILL.md body < 500 lines, every reference/asset linked, every relative link resolves.
- Tests hermetic (no network, no real EDCoPilot folders, `tmp_path` only). Run them with the repo venv interpreter (system `python` is not on PATH here):
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest <args> -q -m "not integration"`.
  `skills-ref` is `F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/skills-ref.exe`.
- Every commit ends with the trailer `Co-authored-by: 🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>` (blank line before it; never add twice).
- Sibling skills (edcg, edcph) behaviour unchanged; the only shared edits are the identical `assets/generated-readme.md` template and its tests.

## Review Focus

1. Live `EDCoPilot.SpeechExtensions.Custom.txt` contains edcg (`System-Colonization`), edcph (`NPC-Phrases`) blocks, header comments and user-defined tokens — events push must preserve every line outside owned-tag blocks (test in Task 7).
2. CRLF/LF dominance and no-BOM preservation on events family write and live surgical rewrite (Tasks 6, 7).
3. Missing SpeechExtensions master file — validation must not crash and token/voice findings degrade to warnings with one `master_missing` warning (Tasks 4, 5, 8).
4. Existing live block for an owned tag without this skill's attribution — push refuses before any write/backup/commit (Task 7).
5. Attribution pair round-trip when the model id contains `#` or the pair is malformed — `events content` returns the right provenance or `null`, never crashes (Tasks 4, 6).

---

### Task 1: Rename skill identity to `edcopilot-space-station-chatter` and bump version

**Files:**
- Rename: `skills/edcopilot-space-chatter/` → `skills/edcopilot-space-station-chatter/`
- Modify: `skills/edcopilot-space-station-chatter/SKILL.md` (frontmatter `name`, `metadata.version`), `scripts/edcsc/__init__.py`, `scripts/edcsc/common/config.py` (`SKILL_NAME`)
- Modify: `tests/test_space_chatter/conftest.py`, `tests/test_space_chatter/test_assets.py`, `tests/test_space_chatter/test_references.py`, `tests/test_space_chatter/test_skill_md.py`, `tests/test_space_chatter/test_cli_basic.py`, `tests/test_assets/test_generated_readme.py`, `.github/workflows/ci.yml`, `README.md`

**Interfaces:**
- Consumes: nothing (no behaviour change).
- Produces: folder `skills/edcopilot-space-station-chatter`; `edcsc.__version__ == "2.0.0"`; `config.SKILL_NAME == "edcopilot-space-station-chatter"`; all `EDCSC_*` env vars, CLI commands and content paths unchanged.

- [ ] **Step 1: Rename the folder with git**

```powershell
git mv skills/edcopilot-space-chatter skills/edcopilot-space-station-chatter
```

- [ ] **Step 2: Update identity strings**

- `skills/edcopilot-space-station-chatter/SKILL.md`: `name: edcopilot-space-station-chatter`; `metadata.version: "2.0.0"`.
- `scripts/edcsc/__init__.py`: `__version__ = "2.0.0"`.
- `scripts/edcsc/common/config.py`: `SKILL_NAME = "edcopilot-space-station-chatter"`.

- [ ] **Step 3: Update every old-folder path reference**

Replace `edcopilot-space-chatter` folder paths with `edcopilot-space-station-chatter` in:
- `tests/test_space_chatter/conftest.py` (`SKILL_SCRIPTS`), `test_assets.py`, `test_references.py`, `test_skill_md.py` (`SKILL_DIR`), `test_skill_md.py::test_name_matches_the_skill_folder` expected name.
- `tests/test_space_chatter/test_cli_basic.py`: version assertions `"1.0.0"` → `"2.0.0"`.
- `tests/test_space_chatter/test_skill_md.py::test_metadata_carries_the_release_version`: expected `"2.0.0"`.
- `tests/test_assets/test_generated_readme.py`: `EDCSC_SCRIPTS` path (and its three asset-path lists).
- `.github/workflows/ci.yml`: both `edcsc.py` smoke-check paths.
- `README.md`: heading `### edcopilot-space-chatter`, the two prose mentions and the structure-tree comment line (keep the existing "Third skill folder" comment).
Leave the rules/manifest filenames `edcopilot-space-chatter.rules.json` and `edcopilot-space-chatter.manifest.json` unchanged (existing content paths stay byte-compatible).

- [ ] **Step 4: Run the targeted suite**

Run: `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest tests/test_space_chatter tests/test_assets tests/test_skill -q -m "not integration"`
Expected: all pass (no failures; same count as before).

- [ ] **Step 5: Commit**

```powershell
git add -A
git commit -m "refactor: rename space-chatter skill to edcopilot-space-station-chatter"
```
(with the trailer from Global Constraints)

---

### Task 2: Events paths and events rules model

**Files:**
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/common/config.py`
- Create: `skills/edcopilot-space-station-chatter/scripts/edcsc/state/events_rules.py`
- Create: `skills/edcopilot-space-station-chatter/scripts/edcsc/state/events_tags.py` (the 34-tag registry data, defined in Task 4's data block below — create it here so later tasks can import `OWNED_TAGS` in order)
- Test: `tests/test_space_chatter/test_events_config.py`, `tests/test_space_chatter/test_events_rules.py`

**Interfaces:**
- Consumes: existing `config.content_root(env)`, `config.custom_files_dir(env)`, `config.edcopilot_root(env)`, `config.save_rules` patterns.
- Produces: `eventstags` — `OWNED_TAGS: tuple[str, ...]`, `EVENT_SHAPES: dict[str, str]`, `WIKI_EVENT_TOKENS`, `WIKI_EVENT_VOICES`, `SNAPSHOT_TOKENS`, `SNAPSHOT_VOICES`, `WIKI_GLOBAL_TOKENS: frozenset[str]`, `KNOWN_FILTERS: frozenset[str]`, `FORCE_TANNOY_TAGS: tuple[str, ...]`, `PROBABILITY_TAG = "StationChatterMisc"` (module `edcsc.state.events_tags`; the exact data is in Task 4's data block — copy it into this file, Task 4 re-exports it); plus:
  - `config.EVENTS_CONTEXT_DIR_FRAGMENT = "context/station-events"`, `config.EVENTS_DESTINATION_DIR_NAME = "EdCoPilot.SpeechExtensions.Custom"`, `config.EVENTS_FAMILY_FILE_NAME = "Station-Events.txt"`, `config.EVENTS_RULES_FILE_NAME = "edcopilot-space-station-chatter.events.rules.json"`, `config.SPEECH_EXTENSIONS_LIVE_FILE_NAME = "EDCoPilot.SpeechExtensions.Custom.txt"`, `config.SPEECH_EXTENSIONS_MASTER_FILE_NAME = "EDCoPilot.SpeechExtensions.txt"`.
  - `config.events_dir(env) -> Path`; `config.events_rules_file_path(env) -> Path`; `config.events_family_file_path(env) -> Path`; `config.speech_extensions_custom_file_path(env) -> Path`; `config.speech_extensions_master_file_path(env) -> Path`.
  - In `edcsc.state.events_rules`: `EVENTS_SCHEMA_KEYS`, `EVENTS_TARGET_OVERRIDE_KEYS = ("pattern", "count")`, `EVENTS_THEME_KEYS = ("name", "description", "lore")`, `EVENTS_LIST_KEYS = ("tone", "banned_words", "lore_sources")`, `EVENTS_SCALAR_KEYS = ("replace_shipped", "target_total", "canon_as_reality", "language")`; `EventsRulesError(Exception)`; dataclasses `EventsTheme(name, description, lore)`, `TargetOverride(pattern, count)`, `EventsRules(replace_shipped=False, target_total=None, target_overrides=[], themes=[], tone=[], banned_words=[], lore_sources=[], canon_as_reality=True, language="English")`; `default_events_rules() -> EventsRules`; `load_events_rules(path: Path) -> EventsRules`; `save_events_rules(path: Path, rules: EventsRules) -> None`; `format_events_rules_json(rules: EventsRules) -> str`; `effective_target(rules: EventsRules, tag: str) -> int | None`; `matched_override(rules: EventsRules, tag: str) -> str | None`; `resolve_events_targets(rules: EventsRules, tags: Sequence[str]) -> tuple[dict[str, int], list[tuple[str, str]]]`; `events_rules_problems(rules: EventsRules, tags: Sequence[str] = ()) -> list[tuple[str, str]]`.

- [ ] **Step 1: Write the failing tests**

`tests/test_space_chatter/test_events_config.py`:
- `test_events_rules_file_path_is_under_context_station_events` — with `EDCSC_CONTENT_ROOT=tmp`, path is `<tmp>/context/station-events/edcopilot-space-station-chatter.events.rules.json`.
- `test_events_family_file_path_uses_speech_extensions_destination` — `<tmp>/generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`.
- `test_speech_extensions_custom_file_path_under_user_custom_files` — with `EDCSC_EDCOPILOT_ROOT=<root>`, `<root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt`.
- `test_speech_extensions_master_file_path_under_working` — `<root>/working/EDCoPilot.SpeechExtensions.txt`.
- `test_existing_space_chatter_paths_are_unchanged` — `rules_file_path`, `manifest_file_path`, `family_file_path`, `custom_file_path`, `master_file_path` still resolve to the 1.0.0 paths.

`tests/test_space_chatter/test_events_rules.py` (use `clean_env` fixture style from `conftest.py`):
- `test_missing_file_loads_defaults` — all defaults from the spec (`replace_shipped False`, `target_total None`, empty lists, `canon_as_reality True`, `language "English"`).
- `test_save_writes_schema_key_order_lf_no_bom` — `json.loads` preserves `list(data) == list(EVENTS_SCHEMA_KEYS)`; bytes contain no BOM and no `\r`; `events_themes` entries key order `name, description, lore`; overrides key order `pattern, count`.
- `test_load_rejects_corrupt_json_and_bad_types` — invalid JSON raises `EventsRulesError`; `replace_shipped: "yes"`, `target_total: -1`, `target_total: "8"`, override `pattern: ""`, override `count: -1`, theme missing description, duplicate theme names (case-insensitive), non-bool `canon_as_reality`, blank `language` each raise `EventsRulesError`.
- `test_unknown_keys_load_and_drop_on_save` — a file with `"legacy_key": 1` loads and saving omits it.
- `test_effective_target_precedence_and_glob` — rules `target_total 5`, overrides `[{"pattern": "SocialSpace*", "count": 12}, {"pattern": "socialspacechatterads", "count": 99}]` → `effective_target("SocialSpaceChatterAds") == 12` (first match, case-insensitive `fnmatchcase`), `effective_target("StationChatterMisc") == 5`, `matched_override("SocialSpaceChatterAds") == "SocialSpace*"`, `matched_override("StationChatterMisc") is None`.
- `test_resolve_events_targets_reports_unresolved_tags` — `target_total None` with no overrides and `tags=("A","B")` → problems pair naming each tag; with override for both → no problems; a count of 0 resolves to 0.
- `test_events_rules_problems_checks_theme_rules` — empty theme name, duplicate theme name, non-string lore flagged; valid guidance themes pass.

- [ ] **Step 2: Run tests to verify they fail**

Run: `... -m pytest tests/test_space_chatter/test_events_config.py tests/test_space_chatter/test_events_rules.py -q`
Expected: FAIL (`ImportError` / `AttributeError`).

- [ ] **Step 3: Implement config helpers, `events_tags.py` and `events_rules.py`**

- In `config.py`, add the constants and five resolvers next to the existing space-chatter ones; keep existing resolvers untouched. Paths use `content_root(env) / EVENTS_CONTEXT_DIR_FRAGMENT`, `content_root(env) / GENERATED_DIR_NAME / EVENTS_DESTINATION_DIR_NAME / EVENTS_FAMILY_FILE_NAME`, `custom_files_dir(env) / SPEECH_EXTENSIONS_LIVE_FILE_NAME`, `edcopilot_root(env) / "working" / SPEECH_EXTENSIONS_MASTER_FILE_NAME`.
- Create `events_tags.py` with the exact registry literals from Task 4's data block.
- In `events_rules.py`, follow `state/rules.py` conventions (atomic `mkstemp` + `os.replace`, UTF-8 no BOM, LF, `indent=2`, `ensure_ascii=False`, schema key order; unknown keys tolerated on load and dropped on save; `EventsRulesError` messages name the file and the bad key). `effective_target` uses `fnmatch.fnmatchcase(tag.lower(), pattern.lower())`; first matching override wins; `target_total` when none matches; `None` when neither. `events_rules_problems(rules, tags=())` returns `(error, fix)` pairs for invalid values and, when `tags` is given, for each tag whose `effective_target` is `None` (`"no effective target for <tag>"` / `"set target_total or add a target override matching <tag>"`). `resolve_events_targets(rules, tags)` returns `(targets, problems)` with the resolved dict for tags that resolved and the problems list (intrinsic problems plus unresolved tags).

- [ ] **Step 4: Run tests to verify they pass**

Run: `... -m pytest tests/test_space_chatter/test_events_config.py tests/test_space_chatter/test_events_rules.py -q`
Expected: PASS.

- [ ] **Step 5: Commit** `feat: add station-events config paths and rules model`

---

### Task 3: Events rules CLI (`edcsc.py events rules …`)

**Files:**
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/cli.py`
- Test: `tests/test_space_chatter/test_events_rules_cli.py`

**Interfaces:**
- Consumes: Task 2's `events_rules` module, `config` paths, and `OWNED_TAGS` from `edcsc.state.events_tags`; existing `_diagnose`, `_parse_bool`, `_parse_int`, `_read_payload` patterns.
- Produces: subparser group `events` with nested `rules` subcommands (`show`, `set`, `list-set`, `target-add`, `target-remove`, `targets`, `theme-add`, `theme-edit`, `theme-remove`); `_events` dispatcher returning `edcsc events: a subcommand is required (...)` to stderr and exit 2 when `events` has no subcommand; `events rules` with no subcommand returns usage error exit 2 like `_rules`.

Pinned behaviour (tests assert exactly):
- `events rules show` prints defaults (schema order, indent 2) when the file is missing; corrupt rules file → `edcsc: <error>` on stderr, exit 1.
- `events rules set replace_shipped true|false` / `canon_as_reality` / `language`: sets and saves; prints `edcsc: <key> = <json value>`; bad bool/int is usage error (2); blank language is refusal (1).
- `events rules set target_total <n>`: integer ≥ 0 (negative → refusal 1; non-integer → usage 2); prints `edcsc: target_total = <n>`.
- `events rules set <any other key>` is usage error (2) naming the allowed keys.
- `events rules list-set tone|banned_words|lore_sources [items…]`: replaces list; no items clears; blank item refusal (1); unknown key usage (2); prints `edcsc: <key> = <json list>`.
- `events rules target-add <pattern> <count>`: appends override; blank pattern refusal (1); non-integer count usage (2); negative count refusal (1); prints `edcsc: target override: <pattern> = <count>`.
- `events rules target-remove <pattern>`: removes exact pattern (first match); unknown pattern refusal (1); prints `edcsc: removed target override: <pattern>`.
- `events rules target-add/remove` save to the events rules path.
- `events rules targets`: prints one line per owned tag in canonical order `edcsc: <tag>: <target> (<override: <pattern>|default>)`; if `events_rules_problems(rules, OWNED_TAGS)` or unresolved tags exist, prints `error:`/`fix:` pairs and exits 1; ends with `edcsc: <N> tag(s), <M> phrase(s)` (N = tags with target > 0, M = sum).
- `events rules theme-add <name> --description <text> [--lore <text>]`: duplicate name (case-insensitive) refusal (1); blank name/description refusal (1); prints `edcsc: added theme: <name>`.
- `events rules theme-edit <name> [--description <text>] [--lore <text>]`: no options → usage (2); unknown name refusal (1); prints `edcsc: updated theme: <name>`.
- `events rules theme-remove <name>`: unknown refusal (1); prints `edcsc: removed theme: <name>`.

- [ ] **Step 1: Write the failing tests** — one test per bullet above in `test_events_rules_cli.py`, calling `cli.main([...])` with `monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))` and `capsys`.

- [ ] **Step 2: Run tests to verify they fail** — parser rejects `events` (`SystemExit`/exit 2) → FAIL.

- [ ] **Step 3: Implement the `events rules` parser and handlers in `cli.py`**

Add `events` subparser (dest `events_command`) and nested `rules` subparser (dest `events_rules_command` plus its own subparsers). Implement handler functions `_events`, `_events_rules`, `_events_show`, `_events_set_scalar`, `_events_list_set`, `_events_target_add`, `_events_target_remove`, `_events_targets`, `_events_theme_add`, `_events_theme_edit`, `_events_theme_remove` using `config.events_rules_file_path(os.environ)` and the Task 2 module. Reuse `_parse_bool`, `_parse_int`, `_diagnose`; do not change any existing Space Chatter command's output.

- [ ] **Step 4: Run tests to verify they pass** — PASS; also run the existing `tests/test_space_chatter/test_cli_basic.py tests/test_space_chatter/test_rules.py` to confirm no regression.

- [ ] **Step 5: Commit** `feat: add edcsc events rules commands`

---

### Task 4: Events registry, attribution helpers, master observation and parser

**Files:**
- Create: `skills/edcopilot-space-station-chatter/scripts/edcsc/common/attribution.py`
- Create: `skills/edcopilot-space-station-chatter/scripts/edcsc/validate/events_checks.py`
- Test: `tests/test_space_chatter/test_events_attribution.py`, `tests/test_space_chatter/test_events_parser.py`

**Interfaces:**
- Consumes: `edcsc.validate.checks.Finding` (reuse: `Finding(level, code, message)`); the registry constants from `edcsc.state.events_tags` (created in Task 2).
- Produces (in `events_checks.py`, re-exporting the `events_tags` names so tests/CLI import them from `edcsc.validate.events_checks`):
  - `OWNED_TAGS: tuple[str, ...]`, `EVENT_SHAPES: dict[str, str]`, `WIKI_EVENT_TOKENS: dict[str, tuple[str, ...]]`, `WIKI_EVENT_VOICES: dict[str, tuple[str, ...]]`, `SNAPSHOT_TOKENS: dict[str, tuple[str, ...]]`, `SNAPSHOT_VOICES: dict[str, tuple[str, ...]]`, `WIKI_GLOBAL_TOKENS: frozenset[str]`, `KNOWN_FILTERS: frozenset[str]`, `FORCE_TANNOY_TAGS: tuple[str, ...]`, `PROBABILITY_TAG = "StationChatterMisc"` (all imported from `edcsc.state.events_tags`).
  - `master_event_observations(master_path: Path) -> tuple[dict[str, set[str]], dict[str, set[str]], bool]` — `(tokens_by_tag, voices_by_tag, present)`; missing/unreadable master returns `({}, {}, False)`; reads `utf-8-sig`, normalises `\r\n`; per `@<name>` line sets current block when `<name>` in `OWNED_TAGS`; blank line closes the block; skips comment (`<!--`), `UPDATEDB`, `REPLACE`, `img_url=` lines; voices from `\[<([^>]+)>\]` lowercased; tokens from `<([A-Za-z][A-Za-z0-9_]*)>` on the line with voice tags stripped; unions every block for a tag (the master repeats tags).
  - `allowed_event_tokens(tag: str, master_tokens: Mapping[str, set[str]] | None = None) -> set[str]` — lowercased union of `WIKI_EVENT_TOKENS[tag]`, `SNAPSHOT_TOKENS[tag]`, `WIKI_GLOBAL_TOKENS`, `master_tokens.get(tag, set())`.
  - `allowed_event_voices(tag: str, master_voices: Mapping[str, set[str]] | None = None) -> set[str]` — lowercased union of `WIKI_EVENT_VOICES[tag]`, `SNAPSHOT_VOICES[tag]`, `master_voices.get(tag, set())`.
  - Parser: dataclasses `EventsBlock(tag, tag_line, known, attribution_state, attribution, content_lines)` and `EventsParseResult(blocks, findings)`; `parse_events_file(text: str, *, live: bool = False) -> EventsParseResult`.
  - In `attribution.py`: `ATTRIBUTION_SKILL = "edcopilot-space-station-chatter"`, `PROMPTED_BY_PREFIX = "<!-- Prompted-By:"`, `AUTHORED_BY_PREFIX = "<!-- Authored-By:"`, dataclass `Attribution(prompted_by, model, thinking_level, skill, version)`, `render_attribution(prompted_by: str, model: str, thinking_level: str, version: str) -> tuple[str, str]`, `parse_attribution(comment_run: Sequence[str]) -> tuple[str, Attribution | None]` (state `"none" | "invalid" | "valid"`).

Pin the registry tables exactly as below (copy verbatim into `edcsc/state/events_tags.py` in Task 2; Task 4 imports them):

```python
OWNED_TAGS = (
    'StationChatterDockingRequest', 'StationChatterDockingStandby',
    'StationChatterDockingAccepted', 'StationChatterDockingReminder',
    'StationChatterClearThePad', 'StationChatterDockingShipConfirm',
    'StationChatterReminderResponseHold', 'StationChatterReminderResponseGranted',
    'StationChatterPadExcuse', 'StationChatterDockingRejectFCLockdown',
    'StationChatterMissedTheFCJump', 'StationChatterGoingBountyHunting',
    'StationChatterGoingBountyHuntingResponse', 'StationChatterShipDeparting',
    'StationChatterShipDeparturePostComment', 'StationChatterControlConfirmDeparture',
    'StationChatterMisc', 'StationDockedRepIsAllied', 'StationDockedRepIsFriendly',
    'StationDockedRepIsNeutral', 'StationDockedRepIsUnfriendly',
    'StationDockedRepIsHostile', 'StationDocked_Thargoid_Probing',
    'StationDocked_UnderAttack', 'FullDockingSequenceDialogue',
    'SocialSpaceChatterAds', 'SocialSpaceTopicalAnnouncements',
    'SocialSpaceTopicalAnnouncementsPREVIOUS', 'SocialSpaceGalnetChatter',
    'SocialSpaceGalnetChatterPREV', 'SocialSpaceChatter', 'SocialSpaceChatterPARKED',
    'ConstructionSiteGreeting', 'ConstructionStationChatter',
)

EVENT_SHAPES = {
    'StationChatterDockingRequest': 'plain', 'StationChatterDockingStandby': 'plain',
    'StationChatterDockingAccepted': 'plain', 'StationChatterDockingReminder': 'plain',
    'StationChatterClearThePad': 'plain', 'StationChatterDockingShipConfirm': 'mixed',
    'StationChatterReminderResponseHold': 'plain', 'StationChatterReminderResponseGranted': 'plain',
    'StationChatterPadExcuse': 'plain', 'StationChatterDockingRejectFCLockdown': 'plain',
    'StationChatterMissedTheFCJump': 'plain', 'StationChatterGoingBountyHunting': 'plain',
    'StationChatterGoingBountyHuntingResponse': 'plain', 'StationChatterShipDeparting': 'plain',
    'StationChatterShipDeparturePostComment': 'mixed', 'StationChatterControlConfirmDeparture': 'plain',
    'StationChatterMisc': 'mixed', 'StationDockedRepIsAllied': 'voice-led',
    'StationDockedRepIsFriendly': 'voice-led', 'StationDockedRepIsNeutral': 'voice-led',
    'StationDockedRepIsUnfriendly': 'voice-led', 'StationDockedRepIsHostile': 'voice-led',
    'StationDocked_Thargoid_Probing': 'voice-led', 'StationDocked_UnderAttack': 'voice-led',
    'FullDockingSequenceDialogue': 'voice-led', 'SocialSpaceChatterAds': 'voice-led',
    'SocialSpaceTopicalAnnouncements': 'voice-led', 'SocialSpaceTopicalAnnouncementsPREVIOUS': 'voice-led',
    'SocialSpaceGalnetChatter': 'voice-led', 'SocialSpaceGalnetChatterPREV': 'voice-led',
    'SocialSpaceChatter': 'voice-led', 'SocialSpaceChatterPARKED': 'voice-led',
    'ConstructionSiteGreeting': 'plain', 'ConstructionStationChatter': 'voice-led',
}

WIKI_GLOBAL_TOKENS = frozenset({
    'Commander', 'Nice', 'cmdrname', 'cmdraddress', 'myshipname', 'fuellevels',
    'starsystem', 'randomstarsystem', 'stationname', 'fcCaptain', 'shipAIName',
    'mycallsign', 'callsign', 'othercallsign', 'flightnum', 'shipCorporation',
    'shipCorpShipType', 'localdestination',
})

KNOWN_FILTERS = frozenset({
    'allbusiness', 'profanity', 'dislikesmining', 'enjoysmining', 'flirt',
    'innuendo', 'alcohol', 'vegan', 'notranslate', 'crime_neutral',
    'crime_dislike', 'crime_like', 'toughlove', 'CMDRisMale', 'CMDRisFemale',
    'AIisMale', 'AIisFemale', 'XenoStance_Anti', 'XenoStance_Peace',
    'XenoStance_Pro', 'homesystem', 'nothomesystem', 'forcetannoy',
    'forceradio', 'ignore_if_economy',
})

FORCE_TANNOY_TAGS = (
    'SocialSpaceChatterAds', 'SocialSpaceTopicalAnnouncements',
    'SocialSpaceTopicalAnnouncementsPREVIOUS',
)
PROBABILITY_TAG = 'StationChatterMisc'
```

`WIKI_EVENT_TOKENS`, `WIKI_EVENT_VOICES`, `SNAPSHOT_TOKENS` and `SNAPSHOT_VOICES` complete the registry (voids omitted; snapshot maps are the 2026-12 master observations, tokens with voice tags stripped and voices lowercased):

```python
WIKI_EVENT_TOKENS = {
    'StationChatterDockingRequest': ('callsign', 'localdestination',),
    'StationChatterDockingStandby': ('callsign',),
    'StationChatterDockingAccepted': ('callsign',),
    'StationChatterDockingReminder': ('callsign',),
    'StationChatterClearThePad': ('callsign',),
    'StationChatterDockingShipConfirm': (),
    'StationChatterReminderResponseHold': (),
    'StationChatterReminderResponseGranted': (),
    'StationChatterPadExcuse': (),
    'StationChatterDockingRejectFCLockdown': ('callsign',),
    'StationChatterMissedTheFCJump': (),
    'StationChatterGoingBountyHunting': (),
    'StationChatterGoingBountyHuntingResponse': (),
    'StationChatterShipDeparting': ('post',),
    'StationChatterShipDeparturePostComment': (),
    'StationChatterControlConfirmDeparture': ('callsign',),
    'StationChatterMisc': ('post',),
    'StationDockedRepIsAllied': ('cmdrname',),
    'StationDockedRepIsFriendly': ('cmdrname', 'stationFaction',),
    'StationDockedRepIsNeutral': ('stationFaction',),
    'StationDockedRepIsUnfriendly': ('cmdrname',),
    'StationDockedRepIsHostile': ('cmdrname',),
    'StationDocked_Thargoid_Probing': ('cmdrname',),
    'StationDocked_UnderAttack': ('cmdrname',),
    'FullDockingSequenceDialogue': (),
    'SocialSpaceChatterAds': (),
    'SocialSpaceTopicalAnnouncements': (),
    'SocialSpaceTopicalAnnouncementsPREVIOUS': (),
    'SocialSpaceGalnetChatter': (),
    'SocialSpaceGalnetChatterPREV': (),
    'SocialSpaceChatter': (),
    'SocialSpaceChatterPARKED': (),
    'ConstructionSiteGreeting': (),
    'ConstructionStationChatter': (),
}

WIKI_EVENT_VOICES = {
    'StationChatterDockingRequest': (),
    'StationChatterDockingStandby': (),
    'StationChatterDockingAccepted': (),
    'StationChatterDockingReminder': (),
    'StationChatterClearThePad': (),
    'StationChatterDockingShipConfirm': (),
    'StationChatterReminderResponseHold': (),
    'StationChatterReminderResponseGranted': (),
    'StationChatterPadExcuse': (),
    'StationChatterDockingRejectFCLockdown': (),
    'StationChatterMissedTheFCJump': (),
    'StationChatterGoingBountyHunting': (),
    'StationChatterGoingBountyHuntingResponse': (),
    'StationChatterShipDeparting': (),
    'StationChatterShipDeparturePostComment': (),
    'StationChatterControlConfirmDeparture': (),
    'StationChatterMisc': (),
    'StationDockedRepIsAllied': (),
    'StationDockedRepIsFriendly': (),
    'StationDockedRepIsNeutral': (),
    'StationDockedRepIsUnfriendly': (),
    'StationDockedRepIsHostile': (),
    'StationDocked_Thargoid_Probing': (),
    'StationDocked_UnderAttack': (),
    'FullDockingSequenceDialogue': (),
    'SocialSpaceChatterAds': ('AdVoice1', 'AdVoice2', 'AdVoice3', 'AdVoice4', 'AdVoice5', 'AdVoice6',),
    'SocialSpaceTopicalAnnouncements': ('AdVoice1', 'AdVoice2', 'AdVoice3', 'AdVoice4', 'AdVoice5', 'AdVoice6', 'AdVoice7',),
    'SocialSpaceTopicalAnnouncementsPREVIOUS': ('AdVoice1', 'AdVoice2', 'AdVoice3', 'AdVoice4', 'AdVoice5', 'AdVoice6', 'AdVoice7', 'AdVoice8', 'AdVoice9',),
    'SocialSpaceGalnetChatter': ('ship1', 'ship2', 'ship3',),
    'SocialSpaceGalnetChatterPREV': ('ship1', 'ship2',),
    'SocialSpaceChatter': ('ship1', 'ship2', 'ship3',),
    'SocialSpaceChatterPARKED': ('ship1', 'ship2', 'ship3',),
    'ConstructionSiteGreeting': (),
    'ConstructionStationChatter': ('ship1',),
}

SNAPSHOT_TOKENS = {
    'StationChatterDockingRequest': ('Inbound', 'anyship', 'callsign', 'dockreq', 'greeting', 'localdestination', 'stationname',),
    'StationChatterDockingStandby': ('Acknowledged', 'NatoPA', 'Negative', 'anyship', 'callsign', 'dockfull', 'proceedto', 'standbyholdwait', 'stationname', 'waittime',),
    'StationChatterDockingAccepted': ('Acknowledged', 'anyship', 'callsign', 'docksent', 'stationFaction', 'stationname', 'welcome',),
    'StationChatterDockingReminder': ('anyship', 'callsign',),
    'StationChatterClearThePad': ('anyship', 'callsign', 'clearpad',),
    'StationChatterDockingShipConfirm': ('Goodtobehere', 'PPP', 'Pilotkeento', 'Thanks', 'anyship', 'break', 'leaveship', 'simpledrink', 'snack', 'tmi', 'youhavefun',),
    'StationChatterReminderResponseHold': ('controlpadeexcuse', 'controlsorry', 'standbyholdwait',),
    'StationChatterReminderResponseGranted': ('docksent',),
    'StationChatterPadExcuse': ('Acknowledged', 'Apologies', 'padexcuse',),
    'StationChatterDockingRejectFCLockdown': ('callSign',),
    'StationChatterMissedTheFCJump': (),
    'StationChatterGoingBountyHunting': (),
    'StationChatterGoingBountyHuntingResponse': (),
    'StationChatterShipDeparting': ('post',),
    'StationChatterShipDeparturePostComment': ('IllCULater', 'Soon', 'anyship', 'curse', 'friend',),
    'StationChatterControlConfirmDeparture': ('Acknowledged', 'anyship', 'callsign', 'cmdrorno', 'godspeed',),
    'StationChatterMisc': ('Apologies', 'Famousstarsystem', 'Iwantto', 'Playercmdrorno', 'Soon', 'StationAnnouncements', 'anyship', 'callsign', 'cmdrname', 'incident', 'mindhowyougo', 'myshipname', 'othercallsign', 'post', 'scanreaction', 'scanresponse', 'shipvessel', 'shipwerelookingfor', 'stationevent', 'stationname', 'stationpart', 'surpriseexpletive', 'welcome',),
    'StationDockedRepIsAllied': ('cmdrname', 'stationname',),
    'StationDockedRepIsFriendly': ('cmdrname', 'stationFaction', 'stationname',),
    'StationDockedRepIsNeutral': ('stationFaction', 'stationname',),
    'StationDockedRepIsUnfriendly': ('cmdrname',),
    'StationDockedRepIsHostile': ('cmdrname',),
    'StationDocked_Thargoid_Probing': ('cmdrname', 'stationname',),
    'StationDocked_UnderAttack': ('cmdrname', 'stationname',),
    'FullDockingSequenceDialogue': ('randomstarsystem', 'starsystem', 'stationname',),
    'SocialSpaceChatterAds': ('Famousstarsystem', 'RandNum1', 'RandPassenger', 'RandShipName1', 'Soon', 'anyship', 'assaulted', 'authority', 'bin', 'fancycoffee', 'flightnum', 'goodnicegreat', 'incident', 'localdestination', 'shipvessel', 'simplemeal', 'stationevent', 'stationfoodoptions', 'stationname', 'surpriseexpletive', 'systemname', 'waste',),
    'SocialSpaceTopicalAnnouncements': (),
    'SocialSpaceTopicalAnnouncementsPREVIOUS': (),
    'SocialSpaceGalnetChatter': (),
    'SocialSpaceGalnetChatterPREV': (),
    'SocialSpaceChatter': ('empathise',),
    'SocialSpaceChatterPARKED': (),
    'ConstructionSiteGreeting': ('cmdrname', 'stationname',),
    'ConstructionStationChatter': ('Affirmative', 'Constructionpilotchatter', 'Constructionpilotunloadcomment', 'Constructionsitedocking', 'Constructionsitedocking2', 'Constructionsitegoodbye', 'Constructionsitethanks', 'Constructionsitethanks2part', 'Nextstep', 'Pilotstationprogresscomment', 'Pilotstationprogresscomment2part', 'Pirateevasionfail', 'Pirateevasionfailcomment', 'Pirateevasionfailresponse', 'Pirateevasionmethod', 'Pirateevasionsuccess', 'Pirateevasionsuccesscomment', 'Stationcanfix', 'Stationcommentpirateevasionfail', 'Whatsnext', 'cargounloaded', 'curse', 'dead', 'empathise', 'friend', 'godspeed', 'gomad', 'idk', 'intensifier', 'maybe', 'shipvessel', 'stationname', 'stupid', 'surpriseexpletive',),
}

SNAPSHOT_VOICES = {
    'StationChatterDockingRequest': (),
    'StationChatterDockingStandby': (),
    'StationChatterDockingAccepted': (),
    'StationChatterDockingReminder': (),
    'StationChatterClearThePad': (),
    'StationChatterDockingShipConfirm': ('stationname',),
    'StationChatterReminderResponseHold': (),
    'StationChatterReminderResponseGranted': (),
    'StationChatterPadExcuse': (),
    'StationChatterDockingRejectFCLockdown': (),
    'StationChatterMissedTheFCJump': (),
    'StationChatterGoingBountyHunting': (),
    'StationChatterGoingBountyHuntingResponse': (),
    'StationChatterShipDeparting': (),
    'StationChatterShipDeparturePostComment': ('stationname',),
    'StationChatterControlConfirmDeparture': (),
    'StationChatterMisc': ('ship1', 'ship2', 'stationname',),
    'StationDockedRepIsAllied': ('stationname',),
    'StationDockedRepIsFriendly': ('stationname',),
    'StationDockedRepIsNeutral': ('stationname',),
    'StationDockedRepIsUnfriendly': ('stationname',),
    'StationDockedRepIsHostile': ('stationname',),
    'StationDocked_Thargoid_Probing': ('stationname',),
    'StationDocked_UnderAttack': ('stationname',),
    'FullDockingSequenceDialogue': ('ship1', 'stationname',),
    'SocialSpaceChatterAds': ('advoice1', 'advoice2', 'advoice3', 'advoice4', 'advoice5', 'advoice6',),
    'SocialSpaceTopicalAnnouncements': ('advoice1', 'advoice2', 'advoice3', 'advoice4', 'advoice5', 'advoice6', 'advoice7',),
    'SocialSpaceTopicalAnnouncementsPREVIOUS': (),
    'SocialSpaceGalnetChatter': ('ship1', 'ship2', 'ship3',),
    'SocialSpaceGalnetChatterPREV': (),
    'SocialSpaceChatter': ('ship1', 'ship2', 'ship3',),
    'SocialSpaceChatterPARKED': ('ship1', 'ship2',),
    'ConstructionSiteGreeting': (),
    'ConstructionStationChatter': ('ship1', 'ship2', 'stationname',),
}
```

- [ ] **Step 1: Write the failing tests**

`test_events_attribution.py`:
- `test_render_attribution_pair_exact` — `render_attribution("CMDR Example", "opencode/deepseek-v4.1-flash", "high", "2.0.0") == ("<!-- Prompted-By: CMDR Example", "<!-- Authored-By: 🤖 OpenCode (opencode/deepseek-v4.1-flash#high) using edcopilot-space-station-chatter@2.0.0")`.
- `test_parse_attribution_round_trip` — parse the above pair returns state `"valid"`, `prompted_by "CMDR Example"`, `model "opencode/deepseek-v4.1-flash"`, `thinking_level "high"`, `skill "edcopilot-space-station-chatter"`, `version "2.0.0"`.
- `test_parse_attribution_model_containing_hash` — model `"opencode/flash#high"`, thinking `"high"` → parses `model == "opencode/flash#high"`, `thinking_level == "high"`.
- `test_parse_attribution_rejects_malformed_pair` — only one line, wrong order, missing `using …@…` suffix, or a different skill → `"invalid"`; non-attribution comment → `"none"`.

`test_events_parser.py`:
- `test_registry_has_34_owned_tags_and_shapes` — `len(OWNED_TAGS) == 34`, every tag has an `EVENT_SHAPES` entry in `{"plain","voice-led","mixed"}`, shape counts: 16 plain, 3 mixed, 15 voice-led; `FORCE_TANNOY_TAGS`/`PROBABILITY_TAG` are owned tags.
- `test_parse_simple_family_block` — attribution pair + `@StationChatterDockingRequest` + 2 lines → one known block, `tag_line`, attribution state valid, `content_lines` with line numbers.
- `test_parse_splits_blocks_on_at_comment_and_blank` — two blocks separated by blank line parse as two; a comment line ends a block.
- `test_parse_family_findings` — `outside_block` for a content line before any tag; `tag_unknown` for `@Nope` and for `@StationChatter<~>Sys<~>Sta`; `tag_duplicate` for the same tag twice; `attribution_missing` for an owned block with no comments above; `attribution_invalid` for a malformed pair.
- `test_parse_live_mode_is_quiet_about_foreign_blocks` — a realistic live mix (`<!-- header`, `@RandomShipName`, edcg `@StationChatter<~>…`, edcph `@Associate:…` + `@Tag`, then our attributed events block) parses with `live=True` and no findings; known blocks include the events block.
- `test_attribution_must_be_directly_above_tag` — a blank line between the pair and the tag → attribution state `"none"` / `attribution_missing`.
- `test_master_event_observations_collects_tokens_and_voices` — tmp master with two blocks for one owned tag (one with `[<ship1>]` voice and `<callsign>`), another owned tag and an unowned tag → tokens/voices maps contain the owned tags only, present True; missing path → `({}, {}, False)`.
- `test_allowed_sets_union_wiki_snapshot_global_and_master` — for `StationChatterDockingRequest`: `callsign`, `localdestination`, `stationname` (global/snapshot), a master-only token; for `SocialSpaceChatterAds`: allowed voices include `advoice2`, not `ship1`; passing extra `master_voices` adds them.

- [ ] **Step 2: Run tests to verify they fail** — FAIL (`ImportError`).

- [ ] **Step 3: Implement `common/attribution.py` and `validate/events_checks.py` (observation, parser, re-exported registry)**

Import the registry names from `edcsc.state.events_tags` at the top of `events_checks.py`.

Parser algorithm: normalise `\r\n` → `\n`, split lines (1-based), drop a trailing empty element. Track `comment_run: list[str]` (consecutive `<!--` lines) reset by blank line or non-comment line. `@` line: `tag = s[1:].strip()`, `known = tag in OWNED_TAGS`, attribution state via `parse_attribution(comment_run)`, open block. Content line inside a block (known or not): append `(lineno, s)`. Content line outside a block: record for `outside_block` (family mode finding). A comment line closes the current block and starts a new comment run. In family mode emit `outside_block`, `tag_unknown` (unknown tag or tag containing `<~>`), `tag_duplicate` (duplicate owned tag), `attribution_missing` (owned block, state `"none"`), `attribution_invalid` (owned block, state `"invalid"`), all with line numbers in `message` (`"line <n>: ..."`); in live mode emit no parser findings. Expose `phrase_lines`/`replace_lines` properties on `EventsBlock` (content lines where stripped text is/is not exactly `REPLACE`).

- [ ] **Step 4: Run tests to verify they pass** — PASS.

- [ ] **Step 5: Commit** `feat: add station-events registry, attribution and parser`

---

### Task 5: Events validation checks (`validate_events_content`)

**Files:**
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/validate/events_checks.py`
- Test: `tests/test_space_chatter/test_events_validate.py`

**Interfaces:**
- Consumes: Task 4's registry/parser/attribution; `EventRules`; `Finding`; `CANON_META_TERMS` from `edcsc.validate.checks`.
- Produces: `validate_events_content(text: str, rules: EventsRules, *, master_tokens: Mapping[str, set[str]] | None = None, master_voices: Mapping[str, set[str]] | None = None, master_present: bool, live: bool = False) -> list[Finding]`.

Findings (level, code), exactly as the spec table; messages include the tag and line number where relevant. Order: `master_missing` warning (when `not master_present`), parser findings, `rules`, per-block findings, `count_tag`, `duplicate`, `banned_word`/`canon_meta`, `ascii` (encoder/decoder failures are CLI-level `encoding`, as in space chatter).

Rule details pinned by tests:
- `REPLACE`: exactly one `REPLACE` that is the first content line and `rules.replace_shipped` true → clean; `replace_shipped` false + any `REPLACE` → `replace_unexpected`; true + no `REPLACE` first → `replace_missing`; `REPLACE` not first or repeated → `replace_position`.
- Shape: `plain` block with any `[<voice>]` → `voice_shape`. `voice-led` line must start with `[<allowed voice>]` after an optional `{N}` prefix (leading filter markers stripped first so `(forcetannoy)[<AdVoice1>] x` yields `filter_position`, not `voice_shape`) → otherwise `voice_shape`. `mixed` tags accept plain lines and any inline `[<voice>]` chunks.
- Voices: names are checked case-insensitively against `allowed_event_voices`; whitespace in a voice name → `voice_name`; unknown → `voice_unknown` (error when `master_present`, warning when not).
- Tokens: scan `[<voice>]`-stripped, filter-chunk-stripped, `{N}`-stripped text; unknown against `allowed_event_tokens` → `token_unknown` (error/warning as above).
- Filters: names found by `(?:^|(?<=\]))\s*((?:\([A-Za-z_]+\))+)` and `\(([A-Za-z_]+)\)` (from edcg); unknown → `filter_unknown`; `allbusiness` → `filter_banned`; a filter chunk at the start of a line that also carries a voice tag → `filter_position`; each `FORCE_TANNOY_TAGS` line without `forcetannoy` → `filter_missing`.
- `{N}`: leading `{...}` in `@StationChatterMisc` must match `[1-9]\d*` else `probability_forbidden`; a leading `{...}` in any other tag → `probability_forbidden`.
- `[example]`/`[\example]` in a content line → `example_wrapper`; `UPDATEDB` line → `updatedb_forbidden`.
- Counts (family mode): per owned tag `count_tag` when a block is missing for target > 0, present for target 0, or its phrase count differs from the target. Live mode: check count only for present attributed blocks; missing blocks are not findings.
- `duplicate`: exact duplicate stripped phrase line within a tag.
- `banned_word`: configured words, whole-word case-insensitive, on text with tokens/voices/filter chunks/`{N}` removed. `canon_meta`: `CANON_META_TERMS` word-boundary case-insensitive when `rules.canon_as_reality`.
- `ascii`: any char outside 0x20–0x7E in a content line (not attribution comments).
- Live mode: blocks whose tag is owned but `attribution_state != "valid"` or `attribution.skill != ATTRIBUTION_SKILL` → `tag_conflict` (skip content checks for them); attributed owned blocks get full block checks; unowned blocks ignored; no `attribution_missing`/`attribution_invalid`/`outside_block`/`tag_unknown` in live mode; duplicate attributed blocks for one tag → `tag_conflict`.

- [ ] **Step 1: Write the failing tests** (`test_events_validate.py` — one test per code plus clean cases and live-mode cases):

```python
def base_rules(**overrides):
    from edcsc.state.events_rules import default_events_rules
    r = default_events_rules()
    r.target_total = 1  # one line per tag unless overridden
    for k, v in overrides.items():
        setattr(r, k, v)
    return r

def family_text(tag="StationChatterDockingRequest", lines=("Control, this is <callsign>.",), *, replace=False, attributed=True):
    # builds the attribution pair + @tag + optional REPLACE + lines
```
Tests: `test_clean_family_passes` (targets set per tag so counts match), `test_count_tag_missing_present_and_mismatch`, `test_replace_codes`, `test_plain_tag_with_voice_is_voice_shape`, `test_voice_led_requires_leading_allowed_voice`, `test_mixed_allows_plain_and_inline_voice`, `test_voice_name_with_whitespace`, `test_voice_unknown_error_and_warning_without_master`, `test_token_unknown_error_and_warning_without_master`, `test_master_missing_warning`, `test_filter_unknown_banned_position_missing`, `test_probability_prefix_only_in_misc`, `test_example_wrapper_and_updatedb_forbidden`, `test_duplicate_within_tag`, `test_banned_word_and_canon_meta`, `test_ascii_rejects_non_ascii_content_line`, `test_live_mode_reports_tag_conflict_for_foreign_owned_block`, `test_live_mode_validates_only_attributed_owned_blocks`, `test_live_mode_does_not_require_missing_tags`, `test_master_observations_extend_allowed_tokens_and_voices`.

- [ ] **Step 2: Run tests to verify they fail** — FAIL (`ImportError` / `AttributeError`).

- [ ] **Step 3: Implement `validate_events_content` and helpers in `events_checks.py`**

Follow the pinned details above; copy regex/pattern logic from `edcg/rules/validation.py` (`VOICE_RE`, `FILTER_CHUNK_RE`, `MARKER_RE`, `TOKEN_RE`) into this module (self-contained). Use `Finding(level, code, message)`; message format e.g. `"line 12: @StationChatterDockingRequest: ..."`.

- [ ] **Step 4: Run tests to verify they pass** — PASS.

- [ ] **Step 5: Commit** `feat: add station-events validation checks`

---

### Task 6: Events writer and content reader

**Files:**
- Create: `skills/edcopilot-space-station-chatter/scripts/edcsc/write/events_writer.py`
- Test: `tests/test_space_chatter/test_events_writer.py`, `tests/test_space_chatter/test_events_content.py`

**Interfaces:**
- Consumes: `events_rules`, `events_checks`, `attribution`, `edcsc.validate.checks.Finding`, and the existing `edcsc.write.writer` helpers `_normalize_provenance`, `_existing_family_text`, `_dominant_newline`, `_atomic_write_bytes`, `refresh_generated_readme`.
- Produces:
  - `EventsPayloadError(Exception)` with `.errors: list[tuple[str, str]]`; `EventsContentError(Exception)` with `.findings: list[Finding]`.
  - `EventsWriteResult(file_path: Path, blocks_written: int, tags: dict[str, int])`.
  - `ReadEventsBlock(tag: str, lines: list[str], provenance: dict | None)`; `EventsContentResult(present: bool, family_path: Path, blocks: list[ReadEventsBlock], tags: dict[str, int])`.
  - `validate_events_payload(payload) -> list[tuple[str, str]]`.
  - `render_events_family(blocks: list[dict], *, replace_shipped: bool, version: str, newline: str = "\n") -> str`.
  - `write_events_content(payload: dict, *, family_path: Path, rules: EventsRules, master_tokens: Mapping[str, set[str]], master_voices: Mapping[str, set[str]], master_present: bool, default_prompted_by: str | None, version: str) -> EventsWriteResult`.
  - `read_events_content(family_path: Path) -> EventsContentResult`.

Pinned behaviour:
- `validate_events_payload`: payload must be an object with a `blocks` list; each block an object with non-empty string `tag` in `OWNED_TAGS` (unknown → error naming the owned-tag rule), no duplicate tags, non-empty `lines` list of non-empty strings (blank rejected), optional `provenance` object (`model`, `thinking_level` non-empty strings; `prompted_by` optional string/null); top-level `provenance` fallback; every block needs effective provenance; unknown keys ignored; aggregated errors as `(error, fix)` pairs.
- `render_events_family`: per block `render_attribution(prompted_by, model, thinking_level, version)` lines, `@<tag>`, `REPLACE` when `replace_shipped`, then stripped lines; blocks separated by one blank line; one trailing newline; `""` for no blocks.
- `write_events_content`: payload validation errors → `EventsPayloadError`; `events_rules_problems(rules, tags=OWNED_TAGS)` → `EventsPayloadError`; resolve provenance (`own` else top-level; `_normalize_provenance(..., default_prompted_by)`); render with `newline="\n"`, validate via `validate_events_content(..., live=False)`; error findings → `EventsPayloadError([(f.message, "fix the station-events content or rules so this finding clears")])`; then render with the existing family file's dominant newline (`_dominant_newline(_existing_family_text(family_path))`), write atomically as UTF-8 no BOM; no manifest; return result.
- `read_events_content`: missing file → `present=False`, empty blocks/tags; decode with `utf-8-sig` via `_existing_family_text`; parse with `parse_events_file(text)`; any parser finding → raise `EventsContentError(findings)`; blocks = `ReadEventsBlock(tag, [line for _, line in block.phrase_lines], provenance_dict_or_None)` where provenance comes from a valid `Attribution` (`{"prompted_by","model","thinking_level"}`), else `None`; `tags` counts phrase lines per tag. REPLACE lines excluded from `lines`.

- [ ] **Step 1: Write the failing tests**

`test_events_writer.py`:
- `test_validate_events_payload_aggregates_errors` — not an object, missing blocks, non-list blocks, non-object block, empty tag, unknown tag, duplicate tag, empty lines, blank line, missing model/thinking_level, missing effective provenance each produce an `(error, fix)` pair; valid payload returns `[]`; unknown keys ignored.
- `test_render_events_family_supplement_and_replace` — exact string: attribution pair lines, `@StationChatterDockingRequest`, lines; blank line between blocks; trailing newline; `replace_shipped=True` inserts `REPLACE` after the tag line; `newline="\r\n"` joins with CRLF.
- `test_write_events_content_writes_family_and_validates` — tmp content root; valid payload (`target_total` set to one line per tag; provide blocks for every owned tag with target > 0 — build a helper that writes one valid line for every tag, e.g. `(ignore_if_economy)...` for plain, voice-led lines using the first allowed voice, ads with `(forcetannoy)`, Misc `{5}` line) → file exists, UTF-8 no BOM, attribution pair present, `tags` counts; no manifest file created.
- `test_write_events_content_preserves_dominant_newline_and_refuses_on_error` — existing CRLF family file stays CRLF; invalid content (count mismatch / unknown token with master present) raises `EventsPayloadError` and leaves the file unchanged.
- `test_write_events_content_provenance_fallbacks` — per-block provenance overrides top-level; `prompted_by` falls back to `default_prompted_by` then `unknown`; CR/LF in values become spaces.
- `test_write_events_content_rejects_invalid_rules` — `target_total None` (no overrides) → `EventsPayloadError` mentioning no effective target.

`test_events_content.py`:
- `test_read_missing_file_is_present_false`.
- `test_read_round_trip_returns_blocks_and_provenance` — write then read returns tag, lines, provenance (`prompted_by`, `model`, `thinking_level`) from the attribution pair; REPLACE not included in `lines`; tags counts.
- `test_read_unparseable_pair_provenance_none` — a block with `<!-- Authored-By: broken` → `provenance is None` (and read succeeds only if no parser findings: build pair whose Authored-By lacks `using …` → attribution_invalid finding → ContentError; use a block with no comments at all → attribution_missing → ContentError. For a successful read with `provenance None`, use a legacy? Not applicable — adjust: `read_events_content` raises `EventsContentError` for attribution_missing/invalid; therefore provenance is always a dict for family reads. Instead test that a *valid* pair from a different skill raises ContentError via attribution_invalid, and test provenance parse in `test_events_attribution`.) — keep tests consistent with the parser's family-mode findings: any missing/invalid attribution raises `EventsContentError`.
- `test_read_parse_error_raises_content_error` — unknown tag / outside block → `EventsContentError` with findings.

- [ ] **Step 2: Run tests to verify they fail** — FAIL.

- [ ] **Step 3: Implement `write/events_writer.py`** as pinned above.

- [ ] **Step 4: Run tests to verify they pass** — PASS; run `tests/test_space_chatter/test_writer.py tests/test_space_chatter/test_content.py` to confirm no regression.

- [ ] **Step 5: Commit** `feat: add station-events writer and content reader`

---

### Task 7: Events push — surgical merge and runtime git

**Files:**
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/write/runtime_git.py` (add `EVENTS_RUNTIME_COMMIT_SUBJECT = "feat: deploy station events custom file"` and optional `subject: str = RUNTIME_COMMIT_SUBJECT` parameter on `commit_live_file`)
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/write/events_writer.py` (add `EventsPushResult` and `push_events_family`)
- Test: `tests/test_space_chatter/test_events_push.py`

**Interfaces:**
- Consumes: `edcsc.write.runtime_git` (`is_git_repo`, `ensure_clean`, `validate_co_author`, `commit_live_file`, `unstage_live_file`, `PushError`), `events_checks.parse_events_file` / `parse_attribution` / `ATTRIBUTION_SKILL`.
- Produces: `EventsPushResult(file_path: Path, backup_path: Path | None, bytes_written: int, blocks_written: int, commit_hash: str | None = None, unchanged: bool = False, runtime_repo: bool = False)` and
  `push_events_family(family_path: Path, live_path: Path, backup_dir: Path, *, auto_commit: bool = True, co_author: str | None = None) -> EventsPushResult`.

Pinned behaviour:
- Reads family bytes/text (`utf-8-sig`); parses family blocks in order; each family block's rendering = its attribution pair lines (from `render_attribution` / as present in the file) + tag line + optional `REPLACE` + phrase lines. If the family file is missing → `FileNotFoundError`.
- Reads live bytes if present, normalises to `\n` for editing using the live file's dominant newline for output (a missing live file writes with `os.linesep`? Use `_dominant_newline(None)` → `os.linesep`, matching space chatter).
- Live block detection: a line starting `@` opens a tag block; the block's region (owned live region) is the attribution pair directly above the tag line (`tag_index - 2` .. `tag_index - 1` when both are comment lines, otherwise the tag line alone), the tag line, and the content lines up to the first blank line, the next `@` line, a comment line, or EOF (matching the parser's block boundary: a blank line closes a block, a comment line closes it and starts the next comment run). Compute the attribution above each live tag line from the immediately preceding consecutive comment run; a user comment above the pair and a loose content line after a blank are outside the region and preserved verbatim.
- Reconciliation for every owned tag (tag name from `@` line, exact text after `@`):
  - live has an owned-tag block whose attribution (state `"valid"` and `skill == "edcopilot-space-station-chatter"`) is ours → replace its owned region in place with the family rendering for that tag (if the family has no block for the tag, remove the region), preserving the live file's existing blank separation and any lines outside the region.
  - live has an owned-tag block without our attribution → raise `PushError(f"line {n}: @{tag} is owned by this skill but the live block has no edcopilot-space-station-chatter attribution", "remove or rename the conflicting block by hand (or move it to another tag), then push again")` before any write/backup/commit.
  - live has a duplicate attributed block for the same owned tag → raise `PushError(f"line {n}: duplicate attributed live block for @{tag} (first at line {first})", "remove one duplicate block by hand, then push again")` before any write/backup/commit (mirroring the validator's `tag_conflict` duplicate).
  - family has an owned tag not present in live → append its rendering at EOF, separated by exactly one blank line from preceding content.
  - remove our regions for owned tags absent from the family; collapse the now-doubled blank separation so no run of 2+ blank lines is created at the removal site (keep one blank line between surviving neighbours; do not append an extra blank when the line at the region's end is itself a blank that will be copied; preserve other blank lines elsewhere verbatim).
  - every other line (header comments, user comments above the pair, loose content lines after a blank, edcg/edcph blocks, user-defined tokens, foreign blocks, blank lines) preserved verbatim; newline style normalised to the live file's dominant newline; UTF-8 no BOM.
- If the rebuilt bytes equal the original live bytes (or original missing and rebuilt empty) → `EventsPushResult(..., bytes_written=0, unchanged=True, runtime_repo=is_git_repo(live_path.parent), blocks_written=len(family_blocks))` with no write, backup, dirty-tree check or commit.
- Runtime repo (live folder directly contains `.git`): `ensure_clean`; when `auto_commit` validate `co_author`; write atomically; commit via `commit_live_file(repo_root, live_path, co_author, subject=EVENTS_RUNTIME_COMMIT_SUBJECT)`; on `PushError` restore previous bytes (or unlink a newly created live file), unstage, re-raise; `auto_commit False` writes with no commit. No timestamped backup.
- Non-git folder: back up previous non-empty live bytes to `<backup_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` (UTC; same-second collisions `-1`, `-2`, …), skip when missing/0-byte; write atomically.
- `blocks_written` = number of family blocks deployed.

- [ ] **Step 1: Write the failing tests** (`test_events_push.py`, hermetic; real-git tests using the existing `support.run_git` helper if available in tests, otherwise `subprocess` with env-isolated repo in `tmp_path`):

Fixtures: a helper building a family file with 2 blocks (`@StationChatterDockingRequest`, `@SocialSpaceChatterAds`) and a live file containing:
header comment lines, `@RandomShipName` user token block, an edcg block (`<!-- Prompted-By: CMDR X` / `<!-- Authored-By: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b#unknown) using edcopilot-system-content@2.0.0` / `@StationGreeting<~>Sys<~>Sta` / lines), an edcph block (`@Associate:...` + `@Tag`), and an old attributed events block for `@StationChatterDockingRequest`.

Tests:
- `test_push_replaces_attributed_block_and_appends_missing_tag` — output live has our new `@StationChatterDockingRequest` block in place, new `@SocialSpaceChatterAds` block appended with a blank separator, and every header/user/edcg/edcph line byte-identical.
- `test_push_removes_our_block_for_absent_owned_tag` — live has our old attributed block for `@StationChatterDockingRequest` + our old `@ConstructionSiteGreeting` block; family has only DockingRequest → Construction block removed, no double blank lines.
- `test_push_refuses_foreign_block_on_owned_tag` — live has `@StationChatterDockingRequest` without our attribution (or with another skill's pair) → `PushError`, live bytes unchanged, no backup, no commit.
- `test_push_leaves_edcg_and_edcph_blocks_untouched_byte_for_byte` — subset/byte comparison of those regions.
- `test_push_unchanged_is_noop` — live already equals the reconciled output → `unchanged=True`, `bytes_written=0`, no backup/commit.
- `test_push_noop_does_not_check_dirty_tree` — git-backed live folder with unrelated dirty file + unchanged push → success unchanged (mirrors space chatter).
- `test_push_git_backed_commits_with_events_subject_and_trailer` — clean git-backed live folder → commit message subject `feat: deploy station events custom file`, body has `Co-authored-by: 🤖 OpenCode (...) <noreply@opencode.ai>`; only the live file staged; `commit_hash` short sha; no backup.
- `test_push_git_backed_refuses_dirty_tree` — unrelated modified tracked/untracked file → `PushError` before writing; live bytes unchanged.
- `test_push_git_backed_requires_co_author_when_auto_commit` — missing/blank/multiline `co_author` → `PushError`, no write.
- `test_push_git_backed_auto_commit_off_writes_without_commit` — `auto_commit=False` → file written, runtime repo left dirty, `commit_hash None`, no backup.
- `test_push_git_commit_failure_restores_previous_live_and_unstages` — simulate commit failure (e.g. missing git identity env) → `PushError`, previous live bytes restored, live path not staged.
- `test_push_non_git_backs_up_nonempty_live_and_names_backup` — backup path matches `backups/EDCoPilot.SpeechExtensions.Custom.<15-char stamp>.txt`, contents equal previous live bytes; missing/0-byte live → `backup_path None`.
- `test_push_backup_collision_suffix` — two pushes in the same second produce `-1` suffix (use monkeypatched stamp or precreate).
- `test_push_preserves_dominant_newline` — CRLF live stays CRLF; LF stays LF.

- [ ] **Step 2: Run tests to verify they fail** — FAIL.

- [ ] **Step 3: Implement `runtime_git` subject parameter and `push_events_family`**

Keep the default subject `RUNTIME_COMMIT_SUBJECT` so Space Chatter push is unchanged. Implement reconciliation with a line-walk helper (copy/adapt the boundary rules from `edcg/content/push.py`); atomic write via `_atomic_write_bytes`; backup helper with `_BACKUP_BASE_EVENTS = "EDCoPilot.SpeechExtensions.Custom"`.

- [ ] **Step 4: Run tests to verify they pass** — PASS; run `tests/test_space_chatter/test_push.py` to confirm Space Chatter push unchanged.

- [ ] **Step 5: Commit** `feat: add station-events surgical push`

---

### Task 8: Events CLI handlers (`validate`, `content`, `write`, `push`, `status`) and shared `doctor`

**Files:**
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/cli.py`
- Test: `tests/test_space_chatter/test_events_cli.py`, `tests/test_space_chatter/test_events_status.py`, extend `tests/test_space_chatter/test_doctor.py`

**Interfaces:**
- Consumes: Tasks 2–7 APIs and existing helpers (`_diagnose`, `_read_payload`, `_report_line`, `_warn_line`, `_status_rules_line` patterns, `refresh_generated_readme`).
- Produces: CLI commands under `events`: `validate [--live]`, `content`, `write --payload <file|->`, `push [--co-author VALUE]`, `status`; `doctor` extended with events lines.

Pinned behaviour:
- Events CLI handlers load events rules from `config.events_rules_file_path(env)` and master observations from `config.speech_extensions_master_file_path(env)` via `master_event_observations`; `events validate`/`write`/`push` use `validate_events_content(..., master_tokens=..., master_voices=..., master_present=...)`.
- `events validate [--live]`: target = `config.events_family_file_path(env)` (default) or `config.speech_extensions_custom_file_path(env)` (`--live`); missing file validates as empty text; decode error → `Finding("error","encoding", f"{target} is not valid UTF-8: {exc}")`; corrupt events rules → findings printed then `edcsc: <error>` stderr exit 1; findings printed as `f"{level}: {message}"` on stderr; exit 1 if any error else 0. (Same shape as space `validate`.)
- `events content`: `read_events_content(config.events_family_file_path(env))`; prints JSON `{"present", "family_path", "blocks": [{"tag","lines","provenance"}], "tags"}` indent 2 `ensure_ascii=False`; missing → `present: false`, exit 0; `EventsContentError` findings on stderr exit 1; OS/decode error diagnosed exit 1.
- `events write --payload <file|->`: unreadable payload / bad JSON diagnosed exit 1; corrupt rules diagnosed exit 1 (`fix: repair or remove the events rules file, then configure the rules again with the edcsc events rules commands`); `EventsPayloadError` → each `(error, fix)` pair as `error:`/`fix:` lines on stderr, exit 1; OSError/UnicodeDecodeError diagnosed; calls `write_events_content(..., version=edcsc.__version__)`; then `refresh_generated_readme(config.generated_readme_path(env))`; success prints `edcsc: wrote <N> tag block(s), <M> phrase(s); file: <path>` (`M` = sum of `tags.values()`).
- `events push [--co-author VALUE]`: missing family → diagnose `generated station-events family file not found: <path>` / `run edcsc write --payload <file> first...`; unreadable/utf-8 error diagnosed; corrupt rules diagnosed; `validate_events_content(..., live=False)` error findings → print findings then diagnose `refusing to push: the generated station-events family file does not validate`; `push_events_family(...)`; `PushError` → diagnose(exc.error, exc.fix); OSError diagnosed; output lines:
  - unchanged: `edcsc: live station-events blocks already up to date (<N> block(s)); no backup or commit`
  - runtime commit: `edcsc: pushed <N> tag block(s); runtime commit: <sha>`
  - runtime auto-commit off: `edcsc: pushed <N> tag block(s); auto-commit disabled: commit the live file in the runtime repository`
  - backup: `edcsc: pushed <N> tag block(s); backup: <path>`
  - no previous live: `edcsc: pushed <N> tag block(s); no previous live content to back up`
- `events status`: always exit 0; prints five prose lines:
  - `content root: <path> (source: <source>)`
  - `edcopilot root: <path> (source: <source>)`
  - `events rules: not configured (<path>)` | `events rules: invalid (<path>): <first problem>` | `events rules: configured (<N> tag(s) targeted, <U> override(s), <supplement|replace>)` (N = owned tags with effective target > 0, U = number of overrides)
  - `events generated: missing (<path>)` | `events generated: invalid (<path>): <first finding message>` | `events generated: <N> tag(s), <M> phrase(s)`
  - `events live: missing (<path>)` | `events live: in sync with generated (<N> block(s))` | `events live: differs from generated` (compare the family's block rendering map against the live file's blocks attributed to this skill; conflicts/extra/missing/different → differs; corrupt/missing family → differs or missing accordingly; never raise)
- `doctor`: after the Space Chatter manifest check append:
  - `events rules`: missing → WARN `events rules: not found - <path>`; corrupt `EventsRulesError` → FAIL with `fix: repair or remove the corrupt events rules file, then configure the rules again with the edcsc events rules commands`; else OK.
  - `events generated`: present → OK, missing → WARN `events generated: not found - <path>`.
  - `speech extensions master`: present → OK, missing → WARN `speech extensions master: not found - <path> (token validation limited to the shipped baseline)`.
  - `speech extensions live`: present → OK, missing → WARN `speech extensions live: not found - <path>`.
  Existing doctor checks and exit-code semantics unchanged (WARN never fails; corrupt rules FAIL).

- [ ] **Step 1: Write the failing tests**

`test_events_cli.py`: `test_events_validate_clean_and_error_exit_codes`, `test_events_validate_live_ignores_foreign_content`, `test_events_validate_missing_file_treated_as_empty`, `test_events_validate_corrupt_rules_exit_1`, `test_events_content_json_and_missing`, `test_events_write_success_refreshes_readme_and_prints_summary`, `test_events_write_invalid_payload_prints_error_fix_pairs_and_writes_nothing`, `test_events_write_bad_json_exit_1`, `test_events_push_success_prints_output_and_validates_first`, `test_events_push_refuses_on_validation_error_before_writing`, `test_events_push_unchanged_prints_up_to_date`, `test_events_push_usage_error_exit_2_without_output`, `test_events_without_subcommand_is_usage_error_exit_2`, `test_events_commands_help_mentions_examples`.

`test_events_status.py`: `test_status_reports_not_configured_and_missing`, `test_status_reports_configured_and_counts`, `test_status_reports_invalid_rules_and_corrupt_family`, `test_status_live_in_sync_and_differs`, `test_status_always_exits_0`.

`test_doctor.py` additions: `test_doctor_reports_events_lines_when_absent_as_warn_exit_0`, `test_doctor_reports_events_ok_when_present`, `test_doctor_corrupt_events_rules_fails_with_fix`, `test_doctor_missing_speech_extensions_master_is_warn`.

- [ ] **Step 2: Run tests to verify they fail** — FAIL.

- [ ] **Step 3: Implement CLI parser additions and handlers, extend doctor**

Extend `cli.py`; import the new modules at the top (`format_events_rules_json`, `load_events_rules`, `EventsRulesError`, `events_rules_problems`, etc., `validate_events_content`, `master_event_observations`, `write_events_content`, `EventsPayloadError`, `read_events_content`, `EventsContentError`, `push_events_family`). Update the `events` subparser built in Task 3 with `status`, `content`, `validate` (`--live`), `write` (`--payload`), `push` (`--co-author`).

- [ ] **Step 4: Run tests to verify they pass** — PASS; run `tests/test_space_chatter/test_doctor.py tests/test_space_chatter/test_status.py tests/test_space_chatter/test_cli_basic.py` too.

- [ ] **Step 5: Commit** `feat: add station-events CLI handlers and doctor checks`

---

### Task 9: Events references and assets

**Files:**
- Create: `skills/edcopilot-space-station-chatter/references/events-format.md`, `events-workflow.md`, `events-interview.md`, `events-writing-brief.md`
- Create: `skills/edcopilot-space-station-chatter/assets/events-rules-example.json`, `assets/events-reviewer-prompt.md`
- Modify: `skills/edcopilot-space-station-chatter/references/lore-sources.md`, `references/review.md`
- Test: extend `tests/test_space_chatter/test_assets.py`, `tests/test_space_chatter/test_references.py`

**Interfaces:**
- Consumes: the spec's domain format, rules model, validation codes, commands and workflow.
- Produces: agent-facing references and assets, each with relative links to at least one sibling reference/asset; tests pinning required contract phrases.

Content requirements (tests assert these substrings):
- `events-format.md`: a 34-row tag table (all tag names present); the three shape classes; per-event tokens/voices rule (wiki + master + wiki globals, case-insensitive, snapshot baseline, missing-master degrade); `@Tag`/`REPLACE`/attribution pair format with the literal 🤖 line `<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-space-station-chatter@<version>`; `Prompted-By:` line; filters (known names incl. `ignore_if_economy`, `forcetannoy`; position rule; `forcetannoy` required on ads/topical; `allbusiness` banned); `{N}` only in `@StationChatterMisc`; no `[example]`, no `UPDATEDB`; ASCII 0x20–0x7E; UTF-8 no BOM / `utf-8-sig`; master read-only quiz; canon meta-term list verbatim; every validation code from the spec table verbatim (including `master_missing`, `tag_conflict`, `replace_unexpected`, `attribution_missing`, `count_tag`); links to `workflow.md`/`writing-brief.md`/`lore-sources.md`.
- `events-workflow.md`: env vars (`EDCSC_EDCOPILOT_ROOT`, `EDCG_EDCOPILOT_ROOT`, `EDCSC_CONTENT_ROOT`, `EDCG_CONTENT_DEFINITIONS_ROOT`, `EDCSC_STATE_DIR`, `EDCSC_AUTO_COMMIT`), all new paths, the events rules model (nine keys: `replace_shipped`, `target_total`, `target_overrides`, `themes`, `tone`, `banned_words`, `lore_sources`, `canon_as_reality`, `language`) and defaults, every events command (`edcsc.py events rules show|set|list-set|target-add|target-remove|targets|theme-add|theme-edit|theme-remove`, `events validate`, `events content`, `events write`, `events push`, `events status`, shared `doctor`), exit codes, payload shape (`"tag"`, `"lines"`, `"provenance"`), write/push/surgical merge semantics (append, replace in place, remove target-0 block, refuse foreign block, preserve edcg/edcph/user lines), runtime repo commit subject `feat: deploy station events custom file`, backups `EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` under `<state_dir>/backups/`, no-op, top-up provenance ruling, EDCoPilot closed before push/restart after.
- `events-interview.md`: exactly four `## PHASE` headings in order (`PHASE 1: MODE & UPDATE`, `PHASE 2: CONTENT PLAN`, `PHASE 3: VOICE, TONE & LORE RULES`, `PHASE 4: PREVIEW`), one phase at a time, pre-filled from `edcsc.py events rules show`, persist commands, `replace_shipped` supplement/REPLACE question, `target_total`/overrides/`0` excludes, themes, `rules targets`, tone/banned/lore/canon/language, preview 1–2 samples per major tag, never invent lore.
- `events-writing-brief.md`: make-sense checklist for events (line fits its event; voices in character; a dialogue reads as an exchange; token substitution fitness; literal prose + documented tokens; follow master shape; filters; `{N}`; AdVoice numbering convention — `@SocialSpaceChatterAds` uses `<AdVoice2>`–`<AdVoice6>` for ads with `<AdVoice1>` only for station-announcement-style lines, Topical `<AdVoice1>`–`<AdVoice7>`, TopicalPREVIOUS `<AdVoice1>`–`<AdVoice9>`; no helper-token library; canon as reality; banned words; ASCII; no duplicates), good and bad examples (a `Good example` and `Bad example` section with docking/ad/social or construction lines), sample sizes.
- `lore-sources.md`: add the events family sources (`context/station-events/`, `generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`) while keeping all existing required phrases (existing tests must stay green).
- `review.md`: add a short events-review section naming `assets/events-reviewer-prompt.md` and the events inputs; keep existing required phrases and avoid the stale words existing tests forbid in this file (`replace_shipped`, `attribution pair`, `two-line attribution`, `no comment lines` already present...). Verify existing `test_references.py` space-chatter tests stay green unchanged.
- `events-rules-example.json`: `list(data) == ["replace_shipped","target_total","target_overrides","themes","tone","banned_words","lore_sources","canon_as_reality","language"]`; theme keys `name, description, lore`; override keys `pattern, count`; neutral, not first-person.
- `events-reviewer-prompt.md`: placeholders `<events-rules-file>`, `<events-generated-file>`, `<events-format-reference>`, `<events-writing-brief-reference>`, `<lore-sources-reference>`; finding fields `Severity`, `Tag`, `Line`, `Issue`, `Fix`; severities Critical/Important/Minor; verdict strings `Verdict: PASS` / `Verdict: CHANGES REQUIRED`; checks every tag block; canon as reality; token fitness; near-duplicates.

- [ ] **Step 1: Write failing tests** in `test_assets.py` (update `REQUIRED_ASSETS` to include the two new assets; add schema/placeholder/phrase tests) and `test_references.py` (add `events-*.md` contract classes analogous to the existing ones; update the `_all_docs`-based tests so the space-chatter retired-term list only scans the six space-chatter references and `test_no_retired_comment_or_replace_claims_in_the_docs` still passes for them while the events references may legitimately contain `replace_shipped`/attribution comments; add every-reference-links check to include new files via the existing glob parametrisation).
- [ ] **Step 2: Run tests to verify they fail** — FAIL (missing files).
- [ ] **Step 3: Write the references and assets** per the content requirements, and add the six new files' links to SKILL.md's References table immediately (neutral one-line descriptions that avoid the Space Chatter retired-term words so the existing stale-term assertions stay green), updating `EXPECTED_REFERENCES` (10) and `REQUIRED_ASSET_LINKS` (5) in `tests/test_space_chatter/test_skill_md.py` so the on-disk/linked set checks still pass; keep the SKILL.md body under 500 lines.
- [ ] **Step 4: Run tests to verify they pass** — `pytest tests/test_space_chatter/test_assets.py tests/test_space_chatter/test_references.py tests/test_space_chatter/test_skill_md.py -q` PASS.
- [ ] **Step 5: Commit** `docs: add station-events references and assets`

---

### Task 10: SKILL.md rewrite, shared template, repo docs/CI and full verification

**Files:**
- Modify: `skills/edcopilot-space-station-chatter/SKILL.md`, `assets/generated-readme.md` (in this skill **and** `skills/edcopilot-system-content/assets/generated-readme.md` and `skills/edcopilot-canned-phrases/assets/generated-readme.md` — byte-identical)
- Modify: `README.md`, `CONTRIBUTING.md`, `docs/backlog.md`, `.github/workflows/ci.yml`
- Modify: `tests/test_space_chatter/test_skill_md.py`, `tests/test_assets/test_generated_readme.py`

**Interfaces:**
- Consumes: all prior tasks; spec sections "Skill identity and structure", "Repo integration", "Status and doctor".
- Produces: final agent-facing SKILL.md, shared template bytes, docs and CI, full suite green, `skills-ref validate` clean.

SKILL.md requirements:
- Frontmatter: `name: edcopilot-space-station-chatter`, description covering both families ("space chatter" conversations and the SpeechExtensions station events: station chatter events, station social chatter events, construction chatter events), trigger keywords including `station chatter`, `social chatter`, `construction chatter`, `speech extension`, `events`; license GPL-3.0; compatibility `Requires Windows (EDCoPilot), Python 3.14+, and git`; `metadata.version: "2.0.0"`.
- Keep the ten spine `##` sections in order (`Setup`, `Process`, `Resume rule`, `Interview`, `Preview gate`, `Independent review`, `Write and push`, `Commit conventions`, `Human gates`, `References`), body < 500 lines. Add a family-routing paragraph/table at the top of Process and include the events commands inline (`edcsc.py events rules show`, `... set`, `... list-set`, `... target-add`, `... target-remove`, `... targets`, `... theme-add`, `... theme-edit`, `... theme-remove`, `edcsc.py events validate`, `... content`, `... write`, `... push`, `... status`) and the existing Space Chatter commands. Document the events rules model summary, surgical push and conflict refusal, top-up never-trim rule, attribution comments, REPLACE global option, preview/review gates for both families, and the References table linking all references (10 `.md`) and all assets (5).
- Update `test_skill_md.py`: add the new `EXPECTED_REFERENCES`, `REQUIRED_ASSET_LINKS`, `ACTIVATION_KEYWORDS`, `PROCESS_COMMANDS` (including events commands), adjust `SUBCOMMAND_GROUPS`/command-token regex so three-token `edcsc.py events rules <sub>` commands are captured and checked against the parser (the `events` group contains nested `rules`; a `events rules theme-rename` invented command must be caught); update the retired-term assertions: keep the Space Chatter-specific stale-list checks scoped so genuine events terms (`replace_shipped`, attribution comments, `REPLACE`) do not trip them, while still rejecting the truly retired Space Chatter claims; version checks stay 2.0.0.

Generated template (`assets/generated-readme.md`, all three skills):
- Same new bytes in all three files: add the family row
  `| `EdCoPilot.SpeechExtensions.Custom/Station-Events.txt` (edcsc, station events) | `EDCoPilot.SpeechExtensions.Custom.txt` |`;
  update the "two speech-extension family files" wording to three where it enumerates families; add `edcsc.py events push` (surgical merge, same git-backed commit / non-git backup semantics) to the deploying section; add `context/station-events/` to the context list; keep every existing required phrase from `tests/test_assets/test_generated_readme.py` and `test_space_chatter/test_assets.py` (e.g. "no comment lines", "no `replace` line", "comment-free", "copy-pasteable", "provenance", "manifest", "manual copy", "validates", "attribution comments", "git repository", "git history is the rollback", `<state_dir>/backups/`, "edcsc.py push", "context/space-chatter/").
- Update `tests/test_assets/test_generated_readme.py`: paths to renamed skill; new substrings (`Station-Events.txt`, `edcsc.py events push`, `context/station-events/`); still byte-identity for all three; idempotence across skills (call edcsc events write/refresh too); identity checks unchanged.

Repo docs:
- `README.md`: rename skill section to `edcopilot-space-station-chatter`, description covers both families (space chatter conversations + station events: station chatter, station social chatter, construction chatter), use-when bullets for both, structure tree name, stdlib note unchanged.
- `CONTRIBUTING.md`: v2 layout shows `context/station-events/edcopilot-space-station-chatter.events.rules.json` and row `EdCoPilot.SpeechExtensions.Custom/Station-Events.txt` (edcsc, station events); "the two speech-extension family files" → three; keep rules text (no hardcoded suite counts).
- `docs/backlog.md`: append a shipped record under the release notes for the rename + events family (2.0.0, spec + plan paths), update item 19's history line.
- `.github/workflows/ci.yml`: add `python skills/edcopilot-space-station-chatter/scripts/edcsc.py events --help` to smoke checks (paths already renamed in Task 1).

- [ ] **Step 1: Write/extend failing tests** — update `test_skill_md.py` and `test_generated_readme.py` expectations first; run them and see them fail against the old SKILL.md/template.
- [ ] **Step 2: Rewrite SKILL.md, update the three templates identically, update README/CONTRIBUTING/backlog/CI.**
- [ ] **Step 3: Run targeted tests** — `pytest tests/test_space_chatter tests/test_assets tests/test_skill -q -m "not integration"` PASS.
- [ ] **Step 4: Full suite + skills-ref** — run the full hermetic suite:
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest tests/ -q -m "not integration"`
  Expected: all pass (0 failures). Then `"F:/.../.venv/Scripts/skills-ref.exe" validate skills/edcopilot-space-station-chatter` expected exit 0; smoke `... edcsc.py version` prints `2.0.0`; `... edcsc.py --help`; `... edcsc.py events --help`.
- [ ] **Step 5: Commit** `docs: document the renamed skill and station-events family` (final commit includes tests; ensure full suite green before committing).

### Task 11: Share creative-direction rules and the theme balance with Space Chatter

> Read "Revision 2026-12-27b: shared creative-direction rules and theme balance" in the spec first; it is authoritative.

**Files:**
- Modify: `skills/edcopilot-space-station-chatter/scripts/edcsc/state/events_rules.py`, `skills/edcopilot-space-station-chatter/scripts/edcsc/cli.py`
- Modify: `skills/edcopilot-space-station-chatter/references/events-workflow.md`, `references/events-interview.md`, `references/events-writing-brief.md`, `references/workflow.md`, `SKILL.md`
- Modify: `skills/edcopilot-space-station-chatter/assets/events-rules-example.json`, `assets/events-reviewer-prompt.md`
- Modify: `tests/test_space_chatter/test_events_rules.py`, `test_events_rules_cli.py`, `test_events_validate.py`, `test_events_writer.py`, `test_events_cli.py`, `test_events_status.py`, `test_references.py`, `test_skill_md.py`, `tests/test_assets/test_assets.py` (plus any other test the signature change touches, e.g. doctor tests)

**Interfaces:**
- Consumes: `edcsc.state.rules` (`Rules`, `Theme`, `load_rules`, `save_rules`, `RulesError`), `config.rules_file_path(env)` (the shared Space Chatter rules file) and `config.events_rules_file_path(env)` (the events rules file), `validate_events_content(text, rules, ...)`.
- Produces: merged events rules loader with `space_rules_path` option; three-key on-disk events rules format; shared-edit commands writing the Space Chatter rules file; `resolve_events_theme_balance`; updated `events rules show` / `events rules targets` output.

**Data model and loading:**
- Constants in `events_rules.py`: `EVENTS_FILE_KEYS = ("replace_shipped", "target_total", "target_overrides")`; `EVENTS_SCHEMA_KEYS` stays the nine-key merged show order (`replace_shipped`, `target_total`, `target_overrides`, `themes`, `tone`, `banned_words`, `lore_sources`, `canon_as_reality`, `language`); `EVENTS_THEME_KEYS = ("name", "description", "lore", "count", "percent")`; `EVENTS_LIST_KEYS = ("tone", "banned_words", "lore_sources")`; `EVENTS_SCALAR_KEYS = ("replace_shipped", "target_total", "canon_as_reality", "language")`.
- `EventsTheme` gains `count: int | None = None` and `percent: int | float | None = None`; `to_dict()` in `EVENTS_THEME_KEYS` order.
- `EventsRules` keeps its nine fields (the effective merged document).
- `load_events_rules(path, *, space_rules_path: Path | None = None) -> EventsRules`: events file missing -> defaults; corrupt/invalid *events keys* -> `EventsRulesError` as today (validate only `replace_shipped`, `target_total`, `target_overrides`; every other key in the events file is ignored — legacy tolerance for files written by the pre-revision 2.0.0 draft). When `space_rules_path` is given, load it with `edcsc.state.rules.load_rules` (a corrupt shared file raises `RulesError`, surfaced by the CLI as below) and fill `themes` (converted to `EventsTheme` keeping `count`/`percent`), `tone`, `banned_words`, `lore_sources`, `canon_as_reality`, `language`. Without `space_rules_path` the shared keys stay at their defaults (used by doctor's events-rules check and/or unit tests).
- `save_events_rules(path, rules)` writes ONLY the three `EVENTS_FILE_KEYS` in order; keep `format_events_rules_file_json(rules)` (three-key on-disk document) separate from `format_events_rules_json(rules)` (nine-key merged `events rules show` document). Atomic, LF, UTF-8 no BOM as before.
- `events_rules_problems(rules, tags)`: validate the merged themes: unique case-insensitive non-empty names, non-empty descriptions, string lore, exactly one of count/percent per theme (count non-negative int, bool rejected; percent > 0 and <= 100), with `fix:` hints naming `edcsc.py events rules theme-edit <name> --count <n>` / `--percent <p>`; keep all existing scalar/override/list checks and tag-target checks.

**Shared-edit commands (CLI) — `events rules set|list-set|theme-*`:**
- `set replace_shipped|target_total` -> edit the events rules file as today.
- `set canon_as_reality|language` -> load the Space Chatter rules file (`state.rules.load_rules` at `config.rules_file_path(env)`), set the field (same value rules as today), save with `state.rules.save_rules` (preserves every other Space Chatter key and schema). Output line stays `edcsc: <key> = <json value>`.
- `list-set tone|banned_words|lore_sources [...]` -> replace that list in the Space Chatter rules file (same blank-item refusal and stripping as today); output `edcsc: <key> = <json>`.
- `theme-add <name> --description <text> (--count <n> | --percent <p>) [--lore <text>]` -> append a `state.rules.Theme` to the Space Chatter rules file. Mirror the Space Chatter `rules theme-add` semantics exactly: missing or both amount flags is a usage error (exit 2, mutually exclusive required argparse group like the Space Chatter parser); blank name/description refusal (1); duplicate case-insensitive name refusal (1) with the edit/remove hint; count < 0 refusal (1); percent must be 0 < p <= 100 after normalisation (refusal 1); `--count` leaves percent null, `--percent` leaves count null. Print `edcsc: added theme: <name>`.
- `theme-edit <name> [--description <text>] [--lore <text>] [--count <n> | --percent <p>]` -> at least one option or usage error (2); unknown name refusal (1); validate the supplied values like Space Chatter `rules theme-edit`; `--count` sets count and clears percent, `--percent` sets percent and clears count; preserve declaration order. Print `edcsc: updated theme: <name>`.
- `theme-remove <name>` -> case-insensitive remove from the Space Chatter rules file; unknown refusal (1). Print `edcsc: removed theme: <name>`.
- A corrupt Space Chatter rules file is a refusal for every events command that reads rules (exit 1, `error:` naming the path and problem plus a `fix:` hint pointing at the Space Chatter rules file / `edcsc.py rules show`); `events status` reports it in prose and still exits 0.

**Merged loading in every events command:** `events rules show/set/list-set/target-add/target-remove/targets/theme-add/theme-edit/theme-remove`, `events validate`, `events write`, `events push`, and `events status` rules line pass `space_rules_path=config.rules_file_path(env)`. Doctor's `events rules` check keeps loading the events file only (the shared file has its own `rules file` doctor check). `events validate`/`write`/`push` therefore validate `banned_words` and `canon_as_reality` (and read the theme/tone/language guidance) from the shared Space Chatter rules.

**Theme balance:**
- `resolve_events_theme_balance(rules, phrase_total, *, total_conversations: int | None = None) -> tuple[dict[str, int], list[tuple[str, str]]]` (name/return shape is the builder's choice if documented and tested):
  - No shared themes -> problem: no shared themes to balance; fix with `edcsc.py events rules theme-add <name> --description <text> --count <n>` (or `--percent`).
  - Every theme has `count` -> weights are the counts; every theme has `percent` -> weights are the percents; mixed kinds -> percent themes convert with `total_conversations` (`total_conversations * percent / 100`), and mixed kinds with `total_conversations` None is a problem (`fix:` set `total_conversations` with `edcsc.py rules set total_conversations <n>` or use one allocation kind).
  - Sum of weights must be > 0 (else problem).
  - Per-theme quota: `floor(phrase_total * weight / sum(weights))`, then distribute the leftover one each by largest fractional remainder, ties in declaration order, so the quotas sum exactly to `phrase_total` (mirrors Space Chatter's largest-remainder allocation; use exact arithmetic such as `fractions.Fraction` to avoid float drift, and handle `phrase_total == 0`).
- `events rules targets`: after the existing per-tag table and `edcsc: <N> tag(s), <M> phrase(s)` summary, print the theme balance section: one line per shared theme in declaration order `edcsc: theme <name>: <quota> phrase(s) (<count N|percent P>)`, then a themed-total line `edcsc: themed phrases: <sum>/<phrase_total>`. Problems from the balance (or tag-target problems) print as `error:`/`fix:` and exit 1. `events rules show` prints the merged nine-key document with shared themes in the five-key shared shape.

**Docs:**
- `references/events-workflow.md`: rewrite the rules model section (three-key events rules file + shared keys from the Space Chatter rules file + merged show; theme balance definition and `events rules targets` output; commands table updates: which commands edit the shared file, `theme-add`/`theme-edit` count/percent flags, `targets` theme balance, defaults; corrupt shared rules refusal; legacy tolerance note).
- `references/events-interview.md`: Phase 2 themes (shared with Space Chatter; show the shared themes and their count/percent balance and confirm; `theme-add` requires count or percent; edits apply to both families), Phase 2 check-the-targets (now also prints the theme balance; explain failure when shared themes are missing/unallocated), Phase 3 voice/tone/lore rules (shared; pre-fill from `events rules show`; edits apply to both families). Writing plan uses the per-theme phrase quotas from `events rules targets`.
- `references/events-writing-brief.md`: add the theme balance rule (plan lines per theme to the quotas from `events rules targets`; no mechanical theme field so the validator does not check theme quotas; the reviewer does).
- `references/workflow.md` (Space Chatter): note that its rules file's themes (with count/percent), tone, banned words, lore sources, canon-as-reality and language are shared with the station-events family and can also be edited through `edcsc.py events rules ...`; Space Chatter commands and behaviour are unchanged.
- `SKILL.md`: update the family routing/rules summary: each family keeps its own quantities (Space Chatter conversations/turns, Station Events per-tag targets) and generated file, while the creative-direction rules (themes with count/percent balance, tone, banned words, lore sources, canon as reality, language) live in the Space Chatter rules file and are shared; mention the theme balance in the events plan summary and the theme-add/theme-edit flags.
- `assets/events-rules-example.json`: the on-disk three-key events rules example (`replace_shipped`, `target_total`, `target_overrides`; keys in order; keep the `SocialSpace*` override example).
- `assets/events-reviewer-prompt.md`: add a theme-balance check (content draws on the shared themes in line with the quotas from `events rules targets`; a zero-quota theme should not appear).

**Tests:** update and add hermetic tests covering:
- merged loading: events file (3 keys) + shared keys from Space Chatter rules; missing events file; missing Space Chatter rules (shared defaults); corrupt events file; corrupt shared Space Chatter rules (refusal / status prose); legacy shared keys inside the events file ignored and dropped on save; save writes only 3 keys.
- shared edits: `events rules set canon_as_reality/language`, `list-set tone/banned_words/lore_sources`, `theme-add` (count and percent, missing/both flags usage 2, duplicates, bad values), `theme-edit` (count/percent switch semantics, no-options usage 2), `theme-remove`; assert the Space Chatter rules file is written with all other Space Chatter fields preserved and the events rules file is untouched; assert `edcsc.py rules show` on the Space Chatter side sees the edit.
- `events rules show` merged nine-key output with shared theme shape; `events rules targets` theme balance output + problems (no themes, theme without allocation, mixed count/percent without total_conversations, zero weights) and quota distribution (largest remainder, ties declaration order, sums to phrase total).
- `events validate`/`write`/`push` using shared `banned_words`/`canon_as_reality` (e.g. a banned word from the Space Chatter rules file fails events validation).
- existing tests updated for the new loader signature/flags/example asset/SKILL.md wording; no existing Space Chatter assertions weakened.

- [ ] **Step 1: Write/extend failing tests** for the merged loader, shared edits, balance, and docs/tests guard updates.
- [ ] **Step 2: Implement `events_rules.py` changes, CLI changes, docs/assets updates.**
- [ ] **Step 3: Run targeted tests** (`tests/test_space_chatter`, `tests/test_assets`, `tests/test_skill`) PASS.
- [ ] **Step 4: Full suite + skills-ref** - full hermetic suite all pass; `skills-ref validate skills/edcopilot-space-station-chatter` clean; smoke `edcsc.py events rules show --help` etc.
- [ ] **Step 5: Commit** `feat: share creative-direction rules and theme balance with space chatter` with the trailer.
