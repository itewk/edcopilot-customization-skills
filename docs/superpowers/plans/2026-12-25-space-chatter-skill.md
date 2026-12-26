# EDCoPilot Space Chatter skill implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the self-contained `edcopilot-space-chatter` skill (v1.0.0) that interviews, previews, generates, validates, independently reviews, writes, and pushes static station Space Chatter conversations into EDCoPilot's `EDCoPilot.SpaceChatter.Custom.txt`.

**Architecture:** A stdlib-only Python 3.14 package `edcsc` under `skills/edcopilot-space-chatter/scripts/` following the `edcph` sibling: `common/config.py` (env/path resolution), `state/rules.py` and `state/manifest.py` (JSON state), `validate/checks.py` (parser, token inventory, rule validation), `write/writer.py` (payload validation, render, write, content reader, push/backup), `cli.py` (argparse surface). Authored state lives under `context/space-chatter/`; the deployed family file lives at `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt` and is pushed whole into the live custom file. Prose in `SKILL.md` + six references + three assets is the agent-facing workflow; hermetic pytest tests cover the code and the skill structure.

**Tech Stack:** Python 3.14 (stdlib only: argparse, dataclasses, datetime, hashlib, json, os, pathlib, platform, re, sys, tempfile, tomllib), pytest 8+, PowerShell. No network, no third-party imports, no git/subprocess in skill scripts.

**Spec:** `docs/superpowers/specs/2026-12-25-space-chatter-skill-design.md`

## Global Constraints

- Worktree: `C:\Users\Ian\.local\share\opencode\worktree\91bc86\edcopilot-space-chatter`, branch `feat/edcopilot-space-chatter`. All paths in this plan are relative to the worktree unless absolute.
- Test interpreter (the worktree has no venv): `& 'F:\Users\Ian\Development\EDCoPilot-customization\edcopilot-customization-skills\.venv\Scripts\python.exe' -m pytest <args>` — run from the worktree root with PowerShell.
- Skill folder `skills/edcopilot-space-chatter/`; `edcsc.__version__ == "1.0.0"`; `SKILL.md` `metadata.version` `"1.0.0"`; license `GPL-3.0`; compatibility exactly `Requires Windows (EDCoPilot), Python 3.14+`.
- Skill scripts are stdlib-only and never shell out to git or use the network. The agent commits in content repos; scripts do not.
- Uniform exit codes: 0 success, 1 refused/findings, 2 usage error (argparse writes usage errors to stderr; stdout stays empty on usage errors).
- Live file is `<EDCoPilot root>/User custom files/EDCoPilot.SpaceChatter.Custom.txt`; it is written ONLY by `push` (whole-file replace after backup). Master `<EDCoPilot root>/working/EDCoPilot.SpaceChatter.txt` is read-only (token inventory). `validate`/`content`/`status`/`doctor` never write the live file.
- Generated content is UTF-8 without BOM; dialogue ASCII only; comments may carry 🤖; attribution pair exactly:
  `<!-- Prompted-By: <value>` newline `<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-space-chatter@1.0.0`.
- `REPLACE` is line 1 iff `rules.replace_shipped` is true; otherwise no `REPLACE` line.
- Existing skills' behaviour unchanged except the shared `assets/generated-readme.md` template bytes (all three skills byte-identical) and the tests that pin them.
- No author identity strings (`skyrunner`, `skyrunner42`, `ii42`, case-insensitive) or first-person voice in skill assets/template.
- Every commit in the worktree ends with a blank line then exactly:
  `Co-authored-by: 🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>`
- Existing tests (excluding the README template/identity tests changed in Task 9) must stay green: `python -m pytest -q -m "not integration"` at the end.
- Do not push to any remote. The controller squashes the worktree branch into one commit on `main` after the human's independent test.

## Review Focus

1. Comment lines carrying emoji/non-ASCII, or comment lines sitting in odd positions, must not trip the dialogue ASCII check, the parser, or token scanning (Task 3/4 tests).
2. `REPLACE` boundary handling: BOM-prefixed input is tolerated and line numbering still treats `REPLACE` as line 1; `REPLACE` is rejected when not on line 1 or when `replace_shipped` is false; a comment before `REPLACE` makes it misplaced (Task 4).
3. Payload provenance edges: per-block override, no top-level provenance, CR/LF and blank values in `prompted_by`, actual 🤖 emoji bytes in output (Task 5).
4. Manifest desync: hand-edited family file, deleted/corrupt manifest, theme renamed in rules after a write — validation must fail (never silently accept wrong theme counts) and `push` must refuse invalid content, leaving the live file untouched (Task 4/6).
5. Backup/push safety: same-second backup collision takes `-1`/`-2`; live file is backed up byte-exactly (including BOM/CRLF); a refused push creates no backup and writes nothing (Task 6).

---

### Task 1: Package skeleton, path resolution, and `version` CLI

**Files:**
- Create: `skills/edcopilot-space-chatter/scripts/edcsc.py`
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/__init__.py`
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/common/__init__.py`
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/common/config.py`
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/cli.py`
- Create: `tests/test_space_chatter/__init__.py`
- Create: `tests/test_space_chatter/conftest.py`
- Create: `tests/test_space_chatter/test_config.py`
- Create: `tests/test_space_chatter/test_cli_basic.py`

**Interfaces:**
- Produces:
  - `edcsc.__version__ = "1.0.0"`.
  - `edcsc.common.config` constants: `SKILL_NAME="edcopilot-space-chatter"`, `EDCOPILOT_ROOT_ENV_NAMES=("EDCSC_EDCOPILOT_ROOT","EDCG_EDCOPILOT_ROOT")`, `CONTENT_ROOT_ENV_NAMES=("EDCSC_CONTENT_ROOT","EDCG_CONTENT_DEFINITIONS_ROOT")`, `DEFAULT_EDCOPILOT_ROOT=Path("C:/EDCoPilot")`, `CONFIG_FILE_NAME="edcopilot-customization-generator.toml"`, `CUSTOM_FILES_DIR_NAME="User custom files"`, `LIVE_FILE_NAME="EDCoPilot.SpaceChatter.Custom.txt"`, `MASTER_FILE_NAME="EDCoPilot.SpaceChatter.txt"`, `CONTEXT_DIR_FRAGMENT="context/space-chatter"`, `GENERATED_DIR_NAME="generated"`, `DESTINATION_DIR_NAME="EDCoPilot.SpaceChatter.Custom"`, `FAMILY_FILE_NAME="Station-Chatter.txt"`, `RULES_FILE_NAME="edcopilot-space-chatter.rules.json"`, `MANIFEST_FILE_NAME="edcopilot-space-chatter.manifest.json"`.
  - `config.env_value(env, name) -> str | None` (case-insensitive; `""` = unset).
  - `config.content_root(env) -> Path`; `config.content_root_source(env) -> str` (`env` name or `"default"`).
  - `config.config_file_path(env) -> Path` (`<content_root>/edcopilot-customization-generator.toml`).
  - `config.edcopilot_root(env) -> Path` precedence env chain → config `[roots].edcopilot` → `C:/EDCoPilot`; `config.edcopilot_root_source(env) -> str` (env name, `"config"`, or `"default"`). Missing/corrupt config or blank key is ignored, never an exception.
  - `config.custom_files_dir(env)`, `config.custom_file_path(env)`, `config.master_file_path(env)`, `config.state_dir(env)` (`EDCSC_STATE_DIR` else custom_files_dir), `config.space_chatter_dir(env)` (`<content_root>/context/space-chatter`), `config.rules_file_path(env)`, `config.manifest_file_path(env)`, `config.family_file_path(env)` (`<content_root>/generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`), `config.generated_readme_path(env)` (`<content_root>/generated/README.md`).
  - `config.commander_name(env) -> str | None` (config `[commander].name`, stripped, non-empty else None).
  - `config.ContentRootError(Exception)`; `config.probe_writable(directory: Path) -> None` (mkstemp probe, mirrors sibling; raises `ContentRootError` naming the directory).
  - `edcsc.cli.build_parser() -> argparse.ArgumentParser` (`prog="edcsc"`, epilog `"Exit codes: 0 success, 1 refused/findings, 2 usage error."`); `edcsc.cli.main(argv=None) -> int` (no command → print help, return 0); `version` subcommand prints `1.0.0` and returns 0.
  - `tests/test_space_chatter/conftest.py`: inserts `skills/edcopilot-space-chatter/scripts` on `sys.path`; fixture `clean_env(monkeypatch, tmp_path)` chdirs to `tmp_path`, deletes `EDCSC_EDCOPILOT_ROOT`, `EDCSC_CONTENT_ROOT`, `EDCSC_STATE_DIR`, `EDCG_EDCOPILOT_ROOT`, `EDCG_CONTENT_DEFINITIONS_ROOT`, returns `tmp_path`.

**Steps:**
- [ ] **Step 1: Write failing tests.**
  - `test_config.py`:
    - `test_env_value_empty_is_unset_and_lookup_is_case_insensitive`
    - `test_content_root_precedence_and_sources` (EDCSC wins, then EDCG, then cwd + `"default"`)
    - `test_edcopilot_root_env_chain_and_source_labels`
    - `test_edcopilot_root_falls_back_to_config_toml` (write `[roots]\nedcopilot = "D:/Game/EDCoPilot"` into `clean_env/edcopilot-customization-generator.toml`, set `EDCSC_CONTENT_ROOT=clean_env`; assert root and source `"config"`); blank/corrupt/invalid-type values fall back to `C:/EDCoPilot` with source `"default"`.
    - `test_state_dir_default_and_override`
    - `test_derived_paths` (all path helpers against tmp roots: live `.../User custom files/EDCoPilot.SpaceChatter.Custom.txt`, master `.../working/EDCoPilot.SpaceChatter.txt`, rules/manifest under `content/context/space-chatter/`, family `content/generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`, readme `content/generated/README.md`)
    - `test_commander_name_from_config_or_none`
    - `test_probe_writable_success_and_missing_dir` (no probe file left behind; missing dir raises `ContentRootError` containing the path)
  - `test_cli_basic.py`:
    - `test_version_prints_1_0_0` (`cli.main(["version"]) == 0`, stdout `"1.0.0\n"`, `edcsc.__version__ == "1.0.0"`)
    - `test_no_command_prints_help_and_exits_0` (stdout contains `usage:`)
    - `test_parser_epilog_names_exit_codes`
- [ ] **Step 2: Run tests to verify they fail:** `& '<venv-python>' -m pytest tests/test_space_chatter -q` → import errors / missing module.
- [ ] **Step 3: Implement.**
  - `edcsc.py`:
    ```python
    #!/usr/bin/env python3
    """Thin launcher for the EDCoPilot Space Chatter skill."""
    from edcsc.cli import main
    raise SystemExit(main())
    ```
  - `config.py`: `env_value` iterates `env.items()` comparing `.upper()`; all resolvers take `env: Mapping[str, str]`; only `probe_writable` touches the filesystem. `edcopilot_root` reads config with `tomllib.loads(path.read_text(encoding="utf-8"))` inside try/except `(OSError, tomllib.TOMLDecodeError, UnicodeDecodeError)`.
  - `cli.py`: parser with `version` subcommand; `command_version` prints `__version__`; `main` prints help and returns 0 when `args.command is None`.
- [ ] **Step 4: Run tests to verify they pass:** same command; expect all pass.
- [ ] **Step 5: Commit:** `git add skills/edcopilot-space-chatter/scripts tests/test_space_chatter && git commit -m "feat: space-chatter skill skeleton — package, paths, version CLI" -m "Co-authored-by: 🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>"`

---

### Task 2: Rules model, target resolution, and `rules` CLI

