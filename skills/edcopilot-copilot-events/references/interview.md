# The copilot-events interview

The copilot-events interview is four phases, run **one phase at a time**: ask
the questions of one phase, wait for the human's answers, persist them, and
only then move to the next phase. Never merge phases or ask ahead. Pre-fill
from the selected profile's persisted rules (`edcpe.py rules show` — or the
defaults when the profile has not been configured yet), from
`edcpe.py profile list` (which profiles exist and which is active) and, for
the update mode, from `edcpe.py content`; the preview phase has no persisted
answer. Show the pre-fill and confirm it with the human — a pre-fill is never
an assumption.

All answers live in the selected profile's own rules file
(`context/copilot-events/profiles/<slug>.json`); they are not shared with any
other skill.

**Persistence commands packet** (run as you go, one key/answer at a time):

- scalar keys (`label`, `target_total`, `replace_shipped`, `canon_as_reality`,
  `language`) with `edcpe.py rules set <key> <value>`;
- list keys (`personality`, `tone`, `banned_words`, `lore_sources`) with
  `edcpe.py rules list-set <key> [<item> ...]` (no items clears the list);
- per-tag target overrides with `edcpe.py rules target-add <pattern> <count>`
  and `edcpe.py rules target-remove <pattern>`;
- themes with `edcpe.py rules theme-add`, `edcpe.py rules theme-edit` and
  `edcpe.py rules theme-remove`;
- filters with `edcpe.py rules filter-add`, `edcpe.py rules filter-edit` and
  `edcpe.py rules filter-remove`;
- profiles with `edcpe.py profile list`, `edcpe.py profile new <slug>
  [--label <text>]` and `edcpe.py profile use <slug>`;
- check the plan, the theme balance and the filter balance with
  `edcpe.py rules targets`.

Never invent lore facts; ask the human or check
[`lore-sources.md`](lore-sources.md). Format rules are in
[`format.md`](format.md), writing guidance in
[`writing-brief.md`](writing-brief.md), the review loop in
[`review.md`](review.md) and the commands in [`workflow.md`](workflow.md).

## PHASE 1: PROFILE & UPDATE MODE

1. **Personality profile.** Run `edcpe.py profile list` and show the existing
   profiles with their labels and the active marker. Ask the human which
   personality profile this run is for. Select an existing one with
   `edcpe.py profile use <slug>`, or create a new one with
   `edcpe.py profile new <slug> --label <text>` (slugs are 1-48 lowercase
   letters, digits and hyphens with no leading or trailing hyphen). The
   selected profile's rules file is
   `context/copilot-events/profiles/<slug>.json`.

2. **Top-up or full rewrite.** Read `edcpe.py content` first to see the
   existing generated tag blocks for the selected profile. If there is
   existing content, the default update mode is top-up: keep every existing
   block and add lines until each tag target is met; never trim (except the
   human-approved sameness-gate trimming exception (`workflow.md`)), never
   delete an existing line. Offer the alternative: a full rewrite, which
   replaces the set from scratch.

   Top-up is only possible when the existing content already fits the rules:
   every existing block's tag still has an effective target at least its
   existing line count, and tags with target 0 have no existing block. If
   existing content exceeds a target or a target became 0 (or a tag was
   removed from the rules), do not delete anything: report the exact
   conflicts, stop and ask the human to choose either a full rewrite or
   adjusted rules targets, then continue. A fresh content root starts from
   scratch without this choice. The update mode is not persisted in the rules:
   a fresh content root starts empty, and each run asks the mode again.

3. **Supplement or `REPLACE`.** Ask whether generated content should
   supplement EDCoPilot's shipped lines (`replace_shipped` false, the default)
   or replace them by writing `REPLACE` as the first content line of every
   block (`replace_shipped` true). This is a global option for the whole
   profile. Persist it with `edcpe.py rules set replace_shipped true` or
   `edcpe.py rules set replace_shipped false`.

## PHASE 2: PERSONALITY & CONTENT PLAN

Ask for the plan and persist every answer:

1. **Personality.** Describe who Edie is for this profile: character,
   attitude to the commander, humour, verbal tics and what Edie never does.
   Recommend 3-7 concrete statements (not vague adjectives) and confirm each
   with the human. Persist with `edcpe.py rules list-set personality
   <statement> ...` (one argument per statement). Also ask for the display
   `label` and persist it with `edcpe.py rules set label "<text>"` (an empty
   label falls back to the slug in prose). Edie's spoken name comes from
   EDCoPilot Settings - Ship AI Personality via the `<shipAIName>` token; do
   not hardcode the name in the personality or in any line.

