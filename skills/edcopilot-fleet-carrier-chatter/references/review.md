# Independent review

The validator proves mechanical rule compliance; it cannot prove that the
fleet-carrier lines make sense, stay in character, fit their relationship
tiers, are lore-accurate, fit their tokens, avoid near-duplicates, respect the
tone (including sci-fi inspiration without direct reference), or honour the
theme and plot quotas and scopes. The independent review
is the judgement gate. It is separate from the session that wrote the content
so the author's blind spots are not the only reader. Related references:
[`format.md`](format.md), [`writing-brief.md`](writing-brief.md),
[`lore-sources.md`](lore-sources.md), [`workflow.md`](workflow.md).

## Dispatch

Dispatch a reviewer with **fresh context** — a fresh reviewer subagent where
the harness has one — using the filled-in
[`assets/reviewer-prompt.md`](../assets/reviewer-prompt.md). The reviewer is
never the authoring session (never the session that wrote the content), and
never let the author approve their own work. Fill in the template's
placeholders with:

- the rules file,
  `context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`;
- the rules show output (`edcfc.py rules show`);
- the rules targets output (`edcfc.py rules targets`: the per-tag targets, the
  theme balance and the plot balance with tag scopes — pass this to the
  reviewer so a reviewer without a shell still has the quotas);
- the generated family file,
  `generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`;
- [`references/format.md`](format.md);
- [`references/writing-brief.md`](writing-brief.md);
- [`references/lore-sources.md`](lore-sources.md).

The reviewer reads those files first, then evaluates **every tag block** in
the generated file — not a sample.

## Checklist

Mechanical rule compliance (the same rules `edcfc.py validate` enforces):

- every owned block has the two-line attribution pair directly above its
  `@Tag` line, the `@Tag` line names an owned tag, and `REPLACE` is present
  and first only when `replace_shipped` is true;
- every line is voice-led and begins with an allowed voice for the tag, with
  no leading filter, and every voice in the line is allowed for the tag (the
  13 officer voices and `fcCaptain` only on owner-side events; visitor events
  use `fcOwnerCaptain`/`stationname`);
- the 13 officer roles and `fcCaptain` appear on owner-side events
  (`@FleetCarrierOwner*` and `@SocialSpaceChatter*OwnFC*`) only; visitor
  events reject officer roles and `fcCaptain` and use `fcOwnerCaptain`,
  `fcOwner*` and `stationname`;
- when `installed_services` is non-empty, officer roles, officer voices,
  officer tokens and `fcCaptain` on owner-side events are limited to the
  confirmed installed services (any other officer token or voice is
  `token_unknown`/`voice_unknown`), and no line names an uninstalled
  department; an empty `installed_services` list means no restriction;
- only the selected own-FC tag per pair has lines: `own_fc_ads` and
  `own_fc_chatter` are each `exclusive` or `additional`, and the unselected
  Exclusive/Additional tag has effective target 0 and must have no block;
- every token resolves against the tag's allowed tokens (wiki event tokens,
  the tier's tokens, the master snapshot, wiki global tokens, master
  observations, and the 13 officer tokens and `fcCaptain` only on owner-side
  events; visitor events keep `fcOwnerCaptain`, `fcOwner*` and `stationname`)
  and token fitness holds: read every line aloud with plausible values;
- filters are known names positioned after the first voice tag;
  `(forcetannoy)` is present on every own-FC ads line; `(allbusiness)` is
  absent; no probability prefix appears anywhere;
- ASCII content lines, exact per-tag counts (`count_tag`), no duplicates
  (`duplicate`), banned words, canon meta-terms and no `[example]`/`UPDATEDB`.

Judgement (the reason the review exists):

- **makes sense** — each line fits its event and its relationship tier;
  owner-side and visitor content stay in their own lane, with visitor events
  generic and grounded in the general universe themes and lore; a dialogue
  reads as an exchange with no non-sequiturs and a natural close;
- **characterisation** — on owner-side events the carrier captain, deck
  control, AdVoice announcers, ship voices and the 13 officer voices sound in
  character;
- **tier register** — VIP, Wingman, Squadron, Faction and Standard lines stay
  in register and do not promise another tier's perks;
- **lore accuracy** — facts agree with the rules' lore and the lore sources;
  nothing is invented; owner-side plots and crew lore stay on the owner's
  carrier;
- **token fitness** — no doubled nouns, no broken grammar, no invented or
  misplaced token;
- **near-duplicates** — no near-duplicate lines or repeated jokes within or
  across tags;
- **theme balance** — lines draw on the themes in line with the quotas from
  `edcfc.py rules targets`; a zero-quota theme should not appear;
- **plot balance and scope** — plotted lines track the plot quotas, a plotted
  line clearly belongs to its plot and respects the plot's tag scope; a line
  carries at most one plot; unplotted lines stay on-theme; visitor events
  carry no plots unless `visitor_plots` is true, and visitor plot scopes are
  valid per `rules targets` (with `visitor_plots` false an empty scope is
  owner-side tags only and a visitor-scoped plot is a finding);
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
- **canon as reality** — no fourth wall and no game, player, simulation, NPC,
  respawn, gameplay or developer language.

## Findings format

Every finding carries:

- **Severity:** `Critical`, `Important` or `Minor`;
- **Tag:** the `@Tag` of the block;
- **Line:** the line number(s) within the block;
- **Issue:** what is wrong and why;
- **Fix:** a concrete suggested fix.

Severity guide:

- **Critical** — breaks a mechanical rule, contradicts canon or lore, is
  unusable, or the block does not make sense.
- **Important** — a judgement defect: tier register, characterisation, lore
  accuracy, token fitness, near-duplication, theme balance, plot balance or
  scope, owner-side officer scope, installed carrier services (uninstalled
  service or department mentions or voices), visitor lane or mode exclusivity
  (unselected own-FC tag), visitor plots or visitor tone, tone (including a
  sci-fi direct reference, quotation, name-drop or crossover), canon as
  reality.
- **Minor** — polish only; the content works without it.

The review ends with exactly one verdict line: `Verdict: PASS` or
`Verdict: CHANGES REQUIRED`. `PASS` means no Critical or Important findings;
`CHANGES REQUIRED` means at least one such finding exists.

## Fix loop

1. Fix every Critical and Important finding (Minor findings are discretionary
   unless the human asks for them). Edit the payload and re-run
   `edcfc.py write --payload <file>`, then re-run `edcfc.py validate`.
2. Re-review the revised generated file with a fresh reviewer and the same
   prompt.
3. Repeat, with at most 3 review rounds in total. If findings remain after 3
   review rounds, stop and present the unresolved findings — severity, tag,
   line numbers, issue and evidence — to the human, and let them decide:
   accept, adjust the rules, or change the content. Never push over an
   unresolved Critical or Important finding without the human's explicit
   acceptance.

## Fallback without a subagent tool

When the harness has no subagent tool, the independent review still happens:

- open a **fresh session** (a new conversation with no authoring context) and
  give it the filled-in `assets/reviewer-prompt.md`; or
- when no fresh session is available, do an **explicit checklist** pass: read
  the generated file against every item in the checklist above and record
  each finding in the findings format, stating that the fallback was used.

The explicit checklist pass fallback may issue `Verdict: PASS` when no
Critical or Important findings remain, and it must state that it is the
fallback/author-run review; the review gate still requires human acceptance.
The fallback is never silent self-approval: an author reviewing its own output
must say so, follow the explicit checklist, and still stop at the review gate
for the human's decision. Never report a `PASS` verdict that was not produced
by a review.
