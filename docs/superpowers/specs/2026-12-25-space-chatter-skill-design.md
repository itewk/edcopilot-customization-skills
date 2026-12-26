# EDCoPilot Space Chatter skill design

**Date:** 2026-12-25
**Status:** approved by the human through the 2026-12-25 interview; builder
decisions are marked below as correctable
**Version target:** 1.0.0 (new skill, first release)

**Post-test correction (2026-12-26):** the human's independent test showed
that EDCoPilot does not accept comment lines in the Space Chatter custom
file, and the human directed that the generated file in the content
repository be comment-free as well so it can be copied and pasted straight
into EDCoPilot. Therefore **no comment lines appear in either the generated
family file or the live custom file**; `validate` flags any comment line as
the error `comment_forbidden` in both. Per-block provenance (`prompted_by`,
`model`, `thinking_level`) is recorded in the manifest
(`context/space-chatter/edcopilot-space-chatter.manifest.json`) instead of in
attribution comments. `push` copies the validated family bytes verbatim to
the live file again (family and live are copy-compatible). The earlier
"comments safe in the live file" decision, the two-line attribution comment
rendering, the `attribution_missing` warning, and the comment-regex character
restriction on provenance fields are superseded.

The same 2026-12-26 test also found that a `REPLACE` line at the top of the
Space Chatter custom file is **not valid** (the wiki documents `REPLACE` only
for speech extensions and chit-chat; Space Chatter custom files always
supplement the shipped chatter). The append-vs-replace-shipped question is
therefore removed, the `replace_shipped` rules key is removed from the schema
(a legacy rules file carrying it loads through unknown-key tolerance and
drops it on save), the writer starts the file with the first `[example]`
block, and a `REPLACE` line is the error `replace_forbidden`.

**Post-test correction 2 (2026-12-26, git/backup workflow):** the final test
step found that `edcsc.py push` left the deployed-output runtime repository
(`User custom files`, itself a git repository tracking the custom files)
dirty with an untracked 0-byte backup file. The corrected push behaviour:
when the live custom file's folder is itself a git repository, push creates
no timestamped backup and instead commits the changed live file in that
runtime repository (subject `feat: deploy space chatter custom file`; the
`Co-authored-by:` trailer comes from the required `--co-author` flag); when
that folder is not a git repository, the timestamped backup is kept, skipped
when the live file is missing or empty; an unchanged live file is a no-op
with no commit or backup; a dirty runtime tree refuses before writing; and
the agent commits and pushes the content-repository artifacts and pushes the
runtime repository's commit to its remote after the push.
`EDCSC_AUTO_COMMIT` (default on) gates the runtime commit. The earlier
"scripts never touch git" statement is superseded: scripts still never commit
the content repository, but `edcsc.py push` now invokes `git` via stdlib
`subprocess` for the runtime commit (documented in the skill docs), and
never stages or commits `backups/`.

## Intent and why

EDCoPilot's station Space Chatter is authored by hand in
`EDCoPilot/User custom files/EDCoPilot.SpaceChatter.Custom.txt`. The user
wants a skill that builds and maintains **static** conversation content for
that file: interview the player for themes, rules, lore, quantities and
update behaviour (top-up or full rewrite); show a small sample per theme for
approval;
generate conversations that make sense; validate them; run an independent
review against the rules; store rules and generated content in the content
repository; and finally push the generated file into EDCoPilot's user custom
files folder and prompt for a restart.

The most important quality bar is that the generated conversations **make
sense** — coherent, in-character exchanges where each line responds to the
previous one, station control sounds like traffic control, the lore is
consistent, and every token reads naturally once substituted. Mechanical
checks cannot prove that; the skill combines a deterministic validator with
an independent reviewer step.

A future skill for Galnet-news-driven chatter is explicitly **out of scope**:
the human chose a separate, self-contained skill later. This skill keeps its
rules and interview structure source-agnostic enough to coexist with it, but
builds no Galnet fetching, recency, or article-awareness.

## Goals

- A new self-contained skill `skills/edcopilot-space-chatter/`, installable
  with the other skills (name matches folder), version `1.0.0`.
- Owns station Space Chatter only: `EDCoPilot.SpaceChatter.Custom.txt`.
  Crew chatter and deep-space chatter are out of scope.
- Full loop: `doctor` → `status` (resume) → interview (persisted in a rules
  file) → preview gate (1–2 samples per major theme) → compose/generate →
  `write` (generated family file + manifest, repo-side) → `validate` →
  independent review → fix/re-review (capped) → `push` (live custom file;
  commits the runtime repository when git-backed, otherwise keeps a
  timestamped backup) → commit/push both repositories → restart prompt +
  in-game test.
