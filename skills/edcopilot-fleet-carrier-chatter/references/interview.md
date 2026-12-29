# The fleet-carrier-events interview

The fleet-carrier interview is four phases, run **one phase at a time**: ask
the questions of one phase, wait for the human's answers, persist them, and
only then move to the next phase. Never merge phases or ask ahead. Pre-fill
from the persisted rules (`edcfc.py rules show` — this skill's own rules file,
or the defaults when it does not exist yet) and, for the update mode, from
`edcfc.py content`; the preview phase has no persisted answer. Show the
pre-fill and confirm it with the human — a pre-fill is never an assumption.

All answers live in this skill's own rules file
(`context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`);
they are not shared with Space Chatter or any other skill.

Persist as you go:

- scalar keys (`replace_shipped`, `target_total`, `own_fc_ads`,
  `own_fc_chatter`, `visitor_plots`, `canon_as_reality`, `language`) with
  `edcfc.py rules set <key> <value>`;
- list keys (`tone`, `visitor_tone`, `installed_services`, `banned_words`,
  `lore_sources`) with `edcfc.py rules list-set <key> [<item> ...]` (no items
  clears the list);
- per-tag target overrides with `edcfc.py rules target-add <pattern> <count>`
  and `edcfc.py rules target-remove <pattern>`;
- themes with `edcfc.py rules theme-add`, `edcfc.py rules theme-edit` and
  `edcfc.py rules theme-remove`;
- plots with `edcfc.py rules plot-add`, `edcfc.py rules plot-edit` and
  `edcfc.py rules plot-remove`;
- check the plan, the theme balance and the plot balance with
  `edcfc.py rules targets`.

Never invent lore facts; ask the human or check
[`lore-sources.md`](lore-sources.md). Format rules are in
[`format.md`](format.md), writing guidance in
[`writing-brief.md`](writing-brief.md), the review loop in
[`review.md`](review.md) and the commands in [`workflow.md`](workflow.md).

## PHASE 1: MODE & UPDATE

1. **Top-up or full rewrite.** Read `edcfc.py content` first to see the
   existing generated tag blocks. If there is existing content, the default
   update mode is top-up: keep every existing block and add lines until each
   tag target is met; never trim, never delete an existing line. Offer the
   alternative: a full rewrite, which replaces the set from scratch.

   Top-up is only possible when the existing content already fits the rules:
   every existing block's tag still has an effective target at least its
   existing line count, and tags with target 0 have no existing block. If
   existing content exceeds a target or a target became 0 (or a tag was
   removed from the rules), do not delete anything: report the exact
   conflicts, stop and ask the human to choose either a full rewrite or
   adjusted rules targets, then continue. A fresh content root starts from
   scratch without this choice. The update mode is not persisted in the
   rules: a fresh content root starts empty, and each run asks the mode again.

2. **Supplement or `REPLACE`.** Ask whether generated content should
   supplement EDCoPilot's shipped lines (`replace_shipped` false, the default)
   or replace them by writing `REPLACE` as the first content line of every
   block (`replace_shipped` true). This is a global option for the whole
   family. Persist it with `edcfc.py rules set replace_shipped true` or
   `edcfc.py rules set replace_shipped false`.

## PHASE 2: CONTENT PLAN

Ask for the plan and persist every answer:

1. **Carrier services check.** Run `edcfc.py carrier-services` and show the
   human the detected carrier (name and callsign) with its installed and
   not installed services (with crew names and tokens, when present). Ask
   explicitly whether these are the correct services for this carrier; never
   silently trust the journal scan. If no journal result is found (the
   command reports no fleet carrier services found) or the journals are
   missing, ask the human which services are installed, telling them to
   include `fcCaptain`/`fccaptain` if the carrier has its captain and/or
   showing the role→token mapping from [`format.md`](format.md) so the
   confirmed tokens include `fccaptain` when appropriate (otherwise
   `fcCaptain` is disabled on all owner-side content). If the human corrects
   the detected list, use the human's corrected list. Persist the confirmed
   service tokens with `edcfc.py rules list-set installed_services <tokens...>`
   (an empty list, `edcfc.py rules list-set installed_services` with no
   items, clears the restriction and leaves services unrestricted), then show
   the persisted list with `edcfc.py rules show` and confirm it with the
   human. Never write content for uninstalled services (services not in the
   confirmed list); an empty `installed_services` list means unrestricted (no
   service restriction, all owner-side officer roles allowed).

