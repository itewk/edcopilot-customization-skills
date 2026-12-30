# Owned-tag audit

This skill owns **333 Edie-spoken tags** in EDCoPilot's shared
SpeechExtensions custom file: **209** unique wiki tags from the 21 remaining
phrase-list groups, **35** master-only Edie tags, and **90**
`@Event<SampleName>` tags from EDCoPilot's `User Samples` folder (one sample
tag, `@EventFrameShiftDriveCharging`, is also one of the 35 master-only Edie
tags, so the three lists total 333 unique owned tags: 209 + 35 + 90 - 1 =
333).

The registry is pinned offline from three snapshots, all read **2026-12-29**:
the EDCoPilot wiki phrase lists page, the shipped master
`C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt`, and the 90 folder names
in `C:\EDCoPilot\sounds\User Samples`. Nothing is fetched at build or run
time. The format and validation contract are in [`format.md`](format.md); the
operations reference is [`workflow.md`](workflow.md); writing guidance is
[`writing-brief.md`](writing-brief.md).

## Coverage: 21 wiki groups, 209 unique wiki tags

The wiki phrase lists page has 25 event groups / 294 unique tags (after
expanding `@LimpetNag_1`..`@LimpetNag_8` and deduplicating
`@R2RAllDoneInSystem`). The other four skills own 34 station/social/
construction tags, 43 fleet-carrier tags and 4 system/station suffix tags
(`@SystemGreeting<~>`, `@SystemBroadcast<~>`, `@StationGreeting<~>`,
`@StationChatter<~>`). The remaining wiki surface is 21 groups / 209 unique
Edie tags after excluding the four non-Edie wiki tags:

| Group | Edie tags owned |
|---|---|
| General and Startup Events | 7 |
| Startup & Shutdown Events | 6 |
| Trade & Market Events | 4 |
| Route & Plotting Events | 5 |
| Supercharging Events | 2 |
| Damage & Hull Warnings | 4 |
| Exploration Events | 12 |
| System Info Events | 3 |
| Body events | 5 |
| Friends & Social Events | 4 |
| Mining Events | 16 |
| Exo-Biology & Species Scans | 38 |
| Thargoid Events | 13 |
| Fuel and Synthesis Events | 10 |
| Reminder Events | 21 |
| Bounty & Crime Events | 12 |
| On-Foot Combat | 2 |
| Docking & Starport Events | 7 |
| Death Events | 5 |
| Combat & Pilot Scans | 16 |
| Powerplay Events | 17 |
| **Total unique wiki Edie tags** | **209** |

Notes:

- `@R2RAllDoneInSystem` is listed in Exploration Events (the System Info
  Events page mentions it too; it is one owned tag, not two).
- Reminder Events expands `@LimpetNag_1` through `@LimpetNag_8`.
- The five combat-scan tags whose wiki text says "gender tokens (see below)"
  allow the scan gender tokens (`gf`, `gfi`, `gfh`, `gp`, `go`, `gfpast`,
  `g`, `glike`, `gneed`) in addition to their listed event tokens.

## Excluded non-Edie tags

The audit principle is that the remaining phrases must be spoken by the ship
AI (Edie). These tags are excluded from ownership:

### Excluded wiki tags (4)

| Tag | Why excluded |
|---|---|
| `@EDCoPilotPromotionAnnouncement` | wiki: "EDCP does not read this out!" (display-only) |
| `@ShipCorpList` | token pool for NPC ship hailing, not speech |
| `@WelcomeStrongholdCarrierAllied` | voice-led `[<$strongholdStation>]` stronghold-carrier control greeting (NPC chatter) |
| `@StationDockedControlledByOwnFaction` | station-chatter placeholder (`[<stationname>]`), owned by no skill |

### Excluded master-only control/liner tags (3)

The human's selected "misc Edie narrative" bundle included these three, but
they are not Edie speech (audit refinement, 2026-12-29):

| Tag | Why excluded |
|---|---|
| `@CustomStationFarewell` | station/FC control launch-farewell helper token pool (used by `<CustomStationLaunchResponse>`) |
| `@CustomStationLaunchResponse` | "Control to Commander ..." station/FC control launch response (used in `@FleetCarrierOwnerLaunch`) |
| `@CustomLinerReminder` | cruise-liner tannoy reminders (used by `@TopOnePercent`/`@TodaysCruise` liner phrases) |

### Squadron carrier tags (6): backlog item

These six voice-led squadron-carrier crew chatter tags are excluded from this
skill and recorded as a **backlog item** for separate handling (they are not
fleet-carrier owner/visitor events either):

- `@SquadronCarrierWelcome`
- `@SquadronCarrierDockingGranted`
- `@SquadronCarrierMemberOnDeck`
- `@SquadronCarrierWelcomeReturn`
- `@SquadronCarrierLaunch`
- `@SquadonCarrierExitFireZone` (sic: the master spells it without the second
  `r`)

## Included master-only Edie tags (35)

These 35 tags exist in the shipped master
(`C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt`, 2026-12-29 snapshot)
but not in the wiki phrase lists page (or only under another spelling).

