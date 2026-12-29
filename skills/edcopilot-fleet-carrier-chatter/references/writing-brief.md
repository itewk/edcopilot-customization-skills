# Writing brief: fleet carrier events that make sense

The quality bar is that every fleet-carrier phrase or dialogue **makes
sense**: a line that fits its event and relationship tier, sounds in
character, uses its tokens naturally and follows the format's voice-led shape.
Mechanical checks cannot prove that, so the judgement check is the "make
sense" checklist below plus the independent review ([`review.md`](review.md)).
Format rules are in [`format.md`](format.md); where facts may come from is in
[`lore-sources.md`](lore-sources.md); the workflow is in
[`workflow.md`](workflow.md).

## Owner and visitor lanes

- **Owner-side events (13)** — the 9 owner events (`@FleetCarrierOwner*`) and
  the 4 own-carrier social-space events (`@SocialSpaceChatter*OwnFC*`). These
  play aboard the commander's own carrier; the carrier's plots, crew lore,
  running gags and officer roles live here. The 13 officer roles and
  `fcCaptain` are owner-side only.
- **Visitor events (30)** — the `*VIP`/`*Wingman`/`*Squadron`/`*Faction`/
  `*Standard` tags at another commander's carrier. Write them generic, using
  the general universe themes and lore rather than the owner's carrier plots;
  they use `fcOwnerCaptain`, `fcOwner*` and `stationname`, never the officer
  roles or `fcCaptain`.
- **Visitor plots and tone.** Visitor lines carry no plots unless
  `visitor_plots` is true (default false; plots belong to owner-side events by
  default, and an empty plot `tags` scope covers owner-side tags only).
  Visitor lines follow `visitor_tone` when set, falling back to the general
  `tone` when it is empty.
- **Exclusive or Additional.** The own-FC ads and chatter pairs each use only
  the selected mode (`own_fc_ads`, `own_fc_chatter`, default `exclusive`):
  write lines for the selected Exclusive or Additional tag only, since the
  unselected tag has effective target 0.
- **Visitor target recommendation.** The 30 visitor tags are more generic;
  recommend 5 phrase lines for them (interview guidance, not a hard-coded
  target), with owner-side events given their own counts.

## The "make sense" checklist

Read every tag block against every item before it leaves your hands.

1. **Each line fits its event and its relationship tier.** A welcome greets a
   visitor arriving; a docking-granted line clears the visitor to land; a
   docked or on-deck line talks to someone aboard; a launched line sends them
   off; an exit-fire-zone line covers the departure; an owner event addresses
   the carrier's owner or crew as the owner comes home, docks, launches or
   jumps; a general-chatter line is carrier crew banter; an own-FC social line
   is an ad or conversation heard aboard this carrier. A line that could be
   pasted into any other tag fails this item.
2. **Owner-side vs visitor lanes.** Owner events (`@FleetCarrierOwner*`) and
   own-FC social events (`@SocialSpaceChatter*OwnFC*`) are the owner-side
   lane: the owner's own events and the carrier crew speaking to or about the
   owner, with own-FC social events heard only aboard the owner's own carrier
   (exclusive tags replace the general station pool when they have entries,
   additional tags are merged into it). Visitor events are the carrier's crew
   speaking to a visiting commander at someone else's carrier, shaped by the
   relationship tier, generic and grounded in the general universe themes and
   lore; they carry no owner plots unless `visitor_plots` is true.
3. **Relationship-tier register.** A line for one tier must not promise
   another tier's perks, and each tier's lines must stay in register:
   - **VIP — honoured ally:** the crew treats the visitor as one of the
     owner's closest allies, with VIP courtesies and protocols.
   - **Wingman — wingmate ally:** the visitor is a close ally of the owner
     from the current wing; may name `<fcOwner>`.
   - **Squadron — fellow member:** the visitor is a fellow member of the same
     squadron; may name `<fcOwnerSquadron>`.
   - **Faction — same-faction ally:** the visitor shares the owner's faction,
     though different squadrons can support the same faction; may name
     `<fcOwnerFaction>`.
   - **Standard — polite general visitor, no perks:** played when no other
     tier matches (owner greeting level ALL); a polite general greeting with
     no special privileges; may name `<fcOwner>`.
