# EDCoPilot fleet carrier chatter skill design

**Date:** 2026-12-28
**Status:** approved by the human through the 2026-12-28 interview;
builder decisions are marked as correctable
**Version target:** 3.0.0 (new standalone skill in the aligned 3.0.0 bundle)

## Intent and why

EDCoPilot's SpeechExtensions custom file (`EDCoPilot.SpeechExtensions.Custom.txt`)
carries the Fleet Carrier Events section documented on the EDCoPilot wiki phrase
lists page. The section has **43 tags**: 9 owner events for the commander's own
fleet carrier, 30 visitor events (six moments x five relationship tiers), and 4
own-carrier social-space tags. No skill authors them today:
`edcopilot-space-station-chatter` owns station events only and explicitly
excludes fleet-carrier events, while `edcopilot-system-content` (edcg) and
`edcopilot-canned-phrases` (edcph) own their own families in the same live
file.

The human wants a new skill, `edcopilot-fleet-carrier-chatter`, so a player
can describe their carrier's character - its themes, running plots and lore -
and have the skill interview them, write fleet-carrier speech that fits the
events, the relationship tiers and the supported tokens, validate it, run an
independent review, write a generated family file and surgically deploy it
into the shared live SpeechExtensions file without disturbing station events,
system content, canned phrases or user lines.

The quality bar is the one the space-station-chatter events family established:
every phrase or dialogue must **make sense**, fit its event and relationship
tier, sound in character, use its tokens naturally and follow the master's
shape; a deterministic validator plus an independent reviewer guard it.

## Goals

- Add a self-contained skill `skills/edcopilot-fleet-carrier-chatter/` with
  `SKILL.md`, `references/`, `assets/` and a stdlib-only Python CLI
  (`scripts/edcfc.py`, package `edcfc/`), Python 3.14+, Windows/EDCoPilot/git.
- Own all **43 fleet-carrier tags** in the wiki's Fleet Carrier Events section:
  9 owner events, 30 visitor events (Welcome, DockingGranted, Docked, OnDeck,
  Launched, ExitFireZone x VIP, Wingman, Squadron, Faction, Standard), and 4
  own-carrier social-space tags (Ads/Chatter OwnFC Exclusive/Additional).
- Own content-repository state:
  - rules file `context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`;
  - generated family file
    `generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`;
  - refreshed shared `generated/README.md`;
  - attribution comments naming `edcopilot-fleet-carrier-chatter@<version>`.
- Independent creative-direction rules owned by this skill (not shared with
  Space Chatter): themes with a count/percent balance, **plots** with their own
  balance and optional tag-pattern scope, tone, banned words, lore sources,
  canon-as-reality and language, plus the family quantities (`replace_shipped`,
  `target_total`, `target_overrides`).
- Supported token/voice model: the wiki per-tag tokens, the shipped master
  snapshot, the wiki global tokens, and **13 global officer tokens/voices** -
  the nine new supported officer tokens plus the four officer voices the
  master uses - usable both as `[<voice>]` tags and inline `<token>` text.
- Mirror the station-events loop: resume/doctor -> four-phase interview ->
  persist rules -> preview gate -> compose (top-up default, never trim; or
  full rewrite) -> write -> validate -> independent review (max 3 rounds) ->
  review gate and surgical push -> commit/push both repos -> restart and test.
- Code reuse by copy/adapt from the `edcsc` events modules into the new
  skill's own package; skills stay self-contained (no cross-skill imports, no
  shared module, no build step).
- Tests: hermetic pytest suite mirroring the events tests, plus updated
  version-alignment, shared-template, README/CONTRIBUTING/backlog/CI coverage.
- Before human UAT, run a skill-creator-style dry run: realistic prompts in
  isolated temporary content roots with fresh-context subagents using the new
  skill, review the outcomes, fix gaps.

## Non-goals

- Space station chatter/events (owned by `edcopilot-space-station-chatter`),
  Space Chatter conversations, system content (edcg), or canned phrases
  (edcph). Sibling skills' behaviour stays byte-identical except the shared
  `generated/README.md` template and shared test/doc updates.
- Stronghold Carrier greetings (`@WelcomeStrongholdCarrierAllied`), Squadron
  Carrier tags (`@SquadronCarrier*`, `@SquadonCarrierExitFireZone`), and any
  carrier-related tags outside the wiki's Fleet Carrier Events section.
- Authoring against a master helper-token library (`<CustomStationLaunchResponse>`,
  `<LAUGH>` etc.): the validator permits master-observed tokens through the
  snapshot but generated content sticks to literal prose plus documented /
  global / officer tokens.
- A manifest for this family (the two-line attribution comments are the
  provenance), per-tag replace overrides, `UPDATEDB`, or probability prefixes.
- Merging the worktree branch to `main`, pushing to any remote, or committing
  anything in the human's context repository before UAT.

## Decided by the human (2026-12-28 interview)

- **Name:** `edcopilot-fleet-carrier-chatter` (consistent with the other
  skills).
- **Scope:** all 43 tags in the wiki's Fleet Carrier Events section.
- **Relationship tiers** (visitor events):
  - **VIP** - the carrier's owner has set the visiting commander on their VIP
    (access) list;
  - **Wingman** - the carrier is owned by a member of the visiting commander's
    current wing (team);
  - **Squadron** - the carrier is owned by a member of the visiting commander's
    squadron;
  - **Faction** - the carrier is owned by a member of the same faction as the
    visiting commander (different squadrons can support the same faction);
  - **Standard** - played when none of the above is true (the owner has set the
    greeting level to ALL / general greeting).
  - Precedence is VIP > Wingman > Squadron > Faction > Standard; the
    references and writing brief carry these definitions.
- **Own themes, plots and lore:** the skill has its own independent
  creative-direction rules, not shared with Space Chatter's rules file.
- **Plots are running storylines/gags:** for example "a child is constantly
  getting lost on the fleet carrier" or "the fcRepair officer's tools keep
  being 'borrowed' by the fcRefuel officer". Plots surface in a share of the
  communications.
- **Plot model:** a second list beside themes in the rules file; each plot has
  a name, description, lore, a count or percent share of total phrase lines,
  and optional tag-pattern scope. Plot quotas may cover only part of the set
  (the rest are unplotted); a line carries at most one plot; a tag-scoped
  plot's quota must fit within the phrases of its matching tags. Every line
  belongs to a theme, with plots layered on top.