### Named (2)

- `@CustomCoPilotStandBy`
- `@WhiteDwarfWarning`

### In-game event tags (2)

- `@EventFrameShiftDriveCharging` (also one of the 90 user-sample events)
- `@EventFrameShiftDriveCooldownComplete`

### Scan and warning bundle (6)

- `@CustomWarning1`
- `@CustomWarning2`
- `@CustomScanNotification`
- `@CustomScanAction`
- `@CustomScanDetected`
- `@CustomScanDetected2`

### Ship-control set (7)

- `@BoardShipFromSRV`
- `@BoardShipFromNomad`
- `@JoinedTelepresenceSession`
- `@LeftTelepresenceSession`
- `@CrewmateLeftTelepresenceSession`
- `@ConfirmScanForBios`
- `@RecalledShipTouchedDown`

### Misc Edie narrative (16)

- `@cc-initial`
- `@cc-nogo`
- `@cc-nowwhat`
- `@CourseCancelled`
- `@CustomDislikesMurderComment`
- `@CustomAlreadyDiscoveredProfanity`
- `@CustomGuidanceComputerLocked`
- `@CustomInterceptorKillsPost`
- `@CustomStronghold`
- `@BookmarkedMissionSystem`
- `@Crime_stationTamperingMinor`
- `@RemainingNeutronWaypointsAndJumpsInRoute`
- `@FSSTerraformable_AlsoLandableWithAtmo`
- `@FSSTerraformableLandable_AlreadyDiscoveredComment`
- `@ExoThirdSampleCompletedMultiSample`
- `@ExoPartialScanCompletedDistanceNotKnownMultiSample`

### Spelling variants and aliases (2 + notes)

- `@ExoNonCannonSpecies` and `@ExoNonCannonSpeciesNoEDMC` (sic:
  `@ExoNonCannonSpeciesNoEDMC`) are owned alongside the wiki spellings
  `@ExoNonCanonnSpecies` and `@ExoNonCanonnSpeciesNoEDMC`: both the `Canonn`
  and `Cannon` spellings are owned as separate tags.
- The wiki alias `@MurderedNthToday` maps to the master's actual tag
  `@MurderedNthTimeToday`: one owned tag, not two (the alias is not owned
  separately).
- `@FSSSignalCountAnnouncement` is wiki-only (it is not in the master
  snapshot) and remains owned.

## User-sample event tags (90)

`@Event<SampleName>` exists for each of the **90** folder names in
`C:\EDCoPilot\sounds\User Samples` (2026-12-29 snapshot), for example
`@EventBattleStations`, `@EventDocked`, `@EventDockingRequested`,
`@EventLowFuel`, `@EventMassLocked`, `@EventShieldsOffline`,
`@EventStartJump` and (last) `@EventWanted`.

- Tag names keep the folder's **spaces** and **hyphens**, e.g.
  `@EventDropAtStation - Coriolis` and
  `@EventHullDamage_now_less_than_40_percent`.
- `@EventFrameShiftDriveCharging` is both a user-sample event and the
  master's `@Event*` tag: one **shared** owned tag, not two.
- The sample `FSDCooldownComplete` folder yields `@EventFSDCooldownComplete`,
  while the master's `@Event*` tag is
  `@EventFrameShiftDriveCooldownComplete` (no matching folder): both are
  owned.
- Any `@Event*` tag or glob group (for example `Event*`) can be excluded with
  a `target_overrides` entry whose count is 0 (`edcpe.py rules target-add
  "Event*" 0`).

## Out of scope

These surfaces are **out of scope** for this skill:

- `@Associate:` overrides and their tags (canned NPC phrase overrides, owned
  by another skill).
- Friend and date variants: `@FriendOnline<name>`, `@FriendOffline<name>`,
  the `...IfDateIsMM-DD` date tags, `@CustomValentinesComment` and
  `@CustomCoPilotStandByIfDateIs02-14`, plus the `@ExoCommentOnBio-` prefix
  placeholder.
- User-defined tokens (`@RandomShipName`, tag pools, `@ShipCorpListAdditional`
  and the like): deferred; no user-defined tokens are authored.
- The six `@SquadronCarrier*` / `@SquadonCarrierExitFireZone` tags (backlog).
- The other skills' families: station events and station chatter, system
  content, canned phrases and fleet-carrier events.
- `@CustomStationFarewell`, `@CustomStationLaunchResponse` and
  `@CustomLinerReminder` (excluded above as not Edie speech).

## Snapshot dates

All pinned source data was read on **2026-12-29**:

- the EDCoPilot wiki phrase list page (2026-12-29 snapshot): the 209 unique
  wiki Edie tags, the 21 wiki filters, the 31 wiki global tokens and the
  per-tag event tokens;
- the shipped master
  `C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt` (2026-12-29
  snapshot): the 35 master-only Edie tags and the filtered master-observed
  event tokens;
- the 90 folder names in `C:\EDCoPilot\sounds\User Samples` (2026-12-29
  snapshot): the `@Event<SampleName>` tags.
