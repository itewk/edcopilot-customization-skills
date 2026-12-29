# Workflow and operations reference

One run is one pass of the loop:

**resume and doctor → interview → rules → preview gate → compose → write →
validate → independent review → review gate and push → commit and push both
repos → restart and test.**

The rules file makes repeat runs start from "same as last time": every phase is
pre-filled from the persisted rules and confirmed with the human before
anything is generated. Related references: [`format.md`](format.md),
[`interview.md`](interview.md), [`writing-brief.md`](writing-brief.md),
[`review.md`](review.md), [`lore-sources.md`](lore-sources.md).

## Environment variables

Resolution follows the sibling skills' pattern: this skill's variable first,
then the sibling's, then a documented default. An empty value is as good as an
absent one.

| Variable | Resolution |
|---|---|
| `EDCSC_EDCOPILOT_ROOT` | then `EDCG_EDCOPILOT_ROOT`, then the content config `edcopilot-customization-generator.toml` `[roots].edcopilot` (the `[roots]` table's `edcopilot` key; a relative path resolves against the content root), then `C:/EDCoPilot` |
| `EDCSC_CONTENT_ROOT` | then `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory (`cwd`); the content repository's root |
| `EDCSC_STATE_DIR` | then the custom files folder, `<EDCoPilot root>/User custom files`; backups for a non-git runtime folder live under `<state_dir>/backups` |
| `EDCSC_AUTO_COMMIT` | unset or blank → true; `false`/`0`/`no`/`off` (case-insensitive, surrounding whitespace ignored) → false; any other value → true. Gates the runtime-repository commit in `push` when the live custom file's folder is a git repository |

The content config file lives at
`<content_root>/edcopilot-customization-generator.toml`. Its
`[commander].name` is the `prompted_by` fallback when a payload omits
`prompted_by` (the value stored in the manifest's per-block `provenance`); a
missing, corrupt or blank config reads as absent, never as an error. Never
hardcode a personal path: a machine-specific value belongs in the environment
or in the content config, not in a file this skill writes.

## Paths

| What | Path |
|---|---|
| rules file | `context/space-chatter/edcopilot-space-chatter.rules.json` |
| manifest | `context/space-chatter/edcopilot-space-chatter.manifest.json` |
| generated family file | `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt` |
| shared generated README | `generated/README.md` |
| live custom file | `<EDCoPilot root>/User custom files/EDCoPilot.SpaceChatter.Custom.txt` |
| shipped master file (read-only) | `<EDCoPilot root>/working/EDCoPilot.SpaceChatter.txt` |
| backups (non-git runtime folder only) | `<state_dir>/backups/EDCoPilot.SpaceChatter.Custom.<YYYYMMDDTHHMMSS>.txt` |
| content config | `<content root>/edcopilot-customization-generator.toml` |

The rules file and manifest live in the content repository beside the system
dossiers; the family file is the deployable artifact under the v2
`generated/<destination>/` layout, where the destination folder name is the
live file's basename without `.txt`. The live file changes only on an explicit
`edcsc.py push`.

## Rules model

The rules file is one JSON document with nine keys in this order:
`total_conversations` (int or null), `min_turns` and `max_turns` (ints,
`1 <= min_turns <= max_turns`), `themes`, `tone`, `banned_words`,
`lore_sources` (lists of strings), `canon_as_reality` (bool) and `language`
(string). Defaults before configuration: `total_conversations` is `null`,
`min_turns` is `2`, `max_turns` is `6`, `themes`, `tone`, `banned_words` and
`lore_sources` are empty, `canon_as_reality` is `true`, and `language` is
`"English"`. Space Chatter has no replace keyword: custom content always
supplements EDCoPilot's shipped chatter (a `REPLACE` line is invalid).

Each theme has keys in order `name`, `description`, `lore`, `count`,
`percent`: `name` is unique (case-insensitive) and non-empty, `description` is
non-empty, `lore` is a string, and exactly one of `count` (integer >= 0) or
`percent` (number, 0 < percent <= 100) is set with the other `null`. Target
resolution: fixed counts take their number; percent themes take
`total_conversations * percent / 100` floored, and the remaining slots go one
each by largest fractional remainder (ties by declaration order). The plan is
valid only when the fixed counts plus the exact percentage shares equal
`total_conversations` and the allocation is exact. `edcsc.py rules targets`
prints the resolved table or `error:`/`fix:` pairs saying how many
conversations are unallocated or over-allocated. `edcsc.py rules show` prints
the JSON in schema order, with defaults when the file is missing. Validation,
generation and `edcsc.py write` require a configured, valid rules plan.

**Shared creative-direction rules.** The themes (with their `count`/`percent`
balance), `tone`, `banned_words`, `lore_sources`, `canon_as_reality` and
`language` keys in this rules file are shared with the station-events family;
Space Chatter's own commands, schema and behaviour are unchanged, and
`total_conversations`, `min_turns` and `max_turns` remain Space Chatter-only.
The events rules file keeps only the three events quantities; the events CLI
merges these shared keys into its effective rules and can edit them in place
through `edcsc.py events rules set`, `edcsc.py events rules list-set`,
`edcsc.py events rules theme-add`, `edcsc.py events rules theme-edit` and
`edcsc.py events rules theme-remove`. Edits through either family's commands
change both families.

The neutral schema example is
[`assets/rules-example.json`](../assets/rules-example.json) (a valid plan:
4 fixed + 60% of 10 = 10).

## Commands and exit codes

Uniform exit codes: **0 success, 1 refused/findings, 2 usage error** (a usage
error's message goes to stderr, so stdout stays parseable). Run commands from
the content root as `python <skill-dir>/scripts/edcsc.py <command>`.

| Command | What it does | Exit codes |
|---|---|---|
| `edcsc.py doctor` | checks Python 3.14+, the content root (writable), the EDCoPilot root, the custom files folder, the master file, the rules file, the generated file and the manifest. After the custom files folder check, a `runtime repo` line reports `OK` when that folder is a git repository (with auto-commit on/off) or a `WARN` when it is not (push keeps timestamped backups under `<state_dir>/backups`). `OK`/`FAIL` lines with indented `fix:` hints under `FAIL`; bare `WARN` lines never move the exit code | 0 all pass, 1 any `FAIL` |
| `edcsc.py status` | five prose lines: content root, EDCoPilot root, rules (`not configured`, `invalid` with the first problem, or `configured (<N> conversation(s), <M> theme(s), turns <min>-<max>)`), generated (`missing`, `invalid` with the first problem, or `<N> conversation(s), manifest synced`/`unsynced`), and live (`missing`, `identical to generated` or `differs from generated`, comparing the live and family file bytes directly); corrupt state is reported in its line | always exits 0 |
| `edcsc.py rules show` | prints the rules JSON (schema order, indent 2), defaults when missing | 0 success, 1 corrupt rules |
| `edcsc.py rules set <key> <value>` | sets a scalar key: `total_conversations`, `min_turns`, `max_turns`, `canon_as_reality`, `language`; creates the file from defaults when missing; saves atomically; prints `edcsc: <key> = <json value>` | 0 success, 1 range refusal, 2 type/unknown-key usage |
| `edcsc.py rules list-set <key> [<item> ...]` | replaces a list key (`tone`, `banned_words`, `lore_sources`) with the given items; no items clears the list; blank items are refused | 0 success, 1 refusal, 2 unknown-key usage |
| `edcsc.py rules theme-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>]` | adds a theme | 0 success, 1 duplicate or bad range, 2 missing/both amount usage |
| `edcsc.py rules theme-edit <name> [--description <text>] [--lore <text>] (--count <n> \| --percent <p>)` | edits a theme in place, preserving declaration order; at least one option is required; switching the amount clears the other; renaming is not supported (remove + add) | 0 success, 1 unknown name or bad range, 2 no options/both amounts usage |
| `edcsc.py rules theme-remove <name>` | removes a theme by case-insensitive name | 0 success, 1 unknown name |
| `edcsc.py rules targets` | prints the resolved target table (`edcsc: <theme>: <target> (...)`, then the total) | 0 valid plan, 1 incomplete/invalid plan with `error:`/`fix:` |
| `edcsc.py validate [--live]` | validates the generated family file (default) or the live custom file (`--live`) against rules, manifest and token inventory; any comment line is `comment_forbidden` and any `REPLACE` line is `replace_forbidden` in either file; findings print as `error:`/`warning:` lines on stderr; a missing file validates as empty | 0 clean (warnings do not fail), 1 error findings, 2 usage |
| `edcsc.py content` | prints the generated content as one JSON document: `present`, `family_path`, `blocks` (`theme`, `lines`, `provenance` from the manifest when synced, otherwise `null`), `themes` counts, `manifest_synced`; a missing family is `present: false` | 0 success (including missing family), 1 corrupt/unparseable, 2 usage |
| `edcsc.py write --payload <file\|->` | validates the payload against the rules and writes the comment-free generated family file, its manifest with per-block provenance and the refreshed `generated/README.md`; invalid payload prints aggregated `error:`/`fix:` and writes nothing | 0 success, 1 refusal, 2 usage |
| `edcsc.py push [--co-author <value>]` | validates the generated family file (a comment line or a `REPLACE` line refuses), then deploys the family bytes verbatim to the live custom file. Git-backed runtime folder: commits the changed live file there (subject `feat: deploy space chatter custom file` + `Co-authored-by: <value>` trailer; `--co-author` required when auto-commit is on; a dirty runtime tree refuses before writing and a missing/blank/multiline `--co-author` refuses when auto-commit is on; no timestamped backup; `EDCSC_AUTO_COMMIT=false` writes without committing). Non-git folder: backs up non-empty previous live content under `<state_dir>/backups/` (missing/0-byte live skipped), then writes. An unchanged live file is a no-op (`no backup or commit`). Output: `edcsc: pushed <N> conversation(s); runtime commit: <short-sha>`, `...; auto-commit disabled: commit the live file in the runtime repository`, `...; backup: <path>`, `...; no previous live content to back up`, or `edcsc: live file already up to date (<N> conversation(s)); no backup or commit` | 0 success, 1 refusal, 2 usage |
| `edcsc.py version` | prints `3.1.0` | 0 |

## Write payload

The payload is the complete conversation set for the family file (top-up
is assembled by the agent from `edcsc.py content` output plus new blocks):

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
        "model": "provider/model",
        "thinking_level": "high"
      }
    }
  ],
  "provenance": {
    "prompted_by": "CMDR Example",
    "model": "provider/model",
    "thinking_level": "high"
  }
}
```