**Files:**
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/state/__init__.py`
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/state/rules.py`
- Create: `skills/edcopilot-space-chatter/assets/rules-example.json`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/cli.py`
- Create: `tests/test_space_chatter/test_rules.py`

**Interfaces:**
- Consumes: Task 1 config (`config.rules_file_path`, `env_value`), `cli.build_parser/main`.
- Produces (`edcsc.state.rules`):
  - `SCHEMA_KEYS = ("replace_shipped","total_conversations","min_turns","max_turns","themes","tone","banned_words","lore_sources","canon_as_reality","language")`; `THEME_KEYS = ("name","description","lore","count","percent")`.
  - `RulesError(Exception)`.
  - `@dataclass Theme`: `name: str`, `description: str`, `lore: str = ""`, `count: int | None = None`, `percent: int | float | None = None`, `to_dict() -> dict` in `THEME_KEYS` order.
  - `@dataclass Rules`: `replace_shipped: bool = False`, `total_conversations: int | None = None`, `min_turns: int = 2`, `max_turns: int = 6`, `themes: list[Theme] = field(default_factory=list)`, `tone: list[str] = ...`, `banned_words: list[str] = ...`, `lore_sources: list[str] = ...`, `canon_as_reality: bool = True`, `language: str = "English"`, `to_dict() -> dict` in `SCHEMA_KEYS` order.
  - `load_rules(path: Path) -> Rules`: missing file → defaults; read `utf-8-sig`; corrupt JSON/not object/wrong types/unknown version (none exists) → `RulesError` message naming `path` and the problem; unknown keys ignored; themes loaded tolerantly for omitted `lore`/`count`/`percent`; rejects bool as int/number; rejects non-str name/description/lore.
  - `save_rules(path: Path, rules: Rules) -> None`: atomic temp file in same dir + `os.replace`, UTF-8 no BOM, `json.dump(indent=2, ensure_ascii=False)` + `"\n"`, LF.
  - `resolve_targets(rules: Rules) -> tuple[dict[str, int], list[tuple[str, str]]]`: returns `(targets, errors)`; fixed counts + percent shares must account for exactly `total_conversations` (tolerance `1e-9`), percent shares floored with remaining slots distributed by largest fractional remainder, ties by declaration order; errors are `(error, fix)` pairs.
  - `rules_problems(rules: Rules) -> list[tuple[str, str]]`: scalar/semantic checks + target errors (no duplicates): total positive int; `1 <= min_turns <= max_turns`; `language` non-empty str; list fields contain non-empty strings; `canon_as_reality` bool; themes non-empty, unique names (case-insensitive), non-empty name/description, exactly one of `count` (int ≥ 0, not bool) / `percent` (number, `0 < p <= 100`).
- CLI: `rules show|set <key> <value>|list-set <key> [<item> ...]|theme-add <name> --description <text> (--count <n> | --percent <p>) [--lore <text>]|theme-edit <name> [--description <text>] [--lore <text>] (--count <n> | --percent <p>) [--lore <text>]|theme-remove <name>|targets`.
  - `show`: stdout is `json.dumps(rules.to_dict(), indent=2, ensure_ascii=False)`; exit 0 (defaults when missing); `RulesError` → stderr diagnosis, exit 1.
  - `set`: allowed scalar keys `replace_shipped`, `total_conversations`, `min_turns`, `max_turns`, `canon_as_reality`, `language`; unknown key → usage error exit 2; non-boolean/non-integer text → usage error exit 2; out-of-range (`total <= 0`, `min_turns < 1`, `max_turns < 1`, `max_turns < min_turns`, empty language) → `error:`/`fix:` stderr, exit 1; creates from defaults when missing; success prints `edcsc: <key> = <json value>`.
  - `list-set <key> [<item> ...]`: keys `tone`, `banned_words`, `lore_sources`; unknown key → usage error exit 2; blank items → refusal exit 1; replaces the list with the supplied items (no items clears it); creates from defaults when missing; success prints `edcsc: <key> = <json array>`. This is the required path for persisting tone, banned words and lore sources.
  - `theme-add`: argparse mutually exclusive required group (`--count` as int, `--percent` as float); name case-insensitive duplicate → refusal exit 1; count < 0 or percent <= 0 or > 100 or blank name/description → refusal exit 1; success prints `edcsc: added theme <name>`.
  - `theme-edit <name>`: options `--description`, `--lore`, and a mutually exclusive group `--count`/`--percent`; at least one of the four must be given (none → usage error exit 2); unknown name → refusal exit 1; updates in place preserving declaration order; `--count` sets count and clears percent, `--percent` sets percent and clears count; range validation as for `theme-add`; success prints `edcsc: edited theme <name>`.
  - `theme-remove`: unknown → refusal exit 1; success prints `edcsc: removed theme <name>`.
  - `targets`: prints `edcsc: <name>: <target> (count <n>|percent <p>)` per theme and `edcsc: total: <sum>/<total>`; if `rules_problems` non-empty prints each `error:`/`fix:` to stderr, exit 1; else exit 0.
  - `rules` with no subcommand → usage message stderr, exit 2.
- Asset `assets/rules-example.json` (neutral, key order as `SCHEMA_KEYS`, theme keys in `THEME_KEYS` order):
  ```json
  {
    "replace_shipped": true,
    "total_conversations": 10,
    "min_turns": 2,
    "max_turns": 6,
    "themes": [
      {
        "name": "example-traffic",
        "description": "Routine arrivals, departures and traffic-control exchanges.",
        "lore": "",
        "count": 4,
        "percent": null
      },
      {
        "name": "example-lore",
        "description": "Conversations grounded in a local plot or lore thread.",
        "lore": "",
        "count": null,
        "percent": 60
      }
    ],
    "tone": ["procedural, dry station traffic control"],
    "banned_words": [],
    "lore_sources": ["context/systems/"],
    "canon_as_reality": true,
    "language": "English"
  }
  ```

**Steps:**
- [ ] **Step 1: Write failing tests `tests/test_space_chatter/test_rules.py`** covering:
  - loader: missing → defaults (all fields); corrupt JSON → `RulesError` naming path; non-object top level; wrong field types (target_total str, themes not list, min_turns bool, theme count bool, percent str) → `RulesError`; unknown keys ignored and dropped on save; omitted theme optional fields default; `save_rules` key order, LF, no BOM, round-trip.
  - `rules-example.json`: keys equal `SCHEMA_KEYS` in order; each theme keys equal `THEME_KEYS`; `rules_problems(load_rules(asset)) == []`; `resolve_targets` → `{"example-traffic": 4, "example-lore": 6}`.
  - `resolve_targets`: counts only; percents only (`total 10`, 30/70 → 3/7; `total 10`, 33.3/33.3/33.4 → 3/3/4); largest-remainder order tie (`total 5`, two themes 50/50 → 3/2, first gets the extra? 5*0.5=2.5 each → floors 2,2 remainder 1 → tie broken by declaration order → first 3, second 2); mixed count + percent; errors: total None/0, empty themes, duplicate names, both amounts set, neither set, negative count, percent 0 and 101, fixed sum + percents short (10 with 4 + 50% → error mentions unallocated), over (10 with 8 + 50% → error), count-only sum != total.
  - `rules_problems`: min > max, min 0, empty language, blank list item, non-empty list ok; themes empty; error messages usable (contain key facts).
  - CLI (via `cli.main` + `clean_env` + monkeypatch `EDCSC_CONTENT_ROOT`): `rules show` on missing prints defaults JSON; `set` auto-creates + persists; `set replace_shipped maybe` exit 2 with empty stdout; `set total_conversations 0` exit 1 with error/fix stderr; `set max_turns 1` when min 2 → exit 1; `set language ""`? (arg empty string) → exit 1; `set themes x` unknown → exit 2; `list-set tone "dry" "clipped"` persists list and prints JSON array; `list-set tone` clears; `list-set banned_words ""` (blank item) exit 1; `list-set themes x` unknown exit 2; `theme-add` full flow + duplicate exit 1; bad count argparse exit 2 (catch `SystemExit` code 2); `theme-edit` changes description/lore only, switches count↔percent clearing the other, preserves theme order in `rules show`, unknown name exit 1, no options exit 2, both amount flags exit 2; `theme-remove` unknown exit 1; `targets` prints table and exits 0 for valid plan, 1 for incomplete plan; `rules` with no subcommand exit 2; corrupt rules file → `show` exit 1 stderr mentions path.
- [ ] **Step 2: Run** `& '<venv-python>' -m pytest tests/test_space_chatter/test_rules.py -q` → fails (module missing).
- [ ] **Step 3: Implement** `state/rules.py`, `assets/rules-example.json`, extend `cli.py`.
  - Helper `_parse_bool(text)`: `"true"/"false"` case-insensitive only, else usage error. `_parse_int` returns None on non-int (usage error) vs int for range checks.
  - `rules` parser: `rules_parser = subparsers.add_parser("rules", ...)`, nested subparsers `dest="rules_command"`; `set_defaults(func=_rules)`. `main` returns `args.func(args)`.
- [ ] **Step 4: Run** same test file; expect all pass. Then run `& '<venv-python>' -m pytest tests/test_space_chatter -q`.
- [ ] **Step 5: Commit:** `feat: space-chatter rules model and rules CLI`.

---

### Task 3: Format parser, token inventory, and manifest

**Files:**
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/validate/__init__.py`
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/validate/checks.py`
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/state/manifest.py`
- Create: `tests/test_space_chatter/test_parser.py`
- Create: `tests/test_space_chatter/test_manifest.py`

**Interfaces:**
- Produces (`edcsc.validate.checks`, part 1):
  - `@dataclass Finding`: `level: str` (`"error"`|`"warning"`), `code: str`, `message: str`.
  - Constants: `ALLOWED_SPEAKERS = ("ship1","ship2","ship3","ship4","stationname")`; `WIKI_TOKENS = ("cmdrname","cmdraddress","myshipname","fuellevels","starsystem","randomstarsystem","stationname","fcCaptain")`; `ALLOWED_CONDITIONS = ("not-station","not-planet","not-deep-space")`; `CANON_META_TERMS = ("Elite Dangerous","game","gamer","gaming","player","players","simulation","simulated","NPC","NPCs","respawn","gameplay","developer","developers")`.
  - `@dataclass BlockLine`: `line_number: int`, `speaker: str` (lowercased), `message: str` (text after speaker tag and leading conditions, stripped), `conditions: tuple[str, ...]`, `tokens: tuple[str, ...]` (lowercased names found in `message`), `raw: str` (stripped full line `[<speaker>] message`).
  - `@dataclass Block`: `index: int` (1-based), `start_line: int`, `end_line: int`, `lines: list[BlockLine]`, `attribution: dict | None` (`{"prompted_by","model","thinking_level"}` parsed from the two comment lines directly above `[example]`, else None), `raw_lines` property = `[line.raw for line in lines]`.
  - `@dataclass ParseResult`: `blocks: list[Block]`, `replace_lines: list[int]`, `findings: list[Finding]`.
  - `parse_space_chatter(text: str) -> ParseResult`.
  - `master_token_inventory(master_path: Path) -> tuple[set[str], bool]`: `(tokens, present)`; missing/unreadable → `(set(), False)`; present → lowercased `<name>` tokens from non-`<!--` lines after stripping one leading `[<...>]` speaker tag; `present` True even if the set is empty.
- Produces (`edcsc.state.manifest`):
  - `MANIFEST_VERSION = 1`; `ManifestError(Exception)`.
  - `@dataclass ManifestBlock`: `theme: str`, `fingerprint: str`.
  - `@dataclass Manifest`: `blocks: list[ManifestBlock]`, `version: int = 1`, `to_dict() -> dict` (`{"version": ..., "blocks": [{"theme": ..., "fingerprint": ...}]}`).
  - `block_fingerprint(lines: list[str]) -> str`: sha256 hexdigest of UTF-8 `"\n".join(line.strip() for line in lines)`.
  - `load_manifest(path: Path) -> Manifest | None`: missing → None; corrupt JSON, non-object, unsupported version, non-list blocks, invalid block entry/fingerprint (must be 64 hex chars) → `ManifestError` naming path; unknown keys ignored.
  - `save_manifest(path: Path, manifest: Manifest) -> None`: atomic, UTF-8 no BOM, indent 2, LF, trailing newline, key order version→blocks.

Parser rules (exact):
- Lines are `text.splitlines()` numbered 1-based. Blank lines and lines whose stripped form starts with `<!--` are ignored (comments never produce findings; emoji in comments is fine). `stripped == "REPLACE"`: inside a block → error `replace_in_block` `"REPLACE inside conversation block at line N"`; outside → append N to `replace_lines`.
- `stripped == "[example]"`: if a block is open → error `example_nested` `"nested [example] at line N (block opened at line M)"`, ignore the nested opener; else open a block. Attribution is read when the block opens: the two immediately preceding text lines (`lines[start_index-2]`, `lines[start_index-1]`) must start with `<!-- Prompted-By:` and `<!-- Authored-By:` in that order; parse `prompted_by` as text after the Prompted-By prefix stripped, and `model`/`thinking_level` via regex `^<!-- Authored-By: .*? \(([^()#]+)#([^()]+)\) using edcopilot-space-chatter@\S+\s*$`. Anything else → `attribution=None`.
- `stripped == "[\\example]"`: if no block open → error `example_stray` `"stray [\\example] at line N"`; else close it (record `end_line`), append to blocks (even if it had no lines; empty block also gets `block_empty` error `"conversation block opened at line N has no lines"`).
- EOF with an open block → error `example_unclosed` `"unclosed [example] opened at line N"`; still append the open block (with `end_line` = last line number) so counts/other checks can run.
- Outside a block, any other non-blank non-comment line → error `outside_block` `"unexpected line outside [example] block at line N: <stripped, max 60 chars>"`.
- Inside a block, a line must match `^\[<([A-Za-z0-9_]+)>\]\s*(.*)$` on the stripped form; else error `line_malformed` `"malformed conversation line at line N: expected [<speaker>] message"` and do not record it.
- Speaker check: `speaker.lower()` must be in `ALLOWED_SPEAKERS`; else error `speaker_unknown` `"unknown speaker <raw> at line N (allowed: ship1, ship2, ship3, ship4, stationname)"` (the line is still recorded and counted as a turn).
- Message parse: strip; while the text starts with `(` and contains `)`: take the inner text up to the first `)`; if `inner` is in `ALLOWED_CONDITIONS` append to conditions and strip that prefix; else emit error `condition_unknown` `"unknown condition (<inner>) at line N"` and still strip the prefix (prevents a cascade). A `(` without `)` stops the condition scan. Then message = remaining stripped text; if empty → error `message_empty` `"conversation line at line N has no message text"`. Tokens = `[m.lower() for m in re.findall(r"<([A-Za-z][A-Za-z0-9_]*)>", message)]`. Parentheticals later in the message (e.g. `(edited)`) are ordinary text, never conditions.
- `raw` = full stripped line (speaker tag + original message including conditions).

