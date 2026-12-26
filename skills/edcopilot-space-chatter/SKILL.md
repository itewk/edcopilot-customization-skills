---
name: edcopilot-space-chatter
description: Build and maintain EDCoPilot station space chatter for Elite Dangerous. Interview the player for themes, lore, rules and quantities, choose a top-up update or a full rewrite that replaces the existing generated set, preview sample conversations per theme, generate conversations that make sense, validate them, run an independent review, write the generated family file, and push it into the live custom file — committing the git-backed runtime repository when applicable, else keeping a timestamped backup. Use for a new station chatter set, a top-up update, a full rewrite, or a theme review of EDCoPilot's Space Chatter custom file.
license: GPL-3.0
compatibility: Requires Windows (EDCoPilot), Python 3.14+, and git
metadata:
  version: "1.0.0"
---

# EDCoPilot Space Chatter

This skill builds and maintains the station **Space Chatter** custom file for
EDCoPilot in Elite Dangerous: `EDCoPilot.SpaceChatter.Custom.txt` in
EDCoPilot's `User custom files` folder. Custom content always supplements
EDCoPilot's shipped space chatter (there is no replace keyword for Space
Chatter). It interviews the player for themes, lore, rules and quantities,
shows a small preview sample per theme for approval, generates conversations
that make sense, validates them, runs an independent review, writes the
generated family file in the content repository, and pushes it into the live
custom file — committing the git-backed runtime repository when applicable,
else keeping a timestamped backup.

The scripts do the mechanical parts — rules, parsing, validation, writing,
manifests and the deploy (runtime-repository commit or timestamped backup).
The agent's prose carries the rest: the interview, the conversations, the
review loop and the gates. The skill owns the whole Space Chatter file; crew
chatter and deep-space chatter are out of scope. Galnet- or news-driven
chatter is out of scope too — a separate future skill covers it.

**Provenance lives in the manifest, not in comments.** No comment lines appear
in either Space Chatter file — the generated family file or the live custom
file — because EDCoPilot rejects comments and the family file must stay
copy-pasteable. Each conversation block's provenance (`prompted_by`, `model`,
`thinking_level`) is recorded in the manifest
(`context/space-chatter/edcopilot-space-chatter.manifest.json`) instead.
Recorded provenance is a retrospective record of which model last wrote or
updated a block, never an instruction about which model the current session
should use: model selection is the current session's decision, never read from
recorded provenance; when the writer re-emits a block it stores the provenance
of the model that actually made the change.

Run every command from the content root as
`python <skill-dir>/scripts/edcsc.py <command>`. Each command's `--help`
documents its flags.

## Setup

The skill needs three roots resolved before any work: the content root, the
EDCoPilot root, and the state directory (where backups for a non-git runtime
folder live). All resolve from environment variables with the sibling skill's
fallbacks, then documented defaults:

