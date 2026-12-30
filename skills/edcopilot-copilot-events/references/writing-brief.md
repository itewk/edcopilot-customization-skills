# Writing brief: copilot events that make sense

The quality bar is that every copilot-events line **makes sense**: it fits its
event, sounds in the voice of the profile's personality (Edie, the ship AI),
uses its tokens naturally and follows the format's plain shape. Mechanical
checks cannot prove that, so the judgement check is the "make sense" checklist
below plus the independent review ([`review.md`](review.md)). Format rules are
in [`format.md`](format.md); where facts may come from is in
[`lore-sources.md`](lore-sources.md); the workflow is in
[`workflow.md`](workflow.md), and the owned-tag audit is
[`audit.md`](audit.md).

## Personality voice

Edie is one character across every tag of a profile. Read the profile's
`personality` and `tone` statements before writing and keep the same voice:
the same attitude to the commander, the same humour, the same verbal tics and
the same limits (what Edie never says or does). Every line must sound in
character — if it could be spoken by any generic ship computer, it fails.

- Edie's spoken name is `<shipAIName>` (from EDCoPilot Settings - Ship AI
  Personality); never hardcode a name in a line or in `personality`.
- The commander is addressed with `<Commander>`, `<cmdraddress>` or
  `<cmdrname>` (from the same settings panel), not a hardcoded name.
- A personality may be colourful (a grumpy sailor, a sweetheart, a deadpan
  professional); the `personality` and `tone` statements and the filter plan
  are the contract. Respect every configured banned word.

## The "make sense" checklist

Read every tag block against every item before it leaves your hands.

