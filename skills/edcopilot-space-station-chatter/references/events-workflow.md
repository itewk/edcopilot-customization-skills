# Station-events workflow and operations reference

One events run is one pass of the loop:

**resume and doctor → interview → rules → preview gate → compose → write →
validate → independent review → review gate and push → commit and push both
repos → restart and test.**

The events rules file makes repeat runs start from "same as last time": every
phase is pre-filled from the persisted rules and confirmed with the human
before anything is generated. Related references:
[`events-format.md`](events-format.md),
[`events-interview.md`](events-interview.md),
[`events-writing-brief.md`](events-writing-brief.md),
[`review.md`](review.md), [`lore-sources.md`](lore-sources.md),
[`workflow.md`](workflow.md) (the shared Space Chatter operations reference).

## Environment variables

Resolution follows the sibling skills' pattern: this skill's variable first,
then the sibling's, then a documented default. An empty value is as good as an
absent one.

| Variable | Resolution |
|---|---|
| `EDCSC_EDCOPILOT_ROOT` | then `EDCG_EDCOPILOT_ROOT`, then the content config `edcopilot-customization-generator.toml` `[roots].edcopilot` (the `[roots]` table's `edcopilot` key; a relative path resolves against the content root), then `C:/EDCoPilot` |
| `EDCSC_CONTENT_ROOT` | then `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory (`cwd`); the content repository's root |
| `EDCSC_STATE_DIR` | then the custom files folder, `<EDCoPilot root>/User custom files`; backups for a non-git runtime folder live under `<state_dir>/backups` |
| `EDCSC_AUTO_COMMIT` | unset or blank → true; `false`/`0`/`no`/`off` (case-insensitive, surrounding whitespace ignored) → false; any other value → true. Gates the runtime-repository commit in `events push` when the live SpeechExtensions custom file's folder is a git repository |

The content config file lives at
`<content_root>/edcopilot-customization-generator.toml`. Its
`[commander].name` is the `prompted_by` fallback when a payload omits
`prompted_by`; a missing, corrupt or blank config reads as absent, never as an
error. Never hardcode a personal path: a machine-specific value belongs in the
environment or in the content config, not in a file this skill writes.

## Paths

| What | Path |
|---|---|
| events rules file (three events keys) | `context/station-events/edcopilot-space-station-chatter.events.rules.json` |
| shared creative-direction rules (Space Chatter rules file) | `context/space-chatter/edcopilot-space-chatter.rules.json` |
| generated events family file | `generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt` |
| shared generated README | `generated/README.md` |
| live SpeechExtensions custom file | `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt` |
| shipped SpeechExtensions master file (read-only) | `<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt` |
| backups (non-git runtime folder only) | `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` |
| content config | `<content root>/edcopilot-customization-generator.toml` |

The events family has no manifest: the rules file and the family file are the
state, and each block's provenance lives in its attribution comment lines. The
live SpeechExtensions custom file is shared with the edcg and edcph skills and
is changed only on an explicit `edcsc.py events push`.

## Events rules model

The rules are two documents with one merged effective view:

- The on-disk **events rules file** stores only the three keys (the three
  events quantities), in this order: `replace_shipped` (bool), `target_total`
  (int or null) and `target_overrides` (ordered list of
  `{"pattern", "count"}` objects).
- The **creative-direction rules are shared with the Space Chatter family and
  live in the Space Chatter rules file**
  (`context/space-chatter/edcopilot-space-chatter.rules.json`): `themes`
  (with the five-key shared shape `name`, `description`, `lore`, `count`,
  `percent`), `tone`, `banned_words`, `lore_sources` (lists of strings),
  `canon_as_reality` (bool) and `language` (string). That file keeps its
  unchanged Space Chatter schema; `total_conversations`, `min_turns` and
  `max_turns` remain Space Chatter-only.
- The **merged** effective document has nine keys in this order:
  `replace_shipped`, `target_total`, `target_overrides`, `themes`, `tone`,
  `banned_words`, `lore_sources`, `canon_as_reality`, `language`.
  `edcsc.py events rules show` prints that merged document in schema order
  with indent 2 (shared themes in their five-key shape), defaults when both
  files are missing; a corrupt events file or a corrupt shared Space Chatter
  rules file is a refusal (`error:`/`fix:` naming the file for the shared
  one). The neutral on-disk example is
  [`assets/events-rules-example.json`](../assets/events-rules-example.json).

Defaults before configuration:

- `replace_shipped` is `false` (supplement EDCoPilot's shipped lines); set it
  `true` to write `REPLACE` as the first content line of every block.
- `target_total` is `null` (no default target configured).
- `target_overrides` and `themes` are empty.
- `tone`, `banned_words` and `lore_sources` are empty lists.
- `canon_as_reality` is `true`.
- `language` is `"English"`.

**Legacy tolerance:** other keys in the events rules file — including the
shared `themes`/`tone`/`banned_words`/`lore_sources`/`canon_as_reality`/
`language` keys left by the earlier 2.0.0 draft — are tolerated and ignored
on load and dropped on the next save; only the three events keys are read and
written there.

Semantics:

- **Target resolution:** the effective target for an owned tag is the `count`
  of the first `target_overrides` entry whose `pattern` matches the tag name
  (case-insensitive `fnmatchcase`, both sides lowercased; the list order is
  its precedence), else `target_total`. A target of 0 excludes the tag (no
  block). A configured plan requires an effective target for every owned tag
  (`rules` finding when `target_total` is null and a tag has no override).
- **`target_overrides`:** ordered list of `{"pattern": non-empty string,
  "count": integer >= 0}`; duplicates are allowed but first wins.
- **`themes` (shared):** unique case-insensitive non-empty `name`, non-empty
  `description`, string `lore`, and exactly one of `count` (non-negative
  integer) or `percent` (number greater than 0 and at most 100); the shared
  counts/percents are the theme balance for both families.
- **`tone`, `banned_words`, `lore_sources` (shared):** lists of strings, same
  semantics as the Space Chatter family; `events validate`/`write`/`push`
  check `banned_words` and `canon_as_reality` from the shared file.
- **`canon_as_reality` and `language` (shared):** same as Space Chatter.

### Theme balance

The shared themes' `count`/`percent` allocation is the balance for both
families: Space Chatter allocates `total_conversations` across the themes,
and Station Events allocates its total phrase lines — the sum of the per-tag
effective targets (`target_total` plus `target_overrides`) — across the same
shared themes by the same balance.

- Weights are each theme's `count` when every shared theme uses a count, or
  each theme's `percent` when every theme uses a percent. Mixed count and
  percent themes convert the percent shares with `total_conversations`
  (`total_conversations * percent / 100`); mixed kinds with no
  `total_conversations` is a finding.
- Shares are weight / sum(weights); the weight sum must be greater than zero.
- Per-theme event quota is `floor(total * share)` with the leftover
  distributed one each by largest fractional remainder (ties in declaration
  order), so the quotas sum exactly to the events phrase total.
- `edcsc.py events rules targets` prints the per-tag table and summary, then
  the theme balance: one line per shared theme in declaration order,
  `edcsc: theme <name>: <quota> phrase(s) (count N)` or
  `(percent P)`, then `edcsc: themed phrases: <sum>/<phrase_total>`. It exits
  1 with `error:`/`fix:` findings when an owned tag lacks an effective target,
  the shared themes are missing, a theme sets neither count nor percent, the
  weights sum to zero, or mixed kinds lack `total_conversations`.
- The balance is a planning and review rule, not a validator finding: the
  events file format has no per-line theme field, so `events validate`/`write`
  do not check theme quotas; the interview, writing brief and independent
  reviewer use the quotas from `events rules targets`.

## Commands and exit codes

Uniform exit codes: **0 success, 1 refused/findings, 2 usage error** (a usage
error's message goes to stderr, so stdout stays parseable). Run commands from
the content root as `python <skill-dir>/scripts/edcsc.py <command>`.

| Command | What it does | Exit codes |
|---|---|---|
| `edcsc.py doctor` | shared with Space Chatter: existing checks plus the events family — `events rules` (WARN when missing, FAIL with a `fix:` hint when corrupt), `events generated` (WARN when missing, existence-checked only), `speech extensions master` (WARN when missing; token/voice checks degrade), `speech extensions live` (WARN when missing), and the existing `runtime repo` line. `OK`/`FAIL` lines carry indented `fix:` hints under `FAIL`; bare `WARN` lines never move the exit code | 0 all pass, 1 any `FAIL` |
| `edcsc.py events rules show` | prints the merged nine-key events rules JSON (three events keys plus the shared keys from the Space Chatter rules file, shared themes in their five-key shape; schema order, indent 2), defaults when missing | 0 success, 1 corrupt events or shared rules |
| `edcsc.py events rules set <key> <value>` | sets one scalar key: `replace_shipped` and `target_total` in the events rules file, `canon_as_reality` and `language` in the shared Space Chatter rules file; other keys (including `target_overrides` and `themes`) are usage errors; creates the target file from defaults when missing; saves atomically; prints `edcsc: <key> = <json value>` | 0 success, 1 range/blank refusal or corrupt shared rules, 2 type/unknown-key usage |
| `edcsc.py events rules list-set <key> [<item> ...]` | replaces a shared list key (`tone`, `banned_words`, `lore_sources`) in the Space Chatter rules file with the given items; no items clears the list; blank items are refused | 0 success, 1 refusal or corrupt shared rules, 2 unknown-key usage |
| `edcsc.py events rules target-add <pattern> <count>` | appends a target override to the events rules file (`count` is a non-negative integer); prints `edcsc: target override: <pattern> = <count>` | 0 success, 1 blank pattern or negative count, 2 non-integer count usage |
| `edcsc.py events rules target-remove <pattern>` | removes the first target override matching the pattern exactly from the events rules file | 0 success, 1 unknown pattern |
| `edcsc.py events rules targets` | prints the resolved per-tag target table (`edcsc: <tag>: <target> (override: <pattern>` or `default)`, then `edcsc: <N> tag(s), <M> phrase(s)`), then the shared theme balance (`edcsc: theme <name>: <quota> phrase(s) (count N`/`percent P)`, then `edcsc: themed phrases: <sum>/<phrase_total>`) or aggregated `error:`/`fix:` findings | 0 valid balanced plan, 1 incomplete/invalid or unbalanceable plan |
| `edcsc.py events rules theme-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>]` | adds a shared theme to the Space Chatter rules file (count or percent required); prints `edcsc: added theme: <name>` | 0 success, 1 duplicate name, blank text, bad range or corrupt shared rules, 2 missing/both amount flags or missing description usage |
| `edcsc.py events rules theme-edit <name> [--description <text>] [--lore <text>] [--count <n> \| --percent <p>]` | edits a shared theme in place in the Space Chatter rules file (at least one option required; `--count` clears percent, `--percent` clears count) | 0 success, 1 unknown name, blank text, bad range or corrupt shared rules, 2 no options/both amounts usage |
| `edcsc.py events rules theme-remove <name>` | removes a shared theme by case-insensitive name from the Space Chatter rules file | 0 success, 1 unknown name or corrupt shared rules |
| `edcsc.py events validate [--live]` | validates the generated events family file (default) or the live SpeechExtensions custom file (`--live`); findings print as `error:`/`warning:` lines on stderr; a missing target validates as empty; `--live` checks only this skill's attributed blocks, ignores edcg/edcph/user content, reports an owned tag block without this skill's attribution as `tag_conflict`, and does not require owned tags absent from live | 0 clean (warnings do not fail), 1 any error finding, 2 usage |
| `edcsc.py events content` | prints the generated events content as one JSON document: `present`, `family_path`, `blocks` (each `tag`, phrase `lines` with `REPLACE` excluded, `provenance`), and `tags` phrase counts per tag; a missing family is `present: false`; a parser finding (including a missing or invalid attribution pair) prints findings on stderr and exits 1 with no JSON | 0 success (including missing family), 1 corrupt/unparseable (repair the pair or do a full rewrite), 2 usage |
| `edcsc.py events write --payload <file\|->` | validates the payload against the events rules, renders the blocks (attribution pair, `@Tag`, optional `REPLACE`, lines), runs the same content validation as `events validate`, writes the generated events family file atomically and refreshes `generated/README.md`; invalid payloads print aggregated `error:`/`fix:` lines and write nothing; prints `edcsc: wrote <N> tag block(s), <M> phrase(s); file: <path>` | 0 success, 1 refusal, 2 usage |
| `edcsc.py events push [--co-author <value>]` | re-validates the generated events family file (any error finding or invalid/missing rules refuses before any write, backup or commit), then surgically reconciles its blocks into the live `EDCoPilot.SpeechExtensions.Custom.txt` (see below) | 0 success, 1 refusal, 2 usage |
| `edcsc.py events status` | five prose lines: content root, EDCoPilot root, events rules (`not configured`, `invalid` with the first problem — including a corrupt shared Space Chatter rules file — or `configured (<N> tag(s) targeted, <M> override(s), replace`/`supplement)`), events generated (`missing`, `invalid` with the first problem, or `<N> tag(s), <M> phrase(s)`), events live (`missing`, `in sync with generated (<N> block(s))`, or `differs from generated`) | always exits 0 |
| `edcsc.py version` | prints `4.0.1` | 0 |

## Write payload

The events payload is the **complete content set** for the events family file
(top-up is assembled by the agent from `events content` output plus new
lines):

```json
{
  "blocks": [
    {
      "tag": "StationChatterDockingRequest",
      "lines": [
        "(ignore_if_economy)Control, this is <callsign>. Requesting docking clearance."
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

- Each block: non-empty `tag` naming one of the 34 owned tags, non-empty
  `lines` list of non-empty strings (blank-after-strip lines and embedded
  CR/LF are rejected; lines starting with `<!--` or `@` are rejected), optional
  per-block `provenance`; top-level `provenance` is the fallback for blocks
  lacking their own.
- Every block needs effective provenance with non-empty `model` and
  `thinking_level`; `prompted_by` falls back to the content config's
  `[commander].name`, then `unknown`. Values are normalised like the sibling
  writer: each CR and LF becomes a space, the value is stripped, and a blank
  value reads `unknown`.
- The writer rejects duplicate tag blocks, unknown tags, and any block whose
  tag has effective target 0; required targets missing from the payload are
  `count_tag` findings via the content validation. Unknown payload keys are
  ignored (forward compatible). Errors are aggregated as `error:`/`fix:`
  pairs.
- `lines` are phrase lines only; the writer inserts `REPLACE` as the first
  content line of every block when `rules.replace_shipped` is true. `events
  write` renders attribution pair + `@Tag` + (optional `REPLACE`) + lines per
  block in the payload's tag order, validates the rendered text with the same
  validator as `events validate`, writes the family file atomically (UTF-8
  without BOM, preserving the existing family file's dominant newline; a new
  file uses `os.linesep`), and refreshes `generated/README.md`
  byte-identically. There is no manifest for the events family.

## Write, push, surgical merge and runtime deploy

`edcsc.py events push --co-author "<value>"` re-validates the family file
first; any error-level finding (or invalid/missing rules) refuses before any
write, backup or commit. The live target is `<EDCoPilot root>/User custom
files/EDCoPilot.SpeechExtensions.Custom.txt`; its folder is the runtime
repository when a `.git` entry sits directly in it (same detection as the
Space Chatter family; no parent-directory search).

**Surgical reconciliation** of the owned tags:

- Family block for an owned tag whose live tag block is absent → append the
  block (attribution pair, tag line, optional `REPLACE`, lines) at EOF.
- Family block for an owned tag whose live tag block carries this skill's
  attribution pair → replace the live region (attribution pair, tag line and
  content lines up to the next `@` line / comment line / EOF) in place with
  the family rendering.
- An owned tag with an existing live block **without** this skill's
  attribution → refuse (`error:`/`fix:` naming the tag and the line), leaving
  live untouched; the user resolves the conflict (manual edit or another
  skill's block).
- A duplicate live block attributed to this skill for the same owned tag →
  refuse (`error:`/`fix:` naming the tag, the duplicate line and the first
  line), leaving live untouched; the user removes one duplicate block by hand.
- An owned tag with a block attributed to this skill in live but absent from
  the family file (target 0) → remove that block (its owned region, below)
  and collapse the blank separation at the removal site, because the family
  file is this skill's complete set for the owned tags.
  The owned region replaced or removed for a live owned tag is precise: it
  starts at the two attribution comment lines directly above the tag line
  (the validated pair — the last two lines of a consecutive comment run when
  other comments sit above it), includes the tag line and its content lines,
  and stops at the first blank line, the next `@` line, the next comment
  line, or EOF. That matches the parser's block boundary: a blank line closes
  a block, so a loose content line after a blank line is outside any block
  and outside the owned region; a user comment placed directly above the
  attribution pair is also outside the owned region. Both are preserved
  verbatim.
- Every other line — edcg's `System-Colonization` blocks, edcph's
  `NPC-Phrases` blocks, user header, user-defined tokens, foreign comments
  outside the owned attribution pair, loose content lines after a blank line,
  and blank lines outside the owned region — is preserved verbatim; the
  file's dominant newline style is preserved; output is UTF-8 without BOM;
  writes are atomic (temp sibling + `os.replace`).
- If the reconciled result equals the current live bytes → no-op: no write,
  no backup, no commit, exit 0, and the CLI prints `edcsc: live
  station-events blocks already up to date (<N> block(s)); no backup or
  commit`.

**Runtime repository** (live folder is git-backed), same contract as the
Space Chatter push:

- A dirty runtime tree refuses before writing (`git status --porcelain
  --untracked-files=all` non-empty: commit, stash or remove those changes
  first; push stages only the live file and never sweeps unrelated changes).
- With auto-commit on, `--co-author` is required and must be a single line
  with no CR/LF; its value is the trailer text after `Co-authored-by: `, e.g.
  `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`.
- The live file is written atomically and committed alone with subject
  `feat: deploy station events custom file`, a blank line, then
  `Co-authored-by: <value>`. No timestamped backup is made there: git history
  is the rollback.
- A failed stage or commit restores the previous live bytes (or removes a
  newly created live file), unstages the live path best-effort, and refuses.
- With `EDCSC_AUTO_COMMIT` set to `false`/`0`/`no`/`off` (case-insensitive),
  push writes the live file without committing, leaving the runtime
  repository dirty for the agent to commit and push manually.
- The `edcsc` scripts are stdlib-only Python; push calls `git` via stdlib
  `subprocess` (argument lists only). `git` must be on `PATH` and the runtime
  repository needs `git user.name` and `user.email`. The scripts never commit
  the content repository.

**Non-git runtime folder:** if the existing live file is non-empty, push backs
up its exact bytes (BOM and newlines included) to
`<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`
(UTC, same-second collision suffix `-1`, `-2`, ...), then writes atomically; a
missing or 0-byte live file is not backed up.

**Push output lines:**

- `edcsc: pushed <N> tag block(s); runtime commit: <short-sha>`
- `edcsc: pushed <N> tag block(s); auto-commit disabled: commit the live file
  in the runtime repository`
- `edcsc: pushed <N> tag block(s); backup: <path>`
- `edcsc: pushed <N> tag block(s); no previous live content to back up`
- `edcsc: live station-events blocks already up to date (<N> block(s)); no
  backup or commit`

### Top-up preconditions and provenance ruling

**Top-up preconditions (never trim).** Read `edcsc.py events content` first;
every existing block's tag must have an effective target at least its existing
line count, and tags with target 0 must have no existing block. If existing
content exceeds a target or a tag's target became 0 (or a tag was removed from
the rules), do not delete lines: stop and ask the human to choose either a
full rewrite or adjusted rules targets, then continue. Never trim.

**Top-up provenance ruling.** A block carried over unchanged keeps its parsed
provenance from `events content`; a block whose content changed (lines added,
removed or edited) is stamped with the current payload's provenance, because
the attribution pair is a retrospective record of the model that last wrote
that block. Adding lines to an existing tag block therefore makes it a
modified block that takes the current session's provenance; untouched blocks
keep theirs. A block whose attribution pair is missing or unparseable is a
parser finding (`attribution_missing` or `attribution_invalid`): `events
content` refuses — it prints the findings on stderr and exits 1 with no JSON,
as does the rest of the family parser. Repair the attribution pair (the exact
two-line form naming this skill) or do a full rewrite; a top-level payload
`provenance` must not silently stamp the current session's attribution onto
blocks it did not author.

## Newline, BOM and encoding policy

- Output is UTF-8 without BOM. Every read (family, live, master, rules,
  payload file) uses `utf-8-sig`, so a BOM on input is tolerated rather than
  diagnosed. Bytes that are not valid UTF-8 are the error `encoding`.
- Content lines are printable ASCII (`0x20`–`0x7E`); attribution comment lines
  may carry the 🤖 emoji. Windows newlines (CRLF) and LF input are both read;
  the family writer preserves the existing family file's dominant newline (a
  new file uses `os.linesep`), and push preserves the live file's dominant
  newline (`os.linesep` when the live file is missing).
- The rules JSON file is written atomically, UTF-8 without BOM, with LF line
  endings and schema key order.

## EDCoPilot closed for push, restart and test

EDCoPilot loads the SpeechExtensions custom file at startup. EDCoPilot must
be closed before `edcsc.py events push` writes the live file; closing it is
the user's action. Ask the user to close EDCoPilot before running
`edcsc.py events push`, and ask them to restart EDCoPilot afterwards so the
new station events load.

After the push, commit the content repository and push both repositories'
commits to their remotes: the content repository's commit and, when the
runtime folder is git-backed, the runtime repository's commit (if
`EDCSC_AUTO_COMMIT` was off, commit and push the runtime live file manually).

Then ask the user to run the in-game test: test station events in game (the
in-game test gate) and confirm the lines are heard at a station before calling
the run complete. If something is wrong, `edcsc.py events validate --live`
checks the deployed file. Roll back through the runtime repository's git
history when the runtime folder is git-backed (push made no backup there); in
a non-git folder, the backup under `<state_dir>/backups/` holds the previous
non-empty bytes for a rollback.

## Git flow

There are two repositories:

- the **content repository** (the content root): the events rules file under
  `context/station-events/*`, the generated events family file
  `generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`, and the
  refreshed `generated/README.md`;
- the **runtime deployed-output repository**:
  `<EDCoPilot root>/User custom files`, when that folder itself is a git
  repository tracking the live custom files (detected by a `.git` entry
  directly in the folder; no parent search).

**Content repository.** After a write or push that changed them, the agent
commits `context/station-events/edcopilot-space-station-chatter.events.rules.json`,
`generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt` and the
refreshed `generated/README.md`; when a shared-edit command changed it, also
commit `context/space-chatter/edcopilot-space-chatter.rules.json` (the
creative-direction rules live there and are shared with Space Chatter), using
a conventional subject such as
`feat: station events — <summary>` or `fix: station events — <summary>`, and
ends the commit message with the single attribution trailer in the final
paragraph separated by one blank line:
`Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`. Never commit
the live SpeechExtensions custom file or the backups under
`<state_dir>/backups/` to the content repository. Push the content
repository's commits to its remote.

**Runtime deployed-output repository.** When the live folder is git-backed,
`edcsc.py events push --co-author "<value>"` commits the changed live file
there with subject `feat: deploy station events custom file`, a blank line,
then `Co-authored-by: <value>`. No timestamped backup is made there: git
history is the rollback. The runtime tree must be clean before push, the
backups directory is never staged or committed, and with
`EDCSC_AUTO_COMMIT=false` the agent commits and pushes the live file manually.
After the push, push the runtime repository's commit to its remote.

## Events status and doctor

- `edcsc.py events status` always exits 0 and prints five prose lines:
  `content root`, `edcopilot root`, `events rules` (`not configured`,
  `invalid` with the first problem, or `configured (<N> tag(s) targeted, <M>
  override(s), replace`/`supplement)`), `events generated` (`missing`,
  `invalid` with the first problem, or `<N> tag(s), <M> phrase(s)`), and
  `events live` (`missing`, `in sync with generated (<N> block(s))`, or
  `differs from generated`, comparing the skill's attributed blocks in live
  with the family rendering). Corrupt rules (events or the shared Space
  Chatter rules file), invalid generated files and unreadable or conflicting
  live content are reported in their line, never an exception.
- Every events command that reads rules refuses a corrupt shared Space
  Chatter rules file with `error:`/`fix:` naming the file (exit 1); `events
  status` reports it in prose and still exits 0.
- Shared `doctor` adds the events checks below the Space Chatter ones:
  `events rules`, `events generated`, `speech extensions master` and
  `speech extensions live`. Missing optional files are bare `WARN` lines; a
  corrupt events rules file is a `FAIL` with a `fix:` hint; the events
  generated file is existence-checked only (`OK` present / `WARN` missing); a
  missing SpeechExtensions master is a `WARN` (token/voice checks degrade).
  Environment essentials stay `FAIL` as today.