**Steps:**
- [ ] **Step 1: Write failing tests.**
  - `test_parser.py`: valid two-block file with REPLACE line 1, blanks and comments → 2 blocks with exact `start_line`/`end_line`, lines, speakers lowercase, message excludes conditions, conditions tuple, tokens tuple, `raw`, `replace_lines == [1]`, no findings; attribution parsed correctly from the two comments directly above; missing comments → `attribution is None`; wrong order / blank between comments and `[example]` → None; `[<StationName>]` accepted speaker lowercased; Mid-sentence `(edited)` not a condition; each structural error case asserts level error + code + message substring: `example_unclosed`, `example_nested`, `example_stray`, `outside_block`, `line_malformed`, `speaker_unknown`, `condition_unknown`, `message_empty`, `block_empty`, `replace_in_block`; unclosed block still appears in blocks; comment lines with emoji produce no findings; unknown speaker line still recorded/counted.
  - `test_manifest.py`: fingerprint is sha256 of stripped lines joined `\n` (assert exact value for `["[<ship1>] hi", "[<stationname>] o7"]`), strips surrounding whitespace, empty list allowed; save→load roundtrip; JSON key order, LF, no BOM; missing → None; corrupt cases (bad JSON, non-object, version 2, blocks not list, block missing theme, fingerprint not 64 hex, non-string) → `ManifestError` containing path; unknown keys ignored.
- [ ] **Step 2: Run** `& '<venv-python>' -m pytest tests/test_space_chatter/test_parser.py tests/test_space_chatter/test_manifest.py -q` → fails.
- [ ] **Step 3: Implement** `validate/checks.py` (parser + inventory only; `validate_content` comes in Task 4) and `state/manifest.py`.
- [ ] **Step 4: Run** same tests → pass; then `tests/test_space_chatter -q`.
- [ ] **Step 5: Commit:** `feat: space-chatter parser, token inventory and manifest`.

---

### Task 4: Validation engine and `validate` CLI

**Files:**
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/validate/checks.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/cli.py`
- Create: `tests/test_space_chatter/test_validate.py`

**Interfaces:**
- Consumes: Task 2 `Rules`, `rules_problems`, `resolve_targets`; Task 3 parser/manifest/inventory.
- Produces:
  - `validate_content(text: str, rules: Rules, *, master_tokens: set[str] | frozenset[str], master_present: bool, manifest: Manifest | None, live: bool = False) -> list[Finding]`.
  - CLI `validate [--live]` (handler `_validate`, `cmd_validate(argv)` usable from tests).

Validation checks (exact codes/levels):
- Always include parser findings from `parse_space_chatter(text)`.
- Rules: if `rules_problems(rules)` is non-empty add each as a `Finding("error", "rules", f"{error}")`; checks that need invalid data are skipped (`count_total` skipped when total is None; theme target comparison skipped when target resolution has errors; turn checks skipped when min/max are invalid).
- `REPLACE` (using `parse.replace_lines`): if `rules.replace_shipped`: line 1 must be in `replace_lines` else error `replace_missing` `"first line must be REPLACE when replace_shipped is true"`; any replace line other than 1 → error `replace_misplaced` `"REPLACE line at line N is not line 1"`. If not `replace_shipped`: each replace line → error `replace_unexpected` `"REPLACE line at line N but rules.replace_shipped is false"`.
- Tokens: inventory lowercased = `WIKI_TOKENS` ∪ `master_tokens` (lowercased). If not `master_present`: add ONE warning `master_missing` `"master file not found; token validation is limited to the wiki token list"`; unknown tokens become warnings code `token_unknown` `"unknown token <name> at line N"`. If `master_present`: unknown tokens are errors code `token_unknown` `"unknown token <name> at line N (not a wiki or master-file token)"`.
- Turns: per block, `len(block.lines)` < `min_turns` → error `turns_min` `"conversation N has X line(s), below min_turns Y"`; > `max_turns` → error `turns_max` `"conversation N has X line(s), above max_turns Y"`.
- Total: if total is a positive int and `len(blocks) != total` → error `count_total` `"file has X conversation(s), rules.total_conversations is Y"`.
- Banned words: for each non-empty `rules.banned_words` term, case-insensitive word-boundary match `(?<!\w)` + escaped term + `(?!\w)` against each line's `message`; hit → error `banned_word` `"banned word \"<term>\" at line N"`. When `rules.canon_as_reality` is true, same over `CANON_META_TERMS` → error `canon_meta` `"canon meta-term \"<term>\" at line N (canon must be treated as reality)"`.
- ASCII: every non-comment, non-blank line (including REPLACE and dialogue lines) must consist of `0x20–0x7E`; first bad char → error `ascii` `"non-ASCII or control character U+XXXX at line N"`. Comment lines (stripped starts `<!--`) are exempt.
- Duplicates: normalise a block as `"\n".join(f"{l.speaker}|{' '.join(l.message.lower().split())}" for l in block.lines)`; first occurrence recorded, later duplicates → error `duplicate` `"conversation N duplicates conversation M"`.
- Attribution: block with `attribution is None` → warning `attribution_missing` `"conversation N (line L) has no attribution comment pair directly above [example]"`.
- Manifest/theme:
  - `manifest is None`: if `live` → warning `manifest_missing` `"manifest not available; theme distribution not checked"`; else error `manifest_missing` `"manifest is missing; run write to regenerate it"`. Skip further manifest checks.
  - `manifest` present: block count mismatch → error `manifest_blocks` `"manifest has X block(s), file has Y conversation(s)"`; for each common index, fingerprint mismatch → error `manifest_fingerprint` `"manifest is out of sync at conversation N (line L); run write or rewrite"`; each manifest theme not in rules theme names → error `manifest_theme` `"manifest theme \"<name>\" is not in the rules themes"`; when target resolution has no errors: per rule theme compare count of manifest blocks with that theme to target → error `theme_count` `"theme \"<name>\" has X conversation(s), target is T"`.
- CLI `_validate`:
  - target = `config.custom_file_path(env)` when `--live` else `config.family_file_path(env)`; read with `utf-8-sig`; missing file → `text = ""`; `UnicodeDecodeError` → finding error code `encoding` `"<path> is not valid UTF-8: <exc>"` and skip parsing.
  - `load_rules` `RulesError` → print `edcsc: <exc>` to stderr after accumulated findings, exit 1.
  - master inventory from `config.master_file_path(env)`.
  - manifest: `load_manifest(config.manifest_file_path(env))`; `ManifestError` → add error code `manifest_invalid` `"<exc>"` and treat as None.
  - findings = `validate_content(...)`; print `f"{f.level}: {f.message}"` per finding to stderr; stdout empty; return 1 if any level == `"error"` else 0.

**Steps:**
- [ ] **Step 1: Write failing tests `test_validate.py`.** Use small builders: `rules(total=1, min_turns=2, max_turns=3, themes=[Theme("a","desc",count=1)], replace_shipped=False)`; block text with attribution comments; `manifest` from `block_fingerprint`. Cover:
  - clean generated file (REPLACE matching, one theme, attribution present, wiki token `<cmdrname>`, condition `(not-station)`) → no errors and no warnings.
  - REPLACE: replace_shipped True with line1 REPLACE ok; missing → `replace_missing`; REPLACE at line 2 (after comment) → `replace_missing` + `replace_misplaced`; extra REPLACE later → `replace_misplaced`; replace_shipped False with REPLACE → `replace_unexpected`; BOM stripped by CLI read still treats REPLACE as line 1; `REPLACE` inside block → parser `replace_in_block`.
  - turns min/max errors; total mismatch; min/max invalid skips turn checks without crashing.
  - tokens: wiki token ok; master token (`<callsign>`, master_tokens={"callsign"}) ok; unknown token error when master present; master_present False → `master_missing` warning + unknown token warning (no errors).
  - banned words: `banned_words=["ass"]`: "class" ok, "you ass" error; case-insensitive; phrase match; canon meta terms: "the game" error when canon true, no error when canon false; "Elite Dangerous" error; word-boundary ("gamekeeper" not flagged).
  - ascii: emoji in dialogue error; emoji in comment ok; tab error.
  - duplicates: two identical blocks → `duplicate`; whitespace/case normalization catches; different blocks fine.
  - attribution: block without pair → `attribution_missing` warning (not error); wrong pair order → warning.
  - manifest: synced pass; count mismatch → `manifest_blocks`; edited block → `manifest_fingerprint`; unknown theme → `manifest_theme`; wrong count → `theme_count`; manifest None generated → error `manifest_missing`; manifest None live → warning only.
  - unconfigured rules (defaults, total None) → error `rules` finding present, no crash.
  - CLI: valid generated file exit 0, stdout `""`; error findings printed `error: ...` stderr exit 1; `--live` reads the live path; missing generated file exit 1 with findings; corrupt rules file exit 1 with `edcsc:` line; corrupt manifest exit 1 with `manifest_invalid`; BOM-prefixed file accepted (no encoding error).
- [ ] **Step 2: Run** `& '<venv-python>' -m pytest tests/test_space_chatter/test_validate.py -q` → fails.
- [ ] **Step 3: Implement** `validate_content` and the `validate` CLI command/parser (`--live` flag).
- [ ] **Step 4: Run** same tests → pass; then `tests/test_space_chatter -q`.
- [ ] **Step 5: Commit:** `feat: space-chatter validation engine and validate command`.

---

### Task 5: Writer, content reader, README asset, and `write`/`content` CLI

**Files:**
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/write/__init__.py`
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/write/writer.py`
- Create: `skills/edcopilot-space-chatter/assets/generated-readme.md` (new shared template bytes; the two sibling copies are updated to match in Task 9)
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/cli.py`
- Create: `tests/test_space_chatter/test_writer.py`
- Create: `tests/test_space_chatter/test_content.py`

**Interfaces:**
- Consumes: config, rules, manifest, parser validation.
- Produces (`edcsc.write.writer`):
  - `class PayloadError(Exception)` with `.errors: list[tuple[str, str]]`.
  - `class ContentError(Exception)` with `.findings: list[Finding]`.
  - `@dataclass WriteResult`: `file_path: Path`, `manifest_path: Path`, `blocks_written: int`, `replace_shipped: bool`, `themes: dict[str, int]`.
  - `@dataclass ReadBlock`: `theme: str | None`, `lines: list[str]`, `provenance: dict | None`.
  - `@dataclass ContentResult`: `present: bool`, `family_path: Path`, `replace_shipped: bool | None`, `blocks: list[ReadBlock]`, `themes: dict[str, int]`, `manifest_synced: bool`.
  - `@dataclass PushResult` (Task 6) — not this task.
  - `validate_payload(payload) -> list[tuple[str, str]]`: payload must be a dict with `blocks` list; each block dict with non-empty string `theme`, non-empty list `lines` of non-empty strings (after strip); optional provenance objects (top-level and/or per-block) each a dict with non-empty string `model` and `thinking_level` and optional string `prompted_by`; every block must have effective provenance (own or top-level); unknown keys ignored; aggregate all errors with fix hints.
  - `render_family(blocks: list[dict], *, replace_shipped: bool, newline: str, default_prompted_by: str | None) -> str`: pure renderer used by `write_content` and tests. Wait `blocks` here = list of `{"theme","lines","provenance"}`? Make signature `render_family(blocks: list[dict], *, replace_shipped: bool, newline: str, default_prompted_by: str | None) -> str` where each block has effective `"lines"` and `"provenance"` (resolved). Simpler for plan: `render_family(blocks: list[dict], replace_shipped: bool, newline: str, default_prompted_by: str | None = None) -> str`.
  - `write_content(payload: dict, *, family_path: Path, manifest_path: Path, rules: Rules, master_tokens: set[str], master_present: bool, default_prompted_by: str | None) -> WriteResult`.
  - `read_content(family_path: Path, manifest_path: Path) -> ContentResult`.
  - `refresh_generated_readme(readme_path: Path) -> None`: copies the skill asset `assets/generated-readme.md` byte-for-byte (path `Path(__file__).resolve().parents[3] / "assets" / "generated-readme.md"`), creating parents.
- Rendering exact:
  - Each payload line is stripped; the block is rendered:
    ```
    <!-- Prompted-By: <value>
    <!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-space-chatter@1.0.0
    [example]
    <line 1>
    <line 2>
    [\example]
    ```
  - `REPLACE` (when `replace_shipped`) is line 1, immediately followed by the first block's comment pair (no blank line between REPLACE and comment). Blocks are separated by exactly one blank line. The file ends with exactly one trailing newline and no trailing blank line. Comment fields use edcph's `_marker_field` semantics (CR/LF → space, strip, blank → `unknown`); `prompted_by` falls back to `default_prompted_by` then `unknown`; emoji is emitted as real UTF-8 🤖.
  - Newline: existing family's dominant newline (`\r\n` if crlf count ≥ lf-only count; `\n` otherwise), else `os.linesep` for a new file. UTF-8 no BOM.
  - Manifest built from the rendered block lines: `Manifest(blocks=[ManifestBlock(theme, block_fingerprint(rendered_lines)), ...])`, saved to `manifest_path`.
  - Validation: render with `"\n"`, build manifest, call `validate_content(text, rules, master_tokens=master_tokens, master_present=master_present, manifest=manifest, live=False)`; any error finding → `PayloadError` with each error as `(message, "fix the conversation content or rules so this finding clears")`; rules problems likewise raise `PayloadError` before rendering. Nothing is written on refusal.
  - Writes family atomically (temp sibling + `os.replace`) and manifest via `save_manifest`; returns `WriteResult` with theme counts from the payload.
