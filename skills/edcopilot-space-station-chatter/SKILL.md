---
name: edcopilot-space-station-chatter
description: "Build and maintain EDCoPilot station speech content for Elite Dangerous across two families: station space chatter conversations for the Space Chatter custom file, and SpeechExtensions station events (station chatter events, station social chatter events, construction chatter events) in the shared speech extension custom file. Interview the player for themes, lore, rules and quantities, choose a top-up update or a full rewrite that replaces the existing generated set, preview samples per theme or major tag, generate content that makes sense, validate it, run an independent review, write the generated family file, and push it into the live custom file — committing the git-backed runtime repository when applicable, else keeping a timestamped backup. Use for a new station chatter or space chatter set, station social chatter, construction chatter, a speech extension events set, a top-up update, a full rewrite, a theme review, or an update and review of EDCoPilot's custom speech files."
license: GPL-3.0
compatibility: Requires Windows (EDCoPilot), Python 3.14+, and git
metadata:
  version: "4.0.0"
---

# EDCoPilot Space and Station Chatter

This skill builds and maintains two EDCoPilot speech families for Elite Dangerous:

| Family | Owns | Live file |
|---|---|---|
| **Space Chatter** (`edcsc.py ...`) | `EDCoPilot.SpaceChatter.Custom.txt`, the whole station space-chatter set, free of comment lines | `EDCoPilot.SpaceChatter.Custom.txt` |
| **Station Events** (`edcsc.py events ...`) | 34 SpeechExtensions station-event tags (station chatter, station social chatter and construction chatter events); each block carries attribution comments above its `@Tag` | `EDCoPilot.SpeechExtensions.Custom.txt` (shared with edcg and edcph) |

Custom content supplements EDCoPilot's shipped chatter (Space Chatter has no replace keyword; the
events family has an optional global `REPLACE` option). Each family keeps its own quantities and
generated family file — Space Chatter's `total_conversations` and `min_turns`/`max_turns`
conversations, Station Events' per-tag targets (`target_total` and `target_overrides`) — while the
creative-direction rules (themes with their count/percent balance, tone, banned words, lore sources,
canon as reality, language) live in the Space Chatter rules file
(`context/space-chatter/edcopilot-space-chatter.rules.json`) and are shared by both families; the
events rules file holds only the three events quantities. `edcsc.py doctor` and the two-repository
push flow are shared. The scripts do
the mechanical parts — rules, parsing, validation, writing, manifests, surgical merge and the deploy
(runtime-repository commit or timestamped backup). The agent's prose carries the rest: the
interview, the content, the review loop and the gates. Crew chatter and deep-space chatter are out
of scope. Galnet- or news-driven chatter is out of scope too — a separate future skill covers it.

**Space Chatter provenance lives in the manifest, not in comments.** No comment lines appear in
either Space Chatter file — the generated family file or the live custom file — because EDCoPilot
rejects comments and the family file must stay copy-pasteable. Each conversation block's provenance
(`prompted_by`, `model`, `thinking_level`) is recorded in the manifest
(`context/space-chatter/edcopilot-space-chatter.manifest.json`) instead. Recorded provenance is a
retrospective record of which model last wrote or updated a block, never an instruction about which
model the current session should use: model selection is the current session's decision, never read
from recorded provenance; when the writer re-emits a block it stores the provenance of the model
that actually made the change. **Station Events provenance lives in the blocks themselves**: the
events family has no manifest, and each block carries attribution comments (`Prompted-By:` and
`Authored-By:` naming this skill and version) directly above its `@Tag` line.

Run every command from the content root as `python <skill-dir>/scripts/edcsc.py <command>`. Each
command's `--help` documents its flags.

## Setup

The skill needs three roots resolved before any work: the content root, the EDCoPilot root, and the
state directory (where backups for a non-git runtime folder live). All resolve from environment
variables with the sibling skill's fallbacks, then documented defaults:

| Variable | Resolution |
|---|---|
| `EDCSC_CONTENT_ROOT` | `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory (the content repository) |
| `EDCSC_EDCOPILOT_ROOT` | `EDCG_EDCOPILOT_ROOT`, then `edcopilot-customization-generator.toml` `[roots].edcopilot` in the content root, then `C:/EDCoPilot` |
| `EDCSC_STATE_DIR` | the custom files folder `<EDCoPilot root>/User custom files` (backups for a non-git runtime folder live under `<state_dir>/backups`) |
| `EDCSC_AUTO_COMMIT` | default true; `false`/`0`/`no`/`off` (case-insensitive) disables the runtime-repository commit in either push; any other value keeps it on |

An empty value is as good as an absent one. Never hardcode a personal path: the resolvers are the
only source of truth, and a machine-specific value belongs in the environment or the content
repository's config, not in a file this skill writes. The full table and the derived paths live in
[`references/workflow.md`](references/workflow.md) and
[`references/events-workflow.md`](references/events-workflow.md).

The **content repository** holds the state: Space Chatter's rules at
`context/space-chatter/edcopilot-space-chatter.rules.json`, manifest at
`context/space-chatter/edcopilot-space-chatter.manifest.json` and family file at
`generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`; Station Events' rules at
`context/station-events/edcopilot-space-station-chatter.events.rules.json` and family file at
`generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`. Both refresh the shared
`generated/README.md`; live files change only on an explicit push.

The **runtime deployed-output repository** is the live custom file's own folder, `<EDCoPilot
root>/User custom files`, when that folder directly contains a `.git` entry (directory or worktree
file; no parent-directory search). `edcsc.py doctor` reports it on its `runtime repo` line: `OK`
with `auto-commit on`/`off` when git-backed, `WARN` when not (push keeps timestamped backups under
`<state_dir>/backups`). Push commits the changed live custom file in a git-backed runtime
repository; a non-git folder gets the timestamped backup instead.

1. **Check the environment.** Run `edcsc.py doctor`. It prints one line per check: `OK  label:
    detail` or `FAIL label: detail`, with an indented `fix:` hint under failures, plus bare `WARN`
    lines for optional files (Space Chatter rules/generated/manifest, Station Events
    rules/generated, the two master files, and the speech-extensions live file) and a non-git
    `runtime repo` WARN — none move the exit code. Doctor is shared: it also checks `events rules`,
    `events generated`, `speech extensions master` and `speech extensions live`. Exit 0 when every
    checked item passes, 1 when any `FAIL` exists. Relay every `FAIL` with its `fix:` hint; do not
    proceed past a failure.
2. **The master files are read-only.** EDCoPilot's shipped `<EDCoPilot
    root>/working/EDCoPilot.SpaceChatter.txt` is the Space Chatter token inventory, and `<EDCoPilot
    root>/working/EDCoPilot.SpeechExtensions.txt` is the events token/voice inventory. The skill
    never writes either; EDCoPilot replaces them on update. A missing master file is a warning:
    token checks degrade to the wiki baseline / warnings.
3. **Close EDCoPilot before push.** EDCoPilot loads the custom files at startup. Closing and
    restarting EDCoPilot is the user's action: ask them to close it before either push writes a live
    file, and to restart it afterwards so the new content loads.

Exit codes are uniform across the CLI: **0 success, 1 refused/findings, 2 usage error** (the usage
message goes to stderr, so stdout stays parseable). The command, path and payload reference is in
[`references/workflow.md`](references/workflow.md) and
[`references/events-workflow.md`](references/events-workflow.md).

## Process

**Family routing.** The user's intent picks the family before any command runs: Space Chatter for
`EDCoPilot.SpaceChatter.Custom.txt` conversations, or Station Events for the 34 SpeechExtensions
station events (station chatter, station social chatter, construction chatter). Each family has its
own quantities and generated family file; the creative-direction rules (themes with count/percent
balance, tone, banned words, lore sources, canon as reality, language) live in the Space Chatter
rules file and are shared by both families; `edcsc.py doctor` is shared and the two-repository
deploy flow is the same. When the request is ambiguous, ask which family. Run these steps in order
for the chosen family (or both when asked). Every step applies on a fresh run and on a resume.

EDCoPilot must be closed before a push and restarted afterwards; closing and restarting EDCoPilot is
the user's action, not something the scripts do.

1. **Resume and check the environment.** Run `edcsc.py doctor` and relay any `FAIL`. For Space
    Chatter run `edcsc.py status` and `edcsc.py content`; for Station Events run `edcsc.py events
    status` and `edcsc.py events content`. On a fresh content root these are valid empty states.
    Read where things stand before changing anything (see Resume rule).
2. **Interview.** Run the four phases in [`references/interview.md`](references/interview.md) (Space
    Chatter) or [`references/events-interview.md`](references/events-interview.md) (Station Events),
    one phase at a time, pre-filled from `edcsc.py rules show` or `edcsc.py events rules show`; wait
    for the human's answers.
3. **Rules.** Persist the answers. Space Chatter: scalars with `edcsc.py rules set`, lists (tone,
    banned words, lore sources) with `edcsc.py rules list-set`, themes with `edcsc.py rules
    theme-add`, `edcsc.py rules theme-edit` and `edcsc.py rules theme-remove`; confirm the plan with
    `edcsc.py rules targets` (exit 1 with `error:`/`fix:` until exact). Station Events: scalars
    `replace_shipped` and `target_total` with `edcsc.py events rules set`; the shared scalars
    `canon_as_reality` and `language` and the shared lists `tone`, `banned_words` and
    `lore_sources` with `edcsc.py events rules set` and `edcsc.py events rules list-set` (these
    edit the shared Space Chatter rules file); overrides with `edcsc.py events rules target-add` and
    `edcsc.py events rules target-remove`; shared themes with `edcsc.py events rules theme-add
    <name> --description <text> (--count <n> | --percent <p>)`, `edcsc.py events rules theme-edit`
    (at least one of `--description`, `--lore`, `--count`, `--percent`; `--count` clears percent
    and `--percent` clears count) and `edcsc.py events rules theme-remove`; confirm with `edcsc.py
    events rules targets`, which prints the per-tag table and the shared theme balance (per-theme
    phrase quotas). The events rules file holds only the three events quantities; the merged
    nine-key rules model is: `replace_shipped` (default false = supplement; true writes `REPLACE`
    as the first content line of every block), `target_total`, ordered `target_overrides`
    (`pattern`/`count`, first match wins, target 0 excludes the tag), shared `themes` (with their
    count/percent balance), `tone`, `banned_words`, `lore_sources`, `canon_as_reality` (default
    true) and `language` (all shared with Space Chatter).
4. **Preview gate.** Show 1–2 samples per major theme (Space Chatter conversations) or major tag
    (Station Events lines/dialogues) from Phase 4 of the interview and get explicit approval. Do not
    proceed to full generation until the human approves (see Preview gate).
5. **Compose.** Default to top-up: read `edcsc.py content` or `edcsc.py events content` first, keep
    the existing blocks, and add until each theme or tag target is met; never trim. If existing
    content exceeds a target or uses a theme or tag removed from the rules (for events, a tag whose
    target became 0), stop and ask the human to choose either a full rewrite or adjusted rules
    targets/themes, then continue. A full rewrite (or a fresh content root) composes the complete
    set from scratch. Write every line per
    [`references/writing-brief.md`](references/writing-brief.md) and
    [`references/format.md`](references/format.md) (Space Chatter) or
    [`references/events-writing-brief.md`](references/events-writing-brief.md) and
    [`references/events-format.md`](references/events-format.md) (Station Events).
6. **Write.** Space Chatter: assemble the complete conversation set payload (`theme`, `lines`,
    `provenance`) and run `edcsc.py write --payload <file>` (`--payload -` for stdin); it validates,
    writes the family file, its manifest and the refreshed `generated/README.md`; invalid payloads
    exit 1 and write nothing. Station Events: assemble the complete tag-block payload (`tag`,
    `lines`, `provenance`) and run `edcsc.py events write --payload <file>`; it validates, renders
    the attribution comments, `@Tag`, optional `REPLACE` and lines, writes the family file
    atomically and refreshes `generated/README.md`; invalid payloads exit 1 and write nothing.
7. **Validate.** Run `edcsc.py validate` (Space Chatter) or `edcsc.py events validate` (Station
    Events), adding `--live` to check the live custom file. Findings print as `error:`/`warning:`
    lines on stderr; exit 1 on any error. Space Chatter flags any comment line as
    `comment_forbidden` and any `REPLACE` line as `replace_forbidden` in either file. Events checks
    tag shape, voices, filters, tokens, `REPLACE` placement, attribution
    (`attribution_missing`/`attribution_invalid`) and `tag_conflict` in live. Fix every error and
    repeat until clean; understand the warnings.
8. **Independent review loop.** Dispatch a fresh-context reviewer with
    [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md) (Space Chatter) or
    [`assets/events-reviewer-prompt.md`](assets/events-reviewer-prompt.md) (Station Events) per
    [`references/review.md`](references/review.md). Fix every Critical and Important finding, re-run
    the family's write and validate commands, and re-review. At most 3 review rounds; unresolved
    findings go to the human.
9. **Review gate and push.** With a `PASS` verdict (or explicit human acceptance of the remaining
    findings), ask the user to close EDCoPilot. Space Chatter: run `edcsc.py push --co-author
    "<value>"`. The value is the trailer text after `Co-authored-by: `, e.g. `🤖 OpenCode
    (<model(s)>) <noreply@opencode.ai>`. Push re-validates the family file and copies the family
    bytes verbatim over the live custom file. In a git-backed runtime repository push commits the
    changed live file there (subject `feat: deploy space chatter custom file` plus the trailer) and
    makes no backup, and it refuses (exit 1) before writing on a dirty runtime tree, or on a
    missing/blank/multiline `--co-author` when auto-commit is on. In a non-git folder it backs up
    the previous non-empty live content under `<state_dir>/backups/`. Station Events: run `edcsc.py
    events push --co-author "<value>"`; it re-validates the family file and **surgically**
    reconciles the owned tag blocks into the shared live file (append missing blocks, replace this
    skill's attributed blocks in place, remove owned target-0 blocks, preserve edcg/edcph/user lines
    verbatim), refusing on an owned-tag live block without this skill's attribution
    (`tag_conflict`). In a git-backed runtime repository it commits the live file with subject
    `feat: deploy station events custom file` (no backup); in a non-git folder it backs up previous
    non-empty live content under `<state_dir>/backups/`. Both pushes refuse without touching the
    live file when the family file is missing or invalid. Skip nothing before this gate.
10. **Commit, push, restart and test.** Commit the content-repository artifacts (see Commit
    conventions) — Space Chatter's `context/space-chatter/*` and
    `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`, and Station Events'
    `context/station-events/*`, `generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`
    and (when an events rules command edited the shared creative-direction rules) the Space
    Chatter rules file `context/space-chatter/edcopilot-space-chatter.rules.json` — plus
    `generated/README.md`, and push the content repository's commits to its remote. When the
    runtime folder is git-backed, push the runtime repository's commit to its remote as well (if
    `EDCSC_AUTO_COMMIT` disabled the commit, commit and push the live file in the runtime repository
    yourself). Ask the user to restart EDCoPilot, and ask them to test station chatter in game (or
    test station events in game). If a rollback is needed, revert the live file through the runtime
    repository's git history when git-backed, otherwise restore the backup under
    `<state_dir>/backups/`.

## Resume rule

Run the chosen family's status and content commands before touching anything; the content repository
is the state and nothing carries over from a previous session.

- `edcsc.py status` always exits 0 and prints five prose lines: `content root`, `edcopilot root`,
  `rules` (`not configured`, `invalid` with the first problem, or `configured` with counts and turn
  bounds), `generated` (`missing`, `invalid` with the first problem, or conversation count with
  `manifest synced`/`unsynced`), and `live` (`missing`, `identical to generated`, or `differs from
  generated`, compared on the live and family file bytes directly). Corrupt rules, manifest or
  generated state is reported in the line, never an exception.
- `edcsc.py content` prints one JSON document: `present`, `family_path`, `blocks` (each with
  `theme`, `lines`, `provenance` from the manifest when synced, otherwise `null`), `themes` counts,
  and `manifest_synced`. A missing family file is `present: false` with exit 0; an unparseable
  family file prints its findings on stderr and exits 1.
- `edcsc.py events status` always exits 0 and prints five prose lines: `content root`, `edcopilot
  root`, `events rules` (`not configured`, `invalid`, or `configured` with tag/override counts and
  replace/supplement), `events generated` (`missing`, `invalid`, or tag/phrase counts), and `events
  live` (`missing`, `in sync with generated`, or `differs from generated`).
- `edcsc.py events content` prints one JSON document: `present`, `family_path`, `blocks` (each with
  `tag`, phrase `lines` with `REPLACE` excluded, `provenance`) and per-tag `tags` counts. A missing
  family is `present: false` with exit 0; an attribution finding (`attribution_missing` or
  `attribution_invalid`) on an existing block refuses on stderr with exit 1 and no JSON — repair the
  attribution pair or do a full rewrite.

A corrupt rules, manifest or attribution state is a refusal from the state commands: repair or
regenerate it before proceeding. Never trust memory or a copied file over what these commands
report.

## Interview

The interview is the product, not paperwork in front of it. Each family has its own four fixed
phases, run one phase at a time; wait for the human's answers before the next phase and never merge
or skip a phase. Pre-fill from the persisted rules (`edcsc.py rules show` or `edcsc.py events rules
show`) and, for the update mode, from `edcsc.py content` or `edcsc.py events content`; the preview
phase has no persisted answer. Show the pre-fill and confirm it with the human — the pre-fill is
never an assumption. The full phase text lives in
[`references/interview.md`](references/interview.md) and
[`references/events-interview.md`](references/events-interview.md).

**Space Chatter** (four phases): (1) **mode and update** — top-up (default, never trim) vs full
rewrite; Space Chatter always supplements EDCoPilot's shipped chatter, there is no replace keyword
(a `REPLACE` line is invalid); (2) **content plan** — total conversations, min/max turns, themes
with description, lore and count or percent; (3) **voice, tone and lore rules** — tone, banned
words, lore sources, canon-as-reality (default yes: Elite Dangerous canon is literal reality, never
a game or a simulation) and language; (4) **preview** — 1–2 sample conversations per major theme for
approval before full generation.

**Station Events** (four phases): (1) **mode and update** — top-up (default, never trim) vs full
rewrite, then supplement vs the global `REPLACE` option (`replace_shipped` true writes `REPLACE` as
the first content line of every block); (2) **content plan** — `target_total`, ordered per-tag
`target_overrides` (`pattern`/`count`; target 0 excludes the tag), and the shared themes with their
count/percent balance; check with `edcsc.py events rules targets`, which also prints the theme
balance (per-theme phrase quotas); (3) **voice, tone and lore rules** (shared with Space Chatter) —
tone, banned words, lore sources, canon-as-reality (default yes) and language; (4) **preview** —
1–2 sample lines/dialogues per major tag for approval before full generation.

Persist answers as you go with the family's `rules`/`events rules` commands in Process step 3. Never
invent lore facts: ask the human or check the sources in
[`references/lore-sources.md`](references/lore-sources.md).

## Preview gate

Before generating the full set, show the human 1–2 samples per major theme (Space Chatter
conversations) or major tag (Station Events lines/dialogues). For Station Events, also cover the
shared themes in line with the theme balance: show samples per major tag and per theme in line with
the quotas from `edcsc.py events rules targets` (a zero-quota theme gets none). The preview is worth
more than any mechanical check: it is where the voice, the register, the lore and the token
substitution get approved before the full set is written. Samples follow [`references/writing-brief.md`](references/writing-brief.md) and [`references/format.md`](references/format.md) (Space Chatter) or [`references/events-writing-brief.md`](references/events-writing-brief.md) and [`references/events-format.md`](references/events-format.md) (Station Events) exactly — ASCII dialogue, allowed speakers/voices, resolvable tokens, filters and turn/line bounds — and accepted samples may be kept as part of the final set (they count toward the targets).

Take feedback, revise the samples and show them again. Do not proceed to full generation until the
human approves the samples.

## Independent review

The validator proves mechanical rule compliance; it cannot prove that the content makes sense, is in
character, is lore-accurate, fits its tokens, avoids near-duplicates, or matches the tone. The
independent review is the judgement gate ([`references/review.md`](references/review.md)):

- Dispatch a reviewer with fresh context — a fresh reviewer subagent where the harness has one —
  using the filled-in [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md) (Space Chatter) or
  [`assets/events-reviewer-prompt.md`](assets/events-reviewer-prompt.md) (Station Events). The
  reviewer is never the session that wrote the content.
- Space Chatter inputs: the rules file, the manifest, the generated family file,
  [`references/format.md`](references/format.md),
  [`references/writing-brief.md`](references/writing-brief.md) and
  [`references/lore-sources.md`](references/lore-sources.md). Station Events inputs: the merged
  rules document (`edcsc.py events rules show`), the events rules file
  (`context/station-events/edcopilot-space-station-chatter.events.rules.json`), the shared Space
  Chatter rules file (`context/space-chatter/edcopilot-space-chatter.rules.json`, which holds the
  shared creative-direction rules), the `edcsc.py events rules targets` output (the per-tag table
  and the shared theme phrase quotas — pass this to the reviewer so a reviewer without a shell
  still has the quotas), the generated events family file
  (`generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`),
  [`references/events-format.md`](references/events-format.md),
  [`references/events-writing-brief.md`](references/events-writing-brief.md) and
  [`references/lore-sources.md`](references/lore-sources.md).
- The reviewer checks mechanical rule compliance and judgement (makes sense, characterisation, lore
  accuracy, token fitness, duplication, theme balance, tone, canon-as-reality), and reports every
  finding with severity `Critical`, `Important` or `Minor`, the conversation/tag and line numbers,
  the issue and a suggested fix. The review ends with `Verdict: PASS` or
  `Verdict: CHANGES REQUIRED`.
- Fix every Critical and Important finding, re-run the family's `write --payload <file>` and
  `validate` commands, and re-review (events: `edcsc.py events write --payload <file>` and `edcsc.py
  events validate`). At most 3 review rounds; after that, present the unresolved findings to the
  human and let them decide.
- When no subagent tool exists, a fresh session or an explicit checklist pass is the fallback; never
  silent self-approval. Say which fallback was used.

## Write and push

**Space Chatter write.** `edcsc.py write --payload <file>` (or `--payload -` for stdin) validates
the payload against the rules and writes the generated family file, its manifest and the refreshed
`generated/README.md`. The payload is the **complete** conversation set for the family file:
`blocks` (each with `theme`, `lines` and `provenance`) plus an optional top-level `provenance`
default. Every block needs an effective provenance with non-empty `model` and `thinking_level`;
`prompted_by` falls back to the content config's `[commander].name`, then `unknown`. The writer
wraps each block in `[example]`/`[\example]` with no comment lines and no `REPLACE` line, starts the
file with the first `[example]` block, stores the resolved provenance in the manifest block entries
(not in the file), and separates blocks with exactly one blank line. The full payload shape is in
[`references/workflow.md`](references/workflow.md).

**Top-up preconditions.** Top-up is the default update mode, but it is only possible when the
existing content already fits the rules: read `edcsc.py content` first, and check that every
existing block's theme still exists in the rules, every existing theme count is within its resolved
target, and the existing total is within `total_conversations`. If existing content exceeds a target
or uses a theme removed from the rules, do not delete blocks: stop and ask the human to choose
either a full rewrite or adjusted rules targets/themes, then continue. When re-emitting an existing
block in a top-up payload, preserve that block's `provenance` from `edcsc.py content`; a block whose
manifest provenance is `null` (a legacy manifest) must be given explicit provenance by the human or
agent, or handled with a full rewrite — a top-level payload `provenance` would otherwise silently
stamp the current session's attribution onto blocks it did not author. Never trim. `edcsc.py
validate` and `edcsc.py write` stay strict — exact counts are required, so no top-up payload can be
written against an over-target set until the human chooses.

**Station Events write.** `edcsc.py events write --payload <file>` (or `--payload -` for stdin)
validates the complete tag-block payload against the events rules, renders each block as attribution
comments (`Prompted-By:` then `Authored-By:` naming this skill and version), `@Tag`, optional
`REPLACE` (first content line only when `replace_shipped` is true — the global option for the whole
events family), and the phrase lines, runs the same validation as `edcsc.py events validate`, writes
the family file atomically (UTF-8 without BOM) and refreshes `generated/README.md`. There is no
manifest for the events family: the attribution comments are the provenance. Events top-up uses the
same never-trim rule: read `edcsc.py events content` first; if existing content exceeds a target or
a tag's target became 0 or was removed from the rules, do not delete lines — stop and ask the human
to choose either a full rewrite or adjusted rules targets, then continue. A carried-over block keeps
its parsed provenance; a modified block takes the current payload's provenance. Payload shape and
rules are in [`references/events-workflow.md`](references/events-workflow.md).

**Space Chatter push.** `edcsc.py push --co-author "<value>"` re-validates the generated family file
and then replaces the whole live custom file with the family file's exact bytes — this skill owns
the whole Space Chatter file, so push never merges. The family file carries no comment lines (and no
`REPLACE` line), so it is copy-pasteable: any comment line refuses with `comment_forbidden` and any
`REPLACE` line with `replace_forbidden`, and push copies the validated family bytes verbatim. A
validation refusal leaves the live file and any git repository untouched and creates no backup.

**Station Events push.** `edcsc.py events push --co-author "<value>"` re-validates the events family
file (any error finding or invalid/missing rules refuses before any write, backup or commit), then
**surgically** reconciles only this skill's owned tag blocks into the shared live
`EDCoPilot.SpeechExtensions.Custom.txt`: append a missing owned-tag block at EOF, replace this
skill's attributed live block in place, remove an owned target-0 block, and preserve every other
line — edcg's `System-Colonization` blocks, edcph's `NPC-Phrases` blocks, user header comments,
user-defined tokens and blank lines outside the owned region — verbatim. An owned-tag live block
**without** this skill's attribution refuses (`tag_conflict`, naming the tag and line) and leaves
the live file untouched; the human resolves the conflict by manual edit before retrying. When the
reconciled bytes already equal live, push is a no-op (no write, backup or commit) and exits 0; every
line outside the owned region is preserved verbatim.

How push deploys depends on the live file's folder, `<EDCoPilot root>/User custom files`:

- **Unchanged live file:** Space Chatter is a no-op when the live bytes already equal the family
  bytes; Station Events is a no-op when the surgically reconciled bytes already equal live. Either
  way push is a no-op — no write, no backup, no commit — and exits 0.
- **Git-backed runtime repository** (the folder itself contains `.git`, no parent-directory search):
  push makes no timestamped backup. Before writing, it refuses when the runtime tree is dirty (`git
  status --porcelain --untracked-files=all` non-empty); with auto-commit on it also refuses when
  `--co-author` is missing, blank or contains CR/LF. It writes the live file atomically, stages only
  the live file's path (never `backups/`), and commits it with subject `feat: deploy space chatter
  custom file` (or `feat: deploy station events custom file` for the events family), a blank line,
  and `Co-authored-by: <value>` — the `--co-author` value is the trailer text after `Co-authored-by:
  `, e.g. `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`. If staging or committing fails, push
  restores the previous live bytes (or removes a newly created live file), unstages the live path
  best-effort, and refuses. With `EDCSC_AUTO_COMMIT` set to `false`/`0`/`no`/`off`
  (case-insensitive), push writes the live file and makes no commit, leaving the runtime repository
  dirty for the agent to commit and push manually.
- **Non-git folder:** when the existing live file is non-empty, push backs up its exact bytes (BOM
  and newlines included) to
  `<state_dir>/backups/EDCoPilot.SpaceChatter.Custom.<YYYYMMDDTHHMMSS>.txt` (Space Chatter) or
  `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` (Station Events)
  (UTC; a same-second collision takes `-1`, `-2`, ...); a missing or 0-byte live file is not backed
  up. Then push writes the family bytes verbatim (Space Chatter) or the surgically reconciled bytes
  (Station Events).

Output is UTF-8 without BOM: Space Chatter uses the existing family file's dominant newline, and
Station Events push uses the existing live file's dominant newline (a new file uses `os.linesep`);
dialogue is printable ASCII.

EDCoPilot must be closed before a push writes the live file; ask the user to close it, and to
restart it afterwards so the new content loads. Then ask the user to test the chatter or station
events in game. The `edcsc` scripts are stdlib-only and never commit the content repository; push
calls `git` via stdlib `subprocess` only for the runtime repository (dirty status, staging and
committing the live file, and restoring/unstaging on failure). The agent commits the
content-repository artifacts and pushes both repositories' commits to their remotes (see Commit
conventions).

## Commit conventions

There are two repositories: the **content repository** (the skill's state and generated artifacts)
and the **runtime deployed-output repository** (`<EDCoPilot root>/User custom files`, when
git-backed).

**Content repository.** The `edcsc` scripts are stdlib-only and never commit the content repository.
**Commit the content-repository artifacts yourself** after a write or push that changed them:

- Space Chatter: stage `context/space-chatter/*` (the rules JSON and manifest JSON), the generated
  family file `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt` and the refreshed
  `generated/README.md`, and commit with a conventional subject: `feat: space chatter — <summary>`
  for new conversations, a new theme or a fresh set, or `fix: space chatter — <summary>` for a
  correction to existing conversations, rules or validation findings.
- Station Events: stage the events rules file under `context/station-events/*`, the generated events
  family file `generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt` and the refreshed
  `generated/README.md`; when a shared-edit events command (`events rules theme-*`, `list-set` or
  `set canon_as_reality|language`) changed it, also stage the shared creative-direction rules file
  `context/space-chatter/edcopilot-space-chatter.rules.json` (Space Chatter's own edits to that
  file are committed by the Space Chatter flow), and commit with `feat: station events — <summary>`
  or `fix: station events — <summary>`.

End the commit message with the single attribution trailer, in the final paragraph separated by one
blank line:

`Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`

Then push the content repository's commits to its remote. Never commit the live custom file or
`<state_dir>/backups/` to the content repository.

**Runtime deployed-output repository.** When the live custom file's folder is git-backed, `edcsc.py
push --co-author "<value>"` (Space Chatter) or `edcsc.py events push --co-author "<value>"` (Station
Events) commits the changed live file there with subject `feat: deploy space chatter custom file` or
`feat: deploy station events custom file` and the `Co-authored-by: <value>` trailer. No timestamped
backup is made there — git history is the rollback. After the push, push the runtime repository's
commit to its remote. The runtime tree must be clean before push (push refuses a dirty tree: commit,
stash or remove the changes first; never sweep unrelated changes into the live-file commit). Backups
are never staged or committed. With `EDCSC_AUTO_COMMIT=false` (or `0`/`no`/`off`), push makes no
commit: commit and push the live file in the runtime repository yourself. The git flow and commit
scope are in [`references/workflow.md`](references/workflow.md) and
[`references/events-workflow.md`](references/events-workflow.md).

## Human gates

Gates are the agent's discipline; the scripts refuse invalid operations, never gate the workflow.
Ask, and treat the answer as the instruction.

- **Interview:** never skip or merge phases; ask the questions in order, one phase at a time, and
  wait.
- **Preview:** never generate the full set before the human approves the 1–2 samples per major theme
  (Space Chatter) or major tag (Station Events).
- **Top-up conflicts:** if existing content exceeds a target or uses a theme or tag removed from the
  rules, stop and ask the human to choose a full rewrite or adjusted rules targets/themes. Never
  trim or delete blocks without that choice.
- **Review gate:** no push until the independent review returns `PASS` or the human explicitly
  accepts the remaining findings. At most 3 review rounds; unresolved findings go to the human.
- **EDCoPilot closed for push:** closing EDCoPilot before the push and restarting it afterwards are
  the user's actions; ask, don't assume. The in-game test is the user's confirmation.
- **Facts and rules:** never invent lore facts; ask the human or check the lore sources. Never
  weaken a rule or trim content just to make validation pass — change the rule deliberately, with
  its reason, or change the content.
- **Push:** never run `edcsc.py push` before the review gate; never run `edcsc.py events push`
  before the review gate either. After it, deploy, commit the content repository, push both
  repositories' commits to their remotes, and never bypass a refusal (`error:`/`fix:`). Relay every
  finding.
- **Station Events conflicts:** an owned-tag live block without this skill's attribution is a
  `tag_conflict` refusal; never overwrite it — present the conflict to the human and let them
  resolve the manual edit.

## References

Load a reference for the job in front of you; each is the single home for its subject.

| Read this | When |
|---|---|
| [`references/format.md`](references/format.md) | Space Chatter format before composing or reviewing a block: `[example]`/`[\example]`, speakers, tokens, conditions, no-comment rule (`comment_forbidden`), no-REPLACE rule (`replace_forbidden`), manifest provenance, ASCII/UTF-8, canon meta-terms, master-file quirks, validation codes |
| [`references/workflow.md`](references/workflow.md) | Space Chatter setup and operations: environment variables, paths, command and exit-code reference, payload shape, write, push, runtime-repo commit and backup semantics, newline/BOM policy, content vs runtime git flow, restart and test gate |
| [`references/interview.md`](references/interview.md) | Space Chatter interview: four phases, pre-fill, persistence, preview gate |
| [`references/writing-brief.md`](references/writing-brief.md) | Space Chatter writing: the "make sense" checklist, token substitution fitness, canon as reality, good and bad examples |
| [`references/review.md`](references/review.md) | The independent review loop for both families: dispatch, inputs, checklist, severities, verdict, fix loop, fallback |
| [`references/lore-sources.md`](references/lore-sources.md) | Shared lore sources before writing lore-grounded lines: where facts come from and what must never be invented |
| [`references/events-format.md`](references/events-format.md) | Station-events format: 34 tags, shapes, tokens and voices, filters, probability prefix, attribution comments, REPLACE, validation codes |
| [`references/events-workflow.md`](references/events-workflow.md) | Station-events operations: environment, paths, rules model, commands, payload, write, surgical push, conflict refusal, runtime-repo commit and backup, status and doctor |
| [`references/events-interview.md`](references/events-interview.md) | Station-events interview: four phases, pre-fill, persistence, preview gate |
| [`references/events-writing-brief.md`](references/events-writing-brief.md) | Station-events writing brief: make-sense checklist, token fitness, AdVoice numbering, canon as reality, examples |
| [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md) | The fill-in Space Chatter reviewer prompt dispatched in the Independent review step |
| [`assets/rules-example.json`](assets/rules-example.json) | The neutral Space Chatter rules schema example (key order and a valid 4 + 60% of 10 plan) |
| [`assets/generated-readme.md`](assets/generated-readme.md) | The shared `generated/README.md` template that write refreshes |
| [`assets/events-reviewer-prompt.md`](assets/events-reviewer-prompt.md) | The fill-in reviewer prompt for the station-events independent review |
| [`assets/events-rules-example.json`](assets/events-rules-example.json) | The neutral station-events rules schema example |
