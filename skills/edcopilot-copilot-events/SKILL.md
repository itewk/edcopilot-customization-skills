---
name: edcopilot-copilot-events
description: "Use when the user wants EDCoPilot copilot events for Elite Dangerous: authoring or updating the ship AI (Edie) personality's own event phrases and speech extensions in the custom SpeechExtensions file; defining a ship AI personality and personality profiles; tagging lines with speaker filters (the 21 wiki filters) and running the filter/silence report; creating, updating or topping up a profile; a REPLACE update that replaces shipped lines; validating a set; an independent review; a push into EDCoPilot.SpeechExtensions.Custom.txt; or any update, top-up, replace, validate, review or push of copilot events."
license: GPL-3.0
compatibility: Requires Windows (EDCoPilot), Python 3.14+, and git
metadata:
  version: "4.0.0"
---

# EDCoPilot Copilot Events

This skill builds and maintains the **copilot events** family for EDCoPilot in
Elite Dangerous: the **333 Edie-spoken tags** the ship AI speaks inside the
shared live file `EDCoPilot.SpeechExtensions.Custom.txt`, across 209 unique
wiki tags from the 21 remaining phrase groups, 35 master-only Edie tags and 90
`@Event<SampleName>` user-sample tags (one shared). Every line is plain (no
voice tags), belongs to one theme, may carry filters from a 21-filter plan,
and sounds like the profile's ship AI personality (Edie). Each personality
profile is one rules file at `context/copilot-events/profiles/<slug>.json`,
with an active-profile pointer `context/copilot-events/active.txt`, and its
own generated family file
`generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`.

Out of scope, owned by other skills: station events and station chatter
(`edcopilot-space-station-chatter`), system content
(`edcopilot-system-content`), canned phrases
(`edcopilot-canned-phrases`) and fleet-carrier events
(`edcopilot-fleet-carrier-chatter`). User-defined tokens, friend/date variants
and the excluded non-Edie and squadron-carrier tags are out of scope too (see
[`references/audit.md`](references/audit.md)).

**There is no manifest for this family.** Each block carries attribution
comments (`Prompted-By:` and `Authored-By:` naming this skill and version)
directly above its `@Tag` line; the attribution comments are the provenance.
`REPLACE` is a global option for the whole profile: when `replace_shipped` is
true the writer puts `REPLACE` as the first content line of every block.

Run every command from the content root as
`python <skill-dir>/scripts/edcpe.py [--profile <slug>] <command>`; the
root-level `--profile <slug>` goes before the command, and each command's
`--help` documents its flags. Exit codes are uniform: **0 success, 1
refused/findings, 2 usage error** (the usage message goes to stderr).

## Setup

The content root, EDCoPilot root and state directory resolve from environment
variables with the sibling skill's fallbacks, then documented defaults; an
empty value is as good as an absent one. Never hardcode a personal path. The
full table, derived paths and rules model live in
[`references/workflow.md`](references/workflow.md).