- `read_content`: missing family → `present=False, replace_shipped=None, blocks=[], themes={}, manifest_synced=False`; parse errors → raise `ContentError(parse.findings)`; manifest load error or count/fingerprint mismatch → `manifest_synced=False`, each block `theme=None`, `themes={}`; synced → themes from manifest and `themes` counts; `replace_shipped = 1 in parse.replace_lines`; block `lines` = `block.raw_lines`; `provenance = block.attribution`.
- CLI:
  - `write --payload <file|->`: read payload (utf-8-sig; `-` = stdin); unreadable/non-JSON → `error:`/`fix:` stderr exit 1; load rules (`RulesError` → `error:` stderr exit 1); master inventory; `write_content(...)` (`PayloadError` → each `error:`/`fix:` exit 1; OSError/UnicodeDecodeError → error/fix exit 1); `refresh_generated_readme(config.generated_readme_path(env))` (OSError → error/fix exit 1); stdout `edcsc: wrote <N> conversation(s) across <T> theme(s); file: <family>; manifest: <manifest>`; exit 0.
  - `content`: print JSON (indent 2, ensure_ascii=False) of `{"present", "family_path", "replace_shipped", "blocks":[{"theme","lines","provenance"}], "themes", "manifest_synced"}`; `family_path` as str; missing family exit 0 with `present: false`; `ContentError` → print findings as `error: ...` stderr, exit 1.

**Steps:**
- [ ] **Step 1: Write failing tests.**
  - `test_writer.py`:
    - `validate_payload` error cases (not object, missing blocks, bad block, empty lines, missing effective provenance, non-string model, unknown keys ok) and valid minimal payload.
    - `render_family` exact output for append and replace modes: comment lines byte-exact, `[example]`/`[\example]`, single blank line between blocks, no trailing blank, REPLACE line 1, emoji present as `\U0001F916`.
    - `write_content` happy path: writes family + manifest; return fields; manifest entries theme+fingerprint matching `block_fingerprint` of rendered lines; UTF-8 no BOM; strips leading/trailing whitespace from payload lines; existing CRLF file keeps CRLF; new file uses `os.linesep`.
    - refusal cases (PayloadError, nothing written): rules not configured/empty themes, theme count mismatch (under AND over target), total mismatch (under AND over), turn out of bounds, unknown theme, banned word, unknown token, duplicate blocks, missing `REPLACE` mismatch; each error pair has non-empty fix.
    - provenance edges: per-block provenance overrides top-level; no top-level but every block has provenance; `prompted_by` with `\r\n` becomes spaces; blank `prompted_by` and None fallback → `unknown`; default_prompted_by used; model/thinking preserved verbatim.
    - top-up composition test: write two blocks; `read_content`; append a third block with new provenance; `write_content` again; first two blocks keep original comments/provenance; manifest has 3 themes correct.
    - idempotence: same payload written twice → identical family bytes and manifest bytes.
    - `refresh_generated_readme` copies asset bytes; creates parent dirs.
    - CLI `write`: happy path output line + files created + README refreshed; invalid payload exit 1 printing `error:` and `fix:` and no family written; corrupt rules exit 1; bad JSON payload exit 1; stdin `--payload -` works.
  - `test_content.py`:
    - missing family → `present False`, exit 0 JSON; roundtrip with `write_content` → blocks `theme`, `lines` (speaker lines only), `provenance`, `themes`, `manifest_synced True`, `replace_shipped`; manifest deleted → `manifest_synced False`, theme None; edited family line → unsynced; parse-broken family → `ContentError` and CLI exit 1 with stderr findings; BOM file read fine.