2. **Themes (this profile's own rules file).** Every line belongs to one
   theme. Show the current themes and their `count`/`percent` balance
   (pre-filled from `edcpe.py rules show`) and confirm them with the human.
   For each theme ask for a unique non-empty `name`, a non-empty
   `description` of the situations or tone it covers, `lore` (local lore
   notes, may be empty; see [`lore-sources.md`](lore-sources.md)) and exactly
   one of `count` or `percent`. Add each with `edcpe.py rules theme-add <name>
   --description <text> (--count <n> | --percent <p>) [--lore <text>]` (count
   or percent is required), change one with `edcpe.py rules theme-edit <name>
   [--description <text>] [--lore <text>] [--count <n> | --percent <p>]`
   (`--count` clears percent, `--percent` clears count), and remove one with
   `edcpe.py rules theme-remove <name>`. All themes must use one kind (all
   counts or all percents); the theme balance allocates the plan's total
   phrase lines across the themes.

3. **Filter mix (the speaker filters and their quotas).** Ask how often each
   speaker filter should colour the lines, using the human's own scale
   ("always", "often", "sometimes", "rarely", "never"), and map those
   qualitative answers to per-filter share quotas (`count` or `percent`). The
   filter plan is global to the profile and covers only the **21 wiki
   filters** (see [`format.md`](format.md)); a line may carry several
   filters, so quotas may overlap. Guidance for mapping the answers:

   - "always" -> 80-100% quota; "often" -> 50-70%; "sometimes" -> 20-40%;
     "rarely" -> 5-15%; "never" -> leave the filter out of the plan (quota 0,
     so it must not appear in any line).
   - Example: "mostly all business but sometimes toughlove and profanity" ->
     `allbusiness` 60-80%, `toughlove` 10-20%, `profanity` 5-15%.
   - Example: "almost always profanity and innuendo" -> `profanity` 80-100%,
     `innuendo` 60-90% (the overlap is expected: most lines carry both).
   - Percent quotas are shares of the plan's total phrase lines
     (`floor(total * percent / 100)`); count quotas are exact line counts.
     Count and percent entries may mix across filters.

   Persist each filter with `edcpe.py rules filter-add <name> (--count <n> |
   --percent <p>)` (names are matched case-insensitively to the 21 and
   stored canonical), change one with `edcpe.py rules filter-edit <name>
   (--count <n> | --percent <p>)`, and remove one with
   `edcpe.py rules filter-remove <name>`. Confirm the persisted quotas with
   `edcpe.py rules targets` (each planned filter, its quota and planned
   lines). Show the human the planned filter mix before moving on; the
   preview in Phase 4 must include a sample for every planned filter.

4. **Default phrase target per tag.** `target_total`: an integer >= 0, the
   default number of phrase lines each owned tag should have unless
   overridden. Recommend `target_total` 5 (persist with `edcpe.py rules set
   target_total 5`) and adjust per tag or per group with overrides. Use 0 to
   exclude tags by default (with overrides for tags that should have lines).
   A built-in default cap of 2 lines applies to the five short
   name/address/acknowledgement tags `DefaultCommanderAddress`,
   `AdditionalCommanderAddressMale`, `AdditionalCommanderAddressFemale`,
   `AdditionalCommanderAddressNonGender` and `ConfirmedCommander`: they hold
   short names, addresses and acknowledgements, so there is only so much to
   write for them. The cap is built in and applies to existing profiles too,
   not only new ones: an existing profile whose generated blocks already hold
   5 lines for one of these tags needs an explicit override at 5 (e.g.
   `edcpe.py rules target-add ConfirmedCommander 5`) to keep them, because
   top-up never trims. The cap lowers `target_total` to 2 only when
   `target_total` is greater than 2; the commander may override a tag to raise
   it (`edcpe.py rules target-add <tag> <count>`), and a user override always
   wins uncapped.

5. **Per-tag overrides.** `target_overrides`: an ordered list of `pattern`
   (glob) and `count` pairs. The first matching override wins
   (case-insensitive `fnmatchcase`) and is not capped; otherwise
   `target_total` applies (capped at 2 for the five short tags above). A count
   of 0 excludes the tag or glob group (no block is generated for it). Add an
   override with `edcpe.py rules target-add <pattern> <count>` and remove one
   with `edcpe.py rules target-remove <pattern>`. For example, `Event*` with
   count 0 (`edcpe.py rules target-add "Event*" 0`) hides the 90 user-sample
   `@Event*` tags, and a group-level count such as `FSS*` 5 covers a rare
   group.

6. **Check the targets, theme balance and filter balance.** Run
   `edcpe.py rules targets`. It prints the resolved per-tag target table
   (default, `default, cap 2` or override pattern per tag) and summary, the
   theme balance (the per-theme phrase quotas, then the themed total) and the
   filter balance (each planned filter, its quota and planned lines, then the
   filtered lines total), or exits 1 with `error:`/`fix:` findings when an
   owned tag lacks an effective target, the theme balance cannot be produced
   (no themes, mixed count and percent kinds, weights summing to zero), or the
   filter plan has a problem. When the table is clean, relay every `warning:`
   line printed on stderr. Any tag target above 8 is a high-repetition risk:
   the warning fires when there are no filter registers carrying lines, or
   when there are fewer than 4 variation sources (filter registers with lines
   + themes + personality statements). Ask the commander whether to lower
   those tags' targets (`edcpe.py rules target-add <pattern> <count>`) or add
   variation levers — more personality statements, themes, tone, or filter
   quotas for filters the commander accepts (for example profanity, flirt,
   innuendo, alcohol or toughlove only if the commander wants them). Never
   force filler: a tag that cannot yield genuinely distinct lines is a
   sameness issue, not a reason to pad. Adjust targets, themes and filters
   with the rules commands until it prints a clean table and balances, show
   all three to the human for confirmation, and use the per-tag targets,
   theme quotas and filter quotas as the writing plan.

## PHASE 3: TONE, LANGUAGE & LORE RULES

These tone, language and lore rules live in this profile's own rules file, are
pre-filled from `edcpe.py rules show`, and do not touch another skill's rules.
Ask for the voice and limits, then persist with `edcpe.py rules list-set` and
`edcpe.py rules set`:

- **Tone.** Style and limits guidance beyond `personality` (how Edie speaks,
  what Edie avoids, the tone of the humour), as a list of non-empty strings.
  Persist with `edcpe.py rules list-set tone <item> ...`.
- **Language.** The language the lines are written in (default `English`).
  Persist with `edcpe.py rules set language <name>`.
- **Banned words.** Words or phrases that must never appear in a phrase line
  (whole-word, case-insensitive). Persist with `edcpe.py rules list-set
  banned_words <item> ...`.
- **Lore sources.** Where the lines may draw facts from (for example the
  local context files, the player's play history and stable canon; see
  [`lore-sources.md`](lore-sources.md)). Persist with `edcpe.py rules
  list-set lore_sources <item> ...`.
- **Canon as reality.** Default **yes**: ask, and keep the default unless the
  human explicitly declines. With it yes, treat Elite Dangerous canon as
  literal reality — never a game or a simulation, no fourth wall, and none of
  the canon meta-terms listed in [`format.md`](format.md). Persist with
  `edcpe.py rules set canon_as_reality true|false`.
- **Address and nicknames.** Mention that the commander's address and
  nicknames are EDCoPilot settings exposed through `<Commander>`,
  `<cmdraddress>` and `<cmdrname>`, and Edie's own name through
  `<shipAIName>`; use the tokens rather than hardcoding names.

Never invent lore facts; ask the human or check the sources in
[`lore-sources.md`](lore-sources.md). Clear a list by running `edcpe.py rules
list-set <key>` with no items.

## PHASE 4: PREVIEW

Show **1-2 sample lines per major tag** for approval before full generation.
Major tags are the tags with the largest targets (show 1-2 samples for the top
target tags); include at least one sample per event group that has targets,
and cover each targeted tag individually when 12 or fewer tags have targets.
Also cover the themes and filters in line with the quotas from
`edcpe.py rules targets`:

- **one sample per major theme** (a zero-quota theme gets none), and
- **at least one sample for each planned filter** with a quota > 0, so the
  commander approves the filter mix (for example the profanity/innuendo
  voice) before the full set is written. A filtered sample line carries the
  filter in its leading filter chain and shows the mix in context.

One sample line may serve as the preview sample for its tag, theme and filter
at once. Each sample follows [`writing-brief.md`](writing-brief.md) and
[`format.md`](format.md) exactly — the plain shape with no voice tags, allowed
tokens, the leading filter chain from the profile's filter plan, no
probability prefix, ASCII text, the agreed personality, tone and canon as
reality. Accepted samples may be kept as part of the final set; they count
toward the tag targets, and a kept preview sample takes the final payload's
provenance.

Take feedback, revise the samples and show them again. **Do not proceed** to
full generation until the human explicitly approves the preview samples.