4. **Officer characterisation (owner-side only).** On owner-side events the
   carrier crew have real jobs: `fcRefuel` runs fuel, `fcRepair` runs repairs,
   `fcRearm` runs rearming, `fcCommodities` runs the market,
   `fcVoucherRedemption` handles vouchers, `fcExploration` is Universal
   Cartographics, `fcShipyard` runs the shipyard, `fcOutfitting` runs
   outfitting, `fcCarrierFuel` tends the tritium tanks, `fcBartender` runs the
   bar, `fcVistaGenomics` runs Vista Genomics, `fcBlackMarket` is the black
   market representative and `fcPioneerSupplies` runs Pioneer Supplies. Each
   officer voice sounds like its own department; `fcCaptain` and `stationname`
   are the captain and deck control. Officer roles and `fcCaptain` are allowed
   on owner-side events only; visitor events use `fcOwnerCaptain`, `fcOwner*`
   and `stationname`.
5. **A dialogue reads as an exchange.** When a line carries multiple
   `[<voice>]` chunks, the reply answers the previous chunk: no non-sequitur,
   no line that ignores what was just said, a natural close.
6. **Token substitution fitness.** Read every line aloud with plausible
   values: substitute real-ish commanders, station names, owners, star systems
   and pad numbers, and the sentence must still read naturally. No doubled
   nouns ("the `<stationname>` station"), no token in a grammatical slot it
   does not fit, no literal where a token belongs, no invented token.
7. **Literal prose plus documented, global and officer tokens.** Write literal
   prose with the tag's documented wiki event tokens (for visitor tags, the
   tier's tokens), the wiki global tokens and the 13 officer tokens (officer
   tokens and `fcCaptain` only on owner-side events; visitor tags use
   `fcOwnerCaptain`/`fcOwner*`/`stationname`). Do not
   compose from the master's user-defined helper-token library
   (`<CustomStationLaunchResponse>`, `<LAUGH>` and the like): the validator
   permits helper names observed in the master but this skill does not author
   against them. There is no master helper library for generated content.
8. **Every line starts with an allowed voice.** All 43 tags are voice-led:
   every content line begins with an allowed `[<voice>]` tag for that tag,
   with no leading filter. Use the canonical voice spellings shown in
   [`format.md`](format.md).
9. **Filters.** Use known filter names only. Every filter marker comes after
   the first voice tag; every line in `@SocialSpaceChatterAdsOwnFCExclusive`
   and `@SocialSpaceChatterAdsOwnFCAdditional` must carry `(forcetannoy)`.
   `(ignore_if_economy)` is optional on docking and control lines. Never use
   `(allbusiness)`.
10. **No probability prefix.** `{N}` is forbidden anywhere in this family, in
    every tag and every position; do not write `{N}`, `{01000}` or any other
    brace prefix.
11. **AdVoice numbering — no AdVoice misuse.** Own-FC ads lines use
    `<AdVoice2>`-`<AdVoice6>` for ads, with `<AdVoice1>` only for
    station-announcement-style lines. Do not misuse `<AdVoice1>` for an
    ordinary ad.
12. **Canon as reality.** Elite Dangerous canon is literal reality: no fourth
    wall, and no `Elite Dangerous`, `game`, `gamer`, `gaming`, `player`,
    `players`, `simulation`, `simulated`, `NPC`, `NPCs`, `respawn`,
    `gameplay`, `developer` or `developers` wording (the exact list is in
    [`format.md`](format.md)).
13. **Tone, visitor tone and banned words.** Match the configured tone
    (including the default sci-fi inspiration rule: draw on science-fiction
    shows and books such as The Expanse, Firefly, Star Trek and Battlestar
    Galactica for tone and ideas, but never quote, name-drop or directly
    reference them or write crossovers) and, on visitor events,
    `visitor_tone` when set (falling back to the general `tone` when it is
    empty); avoid every configured banned word (case-insensitive whole word).
14. **ASCII.** Every content line is printable ASCII (0x20–0x7E): plain
    apostrophes and hyphens, no smart quotes, em dashes, ellipsis characters
    or accented letters.
15. **No duplicates.** No duplicate phrase lines within a tag (the validator
    catches exact duplicates; near-duplicates and repeated jokes are a review
    finding). Vary premises, openings and cadence.
16. **Plot weaving.** Plots belong to owner-side events by default; visitor
    lines carry no plots unless `visitor_plots` is true. A plotted line
    clearly belongs to its plot, respects its tag scope (a tag-scoped plot's
    lines only appear in its matching tags; with `visitor_plots` false an
    empty scope covers owner-side tags only), keeps running gags consistent
    with the plot's description and lore, and does not hijack the event: the
    line still fits the event first and carries the plot second. A line
    carries at most one plot. Unplotted lines stay on-theme. Plan quotas may
    cover only part of the set, so most lines carry only their theme.
