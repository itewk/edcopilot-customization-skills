# EDCoPilot fleet carrier chatter refactor design

**Date:** 2026-12-28
**Status:** proposed refactor from post-UAT human feedback; awaiting human go-ahead
**Supersedes where conflicting:** `docs/superpowers/specs/2026-12-28-fleet-carrier-chatter-design.md`
**Version target:** 3.0.0 unchanged (branch still pre-merge / pre-UAT pass)

## Intent and why

The fleet carrier events have two distinct contexts, and the first version
treated all 43 tags as one pool:

1. **Owner-side events** — `FleetCarrierOwner*` (9) and the own-carrier
   social-space tags (`SocialSpaceChatter*OwnFC*`, 4). These play when docking
   at the fleet carrier the commander owns. This is where the carrier's
   plots, crew personalities and running gags belong.
2. **Visitor events** — the 30 `*VIP` / `*Wingman` / `*Squadron` / `*Faction`
   / `*Standard` tags. These play when docking at someone else's carrier
   where the visiting commander has that relationship status. They are more
   generic, use the general themes/lore of the Elite Dangerous universe, and
   should not carry the owner's plots by default.

The refactor also makes the own-carrier Exclusive/Additional social pools
explicitly mutually exclusive, and limits the carrier officer roles to the
owner's own carrier events.

## Decided by the human (post-UAT feedback)

- Two event types: `FleetCarrierOwner*` / `*OwnFC*` for the commander's own
  carrier (where all plots go by default); `*VIP` / `*Wingman` / `*Squadron`
  / `*Faction` / `*Standard` for someone else's carrier (general themes/lore
  of the universe).
- The skill asks whether the user wants plots specific to other people's
  carriers, but defaults to the recommendation **no**.
- The default recommendation for the number of items to generate for other
  people's carrier events is **5** (they are more generic), and the user is
  still prompted whether other people's carriers should be more "all
  business", include humour, or other elements.
- `*Exclusive` and `*Additional` events are mutually exclusive: for each set
  (ads and chatter) only one is generated. Default is `*Exclusive`; ask the
  user to confirm.
- `<fc*>` roles only apply to `FleetCarrierOwner*` and
  `SocialSpaceChatterOwnFC*` events.
- Carried forward from the previous feedback: no suggested plots/themes/tone
  examples are built in; only `canon_as_reality: true` and the default
  sci-fi inspiration rule (inspiration from shows/books, never direct
  references) are built-in defaults.

## Builder decisions (stated, correctable)

- **Owner-side set:** `OWNER_SIDE_TAGS = OWNER_TAGS + OWNFC_TAGS` (13 tags);
  visitor set = `VISITOR_TAGS` (30 tags).
- **Officer role scope:** the 13 `OFFICER_TOKENS`/`OFFICER_VOICES`
  (department officers) and `fcCaptain` are allowed only on owner-side tags
  (`FleetCarrierOwner*` and `SocialSpaceChatter*OwnFC*`). Visitor tags keep
  `fcOwnerCaptain`, `fcOwner`, `fcOwnerSquadron`, `fcOwnerFaction` and
  `stationname`; they reject officer tokens/voices and `fcCaptain`.
  `WIKI_GLOBAL_TOKENS` drops `fcCaptain`; an owner-side base adds it back.
  Master observations still union what the master file actually contains.
- **Rules schema (14 keys, order):**
  `replace_shipped`, `target_total`, `target_overrides`, `own_fc_ads`,
  `own_fc_chatter`, `themes`, `plots`, `visitor_plots`, `tone`,
  `visitor_tone`, `banned_words`, `lore_sources`, `canon_as_reality`,
  `language`.
  - `own_fc_ads`, `own_fc_chatter`: `"exclusive"` | `"additional"`, default
    `"exclusive"`. The unselected tag in each pair has effective target 0
    (excluded) regardless of `target_total`/overrides; the selected tag
    resolves normally. Loading normalises the value to lowercase and rejects
    anything else. CLI `rules set` accepts the two lowercase values
    (case-insensitive input, stored lowercase); interview asks and defaults
    to Exclusive.
  - `visitor_plots`: bool, default `false`. When false, plot tag scopes may
    match only owner-side tags; an empty `tags` list means all owner-side
    tags (not all 43), and a plot tag pattern matching any visitor tag is a
    `rules targets` finding (`fix: set visitor_plots true or scope the plot
    to FleetCarrierOwner*/SocialSpaceChatter*OwnFC* tags`). When true,
    visitor tags may be plot-scoped as before. Interview asks (recommendation
    no) and persists with `rules set visitor_plots true|false`.
  - `visitor_tone`: list of non-blank strings, default empty. Interview asks
    whether other commanders' carriers should be all business, include
    humour, or other elements; persist with `rules list-set visitor_tone ...`.
    Empty means visitor lines follow the general `tone`; when set it also
    guides visitor lines.
  - Defaults otherwise unchanged: `replace_shipped false`, `target_total
    null`, `target_overrides []`, `themes []`, `plots []`, `tone
    [DEFAULT_TONE_RULE]`, `banned_words []`, `lore_sources []`,
    `canon_as_reality true`, `language "English"`. No themes/plots/banned
    words/lore sources are pre-filled; `assets/rules-example.json` equals
    `default_rules().to_dict()`.