1. **Each line fits its event.** A line that could be pasted into any other
   tag fails this item. Use the event-group checklist below to check each
   group:

   - **General and Startup Events** (`@DefaultCommanderAddress`,
     `@AdditionalCommanderAddress*`, `@ConfirmedCommander`,
     `@BadSelectionNumber`, `@TimePenaltyAdded`): names/addresses for the
     commander-address tags (not sentences); confirmation and selection
     remarks for the rest.
   - **Startup & Shutdown Events** (`@CoPilotStarting`,
     `@AllSystemsReady`, `@AfterAllSystemsOperational`, `@RestartingUI`,
     `@BeenAwayAwhile`, `@StartingFactionCheck`, `@CustomCoPilotStandBy`):
     Edie coming online, systems ready, returning after a break, a standby
     remark.
   - **Trade & Market Events** (`@TradeMarketHasChanged`,
     `@TradeMaximisingProfit`, `@TradeAllCommoditiesOK`,
     `@CantBuyMineralFromStations`): market changes, profit routing, trade
     status and station buying limits.
   - **Route & Plotting Events** (`@SystemIsOneJumpAway`,
     `@RemainingLightYearsInRoute`, `@RemainingJumpsInRoute`,
     `@JumpingToNewSystem`, `@AnnounceTargetSystemReached`): route progress,
     jump counts, arrival at the target system.
   - **Supercharging Events** (`@WhiteDwarfSupercharge`,
     `@NeutronSupercharge`, `@WhiteDwarfWarning`): jet-cone boosts and the
     white-dwarf warning.
   - **Damage & Hull Warnings** (`@BadSRVHull`, `@BadShipHull`,
     `@ParkedShipUnderAttack`, `@HelpParkedShip`): hull damage and a parked
     ship in trouble.
   - **Exploration Events** (the `@FSS*` tags, `@R2RAllDoneInSystem`,
     `@FSSTerraformable*`, `@HighGradeEmissionsCandidate`): discoveries,
     already-discovered remarks, terraformable and landable worlds, signal
     counts, Road to Riches completion.
   - **System Info Events** (`@HighGradeEmissionsCandidate`,
     `@SystemDiscovery`, `@ReachedHomeSystem`): system-level information and
     arriving home.
   - **Body events** (`@ApproachingBody`, `@ApproachingBodyDetails`,
     `@ExtremeHighGravityAlert`, `@HighGravityAlert`, `@NthTouchDown`):
     approaching a body, its details, gravity alerts and touch-downs.
   - **Friends & Social Events** (`@FriendOnline`, `@FriendOffline`,
     `@FriendRequest`, `@WingInviteReceived`): a friend coming online or
     going offline, a request, a wing invite.
   - **Mining Events** (core and hotspot mining tags, prospector reports,
     depleted asteroids, `@AcceptedMiningMission`): core found, hotspot
     search, prospector results, mission accepted.
   - **Exo-Biology & Species Scans** (`@Exo*`, `@SoldExoSample`): species
     found, codex entries, sample collection progress, remaining scans,
     selling samples and species comments.
   - **Thargoid Events** (`@Thargoid*`, `@InterceptorKill`,
     `@TitanAttackProgress`, `@TitanMeltdownImminent`, `@TitanDestroyed`):
     Thargoid warnings, interdictions, kills and Titan progress.
   - **Fuel and Synthesis Events** (`@VeryLowFuelWarning`,
     `@LowFuelWarning`, the `@Synthesis_*` tags): fuel warnings and synthesis
     of ammo, fuel, FSD, life support, limpets, heat sinks and chaff.
   - **Reminder Events** (`@CrewReminder_*`, `@LimpetReminder_*`,
     `@LimpetAndCrewReminder_*`, `@LimpetNag_1`..`_8`,
     `@OneMoreLimpetNeeded`, `@QtyMoreLimpetsNeeded`, `@TooManyLimpets`,
     `@FighterStillOutThere`): docking and undocking reminders, limpet counts
     and a fighter still out.
   - **Bounty & Crime Events** (`@ToldOffForIncurringBounty`,
     `@InformedAboutIncurringBounty`, `@WantedInSystem`, `@HostileInSystem`,
     `@IllegalCargoInSystem`, `@WarrantInSystem`, `@Murdered*`): warrants,
     hostile or wanted status, illegal cargo, bounty and murder remarks.
   - **On-Foot Combat** (`@OnFootMurder`, `@OnFootKillBond`): on-foot kills
     and bonds.
   - **Docking & Starport Events** (`@DockingCancelledRepeatedly`,
     `@AutomatedDocking`, `@LandingPadDirection`, `@FacilitySystemReminder`,
     `@FacilitySystemCommodityReminder`, `@ExternalLandingPadAnnounce`,
     `@StarportPostPadComment`): docking requests, pad directions, on-pad
     remarks and facility reminders.
   - **Death Events** (`@DiedInShipOrSRV-InitialComment`,
     `@DiedInShip-FollowUpOrdinalComment`, `@DiedInSRV-FollowUpComment`,
     `@DiedOnFoot-InitialComment`, `@DiedOnFoot-FollowUpOrdinalComment`):
     the first death remark and ordinal follow-ups, in ship, SRV or on foot.
   - **Combat & Pilot Scans** (`@PirateScanDetected*`,
     `@ScannedPilot*`, `@ScannedWantedPilotComment`, `@InsultsFor*`,
     `@InsultAdjectives`, `@WeaponSpecificAggressionComment`,
     `@OwnShipScanned`, `@HateFerDeLances`, `@SmokeMeAClipper`,
     `@KillTheType10`): scans, wanted or previously encountered pilots,
     insults, aggression comments and combat quips.
   - **Powerplay Events** (`@EnemyStronghold`, `@PledgedStronghold`,
     `@PowerComment_*`, `@PowerSalute_*`, `@PowerSaluteFeleciaWinters`):
     stronghold status, salutes to a Power and opinions about a Power.
   - **In-game event and user-sample events** (`@Event*`, including the 90
     `@Event<SampleName>` tags): short event one-liners reacting to the event
     the tag names (docked, docking requested, low fuel, mass locked, start
     jump, and so on).
   - **Master-only extras** (`@Custom*`, `@cc-*`, `@BoardShipFromSRV`,
     `@JoinedTelepresenceSession`, `@Crime_stationTamperingMinor`,
     `@BookmarkedMissionSystem` and the other master-only tags): treat each
     by its name and its documented tokens; `@Crime_stationTamperingMinor`
     is a gerund crime description, not a sentence.

2. **Plain lines, no voice tags.** All 333 tags are plain: the ship AI speaks
   every line. Never write a `[<voice>]` tag (`voice_shape`). Character
   chatter syntax is not used in this family.