- Mechanical rules: file format, allowed characters, tokens, conditions, no
  comment lines and no `REPLACE` line, ASCII dialogue, turn-count min/max per
  conversation, total conversation count, per-theme target (count or
  percent), banned words, canon-as-reality meta-word ban, duplicate blocks.
- Independent review step (fresh-context reviewer subagent when the harness
  has one) covering rule compliance plus the judgement calls: conversations
  make sense, are in character, are lore-accurate, tokens fit, no near
  duplicates, tone respected.
- The Space Chatter custom file has no replace-shipped keyword (a `REPLACE`
  line is invalid; human test 2026-12-26): content always supplements
  EDCoPilot's shipped Space Chatter. The interview no longer asks
  append-vs-replace shipped, and the rules schema has no `replace_shipped`
  key.
- Updating existing content defaults to additive **top-up** (keep existing
  conversations, add until each theme target is met, never trim) and offers
  a **full rewrite**.
- Follows the repository's v2 generated-output convention: authored state
  under `context/space-chatter/`, deployable family file under
  `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`; the live
  file changes only on an explicit `push`.
- Runtime-repository-aware push: when the live custom file's folder
  (`<EDCoPilot root>/User custom files`) is itself a git repository, push
  creates no timestamped backup and commits the changed live custom file in
  that runtime repository (subject `feat: deploy space chatter custom file`,
  `Co-authored-by:` trailer from the required `--co-author` flag); a dirty
  runtime tree or missing `--co-author` refuses before writing; an unchanged
  live file is a no-op (no write, backup, or commit); a non-git folder keeps
  the timestamped backup, skipped when the live file is missing or empty;
  `EDCSC_AUTO_COMMIT` (default true) gates the runtime commit; `backups/` is
  never staged or committed.
- No comment lines in either Space Chatter content file (generated family
  file or live custom file): EDCoPilot rejects comments (human test,
  2026-12-26) and the repo family file must stay copy-pasteable. The sibling
  skills' attribution record is kept in spirit as structured per-block
  provenance in the manifest JSON (`prompted_by`, `model`,
  `thinking_level`), not as comments in the content.
- Git flow: the agent commits the CONTENT repository's artifacts after
  write/push with a conventional subject and the single
  `Co-authored-by: 🤖 OpenCode (<model(s)>) <...>` trailer, commits are pushed
  to both repositories' remotes after the push (the content repository and
  the runtime repository when git-backed), and `edcsc.py push` itself commits
  the live custom file in the RUNTIME repository when that folder is a git
  repository (or keeps the timestamped backup when it is not).
- Tests: hermetic pytest suite (`tmp_path` only, no network, no real
  EDCoPilot folders), `skills-ref validate` clean, CI smoke checks added.

## Non-goals

- Crew chatter (`EDCoPilot.CrewChatter.Custom.txt`) and deep space chatter
  (`EDCoPilot.DeepSpaceChatter.Custom.txt`).
- Any Galnet / news / network-fed content generation. No network calls at
  all.
- Editing EDCoPilot's shipped master files (`working/EDCoPilot.*Chatter.txt`)
  — read-only token inventory only.
- Chit-chat.
- Surgical merges into the live speech-extensions file or any other skill's
  output. This skill owns the whole `EDCoPilot.SpaceChatter.Custom.txt`.
- Changing existing skills' behaviour. The only shared-file edits are the
  `generated/README.md` template (byte-identical in every skill, new
  destination row) and its tests, plus docs/CI listing the new skill.

## Decided by the human (2026-12-25 interview)

- Scope: station Space Chatter file only.
- Galnet: separate self-contained skill later.
- Update default: additive top-up, with full rewrite offered (never trim).
- Comments: the 2026-12-25 interview answer was that comments were safe in
  the live file; **superseded by the 2026-12-26 test finding** that EDCoPilot
  does not allow comments in the Space Chatter custom file. The human then
  directed that no comments be kept in the context repo generated file
  either, so it can be copy-pasted straight into EDCoPilot. Both files are
  comment-free; provenance is stored in the manifest JSON.
- REPLACE: the 2026-12-25 request asked whether to append to or replace
  shipped content with `REPLACE` on line 1; **superseded by the 2026-12-26
  test finding** that a `REPLACE` line at the top of the Space Chatter custom
  file is not valid (the wiki documents `REPLACE` only for speech extensions
  and chit-chat). The question and the `replace_shipped` rules key are
  removed; the custom file always supplements the shipped chatter.