| Variable | Resolution |
|---|---|
| `EDCPE_CONTENT_ROOT` | `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory (the content repository) |
| `EDCPE_EDCOPILOT_ROOT` | `EDCG_EDCOPILOT_ROOT`, then `edcopilot-customization-generator.toml` `[roots].edcopilot`, then `C:/EDCoPilot` |
| `EDCPE_STATE_DIR` | the custom files folder `<EDCoPilot root>/User custom files` (backups live under `<state_dir>/backups`) |
| `EDCPE_AUTO_COMMIT` | default true; `false`/`0`/`no`/`off` (case-insensitive) disables the runtime-repository commit in `push`; any other value keeps it on |
| `EDCPE_PROFILE` | profile slug override; the root `--profile <slug>` flag wins; empty is absent |

The `doctor`/`status` `edcopilot root` line includes its `(source: ...)`
label. An ambient `EDCG_EDCOPILOT_ROOT` outranks the content config's
`[roots].edcopilot`, so before writing when targeting an isolated content
repository, verify the resolved root and its source, or set
`EDCPE_EDCOPILOT_ROOT` explicitly.

The **content repository** holds the state: the profile rules files under
`context/copilot-events/profiles/<slug>.json`, the active-profile pointer
`context/copilot-events/active.txt`, the generated family file
`generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`, and
the refreshed shared `generated/README.md`. The live custom file changes only
on an explicit push. The **runtime deployed-output repository** is the live
custom file's folder, `<EDCoPilot root>/User custom files`, when it directly
contains a `.git` entry (no parent-directory search); `edcpe.py doctor`
reports it on its `runtime repo` line (`OK` with `auto-commit on`/`off`, or
`WARN` with timestamped backups when not).

1. **Check the environment.** Run `edcpe.py doctor`: `OK`/`FAIL` lines with
   indented `fix:` hints under failures, plus bare `WARN` lines for optional
   files and a non-git `runtime repo` — none moves the exit code. Exit 0 when
   every checked item passes, 1 when any `FAIL` exists. Relay every `FAIL`
   with its `fix:` hint; do not proceed past a failure.
2. **The master file is read-only.** The shipped `<EDCoPilot
   root>/working/EDCoPilot.SpeechExtensions.txt` is the token inventory; the
   skill never writes it, and a missing master is a warning that degrades
   token checks to the shipped baseline.
3. **Close EDCoPilot before push.** EDCoPilot loads the custom files at
   startup; closing and restarting it is the user's action. Ask the user to
   close it before push writes a live file, and to restart it afterwards.

## Process

This skill owns one family: copilot events. Run these eleven steps in order on
a fresh run and on a resume. EDCoPilot must be closed before a push and
restarted afterwards; closing and restarting EDCoPilot is the user's action,
not something the scripts do.

1. **Resume and check the environment.** Run `edcpe.py doctor` and relay any
   `FAIL` with its `fix:` hint. Run `edcpe.py status` and `edcpe.py content`;
   on a fresh content root these are valid empty states. Read where things
   stand before changing anything (see Resume rule).
2. **Interview.** Run the four phases in
   [`references/interview.md`](references/interview.md), one phase at a time,
   pre-filled from `edcpe.py profile list`, `edcpe.py rules show` and, for the
   update mode, `edcpe.py content`; wait for the human's answers. Select an
   existing personality profile with `edcpe.py profile use <slug>` or create
   one with `edcpe.py profile new <slug> --label <text>`.
3. **Rules.** Persist the answers in the selected profile's rules file:
   scalars with `edcpe.py rules set`, lists with `edcpe.py rules list-set`,
   target overrides with `edcpe.py rules target-add` and
   `edcpe.py rules target-remove`, themes with `edcpe.py rules theme-add`,
   `edcpe.py rules theme-edit` and `edcpe.py rules theme-remove`, and filters
   with `edcpe.py rules filter-add`, `edcpe.py rules filter-edit` and
   `edcpe.py rules filter-remove`. Confirm the plan with
   `edcpe.py rules targets` (per-tag target table, theme balance and filter
   balance; exit 1 with `error:`/`fix:` until clean). Relay every `warning:`
   line from `edcpe.py rules targets` (high repetition risk) and ask the
   commander to lower the named tags' targets or add variation levers before
   generating. The twelve-key rules
   model is `label`, `personality`, `tone`, `themes`, `filters`,
   `target_total` (default 5; the five short name/address/acknowledgement
   tags are capped at 2 by default, shown as `default, cap 2`), ordered
   `target_overrides` (`pattern`/`count`, first match wins uncapped, count 0
   excludes a tag or glob group),
   `replace_shipped` (default false = supplement; true writes `REPLACE` first
   — the global option for the whole profile), `banned_words`, `lore_sources`,
   `canon_as_reality` (default true: Elite Dangerous canon is literal reality,
   never a game) and `language` (default `English`). Full rules semantics are
   in [`references/workflow.md`](references/workflow.md).
4. **Preview gate.** Show 1-2 samples per major tag, per major theme and at
   least one sample for each planned filter with a quota > 0 from Phase 4 of
   the interview, and get explicit approval. Major tags are the tags with the
   largest targets; include at least one sample per event group that has
   targets, and cover each targeted tag individually when 12 or fewer tags
   have targets. Do not proceed to full generation until the human approves
   (see Preview gate).
5. **Compose.** Default to top-up: read `edcpe.py content` first, keep the
   existing blocks, and add lines until each tag target is met; never trim.
   If existing content exceeds a target or uses a tag removed from the rules
   (or whose target became 0), stop and ask the human to choose either a full
   rewrite or adjusted rules targets, then continue. A full rewrite (or a
   fresh content root) composes the complete set from scratch. Write lines
   that make sense: every line per
   [`references/writing-brief.md`](references/writing-brief.md) and
   [`references/format.md`](references/format.md) — plain lines (no voice
   tags), allowed tokens only (no delivery/helper tokens), the leading filter
   chain matching the profile's filter plan and spread across tags, no
   probability prefix, ASCII and canon as reality. When re-emitting an
   unchanged block, preserve that block's `provenance` from `edcpe.py
   content`; there is no manifest, the attribution comments are the
   provenance. Never pad: if a tag cannot yield genuinely distinct lines with
   the profile's variation levers, stop and raise the sameness gate (see
   Human gates).
6. **Write.** Assemble the complete tag-block payload (`tag`, `lines`,
   `provenance`) and run `edcpe.py write --payload <file>` (`--payload -` for
   stdin); it validates the payload against the rules, renders the
   attribution comments, `@Tag`, optional `REPLACE` and lines, writes the
   family file atomically and refreshes `generated/README.md`; invalid
   payloads exit 1 and write nothing.
7. **Validate.** Run `edcpe.py validate`, adding `--live` to check the live
   custom file (`edcpe.py validate --live`). Findings print as
   `error:`/`warning:` lines on stderr; exit 1 on any error, and `validate` is
   silent on success (exit 0, no findings). Validation checks the plain shape
   (no voice tags), the 21 filters in the leading chain against the filter
   plan and quotas, tokens, `delivery_token_forbidden`, `probability_forbidden`,
   `REPLACE` placement, attribution
   (`attribution_missing`/`attribution_invalid`), canon meta-terms, banned
   words and ASCII; `--live` reports owned-tag foreign live blocks as
   `tag_conflict`. Validate the generated family first; `--live` against old
   live blocks can legitimately report `replace_missing`/`replace_unexpected`
   or count mismatches after a rule change until the next push replaces them,
   so push and then re-run `edcpe.py validate --live`. Fix every error and
   repeat until clean; understand the warnings (`master_missing`).
8. **Filter report.** Run `edcpe.py filter-report` (and
   `edcpe.py filter-report --tag <tag>` for one tag). It prints per-filter
   usage, the setting eligibility rows and `warning:` lines for every setting
   state that would leave 0 lines, less than 5% of lines, or silence any tag
   with content. Relay every `warning:` line and the settings that would
   all-but-silence the copilot; the human decides whether to keep the mix,
   adjust filter quotas or regenerate. Warnings never fail the command; never
   hide a silence warning.
9. **Independent review loop.** Dispatch a fresh-context reviewer with
   [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md) per
   [`references/review.md`](references/review.md). The first review pass
   begins with the mandatory sameness audit (per-tag distinct ideas);
   sameness findings go to the human with the reduce-target/add-levers
   options. Inputs include the profile
   rules file / `edcpe.py rules show` output, `edcpe.py rules targets` output,
   the `edcpe.py filter-report` output, the generated
   `Copilot-Events-<slug>.txt`, [`references/format.md`](references/format.md),
   [`references/writing-brief.md`](references/writing-brief.md),
   [`references/lore-sources.md`](references/lore-sources.md) and
   [`references/audit.md`](references/audit.md). The reviewer checks
   mechanical compliance plus judgement (makes sense, personality, event fit,
   special shapes, token fitness, delivery tokens, filter plan and mix
   spread, near-duplicates, theme balance, canon as reality, tone, banned
   words). Fix every Critical and Important finding (except first-pass
   sameness findings, which go to the human at the sameness gate), re-run
   `edcpe.py write --payload <file>`, `edcpe.py validate` and
   `edcpe.py filter-report`, and re-review. At most 3 review rounds;
   unresolved findings go to the human.
10. **Review gate and push.** With a `PASS` verdict (or explicit human
    acceptance of the remaining findings), ask the user to close EDCoPilot.
    Run `edcpe.py push --co-author "<value>"`; the value is the trailer text
    after `Co-authored-by: `, e.g.
    `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`. Push re-validates the
    family file and **surgically** reconciles the owned tag blocks into the
    shared live file (append missing blocks at EOF, replace this skill's
    attributed blocks in place, remove owned target-0 blocks so a profile swap
    removes the previous personality's blocks, preserve other skills' and
    user lines verbatim), refusing on an owned-tag live block without this
    skill's attribution (`tag_conflict`). In a git-backed runtime repository
    it commits the live file with subject
    `feat: deploy copilot events custom file` (no backup); in a non-git folder
    it backs up previous non-empty live content under `<state_dir>/backups/`.
    Push refuses without touching the live file when the family file is
    missing or invalid. Skip nothing before this gate.
11. **Commit, push, restart and test.** When the content root is a git
    repository, commit the content-repository artifacts (see Commit
    conventions) — `context/copilot-events/*`,
    `generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`
    and `generated/README.md` — and push the content repository's commits to
    its remote. If the content root has no `.git`, skip that commit and push
    (the generated artifacts are still written) and note it in the handoff.
    When the runtime folder is git-backed, push the runtime repository's
    commit too (if `EDCPE_AUTO_COMMIT` disabled the commit, commit and push
    the live file yourself). Ask the user to restart EDCoPilot and to test
    copilot events in game. Roll back through the runtime repository's git
    history when git-backed, otherwise restore the backup under
    `<state_dir>/backups/`.

## Resume rule

Run `edcpe.py status` and `edcpe.py content` before touching anything; the
content repository is the state and nothing carries over from a previous
session.

- `edcpe.py status` always exits 0 and prints six prose lines: `content
  root`, `edcopilot root`, `profiles` (`<N> profile(s), active: <slug>` or
  `none`), `rules` (`not configured`, `invalid` with the first problem, or
  `configured` with tag/override/theme/filter counts and
  `replace`/`supplement`), `generated` (`missing`, `invalid` with the first
  problem, or `<N> tag(s), <M> phrase(s)`), and `live` (`missing`, `in sync
  with generated (<N> block(s))`, or `differs from generated`, comparing the
  skill's attributed live blocks with the family rendering). Corrupt state is
  reported in its line, never an exception.
- `edcpe.py content` prints one JSON document for the selected profile:
  `present`, `profile`, `family_path`, `blocks` (each with `tag`, phrase
  `lines` with `REPLACE` excluded, and `provenance` from the attribution pair)
  and per-tag `tags` counts. A missing family is `present: false` with exit
  0. On a fresh content root with no profiles (no explicit `--profile`, no
  `EDCPE_PROFILE`, no readable active pointer and no profiles listed) it is a
  valid empty state: `present: false`, `profile: null`, `family_path: null`,
  empty `blocks` and `tags`, exit 0; an explicit missing `--profile`, a
  corrupt active pointer, or multiple profiles with no active pointer still
  refuses with exit 1. An attribution finding (`attribution_missing` or
  `attribution_invalid`) or parse finding refuses on stderr with exit 1 and
  no JSON — repair the pair or do a full rewrite.

A corrupt rules or attribution state is a refusal from the state commands:
the `rules` subcommands and `validate` print `edcpe: <error>` naming the file
(exit 1; `validate` after any accumulated findings), while `write` and `push`
refuse with an `error:`/`fix:` pair; `content` reads only the family file and
reports only attribution/parse refusals. Repair or regenerate it before
proceeding; never trust memory over what these commands report.

## Interview

The interview is the product, not paperwork in front of it. Four fixed phases
run one phase at a time; wait for the human's answers before the next phase
and never merge or skip a phase. Pre-fill from `edcpe.py profile list`, the
selected profile's rules file (`edcpe.py rules show`) and, for the update
mode, `edcpe.py content`; the preview phase has no persisted answer. Show the
pre-fill and confirm it with the human — the pre-fill is never an assumption.
The full phase text lives in
[`references/interview.md`](references/interview.md).

1. **Profile and update mode** — choose the personality profile
   (`edcpe.py profile list`, `edcpe.py profile use <slug>`, or
   `edcpe.py profile new <slug> --label <text>`); top-up (default, never trim)
   vs full rewrite; supplement vs the global `REPLACE` option
   (`replace_shipped` true writes `REPLACE` as the first content line of every
   block).
2. **Personality and content plan** — describe Edie's personality
   (`edcpe.py rules list-set personality ...`; recommend 3-7 concrete
   statements), the `label`, themes (`edcpe.py rules theme-add`,
   `edcpe.py rules theme-edit`, `edcpe.py rules theme-remove`), the filter mix
   (`edcpe.py rules filter-add`, `edcpe.py rules filter-edit`,
   `edcpe.py rules filter-remove`; map always/often/sometimes/rarely/never to
   share quotas, with lines allowed to carry several filters), `target_total`
   (recommend 5) and per-tag overrides (`edcpe.py rules target-add`,
   `edcpe.py rules target-remove`; a count of 0 excludes a tag or glob group,
   e.g. `Event*` -> 0 hides the 90 user-sample events). Confirm with
   `edcpe.py rules targets`. Edie's spoken name comes from EDCoPilot Settings
   via `<shipAIName>`; do not hardcode it.
3. **Tone, language and lore rules** — `tone`, `language`, `banned_words`,
   `lore_sources`, `canon_as_reality` (default true), all persisted in this
   profile's rules file. Never invent lore facts; ask the human or check
   [`references/lore-sources.md`](references/lore-sources.md). Mention that
   the commander's address and nicknames are EDCoPilot settings exposed
   through `<Commander>` and `<cmdraddress>`.
4. **Preview** — 1-2 sample lines per major tag (the tags with the largest
   targets; at least one per event group with targets, and every targeted tag
   when 12 or fewer get content), per major theme in line with the quotas
   from `edcpe.py rules targets`, and at least one sample for each planned
   filter with a quota > 0.

## Preview gate

Before generating the full set, show the human 1-2 samples per major tag, per
major theme and at least one sample per planned filter with a quota > 0, in
line with the quotas from `edcpe.py rules targets` (a zero-quota theme gets
none). **Major tags** are the tags with the largest targets (1-2 samples for
the top target tags); include at least one sample per event group that has
targets, and cover each targeted tag individually when 12 or fewer tags have
targets. One sample line may serve as the preview sample for its tag, theme
and filter at once. The preview is where the personality voice, the event
fit, the special tag shapes, the lore and the filter mix get approved before
the full set is written. Samples follow
[`references/writing-brief.md`](references/writing-brief.md) and
[`references/format.md`](references/format.md) exactly — plain ASCII lines
with no voice tags, allowed tokens, the leading filter chain from the filter
plan, no delivery tokens, no probability prefix and canon as reality — and
accepted samples may be kept in the final set (they count toward the targets);
a kept preview sample takes the final payload's provenance. Take feedback,
revise the samples and show them again; do not proceed to full generation
until the human approves the samples.

## Filter report

After `edcpe.py validate` is clean, run `edcpe.py filter-report` (and
`edcpe.py filter-report --tag <tag>` to inspect one tag). It simulates every
Ship AI Personality setting dimension in isolation over the profile's family
file and prints per-filter usage, the setting eligibility rows and `warning:`
lines for every state that would leave 0 lines, less than 5% of lines, or
silence any tag with content. Relay **every** `warning:` line to the
commander — for example "turning Alcohol Free ON would silence all 420 lines /
84 tags" — and never hide a silence warning. If a setting would silence or
all-but-silence the copilot, ask whether to keep the mix, adjust the filter
quotas (`edcpe.py rules filter-edit`/`filter-remove`/`filter-add`) or
regenerate. The validator never fails on silence (a drunk-sailor personality
may intentionally rely on `alcohol`); the human decides. The report exits 0
when it can compute the report; warnings never fail. The full model and
output lines are in [`references/workflow.md`](references/workflow.md).

## Independent review

The validator proves mechanical rule compliance; it cannot prove that the
content makes sense, is in character, fits its events and special tag shapes,
is lore-accurate, fits its tokens, avoids near-duplicates, spreads the filter
mix or matches the theme balance and tone. The independent review is the
judgement gate ([`references/review.md`](references/review.md)):

- Dispatch a reviewer with fresh context — a fresh reviewer subagent where the
  harness has one — using the filled-in
  [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md). The reviewer is
  never the session that wrote the content.
- Inputs: this profile's rules file
  (`context/copilot-events/profiles/<slug>.json`), the
  `edcpe.py rules show` and `edcpe.py rules targets` outputs, the
  `edcpe.py filter-report` output (so the reviewer sees the silence warnings
  and setting eligibility), the generated family file
  (`generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`),
  [`references/format.md`](references/format.md),
  [`references/writing-brief.md`](references/writing-brief.md),
  [`references/lore-sources.md`](references/lore-sources.md) and
  [`references/audit.md`](references/audit.md).
- The reviewer checks mechanical rule compliance and judgement (every tag
  block, plain lines with no voice tags, personality, event fit, special
  shapes, token fitness, delivery tokens, the leading filter chain and the 21
  filters against the filter plan and quotas, filter mix spread,
  near-duplicates, theme balance, canon as reality, tone, banned words,
  probability and ASCII), reporting each finding's severity (`Critical`,
  `Important` or `Minor`), tag, line numbers, issue and suggested fix, and
  ends with `Verdict: PASS` or `Verdict: CHANGES REQUIRED`.
- Fix every Critical and Important finding (except first-pass sameness
  findings, which go to the human at the sameness gate), re-run
  `edcpe.py write --payload <file>`, `edcpe.py validate` and
  `edcpe.py filter-report`, and re-review (at most 3 review rounds;
  unresolved findings go to the human). When the reviewer subagent cannot run
  — because no subagent tool exists or its model/provider is unreachable — a
  fresh session, the documented model fallback chain, or an explicit checklist
  pass is the fallback; never silent self-approval — say which fallback was
  used.

## Write and push

**Write.** `edcpe.py write --payload <file>` (or `--payload -` for stdin) validates the **complete** tag-block payload (`blocks` with `tag`, `lines` and `provenance`, plus an optional top-level `provenance` default) against the rules. Every block needs effective provenance with non-empty `model` and `thinking_level`; `prompted_by` falls back to the content config's `[commander].name`, then `unknown`. The writer renders each block as attribution comments (`Prompted-By:` then `Authored-By:` naming this skill and version), `@Tag`, optional `REPLACE` (first content line only when `replace_shipped` is true — the global option for the whole profile), and the phrase lines; it runs the same validation as `edcpe.py validate`, writes the family file atomically (UTF-8 without BOM) and refreshes `generated/README.md`. There is no manifest for this family: the attribution comments are the provenance. The full payload shape is in [`references/workflow.md`](references/workflow.md).

**Top-up preconditions.** Read `edcpe.py content` first; every existing block's tag must have an effective target at least its existing line count, and tags with target 0 must have no existing block. If existing content exceeds a target or a target became 0 (or a tag was removed from the rules), do not delete lines: stop and ask the human to choose either a full rewrite or adjusted rules targets, then continue. Never trim. Preserve that block's `provenance` from `edcpe.py content` when a block is carried over unchanged; a modified block takes the current payload's provenance, and a top-level payload `provenance` never stamps blocks it did not author. A missing or unparseable attribution pair is a parser finding: `content` refuses (stderr findings, exit 1, no JSON) — repair the pair or resolve with a full rewrite.

**Push.** `edcpe.py push --co-author "<value>"` re-validates the family file (any error finding or invalid/missing rules refuses before any write, backup or commit), then **surgically** reconciles only this skill's owned tag blocks into the shared live `EDCoPilot.SpeechExtensions.Custom.txt`: append a missing owned-tag block at EOF, replace this skill's attributed live block in place, remove an owned target-0 block, and preserve every other line — station events, system content, canned phrases, fleet-carrier events, user header comments, user-defined tokens and blank lines outside the owned region — verbatim. An owned-tag live block **without** this skill's attribution refuses (`tag_conflict`, naming the tag and line) and leaves the live file untouched; the human resolves the conflict by manual edit. A duplicate attributed live block for the same owned tag also refuses. When the reconciled bytes already equal live, push is a no-op (no write, no backup, no commit) and exits 0. A profile swap (push profile A, then profile B) replaces A's attributed blocks for shared tags and removes A's blocks for tags absent from B, so the live file ends holding only B's copilot-event blocks plus other skills' and user lines.

How push deploys depends on the live file's folder (`<EDCoPilot root>/User custom files`):

- **Unchanged live file:** a no-op — no write, no backup, no commit, exit 0.
- **Git-backed runtime repository** (a `.git` entry directly in the folder, no parent search): no timestamped backup. Push refuses a dirty runtime tree (`git status --porcelain --untracked-files=all` non-empty); with auto-commit on it also refuses a missing, blank or multiline `--co-author`. It writes the live file atomically, stages only the live file (never `backups/`), and commits it with subject `feat: deploy copilot events custom file`, a blank line, and `Co-authored-by: <value>`; a failed stage or commit restores the previous live bytes, unstages best-effort and refuses. With `EDCPE_AUTO_COMMIT` set to `false`/`0`/`no`/`off`, push writes without committing, leaving the runtime repository dirty for the agent to commit.
- **Non-git folder:** a non-empty existing live file is backed up byte-exact to `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` (UTC; same-second collisions take `-1`, `-2`, ...); a missing or 0-byte live file is not backed up. Push then writes the reconciled bytes. On a non-git runtime folder `--co-author` is not needed and is ignored (the timestamped backup is used instead of a runtime commit).

Output is UTF-8 without BOM; push preserves the live file's dominant newline (a new file uses `os.linesep`); content lines are printable ASCII; attribution comment lines may carry the 🤖 emoji. EDCoPilot must be closed before a push writes the live file; ask the user to close it and to restart it afterwards, then ask them to test copilot events in game. The `edcpe` scripts are stdlib-only and never commit the content repository; push calls `git` via stdlib `subprocess` only for the runtime repository. The agent commits the content-repository artifacts and pushes both repositories' commits to their remotes (see Commit conventions).

## Commit conventions

There are two repositories: the **content repository** (the skill's state and
generated artifacts) and the **runtime deployed-output repository**
(`<EDCoPilot root>/User custom files`, when git-backed).

**Content repository.** The `edcpe` scripts are stdlib-only and never commit
the content repository. Commit the artifacts yourself after a write or push
that changed them: stage `context/copilot-events/*` (the profile rules files),
`generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt` and
the refreshed `generated/README.md`, with subject
`feat: copilot events — <summary>` for new lines, profiles, themes, filters
or a fresh set, or `fix: copilot events — <summary>` for a correction. End
the commit message with the single attribution trailer, in the final paragraph
separated by one blank line:

`Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`

Then push the content repository's commits to its remote. Never commit the
live custom file or `<state_dir>/backups/` to the content repository.

**Runtime deployed-output repository.** When the live folder is git-backed,
`edcpe.py push --co-author "<value>"` commits the changed live file there with
subject `feat: deploy copilot events custom file` and the
`Co-authored-by: <value>` trailer; `--co-author` is only used for a git-backed
runtime commit (on a non-git folder it is not needed and is ignored); no
timestamped backup is made there — git history is the rollback. After the
push, push the runtime repository's commit to its remote. The runtime tree
must be clean before push, backups are never staged or committed, and with
`EDCPE_AUTO_COMMIT=false` commit and push the live file yourself. The git
flow is in [`references/workflow.md`](references/workflow.md).

## Human gates

Gates are the agent's discipline; the scripts refuse invalid operations, never
gate the workflow. Ask, and treat the answer as the instruction.

- **Interview:** never skip or merge phases; ask one phase at a time and wait.
- **Preview:** never generate the full set before the human approves the 1-2
  samples per major tag, per major theme and per planned filter (including
  the filter-mix samples).
- **Top-up conflicts:** if existing content exceeds a target or uses a tag
  removed from the rules (or whose target became 0), stop and ask the human to
  choose a full rewrite or adjusted rules targets. Never trim or delete blocks
  without choice.
- **Sameness gate:** when `edcpe.py rules targets` warns or the first-round
  review flags sameness, stop and ask the commander to choose: lower the
  affected tags' targets (`edcpe.py rules target-add <pattern> <count>`;
  trimming those tags is allowed only with this explicit choice), add
  variation levers (personality statements, themes, tone, filter quotas the
  commander accepts), or accept; never pad to hit a count.
- **Filter report:** relay every `warning:` line; the human decides whether to
  keep the mix, adjust the filter quotas or regenerate.
- **Review gate:** no push until the independent review returns `PASS` or the
  human explicitly accepts the remaining findings (at most 3 review rounds;
  unresolved findings go to the human).
- **EDCoPilot closed for push:** closing EDCoPilot before the push and
  restarting it afterwards are the user's actions; ask, don't assume. The
  in-game test is the user's confirmation.
- **Facts and rules:** never invent lore facts; ask the human or check the lore
  sources. Never weaken a rule or trim content just to make validation pass —
  change the rule deliberately, with its reason, or change the content.
- **Push:** never run `edcpe.py push` before the review gate. After it,
  deploy, commit the content repository, push both repositories' commits to
  their remotes, and never bypass a refusal (`error:`/`fix:`). Relay every
  finding and every filter-report warning.
- **Owned-tag conflicts:** an owned-tag live block without this skill's
  attribution is a `tag_conflict` refusal; never overwrite it — present the
  conflict to the human to resolve by manual edit.
- **Other families:** station events and station chatter, system content,
  canned phrases and fleet-carrier events belong to other skills; never
  hand-edit their blocks. Push preserves them verbatim.

## References

Load a reference for the job in front of you; each is the single home for its
subject.

| Read this | When |
|---|---|
| [`references/format.md`](references/format.md) | Copilot-events format before composing or reviewing a block: the 333-tag ownership summary, the plain shape (no voice tags), the 21 filters with their EDCoPilot setting bindings and All Business special semantics, the filter plan and quotas, allowed tokens and the token formula, delivery-token bans, the attribution pair, the global `REPLACE` option, encoding, canon meta-terms, master read-only quirks, live mode and every validation code |
| [`references/audit.md`](references/audit.md) | The owned-tag audit: the 21-group / 209-tag coverage table, the excluded non-Edie and control/liner tags, the six squadron-carrier tags and backlog note, the 35 master-only Edie tags and spelling aliases, the 90 `@Event<SampleName>` user-sample tags, out-of-scope surfaces and snapshot dates |
| [`references/workflow.md`](references/workflow.md) | Setup and operations: environment variables, paths, profile slugs and resolution, the twelve-key rules model with targets/themes/filters balance, the filter-report model and output, the command and exit-code reference, payload shape, write/read, surgical push, profile swap, runtime-repo commit and backup semantics, top-up preconditions and provenance ruling, status and doctor, restart and test gate, git flow |
| [`references/interview.md`](references/interview.md) | The four-phase interview: profile and update mode, personality and content plan (themes, qualitative-to-quota filter mapping, `target_total` 5 and `Event*` -> 0), tone/language/lore rules, preview gate with one sample per planned filter, pre-fill and persistence commands |
| [`references/writing-brief.md`](references/writing-brief.md) | Writing copilot events that make sense: the make-sense checklist per event group, personality voice, special-shape tags (addresses, insults, adjective fragments, gerund crime description, power salutes/comments, event one-liners, spaced names), token fitness, documented and master-observed tokens only, filter mix spread, theme pacing, canon as reality, good and bad examples |
| [`references/review.md`](references/review.md) | The independent review loop: dispatch, inputs (including the filter-report output), checklist, severities, verdict, fix loop, fallback |
| [`references/lore-sources.md`](references/lore-sources.md) | Lore sources before writing lore-grounded lines: this profile's rules and `lore_sources`, the context repository, play history, stable canon, what must never be invented and the no-user-defined-tokens note |
| [`assets/generated-readme.md`](assets/generated-readme.md) | The shared `generated/README.md` template that write refreshes |
| [`assets/rules-example.json`](assets/rules-example.json) | The neutral copilot-events rules schema example (twelve keys in schema order, empty personality/tone/themes/filters/overrides/banned words/lore sources, `target_total: 5`, `replace_shipped: false`, `canon_as_reality: true`, `language: "English"`) |
| [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md) | The fill-in reviewer prompt dispatched in the Independent review step |
