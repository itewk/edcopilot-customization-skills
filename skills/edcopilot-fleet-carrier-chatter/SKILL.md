---
name: edcopilot-fleet-carrier-chatter
description: "Build and maintain EDCoPilot fleet carrier speech content for Elite Dangerous: the 43 fleet carrier events tags in the shared SpeechExtensions custom file (fleet-carrier-events). Interview the player for the carrier's themes, plots, lore, tone and rules, choose a top-up update or a full rewrite, choose supplement or the global REPLACE option, preview samples per major tag, theme and plot, generate chatter that makes sense, validate it, run an independent review, write the generated family file, and push it into the live custom file. Covers owner events, the VIP, Wingman, Squadron, Faction and Standard visitor tiers, and own-carrier social space chatter. Use for a new fleet carrier chatter set, carrier chatter, fleet carrier events, a speech extension update or replace, a theme or plot review, or an update and review of EDCoPilot's custom speech files."
license: GPL-3.0
compatibility: Requires Windows (EDCoPilot), Python 3.14+, and git
metadata:
  version: "3.1.0"
---

# EDCoPilot Fleet Carrier Chatter

This skill builds and maintains the **fleet carrier events** family for EDCoPilot in Elite Dangerous: 43 SpeechExtensions fleet-carrier tags inside
the shared live file `EDCoPilot.SpeechExtensions.Custom.txt`, split into two event lanes:

- **Owner-side lane (13)** — **owner events (9)** on the commander's own carrier (`@FleetCarrierOwner*`) and **own-carrier social-space events (4)**:
  `@SocialSpaceChatterAdsOwnFCExclusive`, `@SocialSpaceChatterAdsOwnFCAdditional`, `@SocialSpaceChatterOwnFCExclusive` and
  `@SocialSpaceChatterOwnFCAdditional`. Both own-FC ads tags require `(forcetannoy)` on every line; ads use `AdVoice2`-`AdVoice6`, announcement-style
  lines `AdVoice1`. Own-FC ads and chatter are each one per set (`own_fc_ads`/`own_fc_chatter`, default `exclusive`; the unselected tag has target 0).
- **Visitor lane (30 = 6 moments x 5 relationship tiers)** — Welcome, DockingGranted, Docked, OnDeck, Launched and ExitFireZone for the VIP, Wingman,
  Squadron, Faction and Standard tiers. Visitor events play at another commander's carrier: they are generic, draw on the general universe
  themes/lore, and we recommend 5 phrase lines for them.

All 43 tags are **voice-led**: every content line begins with an allowed `[<voice>]` tag, and a multi-character conversation is one line with
`[<voice>]` chunks. Relationship tiers are VIP > Wingman > Squadron > Faction > Standard. The 13 officer tokens/voices and `fcCaptain` are allowed on
owner-side only (9 owner + 4 own-FC social events) as `[<voice>]` tags and inline `<token>` text: `fcRefuel`, `fcRepair`, `fcRearm`, `fcCommodities`,
`fcVoucherRedemption`, `fcExploration`, `fcShipyard`, `fcOutfitting`, `fcCarrierFuel`, `fcBartender`, `fcVistaGenomics`, `fcBlackMarket`,
`fcPioneerSupplies`. Visitor events keep `fcOwnerCaptain`, `fcOwner*` and `stationname` and reject officer roles and `fcCaptain`. Plots belong to
owner-side events by default: `visitor_plots` false (default) scopes plot tags to owner-side only (empty plot tags = owner-side tags); true allows
visitor plots. Visitor lines follow `visitor_tone` when set, falling back to `tone`. The rules' `installed_services` list (default `[]`, empty =
unrestricted) records the human-confirmed carrier services: `edcfc.py carrier-services` scans the read-only journals to detect them, and the interview
asks the human to confirm or correct the list before any content is written.

Out of scope, owned by other skills: station events and station chatter (`edcopilot-space-station-chatter`), system content
(`edcopilot-system-content`) and canned phrases (`edcopilot-canned-phrases`). Galnet- or news-driven chatter is out of scope too.