- Git/backup workflow: the 2026-12-26 final test step found `edcsc.py push`
  left the git-backed `User custom files` runtime repository dirty with a
  0-byte backup file. The human expects: git-backed runtime folder → no
  timestamped backup, commit the changed live custom file in that runtime
  repository with a `Co-authored-by:` attribution trailer; non-git folder →
  keep the timestamped backup (skipped when the live file is missing or
  empty); unchanged live file → no commit; dirty runtime tree stops before
  writing; `EDCSC_AUTO_COMMIT`-style toggle default on; never stage/commit
  `backups/`; scripts may call git via stdlib subprocess for the runtime
  commit; docs distinguish the content repository from the runtime
  deployed-output repository and make committing/pushing both repos explicit.
- Test handoff: copy the built skill into
  `<context-repo>/.agents/skills/edcopilot-space-chatter/` (gitignored) at
  the pause point so an independent agent in the context repo can invoke it.
- Delivery: all work on a separate worktree; final result a single commit on
  the skills repo (including the spec and plan docs), landed on `main` after
  the human's independent test passes.
- Implementation model: paid DeepSeek V4.1 Flash 1214
  (`opencode/deepseek-v4.1-flash`, any reasoning level) for all tasks.
- The skill's rules must include per-block min/max back-and-forth turns,
  total conversations to generate/maintain, per-theme amount or percent,
  tone/word rules, a preview gate (1–2 samples per major theme before full
  generation), an independent review step, and canon-as-reality by default
  (never a game or simulation). (The original append-vs-replace-shipped
  question is superseded: Space Chatter has no `REPLACE` keyword.)

## Decided by the builder (stated, correctable)

- Skill name `edcopilot-space-chatter`; launcher `scripts/edcsc.py`;
  package `scripts/edcsc/`; `edcsc.__version__ == "1.0.0"`; stdlib-only (no
  third-party packages), mirroring the canned-phrases sibling. (`edcsc.py
  push` now invokes `git` via stdlib `subprocess` for the runtime-repo
  commit/status; the content repository stays agent-committed — this
  supersedes the original "no subprocess/git" wording.)
