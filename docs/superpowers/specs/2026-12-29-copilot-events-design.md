# EDCoPilot copilot events skill design

**Date:** 2026-12-29
**Status:** approved by the human through the 2026-12-29 interview;
builder decisions are marked as correctable
**Version target:** 3.2.0 (new standalone skill in the aligned 3.2.0 bundle)

## Intent and why

EDCoPilot's SpeechExtensions custom file (`EDCoPilot.SpeechExtensions.Custom.txt`)
carries the remaining event groups of the EDCoPilot wiki phrase lists page that
no existing skill owns: the ship AI's own event phrases across exploration,
mining, exobiology, Thargoid, trade, routing, hull/fuel/synthesis, reminders,
bounty/crime, on-foot combat, docking/starport, death, combat scans, powerplay,
body, friends and startup events, plus the master file's Edie-spoken extras
and the `@Event<sample>` in-game event tags.

Four skills exist today: `edcopilot-system-content` (edcg: system/station
greetings, broadcasts, station facts), `edcopilot-canned-phrases` (edcph:
`@Associate:` canned NPC phrases), `edcopilot-space-station-chatter` (edcsc:
station social/station/construction events + Space Chatter) and
`edcopilot-fleet-carrier-chatter` (edcfc: 43 fleet-carrier events). None
authors the ship AI's general event phrases.

The human wants a new skill, `edcopilot-copilot-events`, built around a
**personality**: a commander describes who their Edie (the ship AI, whose
spoken name comes from EDCoPilot Settings and the `<shipAIName>` token) is,
and the skill interviews them, writes event phrases that sound like that
personality, tags lines with EDCoPilot's phrase filters according to a
per-filter share plan, validates the content, runs an independent review,
writes a per-personality generated family file and surgically deploys it into
the shared live SpeechExtensions file. Multiple personality profiles can live
side by side in the content repository and be swapped in and out by
generating/writing/pushing a different profile. A filter/silence report
simulates EDCoPilot's Ship AI Personality settings and warns when a setting
would all-but-silence the commander's copilot.

The quality bar is the one the sibling skills established: every phrase must
**make sense**, fit its event and the personality, use its tokens naturally,
and follow the master's shape; a deterministic validator plus an independent
reviewer guard it.

## Goals

- Add a self-contained skill `skills/edcopilot-copilot-events/` with
  `SKILL.md`, `references/`, `assets/` and a stdlib-only Python CLI
  (`scripts/edcpe.py`, package `edcpe/`), Python 3.14+, Windows/EDCoPilot/git.
- Own the **333 Edie-spoken tags** audited below: 209 unique wiki tags from
  the 21 remaining phrase-list groups, 35 master-only Edie tags, and 90
  `@Event<SampleName>` tags (one shared with the master `@Event*` tags).
- Own content-repository state:
  - one **personality profile** per file under
    `context/copilot-events/profiles/<slug>.json`;
  - an active-profile pointer `context/copilot-events/active.txt`;
  - one generated family file per profile under
    `generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`;
  - refreshed shared `generated/README.md`;
  - two-line attribution comments naming
    `edcopilot-copilot-events@<version>`.
- Independent creative-direction rules per profile: free-form `personality`
  statements, `tone`, **themes** with a count/percent balance, a **filter
  plan** with per-filter count/percent share quotas, `target_total` (default
  5) and ordered `target_overrides` (a count of 0 excludes any tag or group,
  including the 90 `@Event*` tags), `replace_shipped`, `banned_words`,
  `lore_sources`, `canon_as_reality` and `language`.
- Filter model: ONLY the 21 wiki filters in the "Filters for refining @tag
  phrase selection" section; per-filter share quotas mechanically validated;
  a `filter-report` command that simulates every Ship AI Personality setting
  (All Business, Profanity, Innuendo, Tough Love, Sweetheart/flirt, Dislikes
  Mining, Alcohol Free, Vegan, crime attitude, commander/AI gender, xeno
  stance, home system) and warns when a state leaves 0 lines or <5% overall,
  or silences any tag.
- Token model: documented wiki global tokens, per-tag wiki event tokens, and
  the shipped master's observed event tokens (filtered: delivery/emote and
  user-defined helper tokens are forbidden, not allowed). `<STYLE:...>` and
  emote tokens are explicitly rejected (`delivery_token_forbidden`) until
  verified with the EDCoPilot developers (backlog item).
- Mirror the sibling loop: resume/doctor -> four-phase interview -> persist
  profile rules -> preview gate -> compose (top-up default, never trim; or
  full rewrite) -> write -> validate -> filter report -> independent review
  (max 3 rounds) -> review gate and surgical push (profile swap) ->
  commit/push both repos -> restart and test.
- Code reuse by copy/adapt from the `edcfc`/`edcsc` modules into the new
  skill's own package; skills stay self-contained (no cross-skill imports, no
  shared module, no build step).
- Tests: hermetic pytest suite mirroring the sibling suites, plus updated
  version-alignment, shared-template, README/CONTRIBUTING/backlog/CI coverage.
- Before human UAT, run a skill-creator-style dry run: realistic prompts in
  isolated temporary content roots with fresh-context subagents using the new
  skill, review the outcomes, fix gaps.

## Non-goals

- Station events/chatter (edcsc), fleet-carrier events (edcfc), system/station
  greetings/broadcasts/station facts (edcg), and canned NPC phrases/`@Associate:`
  overrides (edcph). Sibling skills' behaviour stays byte-identical except the
  shared `generated/README.md` template and shared test/doc updates.
- `@EDCoPilotPromotionAnnouncement`, `@ShipCorpList`,
  `@WelcomeStrongholdCarrierAllied`, `@StationDockedControlledByOwnFaction`
  (audited non-Edie; see the audit).
- `@SquadronCarrier*` and `@SquadonCarrierExitFireZone` (six voice-led
  carrier-crew chatter tags; backlog item for a separate decision/skill).
- `@CustomStationFarewell`, `@CustomStationLaunchResponse` (station/FC
  control launch responses and helper token) and `@CustomLinerReminder`
  (cruise-liner tannoy helper); these are not Edie speech (audit refinement).
- Friend-specific tags (`@FriendOnline<name>`, `@FriendOffline<name>`),
  date-specific tags (`...IfDateIsMM-DD`, including `@CustomValentinesComment`
  and `@CustomCoPilotStandByIfDateIs02-14`), and the `@ExoCommentOnBio-`
  prefix placeholder.
- User-defined tokens (`@RandomShipName`, all tag pools) for now; a later
  feature.
- Authoring against `<STYLE:...>` or emote tokens (`<LAUGH>`, `<SIGH>`,
  `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`, `<YAWN>`) - backlog item to verify
  with the EDCoPilot developers how they behave across speech providers.
- A manifest for this family (the two-line attribution comments are the
  provenance), per-tag replace overrides, `UPDATEDB`, or probability
  prefixes.
- Plots/running gags (the human chose personality + themes; no plots key).
- Merging the worktree branch to `main`, pushing to any remote, or committing
  anything in the human's context repository before UAT.

## Decided by the human (2026-12-29 interview)

- **Name:** `edcopilot-copilot-events` (launcher `edcpe.py`, family base
  `Copilot-Events`, context `context/copilot-events/`).
- **Non-Edie exclusions confirmed:** `@EDCoPilotPromotionAnnouncement`,
  `@ShipCorpList`, `@WelcomeStrongholdCarrierAllied`,
  `@StationDockedControlledByOwnFaction` are excluded from ownership and
  documented in an audit reference.