- **Tokens:** in addition to the documented wiki tokens, the nine new
  supported officer tokens are global across the fleet-carrier tags and usable
  both as `[<voice>]` tags and inline `<token>` text:
  `fcRefuel`, `fcRepair`, `fcRearm`, `fcCommodities`, `fcVoucherRedemption`,
  `fcExploration`, `fcShipyard`, `fcOutfitting`, `fcCarrierFuel`. The four
  additional officer voices the master uses (`fcBartender`, `fcVistaGenomics`,
  `fcBlackMarket`, `fcPioneerSupplies`) are supported for authoring too; all
  13 are global allowed tokens and voices.
- **UAT:** the finished skill is copied into
  `F:\Users\Ian\Development\EDCoPilot-customization\CMDR-Skyrunner42-EDCoPilot-Customization-Context\.agents\skills\edcopilot-fleet-carrier-chatter\`
  as an **uncommitted working-tree change**; the context repository's rules,
  generated files and `skills-lock.json` are left untouched, and nothing is
  committed there.
- **Process:** interview first, then progress unassisted through design, plan,
  implementation, review and testing until the UAT pause.

## Decided by the builder (stated, correctable)

- **Identity and paths:** launcher `scripts/edcfc.py`, package `edcfc/`,
  env prefix `EDCFC_*` with the sibling `EDCG_*` fallbacks (not `EDCSC_*`),
  version `3.0.0` aligned with the bundle release, family file name
  `Fleet-Carrier-Events.txt`, skill `name: edcopilot-fleet-carrier-chatter`.
- **Single-family CLI:** commands are top-level (no `events` subgroup):
  `doctor`, `rules show|set|list-set|target-add|target-remove|targets|theme-add|theme-edit|theme-remove|plot-add|plot-edit|plot-remove`,
  `status`, `content`, `validate [--live]`, `write --payload <file|->`,
  `push [--co-author <value>]`, `version`.
- **Rules JSON schema, key order and defaults** (below).
- **Plot CLI surface** (below).
- **Theme/plot balance rules** (below), including themes rejecting mixed
  count/percent kinds (there is no shared `total_conversations` to convert
  with) and plot percent quotas being `floor(phrase_total * percent / 100)`.
- **All 43 tags are voice-led** (every content line begins with an allowed
  `[<voice>]` tag; multi-voice dialogue stays one line). No `plain`/`mixed`
  tags exist in this family.
- **Token scanning supports an optional leading `$`** (`<$padNum>`) as its
  own token; resolution stays case-insensitive; voice tags are stripped
  before token scanning. Allowed tokens/voices formula below.
- **No probability prefix** anywhere in this family (`{N}` at line start is
  `probability_forbidden`), because the wiki documents none for fleet carrier
  events and the master's fleet-carrier blocks contain none.
- **Required `(forcetannoy)`** on the two own-FC ads tags
  (`@SocialSpaceChatterAdsOwnFCExclusive`, `@SocialSpaceChatterAdsOwnFCAdditional`);
  own-FC chatter tags take `ship1`-`ship3`; own-FC ads tags take
  `AdVoice1`-`AdVoice6`; the same AdVoice numbering convention as station ads
  (`AdVoice2`-`AdVoice6` for ads, `AdVoice1` for station-announcement-style
  lines).
- **Empty master blocks:** visitor non-Welcome tags (empty in the shipped
  master) inherit their tier's Welcome tokens and the visitor voices
  `fcOwnerCaptain` and `stationname`; own-FC social tags take the analogous
  station-event voices. The 13 officer tokens/voices are allowed globally.
- **Attribution pair** identical in form to the station-events pair, naming
  `using edcopilot-fleet-carrier-chatter@<version>`.
- **Validation codes** identical set to the station-events family (below).
- **Push:** surgical reconciliation scoped by this skill's attribution;
  runtime commit subject `feat: deploy fleet carrier events custom file`;
  backups under `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<ts>.txt`.
- **Commit subjects:** `feat: fleet carrier chatter — <summary>` /
  `fix: fleet carrier chatter — <summary>` for content-repository artifacts;
  runtime repository commit handled by push.
- **Skill dry-run** workspace lives in a temporary directory outside the
  repository; findings fold back into the skill, nothing from the workspace is
  committed.

## Skill identity and structure

- Folder: `skills/edcopilot-fleet-carrier-chatter/`.
- `SKILL.md`: frontmatter `name: edcopilot-fleet-carrier-chatter`,
  description carrying activation keywords (fleet carrier, carrier chatter,
  fleet carrier events, owner, VIP, wingman, squadron, faction, standard,
  speech extension, EDCoPilot, Elite Dangerous, themes, plots, lore, custom,
  update, replace, push, review), license GPL-3.0, compatibility Windows
  (EDCoPilot), Python 3.14+, git; `metadata.version: "3.0.0"`.
- `SKILL.md` body follows the ten-section spine, under 500 lines:
  Setup, Process, Resume rule, Interview, Preview gate, Independent review,
  Write and push, Commit conventions, Human gates, References.
  It states the single family (fleet carrier events), that station chatter /
  station events / system content / canned phrases are other skills' families,
  and that there is no manifest (attribution comments are provenance).
- `scripts/edcfc.py` (launcher) and `scripts/edcfc/`:
  - `__init__.py` (`__version__ = "3.0.0"`),
  - `cli.py`,
  - `common/config.py` (roots, paths, env, config file, writability probe),
  - `common/attribution.py` (two-line pair render/parse, skill name),
  - `state/tags.py` (the 43 owned tags, shapes, wiki tokens/voices, master
    snapshot tokens/voices, global tokens, officer globals, filters),
  - `state/rules.py` (rules model, atomic save/schema JSON, target resolution,
    theme balance, plot balance),
  - `validate/checks.py` (parser, attribution, token/voice/filter/probability/
    REPLACE/count/duplicate/terms/ASCII checks, master observation),
  - `write/writer.py` (payload validation, render, write, content read,
    surgical push, backup),
  - `write/runtime_git.py` (runtime repository dirty check/stage/commit/
    restore; stdlib subprocess git).
- References (loaded only when needed):
  - `references/format.md` - the 43-tag table grouped by owner / visitor tier
    / own-carrier social, relationship-tier definitions, shapes, allowed
    tokens and voices formula, the 13 officer tokens, filters, `{N}` ban,
    REPLACE, attribution, validation codes, master-is-read-only notes.
  - `references/workflow.md` - env vars, paths, rules model, commands and
    exit codes, write payload, write, surgical push, runtime repo/backup
    semantics, status/doctor, newline/BOM/encoding, top-up preconditions and
    provenance, git flow and restart/test gate.
  - `references/interview.md` - the four phases, pre-fill, persistence,
    preview gate.
  - `references/writing-brief.md` - the make-sense checklist for fleet-carrier
    events, relationship-tier register guidance, officer/voice characterisation,
    plot weaving and theme/plot pacing, canon as reality, good and bad
    examples.
  - `references/review.md` - the independent review loop: dispatch, inputs,
    checklist, severities, verdict, fix loop, fallback.
  - `references/lore-sources.md` - where fleet-carrier lore facts may come
    from and what must never be invented.
- Assets:
  - `assets/rules-example.json` - neutral rules schema example with a valid
    plan (targets, themes with balance, plots with scope).
  - `assets/reviewer-prompt.md` - fill-in independent reviewer prompt.
  - `assets/generated-readme.md` - shared `generated/README.md` template,
    byte-identical across all four skills, updated with the new family row and
    push/manual-copy text.

## The 43 owned tags

Shape for every owned tag is **voice-led**: every content line begins with an
allowed `[<voice>]` tag. A multi-character conversation is one line with
`[<voice>]` chunks (`[<stationname>]... [<fcCaptain>]...`). Wiki tokens below
are the wiki Event Tokens column; the shipped master snapshot adds the voices
and tokens observed in `C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt`
(2026-12 snapshot).

### Owner events (9)

| # | Tag | Wiki tokens | Master snapshot voices / tokens |
|---|---|---|---|
| 1 | `@FleetCarrierOwnerWelcome` | `stationname`, `fcCaptain`, `cmdrname` | voices stationname, fcCaptain; tokens cmdrname, fcCaptain |
| 2 | `@FleetCarrierOwnerReturn` | `fcCaptain` | voice fcCaptain |
| 3 | `@FleetCarrierOwnerOnDeck` | `fcCaptain`, `stationName`, `cmdrname` | voices fcCaptain, stationName; token cmdrname |
| 4 | `@FleetCarrierOwnerDockingGranted` | `stationname`, `$padNum`, `fcCaptain`, `stationNick`, `cmdraddress` | voices stationname, fcCaptain; tokens cmdraddress, stationNick |
| 5 | `@FleetCarrierOwnerDocked` | `stationname`, `stationNick`, `cmdrname`, `fcCaptain` | voices stationname, fcCaptain; tokens cmdrname, stationNick |
| 6 | `@FleetCarrierOwnerCarrierJumped` | `fcCaptain`, `stationname`, `cmdrname` | voices fcCaptain, stationname; token cmdrname |
| 7 | `@FleetCarrierOwnerLaunch` | `fcCaptain`, `stationname` | voices fcCaptain, stationname; token CustomStationLaunchResponse (master helper, permitted via snapshot only) |
| 8 | `@FleetCarrierOwnerExitFireZone` | `fcCaptain`, `stationname` | voice fcCaptain |
| 9 | `@FleetCarrierOwnerGeneralChatter` | none | voices stationname, fcCaptain and all 13 officers; token LAUGH (master helper, permitted via snapshot only) |

### Visitor events (30 = 6 moments x 5 tiers)

| Moment | VIP | Wingman | Squadron | Faction | Standard |
|---|---|---|---|---|---|
| Welcome | `@WelcomeFleetCarrierVIP` | `@WelcomeFleetCarrierWingman` | `@WelcomeFleetCarrierSquadron` | `@WelcomeFleetCarrierFaction` | `@WelcomeFleetCarrierStandard` |
| DockingGranted | `@DockingGrantedFleetCarrierVIP` | `@DockingGrantedFleetCarrierWingman` | `@DockingGrantedFleetCarrierSquadron` | `@DockingGrantedFleetCarrierFaction` | `@DockingGrantedFleetCarrierStandard` |
| Docked | `@DockedFleetCarrierVIP` | `@DockedFleetCarrierWingman` | `@DockedFleetCarrierSquadron` | `@DockedFleetCarrierFaction` | `@DockedFleetCarrierStandard` |
| OnDeck | `@FleetVIPOnDeck` | `@FleetWingmanOnDeck` | `@FleetSquadronOnDeck` | `@FleetFactionOnDeck` | `@FleetStandardOnDeck` |
| Launched | `@LaunchedFleetCarrierVIP` | `@LaunchedFleetCarrierWingman` | `@LaunchedFleetCarrierSquadron` | `@LaunchedFleetCarrierFaction` | `@LaunchedFleetCarrierStandard` |
| ExitFireZone | `@ExitFireZoneFleetCarrierVIP` | `@ExitFireZoneFleetCarrierWingman` | `@ExitFireZoneFleetCarrierSquadron` | `@ExitFireZoneFleetCarrierFaction` | `@ExitFireZoneFleetCarrierStandard` |

- The five Welcome tags are populated in the master; the other 25 visitor
  tags are empty there. All 30 are voice-led.
- Tier wiki tokens (from the Welcome tag) are allowed on every event of that
  tier:
  - VIP: `fcOwnerCaptain`, `cmdrname`, `stationname`
  - Wingman: `fcOwnerCaptain`, `cmdrname`, `fcOwner`, `stationname`
  - Squadron: `fcOwnerCaptain`, `cmdrname`, `fcOwnerSquadron`, `stationname`
  - Faction: `fcOwnerCaptain`, `cmdrname`, `fcOwnerFaction`, `stationname`
  - Standard: `fcOwnerCaptain`, `cmdrname`, `fcOwner`, `stationname`
- Visitor voices: `fcOwnerCaptain`, `stationname`, plus the 13 global officer
  voices. The shipped master Welcome blocks use `fcOwnerCaptain` and
  `stationname`.

### Own-carrier social-space events (4)

| # | Tag | Voices | Notes |
|---|---|---|---|
| 40 | `@SocialSpaceChatterAdsOwnFCExclusive` | `AdVoice1`-`AdVoice6` + officers | every line carries `(forcetannoy)`; when entries exist, ads at your own FC are ONLY these (no `@SocialSpaceChatterAds`) |
| 41 | `@SocialSpaceChatterAdsOwnFCAdditional` | `AdVoice1`-`AdVoice6` + officers | every line carries `(forcetannoy)`; merged with `@SocialSpaceChatterAds` at your own FC |
| 42 | `@SocialSpaceChatterOwnFCExclusive` | `ship1`-`ship3` + officers | when entries exist, social chatter at your own FC is ONLY these (no `@SocialSpaceChatter`/`@SocialSpaceGalnetChatter`) |
| 43 | `@SocialSpaceChatterOwnFCAdditional` | `ship1`-`ship3` + officers | merged with `@SocialSpaceChatter`/`@SocialSpaceGalnetChatter` at your own FC |

These four are empty in the master; their voice sets mirror the analogous
station events (`@SocialSpaceChatterAds` and `@SocialSpaceChatter`) plus the
global officer voices. The master comments describe the exclusive/additional
merge/override semantics; the writing brief explains them (own-carrier-only
content is never heard at another commander's carrier).

### Relationship tiers

- **VIP:** the carrier owner has designated the visiting commander a VIP; the
  crew treats them as one of the owner's closest allies, with VIP courtesies
  and protocols.
- **Wingman:** the carrier is owned by a member of the visiting commander's
  current wing (team); close ally of the owner, may name `fcOwner`.
- **Squadron:** the carrier is owned by a member of the visiting commander's
  squadron; may name `fcOwnerSquadron`.
- **Faction:** the carrier is owned by a member of the same faction as the
  visiting commander; different squadrons can support the same faction; may
  name `fcOwnerFaction`.
- **Standard:** played when none of the above is true (owner greeting level
  ALL); a polite general visitor greeting, no special privileges; may name
  `fcOwner`.
- Precedence: VIP > Wingman > Squadron > Faction > Standard. A line for one
  tier must not promise another tier's perks, and each tier's lines must stay
  in register.

## Allowed tokens and voices

- **Global officer tokens/voices (13, allowed on all 43 tags, both
  `[<voice>]` and inline `<token>`):** `fcRefuel`, `fcRepair`, `fcRearm`,
  `fcCommodities`, `fcVoucherRedemption`, `fcExploration`, `fcShipyard`,
  `fcOutfitting`, `fcCarrierFuel`, `fcBartender`, `fcVistaGenomics`,
  `fcBlackMarket`, `fcPioneerSupplies`.
  - `fcRefuel` - Refuelling Officer; `fcRepair` - Repair Officer;
    `fcRearm` - Rearming Officer; `fcCommodities` - Commodities Officer;
    `fcVoucherRedemption` - Voucher Redemption Officer; `fcExploration` -
    Universal Cartographics Officer; `fcShipyard` - Shipyard Officer;
    `fcOutfitting` - Outfitting Officer; `fcCarrierFuel` - Tritium Fuel
    Officer; `fcBartender` - Bartender; `fcVistaGenomics` - Vista Genomics
    Officer; `fcBlackMarket` - Black Market representative; `fcPioneerSupplies`
    - Pioneer Supplies Officer.
- **Wiki global tokens (same list as the station-events family):** `Commander`,
  `Nice`, `cmdrname`, `cmdraddress`, `myshipname`, `fuellevels`,
  `starsystem`, `randomstarsystem`, `stationname`, `fcCaptain`, `shipAIName`,
  `mycallsign`, `callsign`, `othercallsign`, `flightnum`, `shipCorporation`,
  `shipCorpShipType`, `localdestination`.
- **Allowed token set for a tag** = per-tag wiki tokens (for visitor tags:
  the tier's Welcome tokens) union the master snapshot tokens for that tag
  union the wiki global tokens union the 13 officer tokens. Resolution is
  case-insensitive; an optional leading `$` is part of the token name
  (`$padNum` is its own allowed token, not `padNum`); voice tags are stripped
  before token scanning.
- **Allowed voice set for a tag** = per-tag voices (wiki voice names and the
  master snapshot voices; visitor tiers share `fcOwnerCaptain`, `stationname`)
  union the 13 officer voices. Voice names resolve case-insensitively; a
  voice name containing whitespace is the error `voice_name`.
- **Static baseline table** ships in `state/tags.py` (wiki + 2026-12 master
  snapshot). When the master file is present at runtime, its per-tag tokens
  and voices for the 43 owned tags are unioned in so a master update does not
  false-flag.
- **Master missing:** one `master_missing` warning; the shipped baseline still
  resolves known tokens/voices and findings outside the allowed set degrade to
  warnings (`token_unknown`, `voice_unknown`) because a stale snapshot cannot
  be distinguished from a bad token.
- **Writing rule:** generated content sticks to literal prose plus the
  documented per-event/global tokens and the officer tokens; master helper
  tokens observed in the snapshot are permitted by the validator but not
  composed against.

## File format, attribution and provenance

```text
<!-- Prompted-By: <commander>
<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-fleet-carrier-chatter@<version>
@<OwnedTag>
[(REPLACE)]
<line 1>
<line 2>
```

- Blocks are separated by exactly one blank line; the file ends with one
  trailing newline. The first line of a non-empty family file is the first
  attribution line (no file header, no `UPDATEDB`).
- The two attribution comment lines sit directly above `@<OwnedTag>` with no
  blank line between them and the tag. `Prompted-By:` records the commander;
  `Authored-By:` records tool, `<model>#<thinking_level>` (split at the last
  `#`), skill name and version. The pair is the provenance (no manifest).