- Family file `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`
  (the destination folder name is the live file's basename without `.txt`),
  manifest in `context/space-chatter/edcopilot-space-chatter.manifest.json`,
  rules in `context/space-chatter/edcopilot-space-chatter.rules.json`.
- Canonical generated speaker tags are lowercase (`[<ship1>]` …
  `[<ship4>]`, `[<stationname>]`) because the shipped working file uses
  them; validation accepts speaker names case-insensitively so the wiki's
  `<Ship1>` spelling is not rejected.
- Token inventory = the wiki's eight Space Chatter tokens union the `<...>`
  tokens observed in the shipped master file when it exists (read-only).
  Missing master file is a warning and degrades the inventory to the wiki
  tokens. Unknown tokens are errors.
- The sibling skills' two-line attribution comment pair is not written to
  Space Chatter files (comments are rejected by EDCoPilot). The same
  attribution data is recorded in the manifest: `prompted_by` from payload
  `prompted_by`, falling back to the content config `[commander].name`, then
  `unknown`; plus the block's `model` and `thinking_level`.
- `push` validates the generated family file, then deploys its exact bytes to
  the live custom file (no merge): this skill owns the whole SpaceChatter
  custom file, and both files are comment-free so the family file is
  copy-pasteable. `validate` (generated and `--live`) flags any comment line
  as the error `comment_forbidden`; there is no attribution warning because
  comments are never expected. `status` compares the live bytes directly with
  the family bytes. Runtime deployment:
  - The runtime repository is the live custom file's folder
    (`<EDCoPilot root>/User custom files`) when that folder itself contains
    `.git` (no parent-directory search). `EDCSC_AUTO_COMMIT` (truthy default;
    `false`/`0`/`no`/`off` disable) gates the runtime commit.
  - Git-backed runtime folder, changed live bytes: refuse before writing when
    `git status --porcelain --untracked-files=all` is non-empty (dirty-tree
    stop: error/fix naming the entries; commit/stash/remove them first), and
    when `--co-author` is missing, blank or contains CR/LF while auto-commit
    is on. Then write the live file atomically, stage only the live file
    (never `backups/` or other paths), and commit with subject
    `feat: deploy space chatter custom file`, a blank line, then
    `Co-authored-by: <co-author>` (the flag value is the trailer value after
    `Co-authored-by: `, formatted `🤖 <harness> (<models>) <email>`). No
    timestamped backup is made. If git add/commit fails, restore the previous
    live bytes, unstage the live path best-effort, and refuse with error/fix.
    With auto-commit off, write the live file and make no commit (runtime
    repo left dirty for the agent to commit and push). Unchanged live bytes
    (family == live): no write, no backup, no commit, success.
  - Non-git runtime folder: if the existing live file is non-empty, back it
    up to `<state_dir>/backups/EDCoPilot.SpaceChatter.Custom.<YYYYMMDDTHHMMSS>.txt`
    (UTC; collision suffix `-1`, `-2`, ...); a missing or 0-byte live file is
    not backed up. Write the family bytes verbatim. Unchanged live bytes:
    no write and no backup.
  - `PushResult` gains `commit_hash: str | None = None`,
    `unchanged: bool = False` and `runtime_repo: bool = False`;
    `push_family(family_path, live_path, backup_dir, *, auto_commit=True,
    co_author=None)`. `PushError(error, fix)` carries the refusals.
  - CLI `push --co-author <value>` prints `edcsc: pushed <N> conversation(s);
    runtime commit: <short-sha>` for a git commit, `...; backup: <path>` for
    a non-git backup, `...; no previous live content to back up` for a
    missing/empty live file, `...; auto-commit disabled: commit the live file
    in the runtime repository` when the commit is gated off, and `edcsc: live
    file already up to date (<N> conversation(s)); no backup or commit` for
    an unchanged live file. `doctor` reports a `runtime repo` line: `OK` when
    git-backed (with auto-commit on/off), `WARN` when not (backups used).
- Per-block provenance lives in the manifest (see Rules model), not in
  comments: `write` stores the resolved `prompted_by`, `model` and
  `thinking_level` per manifest block; `content` returns provenance from the
  manifest when it is synced; `load_manifest` still accepts older manifests
  whose entries have no `provenance` (loaded as `None`). Provenance strings
  accept any non-empty text (e.g. `provider/model#variant` in `model`) since
  they are JSON values, not a parenthesised comment.
- The parser ignores `<!--` comment lines only so it can flag them (and so
  legacy files parse); attribution parsing from comments,
  `_AUTHORED_BY_RE`, `Block.attribution`, the `_check_attribution` warning,
  and the comment-regex character restriction on provenance fields are
  removed. The two-line attribution pair is no longer written anywhere in
  the Space Chatter files.
- Sibling shares: `assets/generated-readme.md` is updated in all three
  skills to the same new bytes (new destination row, `edcsc.py push`
  instructions, space-chatter note), and `tests/test_assets/test_generated_readme.py`
  is extended accordingly.
- Default rules file values before configuration: `total_conversations=null`,
  `min_turns=2`, `max_turns=6`, `themes=[]`, `tone=[]`, `banned_words=[]`,
  `lore_sources=[]`, `canon_as_reality=true`, `language="English"`.
  Generation requires a configured, valid rules plan. A legacy rules file
  carrying `replace_shipped` loads through unknown-key tolerance and drops it
  on the next save.
- Built-in canon meta-term ban (when `canon_as_reality` is true): case-
  insensitive word-boundary matches for `Elite Dangerous`, `game`, `gamer`,
  `gaming`, `player`, `players`, `simulation`, `simulated`, `NPC`, `NPCs`,
  `respawn`, `gameplay`, `developer`, `developers`. Documented in
  `references/format.md`.
- `validate` requires valid configure rules; a missing target file is treated
  as an empty file and therefore produces findings (total mismatch, etc.).
- Preview samples may be kept as part of the final set (they count toward
  the theme targets).

## Domain format (the rules the validator enforces)

Authority: EDCoPilot wiki `custom_space_chatter` (fetched 2026-12-25), the
shipped `C:\EDCoPilot\working\EDCoPilot.SpaceChatter.txt` sample, and the
human's 2026-12-26 test finding that EDCoPilot does not allow comment lines
in the Space Chatter custom file, together with the human's direction that
the generated file in the content repository be comment-free too for easy
copy-paste. Neither file carries comments; provenance is stored in the
manifest JSON.

- File: `<EDCoPilot root>\User custom files\EDCoPilot.SpaceChatter.Custom.txt`.
- A conversation block:

  ```
  [example]
  [<ship1>] text
  [<stationname>] text
  [\example]
  ```

  `[example]` and `[\example]` exact (surrounding whitespace tolerated);
  every line in a block is `[<speaker>] message`; blank lines are ignored.
  Comment lines are not allowed anywhere: the validator reports each
  `<!--` comment line as the error `comment_forbidden` (the parser ignores
  comment lines so one stray line does not cascade into structural errors).
  No content is allowed outside blocks except blank lines.
- Speakers allowed: `[<ship1>]`, `[<ship2>]`, `[<ship3>]`, `[<ship4>]`,
  `[<stationname>]` (case-insensitive validation, lowercase in generated
  content).
- Tokens in message text: wiki set `<cmdrname>`, `<cmdraddress>`,
  `<myshipname>`, `<fuellevels>`, `<starsystem>`, `<randomstarsystem>`,
  `<stationname>`, `<fcCaptain>`; plus any token found in the shipped
  master file (e.g. `<callsign>`, `<othercallsign>`, `<flightnum>`,
  `<localdestination>`, `<mycallsign>`, `<shipcorporation>` in the 2026-12
  master). Every `<name>` in message text must resolve case-insensitively.
- Conditions: leading parenthesised tokens in message text, allowed set
  `(not-station)`, `(not-planet)`, `(not-deep-space)`. Unknown leading
  parenthesised tokens are errors; parenthetical text later in a sentence is
  not treated as a condition (the master contains `(edited)` in prose).
- `REPLACE` is not valid in Space Chatter files: EDCoPilot has no replace
  keyword there (wiki + human test 2026-12-26); the custom file always
  supplements the shipped chatter. A non-comment line whose stripped form is
  exactly `REPLACE` (inside or outside a block) is the error
  `replace_forbidden`, and the writer never emits it. The first line of a
  non-empty file is the first `[example]` block.
- Comment lines are **not allowed in either file**: EDCoPilot's SpaceChatter
  parser rejects them (human test, 2026-12-26) and the repo family file is
  kept copy-pasteable (human direction). The writer renders no comment lines;
  `validate` reports every `<!--` line in the generated or live file as the
  error `comment_forbidden`. The two-line attribution comment pair and the
  `attribution_missing` warning are retired; provenance lives in the manifest
  instead (below).
- Dialogue lines are printable ASCII (0x20–0x7E). UTF-8 without BOM on
  output; reads tolerate a BOM (`utf-8-sig`).
- Exact duplicate conversation content (normalised message lines) is an
  error.
- Turn bounds: each block's count of speaker lines must be within
  `[min_turns, max_turns]`; total blocks must equal
  `total_conversations`; per-theme counts (from the manifest) must equal
  the resolved targets.
- Output newline style: preserve the existing generated family file's
  dominant newline; a new file uses `os.linesep`. `push` writes the family
  file's bytes verbatim (no translation; the family file has no comments).
  Manifest/rules JSON are LF UTF-8.

## Manifest provenance (replaces attribution comments)

The two-line attribution comments are not written to either Space Chatter
file. Per-block provenance is recorded in the manifest instead, so the
attribution record survives while the content stays copy-pasteable:

```json
{
  "version": 1,
  "blocks": [
    {
      "theme": "traffic-control",
      "fingerprint": "<sha256 hex>",
      "provenance": {
        "prompted_by": "CMDR Example",
        "model": "opencode/deepseek-v4.1-flash#high",
        "thinking_level": "high"
      }
    }
  ]
}
```

- `provenance` is written by `write` for every block: `prompted_by` from the
  payload or the content config's `[commander].name`, then `unknown`; `model`
  and `thinking_level` from the block's effective payload provenance. Values
  are strings normalized like the sibling writer's comment fields (CR/LF to a
  space, strip, blank to `unknown`); any characters are allowed otherwise
  (`model` may contain `#` or parentheses).