- **Scope additions:** add `@CustomCoPilotStandBy`, `@WhiteDwarfWarning`, the
  two master `@Event*` tags (`@EventFrameShiftDriveCharging`,
  `@EventFrameShiftDriveCooldownComplete`), the scan/warning bundle, the
  ship-control set, the misc Edie narrative set, the master spelling variants
  (`@MurderedNthTimeToday`, `@ExoNonCannonSpecies`,
  `@ExoNonCannonSpeciesNoEDMC`), and the 90 `@Event<SampleName>` tags from
  `EDCoPilot\sounds\User Samples`. Do NOT add `@Associate:` overrides,
  friend/date variants or `@SquadronCarrier*` (create a backlog item for
  squadron carriers).
- **`@Event*` question:** the only master `@Event` tags not in the wiki doc
  are the two above; the 90 user-sample events are `@Event<folder name>`.
- **Per-tag 0 override requirement:** the user may want to filter out some of
  the 90 `@Event*` tags, so any specified tag (or glob group) must be
  excludable by a target override of 0.
- **Filter set:** exactly the 21 wiki filters (no `forcetannoy`,
  `forceradio`, `ignore_if_economy`, `enjoysmining`).
- **Filter mix input:** per-filter share quotas (count or percent) in the
  profile rules; the interview maps "mostly all business, sometimes toughlove
  and profanity" to shares; lines may carry multiple filters.
- **Silence report:** per-setting + per-tag; warn when a setting state leaves
  0 lines or <5% overall, or silences any tag with a target > 0.
- **Tokens:** documented wiki tokens only (plus the master-observed event
  tokens the wiki omits or misspells); no `<STYLE:...>`/emote tokens now;
  add backlog items for them.
- **Content plan:** personality + themes (no plots).
- **Targets:** `target_total` 5 by default, with ordered overrides (0 excludes
  tags/groups).
- **Target cap (follow-up, user request):** the five short name/address/
  acknowledgement tags (`DefaultCommanderAddress`,
  `AdditionalCommanderAddressMale`, `AdditionalCommanderAddressFemale`,
  `AdditionalCommanderAddressNonGender`, `ConfirmedCommander`) default to a
  capped 2 lines when `target_total` is an integer greater than 2, because
  there is only so much to write for them. An explicit user override always
  wins uncapped, `target_total` 0 still excludes, and the rules file itself
  is unchanged (no seeded overrides; `target_total` stays 5). `rules targets`
  labels a capped tag `(default, cap 2)`.
- **Profiles:** one profile file per personality, one generated family file
  per profile, an active-profile pointer, `--profile <slug>` everywhere,
  `profile list/use/new`; push swaps this skill's live blocks.
- **Worktree:** all work happens on a worktree branch; commits allowed there.

## Decided by the builder (stated, correctable)

- **Audit refinement (2026-12-29):** the three master-only helper/control tags
  `@CustomStationFarewell`, `@CustomStationLaunchResponse` and
  `@CustomLinerReminder` are excluded as non-Edie speech (station/FC control
  launch responses and cruise-liner tannoy, referenced by carrier launch
  tokens and `@Associate` liner phrases respectively). The human's selected
  "misc Edie narrative" bundle included them; the exclusion follows the
  audit principle that remaining phrases must be spoken by the ship AI.
- **Owned-tag count:** 333 tags = 209 unique wiki tags + 35 master-only Edie
  tags + 90 `@Event<SampleName>` tags (one of the 90 is the same tag as one
  of the two master `@Event` tags). The pinned registry is generated from the
  wiki phrase list page (fetched 2026-12-29) and the shipped master
  (`C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt`, 2026-12-29
  snapshot), plus the 90 sample folder names in
  `C:\EDCoPilot\sounds\User Samples`.
- **Identity and paths:** launcher `scripts/edcpe.py`, package `edcpe/`,
  env prefix `EDCPE_*` with `EDCG_*` fallbacks (plus `EDCPE_PROFILE`),
  version `3.2.0`, family file `Copilot-Events-<slug>.txt`, skill
  `name: edcopilot-copilot-events`.
- **Single-family CLI:** top-level commands (no family subgroup), with a
  root-level `--profile <slug>` option: `doctor`,
  `profile new|list|use`, `rules show|set|list-set|target-add|target-remove|targets|theme-add|theme-edit|theme-remove|filter-add|filter-edit|filter-remove`,
  `status`, `content`, `validate [--live]`, `filter-report [--tag <tag>]`,
  `write --payload <file|->`, `push [--co-author <value>]`, `version`.
- **Profile resolution:** `--profile` flag > `EDCPE_PROFILE` > active pointer
  > the sole profile when exactly one exists; otherwise refuse with an
  `error:`/`fix:` pair. Slugs are 1-48 lowercase letters, digits and
  hyphens with no leading or trailing hyphen:
  `^[a-z0-9](?:[a-z0-9-]{0,46}[a-z0-9])?$`.
- **Rules JSON schema, key order and defaults** (below).
- **Filter quotas are mechanically validated** (unlike themes): `validate`
  and `write` check each planned filter's actual line count against its
  quota and reject unplanned filters.
- **Silence-report model:** each setting dimension is evaluated in isolation
  (other filter dimensions are treated as favourable); see the model below.
- **Attribution pair** identical in form to the siblings, naming
  `using edcopilot-copilot-events@<version>`. The profile slug is not part
  of the attribution; push selects owned tags by skill attribution.
- **Push:** surgical reconciliation scoped by this skill's attribution;
  pushing profile B replaces this skill's live blocks for all owned tags and
  removes attributed live blocks for owned tags absent from profile B (target
  0), so a profile swap is one push. Runtime commit subject
  `feat: deploy copilot events custom file`; backups under
  `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<ts>.txt`.
- **Commit subjects:** `feat: copilot events — <summary>` /
  `fix: copilot events — <summary>` for content-repository artifacts; runtime
  repository commit handled by push.
- **Skill dry-run** workspace lives in a temporary directory outside the
  repository; findings fold back into the skill, nothing from the workspace is
  committed.

## Owned-tags audit

The wiki phrase lists page has 25 event groups / 294 unique tags (after
expanding `@LimpetNag_1`..`@LimpetNag_8` and deduplicating
`@R2RAllDoneInSystem`). Existing skills own: edcsc 34 station/social/
construction tags, edcfc 43 fleet-carrier tags, edcg 4 system/station
suffix tags (`@SystemGreeting<~>`, `@SystemBroadcast<~>`,
`@StationGreeting<~>`, `@StationChatter<~>`). The remaining wiki surface is
21 groups / 209 unique Edie tags after excluding the four non-Edie wiki tags:

| Group | Edie tags owned |
|---|---|
| General and Startup Events | 7 |
| Startup & Shutdown Events | 6 |
| Trade & Market Events | 4 |
| Route & Plotting Events | 5 |
| Supercharging Events | 2 |
| Damage & Hull Warnings | 4 |
| Exploration Events | 12 |
| System Info Events | 3 (plus `@R2RAllDoneInSystem`, listed in Exploration) |
| Body events | 5 |
| Friends & Social Events | 4 |
| Mining Events | 16 |
| Exo-Biology & Species Scans | 38 |
| Thargoid Events | 13 |
| Fuel and Synthesis Events | 10 |
| Reminder Events | 21 (`@LimpetNag_1`..`_8` expanded) |
| Bounty & Crime Events | 12 |
| On-Foot Combat | 2 |
| Docking & Starport Events | 7 |
| Death Events | 5 |
| Combat & Pilot Scans | 16 |
| Powerplay Events | 17 |
| **Total unique wiki Edie tags** | **209** |

### Excluded non-Edie tags (audit reference table)