- [ ] **Step 2: Run** `& '<venv-python>' -m pytest tests/test_space_chatter/test_writer.py tests/test_space_chatter/test_content.py -q` → fails.
- [ ] **Step 3: Implement** `write/writer.py`, the shared-template asset (the full new template text from the spec's repo integration intent — include the three family rows and the `edcsc.py push` instructions, neutral, no first-person voice), and `cli.py` `write`/`content` commands.
- [ ] **Step 4: Run** same tests → pass; then `tests/test_space_chatter -q`.
- [ ] **Step 5: Commit:** `feat: space-chatter writer, content reader and write/content commands`.

---

### Task 6: Push with validation gate and backups, `push` CLI

**Files:**
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/write/writer.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/cli.py`
- Create: `tests/test_space_chatter/test_push.py`

**Interfaces:**
- Produces:
  - `@dataclass PushResult`: `file_path: Path`, `backup_path: Path | None`, `bytes_written: int`.
  - `_utc_stamp() -> str` returns UTC `YYYYMMDDTHHMMSS` (tests monkeypatch this to force collisions).
  - `push_family(family_path: Path, live_path: Path, backup_dir: Path) -> PushResult`: raises `FileNotFoundError` if family missing; reads family bytes; if live exists, writes exact original live bytes (including BOM) to `<backup_dir>/backups/EDCoPilot.SpaceChatter.Custom.<stamp>.txt` (collision suffix `-1`, `-2`, …); writes family bytes verbatim to `live_path` atomically (temp sibling + `os.replace`, parents created); no newline/BOM changes.
  - CLI `push`: refuses (exit 1, error/fix stderr) when: family file missing (`error: generated family file not found: <path>`, fix mentions `write`); corrupt rules (`error: <RulesError>`); family not UTF-8; manifest corrupt; `validate_content(... live=False)` produces any error finding (print findings then `error: refusing to push: the generated family file does not validate` + fix). On success calls `push_family`; OSError → error/fix exit 1; prints `edcsc: pushed <N> conversation(s); backup: <backup_path>` or `edcsc: pushed <N> conversation(s); no previous live file to back up` (N = parsed conversation count). Writes nothing to live and creates no backup when refused.

**Steps:**
- [ ] **Step 1: Write failing tests `test_push.py`:**
  - `push_family` happy path: live created with exact family bytes; `backup_path is None`; `bytes_written` equals family size.
  - existing live → backup contains exact original bytes (test BOM-prefixed input and CRLF), backup path matches regex `backups[\\/]EDCoPilot\.SpaceChatter\.Custom\.\d{8}T\d{6}\.txt`; live now equals family bytes.
  - collision: monkeypatch `writer._utc_stamp` to a fixed stamp, push twice with different family content → second backup suffix `-1`, neither overwritten.
  - missing family → `FileNotFoundError`.
  - CLI push: valid generated file → exit 0, stdout line, live == family, backup exists if prior live; invalid family (e.g. wrong count, unknown token, missing manifest) → exit 1, stderr findings + refusal, live file and backups directory unchanged (no backup created); missing family → exit 1; corrupt rules → exit 1; corrupt manifest → exit 1; warnings-only file (attribution missing) still pushes; second push backs up the previous live.
  - preserving environment: set `EDCSC_STATE_DIR` to tmp state so backups hermetic; default state dir test maybe covered in config task.
- [ ] **Step 2: Run** `& '<venv-python>' -m pytest tests/test_space_chatter/test_push.py -q` → fails.
- [ ] **Step 3: Implement** `push_family` + `_backup` + `_utc_stamp` in writer, `_push`/`cmd_push` and parser registration in cli.
- [ ] **Step 4: Run** same tests → pass; then `tests/test_space_chatter -q`.
- [ ] **Step 5: Commit:** `feat: space-chatter push with backups and validation gate`.

---

### Task 7: Doctor, status, complete CLI surface, and end-to-end flow

**Files:**
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/cli.py`
- Create: `tests/test_space_chatter/test_doctor.py`
- Create: `tests/test_space_chatter/test_status.py`
- Create: `tests/test_space_chatter/test_end_to_end.py`

**Interfaces:**
- Produces:
  - `doctor` handler: lines `OK   <label>: <detail>` / `FAIL <label>: <detail>` with `     fix: <hint>` under FAIL, bare `WARN <label>: <detail>`; checks:
    - `python`: `(major, minor) >= (3, 14)` detail `Python <version> (3.14 or newer required)`.
    - `content root`: `probe_writable`; detail `<path> (source: <content_root_source>)`; FAIL fix mentions `EDCSC_CONTENT_ROOT` and content repo.
    - `edcopilot root`: directory exists; detail `<path> (source: <edcopilot_root_source>)`; FAIL fix mentions env vars / config.
    - `custom files folder`: `<root>/User custom files` dir exists; FAIL fix.
    - `master file`: exists → OK else WARN `master file: not found - <path> (token validation limited to wiki tokens)`.
    - `rules file`: missing → WARN `rules file: not found - <path>`; corrupt → FAIL with `fix:`; valid → OK.
    - `generated file`: family exists → OK else WARN.
    - `manifest`: missing → WARN; corrupt → FAIL; valid → OK.
    - exit 1 if any FAIL else 0.
  - `status` handler: exit 0 in every state; prints:
    - `content root: <path>`
    - `edcopilot root: <path>`
    - `rules: not configured (<path>)` | `rules: invalid (<path>): <first error>` | `rules: configured (<N> conversation(s), <M> theme(s), replace_shipped=<true|false>, turns <min>-<max>)`
    - `generated: missing` | `generated: invalid (<first error>)` | `generated: <N> conversation(s), manifest <synced|unsynced>, REPLACE <present|absent>`
    - `live: missing` | `live: identical to generated` | `live: differs from generated` (if generated missing and live present → `differs from generated`).
  - Complete CLI parser: commands `doctor`, `rules` (show/set/theme-add/theme-remove/targets), `validate`, `content`, `write`, `push`, `status`, `version`; no command → help, 0; unknown command → argparse exit 2.
- E2E test (hermetic, via `cli.main`): tmp content root + EDCoPilot root with `working/EDCoPilot.SpaceChatter.txt` containing a line with `<callsign>` and `User custom files/` dir; sequence: doctor 0 → rules set replace_shipped true, total_conversations 3, min_turns 2, max_turns 3, theme-add routine --description ... --percent 100, targets 0 → write payload (3 blocks × 2 lines, `<cmdrname>`, `<callsign>`, `<stationname>`, attribution/provenance) 0 → validate 0 → content JSON has 3 blocks/themes synced → push 0 (live equals family bytes, no backup) → modify payload, write, validate, push → backup exists with previous live bytes → `status` mentions configured/synced/differs-or-identical appropriately.

**Steps:**
- [ ] **Step 1: Write failing tests** (`test_doctor.py`, `test_status.py`, `test_end_to_end.py`) covering the bullet lists above.
  - doctor tests: healthy env → exit 0 with `OK   python:`, `OK   content root: <path> (source: EDCSC_CONTENT_ROOT)`, `OK   edcopilot root: <path> (source: EDCSC_EDCOPILOT_ROOT)`, `OK   custom files folder:`, WARN master/rules/generated/manifest lines do not flip exit code; missing edcopilot root → exit 1 FAIL + indented fix; missing content root → FAIL + fix; corrupt rules → FAIL; corrupt manifest → FAIL; source labels default/config as applicable.
  - status tests: empty env → exit 0, lines `rules: not configured`, `generated: missing`, `live: missing`; configured + written + pushed → configured line fields, `manifest synced`, `REPLACE present/absent`, `live: identical to generated`; edit live → `live: differs from generated`; corrupt rules → still exit 0 with `rules: invalid`.
  - e2e test as above (use `capsys.readouterr()` between calls to read output), including a `rules list-set tone "dry traffic control"` call and (after a write) a `status` check; after the second push, `status` reports `live: identical to generated`.
- [ ] **Step 2: Run** `& '<venv-python>' -m pytest tests/test_space_chatter/test_doctor.py tests/test_space_chatter/test_status.py tests/test_space_chatter/test_end_to_end.py -q` → fails.
- [ ] **Step 3: Implement** doctor/status handlers and parser entries; adjust `main` if needed.
- [ ] **Step 4: Run** tests → pass; then full `tests/test_space_chatter -q`; also smoke `& '<venv-python>' skills/edcopilot-space-chatter/scripts/edcsc.py --help` and `version`.
- [ ] **Step 5: Commit:** `feat: space-chatter doctor, status and end-to-end flow`.

---

### Task 8: Skill prose — `SKILL.md`, references, reviewer prompt, structural tests

**Files:**
- Create: `skills/edcopilot-space-chatter/SKILL.md`
- Create: `skills/edcopilot-space-chatter/references/format.md`
- Create: `skills/edcopilot-space-chatter/references/workflow.md`
- Create: `skills/edcopilot-space-chatter/references/interview.md`
- Create: `skills/edcopilot-space-chatter/references/writing-brief.md`
- Create: `skills/edcopilot-space-chatter/references/review.md`
- Create: `skills/edcopilot-space-chatter/references/lore-sources.md`
- Create: `skills/edcopilot-space-chatter/assets/reviewer-prompt.md`
- Create: `tests/test_space_chatter/test_skill_md.py`
- Create: `tests/test_space_chatter/test_references.py`
- Create: `tests/test_space_chatter/test_assets.py`

**Interfaces:**
- Consumes: the completed CLI surface (tasks 1–7) and spec text.
- Produces: agent-facing docs; structural tests pin them (see below).

Required SKILL.md shape:
- Frontmatter: `name: edcopilot-space-chatter`; description containing the activation keywords `space chatter`, `edcopilot`, `elite dangerous`, `conversation`, `station`, `custom`, `update`, `replace`, `theme`, `review` (lowercased check); `license: GPL-3.0`; `compatibility: Requires Windows (EDCoPilot), Python 3.14+`; `metadata.version: "1.0.0"`.
- Body < 500 lines; `## ` headings exactly in order: `Setup`, `Process`, `Resume rule`, `Interview`, `Preview gate`, `Independent review`, `Write and push`, `Commit conventions`, `Human gates`, `References`.
- Process: numbered steps (1–10) naming all commands: `edcsc.py doctor`, `edcsc.py status`, `edcsc.py rules show`, `edcsc.py rules set`, `edcsc.py rules list-set`, `edcsc.py rules theme-add`, `edcsc.py rules theme-edit`, `edcsc.py rules theme-remove`, `edcsc.py rules targets`, `edcsc.py content`, `edcsc.py write`, `edcsc.py validate`, `edcsc.py push`. Steps: resume/doctor → interview → rules → preview gate → compose (top-up default or rewrite) → write → validate → independent review loop → review gate and push → commit + restart/test. Mention EDCoPilot must be closed for push and restarted afterwards; closing/restarting is the user's action. State the top-up preconditions: read `content` first; never trim; if existing content exceeds a target or uses a theme removed from the rules, stop and ask the human to choose full rewrite or adjusted rules targets/themes.
- References section table links all six `references/*.md` files and the assets (`assets/reviewer-prompt.md`, `assets/rules-example.json`, `assets/generated-readme.md`).

Reference contents (contract asserted by tests):
- `format.md`: domain format from the spec; `[example]`/`[\example]`; `[<ship1>]`–`[<ship4>]`, `[<stationname>]`; the 8 wiki tokens plus master-file token note (names `<callsign>`, `<othercallsign>`, `<flightnum>`, `<localdestination>`, `<mycallsign>`, `<shipcorporation>`); conditions; `REPLACE` first-line rule; two-line attribution pair; comments safe in live file; ASCII/UTF-8; canon meta-term list verbatim; master file read-only quirks (`[\example] (edited)` and `[<\example>]` exist in shipped sample); validation codes summary.
- `workflow.md`: env table (`EDCSC_EDCOPILOT_ROOT` → `EDCG_EDCOPILOT_ROOT` → config `edcopilot-customization-generator.toml` `[roots] edcopilot` → `C:/EDCoPilot`; `EDCSC_CONTENT_ROOT` → `EDCG_CONTENT_DEFINITIONS_ROOT` → cwd; `EDCSC_STATE_DIR` → custom files folder); paths (`context/space-chatter/edcopilot-space-chatter.rules.json`, `...manifest.json`, `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`); command/exit-code table; payload shape; write/push/backup semantics (`<state_dir>/backups/EDCoPilot.SpaceChatter.Custom.<YYYYMMDDTHHMMSS>.txt`); newline/BOM/ASCII rules; EDCoPilot closed for push + restart after; git flow: agent commits `context/space-chatter/*`, `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`, `generated/README.md` in the content repo with a conventional subject (`feat: space chatter — <summary>` / `fix: space chatter — <summary>`) and the trailer `Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`; scripts never touch git; never commit the live EDCoPilot file.
- `interview.md`: exactly these four `## PHASE` headings in order: `## PHASE 1: MODE & UPDATE`, `## PHASE 2: CONTENT PLAN`, `## PHASE 3: VOICE, TONE & LORE RULES`, `## PHASE 4: PREVIEW`; one phase at a time, wait for answers, pre-fill from `rules show`; Phase 1 asks append-to-shipped vs replace-shipped (`replace_shipped`, `REPLACE` first line) and top-up (default, never trim) vs full rewrite, including the top-up preconditions (over-target or removed theme → ask rewrite vs adjust rules); Phase 2 asks total conversations, min/max turns, themes with description/lore and count or percent, saved with `rules set`/`theme-add`/`theme-edit`/`theme-remove` and checked with `rules targets`; Phase 3 asks tone, banned words, lore sources, canon-as-reality (default yes, treat Elite Dangerous canon as literal reality, never a game or simulation), language, persisted with `rules list-set`; Phase 4 shows 1–2 sample conversations per major theme for approval before full generation and does not proceed until approved. Include the "never invent lore facts; ask" note.
- `writing-brief.md`: "make sense" checklist (each reply responds to the previous line; no non-sequiturs; complete exchange with a natural close; clear speaker purpose; station control sounds like traffic control; ships are distinct operators; token substitution fitness — read every line aloud with plausible values; theme and lore fidelity; canon as reality, no fourth wall / game / player / simulation words; tone and banned words; variety and no repeated jokes; ASCII; turn bounds) plus explicit good and bad example conversations.
- `review.md`: independent reviewer step: dispatch a fresh reviewer subagent (fresh context) using `assets/reviewer-prompt.md`; inputs rules file, generated family file, `references/format.md`, `references/writing-brief.md`; checklist covers mechanical rule compliance + judgement (makes sense, characterisation, lore accuracy, token fitness, duplication, tone, canon-as-reality); findings format severity Critical/Important/Minor with conversation + line numbers and a suggested fix; verdict `PASS` or `CHANGES REQUIRED`; fix all Critical/Important, re-run `edcsc.py validate`, re-review; max 3 review rounds then present unresolved findings to the human; fallback with no subagent tool: a fresh session or an explicit checklist pass, never silent self-approval.
- `lore-sources.md`: local context repo (`context/systems/*.md`, `context/systems/all.rules.toml`, `context/space-chatter/` notes, existing conversation content), the player's play history, stable Elite Dangerous canon; rule not to invent specific names/dates/events; Galnet/news-driven chatter is out of scope (a separate future skill).
- `assets/reviewer-prompt.md`: a fill-in template with placeholders (rules path, generated file path, references paths) instructing the reviewer to read those files, evaluate every conversation against the checklist, output per-finding severity/block/line/issue/fix and end with `Verdict: PASS` or `Verdict: CHANGES REQUIRED`; must mention "makes sense", "canon as reality", and "token".

Structural tests:
- `test_skill_md.py`: frontmatter fields; name matches folder; description keywords; license/compatibility exact; `metadata.version == edcsc.__version__ == "1.0.0"`; body < 500 lines; headings exact order; every `references/*.md` link exists; linked set == on-disk references set == the six names; documented `edcsc.py` commands are all registered (parse parser choices, including `rules` subcommands) and every registered command except `version` is documented in SKILL.md or references; Process has 10 numbered steps; no identity strings (`skyrunner`, `ii42`) anywhere in the skill folder.
- `test_references.py`: the per-file contract phrases above; every relative markdown link in references resolves; each reference links to at least one other reference; the four interview phase headings in order; checklist phrases in review.md; canon-as-reality and Galnet-out-of-scope phrases in lore-sources/writing-brief.
- `test_assets.py`: `assets/rules-example.json`, `assets/generated-readme.md`, `assets/reviewer-prompt.md` exist and non-empty; no identity strings in any skill file (walk the skill folder); reviewer prompt contains the required verdict strings and "makes sense"; no first-person voice in rules-example.

**Steps:**
- [ ] **Step 1: Write failing structural tests** (`test_skill_md.py`, `test_references.py`, `test_assets.py`) per contract; include assertions that `rules list-set`, `rules theme-edit`, "never trim" and the over-target/removed-theme stop rule appear in the docs.
- [ ] **Step 2: Run** `& '<venv-python>' -m pytest tests/test_space_chatter/test_skill_md.py tests/test_space_chatter/test_references.py tests/test_space_chatter/test_assets.py -q` → fails (missing files).
- [ ] **Step 3: Write** `SKILL.md`, the six references, and `assets/reviewer-prompt.md`. Follow the repo's writing style: imperative, explain why, no process jargon, SKILL.md lean with pointers into references.
- [ ] **Step 4: Run** tests → pass; run full `tests/test_space_chatter -q`.
- [ ] **Step 5: Commit:** `docs: space-chatter skill instructions and references`.

---

### Task 9: Shared `generated/README.md` template, sibling tests, root docs, CI

**Files:**
- Modify: `skills/edcopilot-system-content/assets/generated-readme.md` (replace with the new template bytes from Task 5's `skills/edcopilot-space-chatter/assets/generated-readme.md`)
- Modify: `skills/edcopilot-canned-phrases/assets/generated-readme.md` (same bytes)
- Modify: `tests/test_assets/test_generated_readme.py`
- Modify: `README.md`
- Modify: `.github/workflows/ci.yml`
- Modify: `docs/backlog.md` (item 19)

**Interfaces:**
- Consumes: `skills/edcopilot-space-chatter/assets/generated-readme.md` (Task 5).
- Produces: all three templates byte-identical; tests pinned.

New template content requirements (same file in all three skills):
- Title `# generated/ — deployed artifacts`; explains all skills ship the same template and rewrite it byte-identically.
- `context/` list mentions `context/systems/`, `context/npc-phrases/`, and `context/space-chatter/`.
- family → destination table rows for `NPC-Phrases.txt` (edcph), `System-Colonization.txt` (edcg), `Station-Chatter.txt` (edcsc) → `EDCoPilot.SpaceChatter.Custom.txt`.
- deploying section: `edcph.py push`, `edcg.py push --system "<name>"`, `edcsc.py push` (whole custom file replace after backup), manual copy instructions, close EDCoPilot before + restart after.
- what push does not touch: `@RandomShipName` sentence preserved; note space-chatter live file is owned by its skill and replaced whole, hand edits belong in the content repo.
- Neutral: no identity strings (`ii-?42|skyrunner`), no first-person `\bI\b|\bmy\b|\bI'm\b`.

Tests update in `tests/test_assets/test_generated_readme.py`:
- add `EDCSC_SCRIPTS` to `sys.path`; import `edcsc.write.writer.refresh_generated_readme as edcsc_refresh`.
- `test_readme_assets_are_identical` compares all three assets byte-for-byte.
- `test_readme_documents_mapping_and_push` additionally asserts `Station-Chatter.txt`, `EDCoPilot.SpaceChatter.Custom.txt`, `edcsc.py push`, `context/space-chatter/`.
- `test_readme_is_idempotent_across_skills`: after the edcph write, call `edcsc_refresh(content / "generated" / "README.md")` and assert bytes still equal `first`; README never perturbs family files.
- keep identity/first-person guard test (applies to the shared bytes; optionally check all three assets too).
- all existing assertions stay (four required substrings, init commit, empty-root create, etc.).

Root docs/CI:
- `README.md`: add `### edcopilot-space-chatter` section with description and 3–4 "Use when" examples (space chatter conversations, station traffic, replace/top up, review generated chatter); update the "Both skills author into…" paragraph to cover the three skills and the space-chatter destination; add `edcopilot-space-chatter/` to the skill structure tree; note it is stdlib-only like canned-phrases.
- `.github/workflows/ci.yml`: add smoke lines `python skills/edcopilot-space-chatter/scripts/edcsc.py version` and `python skills/edcopilot-space-chatter/scripts/edcsc.py --help`.
- `docs/backlog.md` item 19: add a short "Resolved (partially), 2026-12-25" note that `edcopilot-space-chatter` arrived for static station Space Chatter (stdlib-only, self-contained), chit-chat remains planned, and Galnet-news chatter is planned as a separate self-contained skill (human decision 2026-12-25).

**Steps:**
- [ ] **Step 1: Update the two sibling templates** by copying the three-skill template bytes: `Copy-Item skills/edcopilot-space-chatter/assets/generated-readme.md skills/edcopilot-system-content/assets/generated-readme.md -Force` and same for `edcopilot-canned-phrases`; verify with `Get-FileHash` all three equal. Update `tests/test_assets/test_generated_readme.py` as specified.
- [ ] **Step 2: Update** `README.md`, `.github/workflows/ci.yml`, `docs/backlog.md` as specified.
- [ ] **Step 3: Run** `& '<venv-python>' -m pytest tests/test_assets tests/test_skill tests/test_version_alignment.py -q` → pass (existing sibling skill tests unchanged and green). Then run `& '<venv-python>' -m pytest -q -m "not integration"` (full hermetic suite; ~4–5 minutes) → all pass.
- [ ] **Step 4: Grep** `tests/` for `generated/README` expectations to confirm no other test asserts the changed template text; fix any that does.
- [ ] **Step 5: Commit:** `docs: add space chatter to shared generated README, docs and CI`.

---

## Self-review notes (controller)

- Spec coverage: every spec section maps to a task (config T1; rules T2; format/manifest T3; validation T4; write/content T5; push T6; doctor/status/CLI/e2e T7; SKILL + references + reviewer prompt T8; shared README + root docs + CI T9). The independent-review *step* lives in the skill prose (T8) with the reviewer prompt asset; the preview gate and interview phases likewise (T8), backed by the rules/validation/write commands (T2–T5).
- Review Focus items each have an owning test: #1 T3/T4 (comment emoji, ASCII exemptions); #2 T4 (REPLACE + BOM); #3 T5 (provenance edges); #4 T4/T6 (manifest desync + push refusal); #5 T6 (backup collision, refusal no-side-effect).
- Type consistency: `Finding(level, code, message)` used by both parser and validator; `ManifestBlock(theme, fingerprint)` shared; `validate_content` keyword args pinned in T4 and called in T5/T6 with those names; `PushResult` defined in T6; `WriteResult`/`ContentResult` pinned in T5.
- Builder-check rulings (2026-12-25): list rules persist via `rules list-set <key> [<item> ...]`; existing themes are edited in place via `rules theme-edit`; top-up never trims and stops for the human's rewrite-vs-adjust choice when existing content exceeds targets or uses a removed theme while validate/write stay strict.
- Delivery: controller copies `skills/edcopilot-space-chatter/` to the context repo's `.agents/skills/` at the pause point, then after human test approval squashes the branch into one commit on `main` including this plan and the spec.

---

## Post-test correction (2026-12-26): no comments anywhere; provenance in the manifest

The human's independent test found that EDCoPilot rejects comment lines in
Space Chatter files, and the human directed that the generated file in the
content repository be comment-free too so it can be copied and pasted
straight into EDCoPilot. This correction supersedes the comment-rendering,
comment-stripping and attribution-comment parts of Tasks 5-9. The design
authority is the corrected spec (`docs/superpowers/specs/2026-12-25-space-chatter-skill-design.md`,
"Post-test correction" and "Manifest provenance").

- **No comment lines in either file** (generated family file and live custom
  file). The writer renders `[example]` blocks only, one blank line between
  blocks, no attribution comments. The parser ignores `<!--` lines only so
  validation can flag them (and legacy files still parse); attribution
  parsing from comments, `_AUTHORED_BY_RE`, `Block.attribution`,
  `_check_attribution`/`attribution_missing`, and the provenance
  forbidden-character validation are removed.
- **No `REPLACE` line**: the 2026-12-26 test also found that `REPLACE` at the
  top of the Space Chatter custom file is not valid (the wiki documents
  `REPLACE` only for speech extensions and chit-chat); Space Chatter custom
  content always supplements shipped chatter. `replace_shipped` is removed
  from the rules schema (legacy rules files drop it via unknown-key
  tolerance), the interview no longer asks append-vs-replace, the writer
  starts the file with the first `[example]` block, `content` no longer
  reports `replace_shipped`, `status` drops replace_shipped/REPLACE, and any
  non-comment line `REPLACE` is the error `replace_forbidden`. Task 12
  implements this; it supersedes the REPLACE/replace_shipped details in
  Tasks 10 and 11.
- **`validate`** reports each comment line as error `comment_forbidden` in
  both generated and live modes; no attribution warning exists.
- **Provenance moves to the manifest**: each block entry becomes
  `{"theme", "fingerprint", "provenance"}` with
  `{"prompted_by", "model", "thinking_level"}`; `write` resolves and stores
  it; `load_manifest` accepts legacy entries without provenance (`None`);
  `content` returns provenance from the manifest.
- **`push`** validates the family file then copies its bytes verbatim again
  (same as Task 6); `status` compares live bytes directly with family bytes
  again (same as Task 7). Family and live are copy-compatible.
- **Docs and shared template** updated to the no-comment rule and manifest
  provenance; the shared `generated/README.md` template again says manual
  copy of `Station-Chatter.txt` works (it is comment-free).
- **Tests** updated/added: no-comment rendering, manifest provenance
  round-trip and legacy load, content provenance from manifest,
  `comment_forbidden` in generated and live files, push/status byte
  equality, docs contracts.

Correction work runs as Task 10 (code + tests) and Task 11 (docs + shared
template + doc tests) in the same worktree. The final result is still one
squashed commit on `main` after the human's retest.

### Task 10: Comment-free Space Chatter files and manifest provenance (code + tests)

**Files:**
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/validate/checks.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/state/manifest.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/write/writer.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/cli.py` (docstrings only if stale; behaviour of push/status/validate/content otherwise already right)
- Modify tests: `tests/test_space_chatter/test_parser.py`, `test_manifest.py`, `test_validate.py`, `test_writer.py`, `test_content.py`, `test_push.py`, `test_status.py`, `test_end_to_end.py`

**Interfaces / exact behaviour:**
1. `validate/checks.py`:
   - `ParseResult` gains `comment_lines: list[int]` — 1-based numbers of every non-blank line whose stripped form starts with `<!--`; comment lines remain ignored by the structural parser (no structural findings from them).
   - Remove attribution parsing: `Block.attribution`, `_attribution_for`, `_PROMPTED_BY_PREFIX`, `_AUTHORED_BY_PREFIX`, `_AUTHORED_BY_RE`; `Block` has no attribution field.
   - Remove `_check_attribution`; add `_check_comments(parse) -> list[Finding]`: one error per entry in `comment_lines`, code `comment_forbidden`, message like `comment line at line N is not allowed in a Space Chatter file (EDCoPilot rejects comments); remove the comment`.
   - `validate_content` calls `_check_comments` for BOTH live and generated modes (no `live` condition) and no longer calls `_check_attribution`; docstring updated.
2. `state/manifest.py`:
   - `ManifestBlock` fields: `theme: str`, `fingerprint: str`, `provenance: dict | None = None`. `to_dict()` key order `theme`, `fingerprint`, `provenance` (provenance dict key order `prompted_by`, `model`, `thinking_level`; `None` → `null`). `save_manifest` writes these keys (JSON indent 2, LF, no BOM, trailing newline unchanged).
   - `load_manifest`: legacy entry with no `provenance` key or `null` loads with `provenance=None`; a present provenance must be a dict with non-empty string `prompted_by`, `model`, `thinking_level` or `ManifestError` naming the path/problem (wrong type, missing/blank field, non-dict); unknown keys ignored; existing validation of version/theme/fingerprint unchanged.
3. `write/writer.py`:
   - Remove `_attribution_lines`, the attribution prefixes, and the provenance forbidden-character check (`#`, `(`, `)` no longer rejected; `model` may be `provider/model#variant`). Keep required schema: every block needs effective provenance with non-empty `model` and `thinking_level`; `prompted_by` optional str.
   - Provenance normalization helper: CR and LF become a space, strip, blank → `unknown` (same as the old comment field normalization); `prompted_by` falls back to `default_prompted_by`, then `unknown`. Applied when storing provenance in the manifest.
   - `render_family(blocks, replace_shipped=False, newline="\n") -> str`: no provenance parameter and NO comment lines; `REPLACE` line 1 when `replace_shipped` (Task 12 removes the parameter and the `REPLACE` line: the first line is the first `[example]`); blocks separated by exactly one blank line; each block `[example]`, its stripped lines, `[\example]`; single trailing newline; no trailing blank line.
   - `write_content`: resolve per-block effective provenance (own dict else top-level), normalize it, and build the manifest with it; render the family with `render_family` (no comments); validate the rendered family with `validate_content(..., live=False)`; write family + manifest atomically as before. Refusal behaviour unchanged (nothing written on any error).
   - `read_content`: when the manifest is synced, each `ReadBlock` gets `theme` and `provenance` from its manifest entry (provenance may be `None` for legacy); when unsynced/missing, `theme=None` and `provenance=None`; no use of comment parsing. Everything else unchanged.
   - `push_family`: keep copying family bytes verbatim (do not strip comments); direct helper behaviour unchanged. Module docstrings updated: family file is comment-free; provenance is in the manifest.
4. `cli.py`: `_push` keeps validating the family file with `validate_content(..., live=False)` (so a commented family refuses with `comment_forbidden`), then `push_family` copies bytes; `_status_live_line` keeps direct byte comparison; `_validate` unchanged (live flag). Update any stale docstring text about attribution comments/push stripping.
5. Tests:
   - `test_parser.py`: assert `comment_lines` records comment lines (outside/inside blocks, emoji comments) and comment lines still cause no parser findings; remove attribution-parsing/`Block.attribution` tests; keep other parser tests.
   - `test_manifest.py`: update to_dict/roundtrip expectations for `provenance`; add legacy load (no provenance → None, null → None); corrupt provenance matrix (not dict, missing/blank/non-string fields) → `ManifestError` naming path; save key order includes provenance.
   - `test_validate.py`: replace comment "exempt" expectations: comment lines in generated AND live text produce `comment_forbidden` error per line (line numbers correct; emoji comment is comment_forbidden not ascii); remove attribution_missing tests; clean generated/live fixtures are comment-free and yield no findings; manifest-missing-live warning test uses comment-free text; update any helper that prepends comments (`clean_text`, etc.).
   - `test_writer.py`: update expected rendered bytes: no `<!--` lines, `REPLACE` immediately followed by `[example]`, one blank line between blocks, single trailing newline; `render_family` signature without provenance; manifest blocks carry resolved provenance (prompted_by fallback config/unknown; CR/LF/blank normalization; `model: "opencode/deepseek-v4.1-flash#high"` accepted and round-trips through `read_content` unchanged); remove provenance forbidden-char rejection tests; keep/add refusal tests (schema, rules, counts, turns, tokens, banned words, duplicates, REPLACE) asserting nothing written; top-up preservation test asserts re-emitted blocks keep their manifest provenance; refusal-after-success byte-identical test updated for new bytes; replacement of "attribution" wording in test names/docstrings.
   - `test_content.py`: provenance comes from manifest (write → content returns provenance; legacy manifest without provenance → `manifest_synced` true with per-block `provenance: null`); unsynced/missing manifest → theme None and provenance None; update any test seeding comments for provenance.
   - `test_push.py`: comment-free family bytes copied verbatim (existing equality assertions hold once family is comment-free); add a CLI refusal test: a family file edited to contain a comment line → `push` exits 1, stderr contains `comment_forbidden` and the refusal, live file untouched, no backup created; direct `push_family` still copies bytes verbatim (e.g. the arbitrary `b"first family\r\n"` tests stay valid).
   - `test_status.py`: seeded push (comment-free family copied verbatim) → `live: identical to generated`; add: live file containing a comment differs from generated.
   - `test_end_to_end.py`: assertions `live == family bytes` hold; add assertions the written family contains no `<!--` and `validate --live` exits 0 after each push.
   - Run `tests/test_space_chatter` plus sibling regressions; commit.

### Task 11: Docs, shared README template and doc tests for the no-comment rule and manifest provenance

**Files:**
- Modify: `skills/edcopilot-space-chatter/references/format.md`
- Modify: `skills/edcopilot-space-chatter/references/workflow.md`
- Modify: `skills/edcopilot-space-chatter/SKILL.md`
- Modify: `skills/edcopilot-space-chatter/references/review.md`
- Modify: `skills/edcopilot-space-chatter/assets/reviewer-prompt.md`
- Modify: `skills/edcopilot-space-chatter/assets/generated-readme.md` (then copy byte-for-byte CRLF to both sibling skills' `assets/generated-readme.md`; hashes equal)
- Modify tests: `tests/test_space_chatter/test_references.py`, `test_skill_md.py`, `test_assets.py` (if assertions mention comments/attribution) and `tests/test_assets/test_generated_readme.py` if assertions need updating

**Docs contract:**
- `format.md`: opening paragraph cites EDCoPilot rejecting comments (human test 2026-12-26) and the copy-paste rule: no comment lines in either file; generated family is copy-pasteable. Blocks section: `<!--` lines are reported `comment_forbidden` in generated and live files (parser ignores them only to flag them/keep legacy parse); a `REPLACE` line is the error `replace_forbidden` and there is no replace keyword for Space Chatter (Task 12 removes the old REPLACE section). Remove the "Attribution comments" section; replace with manifest provenance (block entry `provenance` containing `prompted_by`, `model`, `thinking_level`; older manifests without it load as `null`; `content` returns it; provenance is metadata, not part of the fingerprint). Validation codes table: add `comment_forbidden` and `replace_forbidden` errors, remove `attribution_missing` and the old `replace_*` rows. Encoding: no comment-line exemption; push copies family bytes verbatim; remove claims that comments are safe/tolerated in live files or that the two-line pair is written.
- `workflow.md`: write section: writer renders `[example]` blocks only (no comments, no REPLACE line), records resolved provenance in the manifest (show manifest block shape with `provenance`), family is comment-free/copy-pasteable; rules section drops `replace_shipped`; push section: validates family (comments refuse with `comment_forbidden`), backs up, copies family bytes verbatim; newline/encoding section: push writes family bytes verbatim, no comment lines; validate/status notes: `comment_forbidden`/`replace_forbidden` in either file, status compares live and family bytes directly and shows no replace_shipped/REPLACE markers.
- `SKILL.md`: replace the "Attribution comments are retrospective records" intro section with a "Provenance lives in the manifest, not in comments" note (no comment lines in either Space Chatter file; provenance in manifest; model selection is the current session's decision, never read from recorded provenance); remove the append-vs-replace-shipped question from Process/Interview; Write and push section: writer wraps blocks with no comments and no REPLACE line, stores provenance in the manifest, pushes the validated family bytes verbatim so the family file is copy-pasteable; validate flags comments as `comment_forbidden` and REPLACE as `replace_forbidden`; Reference table format row updated (no-comment/no-REPLACE rule/provenance).
- `references/review.md` and `assets/reviewer-prompt.md`: remove the checklist item requiring "the two-line attribution pair above every block"; replace with "no comment lines in the generated file (provenance is in the manifest)" or simply remove; keep all other review contract phrases.
- `assets/generated-readme.md`: space-chatter family holds `[example]` blocks only (no comments, no REPLACE line) and is copy-pasteable; provenance is recorded in `context/space-chatter/` manifest, not in the file; `edcsc.py push` validates and copies the family over the live custom file after a backup; manual copy works again for space chatter (copy `Station-Chatter.txt` over `EDCoPilot.SpaceChatter.Custom.txt`); speech-extension families keep their attribution comments/behavior unchanged. Keep all required substrings used by `tests/test_assets/test_generated_readme.py` (and verify that test still passes; update only if an assertion is stale).
- `test_references.py`: replace the attribution-pair/live-comment-safety test with assertions that format.md says comments are not allowed (and EDCoPilot rejects them), documents `comment_forbidden` and `replace_forbidden`, documents manifest provenance (`provenance`, `prompted_by`, `model`, `thinking_level`), and does NOT say comments are safe in the live file or mention `attribution_missing`; workflow.md says family is comment-free/copy-pasteable, push copies bytes verbatim; validation-code list includes `comment_forbidden`/`replace_forbidden` and excludes `attribution_missing`. Remove old REPLACE/append-vs-replace doc assertions (interview phase 1 no longer asks append/replace; replace_shipped gone from rules docs), and update any other doc tests asserting old comment/attribution/REPLACE behaviour (test_skill_md too). Note Task 12 must land before Task 11's doc tests are green for REPLACE-free code/command lists.
- Copy template to siblings byte-identically; verify with Get-FileHash; run `tests/test_assets/test_generated_readme.py`, `tests/test_space_chatter`, and the full hermetic suite.

### Task 12: Remove the invalid REPLACE keyword and replace_shipped (code + tests)

**Files:**
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/state/rules.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/validate/checks.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/write/writer.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/cli.py`
- Modify: `skills/edcopilot-space-chatter/assets/rules-example.json`
- Modify tests: `tests/test_space_chatter/` (all files that reference replace_shipped/REPLACE: test_rules.py, test_parser.py, test_validate.py, test_writer.py, test_content.py, test_push.py, test_status.py, test_end_to_end.py, plus any other failing)

**Why:** the human's 2026-12-26 test found `REPLACE` at the top of the Space Chatter custom file is not valid; the wiki documents REPLACE only for speech extensions and chit-chat. Space Chatter custom content always supplements shipped chatter.

**Exact behaviour:**
1. `state/rules.py`: `SCHEMA_KEYS` becomes the 9 keys `("total_conversations","min_turns","max_turns","themes","tone","banned_words","lore_sources","canon_as_reality","language")`; `Rules` loses the `replace_shipped` field (defaults as before minus it); `to_dict()` omits it; `load_rules` ignores a legacy `replace_shipped` key through unknown-key tolerance (dropped on next save, no error); `rules_problems` has no replace check.
2. `validate/checks.py`: `ParseResult` loses `replace_lines`; the parser treats every non-comment line whose stripped form is exactly `REPLACE` (inside or outside a block) as error code `replace_forbidden` with message like `REPLACE is not valid in Space Chatter files at line N (EDCoPilot has no replace keyword for Space Chatter); remove the line`; it is not recorded as a BlockLine and produces no other finding (not line_malformed, not outside_block). Remove `replace_in_block` and `_check_replace` entirely; `validate_content` calls no replace check. Add `replace_forbidden` to docs/validation codes in Task 11.
3. `write/writer.py`: `render_family(blocks, newline="\n") -> str` (no `replace_shipped` parameter): the first line is the first `[example]` (no REPLACE line), blocks separated by exactly one blank line, single trailing newline, no comments. `write_content` drops `rules.replace_shipped`; `WriteResult` loses `replace_shipped`. `read_content`/`ContentResult` lose `replace_shipped` (no `replace_lines`); unsynced/missing behaviour otherwise unchanged.
4. `cli.py`: scalar `rules set` key list drops `replace_shipped` (so `rules set replace_shipped false` is an unknown-key usage error, exit 2); `content` JSON output drops `replace_shipped`; `status` configured rules line becomes `rules: configured (<N> conversation(s), <M> theme(s), turns <min>-<max>)` and generated line becomes `generated: <N> conversation(s), manifest <synced|unsynced>` (no REPLACE marker); update docstrings that mention replace_shipped/REPLACE.
5. `assets/rules-example.json`: remove the `"replace_shipped": true` entry (keys start at `total_conversations`); example remains valid (4 + 60% of 10 = 10).
6. Tests: update every fixture/assertion touching `replace_shipped` or REPLACE:
   - `test_rules.py`: schema keys 9, defaults no replace_shipped, example asset no key, `rules set replace_shipped false` exit 2, remove replace_shipped setting/validation tests.
   - `test_parser.py`: remove `replace_lines` tests; add `REPLACE` outside block → one `replace_forbidden` error (no outside_block), inside block → `replace_forbidden` (no line_malformed), not recorded as a BlockLine.
   - `test_validate.py`: remove replace_missing/misplaced/unexpected tests; add clean file starting with `[example]`; file with REPLACE line → `replace_forbidden` error; remove `replace_shipped` from rules builder.
   - `test_writer.py`: rendered family starts with `[example]` (no REPLACE line); remove replace_shipped from rules/payload expectations; WriteResult has no replace_shipped; remove old REPLACE refusal cases; keep all other refusal/top-up/provenance/no-comment tests.
   - `test_content.py`: JSON/ContentResult has no replace_shipped; fixtures updated.
   - `test_push.py`: remove replace_shipped fixtures; add: family edited to start with a REPLACE line → CLI push exits 1 with the replace-forbidden finding message in stderr (CLI findings print `level: message`, not the code — assert the message and refusal; the `replace_forbidden` code is pinned in the parser/validator tests), live untouched, no backup.
   - `test_status.py`: expected lines drop replace_shipped=... and `, REPLACE ...`; fixtures drop replace_shipped.
   - `test_end_to_end.py`: remove the `rules set replace_shipped true` call; status/rules/generated assertions drop replace_shipped/REPLACE; add `edcsc.py validate` green and family starts with `[example]`.
   - Run tests/test_space_chatter plus sibling regressions; commit.

**Note:** Task 11's docs changes assume this landed: no REPLACE section, `replace_forbidden` documented, interview no append-vs-replace question, rules schema 9 keys. Run Task 12 before Task 11.

---

## Post-test correction 3 (2026-12-26): runtime-repository aware push and git/backup workflow

The human's final test step found that `edcsc.py push` left the deployed-output
runtime repository (`User custom files`, itself a git repository tracking the
custom files) dirty with an untracked 0-byte backup file, and the content-repo
commits stayed local until pushed by hand. The corrected behaviour (design
authority: the spec's "Post-test correction 2 (2026-12-26, git/backup
workflow)", Goals, Decided-by-human/builder bullets, CLI table, env table) is:

- Detect whether the live custom file's folder (`<EDCoPilot root>/User custom
  files`) is itself a git repository (a `.git` entry in that folder; no
  parent-directory search).
- Git-backed runtime folder + live bytes changed: do NOT create a timestamped
  backup; refuse before writing when the runtime tree is dirty or when
  `--co-author` is missing/blank/contains CR/LF (with auto-commit on); write
  the live file; commit only the live file in the runtime repository with
  subject `feat: deploy space chatter custom file` and a `Co-authored-by:`
  trailer from `--co-author`; restore the previous bytes and unstage
  best-effort if the git add/commit fails.
- Non-git runtime folder: keep the timestamped backup under
  `<state_dir>/backups/` only when the existing live file is non-empty; a
  missing or 0-byte live file is not backed up.
- Live bytes already equal to the family bytes: no write, no backup, no
  commit, success.
- `EDCSC_AUTO_COMMIT` (default true; `false`/`0`/`no`/`off` false) gates the
  runtime commit: off → write the live file without committing (runtime repo
  left dirty for the agent to commit and push manually).
- Never stage or commit `backups/` anywhere; validation refusals keep the
  existing behaviour (live file and git untouched, no backup, no commit).
- Scripts stay stdlib-only but `edcsc.py push` deliberately calls `git` via
  stdlib `subprocess` for runtime detection/status/commit (the content repo
  is still agent-committed; the agent pushes both repos' commits to their
  remotes after the push).
- Docs distinguish the CONTENT repo (rules, manifest, generated family,
  generated/README.md — never the live file or backups) from the RUNTIME
  deployed-output repo (`User custom files`), state the rollback path per
  case, remove the blanket "Never commit the live EDCoPilot file" wording,
  and make the commit-and-push step explicit for both repos.

This supersedes the push/backup rules in Task 6 and parts of the Task 8/11
docs; the final result is still one squashed commit on `main` after the
human's retest. Correction work runs as Task 13 (code + tests) and Task 14
(docs + shared template + doc tests) in the same worktree.

### Task 13: Runtime-repo aware push, backups, CLI/doctor and tests

**Files:**
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/common/config.py`
- Create: `skills/edcopilot-space-chatter/scripts/edcsc/write/runtime_git.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/write/writer.py`
- Modify: `skills/edcopilot-space-chatter/scripts/edcsc/cli.py`
- Modify tests: `tests/test_space_chatter/test_config.py`, `test_push.py`, `test_doctor.py`, `test_end_to_end.py`, `test_cli_basic.py` (if help output checks need it), and any other failing space-chatter test.

**Exact interfaces / behaviour:**
1. `common/config.py`:
   - `AUTO_COMMIT_ENV_NAME = "EDCSC_AUTO_COMMIT"`.
   - `auto_commit(env: Mapping[str, str]) -> bool`: absent/blank → True;
     `value.strip().lower()` in `{"false", "0", "no", "off"}` → False; any other value → True.
2. `write/runtime_git.py` (stdlib only; `subprocess.run([...git...], capture_output=True, text=True, encoding="utf-8", errors="replace")`, no `shell=True`):
   - `RUNTIME_COMMIT_SUBJECT = "feat: deploy space chatter custom file"`.
   - `class PushError(Exception)` with `error: str`, `fix: str` attributes; `__init__(self, error: str, fix: str)`.
   - `is_git_repo(path: Path) -> bool`: True iff `(path / ".git").exists()` (directory or worktree file); no parent search.
   - `dirty_entries(repo_root: Path) -> list[str]`: `git -C <root> status --porcelain --untracked-files=all`; returns non-empty lines; git failure raises `PushError` with the stderr detail and a fix naming git availability/identity.
   - `ensure_clean(repo_root: Path) -> None`: if `dirty_entries` non-empty raise `PushError` whose error names the repo and up to the first 5 status entries and whose fix says to commit, stash or remove those changes and push again (push commits only the live file and refuses to sweep other changes).
   - `validate_co_author(co_author: str | None, repo_root: Path) -> str`: None/blank → `PushError` naming `--co-author` and telling the agent to pass the trailer value (ASCII message like `rerun edcsc.py push --co-author "<harness> (<models>) <email>"`); CR/LF in value → `PushError`; else return the stripped value.
   - `commit_live_file(repo_root: Path, live_path: Path, co_author: str) -> str`: relative path = `live_path.resolve().relative_to(repo_root.resolve()).as_posix()`; `git -C root add -- <relative>`; message = `RUNTIME_COMMIT_SUBJECT + "\n\nCo-authored-by: " + co_author`; `git -C root commit -m <message>`; then `git -C root rev-parse --short HEAD` → stripped short hash. Any non-zero git exit raises `PushError` with the stderr detail and a fix (e.g. configure git identity); the commit message must carry the emoji/trailer value verbatim.
   - `unstage_live_file(repo_root: Path, live_path: Path) -> None`: best-effort `git -C root reset -q -- <relative>` (ignore failures) for rollback after a failed commit.
3. `write/writer.py`:
   - `PushResult` fields: `file_path: Path`, `backup_path: Path | None`, `bytes_written: int`, `commit_hash: str | None = None`, `unchanged: bool = False`, `runtime_repo: bool = False`. Re-export/import `PushError` so `from edcsc.write.writer import PushError` works.
   - `push_family(family_path: Path, live_path: Path, backup_dir: Path, *, auto_commit: bool = True, co_author: str | None = None) -> PushResult`:
     - read family bytes; read existing live bytes (`None` when missing).
     - if `original == data`: return `PushResult(file_path=live_path, backup_path=None, bytes_written=0, commit_hash=None, unchanged=True, runtime_repo=is_git_repo(live_path.parent))` — no write, no backup, no commit, no dirty check.
     - runtime_repo = `is_git_repo(live_path.parent)`.
     - Git-backed path: `ensure_clean(live_path.parent)` BEFORE any write; when `auto_commit` is true, `co_author = validate_co_author(co_author, live_path.parent)` BEFORE writing; write family bytes atomically (`_atomic_write_bytes`); when `auto_commit` is false return `PushResult(..., backup_path=None, bytes_written=len(data), commit_hash=None, runtime_repo=True)` (repo left dirty deliberately); else call `commit_live_file(live_path.parent, live_path, co_author)`; if it raises `PushError`, restore the previous live bytes (`_atomic_write_bytes(live_path, original)` when original is not None else unlink `live_path`; then `unstage_live_file` best-effort) and re-raise; return result with `commit_hash`, `backup_path=None`, `runtime_repo=True`, `bytes_written=len(data)`. No `backups/` directory is created or staged.
     - Non-git path: `backup_path = _backup(original, backup_dir) if original else None` (missing/0-byte live skipped); `_atomic_write_bytes(live_path, data)`; return result with `backup_path`, `commit_hash=None`, `runtime_repo=False`, `unchanged=False`, `bytes_written=len(data)`.
     - Update docstrings; `_backup` docstring notes non-git use only and empty/missing skip.
4. `cli.py`:
   - `_push`: add `--co-author` to the push parser (optional; help ASCII-safe: value is the trailer value after `Co-authored-by: `, formatted as `<harness> (<models>) <email>`; the script prefixes `Co-authored-by: `). Update push parser `help`/epilog to describe runtime-repo commit vs non-git backup, `--co-author`, and `EDCSC_AUTO_COMMIT=false`. `_push` calls `push_family(family, live, config.state_dir(env), auto_commit=config.auto_commit(env), co_author=getattr(args, "co_author", None))`, catches `PushError` → `_diagnose(exc.error, exc.fix)` exit 1; existing validation refusals still happen before `push_family` (live/git untouched).
   - Push success output exactly:
     - unchanged: `edcsc: live file already up to date (<N> conversation(s)); no backup or commit`
     - git commit: `edcsc: pushed <N> conversation(s); runtime commit: <short-sha>`
     - git repo auto-commit off: `edcsc: pushed <N> conversation(s); auto-commit disabled: commit the live file in the runtime repository`
     - non-git backup: `edcsc: pushed <N> conversation(s); backup: <path>`
     - non-git no backup (missing/empty live): `edcsc: pushed <N> conversation(s); no previous live content to back up`
   - `doctor`: after the custom files folder check (when the folder exists), add a `runtime repo` line: if `is_git_repo(custom_dir)` → `OK   runtime repo: <dir> (git repository; auto-commit on|off)` using `config.auto_commit(env)`; else `WARN runtime repo: <dir> is not a git repository - push keeps timestamped backups under <state_dir>/backups`. WARN never moves the exit code. Update module docstrings about git.
5. Tests:
   - `test_config.py`: `auto_commit` defaults and false-token matrix (absent/blank/true/1/yes/on → True; false/0/no/off case-insensitive → False; other/unknown → True).
   - `test_push.py`: convert git-free tests to the new signature/messages; add helpers to init a temp runtime git repo (git init, local user.name/email, tracked live file/sibling file, commit) — hermetic tmp_path only. Cover:
     - non-git backup still works for non-empty live; non-git missing/0-byte live creates no backup (`backup_path is None`, no backups dir); unchanged live bytes → `unchanged=True`, `bytes_written=0`, no write/backup, exit-0 CLI message.
     - git-backed: changed live → live bytes updated, commit created with subject `feat: deploy space chatter custom file`, body contains `Co-authored-by: 🤖 OpenCode (opencode/deepseek-v4.1-flash#max) <noreply@opencode.ai>` (exact co-author passed), `git show --name-only --format= HEAD` equals only the live file, `git status --porcelain` empty, no `backups/` directory, `backup_path is None`, `runtime_repo True`, `commit_hash` matches `git rev-parse --short HEAD`.
     - git-backed missing live and 0-byte tracked live → commits, no backup.
     - git-backed dirty tree (unrelated modified file, untracked file, and separately a modified live file) → `PushError`, live bytes unchanged, HEAD unchanged, no backups dir; error/fix mentions dirty/commit/stash.
     - git-backed missing/blank/newline `co_author` with auto_commit on → `PushError` before write, live bytes unchanged, HEAD unchanged, no backup.
     - git-backed `auto_commit=False` → live written, no commit (HEAD unchanged), no backup, `runtime_repo True`, `commit_hash None`, repo shows modified live file.
     - no backups staging: with a gitignored `backups/old.txt` present (or after a push), the commit contains only the live file and no new backup is created; `backups/` is never staged.
     - CLI: `push --co-author ...` in git runtime repo exit 0 with exact `runtime commit:` line; missing co-author exit 1 with error/fix and untouched repo; dirty tree exit 1; validation error in git repo exit 1 leaving live/HEAD/repo untouched and no backup; `EDCSC_AUTO_COMMIT=false` env exit 0 with auto-commit-disabled line; `push --help` mentions `--co-author` and runtime/git behaviour; unchanged-live CLI message.
   - `test_doctor.py`: runtime repo WARN line for non-git custom folder (healthy env), OK line with auto-commit on/off for a git-backed custom folder; exit codes unchanged.
   - `test_end_to_end.py`: update first-push missing-live output assertion to the new message; add a git-backed runtime e2e with a bare remote: create runtime repo (tracked custom files) + bare remote as `origin`, run rules/write/validate/push `--co-author ...` → exit 0, stdout `runtime commit:`, repo clean, no `backups/` dir, remote branch gets the commit after `git push` (agent step), `edcsc.py validate --live` 0, `status` shows `live: identical to generated`; second write+push creates a second runtime commit and pushes cleanly.
   - Keep existing validation-refusal tests passing; full hermetic suite green.
6. Manual verification (record in report): in temp dirs run `edcsc.py doctor`, `validate`, `push --co-author ...` against (a) a git-backed runtime folder with a bare remote — confirm exit 0, commit subject/trailer, clean status after commit, remote receives the commit on `git push`, no `backups/` directory, `validate --live` 0, `status` identical; and (b) a plain non-git runtime folder — confirm backup created for non-empty live, none for empty/missing, `validate --live` 0.
7. Commit: `feat: runtime-repo aware space-chatter push and backups` (or fix:) with trailer.

### Task 14: Docs, shared README template and doc tests for the git/backup workflow

**Files:**
- Modify: `skills/edcopilot-space-chatter/SKILL.md`
- Modify: `skills/edcopilot-space-chatter/references/workflow.md`
- Modify: `skills/edcopilot-space-chatter/references/format.md` (only if it mentions backups/push semantics)
- Modify: `skills/edcopilot-space-chatter/references/review.md` / `assets/reviewer-prompt.md` (only if they mention push/commit wording; grep first)
- Modify: `skills/edcopilot-space-chatter/assets/generated-readme.md` then copy byte-for-byte CRLF to both sibling skills' `assets/generated-readme.md` (all three hashes equal)
- Modify tests: `tests/test_space_chatter/test_skill_md.py`, `test_references.py`, `test_assets.py` (if affected), `tests/test_assets/test_generated_readme.py` (if required substrings/assertions stale)

**Docs contract (after Task 13):**
- `SKILL.md`:
  - Frontmatter `compatibility` becomes `Requires Windows (EDCoPilot), Python 3.14+, and git`; update `test_skill_md.py` compatibility assertion accordingly. Update the description/intro wording so it no longer says push always backs up (e.g. "deploy it into the live custom file — committing the git-backed runtime repository when applicable, else keeping a timestamped backup"). Keep all ACTIVATION_KEYWORDS satisfied.
  - Setup: add `EDCSC_AUTO_COMMIT` row to the env table (default true; false/0/no/off disables the runtime commit); state dir row notes backups are for non-git runtime folders; define the two repos: CONTENT repo vs RUNTIME deployed-output repo (`User custom files`); explain runtime-repo detection.
  - Process steps 9-10: step 9 runs `edcsc.py push --co-author "<value>"` (value is the trailer after `Co-authored-by: `, e.g. `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`); in a git-backed runtime repository push commits the changed live file there (subject `feat: deploy space chatter custom file`, trailer) and refuses on dirty tree/missing co-author; non-git folder backs up previous non-empty content. Step 10: commit content-repo artifacts, push both repos' commits to their remotes (content repo and runtime repo when git-backed; if auto-commit disabled, commit and push the runtime live file manually), restart EDCoPilot, test in game; rollback via the runtime repo's git history when git-backed, otherwise `<state_dir>/backups/`.
  - Write and push: rewrite the push paragraph to match Task 13 exactly (git runtime → no backup/commit/dirty guard/co-author/auto-commit/unchanged no-op/empty-live backup skip); remove "The scripts never touch git" blanket (scripts still never commit the content repo, but `push` calls git via stdlib subprocess for the runtime repo; content repo commits are the agent's).
  - Commit conventions: rewrite for two repositories:
    - CONTENT repo: agent commits `context/space-chatter/*`, `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`, `generated/README.md` with conventional `feat: space chatter - <summary>` / `fix: ...` subject + trailer, then pushes the content repo commits to its remote. Never commit the live custom file or `<state_dir>/backups/` to the content repo.
    - RUNTIME deployed-output repo (`User custom files`, when git-backed): `edcsc.py push` commits the changed live custom file there with subject `feat: deploy space chatter custom file` and the `--co-author` trailer; after push the agent pushes the runtime repo commit to its remote. No timestamped backup is made there; git history is the rollback. Backups are never staged or committed. `EDCSC_AUTO_COMMIT=false` leaves the runtime commit to the agent (commit + push manually).
    - Dirty-tree rule: the runtime repo must be clean before push (push refuses otherwise; commit/stash/remove changes first); do not sweep unrelated changes.
    - Remove the old "Never commit the live EDCoPilot file" blanket paragraph.
  - Human gates: update the Push bullet to: never run `edcsc.py push` before the review gate; after it, deploy, commit the content repo, push both repos' commits to their remotes, and never bypass a refusal (`error:`/`fix:`).
  - References table workflow row: mention runtime-repo push/git flow rather than old backup-only wording.
- `references/workflow.md`:
  - Intro loop maybe "commit and push both repos".
  - Env table: add `EDCSC_AUTO_COMMIT` row (default true; false/0/no/off → false; other values true) and note state dir backups only for non-git runtime folders.
  - Paths table backups row label `(non-git runtime folder only)`.
  - Commands table: doctor row mentions runtime repo line; push row describes `--co-author`, git vs non-git behaviour, dirty/co-author refusals, unchanged no-op, auto-commit toggle; include push output messages.
  - "Write, push and backups" section (retitle e.g. "Write, push, runtime commit and backups"): rewrite push steps for validation gate, unchanged no-op, git runtime path (dirty stop, co-author requirement, atomic write, stage only live path, commit subject/trailer, commit-failure restore/unstage, no backup), auto-commit off path, non-git path (backup only non-empty; skipped missing/0-byte; write); status/validate notes; rollback per case.
  - Newline/BOM/encoding policy: push writes family bytes verbatim (no change); mention git doesn't alter bytes.
  - EDCoPilot closed/restart/test: rollback path per case; after push commit content repo, push both repos' commits to remotes.
  - Git flow section: rewrite for CONTENT vs RUNTIME repo; subjects (`feat: space chatter - <summary>` / `fix:` for content, `feat: deploy space chatter custom file` for runtime); trailer shape; `--co-author` flag usage; agent pushes both repos' commits to their remotes; `EDCSC_AUTO_COMMIT`; dirty-tree stop; never stage/commit `backups/`; scripts use `git` via stdlib subprocess for runtime detection/status/commit (still stdlib-only Python; git required on PATH) while the agent commits the content repo.
- `references/format.md`: grep for backup/push/commit wording; keep "push copies the generated family bytes verbatim" accurate; add nothing unless a stale claim exists (report any found).
- `references/review.md` / `assets/reviewer-prompt.md`: grep for push/commit/backup wording; if the reviewer prompt says anything now-contradictory, update; keep required verdict strings and contract phrases.
- `assets/generated-readme.md`: update the space-chatter deploy bullet to: `edcsc.py push` validates the comment-free `Station-Chatter.txt` and copies it over `EDCoPilot.SpaceChatter.Custom.txt`; when the live folder is a git repository it commits the changed live file there (no timestamped backup; git history is the rollback), otherwise it backs up the previous non-empty live content under `<state_dir>/backups/`; after a manual copy, commit the live file in the runtime repository when git-backed. Keep all required substrings (`context/`, `generated/`, `NPC-Phrases.txt`, `System-Colonization.txt`, `EDCoPilot.SpeechExtensions.Custom.txt`, `edcph.py push`, `edcg.py push --system`, `@RandomShipName`, `Station-Chatter.txt`, `EDCoPilot.SpaceChatter.Custom.txt`, `edcsc.py push`, `context/space-chatter/`, `EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`) and neutral voice. Copy byte-identically (CRLF) to both sibling assets; verify hashes equal; update shared README tests only if an assertion is stale.
- Doc-contract tests (`test_references.py`, `test_skill_md.py`, `test_assets.py`): update for new env var (`EDCSC_AUTO_COMMIT`), compatibility string, runtime-repo git flow, `--co-author`, commit subject/trailer, dirty-tree stop, auto-commit toggle, rollback paths, and two-repo commit/push wording; add guard assertions that retired claims are absent (`Never commit the live EDCoPilot file`, `scripts ... never touch git`/`never touch git` blanket, `backs up the previous live file` without non-git qualification in SKILL.md/workflow, old `no previous live file to back up` message in workflow). Keep SKILL.md < 500 lines and heading order; keep command coverage tests green; keep identity/neutrality guards green.
- Run `tests/test_space_chatter/test_skill_md.py test_references.py test_assets.py`, `tests/test_assets/test_generated_readme.py`, then full hermetic suite `pytest -q -m "not integration"`; record counts/warnings; verify three README asset hashes equal.
- Commit: `docs: document runtime-repo aware space-chatter push and git flow`.