- `load_manifest` accepts older entries with no `provenance` key or null
  (loaded as `None`); a present provenance must be an object with the three
  non-empty string fields or `ManifestError` is raised.
- `content` returns each block's `provenance` from the manifest when
  `manifest_synced` is true (otherwise `None`). Top-up re-emits existing
  blocks with their manifest provenance; a legacy block with no recorded
  provenance needs explicit provenance or a full rewrite.
- Manifest validation errors still cover block count, fingerprint mismatch,
  unknown themes and theme counts; provenance is metadata, not part of the
  fingerprint.

## Rules model

`context/space-chatter/edcopilot-space-chatter.rules.json` keys in order:

```json
{
  "total_conversations": 20,
  "min_turns": 2,
  "max_turns": 6,
  "themes": [
    {
      "name": "traffic-control",
      "description": "Routine arrivals, departures and traffic control exchanges.",
      "lore": "",
      "count": 8,
      "percent": null
    },
    {
      "name": "local-lore",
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

- A theme has a unique non-empty `name`, non-empty `description`, string
  `lore`, and **exactly one** of `count` (integer ≥ 0) or `percent` (number,
  0 < percent ≤ 100). The unused one is `null`.
- Target resolution (`resolve_targets`): fixed counts take their number;
  percent themes take `total_conversations * percent / 100`, floored, and
  the remaining slots are distributed one each by largest fractional
  remainder (ties by declaration order). The plan is valid only when the
  fixed counts plus the exact percentage shares equal
  `total_conversations` (tolerance 1e-9) and the allocation is exact
  (leftover 0). Invalid plans produce an `error:` + `fix:` pair telling the
  user how many conversations are unallocated/over-allocated.
- Validation of configured rules (`rules_problems`): total positive int;
  1 ≤ min_turns ≤ max_turns; themes non-empty, names unique, valid entries;
  targets resolve exactly; language non-empty string;
  `canon_as_reality` boolean; list fields are lists of strings.
- **Top-up preconditions (never trim):** top-up is the default update mode,
  but it is only possible when the existing generated content already fits
  the rules: every existing block's manifest theme exists in the rules, every
  existing theme count is ≤ its resolved target, and the existing total is ≤
  `total_conversations`. When existing content exceeds a target, uses a theme
  removed from the rules, or the rules reduce the plan, the skill must not
  delete blocks: it reports the exact conflicts and asks the human to choose
  either a full rewrite or adjusted rules targets/themes, then continues.
  `validate` and `write` remain strict — exact equality with the targets and
  total is required (over-target is an error finding), so no top-up payload
  can be written against an over-target existing set.
- The manifest (`context/space-chatter/edcopilot-space-chatter.manifest.json`)
  carries `version`, each block's `theme`, `fingerprint` and `provenance` (see
  Manifest provenance above).

  `fingerprint` = sha256 of the UTF-8 `"\n".join(line.strip() for line in
  block_lines)` — the block's speaker lines exactly as rendered (speaker
  prefix, conditions, text). Validator errors when the manifest is missing,
  corrupt, its block count differs from the file, a fingerprint does not
  match the parsed block, a theme is unknown, or per-theme counts differ
  from the targets. `--live` validation uses the manifest if present (with a
  warning if absent).

## CLI (`python <skill-dir>/scripts/edcsc.py <command>`)

Uniform exit codes: **0 success, 1 refused/findings, 2 usage error**
(message on stderr, nothing on stdout). `--help` carries examples. Commands:

| Command | Purpose |
|---|---|
| `doctor` | Environment/path checks, including a `runtime repo` line (`OK` when the custom files folder is a git repository, with auto-commit on/off; `WARN` when not, noting non-git backups). `OK`/`FAIL` lines (`fix:` hints under failures), bare `WARN` lines that never move the exit code. Exit 1 on any FAIL. |
| `rules show` | Print the rules JSON (schema order, indent 2); defaults when missing. Corrupt → exit 1. |
| `rules set <key> <value>` | Set scalar key (`total_conversations`, `min_turns`, `max_turns`, `canon_as_reality`, `language`); other keys (including the retired `replace_shipped`) are usage errors. Creates the file from defaults when missing; saves atomically. Type failures are usage errors (2); range refusals are diagnosed refusals (1). |
| `rules list-set <key> [<item> ...]` | Replace a list key (`tone`, `banned_words`, `lore_sources`) with the given items; no items clears the list; other keys are usage errors (2); blank items are refused (1). This is how the interview persists tone, banned words and lore sources. |
| `rules theme-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>]` | Add a theme; duplicate name refuses (1); missing/both amount flags is a usage error (2). |
| `rules theme-edit <name> [--description <text>] [--lore <text>] (--count <n> \| --percent <p>)` | Edit an existing theme in place (declaration order preserved); at least one of description/lore/count/percent is required (usage error 2 otherwise); switching amount clears the other one; unknown name refuses (1); both amount flags is usage error (2); renaming is not supported (remove + add). |
| `rules theme-remove <name>` | Remove a theme; unknown name refuses (1). |
| `rules targets` | Print the resolved target table; exit 1 with stderr findings when the plan is incomplete/invalid. |
| `validate [--live]` | Validate the generated family file (default) or live custom file (`--live`) against rules, manifest, and token inventory. Any comment line is the error `comment_forbidden` and any `REPLACE` line is the error `replace_forbidden` in either file. Findings `error:`/`warning:` on stderr; exit 1 on any error, 0 otherwise. A missing file validates as empty. |
| `content` | Print JSON of the generated content for maintenance: `present`, `family_path`, `blocks` (`theme`, `lines`, `provenance`), `themes` counts, `manifest_synced`. Missing family → `present: false`, exit 0. Corrupt/unparseable → error stderr, exit 1. |
| `write --payload <file\|->` | Validate the payload against rules and write the generated family file + manifest + refresh `generated/README.md`. Invalid payload/rules → aggregated `error:`/`fix:` lines, exit 1, nothing written. |
| `push [--co-author <value>]` | Validate the generated family file (comment-free, like the live target), then deploy the family bytes verbatim to the live custom file: when the live file's folder is a git repository, commit the changed live file there (subject `feat: deploy space chatter custom file` + `Co-authored-by:` trailer; `--co-author` required; dirty runtime tree or missing co-author refuses before writing; no timestamped backup; `EDCSC_AUTO_COMMIT=false` writes without committing); otherwise back up non-empty previous live content under `<state_dir>/backups/` (missing/empty skipped). Unchanged live file is a no-op. Missing/invalid family, invalid rules, or dirty/missing-co-author refusals exit 1; usage error 2. |
| `status` | Prose state summary (roots, rules without replace_shipped, generated without a REPLACE marker, manifest, live identical-or-not); exit 0 in every state. |
| `version` | Print `1.0.0`. |

Path/environment resolution (`common/config.py`):

| Variable | Resolution |
|---|---|
| `EDCSC_CONTENT_ROOT` | then `EDCG_CONTENT_DEFINITIONS_ROOT`, then CWD |
| `EDCSC_EDCOPILOT_ROOT` | then `EDCG_EDCOPILOT_ROOT`, then `<content root>/edcopilot-customization-generator.toml` `[roots].edcopilot`, then `C:/EDCoPilot` |
| `EDCSC_STATE_DIR` | then `<EDCoPilot root>/User custom files` (non-git backups live under `<state_dir>/backups`) |
| `EDCSC_AUTO_COMMIT` | unset/blank → true; `false`/`0`/`no`/`off` (case-insensitive) → false; other values → true. Gates the runtime-repo commit in `push` when the live file's folder is a git repository |

Derived paths: live custom file `<root>/User custom files/EDCoPilot.SpaceChatter.Custom.txt`;
master `<root>/working/EDCoPilot.SpaceChatter.txt`; the three repo paths
above; config `<content root>/edcopilot-customization-generator.toml`.
`prompted_by` provenance fallback is the config's `[commander].name`, then
`unknown`.

## Write payload

```json
{
  "blocks": [
    {
      "theme": "traffic-control",
      "lines": [
        "[<ship1>] text",
        "[<stationname>] text"
      ],
      "provenance": {
        "prompted_by": "CMDR Example",
        "model": "opencode/deepseek-v4.1-flash",
        "thinking_level": "high"
      }
    }
  ],
  "provenance": {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high"
  }
}
```

- The payload is the **complete** conversation set for the family file
  (top-up is assembled by the agent from `content` output plus new blocks).
- `provenance` at top level is the default for blocks lacking their own;
  each block may override it. Every block must end up with provenance with
  non-empty `model` and `thinking_level`; `prompted_by` is optional
  (falls back to config `[commander].name`, then `unknown`).
- Each `lines` entry is one `[<speaker>] message` line; the writer wraps the
  block in `[example]`/`[\example]`, starts the file with the first
  `[example]` block (no `REPLACE` line), and separates blocks with exactly
  one blank line. No comment lines are rendered; the resolved provenance is
  stored in the manifest block entry instead (see Manifest provenance).
- Unknown payload keys are ignored (forward-compatible). Errors are
  aggregated as `(error, fix)` pairs; provenance strings are normalized for
  the manifest (CR/LF to a space, strip, blank → `unknown`) and accept any
  characters otherwise.

## Skill content

`SKILL.md` (under 500 lines) sections: Setup (doctor, roots, close
EDCoPilot before push), Process (numbered spine: resume → interview →
rules → preview gate → compose → write → validate → independent review →
fix/re-review → review gate + push → commit → restart/test), Resume rule
(`edcsc.py status` + `content`), Interview, Preview gate, Independent
review, Write and push, Commit conventions, Human gates, References table.

Reference files (single home per subject):
- `references/format.md` — the domain format above, tokens, conditions, the
  no-comment rule and `comment_forbidden`, the `REPLACE` prohibition and
  `replace_forbidden`, encoding, manifest provenance, the master-file quirks
  (shipped master has its own malformed lines; read-only, token inventory
  only), canon meta-term list.
- `references/workflow.md` — env vars, paths, command/exit-code reference,
  write/push/backup semantics, newline/encoding policy, git/commit rules,
  restart and in-game test gate.
- `references/interview.md` — four phases, one at a time, pre-filled from
  `rules show`: (1) mode & update (top-up default or full rewrite; the
  custom file always supplements shipped chatter and there is no
  append-vs-replace question), (2) content plan (total, min/max turns,
  themes with description/lore/count or percent), (3) voice/tone/banned
  words/lore sources/canon-as-reality
  (default yes)/language, (4) preview gate. Persist scalars via `rules set`,
  themes via `rules theme-add` / `rules theme-edit` / `rules theme-remove`,
  and list rules via `rules list-set`; check with `rules targets`. Before
  generating in top-up mode, check the top-up preconditions (never trim;
  over-target or removed themes stop for the human's rewrite-vs-adjust
  choice).
- `references/writing-brief.md` — how to write conversations that make
  sense: each reply answers the previous line; clear speaker purposes;
  complete exchange with a natural close; station-control protocol voice;
  ships as distinct operators; token substitution fitness; theme and lore
  fidelity; canon-as-reality; variety/no repeated jokes; tone and banned
  words; good/bad examples; sample sizes and turn bounds.
- `references/review.md` — the independent review step: fresh-context
  reviewer, inputs, checklist, finding format/severities (Critical /
  Important / Minor), fix loop (max 3 rounds, unresolved goes to the user),
  fallback when no subagent tool exists (fresh session or explicit
  checklist pass; never self-approve silently).
- `references/lore-sources.md` — where lore comes from: local context repo
  files (`context/systems/*.md`, `context/systems/all.rules.toml`,
  `context/space-chatter/` notes, existing content), the user's play
  history, stable Elite Dangerous canon; do not invent specific dates,
  names or events; Galnet/news is out of scope.

Assets:
- `assets/rules-example.json` — neutral schema example, key order pinned,
  valid targets (4 + 60% of 10).
- `assets/generated-readme.md` — shared byte-identical template, new row
  and instructions.
- `assets/reviewer-prompt.md` — reviewer dispatch template with paths and
  required output format.

## Repo integration

- Update `skills/edcopilot-system-content/assets/generated-readme.md` and
  `skills/edcopilot-canned-phrases/assets/generated-readme.md` to the same
  new bytes; add the new asset in the new skill.
- Update `tests/test_assets/test_generated_readme.py`: three templates
  byte-identical; required substrings include the new mapping and
  `edcsc.py push`; README refresh idempotent across all three skills;
  identity/first-person guards still pass.
- `README.md` lists `edcopilot-space-chatter` (description + use-when
  examples) and the three-skill layout; `docs/backlog.md` item 19 records
  the space-chatter skill landing (chit-chat stays open).
- `.github/workflows/ci.yml` adds `edcsc.py version` and `edcsc.py --help`
  smoke checks.
- New tests under `tests/test_space_chatter/`: config/paths, rules
  load/save/validate/resolve + CLI, parsing/format findings, validation
  (turns, counts, themes, banned/canon words, tokens, conditions, speaker
  tags, ASCII, duplicates, `comment_forbidden` and `replace_forbidden` in
  both files), write
  (rendering with no comments, manifest with provenance, newline/BOM, payload
  errors, top-up preservation via re-emitting existing blocks, rule refusals,
  README refresh), push (whole-file replace; runtime git repo commit with
  subject/trailer and clean tree; dirty-tree and missing-co-author refusals;
  unchanged no-op; auto-commit off; non-git backup naming/collision and
  empty/missing skip; no `backups/` staging; refusal on missing/invalid),
  content command returning manifest provenance, status/doctor/CLI exits,
  skill structure/reference links/version alignment/identity neutrality.
- Sibling behaviour invariant: existing tests stay green; only the shared
  README template bytes and its tests change.

## Delivery

- Work in an isolated worktree on branch `feat/edcopilot-space-chatter`;
  development commits allowed in the worktree.
- After the human's independent test passes, squash the worktree branch
  into a **single commit** on `main` containing the skill, tests, docs
  (spec + plan), README/backlog/CI changes; no pushes to remotes.
- At the pause point, copy `skills/edcopilot-space-chatter/` into
  `CMDR-Skyrunner42-EDCoPilot-Customization-Context/.agents/skills/`
  (gitignored) and tell the human to start an independent agent there and
  invoke the skill for the first test.