| Variable | Resolution |
|---|---|
| `EDCSC_CONTENT_ROOT` | `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory (the content repository) |
| `EDCSC_EDCOPILOT_ROOT` | `EDCG_EDCOPILOT_ROOT`, then `edcopilot-customization-generator.toml` `[roots].edcopilot` in the content root, then `C:/EDCoPilot` |
| `EDCSC_STATE_DIR` | the custom files folder `<EDCoPilot root>/User custom files` (backups for a non-git runtime folder live under `<state_dir>/backups`) |
| `EDCSC_AUTO_COMMIT` | default true; `false`/`0`/`no`/`off` (case-insensitive) disables the runtime-repository commit in `push`; any other value keeps it on |

An empty value is as good as an absent one. Never hardcode a personal path:
the resolvers are the only source of truth, and a machine-specific value
belongs in the environment or the content repository's config, not in a file
this skill writes. The full table and the derived paths live in
[`references/workflow.md`](references/workflow.md).

The **content repository** holds the skill's state: the rules file at
`context/space-chatter/edcopilot-space-chatter.rules.json`, the manifest at
`context/space-chatter/edcopilot-space-chatter.manifest.json`, and the
deployable family file at
`generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`. The live file
changes only on an explicit `edcsc.py push`.

The **runtime deployed-output repository** is the live custom file's own
folder, `<EDCoPilot root>/User custom files`, when that folder directly
contains a `.git` entry (directory or worktree file; no parent-directory
search). `edcsc.py doctor` reports it on its `runtime repo` line: `OK` with
`auto-commit on`/`off` when git-backed, `WARN` when not (push keeps
timestamped backups under `<state_dir>/backups`). Push commits the changed
live custom file in a git-backed runtime repository; a non-git folder gets
the timestamped backup instead.

1. **Check the environment.** Run `edcsc.py doctor`. It prints one line per
   check: `OK  label: detail` or `FAIL label: detail`, with an indented
   `fix:` hint under failures, plus bare `WARN` lines for optional files
   (master, rules, generated, manifest) and a non-git `runtime repo` WARN —
   none of them move the exit code. Exit 0 when every checked item passes, 1
   when any `FAIL` exists. Relay every `FAIL` with its `fix:` hint; do not
   proceed past a failure.
2. **The master file is read-only.** EDCoPilot's shipped space-chatter file
   (`<EDCoPilot root>/working/EDCoPilot.SpaceChatter.txt`) is the token
   inventory the validator reads. The skill never writes it; EDCoPilot
   replaces it on update. A missing master file is a warning: token checks
   degrade to the wiki token list.
3. **Close EDCoPilot before push.** EDCoPilot loads the custom file at
   startup. Closing and restarting EDCoPilot is the user's action: ask them
   to close it before `edcsc.py push` writes the live file, and to restart it
   afterwards so the new chatter loads.

Exit codes are uniform across the CLI: **0 success, 1 refused/findings,
2 usage error** (the usage message goes to stderr, so stdout stays parseable).
The command, path and payload reference is in
[`references/workflow.md`](references/workflow.md).

## Process

Run these steps in order. Every step applies on a fresh run and on a resume.

EDCoPilot must be closed before a push and restarted afterwards; closing and
restarting EDCoPilot is the user's action, not something the scripts do.

1. **Resume and check the environment.** Run `edcsc.py doctor` and relay any
   `FAIL`; then `edcsc.py status` for the prose state summary and
   `edcsc.py content` for the generated content JSON. On a fresh content root
   `status` and `content` are valid empty states. Read where things stand
   before changing anything (see Resume rule).
2. **Interview.** Run the four phases in
   [`references/interview.md`](references/interview.md), one phase at a time,
   pre-filled from `edcsc.py rules show`; wait for the human's answers.
3. **Rules.** Persist the answers: scalars with `edcsc.py rules set`, lists
   (tone, banned words, lore sources) with `edcsc.py rules list-set`, themes
   with `edcsc.py rules theme-add`, `edcsc.py rules theme-edit` and
   `edcsc.py rules theme-remove`. Confirm the plan with
   `edcsc.py rules targets`; it exits 1 with `error:`/`fix:` findings until
   the plan resolves exactly.
4. **Preview gate.** Show 1–2 sample conversations per major theme from
   Phase 4 of the interview and get explicit approval. Do not proceed to full
   generation until the human approves (see Preview gate).
5. **Compose.** Default to top-up: read `edcsc.py content` first, keep the
   existing conversations, and add blocks until each theme target is met;
   never trim. If existing content exceeds a target or uses a theme removed
   from the rules, stop and ask the human to choose either a full rewrite or
   adjusted rules targets/themes, then continue. A full rewrite (or a fresh
   content root) composes the complete set from scratch. Write every line per
   [`references/writing-brief.md`](references/writing-brief.md) and
   [`references/format.md`](references/format.md).
6. **Write.** Assemble the payload — the complete conversation set, with
   each block's `theme`, `lines` and `provenance` — and run
   `edcsc.py write --payload <file>` (or `--payload -` for stdin). It
   validates the payload against the rules and writes the generated family
   file, its manifest and the refreshed `generated/README.md`; an invalid
   payload exits 1 with aggregated `error:`/`fix:` lines and writes nothing.
7. **Validate.** Run `edcsc.py validate` (add `--live` to check the live
   custom file). Findings print as `error:`/`warning:` lines on stderr; exit
   1 on any error. Any comment line is flagged as `comment_forbidden` and any
   `REPLACE` line as `replace_forbidden` in either file. Fix every error and
   repeat until clean; understand the warnings, do not ignore them.
8. **Independent review loop.** Dispatch a fresh-context reviewer with
   [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md) per
   [`references/review.md`](references/review.md). Fix every Critical and
   Important finding, re-run `edcsc.py write --payload <file>` and
   `edcsc.py validate`, and re-review. At most 3 review rounds; unresolved
   findings go to the human.
9. **Review gate and push.** With a `PASS` verdict (or explicit human
   acceptance of the remaining findings), ask the user to close EDCoPilot,
   then run `edcsc.py push --co-author "<value>"`. The value is the trailer
   text after `Co-authored-by: `, e.g.
   `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`. Push re-validates the
   family file and copies the family bytes verbatim over the live custom
   file. In a git-backed runtime repository push commits the changed live
   file there (subject `feat: deploy space chatter custom file` plus the
   trailer) and makes no backup, and it refuses (exit 1) before writing on a
   dirty runtime tree, or on a missing/blank/multiline `--co-author` when
   auto-commit is on. In a
   non-git folder it backs up the previous non-empty live content under
   `<state_dir>/backups/`. It refuses without touching the live file when the
   family file is missing or invalid. Skip nothing before this gate.
10. **Commit, push, restart and test.** Commit the content-repository
    artifacts (see Commit conventions) and push the content repository's
    commits to its remote. When the runtime folder is git-backed, push the
    runtime repository's commit to its remote as well (if `EDCSC_AUTO_COMMIT`
    disabled the commit, commit and push the live file in the runtime
    repository yourself). Ask the user to restart EDCoPilot, and ask them to
    test station chatter in game. If a rollback is needed, revert the live
    file through the runtime repository's git history when git-backed,
    otherwise restore the backup under `<state_dir>/backups/`.

## Resume rule

Run `edcsc.py status` and `edcsc.py content` before touching anything; the
content repository is the state and nothing carries over from a previous
session.

- `edcsc.py status` always exits 0 and prints five prose lines: `content
  root`, `edcopilot root`, `rules` (`not configured`, `invalid` with the first
  problem, or `configured` with counts and turn bounds), `generated` (`missing`,
  `invalid` with the first problem, or conversation count with `manifest
  synced`/`unsynced`), and `live` (`missing`, `identical to generated`, or
  `differs from generated`, compared on the live and family file bytes
  directly). Corrupt rules, manifest or generated state is reported in the
  line, never an exception.
- `edcsc.py content` prints one JSON document: `present`, `family_path`,
  `blocks` (each with `theme`, `lines`, `provenance` from the manifest when
  synced, otherwise `null`), `themes` counts, and `manifest_synced`. A missing
  family file is `present: false` with exit 0; an unparseable family file
  prints its findings on stderr and exits 1.

A corrupt rules or manifest file is a refusal from the state commands: repair
or regenerate it before proceeding. Never trust memory or a copied file over
what these two commands report.

## Interview

The interview is the product, not paperwork in front of it. It has four
fixed phases in [`references/interview.md`](references/interview.md), run one
phase at a time; wait for the human's answers before the next phase and never
merge or skip a phase. Pre-fill from the persisted rules (`edcsc.py rules
show`) and, for the update mode, from `edcsc.py content`; the preview phase
has no persisted answer. Show the pre-fill and confirm it with the human —
the pre-fill is never an assumption.

- **Phase 1 — mode and update.** Top-up (default, never trim) vs full
  rewrite. Space Chatter custom content always supplements EDCoPilot's
  shipped chatter; there is no replace keyword (a `REPLACE` line is invalid),
  so there is no append-vs-replace question.
- **Phase 2 — content plan.** Total conversations, min/max turns, and themes
  with description, lore and count or percent.
- **Phase 3 — voice, tone and lore rules.** Tone, banned words, lore sources,
  canon-as-reality (default yes: Elite Dangerous canon is literal reality,
  never a game or a simulation) and language.
- **Phase 4 — preview.** 1–2 sample conversations per major theme for
  approval before full generation.

Persist answers as you go: scalar keys with `edcsc.py rules set`, list keys
(`tone`, `banned_words`, `lore_sources`) with `edcsc.py rules list-set`, and
themes with `edcsc.py rules theme-add`, `edcsc.py rules theme-edit` and
`edcsc.py rules theme-remove`. Check the plan with `edcsc.py rules targets`.
Never invent lore facts: ask the human or check the sources in
[`references/lore-sources.md`](references/lore-sources.md).

## Preview gate

Before generating the full set, show the human 1–2 sample conversations per
major theme. The preview is worth more than any mechanical check: it is where
the voice, the traffic-control register, the lore and the token substitution
get approved before the full set is written. Samples follow
[`references/writing-brief.md`](references/writing-brief.md) and
[`references/format.md`](references/format.md) exactly — ASCII dialogue,
allowed speakers, resolvable tokens, turn bounds — and accepted samples may be
kept as part of the final set (they count toward the theme targets).

Take feedback, revise the samples and show them again. Do not proceed to full
generation until the human approves the samples.

## Independent review

The validator proves mechanical rule compliance; it cannot prove that the
conversations make sense, are in character, are lore-accurate, fit their
tokens, avoid near-duplicates, or match the tone. The independent review is
the judgement gate ([`references/review.md`](references/review.md)):

- Dispatch a reviewer with fresh context — a fresh reviewer subagent where
  the harness has one — using the filled-in
  [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md). The reviewer is
  never the session that wrote the content.
- Inputs: the rules file
  (`context/space-chatter/edcopilot-space-chatter.rules.json`), the manifest
  (`context/space-chatter/edcopilot-space-chatter.manifest.json`) and the
  generated family file
  (`generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`),
  [`references/format.md`](references/format.md),
  [`references/writing-brief.md`](references/writing-brief.md) and
  [`references/lore-sources.md`](references/lore-sources.md).
- The reviewer checks mechanical rule compliance and judgement (makes sense,
  characterisation, lore accuracy, token fitness, duplication, tone,
  canon-as-reality), and reports every finding with severity `Critical`,
  `Important` or `Minor`, the conversation and line numbers, the issue and a
  suggested fix. The review ends with `Verdict: PASS` or
  `Verdict: CHANGES REQUIRED`.
- Fix every Critical and Important finding, re-run
  `edcsc.py write --payload <file>`, re-run `edcsc.py validate`, and
  re-review. At most 3 review rounds; after that, present the unresolved
  findings to the human and let them decide.
- When no subagent tool exists, a fresh session or an explicit checklist pass
  is the fallback; never silent self-approval. Say which fallback was used.

## Write and push

`edcsc.py write --payload <file>` (or `--payload -` for stdin) validates the
payload against the rules and writes the generated family file, its manifest
and the refreshed `generated/README.md`. The payload is the **complete**
conversation set for the family file: `blocks` (each with `theme`, `lines`
and `provenance`) plus an optional top-level `provenance` default. Every block
needs an effective provenance with non-empty `model` and `thinking_level`;
`prompted_by` falls back to the content config's `[commander].name`, then
`unknown`. The writer wraps each block in `[example]`/`[\example]` with no
comment lines and no `REPLACE` line, starts the file with the first
`[example]` block, stores the resolved provenance in the manifest block
entries (not in the file), and separates blocks with exactly one blank line.
The full payload shape is in [`references/workflow.md`](references/workflow.md).

**Top-up preconditions.** Top-up is the default update mode, but it is only
possible when the existing content already fits the rules: read
`edcsc.py content` first, and check that every existing block's theme still
exists in the rules, every existing theme count is within its resolved target,
and the existing total is within `total_conversations`. If existing content
exceeds a target or uses a theme removed from the rules, do not delete
blocks: stop and ask the human to choose either a full rewrite or adjusted
rules targets/themes, then continue. When re-emitting an existing block in a
top-up payload, preserve that block's `provenance` from `edcsc.py content`; a
block whose manifest provenance is `null` (a legacy manifest) must be given
explicit provenance by the human or agent, or handled with a full rewrite — a
top-level payload `provenance` would otherwise silently stamp the current
session's attribution onto blocks it did not author. Never trim. `edcsc.py
validate` and `edcsc.py write` stay strict — exact counts are required, so no
top-up payload can be written against an over-target set until the human
chooses.

`edcsc.py push --co-author "<value>"` re-validates the generated family file
and then replaces the whole live custom file with the family file's exact
bytes — this skill owns the whole Space Chatter file, so push never merges.
The family file carries no comment lines (and no `REPLACE` line), so it is
copy-pasteable: any comment line refuses with `comment_forbidden` and any
`REPLACE` line with `replace_forbidden`, and push copies the validated family
bytes verbatim. A validation refusal leaves the live file and any git
repository untouched and creates no backup.

How push deploys depends on the live file's folder, `<EDCoPilot root>/User
custom files`:

- **Unchanged live file:** when the live bytes already equal the family
  bytes, push is a no-op — no write, no backup, no commit — and exits 0.
- **Git-backed runtime repository** (the folder itself contains `.git`, no
  parent-directory search): push makes no timestamped backup. Before writing,
  it refuses when the runtime tree is dirty (`git status --porcelain
  --untracked-files=all` non-empty); with auto-commit on it also refuses when
  `--co-author` is missing, blank or contains CR/LF. It writes the live file
  atomically, stages only the live file's path (never `backups/`), and
  commits it with subject `feat: deploy space chatter custom file`, a blank
  line, and `Co-authored-by: <value>` — the `--co-author` value is the
  trailer text after `Co-authored-by: `, e.g.
  `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`. If staging or committing
  fails, push restores the previous live bytes (or removes a newly created
  live file), unstages the live path best-effort, and refuses. With
  `EDCSC_AUTO_COMMIT` set to `false`/`0`/`no`/`off` (case-insensitive), push
  writes the live file and makes no commit, leaving the runtime repository
  dirty for the agent to commit and push manually.
- **Non-git folder:** when the existing live file is non-empty, push backs up
  its exact bytes (BOM and newlines included) to
  `<state_dir>/backups/EDCoPilot.SpaceChatter.Custom.<YYYYMMDDTHHMMSS>.txt`
  (UTC; a same-second collision takes `-1`, `-2`, ...); a missing or 0-byte
  live file is not backed up. Then push writes the family bytes verbatim.

Output is UTF-8 without BOM, preserving the existing family file's dominant
newline (a new file uses `os.linesep`); dialogue is printable ASCII.

EDCoPilot must be closed before `edcsc.py push` writes the live file; ask
the user to close it, and to restart it afterwards so the new chatter loads.
Then ask the user to test the chatter in game. The `edcsc` scripts are
stdlib-only and never commit the content repository; `push` calls `git` via
stdlib `subprocess` only for the runtime repository (dirty status, staging
and committing the live file, and restoring/unstaging on failure). The agent
commits the content-repository artifacts and pushes both repositories'
commits to their remotes (see Commit conventions).

## Commit conventions

There are two repositories: the **content repository** (the skill's state and
generated artifacts) and the **runtime deployed-output repository**
(`<EDCoPilot root>/User custom files`, when git-backed).

**Content repository.** The `edcsc` scripts are stdlib-only and never commit
the content repository. **Commit the content-repository artifacts yourself**
after a write or push that changed them: stage `context/space-chatter/*` (the
rules JSON and manifest JSON), the generated family file
`generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt` and the
refreshed `generated/README.md`, and commit with a conventional subject:

- `feat: space chatter — <summary>` — new conversations, a new theme or a
  fresh set;
- `fix: space chatter — <summary>` — a correction to existing conversations,
  rules or validation findings.

End the commit message with the single attribution trailer, in the final
paragraph separated by one blank line:

`Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`

Then push the content repository's commits to its remote. Never commit the
live custom file or `<state_dir>/backups/` to the content repository.

**Runtime deployed-output repository.** When the live custom file's folder is
git-backed, `edcsc.py push --co-author "<value>"` commits the changed live
file there with subject `feat: deploy space chatter custom file` and the
`Co-authored-by: <value>` trailer. No timestamped backup is made there — git
history is the rollback. After the push, push the runtime repository's commit
to its remote. The runtime tree must be clean before push (push refuses a
dirty tree: commit, stash or remove the changes first; never sweep unrelated
changes into the live-file commit). Backups are never staged or committed.
With `EDCSC_AUTO_COMMIT=false` (or `0`/`no`/`off`), push makes no commit:
commit and push the live file in the runtime repository yourself. The git
flow and commit scope are in
[`references/workflow.md`](references/workflow.md).

## Human gates

Gates are the agent's discipline; the scripts refuse invalid operations, never
gate the workflow. Ask, and treat the answer as the instruction.

- **Interview:** never skip or merge phases; ask the questions in order, one
  phase at a time, and wait.
- **Preview:** never generate the full set before the human approves the 1–2
  samples per major theme.
- **Top-up conflicts:** if existing content exceeds a target or uses a theme
  removed from the rules, stop and ask the human to choose a full rewrite or
  adjusted rules targets/themes. Never trim or delete blocks without that
  choice.
- **Review gate:** no push until the independent review returns `PASS` or the
  human explicitly accepts the remaining findings. At most 3 review rounds;
  unresolved findings go to the human.
- **EDCoPilot closed for push:** closing EDCoPilot before the push and
  restarting it afterwards are the user's actions; ask, don't assume. The
  in-game test is the user's confirmation.
- **Facts and rules:** never invent lore facts; ask the human or check the
  lore sources. Never weaken a rule or trim content just to make validation
  pass — change the rule deliberately, with its reason, or change the content.
- **Push:** never run `edcsc.py push` before the review gate; after it,
  deploy, commit the content repository, push both repositories' commits to
  their remotes, and never bypass a refusal (`error:`/`fix:`). Relay every
  finding.

## References

Load a reference for the job in front of you; each is the single home for its
subject.

| Read this | When |
|---|---|
| [`references/format.md`](references/format.md) | Before composing or reviewing a block: `[example]`/`[\example]`, speakers, tokens, conditions, no-comment rule (`comment_forbidden`), no-REPLACE rule (`replace_forbidden`), manifest provenance, ASCII/UTF-8, canon meta-terms, master-file quirks, validation codes |
| [`references/workflow.md`](references/workflow.md) | Setup and operations: environment variables, paths, command and exit-code reference, payload shape, write, push, runtime-repo commit and backup semantics, newline/BOM policy, content vs runtime git flow, restart and test gate |
| [`references/interview.md`](references/interview.md) | The interview: four phases, pre-fill, persistence, preview gate |
| [`references/writing-brief.md`](references/writing-brief.md) | Before composing: the "make sense" checklist, token substitution fitness, canon as reality, good and bad examples |
| [`references/review.md`](references/review.md) | The independent review loop: dispatch, inputs, checklist, severities, verdict, fix loop, fallback |
| [`references/lore-sources.md`](references/lore-sources.md) | Before writing lore-grounded lines: where facts come from and what must never be invented |
| [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md) | The fill-in reviewer prompt dispatched in the Independent review step |
| [`assets/rules-example.json`](assets/rules-example.json) | The neutral rules schema example (key order and a valid 4 + 60% of 10 plan) |
| [`assets/generated-readme.md`](assets/generated-readme.md) | The shared `generated/README.md` template that `edcsc.py write` refreshes |
