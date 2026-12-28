# The station-events interview

The station-events interview is four phases, run **one phase at a time**: ask
the questions of one phase, wait for the human's answers, persist them, and
only then move to the next phase. Never merge phases or ask ahead. Pre-fill
from the persisted events rules (`edcsc.py events rules show` — the rules
file, or the defaults when it does not exist yet) and, for the update mode,
from `edcsc.py events content`; the preview phase has no persisted answer.
Show the pre-fill and confirm it with the human — a pre-fill is never an
assumption.

Persist as you go:

- scalar keys with `edcsc.py events rules set <key> <value>`;
- list keys (`tone`, `banned_words`, `lore_sources`) with
  `edcsc.py events rules list-set <key> [<item> ...]` (no items clears the
  list);
- per-tag target overrides with `edcsc.py events rules target-add <pattern>
  <count>` and `edcsc.py events rules target-remove <pattern>`;
- shared themes with `edcsc.py events rules theme-add`,
  `edcsc.py events rules theme-edit` and `edcsc.py events rules theme-remove`
  (the themes are shared with Space Chatter — edits apply to both families);
- check the plan and the shared theme balance with
  `edcsc.py events rules targets`.

Never invent lore facts; ask the human or check
[`lore-sources.md`](lore-sources.md). Format rules are in
[`events-format.md`](events-format.md), writing guidance in
[`events-writing-brief.md`](events-writing-brief.md), the review loop in
[`review.md`](review.md) and the commands in
[`events-workflow.md`](events-workflow.md).

## PHASE 1: MODE & UPDATE

1. **Top-up or full rewrite.** Read `edcsc.py events content` first to see
   the existing generated tag blocks. If there is existing content, the
   default update mode is top-up: keep every existing block and add lines
   until each tag target is met; never trim, never delete an existing line.
   Offer the alternative: a full rewrite, which replaces the set from
   scratch.

   Top-up is only possible when the existing content already fits the rules:
   every existing block's tag still has an effective target at least its
   existing line count, and tags with target 0 have no existing block. If
   existing content exceeds a target or a tag's target became 0, do not
   delete anything: report the exact conflicts, stop and ask the human to
   choose either a full rewrite or adjusted rules targets, then continue. A
   fresh content root starts from scratch without this choice.

2. **Supplement or `REPLACE`.** Ask whether generated content should
   supplement EDCoPilot's shipped lines (`replace_shipped` false, the
   default) or replace them by writing `REPLACE` as the first content line of
   every block (`replace_shipped` true). This is a global option for the
   whole events family. Persist it with `edcsc.py events rules set
   replace_shipped true` or `false`.

## PHASE 2: CONTENT PLAN

Ask for the plan and persist every answer:

1. **Default phrase target per tag.** `target_total`: an integer >= 0, the
   default number of phrase lines each owned tag should have unless
   overridden. The rules file's default before configuration is `null` (no
   target configured), but `edcsc.py events rules set target_total <n>` accepts
   integers >= 0 only — set the default with a number, and use `0` to exclude
   tags by default (with overrides for tags that should have lines).

2. **Per-tag overrides.** `target_overrides`: an ordered list of `pattern`
   (glob) and `count` pairs. The first matching override wins (case-insensitive
   `fnmatchcase`); otherwise `target_total` applies. A count of `0` excludes
   the tag (no block is generated for it). Add an override with
   `edcsc.py events rules target-add <pattern> <count>` and remove one with
   `edcsc.py events rules target-remove <pattern>`.

3. **Themes (shared with Space Chatter, count/percent balance).** The themes
   live in the Space Chatter rules file and are shared with Space Chatter:
   show the current shared themes and their `count`/`percent` balance
   (pre-filled from `edcsc.py events rules show`) and confirm them with the
   human; edits apply to both families. For each theme ask for a unique
   non-empty `name`, a non-empty `description` of the situations or tone it
   covers, `lore` (local lore notes, may be empty; see
   [`lore-sources.md`](lore-sources.md)) and exactly one of `count` or
   `percent`. Add each with `edcsc.py events rules theme-add <name>
   --description <text> (--count <n> | --percent <p>) [--lore <text>]` (count
   or percent is required), change one with `edcsc.py events rules theme-edit
   <name> [--description <text>] [--lore <text>] [--count <n> | --percent
   <p>]` (`--count` clears percent, `--percent` clears count), and remove one
   with `edcsc.py events rules theme-remove <name>`. The shared theme balance
   allocates the event phrase total across the themes.

4. **Check the targets and theme balance.** Run `edcsc.py events rules
   targets`. It prints the resolved per-tag target table (default or override
   pattern per tag), the summary, and the shared theme balance (the per-theme
   event phrase quotas, then the themed total), or exits 1 with
   `error:`/`fix:` findings when an owned tag lacks an effective target or the
   shared theme balance cannot be produced (no shared themes, a theme with
   neither count nor percent, weights summing to zero, or mixed count/percent
   without `total_conversations`). Adjust targets and shared themes with the
   rules commands until it prints a clean table and balance, show both to the
   human for confirmation, and use the per-theme phrase quotas as the writing
   plan.

## PHASE 3: VOICE, TONE & LORE RULES

These voice, tone and lore rules are shared with Space Chatter: they live in
the Space Chatter rules file, are pre-filled from `edcsc.py events rules
show`, and edits apply to both families. Ask for the voice and limits, then
persist with `edcsc.py events rules list-set` and `edcsc.py events rules
set`:

- **Tone.** For example procedural, dry station traffic control. Persist with
  `edcsc.py events rules list-set tone <item> ...`.
- **Banned words.** Words or phrases that must never appear in a phrase line.
  Persist with `edcsc.py events rules list-set banned_words <item> ...`.
- **Lore sources.** Where the lines may draw facts from (for example the
  local context files, the player's play history and stable canon; see
  [`lore-sources.md`](lore-sources.md)). Persist with
  `edcsc.py events rules list-set lore_sources <item> ...`.
- **Canon as reality.** Default **yes**: ask, and keep the default unless the
  human explicitly declines. With it yes, treat Elite Dangerous canon as
  literal reality — never a game or a simulation, no fourth wall, and none of
  the canon meta-terms listed in [`events-format.md`](events-format.md).
  Persist with `edcsc.py events rules set canon_as_reality true|false`.
- **Language.** The language the lines are written in (default `English`).
  Persist with `edcsc.py events rules set language <name>`.

Never invent lore facts; ask the human or check the sources in
[`lore-sources.md`](lore-sources.md). Clear a list by running
`edcsc.py events rules list-set <key>` with no items.

## PHASE 4: PREVIEW

Show **1–2 sample lines/dialogues per major tag** for approval before full
generation. Use the tags with the largest targets as the major tags; when
there are only a few tags with targets, cover each one. Also cover the shared
themes in line with the theme balance: show samples per major tag and per
theme in line with the quotas from `edcsc.py events rules targets` (a
zero-quota theme gets none). Each sample follows
[`events-writing-brief.md`](events-writing-brief.md) and
[`events-format.md`](events-format.md) exactly — the tag's shape, allowed
voices and tokens, filters (`(forcetannoy)` on ads and topical tags),
`{N}` only in `@StationChatterMisc`, ASCII text, the agreed tone and canon as
reality. Accepted samples may be kept as part of the final set; they count
toward the tag targets.

Take feedback, revise the samples and show them again. **Do not proceed** to
full generation until the human explicitly approves the preview samples.