| Tag | Why excluded |
|---|---|
| `@EDCoPilotPromotionAnnouncement` | wiki: "EDCP does not read this out!" (display-only) |
| `@ShipCorpList` | token pool for NPC ship hailing, not speech |
| `@WelcomeStrongholdCarrierAllied` | voice-led `[<$strongholdStation>]` stronghold-carrier control greeting (NPC chatter) |
| `@StationDockedControlledByOwnFaction` | station-chatter placeholder (`[<stationname>]`), owned by no skill |
| `@CustomStationFarewell` | station/FC control launch-farewell helper token pool (used by `<CustomStationLaunchResponse>`) |
| `@CustomStationLaunchResponse` | "Control to Commander ..." station/FC control launch response (used in `@FleetCarrierOwnerLaunch`) |
| `@CustomLinerReminder` | cruise-liner tannoy reminders (used by `@TopOnePercent`/`@TodaysCruise` liner phrases) |
| `@SquadronCarrierWelcome`, `@SquadronCarrierDockingGranted`, `@SquadronCarrierMemberOnDeck`, `@SquadronCarrierWelcomeReturn`, `@SquadronCarrierLaunch`, `@SquadonCarrierExitFireZone` | voice-led squadron carrier crew chatter; backlog item for separate handling |
| `@Associate:*` and their tags | canned NPC phrase overrides (edcph's domain) |
| `@FriendOnline<name>`, `@FriendOffline<name>`, `...IfDateIsMM-DD`, `@CustomValentinesComment`, `@ExoCommentOnBio-` | friend/date variants and prefix placeholder: out of scope for now |
| user-defined token tags (`@RandomShipName`, tag pools, `@ShipCorpListAdditional`, ...) | user-defined tokens deferred |
| edcg/edcsc/edcfc owned tags | other skills' families |

### Master-only Edie tags included (35)

- Named: `@CustomCoPilotStandBy`, `@WhiteDwarfWarning`.
- In-game event tags: `@EventFrameShiftDriveCharging`,
  `@EventFrameShiftDriveCooldownComplete`.
- Scan/warning bundle: `@CustomWarning1`, `@CustomWarning2`,
  `@CustomScanNotification`, `@CustomScanAction`, `@CustomScanDetected`,
  `@CustomScanDetected2`.
- Ship-control set: `@BoardShipFromSRV`, `@BoardShipFromNomad`,
  `@JoinedTelepresenceSession`, `@LeftTelepresenceSession`,
  `@CrewmateLeftTelepresenceSession`, `@ConfirmScanForBios`,
  `@RecalledShipTouchedDown`.
- Misc Edie narrative: `@cc-initial`, `@cc-nogo`, `@cc-nowwhat`,
  `@CourseCancelled`, `@CustomDislikesMurderComment`,
  `@CustomAlreadyDiscoveredProfanity`, `@CustomGuidanceComputerLocked`,
  `@CustomInterceptorKillsPost`, `@CustomStronghold`,
  `@BookmarkedMissionSystem`, `@Crime_stationTamperingMinor`,
  `@RemainingNeutronWaypointsAndJumpsInRoute`,
  `@FSSTerraformable_AlsoLandableWithAtmo`,
  `@FSSTerraformableLandable_AlreadyDiscoveredComment`,
  `@ExoThirdSampleCompletedMultiSample`,
  `@ExoPartialScanCompletedDistanceNotKnownMultiSample`.
- Spelling variants: `@ExoNonCannonSpecies`, `@ExoNonCannonSpeciesNoEdMC`
  (sic: `@ExoNonCannonSpeciesNoEDMC`) alongside the wiki spelling
  `@ExoNonCanonnSpecies` / `@ExoNonCanonnSpeciesNoEDMC`; the wiki alias
  `@MurderedNthToday` maps to the master's actual tag
  `@MurderedNthTimeToday` (one owned tag, not two).

### User-sample event tags (90)

`@Event<SampleName>` for each of the 90 folder names in
`C:\EDCoPilot\sounds\User Samples` (2026-12-29 snapshot), e.g.
`@EventBattleStations`, `@EventDocked`, `@EventDockingRequested`,
`@EventLowFuel`, `@EventMassLocked`, `@EventShieldsOffline`,
`@EventStartJump`, `@EventDropAtStation - Coriolis` (tag names keep the
folder's spaces/hyphens). `@EventFrameShiftDriveCharging` is both a sample
event and the master's `@Event*` tag; `@EventFrameShiftDriveCooldownComplete`
has no matching folder (the sample is `FSDCooldownComplete`, so
`@EventFSDCooldownComplete` is owned too).

**Offline pinned source of truth:** the full registry literal (333 tags in
canonical order, `EVENT_GROUPS`, `WIKI_EVENT_TOKENS`, filtered
`SNAPSHOT_TOKENS`, `WIKI_GLOBAL_TOKENS`, `KNOWN_FILTERS`, `DELIVERY_TOKENS`
and the 90 sample tags), generated from the wiki phrase list page, the
2026-12-29 shipped master and the 90 `User Samples` folders, is carried
verbatim in the plan's Task 2. Implementation uses that literal and never
fetches the wiki at build or run time.

## Allowed tokens and filters

- **All owned tags are plain** (the ship AI speaks every line): no
  `[<voice>]` tags; a voice tag is `voice_shape`. Character-chatter
  `[<name>]` syntax is not used in this family.
- **Wiki global tokens (31, from the wiki tokens page):** `Commander`, `Nice`,
  `cmdrname`, `cmdraddress`, `myshipname`, `fuellevels`, `starsystem`,
  `randomstarsystem`, `stationname`, `fcCaptain`, `fcRefuel`, `fcRepair`,
  `fcRearm`, `fcCommodities`, `fcVoucherRedemption`, `fcExploration`,
  `fcShipyard`, `fcOutfitting`, `fcCarrierFuel`, `fcBlackMarket`,
  `fcVistaGenomics`, `fcPioneerSupplies`, `fcBartender`, `shipAIName`,
  `mycallsign`, `callsign`, `othercallsign`, `flightnum`, `shipCorporation`,
  `shipCorpShipType`, `localdestination`.
- **Per-tag wiki event tokens** come from the wiki phrase lists page's Event
  Tokens column (2026-12-29 snapshot), plus the scan gender tokens
  (`gf`, `gfi`, `gfh`, `gp`, `go`, `gfpast`, `g`, `glike`, `gneed`) on the
  five scan tags whose wiki text says "gender tokens (see below)"
  (`ScannedPilotWeHaveKilledBefore`, `ScannedPilotHasPreviouslyKilledUs`,
  `ScannedPilotWeHaveKilledBeforeAndHasPreviouslyKilledUs`,
  `ScannedWantedPilotComment`, `WeaponSpecificAggressionComment`).
- **Master-observed per-tag tokens** come from the 2026-12-29 master snapshot
  for owned tags, filtered to exclude:
  - delivery/emote tokens (`STYLE` forms never match the token regex;
    `LAUGH`, `SIGH`, `BREATH`, `CLEARTHROAT`, `COUGH`, `YAWN` are excluded);
  - user-defined helper token references (tokens whose name is a master tag
    name, e.g. `Custom*`, `CustomStationFarewell`, `PPP`, `Acknowledged`, and
    the undefined suppressors `none`/`none2`).
  Master observations are still unioned at runtime when the master file is
  present, with the same exclusions, so a master update does not false-flag;
  **allowed token set for a tag** = per-tag wiki tokens union filtered master
  snapshot tokens union live master observations (filtered) union wiki global
  tokens. Resolution is case-insensitive; an optional leading `$` is part of
  the token name.
- **Writing rule:** use literal prose plus the tag's documented wiki event
  tokens, the wiki global tokens, and - where the wiki is silent or the master
  shows the real spelling (`<$parmSignalType>`, `<$contentlevel>`,
  `<$hostCommander>`, `<$crewmate>`, `<pirateName>`, `<$waypointsRemaining>`,
  `<$jumpsremaining>`, `<$bookmarkCount>`, `<$systemOrSystems>`,
  `<$systemsOrSystems>`, ...) - the tag's master-observed event tokens. Note
  `$coreMaterial` is the real spelling only on `@MiningCoreDetected` and
  `@MiningCoreFoundFirstAttempt`; the other mining tags use the `$`-less
  `<coreMaterial>`. Never compose against user-defined/helper tokens
  (`<Custom...>`, `<LAUGH>`, etc.).
- **Delivery tokens forbidden:** any `<STYLE:...>` or emote token in a
  content line is `delivery_token_forbidden` (error). They are documented in
  the master but not on the wiki token page; backlog item to verify support
  across speech providers.
- **Filters allowed (exactly 21):** `allbusiness`, `profanity`,
  `dislikesmining`, `flirt`, `innuendo`, `alcohol`, `vegan`, `notranslate`,
  `crime_neutral`, `crime_dislike`, `crime_like`, `toughlove`, `CMDRisMale`,
  `CMDRisFemale`, `AIisMale`, `AIisFemale`, `XenoStance_Anti`,
  `XenoStance_Peace`, `XenoStance_Pro`, `homesystem`, `nothomesystem`.
  Anything else is `filter_unknown`. Filters lead the line, one or more in
  sequence, e.g. `(profanity)(innuendo)...`; a filter marker later in the
  line is `filter_position`. `(notranslate)` is allowed and counted but does
  not gate selection. `(allbusiness)` is allowed (unlike edcfc); when All
  Business mode is on, ONLY lines flagged `(allbusiness)` are selectable, and
  when it is off, allbusiness-flagged lines are not selectable.
- **Filter semantics / EDCoPilot setting bindings:**

  | Filter | Eligible when |
  |---|---|
  | `allbusiness` | All Business Mode ON (and when OFF, only non-allbusiness lines) |
  | `profanity` | Profanity Mode ON |
  | `dislikesmining` | Dislikes Mining ON |
  | `flirt` | Sweetheart Mode (Setting key `Flirt`) ON |
  | `innuendo` | Innuendo ON |
  | `alcohol` | Alcohol Free OFF |
  | `vegan` | Vegan OFF |
  | `toughlove` | Tough Love ON |
  | `crime_neutral` / `crime_dislike` / `crime_like` | Attitude to committing crimes = Neutral / Dislikes / Likes |
  | `CMDRisMale` / `CMDRisFemale` | Commander Gender = Male / Female |
  | `AIisMale` / `AIisFemale` | CoPilot Gender = Male / Female |
  | `XenoStance_Anti` / `_Peace` / `_Pro` | Stance on Xenos = Anti / Peace / Pro |
  | `homesystem` / `nothomesystem` | in the home system / not in the home system |
  | `notranslate` | non-gating (translation only); ignored by the silence report |

## Profile model and rules schema

Each personality profile is one JSON document at
`context/copilot-events/profiles/<slug>.json`, keys in this order:

```json
{
  "label": "Grumpy Drunk Sailor",
  "personality": [
    "Edie is a salty old spacer who treats the commander like an old shipmate.",
    "She is loyal, blunt and fond of a drink but never cruel without cause."
  ],
  "tone": [],
  "themes": [
    {
      "name": "exploration",
      "description": "Discovery, scanning, strange worlds and the lure of deep space.",
      "lore": "",
      "count": 20,
      "percent": null
    }
  ],
  "filters": [
    {"name": "allbusiness", "count": null, "percent": 60},
    {"name": "profanity", "count": null, "percent": 20},
    {"name": "alcohol", "count": null, "percent": 15}
  ],
  "target_total": 5,
  "target_overrides": [
    {"pattern": "Event*", "count": 0},
    {"pattern": "FSS*", "count": 5}
  ],
  "replace_shipped": false,
  "banned_words": [],
  "lore_sources": [],
  "canon_as_reality": true,
  "language": "English"
}
```

Defaults before configuration (`profile new`): `label: ""`,
`personality: []`, `tone: []`, `themes: []`, `filters: []`,
`target_total: 5`, `target_overrides: []`, `replace_shipped: false`,
`banned_words: []`, `lore_sources: []`, `canon_as_reality: true`,
`language: "English"`. Load errors (bad JSON, wrong types, corrupt state) are
refusals (`error:`/`fix:` naming the file); unknown keys are tolerated and
dropped on the next save (matching the siblings' legacy tolerance).

- **`label`:** string; display name; `""` falls back to the slug in prose.
- **`personality`:** list of non-empty strings describing Edie's character,
  style, relationship to the commander and quirks. Required non-empty in a
  configured plan (`rules` finding when empty). Edie's spoken name is not
  hardcoded: use the `<shipAIName>` token, which EDCoPilot fills from Settings
  - Ship AI Personality (CoPilot Name(s)); `<Commander>`/`<cmdraddress>`/
  `<cmdraddress>`-style settings tokens come from the same panel.
- **`tone`:** list of strings; optional style/limits guidance.
- **`themes`:** list of `{name, description, lore, count, percent}`; unique
  case-insensitive non-empty name, non-empty description, string lore, exactly
  one of count (int >= 0) or percent (number > 0 and <= 100); all themes use
  the same kind (all count or all percent); weight sum > 0; every phrase line
  belongs to one theme; balance allocates the plan's total phrase lines across
  themes (quota = floor(total * share) with largest-remainder distribution,
  summing exactly to total; same algorithm as edcfc).
- **`filters`:** list of `{name, count, percent}`; name canonical one of the
  21 filters (input case-insensitively normalized by `rules filter-add`),
  unique; exactly one of count (int >= 0) or percent (number > 0 and <= 100);
  count and percent entries may mix across filters. A filter not in the list
  has quota 0 and must not appear in content.
- **`target_total`:** integer >= 0 (default 5); the `target_total` fallback is
  capped at 2 for the five short name/address/acknowledgement tags.
- **`target_overrides`:** ordered list of `{pattern, count}`; pattern is a
  non-empty glob over owned tag names (case-insensitive `fnmatchcase`, both
  sides lowercased; a leading `@` is stripped from the pattern on input);
  first match wins; target 0 excludes the tag. Every owned tag must have an
  effective target when the plan is complete (`rules` finding aggregates
  missing tags).
- **`replace_shipped`:** bool; true writes `REPLACE` as the first content line
  of every block (global option for the whole profile).
- **`banned_words`**, **`lore_sources`:** lists of non-empty strings.
- **`canon_as_reality`:** bool (default true; same canon meta-term list as
  edcsc/edcfc).
- **`language`:** non-empty string (default `English`).

### Variation and sameness

- **Built-in 2-line cap and existing profiles:** the 2-line cap on the five
  short name/address/acknowledgement tags (`DefaultCommanderAddress`,
  `AdditionalCommanderAddressMale`, `AdditionalCommanderAddressFemale`,
  `AdditionalCommanderAddressNonGender`, `ConfirmedCommander`) is built in and
  applies to existing profiles too, not only new ones. An existing profile
  whose generated blocks already hold 5 lines for one of these tags needs an
  explicit override at 5 (e.g. `edcpe.py rules target-add ConfirmedCommander
  5`) to keep them, because top-up never trims; a user override always wins
  uncapped.
- **Advisory pre-generation warning:** `rules targets` warns on stderr
  (`warning:` lines, exit code still 0; warnings are never errors) when any tag
  requests more than 8 lines (`VARIATION_TARGET_WARNING = 8`) and either no
  filter register carries planned lines or there are fewer than 4 variation
  levers (`VARIATION_LEVERS_MIN = 4`: filter registers whose planned lines >
  0 + configured themes + personality statements). The warning names up to 5
  high-count tags and points at `edcpe.py rules target-add <pattern> <count>`.
  The Interview relays it and asks the commander to lower the named tags or add
  variation levers before generating.
- **Never pad:** each line for a tag must carry a distinct idea. If a tag
  cannot yield genuinely distinct lines with the profile's variation levers,
  the agent stops and raises the sameness gate instead of padding to the target.
- **First-round sameness audit:** round 1 of the independent review (a fresh
  set or a regenerated/rewritten set) begins with a per-tag sameness audit: for
  every tag block list the distinct idea behind each line and count them. A tag
  is samey when 2+ lines express the same idea in different words, share the
  same opening/sentence template, or could be swapped with another line without
  changing meaning. The reviewer reports `Sameness audit: all <N> tag blocks
  pass` or a `Tag | Lines | Distinct ideas | Verdict` table, and raises a
  finding per samey tag (Critical filler/padding, Important
  interchangeable/repetitive, Minor one mild repeat) whose Fix names one or
  both remedies: the suggested lower count (`reduce @Tag to <n> line(s) (rules
  target-add Tag <n>)`) and/or specific variation levers (personality
  statements, themes, tone, or filter quotas the commander accepts; never
  assume the commander wants swearing/filtering — the commander decides).
- **Human gate:** sameness findings on the first review pass are not silently
  rewritten to the same count and never padded. The human chooses at the
  sameness gate: (1) lower the affected tags' targets (`rules target-add
  <pattern> <count>`, then remove that tag's excess lines — the only
  human-approved trimming exception to top-up's never-trim rule), (2) add
  variation levers and regenerate/preview again, or (3) accept as-is; record
  the choice, then write/validate/re-review within the 3-round cap.

## Filter quotas and the silence report

- **Total phrase lines T** = sum of effective targets over all owned tags
  (target 0 excluded). A filter's **planned lines** = its `count`, or
  `floor(T * percent / 100)` for a percent entry. Multiple filters on one
  line count toward each filter's quota; unfiltered lines count toward none.
  Quotas may sum over 100% (overlap) and no balance remainder step is applied
  to filters.
- **`rules targets`** prints the per-tag target table and summary, the theme
  balance, and the filter balance (each planned filter, its quota and planned
  lines) or exits 1 with aggregated `error:`/`fix:` findings.
- **Mechanical filter validation:** `validate`/`write` count lines carrying
  each planned filter across the checked blocks; a mismatch is `filter_count`
  (message names the filter, actual and planned); a line carrying a known
  filter absent from the plan is `filter_unplanned`. Filter checks run in
  family mode and live mode (live checks this skill's attributed blocks).
- **`filter-report`** parses the selected profile's family file (same reader
  as `content`; missing/unparseable/attribution findings refuse with exit 1)
  and prints:
  - profile label, total lines and tag count, and filter usage (actual vs
    planned per filter);
  - an **isolated-dimension eligibility simulation** for every Ship AI
    Personality setting dimension. For each dimension, a line is eligible if
    it does not carry a filter of that dimension, or carries one that matches
    the state under test; all other filter dimensions are treated as
    favourable (satisfied) so each setting is measured independently. **The
    All Business dimension is the exception:** its two states use the wiki
    semantics rather than the generic absent-filter rule - `All Business ON`
    counts only lines carrying `(allbusiness)` (the unflagged lines are not
    selectable), and `All Business OFF` counts only lines not carrying
    `(allbusiness)`; other filter dimensions are still treated as favourable.
    Rows: All Business ON/OFF; Profanity ON/OFF; Dislikes Mining ON/OFF;
    Sweetheart Mode ON/OFF (`flirt`); Innuendo ON/OFF; Alcohol Free ON/OFF;
    Vegan ON/OFF; Tough Love ON/OFF; Crime attitude Neutral/Dislikes/Likes;
    Commander gender Male/Female/Non-specific; AI gender
    Male/Female/Non-specific; Xeno stance Anti/Peace/Pro; Home system
    in/not-in. `(notranslate)` is noted as non-gating and ignored.
  - **warnings** for every state where the eligible total is 0, or the
    eligible share is <5% of T, or any tag with content has 0 eligible lines
    (list the silenced tags). Warnings are printed in the report as
    `warning:` lines; the command exits 0 when it can compute the report
    (warnings never fail), 1 on invalid rules/missing/unparseable family.
  - `--tag <tag>` (tag name, leading `@` optional) prints the per-tag
    eligibility matrix for that tag across all setting states.
- **Human report gate:** the Process runs `filter-report` after `validate`
  and relays every warning to the commander (e.g. "turning Alcohol Free ON
  would silence all 420 lines / 84 tags"); the human decides whether to keep
  the plan, adjust filter quotas or regenerate. The validator never fails on
  silence (a drunk-sailor personality may intentionally rely on `alcohol`).

## File format, attribution and provenance

```text
<!-- Prompted-By: <commander>
<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-copilot-events@<version>
@<OwnedTag>
[(REPLACE)]
<line 1>
<line 2>
```

- Blocks are separated by exactly one blank line; the file ends with one
  trailing newline; the first line of a non-empty family file is the first
  attribution line (no file header, no `UPDATEDB`).
- The two attribution comment lines sit directly above `@<OwnedTag>` with no
  blank line between them and the tag. `Prompted-By:` records the commander;
  `Authored-By:` records tool, `<model>#<thinking_level>` (split at the last
  `#`), skill name and version. The pair is the provenance (no manifest).
- `REPLACE` appears as the first content line of every block only when the
  profile's `replace_shipped` is true; otherwise it must not appear.
- Each phrase is one line; `[example]`/`[\example]` is `example_wrapper`;
  `UPDATEDB` is forbidden (`updatedb_forbidden`); `{N}` probability prefixes
  are forbidden (`probability_forbidden`); voice tags are `voice_shape`.
- Live-block ownership: the two-line attribution pair naming
  `using edcopilot-copilot-events@<version>` directly above the `@Tag` line.
  `Prompted-By` does not affect ownership.
- Content lines are printable ASCII (0x20-0x7E); attribution comment lines
  may carry the 🤖 emoji. Output is UTF-8 without BOM; reads use `utf-8-sig`;
  the writer preserves the existing family file's dominant newline (a new
  file uses `os.linesep`); push preserves the live file's dominant newline.
- `content` parses the selected profile's family file back into blocks (`tag`,
  `lines` with `REPLACE` excluded, `provenance`), plus `profile`,
  `present`, `family_path` and per-tag `tags` counts; a missing family is
  `present: false` exit 0; attribution/parse findings refuse on stderr, exit
  1, no JSON.
