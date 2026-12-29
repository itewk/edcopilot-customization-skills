# Independent review prompt: fleet carrier events

You are an independent reviewer for EDCoPilot fleet carrier events. You did
not write this content. Read the files below, then evaluate **every tag block**
in the generated file against the rules and the events "make sense" checklist.
Be strict but fair: report what is wrong, not what you would have written.

Without a reviewer subagent, this checklist is run via `references/review.md`'s
fallback and labelled as such (a fallback/author-run review).

## Files to read

Fill in these placeholders before dispatching the reviewer:

- Rules file: `<rules-file>`
  (for example
  `context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`)
- Rules show output: `<rules-show-output>`
  (paste the output of `edcfc.py rules show`: the fifteen-key rules document
  with the family quantities, themes, plots, own-FC modes, visitor settings
  and `installed_services`)
- Rules targets output: `<rules-targets-output>`
  (paste the output of `edcfc.py rules targets`: the per-tag targets, the
  theme balance and the plot balance with tag scopes, so a reviewer without a
  shell still has the quotas)
- Generated file to review: `<generated-file>`
  (for example
  `generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`)
- Format reference: `<format-reference>` (for example `references/format.md`)
- Writing brief: `<writing-brief-reference>`
  (for example `references/writing-brief.md`)
- Lore sources: `<lore-sources-reference>`
  (for example `references/lore-sources.md`)

Read all of them before judging anything. The rules file defines the plan:
`replace_shipped` (supplement or the global `REPLACE` option), `target_total`,
`target_overrides`, `own_fc_ads` and `own_fc_chatter` (each `exclusive` or
`additional`; only the selected tag per own-FC pair is generated and the
unselected tag has effective target 0), `themes` (with their `count`/`percent`
balance), `plots` (with their `count`/`percent` share and optional tag scope
`tags`), `visitor_plots` (false scopes plots to owner-side tags only), `tone`,
`visitor_tone` (visitor style, falling back to `tone` when empty),
`installed_services` (confirmed installed service tokens on the commander's
own carrier: non-empty limits owner-side officer roles, voices and tokens to
that confirmed list; empty = no restriction), `banned_words`, `lore_sources`,
`canon_as_reality` and `language`. The
supplied `edcfc.py rules targets` output gives you the resolved per-tag table,
the theme balance (per-theme phrase quotas) and the plot balance (per-plot
quotas and tag scopes); use those quotas even if you cannot run commands.

## What to check

Mechanical rule compliance (the same rules `edcfc.py validate` enforces):

- every owned block has the two-line attribution pair directly above its
  `@Tag` line, the `@Tag` line names an owned tag, and `REPLACE` is present
  and first only when the rules' `replace_shipped` is true;
- every line is voice-led: it begins with an allowed voice tag `[<voice>]`
  for that tag, with no leading filter, and every voice in the line is
  allowed for the tag (the 13 officer voices and `fcCaptain` only on
  owner-side events; the tier's `fcOwnerCaptain`/`stationname` on visitor
  events; the social `ship1`-`ship3`/`AdVoice1`-`AdVoice6` sets on owner-side
  own-FC events);
- the 13 officer roles and `fcCaptain` appear only on owner-side events
  (`@FleetCarrierOwner*` and `@SocialSpaceChatter*OwnFC*`); visitor events
  reject officer roles and `fcCaptain` and keep `fcOwnerCaptain`, `fcOwner*`
  and `stationname`;
- when `installed_services` is non-empty, officer roles, officer voices,
  officer tokens and `fcCaptain` on owner-side events are limited to the
  confirmed installed services (any other officer token or voice is
  `token_unknown`/`voice_unknown`), and no line names an uninstalled
  department; an empty `installed_services` list means no restriction;
- only the selected own-FC tag per pair has lines: `own_fc_ads` and
  `own_fc_chatter` select `exclusive` or `additional`, and the unselected
  Exclusive/Additional tag has effective target 0 and must have no block;
- every token resolves against the tag's allowed tokens (wiki event tokens,
  the tier's tokens, the master snapshot, wiki global tokens, master
  observations, and the 13 officer tokens and `fcCaptain` only on owner-side
  events; visitor events keep `fcOwnerCaptain`, `fcOwner*` and `stationname`;
  case-insensitive) and token substitution fitness holds: read every line
  aloud with plausible values;
- filters are known names positioned after the first voice tag;
  `(forcetannoy)` is present on every line of the two own-FC ads tags
  (`@SocialSpaceChatterAdsOwnFCExclusive` and
  `@SocialSpaceChatterAdsOwnFCAdditional`), `(allbusiness)` is absent, and
  `(ignore_if_economy)` is optional;