3. **Special tag shapes.** Several tags are not full sentences; match the
   shape the tag name and the master imply:

   - `@DefaultCommanderAddress` and `@AdditionalCommanderAddress*` hold
     **names/addresses** for the commander (for example a callsign-like
     address or nickname), not sentences. Together with `@ConfirmedCommander`
     these are the five short name/address/acknowledgement tags with a
     built-in default target cap of 2 lines (there is only so much to write
     for them). The cap is built in for existing profiles too, so an existing
     profile whose generated blocks already hold 5 lines for one of these tags
     needs an explicit override at 5 (e.g. `edcpe.py rules target-add
     ConfirmedCommander 5`) to keep them, because top-up never trims. A user
     override always wins uncapped.
   - `@InsultsForMaleNPC`, `@InsultsForFemaleNPC`, `@InsultsForNonGenderNPC`
     and `@InsultAdjectives` hold insult nouns and **adjective fragments**
     that slot into a sentence, not complete sentences.
   - `@Crime_stationTamperingMinor` is a **gerund** crime description (for
     example "tampering with station systems"), not a sentence.
   - `@PowerSalute_*` (and `@PowerSaluteFeleciaWinters`) and
     `@PowerComment_*` are salutes and opinions about the named Power, in
     character.
   - `@Event*` tags are short event **one-liners** reacting to the named
     event; the 90 user-sample tags include spaced names such as
     `@EventDropAtStation - Coriolis`, whose tag line keeps the spaces and
     hyphens exactly.

4. **Token substitution fitness.** Read every line aloud with plausible
   values: substitute real-ish commanders, station names, star systems, body
   names, species names, Power names and counts, and the sentence must still
   read naturally. No doubled nouns ("the `<stationname>` station"), no token
   in a grammatical slot it does not fit, no literal where a token belongs,
   no invented token. `$bodyShort` and `bodyName` are distinct tokens; a
   leading `$` is part of the token name.

5. **Documented and master-observed event tokens only.** Use literal prose
   plus the tag's documented wiki event tokens, the wiki global tokens and,
   where the wiki is silent or the master shows the real spelling, the tag's
   master-observed event tokens. Never compose against user-defined/helper
   tokens (`<Custom...>`, and the like), and never use a delivery/emote
   token: `<STYLE:...>` and `<LAUGH>`, `<SIGH>`, `<BREATH>`, `<CLEARTHROAT>`,
   `<COUGH>`, `<YAWN>` are forbidden (`delivery_token_forbidden`). Helper
   tokens observed in the master are permitted by the validator but are not
   authored against.

6. **Filters: the 21, leading chain, plan and quotas.** Use only the 21 wiki
   filters. Every filter marker is in the contiguous leading filter chain at
   the start of the line (`(profanity)(innuendo)...`), never later
   (`filter_position`). Only filters in the profile's filter plan may appear
   (`filter_unplanned`), and the lines carrying each planned filter must match
   its quota (`filter_count`). A line may carry several filters; quotas may
   overlap. `(allbusiness)` follows All Business Mode: only flagged lines play
   when it is ON, and only unflagged lines play when it is OFF.

7. **Filter mix spread across tags.** Where the quotas allow, spread the
   planned filter mix across the event tags: each event should carry a mix
   of the planned filters rather than bunching all filtered lines in one tag.
   Do not put every `(profanity)` line in the same tag, and do not leave a
   heavily used tag without any filter when the plan expects shared colour.
   The filter report shows actual vs planned counts; the reviewer checks the
   spread.

8. **Theme pacing.** Plan the lines per theme to the per-theme phrase quotas
   printed by `edcpe.py rules targets`; a zero-quota theme gets none, and
   every line still belongs to a theme. The file format has no mechanical
   theme field, so `edcpe.py validate` does not check theme quotas — the
   independent reviewer checks theme balance.

9. **No duplicates.** No duplicate phrase lines within a tag (the validator
   catches exact duplicates; near-duplicates and repeated jokes are a review
   finding). Vary premises, openings and cadence across tags too.

10. **ASCII.** Every content line is printable ASCII (0x20-0x7E): plain
    apostrophes and hyphens, no smart quotes, em dashes, ellipsis characters
    or accented letters.

11. **No probability prefix.** `{N}` is forbidden anywhere in this family, in
    every tag and every position; do not write `{N}`, `{01000}` or any other
    brace prefix (`probability_forbidden`).

12. **No `[example]` and no `UPDATEDB`.** `[example]`/`[\example]` is Space
    Chatter syntax (`example_wrapper`); `UPDATEDB` is forbidden
    (`updatedb_forbidden`).

13. **Canon as reality.** When `canon_as_reality` is true (the default),
    Elite Dangerous canon is literal reality: no fourth wall, and no `Elite
    Dangerous`, `game`, `gamer`, `gaming`, `player`, `players`, `simulation`,
    `simulated`, `NPC`, `NPCs`, `respawn`, `gameplay`, `developer` or
    `developers` wording (the exact list is in [`format.md`](format.md)). A
    commander is never a "player", other ships are never "NPCs", and nothing
    is a "game" or "simulation".