- Top-level `provenance` is the default for blocks lacking their own; each
  block may override it.
- Every block must end up with provenance carrying non-empty `model` and
  `thinking_level`. `prompted_by` is optional: it falls back to the content
  config's `[commander].name`, then `unknown`.
- Each `lines` entry is one `[<speaker>] message` line. The writer wraps the
  block in `[example]`/`[\example]`, starts the file with the first
  `[example]` block (no comment lines and no `REPLACE` line), separates blocks
  with exactly one blank line, and ends the file with one trailing newline.
  The resolved provenance of each block is stored in its manifest entry, not
  in the file, so the family file is comment-free and copy-pasteable.
- Unknown payload keys are ignored (forward-compatible). Errors are aggregated
  as `error:`/`fix:` pairs. CR and LF in provenance values become a space,
  and a blank value reads `unknown`.
- `lines` must be non-empty strings; blank lines are rejected.

## Write, push, runtime commit and backups

`edcsc.py write --payload <file|->` validates the payload schema and the
configured rules, renders the blocks and runs the same content validation as
`edcsc.py validate`; any error-level finding refuses with aggregated
`error:`/`fix:` pairs and writes nothing. On success it writes the generated
family file atomically — `[example]` blocks only, comment-free and
copy-pasteable — and writes the manifest: a JSON object with the required
top-level `"version": 1` key and a `"blocks"` list of one
`{"theme", "fingerprint", "provenance"}` entry per block in file order.
`load_manifest` requires `"version": 1`; `fingerprint` = sha256 of the UTF-8
`"\n".join(line.strip() for line in block_lines)`; provenance is metadata and
not part of the fingerprint. Each block entry carries its resolved provenance:

```json
{
  "version": 1,
  "blocks": [
    {
      "theme": "traffic-control",
      "fingerprint": "<sha256 hex>",
      "provenance": {
        "prompted_by": "CMDR Example",
        "model": "provider/model#high",
        "thinking_level": "high"
      }
    }
  ]
}
```

Older manifests whose entries have no `provenance` key (or `null`) load with
`provenance` as `null`/`None`. On success the write also refreshes
`generated/README.md` byte-identically from
[`assets/generated-readme.md`](../assets/generated-readme.md).

`edcsc.py push [--co-author "<value>"]` re-validates the generated family
file (error findings refuse, including `comment_forbidden` for any comment
line and `replace_forbidden` for any `REPLACE` line; warnings alone do not
block). Every validation refusal happens before deployment, so the live file
and any git repository stay untouched: no live bytes, no backup and no
commit.

Whether the live file's folder (`<EDCoPilot root>/User custom files`) is a
runtime repository is decided by a `.git` entry directly inside that folder
(directory or worktree file; no parent-directory search). Then:

- **Unchanged live file.** When the live bytes already equal the family
  bytes, push is a no-op: no write, no backup, no commit, no dirty-tree
  check, exit 0, and the CLI prints `edcsc: live file already up to date (<N>
  conversation(s)); no backup or commit`.