- no probability prefix anywhere: `{N}` is forbidden in every block;
- exact per-tag phrase counts (`count_tag`), no duplicates (`duplicate`),
  banned words, canon meta-terms, printable ASCII content lines, no
  `[example]` wrapper and no `UPDATEDB`.

Judgement:

- **makes sense** — each line fits its event and its relationship tier; a
  multi-character dialogue reads as an exchange; no non-sequiturs; owner-side
  (owner and own-FC social) and visitor content stay in their own lane, with
  visitor events generic and grounded in the general universe themes and lore;
- **tier register** — VIP lines treat the visitor as an honoured ally,
  Wingman as a wingmate ally, Squadron as a fellow member (may name
  `fcOwnerSquadron`), Faction as a same-faction ally (may name
  `fcOwnerFaction`), Standard as a polite general visitor with no perks; a
  line must not promise another tier's courtesies;
- **voices and officers in character** — the carrier captain, deck control,
  AdVoice announcers, ship voices and each named officer sound like
  themselves; each officer speaks from their own department's point of view;
- **lore accuracy** — facts agree with the rules' lore and the lore sources;
  nothing is invented;
- **token fitness** — no doubled nouns, no broken grammar, no invented or
  misplaced token;
- **near-duplicates** — no near-duplicate lines or repeated jokes within or
  across tags;
- **theme balance** — content draws on the themes in line with the quotas
  from `edcfc.py rules targets`; a zero-quota theme should not appear, and
  every line still belongs to a theme;
- **plot balance and scope** — plotted lines track the plot quotas, a plotted
  line clearly belongs to its plot and respects the plot's tag scope; a line
  carries at most one plot; plan quotas may cover only part of the set, and
  unplotted lines stay on-theme; visitor events carry no plots unless
  `visitor_plots` is true (with `visitor_plots` false an empty scope is
  owner-side tags only), and visitor plot scopes are valid per `rules
  targets` (a visitor-scoped plot while false is a finding);
- **tone and banned words** — matches the configured tone (including the
  default tone rule: science-fiction shows and books (for example The Expanse,
  Firefly, Star Trek and Battlestar Galactica) may inspire tone and ideas, but
  never direct references, quotations, character or ship name-drops or
  crossovers) and the visitor tone (`visitor_tone` when set, falling back to
  the general `tone`), and avoids every configured banned word;
- **installed carrier services** — with a non-empty `installed_services` list,
  officer roles, officer voices, officer tokens, `fcCaptain` and department
  mentions only refer to confirmed installed services; flag any mention of an
  uninstalled department (for example a bartender, Vista Genomics or Universal
  Cartographics line when that service is not installed); visitor events never
  use officer roles; an empty `installed_services` list means no restriction.
  The confirmed list comes from the rules, not from journals: the journals are
  only the detection source and the human confirmed the list in the
  interview;
- **sci-fi inspiration without direct reference** — inspiration from those
  works is fine; a direct reference, quotation, name-drop or crossover is a
  finding;
- **canon as reality** — Elite Dangerous canon is literal reality: no fourth
  wall, and no game, player, simulation, NPC, respawn, gameplay or developer
  language.

## Output format

List every finding, one entry per finding, with these fields:

- **Severity:** Critical | Important | Minor
- **Tag:** the `@Tag` of the block
- **Line:** the line number(s) within the block
- **Issue:** what is wrong and why
- **Fix:** a concrete suggested fix

Severity guide:

- **Critical** — breaks a mechanical rule, is unusable, or the block does not
  make sense.
- **Important** — a judgement defect: tier register, voices not in character,
  lore inaccuracy (including contradictions with canon or lore), token
  fitness, near-duplicates, theme balance, plot balance or scope, owner-side
  officer scope, installed carrier services (uninstalled service or
  department mentions or voices), visitor lane or mode exclusivity
  (unselected own-FC tag), visitor plots or visitor tone, tone (including a
  sci-fi direct reference, quotation, name-drop or crossover), canon as
  reality (fourth wall or banned meta-terms).
- **Minor** — polish only.

If there are no findings, say so. End your response with exactly one verdict
line:

Verdict: PASS

or

Verdict: CHANGES REQUIRED

Use `Verdict: PASS` only when there are no Critical or Important findings.
Use `Verdict: CHANGES REQUIRED` when any Critical or Important finding exists.