17. **Theme and plot pacing per quotas.** Plan the lines per theme to the
    per-theme phrase quotas and the plotted lines per plot to the per-plot
    quotas printed by `edcfc.py rules targets`; a zero-quota theme or plot
    gets none. The file format has no mechanical theme or plot field, so
    `edcfc.py validate` does not check quotas — the independent reviewer
    checks theme balance and plot balance and scope.
18. **Sci-fi inspiration without direct reference.** Draw on science-fiction
    shows and books (for example The Expanse, Firefly, Star Trek and
    Battlestar Galactica) for tone and ideas, but never quote, name-drop or
    directly reference those works or their characters or ships, and never
    write crossovers; Elite Dangerous is the only reality.
19. **Installed carrier services.** When `installed_services` is non-empty,
    use officer roles, officer voices, officer tokens, `fcCaptain` and
    department references only for the confirmed installed services; do not
    write lines about uninstalled departments; visitor events never use
    officer roles; an empty `installed_services` list means no restriction.

## Token substitution fitness

Allowed tokens come from the tag's wiki event tokens (for visitor tags, the
tier's Welcome tokens), the master snapshot, the wiki global tokens and the 13
officer tokens (officer tokens and `fcCaptain` only on owner-side events;
visitor tags use `fcOwnerCaptain`/`fcOwner*`/`stationname`); every token
resolves case-insensitively, `$padNum` is its own token, and voice tags are
stripped before token scanning. Use `fcOwnerCaptain`
when the carrier owner is addressed by their captain title, `cmdrname` when
the visiting commander is named, `fcOwner`/`fcOwnerSquadron`/`fcOwnerFaction`
for the owner according to the tier, `stationname` for the carrier's name,
`fcCaptain` for the carrier's captain on owner-side events only (when
`installed_services` is non-empty, only if `fccaptain` is confirmed
installed), `stationNick`
for the carrier's short name, `$padNum` for the landing pad number and
`cmdraddress` for a formal address. Officer tokens work inline as `<fcRefuel>`
and as voices `[<fcRefuel>]` on owner-side events only; visitor tags reject
officer roles and `fcCaptain`. Read every line aloud with plausible values and rewrite
anything that reads awkwardly.

## Installed carrier services

`installed_services` is the human-confirmed list of service tokens installed
on the commander's own carrier (confirmed with the human in the interview
from the journal check, never silently trusted from journals). When
`installed_services` is non-empty, only use officer roles, officer voices,
officer tokens, `fcCaptain` and department references for the confirmed
installed services; do not write lines about uninstalled departments (for
example no bartender, Vista Genomics or Universal Cartographics lines when
those services are not installed). An uninstalled officer voice or token
fails validation as `voice_unknown`/`token_unknown`, and mentioning an
uninstalled department is a review finding. Visitor events never use officer
roles or department-specific content; they use `fcOwnerCaptain`, `fcOwner*`
and `stationname`. An empty
`installed_services` list means no restriction (all owner-side officer roles
are allowed).

## Plot weaving

Plots are the human-configured running storylines and gags from the rules
(`plots` descriptions and lore), never example plots: the writer must never
invent a plot or carry over an example plot. Plots belong to owner-side events
(the 9 owner events and 4 own-FC social events) by default: with
`visitor_plots` false an empty `tags` scope covers owner-side tags only and a
visitor-scoped plot is a `rules targets` finding; visitor lines carry no plots
unless `visitor_plots` is true. A plot surfaces in a share of the lines
defined by its quota (count or percent of total phrase lines) and may be
scoped to tag globs; tag-scoped plots only touch their matching tags. Keep a
running gag consistent across its lines, let the plot colour the event rather
than replace it, and keep every line's event and relationship tier intact.
Unplotted lines stay on-theme and carry no plot. No plots are built in: if the
rules have no plots, write no plotted lines.

## Canon as reality

When `canon_as_reality` is true (the default), treat Elite Dangerous canon as
literal reality: the speakers live in the galaxy, not in a game. Write no
fourth-wall moment and use none of the banned meta-terms listed in the
checklist above. A visiting commander is never a "player"; carrier traffic is
never "NPCs"; nothing is a "simulation".

## Sci-fi inspiration without direct reference