- **Git-backed runtime repository (auto-commit on, the default).** Push
  creates no timestamped backup. Before any write it refuses (exit 1 with
  `error:`/`fix:`) when `git status --porcelain --untracked-files=all` lists
  any entry (a dirty runtime tree: commit, stash or remove those changes
  first; push commits only the live custom file and never sweeps other
  changes), and when `--co-author` is missing, blank or contains CR/LF. The
  `--co-author` value is the trailer text after `Co-authored-by: `, e.g.
  `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>` (the script prefixes
  `Co-authored-by: `). Push then writes the live file atomically (atomic
  temp sibling + `os.replace`), stages only the live file's relative path
  (never `backups/` or any other path), and commits with subject
  `feat: deploy space chatter custom file`, a blank line, then
  `Co-authored-by: <value>`. The CLI prints `edcsc: pushed <N>
  conversation(s); runtime commit: <short-sha>`. If staging or committing
  fails, push restores the previous live bytes (or removes a newly created
  live file), unstages the live path best-effort (`git reset`), and refuses.
- **Git-backed runtime repository with auto-commit off** (`EDCSC_AUTO_COMMIT`
  set to `false`, `0`, `no` or `off`, case-insensitive). Push still refuses
  a dirty tree, then writes the live file atomically with no commit and no
  backup, leaving the runtime repository dirty for the agent to commit and
  push manually; the CLI prints `edcsc: pushed <N> conversation(s);
  auto-commit disabled: commit the live file in the runtime repository`.
- **Non-git runtime folder.** When the existing live file is non-empty, push
  backs up its exact bytes (BOM and newlines included) to
  `<state_dir>/backups/EDCoPilot.SpaceChatter.Custom.<YYYYMMDDTHHMMSS>.txt`
  — the UTC timestamp is sortable, and a same-second collision takes a `-1`,
  `-2`, ... suffix rather than overwriting an earlier backup. A missing or
  0-byte live file is not backed up: no backup file is created. Push then
  writes the whole live custom file with the family file's bytes verbatim
  (atomic temp sibling + `os.replace`, no merge and no newline or BOM
  translation); this skill owns the whole Space Chatter file, so push never
  merges, and the family file carries no comment lines, so it is
  copy-pasteable and copy-compatible with the live file. The CLI prints
  `edcsc: pushed <N> conversation(s); backup: <path>` or, when nothing was
  backed up, `edcsc: pushed <N> conversation(s); no previous live content to
  back up`.

Any refusal (missing or non-UTF-8 family file, corrupt rules or manifest,
error-level validation findings such as `comment_forbidden` or
`replace_forbidden`, dirty runtime tree, missing/blank/multiline
`--co-author`, unwritable target, failed git stage/commit) exits 1 with
`error:`/`fix:` lines and leaves the deployed state as it was: validation
refusals touch neither live bytes nor git, runtime-repo refusals happen
before writing, and a failed git commit restores the live bytes and unstages
the path. After a push, `edcsc.py status` compares the live and family file
bytes directly and reports `identical to generated` or `differs from
generated`; its rules and generated lines show counts, turn bounds and
manifest sync only. Rollback: in a git-backed runtime repository, revert the
live file through the runtime repository's git history (push made no backup
there); in a non-git folder, restore the previous bytes from the backup
under `<state_dir>/backups/`.

**Top-up preconditions (never trim).** Top-up is the default update mode, but
it is only possible when the existing content fits the rules: read
`edcsc.py content` first, and check that every existing block's theme exists
in the rules, every existing theme count is at most its resolved target, and
the existing total is at most `total_conversations`. If existing content
exceeds a target or uses a theme removed from the rules (or the rules reduce
the plan), do not delete blocks: stop and ask the human to choose either a
full rewrite or adjusted rules targets/themes, then continue. When
re-emitting an existing block in a top-up payload, preserve that block's
`provenance` from `edcsc.py content`; a block whose manifest provenance is
`null` (a legacy manifest) must be given explicit provenance by the human or
agent, or handled with a full rewrite — a top-level payload `provenance` would
otherwise silently stamp the current session's attribution onto blocks it did
not author. `edcsc.py validate` and `edcsc.py write` stay strict — exact
equality with the targets and total is required, so an over-target existing
set cannot be written by a top-up payload.

## Newline, BOM and encoding policy

- Output is UTF-8 without BOM. Every read (family, live, master, rules,
  manifest, payload file) uses `utf-8-sig`, so a BOM on input is tolerated
  rather than diagnosed.
- The generated family file preserves the existing family file's dominant
  newline (CRLF when CRLF is at least as common as LF-only, else LF); a new
  file uses `os.linesep`. `edcsc.py push` writes the family file's bytes
  verbatim, with no translation; the family file has no comment lines, and
  the runtime-repository commit itself does not modify the working file. What
  a later checkout or reset restores can still be affected by a
  CRLF-normalizing git config (`core.autocrlf=true`) or text attributes.