- **Visitor target recommendation 5:** interview guidance, not a hard-coded
  target (the rules model keeps exact configured targets). The interview
  recommends 5 lines for the 30 visitor tags and shows how to persist it
  (`rules set target_total 5`, then owner-side overrides such as
  `rules target-add "FleetCarrierOwner*" <n>` and
  `rules target-add "SocialSpaceChatter*OwnFC*" <n>`, or explicit visitor
  overrides), then confirms with `rules targets`. Docs and tests pin the
  recommendation.
- **Own-FC mode enforcement and migration:** loading an older rules file
  without the new keys inherits the defaults (Exclusive modes,
  `visitor_plots false`, `visitor_tone []`). The unselected own-FC tag is
  target 0, so an existing family file containing its blocks triggers the
  normal target-0 `count_tag` / top-up-conflict path (never silently trim;
  ask for full rewrite or adjusted rules). A rules file whose plots target
  visitor tags fails `rules targets` until the human sets `visitor_plots
  true` or rescopes the plots.
- **No production change to writers/validators beyond rules/allowed sets:**
  theme/plot assignments remain planning/review rules (the SpeechExtensions
  format has no per-line theme/plot field). `validate`/`write` enforce officer
  token/voice scope and the target-0 exclusion mechanism; the reviewer checks
  visitor plots, officer scope, mode exclusivity, visitor tone and the
  generic universe lane.
- **Docs/commands:** `rules set` scalar keys add `own_fc_ads`,
  `own_fc_chatter`, `visitor_plots`; `rules list-set` adds `visitor_tone`.
  No new CLI commands. `rules targets` keeps its current output shape
  (unselected own-FC tags show target 0; plot scope errors explain the
  visitor-plot rule).
- **No version bump and no sector-format/version churn:** branch stays 3.0.0
  until UAT passes.

## Goals

- `state/tags.py`: expose `OWNER_SIDE_TAGS`; split owner-side token/voice
  rules from visitor rules; move `fcCaptain` out of `WIKI_GLOBAL_TOKENS`.
- `state/rules.py`: 14-key schema/defaults/validation, own-FC mode target
  exclusion, visitor plot scope enforcement, `visitor_tone`.
- `validate/checks.py`: owner-side-only officer roles/`fcCaptain` allowed
  sets.
- `cli.py`: new `rules set`/`rules list-set` keys and validation.
- Docs/assets/tests updated for the two event lanes, visitor default
  recommendations, exclusive/additional confirmation, officer scope, and no
  built-in creative content beyond the two defaults.
- Tests updated/added, full hermetic suite + `skills-ref validate` green;
  UAT copy refreshed byte-identically in the context repo (uncommitted,
  gitignored; content repo untouched).

## Non-goals

- Rewriting the human's existing UAT rules/content files in the context repo
  (the refactor changes the skill; the human updates rules through the skill).
- Changing the 13 officer role names, the 43 tag names/order, the event shape
  (all voice-led), the SpeechExtensions file format, push/surgical merge
  behaviour, or sibling skills.
- Adding new event tags or winning/visitor tier definitions.
- Validator-level enforcement of theme/plot line assignment (still reviewer
  judgement) or of the sci-fi no-direct-reference rule beyond the existing
  default tone rule + writing brief + reviewer checks.

## Acceptance checklist

- [ ] Officer tokens/voices (`fcRefuel` ... `fcPioneerSupplies`) and
      `fcCaptain` are allowed on owner-side tags and rejected on visitor
      tags; `fcOwnerCaptain`/`fcOwner*` remain allowed on visitor tags.
- [ ] Default rules: `own_fc_ads`/`own_fc_chatter` `"exclusive"`,
      `visitor_plots` false, `visitor_tone` `[]`, `tone`
      `[DEFAULT_TONE_RULE]`, no themes/plots/banned/lore.
- [ ] `rules targets` excludes the unselected own-FC tag (target 0) and
      rejects visitor-scoped plots while `visitor_plots` is false; accepts
      them when true; empty plot tags scope to owner-side tags by default.
- [ ] Interview asks exclusive/additional per set (default Exclusive),
      recommends 5 visitor lines, asks whether visitor plots are wanted
      (recommend no), and prompts for visitor style (`visitor_tone`).
- [ ] Docs explain the two event lanes, generic visitor themes/lore, officer
      scope, and mode exclusivity; no suggested plots/themes/tone examples
      are shipped.
- [ ] `assets/rules-example.json` equals `default_rules().to_dict()` and
      schema tests pin all 14 keys.
- [ ] Full suite and `skills-ref validate` green; UAT copy refreshed.