The default `tone` rule draws on science-fiction shows and books (for example
The Expanse, Firefly, Star Trek and Battlestar Galactica) for tone and ideas,
but never as a source of references. Never quote those works, never name-drop
their characters, ships, factions, places or catchphrases, never directly
reference the works in a line, and never write crossovers; Elite Dangerous is
the only reality. Inspiration in flavour, pacing and register is fine — a
direct reference is a review finding. The tone and review checks
([`review.md`](review.md)) verify this.

## Sample sizes, theme and plot pacing

- **Preview:** 1–2 sample lines/dialogues per major tag, per major theme and
  per plot, approved before the full run. Major tags are the tags with the
  largest targets (1–2 samples for the top target tags); include at least one
  sample per tag family that has targets (owner, visitor tiers, own-FC
  social), and cover each targeted tag individually when 12 or fewer tags
  have targets. One sample line may serve as the preview sample for its tag,
  theme and plot at once. An accepted preview sample kept in the final set
  takes the final payload's provenance.
- **Full set:** exactly the resolved per-tag targets (`target_total`, or the
  first matching `target_overrides` count), except the unselected own-FC tag
  of each pair, which is always 0; a target of 0 excludes the tag.
  When `replace_shipped` is true the writer puts `REPLACE` as the first
  content line of every block — do not add it to payload `lines`.
- **Theme balance:** plan the lines per theme to the per-theme phrase quotas
  printed by `edcfc.py rules targets`; a zero-quota theme should not appear.
- **Plot pacing:** plan the plotted lines per plot to the per-plot quotas from
  `edcfc.py rules targets`; a tag-scoped plot stays within its scope; a
  zero-quota plot gets none.
- **Never pad** the count with filler lines: a line that does not make sense
  fails review.

## Good example

```
@FleetCarrierOwnerWelcome
[<stationname>] Control to <fcCaptain>, looks like the boss is paying us a visit.[<fcCaptain>] Copy that Control.[<fcCaptain>] Ah Commander <cmdrname>, welcome home.

@WelcomeFleetCarrierVIP
[<fcOwnerCaptain>] Commander <cmdrname>, we keep a bay ready for our VIPs; docking is yours whenever you are. [<stationname>] Clearance confirmed, welcome back aboard.

@SocialSpaceChatterAdsOwnFCExclusive
[<AdVoice2>] (forcetannoy) Looking for a better price on your cargo? The carrier exchange is buying today.

@SocialSpaceChatterOwnFCExclusive
[<ship1>] That queue at the commodity desk is moving slowly this morning. [<ship2>] It always does when a full hauler parks at the wrong end of the concourse.
```

Why it works: each phrase is one line that fits its event — a multi-character
dialogue is one line with `[<voice>]` chunks, not several lines; the owner
welcome lets the deck control and the captain exchange a short greeting and
names the owner with `cmdrname`; the VIP welcome speaks to an honoured ally in
tier register; the own-FC ad uses `<AdVoice2>` (an ad voice) with
`(forcetannoy)` after the voice tag; in the own-FC chatter the second
`[<voice>]` chunk answers the first, so a single phrase line reads as an
exchange; every token reads naturally when substituted; no line breaks canon
or repeats another.

## Bad example

```
@SocialSpaceChatterAdsOwnFCExclusive
[<AdVoice1>] (forcetannoy) This game has so many players buying ships at this carrier!

@SocialSpaceChatterAdsOwnFCAdditional
[<AdVoice2>] Great deals on this carrier today.

@FleetCarrierOwnerWelcome
Welcome aboard, Commander! The game is great today.

@WelcomeFleetCarrierVIP
{01000} [<fcOwnerCaptain>] Welcome aboard, player!
```

Why it fails: `@SocialSpaceChatterAdsOwnFCExclusive` uses `<AdVoice1>` for an
ordinary ad (reserved for station-announcement-style lines) and says "game"
and "players" — canon meta-terms that break the fourth wall (`canon_meta`);
`@SocialSpaceChatterAdsOwnFCAdditional` lacks the required `(forcetannoy)`
(`filter_missing`); `@FleetCarrierOwnerWelcome` is not voice-led
(`voice_shape`) and says "game" (`canon_meta`); `@WelcomeFleetCarrierVIP`
carries a `{N}` probability prefix (`probability_forbidden`) and says
"player" (`canon_meta`). A line that ignores its event or does not answer the
exchange is a non-sequitur and fails review even when the mechanical checks
pass.