- The rules and manifest JSON files are written atomically, UTF-8 without BOM,
  with LF line endings and schema key order.
- There is no comment-line exemption: comment lines are errors
  (`comment_forbidden`) in either file. Dialogue lines are printable ASCII
  (0x20–0x7E).
- `edcsc.py validate` treats a missing target file as empty text, tolerates a
  BOM (`utf-8-sig`) on input, reports undecodable bytes as an `encoding`
  error, and reports any comment line as `comment_forbidden` and any `REPLACE`
  line as `replace_forbidden` in either the generated or the live file.

## EDCoPilot closed for push, restart and test

EDCoPilot loads the custom file at startup. EDCoPilot must be closed before
`edcsc.py push` writes the live custom file; closing it is the user's action.
Ask the user to close EDCoPilot before running `edcsc.py push`, and ask them
to restart EDCoPilot afterwards so the new chatter loads.

After the push, commit the content repository and push both repositories'
commits to their remotes: the content repository's commit and, when the
runtime folder is git-backed, the runtime repository's commit (if
`EDCSC_AUTO_COMMIT` was off, commit and push the runtime live file manually).

Then ask the user to test the station chatter in game (the in-game test gate):
confirm the lines are heard at a station before calling the run complete. If
something is wrong, `edcsc.py validate --live` checks the deployed file.
Roll back through the runtime repository's git history when the runtime
folder is git-backed (push made no backup there); in a non-git folder, the
backup under `<state_dir>/backups/` holds the previous non-empty bytes for a
rollback (a missing or 0-byte live file had nothing to back up).

## Git flow

There are two repositories:

- the **content repository** (the content root): rules, manifest, generated
  family file, `generated/README.md`, and any notes under
  `context/space-chatter/*`;
- the **runtime deployed-output repository**:
  `<EDCoPilot root>/User custom files`, when that folder itself is a git
  repository tracking the live custom files (detected by a `.git` entry
  directly in the folder; no parent search).

The `edcsc` scripts are stdlib-only Python, but `edcsc.py push` uses the
`git` executable through stdlib `subprocess` (argument lists only, never a
shell) for the runtime repository: dirty-tree status, staging and committing
the changed live file, reading the new short hash, and best-effort unstaging
after a failed commit. `git` must be on `PATH` (which is why the frontmatter
compatibility line names git), and the runtime repository needs
`git user.name` and `user.email` configured. The scripts never commit the
content repository: that commit is the agent's.

**Content repository.** After a write or push that changed them, the agent
commits:

- `context/space-chatter/*` — the rules file
  `context/space-chatter/edcopilot-space-chatter.rules.json` and manifest
  `context/space-chatter/edcopilot-space-chatter.manifest.json` (plus any
  notes kept there);
- the generated family file
  `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`;
- the refreshed `generated/README.md`.

Use a conventional subject:

- `feat: space chatter — <summary>` — new conversations, a new theme, or a
  fresh set;
- `fix: space chatter — <summary>` — a correction to content, rules or
  validation findings.

End the commit message with exactly one attribution trailer, in the final
paragraph separated by one blank line:

`Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`

If a message already carries a `Co-authored-by:` trailer, do not add a second
one. Never commit the live custom file or the backups under
`<state_dir>/backups/` to the content repository. Push the content
repository's commits to its remote after committing.

**Runtime deployed-output repository.** When the custom files folder is
git-backed, `edcsc.py push --co-author "<value>"` commits the changed live
custom file there with subject `feat: deploy space chatter custom file`, a
blank line, then `Co-authored-by: <value>` (the flag value is the trailer
text after `Co-authored-by: `, e.g.
`🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`). No timestamped backup is
made there: git history is the rollback. After the push, the agent pushes the
runtime repository's commit to its remote.

- The runtime tree must be clean before push: `git status --porcelain
  --untracked-files=all` non-empty refuses before writing. Commit, stash or
  remove those changes first; push stages only the live custom file and
  never sweeps unrelated changes.
- `EDCSC_AUTO_COMMIT` (absent/blank or any value other than the false tokens
  → on; `false`/`0`/`no`/`off`, case-insensitive → off) gates the runtime
  commit. With it off, push writes the live file without committing — the
  runtime repository is left dirty for the agent to commit with the same
  subject and trailer and push manually.
- the backups directory (`<state_dir>/backups/`) is never staged or
  committed anywhere. When the runtime folder is not a git repository, push
  keeps the timestamped backup there instead of committing.