- `REPLACE` appears as the first content line of every block only when
  `replace_shipped` is true (a global option for the whole family); otherwise
  it must not appear. Wrong place or repeated is a finding.
- Each phrase is one line; a multi-character conversation is one line with
  `[<voice>]` chunks. `[example]`/`[\example]` are Space Chatter syntax and
  are the error `example_wrapper` here.
- `UPDATEDB` is forbidden (`updatedb_forbidden`).
- Live-block ownership: the two-line attribution pair naming
  `using edcopilot-fleet-carrier-chatter@<version>` directly above the
  `@Tag` line. `Prompted-By` does not affect ownership.
- Content lines are printable ASCII (0x20-0x7E); attribution comment lines
  may carry the 🤖 emoji. Output is UTF-8 without BOM; reads use `utf-8-sig`;
  the writer preserves the existing family file's dominant newline (new file
  uses `os.linesep`); push preserves the live file's dominant newline.
- `content` parses the family file back into blocks (`tag`, `lines` with
  `REPLACE` excluded, `provenance`); an attribution finding or parse finding
  refuses (stderr findings, exit 1, no JSON). A missing family is
  `present: false`, exit 0.
- **Top-up provenance ruling:** a block carried over unchanged keeps its
  parsed provenance; a block whose content changed (lines added/removed/edited)
  takes the current payload's provenance; missing/unparseable attribution is a
  refusal repaired by hand or resolved with a full rewrite; a top-level
  payload provenance never stamps blocks it did not author.