- **Top-up provenance ruling:** the writer mirrors the sibling's mechanics
  (per-block provenance, else the top-level payload fallback; no comparison
  against the existing family file). The top-up rule is agent workflow
  guidance: a block carried over unchanged must carry its parsed provenance
  from `content` into the payload; a block whose content changed takes the
  current payload's provenance; missing/unparseable attribution is a refusal
  repaired by hand or resolved with a full rewrite; the top-level payload
  provenance is never used to stamp carried-over blocks the agent did not
  author.

## Commands and exit codes

Uniform exit codes: **0 success, 1 refused/findings, 2 usage error** (usage
message to stderr so stdout stays parseable). Run from the content root as
`python <skill-dir>/scripts/edcpe.py [--profile <slug>] <command>`.

| Command | Purpose | Exit codes |
|---|---|---|
| `edcpe.py doctor` | Environment/path checks: python 3.14+, content root writable, EDCoPilot root, custom files folder, runtime repo git/non-git, SpeechExtensions master (WARN missing), profiles (count/active; WARN none), selected profile rules (WARN none/invalid? FAIL corrupt with fix), generated (WARN missing), live (WARN missing); `OK`/`FAIL` lines plus bare `WARN`; any FAIL exits 1 | 0 all pass, 1 any FAIL |
| `edcpe.py profile list` | list profiles with active marker and label; prose lines; exit 0 even none | 0 |
| `edcpe.py profile new <slug> [--label <text>]` | create `profiles/<slug>.json` from default rules; refuses existing/invalid slug; sets active when no active pointer exists | 0, 1 refusal, 2 usage |
| `edcpe.py profile use <slug>` | set active profile pointer atomically; refuses invalid/missing profile | 0, 1 refusal, 2 usage |
| `edcpe.py rules show` | print the selected profile rules JSON in schema order (indent 2) | 0, 1 missing/corrupt profile |
| `edcpe.py rules set <key> <value>` | set scalar `label`, `target_total`, `replace_shipped`, `canon_as_reality`, `language`; other keys usage errors; atomic save; prints `edcpe: <key> = <json value>` | 0, 1 range/blank refusal, 2 type/unknown |
| `edcpe.py rules list-set <key> [<item> ...]` | replace `personality`, `tone`, `banned_words`, `lore_sources`; no items clears; blank items refused | 0, 1 refusal, 2 unknown key |
| `edcpe.py rules target-add <pattern> <count>` / `target-remove <pattern>` | append / remove first exact pattern override (leading `@` stripped); prints `edcpe: target override: <pattern> = <count>` | 0, 1 blank/negative/unknown, 2 non-integer |
| `edcpe.py rules targets` | per-tag target table + summary + theme balance + filter balance, or aggregated `error:`/`fix:` findings | 0 clean balanced plan, 1 incomplete/invalid |
| `edcpe.py rules theme-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>]` | add a theme | 0, 1 duplicate/blank/range, 2 usage |
| `edcpe.py rules theme-edit <name> [--description <text>] [--lore <text>] [--count <n> \| --percent <p>]` | edit in place (>=1 option) | 0, 1 unknown/blank/range, 2 usage |
| `edcpe.py rules theme-remove <name>` | remove by case-insensitive name | 0, 1 unknown |
| `edcpe.py rules filter-add <name> (--count <n> \| --percent <p>)` | add a filter quota (name matched case-insensitively to the 21, stored canonical) | 0, 1 duplicate/unknown/range, 2 usage |
| `edcpe.py rules filter-edit <name> (--count <n> \| --percent <p>)` | edit quota in place (`--count` clears percent, `--percent` clears count) | 0, 1 unknown/range, 2 usage |
| `edcpe.py rules filter-remove <name>` | remove quota by case-insensitive filter name | 0, 1 unknown |
| `edcpe.py status` | prose lines: content root, EDCoPilot root, profiles (count, active), rules (selected profile), generated, live | always 0 |
| `edcpe.py content` | one JSON document: `present`, `profile`, `family_path`, `blocks` (`tag`, `lines`, `provenance`), `tags` counts; missing = `present: false`; parse/attribution findings refuse stderr exit 1 no JSON | 0, 1, 2 |
| `edcpe.py validate [--live]` | validate selected profile's family file, or live attributed blocks (`--live`); findings `error:`/`warning:` stderr; exit 1 on any error; `--live` ignores other tags/lines and reports owned-tag foreign live blocks as `tag_conflict`, does not require owned tags absent from live | 0 clean (warnings ok), 1 error findings, 2 usage |
| `edcpe.py filter-report [--tag <tag>]` | isolated-dimension setting simulation over the selected profile's family file, per-filter usage, warnings, optional per-tag matrix; warnings exit 0, invalid/missing refuses exit 1 | 0, 1, 2 |
| `edcpe.py write --payload <file\|->` | validate complete tag-block payload against profile rules, render, validate rendered content, write the profile's family file atomically, refresh `generated/README.md`; invalid writes nothing; prints `edcpe: wrote <N> tag block(s), <M> phrase(s); file: <path>` | 0, 1 refusal, 2 usage |
| `edcpe.py push [--co-author <value>]` | re-validate family (any error or invalid/missing profile rules refuses before write/backup/commit), surgically reconcile the skill's owned blocks into the shared live file | 0, 1 refusal, 2 usage |
| `edcpe.py version` | prints `3.2.0` | 0 |