14. **Tone and banned words.** Match the configured `personality` and `tone`
    (and the profile's `language`) and avoid every configured banned word
    (case-insensitive whole word).

15. **Lore accuracy.** Facts agree with the rules' lore and the lore sources
    ([`lore-sources.md`](lore-sources.md)); never invent a fact.

## Variation and sameness

Every line for a tag must carry a **distinct idea**: the same event seen from
a different angle, not the same sentence rearranged. The variation levers are
the profile's personality statements, themes, tone and filter registers
(the planned filters that carry lines), plus different facets of the event:
cause or effect, sensor detail, consequence, a joke, a memory, direct address
to the commander, and terse versus elaborate structure.

A tag is **samey** when lines share the same opener or sentence template,
express the same idea reworded, or could be swapped with another line without
changing meaning. **Never pad** to reach a target: if you run out of genuinely
distinct ideas for a tag, stop and report the tag and the honest
distinct-line count so the sameness gate can lower its target or the
commander can add variation levers. A block that only rephrases the same line
to hit its target fails review.

Good variety (`@EventDocked`, three distinct ideas):

```
(allbusiness)Docking complete at <stationname>, <Commander>.
(toughlove)Back in the cradle, <Commander>. Do not scratch the paint.
(flirt)A fine berth at <stationname>; welcome back, <Commander>.
```

Samey (one idea reworded three times):

```
Docking complete at <stationname>, <Commander>.
You have docked at <stationname>, <Commander>.
At <stationname> you are docked, <Commander>.
```

## Sample sizes, targets and pacing

- **Preview:** 1-2 sample lines per major tag (the tags with the largest
  targets), per major theme and at least one per planned filter with a quota
  > 0, approved before the full run; cover each targeted tag individually
  when 12 or fewer tags have targets. Accepted preview samples kept in the
  final set take the final payload's provenance.
- **Full set:** exactly the resolved per-tag targets (`target_total` capped at
  2 for the five short name/address/acknowledgement tags, or the first
  matching `target_overrides` count uncapped); a target of 0 excludes the tag.
  When `replace_shipped` is true the writer puts `REPLACE` as the first
  content line of every block — do not add it to payload `lines`.
- **Filter quotas:** the actual lines carrying each planned filter must equal
  its planned lines; plan the mix across tags so the spread is natural.
- **Theme balance:** plan the lines per theme to the per-theme quotas printed
  by `edcpe.py rules targets`; a zero-quota theme should not appear.
- **Never pad** the count with filler lines: a line that does not make sense
  fails review.

## Good example

```
@DefaultCommanderAddress
Boss

@InsultsForMaleNPC
you sorry excuse for a hauler pilot

@Crime_stationTamperingMinor
tinkering with the station's docking clamps

@FSSEarthlikeWorldDiscovered
(profanity)Well, look at that: an Earth-like world, <$bodyShort>. That is
<$nth> today, <Commander>.

@EventDocked
(allbusiness)Docking complete at <stationname>, <Commander>. Welcome back.

@EventMassLocked
(toughlove)Mass locked, <Commander>. Patience is a virtue; try it.
```

Why it works: `@DefaultCommanderAddress` is a name, not a sentence;
`@InsultsForMaleNPC` and `@Crime_stationTamperingMinor` match their fragment
and gerund shapes; the Earth-like line fits its event, leads with planned
filters, and uses `<$bodyShort>` and `<$nth>` naturally; the masked event
lines are short one-liners with leading filters from the plan; Edie addresses
the commander with `<Commander>` and `shipAIName` is never hardcoded; every
content line is ASCII and canon is treated as reality.

## Bad example

```
@EventDocked
(STYLE:excited) Docked at <stationname>, player.

@EventLowFuel
(flirt) Low on fuel, <Commander>. Nice ship.

@EventShieldsOffline
{01000} Shields are down. This game never lets up, Commander.
```

Why it fails: `(STYLE:excited)` is a delivery token (`delivery_token_forbidden`);
`(flirt)` is a filter absent from the profile's filter plan (`filter_unplanned`);
`{01000}` is a `{N}` probability prefix (`probability_forbidden`); "player" and
"game" are canon meta-terms that break the fourth wall (`canon_meta`). A line
that ignores its event or does not fit the personality's voice fails review
even when the mechanical checks pass.