## Rules model

Owned entirely by this skill at
`context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`,
one JSON document, keys in this order:

```json
{
  "replace_shipped": false,
  "target_total": null,
  "target_overrides": [],
  "themes": [
    {
      "name": "carrier-life",
      "description": "Everyday life aboard a fleet carrier: crew routines, departments and visitors.",
      "lore": "",
      "count": 10,
      "percent": null
    }
  ],
  "plots": [
    {
      "name": "lost-child",
      "description": "A child keeps getting lost aboard the carrier; the crew and officers react.",
      "lore": "",
      "count": null,
      "percent": 10,
      "tags": []
    }
  ],
  "tone": [],
  "banned_words": [],
  "lore_sources": [],
  "canon_as_reality": true,
  "language": "English"
}
```

Defaults before configuration: `replace_shipped` false; `target_total` null;
`target_overrides` empty; `themes` empty; `plots` empty; `tone`,
`banned_words`, `lore_sources` empty; `canon_as_reality` true; `language`
`"English"`. Load errors (bad JSON, wrong types, corrupt state) are refusals
(`error:`/`fix:` naming the file); unknown keys are tolerated and dropped on
the next save (matching the sibling's legacy tolerance).

### Targets

- `target_total`: integer >= 0 or null. Effective target for an owned tag is
  the `count` of the first `target_overrides` entry whose `pattern` matches
  the tag name (case-insensitive `fnmatchcase`, both sides lowercased; list
  order is precedence), else `target_total`. Target 0 excludes the tag (no
  block). A configured plan requires an effective target for every owned tag
  (`rules` finding when `target_total` is null and a tag has no override).
- `target_overrides`: ordered list of `{"pattern": non-empty string,
  "count": integer >= 0}`; duplicates allowed, first wins.

### Themes

- Each theme: unique case-insensitive non-empty `name`, non-empty
  `description`, string `lore`, and exactly one of `count` (integer >= 0) or
  `percent` (number > 0 and <= 100); the five-key shape matches the Space
  Chatter/station-events theme shape.
- Every phrase line in the plan belongs to one theme. The theme balance
  allocates the plan's total phrase lines - the sum of all owned tags'
  effective targets - across the themes.
- All themes must use the same kind: all `count` (weights are counts) or all
  `percent` (weights are percents). Mixed count/percent kinds are a `rules`
  finding (unlike the shared station-events rules there is no
  `total_conversations` to convert with). Weight sum must be > 0.
- Quota = `floor(total * share)` with leftover distributed one each by
  largest fractional remainder (ties in declaration order), summing exactly
  to `total`.

### Plots

- Each plot: unique case-insensitive non-empty `name` (unique within plots),
  non-empty `description`, string `lore`, exactly one of `count` (integer >=
  0) or `percent` (number > 0 and <= 100), and optional `tags` (list of
  non-empty glob patterns; `[]` = all tags). Key order: `name`, `description`,
  `lore`, `count`, `percent`, `tags`.
- A line carries at most one plot; unplotted lines are allowed; every line
  still has a theme. Plot quotas are shares of total phrase lines:
  `count` -> `count`; `percent` -> `floor(total * percent / 100)`. Mixed
  count/percent plots are allowed.
- Plot checks (`rules targets` findings): invalid name/description/amount/tag
  pattern, duplicate plot names, sum of plot quotas > total phrase lines, a
  tag-scoped plot whose patterns match no owned tag, or a tag-scoped plot
  whose quota exceeds the sum of effective targets of the tags matching any
  of its patterns. A plot with quota 0 is allowed.
- `rules targets` prints the per-tag target table, then the theme balance,
  then the plot balance (quota and scope), or exits 1 with aggregated
  `error:`/`fix:` findings.

### Balance is a planning/review rule

The SpeechExtensions file format has no per-line theme or plot field, so
`validate`/`write` do not check theme or plot quotas. The interview, preview
gate, writing brief and independent reviewer use the quotas from
`rules targets`; plot scope and theme/plot balance are reviewer judgement.

## Commands and exit codes

Uniform exit codes: **0 success, 1 refused/findings, 2 usage error** (usage
message to stderr so stdout stays parseable). Run from the content root as
`python <skill-dir>/scripts/edcfc.py <command>`.

| Command | Purpose | Exit codes |
|---|---|---|
| `edcfc.py doctor` | Environment and path checks (Python 3.14+, content root writable, EDCoPilot root, custom files folder, runtime repo git/non-git, SpeechExtensions master/live), optional rules/generated WARN when missing, corrupt rules FAIL with `fix:` hint; `OK`/`FAIL` lines plus bare `WARN` lines; any FAIL exits 1 | 0 all pass, 1 any FAIL |
| `edcfc.py rules show` | print the rules JSON in schema order (indent 2), defaults when missing | 0, 1 corrupt rules |
| `edcfc.py rules set <key> <value>` | set scalar `replace_shipped`, `target_total`, `canon_as_reality`, `language`; other keys usage errors; creates file from defaults when missing; atomic save; prints `edcfc: <key> = <json value>` | 0, 1 range/blank refusal, 2 type/unknown |
| `edcfc.py rules list-set <key> [<item> ...]` | replace `tone`, `banned_words`, `lore_sources`; no items clears; blank items refused | 0, 1 refusal, 2 unknown key |
| `edcfc.py rules target-add <pattern> <count>` / `target-remove <pattern>` | append / remove first exact pattern override; prints `edcfc: target override: <pattern> = <count>` | 0, 1 blank/negative/unknown, 2 non-integer |
| `edcfc.py rules targets` | per-tag target table + summary + theme balance + plot balance, or aggregated `error:`/`fix:` findings | 0 clean balanced plan, 1 incomplete/invalid |
| `edcfc.py rules theme-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>]` | add a theme (count or percent required); prints `edcfc: added theme: <name>` | 0, 1 duplicate/blank/range, 2 usage |
| `edcfc.py rules theme-edit <name> [--description <text>] [--lore <text>] [--count <n> \| --percent <p>]` | edit in place (>= 1 option; `--count` clears percent, `--percent` clears count) | 0, 1 unknown/blank/range, 2 usage |
| `edcfc.py rules theme-remove <name>` | remove by case-insensitive name | 0, 1 unknown |
| `edcfc.py rules plot-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>] [--tag <pattern>]...` | add a plot; repeatable `--tag` sets tag scope (omitted = all tags) | 0, 1 duplicate/blank/range, 2 usage |
| `edcfc.py rules plot-edit <name> [--description <text>] [--lore <text>] [--count <n> \| --percent <p>] [--tag <pattern>]... [--all-tags]` | edit in place (>= 1 option); `--tag` replaces scope, `--all-tags` clears it; both together usage error | 0, 1 unknown/blank/range, 2 usage |
| `edcfc.py rules plot-remove <name>` | remove by case-insensitive name | 0, 1 unknown |
| `edcfc.py status` | five prose lines: content root, EDCoPilot root, rules, generated, live | always 0 |
| `edcfc.py content` | one JSON document: `present`, `family_path`, `blocks` (`tag`, `lines` with REPLACE excluded, `provenance`), `tags` phrase counts; missing = `present: false`; attribution/parse findings refuse on stderr, exit 1, no JSON | 0, 1 corrupt/unparseable, 2 usage |
| `edcfc.py validate [--live]` | validate generated family (default) or live attributed blocks (`--live`); findings `error:`/`warning:` on stderr; exit 1 on any error; `--live` ignores other tags/lines and reports owned-tag foreign live blocks as `tag_conflict`, does not require owned tags absent from live | 0 clean (warnings ok), 1 error findings, 2 usage |
| `edcfc.py write --payload <file\|->` | validate complete tag-block payload against rules, render attribution pair + `@Tag` + optional `REPLACE` + lines, validate rendered content, write family atomically, refresh `generated/README.md`; invalid writes nothing; prints `edcfc: wrote <N> tag block(s), <M> phrase(s); file: <path>` | 0, 1 refusal, 2 usage |
| `edcfc.py push [--co-author <value>]` | re-validate family (any error or invalid/missing rules refuses before write/backup/commit), surgically reconcile blocks into live `EDCoPilot.SpeechExtensions.Custom.txt` | 0, 1 refusal, 2 usage |
| `edcfc.py version` | prints `3.0.0` | 0 |

### Write payload

```json
{
  "blocks": [
    {
      "tag": "FleetCarrierOwnerWelcome",
      "lines": [
        "[<stationname>]Control to <fcCaptain>, looks like the boss is paying us a visit.[<fcCaptain>]Copy that Control.[<fcCaptain>]Ah Commander <cmdrname>, welcome home."
      ],
      "provenance": {
        "prompted_by": "CMDR Example",
        "model": "provider/model",
        "thinking_level": "high"
      }
    }
  ],
  "provenance": {
    "prompted_by": "CMDR Example",
    "model": "provider/model",
    "thinking_level": "high"
  }
}
```

- The payload is the **complete content set** for the family file; top-up is
  assembled by the agent from `content` output plus new lines.
- Each block: non-empty `tag` naming one of the 43 owned tags, non-empty
  `lines` list of non-empty strings (blank-after-strip and embedded CR/LF
  rejected; lines starting with `<!--` or `@` rejected), optional per-block
  `provenance`; top-level `provenance` is the fallback. Every block needs
  effective provenance with non-empty `model` and `thinking_level`;
  `prompted_by` falls back to the content config's `[commander].name`, then
  `unknown`. Values normalise like the sibling writers (CR/LF -> space, strip,
  blank -> `unknown`).
- Writer rejects duplicate tag blocks, unknown tags, and blocks whose tag has
  effective target 0; missing required targets are `count_tag` findings via
  content validation. Unknown payload keys are ignored (forward compatible).
  Errors aggregate as `error:`/`fix:` pairs.
- `lines` are phrase lines only; the writer inserts `REPLACE` first when
  `replace_shipped` is true. Renders blocks in payload tag order, validates
  with the same validator as `validate`, writes the family atomically (UTF-8
  without BOM, preserving existing family dominant newline; new file uses
  `os.linesep`), and refreshes `generated/README.md` byte-identically.

### Validation codes

Findings print as `error:`/`warning:` lines on stderr; warnings never fail
(exit 0), any error fails (exit 1).

| Code | Level | Meaning |
|---|---|---|
| `rules` | error | configured rules have a problem |
| `encoding` | error | target file is not valid UTF-8 |
| `outside_block` | error | non-blank, non-comment line outside any open tag block |
| `tag_unknown` | error | tag line names no owned tag, or carries `<~>` fields |
| `tag_duplicate` | error | the same tag appears in more than one block |
| `updatedb_forbidden` | error | a `UPDATEDB` line |
| `example_wrapper` | error | `[example]` / `[\example]` in a line |
| `attribution_missing` | error | family block has no two-line attribution pair directly above its tag |
| `attribution_invalid` | error | pair malformed or `Authored-By` does not name this skill |
| `tag_conflict` | error | (`--live` only; push refuses similarly) an owned tag has a live block without this skill's attribution |
| `replace_unexpected` | error | `REPLACE` when `replace_shipped` is false |
| `replace_missing` | error | `replace_shipped` true but block has no `REPLACE` first content line |
| `replace_position` | error | `REPLACE` after the first content line or repeated |
| `voice_shape` | error | a voice-led line does not begin with an allowed voice (all 43 tags are voice-led) |
| `voice_unknown` | error / warning | voice name not allowed for the tag (warning when master missing) |
| `voice_name` | error | voice name contains whitespace |
| `filter_unknown` | error | unknown `(name)` filter marker |
| `filter_position` | error | filter marker before the first voice tag on a line carrying a voice tag |
| `filter_missing` | error | own-FC ads line lacks `(forcetannoy)` |
| `filter_banned` | error | `(allbusiness)` in generated content |
| `probability_forbidden` | error | `{N}` prefix anywhere in this family, or malformed prefix |
| `token_unknown` | error / warning | token not in the tag's allowed set (warning when master missing) |
| `count_tag` | error | content line count for a tag differs from its effective target; block present for target 0; required target missing |
| `duplicate` | error | exact duplicate content line within a tag |
| `banned_word` | error | a configured banned word appears (whole-word, case-insensitive) |
| `canon_meta` | error | a canon meta-term appears while `canon_as_reality` is true (same list as station events) |
| `ascii` | error | non-ASCII or control character in a content line |
| `master_missing` | warning | SpeechExtensions master file absent; token/voice checks degrade to the baseline |

`validate --live` validates only blocks in the live file carrying this skill's
attribution (an owned-tag block without it is `tag_conflict`); it ignores
every other tag and line (edcsc station events, edcg, edcph, user content) and
does not require owned tags absent from live to be present.

## Write, push, surgical merge and runtime deploy

`push --co-author "<value>"` re-validates the family file first; any error
finding (or invalid/missing rules) refuses before any write, backup or commit.
The live target is `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt`;
its folder is the runtime repository when a `.git` entry sits directly in it
(no parent-directory search).

**Surgical reconciliation** of the owned tags (same contract as the
station-events family, scoped by this skill's attribution):

- Family block for an owned tag whose live tag block is absent -> append the
  block (attribution pair, tag line, optional REPLACE, lines) at EOF.
- Family block for an owned tag whose live tag block carries this skill's
  attribution pair -> replace the live region (the two attribution comment
  lines directly above the tag line, the tag line and its content lines up to
  the first blank line, next `@` line, comment line, or EOF) in place with the
  family rendering.
- Owned tag with an existing live block **without** this skill's attribution
  -> refuse (`error:`/`fix:` naming tag and line), live untouched.
- Duplicate live blocks attributed to this skill for the same owned tag ->
  refuse naming tag, duplicate line and first line, live untouched.
- Owned tag with a block attributed to this skill in live but absent from the
  family file (target 0) -> remove that block's owned region and collapse the
  blank separation at the removal site.
- Every other line - edcsc station-events blocks, edcg `System-Colonization`
  blocks, edcph `NPC-Phrases` blocks, user header, user comments above the
  attribution pair, loose content lines after a blank line, user-defined
  tokens, foreign comments, blank lines outside the owned region - is
  preserved verbatim. Dominant newline preserved; output UTF-8 without BOM;
  atomic writes (temp sibling + `os.replace`).
- Reconciled result equals current live bytes -> no-op (no write, no backup,
  no commit), exit 0:
  `edcfc: live fleet-carrier blocks already up to date (<N> block(s)); no backup or commit`.

**Runtime repository** (live folder git-backed), same as station events:

- Dirty runtime tree refuses before writing (`git status --porcelain
  --untracked-files=all` non-empty); push stages only the live file and never
  sweeps unrelated changes.
- With auto-commit on, `--co-author` is required and must be a single line
  with no CR/LF; its value is the trailer text after `Co-authored-by: `, e.g.
  `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`.
- Live file written atomically and committed alone with subject
  `feat: deploy fleet carrier events custom file`, a blank line, then
  `Co-authored-by: <value>`. No timestamped backup (git history is rollback).
- Failed stage/commit restores previous live bytes (or removes a newly created
  live file), unstages best-effort, and refuses.
- `EDCFC_AUTO_COMMIT` false/0/no/off writes without committing, leaving the
  runtime repository dirty for the agent to commit and push manually.

**Non-git runtime folder:** if the existing live file is non-empty, back up
its exact bytes to
`<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`
(UTC, same-second collision suffix `-1`, `-2`, ...), then write atomically;
missing/0-byte live is not backed up.

**Push output lines:**

- `edcfc: pushed <N> tag block(s); runtime commit: <short-sha>`
- `edcfc: pushed <N> tag block(s); auto-commit disabled: commit the live file in the runtime repository`
- `edcfc: pushed <N> tag block(s); backup: <path>`
- `edcfc: pushed <N> tag block(s); no previous live content to back up`
- `edcfc: live fleet-carrier blocks already up to date (<N> block(s)); no backup or commit`

**Top-up preconditions (never trim):** read `edcfc.py content` first; every
existing block's tag must have an effective target >= its existing line count,
and tags with target 0 must have no existing block. If existing content
exceeds a target or a target became 0, do not delete lines: stop and ask the
human to choose a full rewrite or adjusted rules targets, then continue.

## Environment, paths, status and doctor

| Variable | Resolution |
|---|---|
| `EDCFC_CONTENT_ROOT` | then `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory |
| `EDCFC_EDCOPILOT_ROOT` | then `EDCG_EDCOPILOT_ROOT`, then content config `edcopilot-customization-generator.toml` `[roots].edcopilot` (relative resolves against content root), then `C:/EDCoPilot` |
| `EDCFC_STATE_DIR` | then `<EDCoPilot root>/User custom files`; non-git backups live under `<state_dir>/backups` |
| `EDCFC_AUTO_COMMIT` | unset/blank -> true; `false`/`0`/`no`/`off` (case-insensitive, trimmed) -> false; anything else true |

Empty values are as good as absent. Never hardcode a personal path; no
machine-specific value in any file the skill writes. The content config's
`[commander].name` is the `prompted_by` fallback; a missing/corrupt/blank
config reads as absent.

| What | Path |
|---|---|
| rules file | `<content root>/context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json` |
| generated family | `<content root>/generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt` |
| shared generated README | `<content root>/generated/README.md` |
| live SpeechExtensions custom file | `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt` |
| shipped SpeechExtensions master (read-only) | `<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt` |
| backups (non-git runtime folder only) | `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` |
| content config | `<content root>/edcopilot-customization-generator.toml` |

- `edcfc.py status` always exits 0 and prints five prose lines: `content
  root`, `edcopilot root`, `rules` (`not configured`, `invalid` with first
  problem, or `configured` with tag/override/theme/plot counts and
  replace/supplement), `generated` (`missing`, `invalid` with first problem,
  or `<N> tag(s), <M> phrase(s)`), `live` (`missing`, `in sync with generated
  (<N> block(s))`, or `differs from generated` comparing the skill's
  attributed blocks in live with the family rendering).
- `edcfc.py doctor` mirrors the station-events doctor adapted to this single
  family: `python` (3.14+), `content root` writable, `edcopilot root`,
  `custom files folder`, `runtime repo` (OK git + auto-commit on/off, or WARN
  non-git backups), `speech extensions master` (WARN missing), `rules` (WARN
  missing, FAIL corrupt with fix hint), `generated` (WARN missing),
  `speech extensions live` (WARN missing); `OK`/`FAIL` exit 1 on any FAIL,
  bare `WARN` never moves exit code.

## Interview, preview and review

- **Interview (four phases, one at a time, pre-filled from `rules show` and
  `content` for update mode; persisted as you go):**
  1. **Mode & update** - top-up (default, never trim) or full rewrite;
     supplement vs `REPLACE` (`rules set replace_shipped true|false`).
  2. **Content plan** - `target_total`, per-tag overrides
     (`target-add`/`target-remove`, 0 excludes a tag); themes
     (`theme-add`/`theme-edit`/`theme-remove`; every line belongs to a theme);
     plots (`plot-add`/`plot-edit`/`plot-remove`; running storylines/gags,
     quota share and optional tag scope); confirm the per-tag table, theme
     balance and plot balance with `rules targets`.
  3. **Voice, tone and lore rules** - `tone`, `banned_words`, `lore_sources`,
     `canon_as_reality` (default true), `language`, all persisted in this
     skill's own rules file.
  4. **Preview** - 1-2 sample lines/dialogues per major tag, plus samples per
     major theme and per plot in line with the quotas from `rules targets`;
     explicit approval before full generation; accepted samples may be kept.
- **Preview gate:** no full generation until the human approves; take
  feedback, revise and re-show.
- **Independent review loop:** fresh-context reviewer (never the authoring
  session) with `assets/reviewer-prompt.md`; inputs: the rules file /
  `rules show` output, `rules targets` output (per-tag targets, theme quotas,
  plot quotas and scopes), generated `Fleet-Carrier-Events.txt`,
  `references/format.md`, `references/writing-brief.md`,
  `references/lore-sources.md`. Checks mechanical compliance plus judgement:
  lines make sense in event + relationship-tier context, voices/officers in
  character, lore accuracy, token fitness, no near-duplicates, theme balance,
  plot balance and scope, tone, canon as reality. Findings carry severity
  Critical/Important/Minor, tag/line, issue, fix; verdict `Verdict: PASS` or
  `Verdict: CHANGES REQUIRED`. Fix Critical/Important, re-run write and
  validate, re-review; max 3 rounds, then the human decides. Fallback when no
  subagent tool: fresh session or explicit checklist pass, never silent
  self-approval; say which fallback was used.
- **Writing brief:** make-sense checklist per event family and tier; officer
  characterisation; token substitution fitness; literal prose +
  documented/global/officer tokens (no master helper library); every line
  voice-led with allowed voices; filters (known only, after first voice tag,
  `(forcetannoy)` on own-FC ads, never `(allbusiness)`); no probability
  prefix; no `[example]`, no `UPDATEDB`; ASCII; canon as reality; tone/banned
  words; no duplicates; plot weaving (a plotted line clearly belongs to its
  plot, respects its tag scope, keeps running gags consistent, does not
  hijack the event; unplotted lines stay on-theme); good and bad examples.

## Skill dry-run evaluation (skill-creator)

- Draft the skill, then create 2-3 realistic prompts (new set with themes and
  plots; visitor-tier-focused set; top-up update) and run them in isolated
  temporary content roots with fresh-context subagent runs using the skill.
- Check triggering, workflow order (doctor/status/resume, interview phase
  order, rules persistence, preview gate before generation, write/validate,
  separate reviewer role, push gated on review), output quality and token/plot
  adherence. Record findings and fold fixes back into the skill.
- Workspace and outputs stay outside the repository (temporary directory);
  the human's fresh-context UAT in the real context repo is the final gate.

## Repo integration

- **New skill** `skills/edcopilot-fleet-carrier-chatter/` with the structure
  above.
- **Shared `generated/README.md` template:** all four skills ship the same
  new bytes: "all four skills" wording, new context mention
  (`context/fleet-carrier-events/`), new family row
  `EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt` (edcfc, fleet
  carrier events) -> `EDCoPilot.SpeechExtensions.Custom.txt`, `edcfc.py push`
  surgical-merge text, manual copy and user-token preservation notes.
- **Tests:**
  - new `tests/test_fleet_carrier_chatter/` hermetic suite: conftest/clean_env,
    config/paths, tags baseline (43 tags, shapes, allowed sets, officer
    globals), rules load/save/schema/defaults/validation/targets and rules CLI
    (scalars, lists, targets, themes, plots, balance errors), parser and
    attribution, every validation code and master-missing degradation, content
    reader, payload writer/render/REPLACE/newline/ASCII, surgical push
    (append, replace in place, remove target-0, conflict/duplicate refusals,
    preservation of edcsc/edcg/edcph/user lines, unchanged no-op, dirty tree,
    co-author validation, auto-commit off, non-git backup naming/collision,
    failed commit restore), status/doctor/CLI exit codes, skill structure
    (frontmatter, activation keywords, ten-section spine, reference links,
    command registration guard, identity neutrality), end-to-end flow;
  - update `tests/test_version_alignment.py` (add the skill, version 3.0.0)
    and `tests/test_assets/test_generated_readme.py` (four identical assets,
    new substrings, idempotence including edcfc write), and any other tests
    enumerating skills/templates;
  - `skills-ref validate skills/edcopilot-fleet-carrier-chatter` clean.
- **Docs/CI:** README.md Available skills entry with use-when bullets,
  requirements note and usage paragraph, skill structure tree; CONTRIBUTING.md
  layout (`context/fleet-carrier-events/`, `Fleet-Carrier-Events.txt`, four
  skills wording); docs/backlog.md record; `.github/workflows/ci.yml` smoke
  checks `python skills/edcopilot-fleet-carrier-chatter/scripts/edcfc.py
  version` and `--help`.
- **Sibling invariant:** edcg, edcph and edcsc behaviour byte-identical
  except the shared `generated/README.md` template bytes and shared test/doc
  updates.

## Delivery

- Worktree branch `feat/edcopilot-fleet-carrier-chatter` (already created at
  `C:\Users\Ian\.local\share\opencode\worktree\91bc86\edcopilot-fleet-carrier-chatter`);
  commits allowed; spec and plan committed there.
- Implement with TDD and staged review; run the full hermetic suite and
  `skills-ref validate`; run the skill dry-run.
- At the UAT pause: copy the finished skill folder into
  `F:\Users\Ian\Development\EDCoPilot-customization\CMDR-Skyrunner42-EDCoPilot-Customization-Context\.agents\skills\edcopilot-fleet-carrier-chatter\`
  as an uncommitted working-tree change (leave context rules/generated/
  `skills-lock.json` untouched; commit nothing there), and hand over with a
  short summary and a suggested fresh-context UAT prompt.
- Do not merge to `main` or push remotes before the human's UAT passes.