### Write payload

```json
{
  "blocks": [
    {
      "tag": "FSSEarthlikeWorldDiscovered",
      "lines": [
        "<Commander>, that is an Earth-like world. <$bodyShort>, our <$nth> today.",
        "(profanity)Another Earth-like. Not bad, <Commander>."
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

- The payload is the **complete content set** for the profile's family file;
  top-up is assembled by the agent from `content` output plus new lines.
- Each block: non-empty `tag` naming an owned tag, non-empty `lines` list of
  non-empty strings (blank-after-strip and embedded CR/LF rejected; lines
  starting with `<!--` or `@` rejected), optional per-block `provenance`;
  top-level `provenance` is the fallback. Every block needs effective
  provenance with non-empty `model` and `thinking_level`; `prompted_by`
  falls back to the content config's `[commander].name`, then `unknown`.
  Values normalise like the sibling writers.
- Writer rejects duplicate tag blocks, unknown tags, and blocks whose tag has
  effective target 0; missing blocks for positive targets are `count_tag`
  findings via content validation; invalid rules refuse before writing. Errors
  aggregate as `error:`/`fix:` pairs.
- `lines` are phrase lines only; the writer inserts `REPLACE` first when the
  profile's `replace_shipped` is true. Renders blocks in payload tag order,
  validates with the same validator as `validate`, writes the family file
  atomically (UTF-8 without BOM, preserving existing family dominant newline;
  new file uses `os.linesep`), and refreshes `generated/README.md`
  byte-identically.

### Validation codes

Findings print as `error:`/`warning:` lines on stderr; warnings never fail
(exit 0), any error fails (exit 1).

| Code | Level | Meaning |
|---|---|---|
| `rules` | error | configured profile rules have a problem |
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
| `voice_shape` | error | a plain line carries a `[<voice>]` tag (all tags are plain) |
| `filter_unknown` | error | filter marker not one of the 21 canonical filters |
| `filter_position` | error | filter marker after the start of the line / not in the leading filter chain |
| `filter_unplanned` | error | a known filter appears on a line but is not in the profile's filter plan |
| `filter_count` | error | actual line count carrying a planned filter differs from its planned lines |
| `delivery_token_forbidden` | error | a `<STYLE:...>` or emote token (`<LAUGH>`, `<SIGH>`, `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`, `<YAWN>`) appears |
| `probability_forbidden` | error | `{N}` prefix anywhere in this family, or malformed prefix |
| `token_unknown` | error / warning | token not in the tag's allowed set (warning when master missing) |
| `count_tag` | error | content line count for a tag differs from its effective target; block present for target 0; missing block for a positive target |
| `duplicate` | error | exact duplicate content line within a tag |
| `banned_word` | error | a configured banned word appears (whole-word, case-insensitive) |
| `canon_meta` | error | a canon meta-term appears while `canon_as_reality` is true |
| `ascii` | error | non-ASCII or control character in a content line |
| `master_missing` | warning | SpeechExtensions master file absent; token checks degrade to the baseline |

`validate --live` validates only blocks in the live file carrying this skill's
attribution (an owned-tag block without it is `tag_conflict`); it ignores
every other tag and line (edcsc station events, edcg, edcph, edcfc, user
content) and does not require owned tags absent from live to be present.

## Write, push, surgical merge, profile swap and runtime deploy

`push --co-author "<value>"` re-validates the selected profile's family file
first; any error finding (or invalid/missing profile rules) refuses before any
write, backup or commit. The live target is `<EDCoPilot root>/User custom
files/EDCoPilot.SpeechExtensions.Custom.txt`; its folder is the runtime
repository when a `.git` entry sits directly in it (no parent-directory
search).

**Surgical reconciliation** of the owned tags (same contract as the sibling
families, scoped by this skill's attribution):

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
  selected profile's family file (target 0) -> remove that block's owned
  region and collapse the blank separation at the removal site. This is how a
  profile swap removes blocks the previous personality had and the new one
  does not.
- Every other line - edcsc station-events blocks, edcg `System-Colonization`
  blocks, edcph `NPC-Phrases` blocks, edcfc fleet-carrier blocks, user header,
  user comments above the attribution pair, loose content lines after a blank
  line, user-defined tokens, foreign comments, blank lines outside the owned
  region - is preserved verbatim. Dominant newline preserved; output UTF-8
  without BOM; atomic writes (temp sibling + `os.replace`).
- Reconciled result equals current live bytes -> no-op (no write, no backup,
  no commit), exit 0:
  `edcpe: live copilot blocks already up to date (<N> block(s)); no backup or commit`.

**Profile swap:** profile A pushed, then profile B written and pushed: B's
blocks replace A's attributed blocks for every owned tag they share; A's
attributed blocks for owned tags absent from B are removed; the live file
ends holding only B's copilot-event blocks (plus other skills' and user
lines). The attribution stays `using edcopilot-copilot-events@<version>`; the
profile is identified by the family file path (`Copilot-Events-<slug>.txt`)
and the active pointer, not by the attribution. `status` compares live
attributed blocks with the selected profile's family rendering.

**Runtime repository** (live folder git-backed), same as siblings:

- Dirty runtime tree refuses before writing (`git status --porcelain
  --untracked-files=all` non-empty); push stages only the live file and never
  sweeps unrelated changes.
- With auto-commit on, `--co-author` is required and must be a single line
  with no CR/LF; its value is the trailer text after `Co-authored-by: `, e.g.
  `🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`.
- Live file written atomically and committed alone with subject
  `feat: deploy copilot events custom file`, a blank line, then
  `Co-authored-by: <value>`. No timestamped backup (git history is rollback).
- Failed stage/commit restores previous live bytes (or removes a newly created
  live file), unstages best-effort, and refuses.
- `EDCPE_AUTO_COMMIT` false/0/no/off writes without committing, leaving the
  runtime repository dirty for the agent to commit and push manually.

**Non-git runtime folder:** if the existing live file is non-empty, back up
its exact bytes to
`<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`
(UTC, same-second collision suffix `-1`, `-2`, ...), then write atomically;
missing/0-byte live is not backed up.

**Push output lines:**

- `edcpe: pushed <N> tag block(s); runtime commit: <short-sha>`
- `edcpe: pushed <N> tag block(s); auto-commit disabled: commit the live file in the runtime repository`
- `edcpe: pushed <N> tag block(s); backup: <path>`
- `edcpe: pushed <N> tag block(s); no previous live content to back up`
- `edcpe: live copilot blocks already up to date (<N> block(s)); no backup or commit`

**Top-up preconditions (never trim):** read `edcpe.py content` first; every
existing block's tag must have an effective target >= its existing line count,
and tags with target 0 must have no existing block. If existing content
exceeds a target or a target became 0, do not delete lines: stop and ask the
human to choose a full rewrite or adjusted rules targets, then continue.

## Environment, paths, status and doctor

| Variable | Resolution |
|---|---|
| `EDCPE_CONTENT_ROOT` | then `EDCG_CONTENT_DEFINITIONS_ROOT`, then the current working directory |
| `EDCPE_EDCOPILOT_ROOT` | then `EDCG_EDCOPILOT_ROOT`, then content config `edcopilot-customization-generator.toml` `[roots].edcopilot` (relative resolves against content root), then `C:/EDCoPilot` |
| `EDCPE_STATE_DIR` | then `<EDCoPilot root>/User custom files`; non-git backups live under `<state_dir>/backups` |
| `EDCPE_AUTO_COMMIT` | unset/blank -> true; `false`/`0`/`no`/`off` (case-insensitive, trimmed) -> false; anything else true |
| `EDCPE_PROFILE` | profile slug override; `--profile` flag wins; empty is absent |

Empty values are as good as absent. Never hardcode a personal path; no
machine-specific value in any file the skill writes. The content config's
`[commander].name` is the `prompted_by` fallback; a missing/corrupt/blank
config reads as absent.

| What | Path |
|---|---|
| profile rules | `<content root>/context/copilot-events/profiles/<slug>.json` |
| active profile pointer | `<content root>/context/copilot-events/active.txt` |
| generated family | `<content root>/generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt` |
| shared generated README | `<content root>/generated/README.md` |
| live SpeechExtensions custom file | `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt` |
| shipped SpeechExtensions master (read-only) | `<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt` |
| backups (non-git runtime folder only) | `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` |
| content config | `<content root>/edcopilot-customization-generator.toml` |

- `edcpe.py status` always exits 0 and prints prose lines: `content root`,
  `edcopilot root`, `profiles` (count and active slug, or `none`), `rules`
  (selected profile: `not configured` with defaults, `invalid` with first
  problem, or `configured` with tag/override/theme/filter counts and
  replace/supplement), `generated` (`missing`, `invalid` with first problem,
  or `<N> tag(s), <M> phrase(s)`), `live` (`missing`, `in sync with generated
  (<N> block(s))`, or `differs from generated`).
- `edcpe.py doctor` mirrors the edcfc doctor adapted to profiles: `python`
  (3.14+), `content root`, `edcopilot root`, `custom files folder`,
  `runtime repo` (OK git + auto-commit on/off, or WARN non-git backups),
  `speech extensions master` (WARN missing), `profiles` (OK count/active or
  WARN none), `rules` (WARN none, FAIL corrupt with fix hint), `generated`
  (WARN missing), `speech extensions live` (WARN missing); `OK`/`FAIL` exit 1
  on any FAIL, bare `WARN` never moves exit code.

## Interview, preview, filter report and review

- **Interview (four phases, one at a time, pre-filled from `profile list` /
  `rules show` and, for update mode, `content`; persisted as you go):**
  1. **Profile and update mode** - choose the personality profile
     (`profile list`, `profile use <slug>`, or `profile new <slug> --label
     <text>`); top-up (default, never trim) or full rewrite; supplement vs
     `REPLACE` (`rules set replace_shipped true|false`).
  2. **Personality and content plan** - describe Edie's personality
     (`rules list-set personality ...`; recommend 3-7 concrete statements:
     character, attitude to the commander, humour, verbal tics, what Edie
     never does); `label`; themes (`theme-add`/`theme-edit`/`theme-remove`;
     every line belongs to a theme); **filter mix** (`filter-add`/
     `filter-edit`/`filter-remove`; map "always/often/sometimes/rarely/never"
     to shares; e.g. "mostly all business, sometimes toughlove and profanity"
     -> allbusiness 60-80%, toughlove 10-20%, profanity 5-15%; "almost
     always profanity and innuendo" -> profanity 80-100%, innuendo 60-90%);
     `target_total` (recommend 5) and per-tag overrides (`target-add`/
     `target-remove`; 0 excludes a tag or glob group, e.g. `Event*` ->
     0 hides the 90 user-sample events; suggest group-level counts for rare
     groups); confirm the per-tag table, theme balance and filter balance
     with `rules targets`. Note that Edie's spoken name comes from EDCoPilot
     Settings via `<shipAIName>`; do not hardcode it.
  3. **Tone, language and lore rules** - `tone`, `language`, `banned_words`,
     `lore_sources`, `canon_as_reality` (default true), all persisted in this
     profile's rules file. Never invent lore facts; ask the human or check
     `references/lore-sources.md`. Mention that the commander's address and
     nicknames are EDCoPilot settings exposed through `<Commander>`,
     `<cmdraddress>`, `<cmdraddress>`-class tokens.
  4. **Preview** - 1-2 sample lines per major tag (the tags with the largest
     targets, at least one per event group with targets, every targeted tag
     when 12 or fewer get content), per major theme in line with the quotas
     from `rules targets`, and at least one sample for each planned filter
     with a quota > 0; explicit approval before full generation; accepted
     samples may be kept.
- **Preview gate:** no full generation until the human approves; take
  feedback, revise and re-show. Show the filter-mix samples so the commander
  approves e.g. the profanity/innuendo voice before the full set.
- **Filter report gate:** after `validate`, run `edcpe.py filter-report` and
  relay every `warning:` line and the settings that would all-but-silence the
  copilot. If a setting would silence it, ask whether to keep the mix, adjust
  the filter quotas, or regenerate; never hide a silence warning.
- **Independent review loop:** fresh-context reviewer (never the authoring
  session) with `assets/reviewer-prompt.md`; inputs: the profile rules file /
  `rules show` output, `rules targets` output (targets, theme quotas, filter
  balance), the `filter-report` output (silence warnings and setting
  eligibility), the generated `Copilot-Events-<slug>.txt`, `references/format.md`,
  `references/writing-brief.md`, `references/lore-sources.md`,
  `references/audit.md`. Checks mechanical compliance plus judgement: lines
  make sense in event context and in the personality voice, fit special tag
  shapes (address names, insults, adjective fragments, crime descriptions,
  event one-liners), lore accuracy, token fitness, no near-duplicates, theme
  balance, filter mix spread across tags (a mix per event where quotas allow,
  not all filtered lines bunched in one tag), tone, canon as reality.
  Findings carry severity Critical/Important/Minor, tag/line, issue, fix;
  verdict `Verdict: PASS` or `Verdict: CHANGES REQUIRED`. Fix
  Critical/Important, re-run write and validate, re-review; max 3 rounds,
  then the human decides. Fallback when no subagent tool: fresh session or
  explicit checklist pass, never silent self-approval; say which fallback was
  used.
- **Writing brief:** make-sense checklist per event group; personality voice
  guidance; token substitution fitness; documented tokens + master-observed
  event tokens (no delivery/helper tokens); filters: only the 21, leading
  chain, matching the profile's filter plan and quotas, multiple filters per
  line allowed, spread across tags; no voice tags; no `{N}`; no `[example]`,
  no `UPDATEDB`; ASCII; canon as reality; tone/banned words; no duplicates;
  theme pacing; good and bad examples; special-shape notes for
  `@DefaultCommanderAddress`/`@AdditionalCommanderAddress*` (names/addresses,
  not sentences), `@InsultsFor*`/`@InsultAdjectives` (insult nouns and
  adjective fragments), `@Crime_stationTamperingMinor` (a gerund crime
  description, not a sentence), `@PowerSalute_*`/`@PowerComment_*` (salutes
  and opinions about powers), `@Event*` (short event one-liners) and
  `@CustomStation*`/liner exclusions (not authored).

## Repo integration

- **New skill** `skills/edcopilot-copilot-events/`: `SKILL.md` with the
  eleven-section spine (Setup, Process, Resume rule, Interview, Preview gate,
  Filter report, Independent review, Write and push, Commit conventions,
  Human gates, References), under 500 lines; `references/format.md`,
  `workflow.md`, `interview.md`, `writing-brief.md`, `review.md`,
  `lore-sources.md`, `audit.md`; `assets/rules-example.json`,
  `reviewer-prompt.md`, `generated-readme.md`; `scripts/edcpe.py`,
  `scripts/edcpe/{__init__,cli}.py`,
  `common/{config,attribution}.py`, `state/{tags,rules,profiles}.py`,
  `validate/checks.py`, `write/{writer,runtime_git}.py`.
- **Shared `generated/README.md` template:** all five skills ship the same
  new bytes: "all five skills" wording, new context mention
  (`context/copilot-events/`), new family row
  `EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt` (edcpe,
  copilot events, one file per personality profile) ->
  `EDCoPilot.SpeechExtensions.Custom.txt`, `edcpe.py push` surgical-merge
  text, manual copy and user-token preservation notes, and profile-swap
  notes.
- **Versions:** bump all five skills to **3.2.0** (`SKILL.md`
  `metadata.version`, `__version__` constants, `edcg.content.custom_file.VERSION`)
  and update `tests/test_version_alignment.py`.
- **Tests:** new `tests/test_copilot_events/` hermetic suite mirroring the
  fleet-carrier suite: conftest/clean_env (EDCPE_* + EDCG_*), config/profile
  paths and resolution, tag registry (333 owned tags, exclusions absent,
  master-only additions, 90 event tags, 21 filters, token baseline),
  rules/profiles load/save/schema/defaults/validation/targets/themes/filters
  and rules/profile CLI, filter-report model and CLI, parser/attribution,
  every validation code and master-missing degradation, content reader,
  payload writer/render/REPLACE/newline/ASCII/profile family path, surgical
  push (append, replace in place, remove target-0, profile swap A->B,
  conflict/duplicate refusals, preservation of edcsc/edcg/edcph/edcfc/user
  lines, unchanged no-op, dirty tree, co-author validation, auto-commit off,
  non-git backup naming/collision, failed commit restore), status/doctor/CLI
  exit codes, skill structure (frontmatter, activation keywords, eleven-section
  spine, reference links, command registration guard, identity neutrality),
  references content, assets, and end-to-end flows. Update
  `tests/test_assets/test_generated_readme.py` (five identical assets, new
  substrings, idempotence including edcpe write), and any other tests
  enumerating skills/templates. `skills-ref validate
  skills/edcopilot-copilot-events` clean.
- **Docs/CI:** README.md Available skills entry with use-when bullets,
  requirements note and usage paragraph, skill structure tree; CONTRIBUTING.md
  layout (`context/copilot-events/`, `Copilot-Events-<profile>.txt`, five
  skills wording); docs/backlog.md record of the new skill plus **new backlog
  items**: (a) `@SquadronCarrier*` / `@SquadonCarrierExitFireZone` handling
  separately from edcfc/edcpe, (b) STYLE/emote delivery tokens
  (`<STYLE:...>`, `<LAUGH>`, `<SIGH>`, `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`,
  `<YAWN>`) after verifying with the EDCoPilot developers how they behave
  across speech providers; `.github/workflows/ci.yml` smoke checks
  `python skills/edcopilot-copilot-events/scripts/edcpe.py version`,
  `--help`, and `profile --help`.
- **Sibling invariant:** edcg, edcph, edcsc and edcfc behaviour byte-identical
  except the shared `generated/README.md` template bytes, version strings and
  shared test/doc updates.

## Skill dry-run evaluation (skill-creator)

- Draft the skill, then create 2-3 realistic prompts (e.g. "a copilot that is
  mostly all business but sometimes uses tough love and profanity", "a drunk
  sailor copilot that almost always uses profanity and innuendo", a top-up
  update of an existing profile) and run them in isolated temporary content
  roots with fresh-context subagent runs using the skill.
- Check triggering, workflow order (doctor/status/resume, interview phase
  order, rules persistence, preview gate before generation, write/validate,
  filter-report warnings relayed, separate reviewer role, push gated on
  review), output quality and token/filter/theme adherence. Record findings
  and fold fixes back into the skill.
- Workspace and outputs stay outside the repository (temporary directory); the
  human's fresh-context UAT in the real context repo is the final gate.

## Delivery

- Worktree branch `feat/edcopilot-copilot-events` at
  `C:\Users\Ian\.local\share\opencode\worktree\91bc86\edcopilot-copilot-events`;
  commits allowed there; spec and plan committed there.
- Implement with TDD and staged review; run the full hermetic suite and
  `skills-ref validate`; run the skill dry-run.
- Do not merge to `main` or push remotes before the human's UAT passes; hand
  over with a short summary of rulings and a suggested fresh-context UAT
  prompt. Do not copy into the human's context repository unless asked.