**There is no manifest for this family.** Each block carries attribution comments (`Prompted-By:` and `Authored-By:` naming this skill and version)
directly above its `@Tag` line; the attribution comments are the provenance. `REPLACE` is a global option for the whole family: when `replace_shipped`
is true the writer puts `REPLACE` as the first content line of every block.

Run every command from the content root as `python <skill-dir>/scripts/edcfc.py <command>`; each command's `--help` documents its flags. Exit codes
are uniform: **0 success, 1 refused/findings, 2 usage error** (the usage message goes to stderr).

## Setup

The content root, EDCoPilot root and state directory resolve from environment
variables with the sibling skill's fallbacks, then documented defaults; an
empty value is as good as an absent one. Never hardcode a personal path. The
full table, derived paths and rules model live in
[`references/workflow.md`](references/workflow.md).

| Variable | Resolution |
|---|---|
| `EDCFC_CONTENT_ROOT` | `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory (the content repository) |
| `EDCFC_EDCOPILOT_ROOT` | `EDCG_EDCOPILOT_ROOT`, then `edcopilot-customization-generator.toml` `[roots].edcopilot`, then `C:/EDCoPilot` |
| `EDCFC_STATE_DIR` | the custom files folder `<EDCoPilot root>/User custom files` (backups live under `<state_dir>/backups`) |
| `EDCFC_AUTO_COMMIT` | default true; `false`/`0`/`no`/`off` (case-insensitive) disables the runtime-repository commit in `push`; any other value keeps it on |
| `EDCFC_JOURNAL_DIR` | `EDCPH_JOURNAL_DIR`, then `EDCG_JOURNAL_DIR`, then `%USERPROFILE%\Saved Games\Frontier Developments\Elite Dangerous`; the read-only journal folder scanned by `edcfc.py carrier-services` (journals are never written) |

The `doctor`/`status` `edcopilot root` line includes its `(source: ...)`
label. An ambient `EDCG_EDCOPILOT_ROOT` outranks the content config's
`[roots].edcopilot`, so before writing when targeting an isolated content
repository, verify the resolved root and its source, or set
`EDCFC_EDCOPILOT_ROOT` explicitly.

The **content repository** holds the state: this skill's own rules file at
`context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`,
its generated family file
`generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`, and
the refreshed shared `generated/README.md`. The live custom file changes only
on an explicit push. The **runtime deployed-output repository** is the live
custom file's folder, `<EDCoPilot root>/User custom files`, when it directly
contains a `.git` entry (no parent-directory search); `edcfc.py doctor`
reports it on its `runtime repo` line (`OK` with `auto-commit on`/`off`, or
`WARN` with timestamped backups when not).

1. **Check the environment.** Run `edcfc.py doctor`: `OK`/`FAIL` lines with
   indented `fix:` hints under failures, plus bare `WARN` lines for optional
   files and a non-git `runtime repo` — none moves the exit code. Exit 0 when
   every checked item passes, 1 when any `FAIL` exists. Relay every `FAIL`
   with its `fix:` hint; do not proceed past a failure.
2. **The master file is read-only.** The shipped `<EDCoPilot
   root>/working/EDCoPilot.SpeechExtensions.txt` is the token and voice
   inventory; the skill never writes it, and a missing master is a warning
   that degrades checks to the shipped baseline.
3. **Close EDCoPilot before push.** EDCoPilot loads the custom files at
   startup; closing and restarting it is the user's action. Ask the user to
   close it before push writes a live file, and to restart it afterwards.

## Process

This skill owns one family: fleet carrier events. Run these ten steps in
order on a fresh run and on a resume. EDCoPilot must be closed before a push
and restarted afterwards; closing and restarting EDCoPilot is the user's
action, not something the scripts do.

1. **Resume and check the environment.** Run `edcfc.py doctor` and relay any
   `FAIL`. Run `edcfc.py status` and `edcfc.py content`; on a fresh content
   root these are valid empty states. Read where things stand before changing
   anything (see Resume rule).
2. **Interview.** Run the four phases in
   [`references/interview.md`](references/interview.md), one phase at a time,
   pre-filled from `edcfc.py rules show` and, for the update mode, from
   `edcfc.py content`; wait for the human's answers. Phase 2 begins with the
   carrier services check: run `edcfc.py carrier-services`, show the detected
   carrier and installed/not-installed services (crew names/tokens), ask the
   human to confirm or correct them, and persist the confirmed tokens with
   `edcfc.py rules list-set installed_services <tokens...>`; never silently
   trust journals, and never write content for uninstalled services.
3. **Rules.** Persist the answers in this skill's own rules file (not shared
   with Space Chatter): scalars with `edcfc.py rules set`, lists with
   `edcfc.py rules list-set`, target overrides with `edcfc.py rules target-add`
   and `edcfc.py rules target-remove`, themes with `edcfc.py rules theme-add`,
   `edcfc.py rules theme-edit` and `edcfc.py rules theme-remove`, plots with
   `edcfc.py rules plot-add`, `edcfc.py rules plot-edit` and
   `edcfc.py rules plot-remove`. New keys persist with
   `edcfc.py rules set own_fc_ads exclusive|additional`,
   `edcfc.py rules set own_fc_chatter exclusive|additional`,
   `edcfc.py rules set visitor_plots true|false`,
   `edcfc.py rules list-set visitor_tone <item> ...` and
   `edcfc.py rules list-set installed_services <token> ...`. Confirm the plan
   with `edcfc.py rules targets` (per-tag target table, theme balance quotas,
   plot balance quotas and tag scopes; exit 1 with `error:`/`fix:` until
   clean). The fifteen-key rules model is `replace_shipped` (default false =
   supplement; true writes `REPLACE` first — the global option for the whole
   family), `target_total`, ordered `target_overrides` (`pattern`/`count`,
   first match wins, target 0 excludes the tag), `own_fc_ads` and
   `own_fc_chatter` (`exclusive` default or `additional`; one per set and the
   unselected own-FC tag has target 0), `themes` (every line belongs to one
   theme; `name`, `description`, `lore`, `count` or `percent`, one kind),
   `plots` (running storylines/gags; `name`, `description`, `lore`, `count`
   or `percent`, optional `tags` scope; at most one plot per line; quotas may
   cover part of the set), `visitor_plots` (default false: plots owner-side
   only, empty plot tags = owner-side tags; true allows visitor plots), `tone`
   (default one sci-fi inspiration rule: science-fiction shows and books such
   as The Expanse, Firefly, Star Trek and Battlestar Galactica for inspiration
   only, never direct references, quotations, name-drops or crossovers),
   `visitor_tone` (default empty; visitor style, falling back to `tone`),
   `installed_services` (default empty = unrestricted; non-empty limits
   owner-side officer tokens and voices to the confirmed services, disallowed
   ones are `token_unknown`/`voice_unknown`, visitor tags unaffected),
   `banned_words`, `lore_sources`, `canon_as_reality` (default true: Elite
   Dangerous canon is literal reality, never a game) and `language` (default
   `English`). Full rules semantics are in
   [`references/workflow.md`](references/workflow.md).
4. **Preview gate.** Show 1–2 samples per major tag, per major theme and per
   plot from Phase 4 of the interview and get explicit approval. Major tags
   are the tags with the largest targets; include at least one sample per tag
   family that has targets (owner, visitor tiers, own-FC social), and cover
   each targeted tag individually when 12 or fewer tags have targets. One
   sample line may serve as the preview sample for its tag, theme and plot at
   once. Do not proceed to full generation until the human approves (see
   Preview gate).
5. **Compose.** Default to top-up: read `edcfc.py content` first, keep the
   existing blocks, and add lines until each tag target is met; never trim.
   If existing content exceeds a target or uses a theme or tag removed from
   the rules (or a tag whose target became 0), stop and ask the human to
   choose either a full rewrite or adjusted rules targets/themes, then
   continue. A full rewrite (or a fresh content root) composes the complete
   set from scratch. Write lines that make sense: every line per
   [`references/writing-brief.md`](references/writing-brief.md) and
   [`references/format.md`](references/format.md) — voice-led lines, allowed
   voices, relationship-tier register, officer characterisation, token
   fitness, filters (`(forcetannoy)` on both own-FC ads tags), no probability
   prefix, canon as reality and ASCII. Keep the lanes distinct: officer roles,
   `fcCaptain` and plots are owner-side by default; visitor lines are generic
   (general universe themes/lore, `visitor_tone`, no plots unless
   `visitor_plots` true), and only the selected Exclusive/Additional own-FC
   tag is written. When re-emitting an unchanged block,
   preserve that block's `provenance` from `edcfc.py content`; there is no
   manifest, the attribution comments are the provenance.
6. **Write.** Assemble the complete tag-block payload (`tag`, `lines`,
   `provenance`) and run `edcfc.py write --payload <file>` (`--payload -` for
   stdin); it validates the payload against the rules, renders the
   attribution comments, `@Tag`, optional `REPLACE` and lines, writes the
   family file atomically and refreshes `generated/README.md`; invalid
   payloads exit 1 and write nothing.
7. **Validate.** Run `edcfc.py validate`, adding `--live` to check the live
   custom file (`edcfc.py validate --live`). Findings print as
   `error:`/`warning:` lines on stderr; exit 1 on any error, and `validate` is
   silent on success (exit 0, no findings). Validation checks
   the voice-led shape, voices, filters (`(forcetannoy)` on both own-FC ads
   tags, `(allbusiness)` banned), tokens, the no-probability-prefix rule,
   `REPLACE` placement, attribution (`attribution_missing`/
   `attribution_invalid`) and `tag_conflict` in live. Validate the generated
   family first; `--live` against old live blocks can legitimately report
   `replace_missing`/`replace_unexpected` or count mismatches after a rule
   change until the next push replaces them, so push and then re-run
   `validate --live`. Fix every error and repeat until clean; understand the
   warnings (`master_missing`).
8. **Independent review loop.** Dispatch a fresh-context reviewer with
   [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md) per
   [`references/review.md`](references/review.md). Fix every Critical and
   Important finding, re-run `edcfc.py write --payload <file>` and
   `edcfc.py validate`, and re-review. At most 3 review rounds; unresolved
   findings go to the human.
9. **Review gate and push.** With a `PASS` verdict (or explicit human
   acceptance of the remaining findings), ask the user to close EDCoPilot.
   Run `edcfc.py push --co-author "<value>"`; the value is the trailer text
   after `Co-authored-by: `, e.g. `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`.
   Push re-validates the family file and **surgically** reconciles the owned
   tag blocks into the shared live file (append missing blocks at EOF, replace
   this skill's attributed blocks in place, remove owned target-0 blocks,
   preserve edcsc station events, edcg `System-Colonization`, edcph
   `NPC-Phrases` and user lines verbatim), refusing on an owned-tag live block
   without this skill's attribution (`tag_conflict`). In a git-backed runtime
   repository it commits the live file with subject
   `feat: deploy fleet carrier events custom file` (no backup); in a non-git
   folder it backs up previous non-empty live content under
   `<state_dir>/backups/`. Push refuses without touching the live file when
   the family file is missing or invalid. Skip nothing before this gate.
10. **Commit, push, restart and test.** When the content root is a git
    repository, commit the content-repository artifacts (see Commit
    conventions) — `context/fleet-carrier-events/*`,
    `generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`
    and `generated/README.md` — and push the content repository's commits to
    its remote. If the content root has no `.git`, skip that commit and push
    (the generated artifacts are still written) and note it in the handoff.
    When the runtime folder is git-backed, push the runtime
    repository's commit too (if `EDCFC_AUTO_COMMIT` disabled the commit,
    commit and push the live file yourself). Ask the user to restart EDCoPilot
    and to test fleet carrier events in game. Roll back through the runtime
    repository's git history when git-backed, otherwise restore the backup
    under `<state_dir>/backups/`.

## Resume rule

Run `edcfc.py status` and `edcfc.py content` before touching anything; the
content repository is the state and nothing carries over from a previous
session.

- `edcfc.py status` always exits 0 and prints five prose lines: `content
  root`, `edcopilot root`, `rules` (`not configured`, `invalid` with the first
  problem, or `configured` with tag/override/theme/plot counts and
  `replace`/`supplement`), `generated` (`missing`, `invalid` with the first
  problem, or `<N> tag(s), <M> phrase(s)`), and `live` (`missing`, `in sync
  with generated (<N> block(s))`, or `differs from generated`, comparing the
  skill's attributed live blocks with the family rendering). Corrupt state is
  reported in its line, never an exception.
- `edcfc.py content` prints one JSON document: `present`, `family_path`,
  `blocks` (each with `tag`, phrase `lines` with `REPLACE` excluded, and
  `provenance` from the attribution pair) and per-tag `tags` counts. A missing
  family is `present: false` with exit 0; an attribution finding
  (`attribution_missing` or `attribution_invalid`) or parse finding refuses on
  stderr with exit 1 and no JSON — repair the pair or do a full rewrite.

A corrupt rules or attribution state is a refusal from the state commands:
the `rules` subcommands and `validate` print `edcfc: <error>` naming the file
(exit 1; `validate` after any accumulated findings), while `write` and `push`
refuse with an `error:`/`fix:` pair; `content` reads only the family file and
reports only attribution/parse refusals. Repair or regenerate it before
proceeding; never trust memory over what these commands report.

## Interview

The interview is the product, not paperwork in front of it. Four fixed phases
run one phase at a time; wait for the human's answers before the next phase
and never merge or skip a phase. Pre-fill from this skill's own rules file
(`edcfc.py rules show`) and, for the update mode, from `edcfc.py content`; the
preview phase has no persisted answer. Show the pre-fill and confirm it with
the human — the pre-fill is never an assumption. The full phase text lives in
[`references/interview.md`](references/interview.md).

1. **Mode and update** — top-up (default, never trim) vs full rewrite, then
   supplement vs the global `REPLACE` option (`replace_shipped` true writes
   `REPLACE` as the first content line of every block).
2. **Content plan** — first the carrier services check: run
   `edcfc.py carrier-services`, show the detected carrier (name and callsign)
   with installed and not-installed services (crew names/tokens), confirm or
   correct the list with the human, and persist `installed_services` with
   `edcfc.py rules list-set installed_services <tokens...>` (empty =
   unrestricted; never silently trust journals). Then `target_total` (recommend 5 phrase lines for the 30
   visitor tags; persist with `target_total 5` plus owner-side overrides such
   as `FleetCarrierOwner*`/`SocialSpaceChatter*OwnFC*`), ordered per-tag
   `target_overrides` (`pattern`/`count`; target 0 excludes the tag), own-FC
   modes (confirm Exclusive default for `own_fc_ads` and `own_fc_chatter`),
   visitor plots (recommend no; `visitor_plots`), themes (every line belongs
   to a theme, count or percent, one kind) and plots (running storylines and
   gags; `name`, `description`, `lore`, `count` or `percent`, optional `--tag`
   scope; a line carries at most one plot; plan quotas may cover part of the
   set; plots owner-side by default, empty plot tags = owner-side). Check with
   `edcfc.py rules targets` (targets, theme balance, plot balance and tag
   scopes).
3. **Voice, tone and lore rules** (this skill's own rules file, not shared
   with Space Chatter) — a default tone rule is pre-filled (science-fiction
   shows and books such as The Expanse, Firefly, Star Trek and Battlestar
   Galactica for inspiration only, never direct references, quotations,
   name-drops or crossovers); show it and confirm with the human, who may keep,
   edit or replace it. Also visitor tone (`visitor_tone`: other commanders'
   carriers all business, humour or other elements; empty falls back to
   `tone`), banned words, lore sources, canon-as-reality (default yes: Elite
   Dangerous canon is literal reality, never a game or a simulation) and
   language.
4. **Preview** — 1–2 sample lines/dialogues per major tag (the tags with the
   largest targets, at least one per tag family with targets, and every
   targeted tag when 12 or fewer have targets), per major theme and per plot
   for approval before full generation.

Persist answers with the commands in Process step 3. Never invent lore facts:
ask the human or check [`references/lore-sources.md`](references/lore-sources.md).

## Preview gate

Before generating the full set, show the human 1–2 samples per major tag, per
major theme and per plot, in line with the quotas and tag scopes from
`edcfc.py rules targets` (a zero-quota theme or plot gets none). **Major tags**
are the tags with the largest targets (1–2 samples for the top target tags);
include at least one sample per tag family that has targets (owner, visitor
tiers, own-FC social), and cover each targeted tag individually when 12 or
fewer tags have targets. One sample line may serve as the preview sample for
its tag, theme and plot at once. The preview
is where the voice, tier register, officer characterisation, lore and token
substitution get approved before the full set is written. Samples follow
[`references/writing-brief.md`](references/writing-brief.md) and
[`references/format.md`](references/format.md) exactly — voice-led ASCII
lines, allowed voices and tokens, filters (`(forcetannoy)` on the own-FC ads
tags), no probability prefix and canon as reality — and accepted samples may
be kept in the final set (they count toward the targets); a kept preview
sample takes the final payload's provenance. Take feedback,
revise the samples and show them again; do not proceed to full generation
until the human approves the samples.

## Independent review

The validator proves mechanical rule compliance; it cannot prove that the
content makes sense, is in character, fits its relationship tiers, is
lore-accurate, fits its tokens, avoids near-duplicates, or matches the tone
and the theme/plot balance. The independent review is the judgement gate
([`references/review.md`](references/review.md)):

- Dispatch a reviewer with fresh context — a fresh reviewer subagent where the
  harness has one — using the filled-in
  [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md). The reviewer is
  never the session that wrote the content.
- Inputs: this skill's rules file
  (`context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`),
  the `edcfc.py rules show` and `edcfc.py rules targets` outputs (targets and
  quotas — so a reviewer without a shell still has them), the generated family
  file (`generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`),
  [`references/format.md`](references/format.md),
  [`references/writing-brief.md`](references/writing-brief.md) and
  [`references/lore-sources.md`](references/lore-sources.md).
- The reviewer checks mechanical rule compliance and judgement (makes sense,
  characterisation, tier fit and register, lore accuracy, token fitness,
  near-duplicates, theme balance, plot balance and scope, owner-side officer
  scope, mode exclusivity (unselected own-FC tag), visitor lane and
  `visitor_plots`/`visitor_tone`, tone, sci-fi inspiration without direct
  reference, canon as reality), reporting each
  finding's severity (`Critical`, `Important` or
  `Minor`), tag, line numbers, issue and suggested fix, and ends with
  `Verdict: PASS` or `Verdict: CHANGES REQUIRED`.
- Fix every Critical and Important finding, re-run
  `edcfc.py write --payload <file>` and `edcfc.py validate`, and re-review (at
  most 3 review rounds; unresolved findings go to the human). When no subagent
  tool exists, a fresh session or an explicit checklist pass is the fallback;
  never silent self-approval — say which fallback was used.

## Write and push

**Write.** `edcfc.py write --payload <file>` (or `--payload -` for stdin)
validates the **complete** tag-block payload (`blocks` with `tag`, `lines` and
`provenance`, plus an optional top-level `provenance` default) against the
rules. Every block needs effective provenance with non-empty `model` and
`thinking_level`; `prompted_by` falls back to the content config's
`[commander].name`, then `unknown`. The writer renders each block as
attribution comments (`Prompted-By:` then `Authored-By:` naming this skill and
version), `@Tag`, optional `REPLACE` (first content line only when
`replace_shipped` is true — the global option for the whole family), and the
phrase lines; it runs the same validation as `edcfc.py validate`, writes the
family file atomically (UTF-8 without BOM) and refreshes `generated/README.md`.
There is no manifest for this family: the attribution comments are the
provenance. The full payload shape is in
[`references/workflow.md`](references/workflow.md).

**Top-up preconditions.** Read `edcfc.py content` first; every existing
block's tag must have an effective target at least its existing line count,
and tags with target 0 must have no existing block. If existing content
exceeds a target or a target became 0 (or a tag was removed from the rules),
do not delete lines: stop and ask the human to choose either a full rewrite
or adjusted rules targets, then continue. Never trim. Preserve that block's
`provenance` from `edcfc.py content` when a block is carried over unchanged;
a modified block takes the current payload's provenance, and a top-level
payload `provenance` never stamps blocks it did not author. A missing or
unparseable attribution pair is a parser finding: `content` refuses (stderr
findings, exit 1, no JSON) — repair the pair or resolve with a full rewrite.

**Push.** `edcfc.py push --co-author "<value>"` re-validates the family file
(any error finding or invalid/missing rules refuses before any write, backup
or commit), then **surgically** reconciles only this skill's owned tag blocks
into the shared live `EDCoPilot.SpeechExtensions.Custom.txt`: append a missing
owned-tag block at EOF, replace this skill's attributed live block in place,
remove an owned target-0 block, and preserve every other line — edcsc station
events, edcg's `System-Colonization` blocks, edcph's `NPC-Phrases` blocks,
user header comments, user-defined tokens and blank lines outside the owned
region — verbatim. An owned-tag live block **without** this skill's
attribution refuses (`tag_conflict`, naming the tag and line) and leaves the
live file untouched; the human resolves the conflict by manual edit. A
duplicate attributed live block for the same owned tag also refuses. When the
reconciled bytes already equal live, push is a no-op (no write, no backup, no
commit) and exits 0.

How push deploys depends on the live file's folder (`<EDCoPilot root>/User
custom files`):

- **Unchanged live file:** a no-op — no write, no backup, no commit, exit 0.
- **Git-backed runtime repository** (a `.git` entry directly in the folder,
  no parent search): no timestamped backup. Push refuses a dirty runtime tree
  (`git status --porcelain --untracked-files=all` non-empty); with auto-commit
  on it also refuses a missing, blank or multiline `--co-author`. It writes
  the live file atomically, stages only the live file (never `backups/`), and
  commits it with subject `feat: deploy fleet carrier events custom file`, a
  blank line, and `Co-authored-by: <value>`; a failed stage or commit restores
  the previous live bytes, unstages best-effort and refuses. With
  `EDCFC_AUTO_COMMIT` set to `false`/`0`/`no`/`off`, push writes without
  committing, leaving the runtime repository dirty for the agent to commit.
- **Non-git folder:** a non-empty existing live file is backed up byte-exact
  to `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`
  (UTC; same-second collisions take `-1`, `-2`, ...); a missing or 0-byte
  live file is not backed up. Push then writes the reconciled bytes.

Output is UTF-8 without BOM; push preserves the live file's dominant newline
(a new file uses `os.linesep`); content lines are printable ASCII; attribution
comment lines may carry the 🤖 emoji. EDCoPilot must be closed before a push
writes the live file; ask the user to close it and to restart it afterwards,
then ask them to test fleet carrier events in game. The `edcfc` scripts are
stdlib-only and never commit the content repository; push calls `git` via
stdlib `subprocess` only for the runtime repository. The agent commits the
content-repository artifacts and pushes both repositories' commits to their
remotes (see Commit conventions).

## Commit conventions

There are two repositories: the **content repository** (the skill's state and
generated artifacts) and the **runtime deployed-output repository**
(`<EDCoPilot root>/User custom files`, when git-backed).

**Content repository.** The `edcfc` scripts are stdlib-only and never commit
the content repository. Commit the artifacts yourself after a write or push
that changed them: stage `context/fleet-carrier-events/*` (the rules JSON),
`generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt` and the
refreshed `generated/README.md`, with subject
`feat: fleet carrier chatter — <summary>` for new lines, themes, plots or a
fresh set, or `fix: fleet carrier chatter — <summary>` for a correction. End
the commit message with the single attribution trailer, in the final paragraph
separated by one blank line:

`Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`

Then push the content repository's commits to its remote. Never commit the
live custom file or `<state_dir>/backups/` to the content repository.

**Runtime deployed-output repository.** When the live folder is git-backed,
`edcfc.py push --co-author "<value>"` commits the changed live file there with
subject `feat: deploy fleet carrier events custom file` and the
`Co-authored-by: <value>` trailer; no timestamped backup is made there — git
history is the rollback. After the push, push the runtime repository's commit
to its remote. The runtime tree must be clean before push, backups are never
staged or committed, and with `EDCFC_AUTO_COMMIT=false` commit and push the
live file yourself. The git flow is in
[`references/workflow.md`](references/workflow.md).

## Human gates

Gates are the agent's discipline; the scripts refuse invalid operations, never
gate the workflow. Ask, and treat the answer as the instruction.

- **Interview:** never skip or merge phases; ask one phase at a time and wait.
- **Preview:** never generate the full set before the human approves the 1–2
  samples per major tag, per major theme and per plot.
- **Top-up conflicts:** if existing content exceeds a target or uses a theme or
  tag removed from the rules, stop and ask the human to choose a full rewrite
  or adjusted rules targets/themes. Never trim or delete blocks without choice.
- **Review gate:** no push until the independent review returns `PASS` or the
  human explicitly accepts the remaining findings (at most 3 review rounds;
  unresolved findings go to the human).
- **EDCoPilot closed for push:** closing EDCoPilot before the push and
  restarting it afterwards are the user's actions; ask, don't assume. The
  in-game test is the user's confirmation.
- **Facts and rules:** never invent lore facts; ask the human or check the lore
  sources. Never weaken a rule or trim content just to make validation pass —
  change the rule deliberately, with its reason, or change the content.
- **Push:** never run `edcfc.py push` before the review gate. After it,
  deploy, commit the content repository, push both repositories' commits to
  their remotes, and never bypass a refusal (`error:`/`fix:`). Relay every
  finding.
- **Owned-tag conflicts:** an owned-tag live block without this skill's
  attribution is a `tag_conflict` refusal; never overwrite it — present the
  conflict to the human to resolve by manual edit.
- **Other families:** station events and station chatter, system content and
  canned phrases belong to other skills; never hand-edit their blocks. Push
  preserves them verbatim.

## References

Load a reference for the job in front of you; each is the single home for its
subject.

| Read this | When |
|---|---|
| [`references/format.md`](references/format.md) | Fleet-carrier-events format before composing or reviewing a block: the 43 tags grouped owner/visitor/own-FC, the owner-side and visitor lanes, relationship tiers and precedence, the 13 officer tokens and owner-side scope, the 14 service role/token pairs and `installed_services` restriction, allowed tokens and voices, plot scope and exclusive/additional pools, attribution comments, the global `REPLACE` option, filters and `(forcetannoy)`, the `{N}` ban, ASCII/UTF-8, canon meta-terms, master read-only quirks and validation codes |
| [`references/workflow.md`](references/workflow.md) | Setup and operations: environment variables (including the read-only journal directory), paths, the fifteen-key rules model with themes, plots, own-FC modes, visitor plots, visitor tone and `installed_services`, `carrier-services` journal scanning and output, migration of older rules files, command and exit-code reference, payload shape, write, surgical push, top-up preconditions and provenance ruling, runtime-repo commit and backup semantics, status and doctor, restart and test gate |
| [`references/interview.md`](references/interview.md) | The four-phase interview: mode and update, content plan (Phase 2 first: carrier services check and confirmation, targets, visitor recommendation, own-FC modes, visitor plots, themes, plots), voice/tone/lore/visitor-tone rules, preview gate, pre-fill and persistence |
| [`references/writing-brief.md`](references/writing-brief.md) | Writing fleet-carrier events: the owner-side and visitor lanes, the "make sense" checklist, relationship-tier register, officer characterisation, installed carrier services, token fitness, plot weaving, theme/plot pacing, visitor tone, canon as reality, good and bad examples |
| [`references/review.md`](references/review.md) | The independent review loop: dispatch, inputs, checklist (including confirmed installed-service checks), severities, verdict, fix loop, fallback |
| [`references/lore-sources.md`](references/lore-sources.md) | Lore sources before writing lore-grounded lines: this skill's rules, the context repository, play history, stable canon, journals as a service inventory (not a lore source) and what must never be invented |
| [`assets/generated-readme.md`](assets/generated-readme.md) | The shared `generated/README.md` template that write refreshes |
| [`assets/rules-example.json`](assets/rules-example.json) | The neutral fleet-carrier rules schema example (fifteen keys in schema order, empty themes/plots/visitor_tone/installed_services/banned words/lore sources, `own_fc_ads`/`own_fc_chatter` `exclusive`, `visitor_plots: false`, the default sci-fi inspiration tone rule, `canon_as_reality: true`, `language: "English"`) |
| [`assets/reviewer-prompt.md`](assets/reviewer-prompt.md) | The fill-in reviewer prompt dispatched in the Independent review step |