2. **Default phrase target per tag.** `target_total`: an integer >= 0, the
   default number of phrase lines each owned tag should have unless
   overridden. The rules file's default before configuration is `null` (no
   target configured), but `edcfc.py rules set target_total <n>` accepts
   integers >= 0 only — set the default with a number, and use `0` to exclude
   tags by default (with overrides for tags that should have lines).

3. **Per-tag overrides.** `target_overrides`: an ordered list of `pattern`
   (glob) and `count` pairs. The first matching override wins (case-insensitive
   `fnmatchcase`); otherwise `target_total` applies. A count of `0` excludes
   the tag (no block is generated for it). Add an override with
   `edcfc.py rules target-add <pattern> <count>` and remove one with
   `edcfc.py rules target-remove <pattern>`.

4. **Own-FC ads and chatter modes.** The own-carrier social tags are two
   controlled pairs: ads (`own_fc_ads`) and chatter (`own_fc_chatter`). Each
   pair is one per set: only the selected mode's tag is generated and the
   unselected tag has effective target 0. Ask the human to confirm the mode
   for each pair; the default and recommended choice is **Exclusive** (the
   exclusive tags replace the general station social pool), with Additional
   (merged into the general pool) as the alternative. Persist with
   `edcfc.py rules set own_fc_ads exclusive` (or `additional`) and
   `edcfc.py rules set own_fc_chatter exclusive` (or `additional`).

5. **Visitor target recommendation.** The 30 visitor tags
   (`*VIP`/`*Wingman`/`*Squadron`/`*Faction`/`*Standard`) are more generic
   than the owner-side events; we recommend 5 phrase lines for the 30 visitor
   tags, as interview guidance rather than a hard-coded target. Show the human
   how to persist it: set the default with
   `edcfc.py rules set target_total 5`, then give the owner-side events their
   own counts with `edcfc.py rules target-add "FleetCarrierOwner*" <n>` and
   `edcfc.py rules target-add "SocialSpaceChatter*OwnFC*" <n>` (or explicit
   visitor overrides), and confirm with `edcfc.py rules targets`.

6. **Visitor plots.** Ask whether the human wants plots specific to other
   commanders' carriers. Use the recommendation no: plots belong to the
   owner-side events by default, and an empty plot `tags` scope covers only
   owner-side tags (the 9 owner events and 4 own-FC social events). Persist
   with `edcfc.py rules set visitor_plots true` or
   `edcfc.py rules set visitor_plots false` (default false); visitor tags may
   be plot-scoped only when `visitor_plots` is true.

7. **Themes (this skill's own rules file).** Every line belongs to one theme.
   Show the current themes and their `count`/`percent` balance (pre-filled
   from `edcfc.py rules show`) and confirm them with the human. For each theme
   ask for a unique non-empty `name`, a non-empty `description` of the
   situations or tone it covers, `lore` (local lore notes, may be empty; see
   [`lore-sources.md`](lore-sources.md)) and exactly one of `count` or
   `percent`. Add each with `edcfc.py rules theme-add <name> --description
   <text> (--count <n> | --percent <p>) [--lore <text>]` (count or percent is
   required), change one with `edcfc.py rules theme-edit <name> [--description
   <text>] [--lore <text>] [--count <n> | --percent <p>]` (`--count` clears
   percent, `--percent` clears count), and remove one with
   `edcfc.py rules theme-remove <name>`. All themes must use one kind (all
   counts or all percents); the theme balance allocates the plan's total
   phrase lines across the themes.

8. **Plots (running storylines and gags).** Plots are the carrier's running
   storylines or running gags supplied by the human, and they surface in a
   share of the lines. Plots belong to the owner-side events by default;
   visitor lines carry no plots unless `visitor_plots` is true. Never invent
   or suggest plots: ask the human whether they have any plots, and if they
   have none leave `plots` empty. For each plot ask for a unique non-empty
   `name`, a required non-empty `description` (elicit it from the human),
   optional `lore` (may be empty), exactly one of `count` (integer >= 0) or
   `percent` (share of total phrase lines), and an optional tag scope
   (`--tag <pattern>`, repeatable; omitted means all tags when `visitor_plots`
   is true, and all owner-side tags by default). Add each with `edcfc.py rules
   plot-add <name> --description <text> (--count <n> | --percent <p>)
   [--lore <text>] [--tag <pattern>]...`, change one with `edcfc.py rules
   plot-edit <name> [--description <text>] [--lore <text>] [--count <n> |
   --percent <p>] [--tag <pattern>]... [--all-tags]` (`--tag` replaces the
   scope, `--all-tags` clears it), and remove one with `edcfc.py rules
   plot-remove <name>`. A line carries at most one plot and every line still
   belongs to a theme; plan quotas may cover only part of the set (the rest
   are unplotted); a tag-scoped plot's quota must fit within the phrases of
   its matching tags.

9. **Check the targets, theme balance and plot balance.** Run `edcfc.py rules
   targets`. It prints the resolved per-tag target table (default or override
   pattern per tag) and summary, the theme balance (the per-theme phrase
   quotas, then the themed total) and the plot balance (each plot's quota and
   tag scope, then the plotted total), or exits 1 with `error:`/`fix:`
   findings when an owned tag lacks an effective target, the theme balance
   cannot be produced (no themes, mixed count and percent kinds, weights
   summing to zero), or a plot check fails (the plot quotas sum to more than
   the total phrase lines, a tag scope matches no owned tag, a plot tag scope
   matches visitor tags while `visitor_plots` is false (`plot ... tag scope
   matches visitor tag(s) but visitor_plots is false`), or a tag-scoped plot's
   quota exceeds its scope budget). Adjust targets, themes and plots
   with the rules commands until it prints a clean table and balances, show
   all three to the human for confirmation, and use the per-tag targets, theme
   quotas and plot quotas as the writing plan.

## PHASE 3: VOICE, TONE & LORE RULES

These voice, tone and lore rules live in this skill's own rules file (not
shared with Space Chatter), are pre-filled from `edcfc.py rules show`, and do
not touch another skill's rules. Ask for the voice and limits, then persist
with `edcfc.py rules list-set` and `edcfc.py rules set`:

- **Tone.** A default tone rule is pre-filled: use science-fiction shows and
  books (for example The Expanse, Firefly, Star Trek and Battlestar Galactica)
  as inspiration for tone and ideas, but never make direct references,
  quotations, character or ship name-drops, or crossovers with them. Show it
  and confirm with the human; the human may keep, edit or replace it. Persist
  with `edcfc.py rules list-set tone <item> ...`.
- **Other commanders' carriers' style.** Ask whether visitor lines at other
  commanders' carriers should be all business, include humour, or other
  elements; persist the answer with
  `edcfc.py rules list-set visitor_tone <item> ...`. When `visitor_tone` is
  empty, visitor lines follow the general `tone`.
- **Banned words.** Words or phrases that must never appear in a phrase line.
  Persist with `edcfc.py rules list-set banned_words <item> ...`.
- **Lore sources.** Where the lines may draw facts from (for example the
  local context files, the player's play history and stable canon; see
  [`lore-sources.md`](lore-sources.md)). Persist with
  `edcfc.py rules list-set lore_sources <item> ...`.
- **Canon as reality.** Default **yes**: ask, and keep the default unless the
  human explicitly declines. With it yes, treat Elite Dangerous canon as
  literal reality — never a game or a simulation, no fourth wall, and none of
  the canon meta-terms listed in [`format.md`](format.md). Persist with
  `edcfc.py rules set canon_as_reality true|false`.
- **Language.** The language the lines are written in (default `English`).
  Persist with `edcfc.py rules set language <name>`.

Never invent lore facts; ask the human or check the sources in
[`lore-sources.md`](lore-sources.md). Clear a list by running
`edcfc.py rules list-set <key>` with no items.

## PHASE 4: PREVIEW

Show **1–2 sample lines/dialogues per major tag** for approval before full
generation. Major tags are the tags with the largest targets (show 1–2
samples for the top target tags); include at least one sample per tag family
that has targets (owner, visitor tiers, own-FC social), and cover each
targeted tag individually when 12 or fewer tags have targets. Also cover the
themes
and plots in line with the quotas from `edcfc.py rules targets`: show samples
per major theme (a zero-quota theme gets none) and samples per plot in line
with the plot quotas and tag scopes (a plotted sample belongs to its plot and
respects its tag scope; a zero-quota plot gets none). One sample line may
serve as the preview sample for its tag, theme and plot at once. Each sample
follows
[`writing-brief.md`](writing-brief.md) and [`format.md`](format.md) exactly —
the voice-led shape, allowed voices and tokens, filters (`(forcetannoy)` on
the own-FC ads tags), no probability prefix, ASCII text, the relationship-tier
register, the agreed tone and canon as reality. Accepted samples may be kept
as part of the final set; they count toward the tag targets, and a kept
preview sample takes the final payload's provenance.

Take feedback, revise the samples and show them again. **Do not proceed** to
full generation until the human explicitly approves the preview samples.
