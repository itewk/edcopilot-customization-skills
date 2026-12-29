# The fleet-carrier-events file format

EDCoPilot loads `EDCoPilot\User custom files\EDCoPilot.SpeechExtensions.Custom.txt`
on top of its shipped master SpeechExtensions file. This skill owns 43
SpeechExtensions fleet-carrier tags inside that shared live file; its own
generated family file is
`generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`. The
format below captures the EDCoPilot wiki phrase lists page's Fleet Carrier
Events section, the shipped master sample
(`C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt`, 2026-12 snapshot) and
the skill's validation contract, so the skill works offline — nothing is
fetched at runtime. The writer and validator in `scripts/edcfc` enforce the
rules. Related references: [`workflow.md`](workflow.md),
[`writing-brief.md`](writing-brief.md), [`lore-sources.md`](lore-sources.md).

## The 43 owned tags and their shapes

All 43 tags are voice-led: every content line must begin with an allowed voice
tag `[<voice>]`. A leading filter before the first voice tag is not allowed. A
multi-character conversation is one line with `[<voice>]` chunks
(`[<fcCaptain>]... [<stationname>]...`); there are no plain or mixed tags in
this family.

## Owner-side and visitor lanes

The 43 tags split into two event lanes:

- **Owner-side (13)** — the 9 owner events (`@FleetCarrierOwner*`) and the 4
  own-carrier social-space events (`@SocialSpaceChatter*OwnFC*`). These play
  aboard the commander's own carrier; the carrier's plots, crew lore and
  running gags belong here, and the 13 officer roles and `fcCaptain` are
  allowed here only.
- **Visitor (30)** — the 30 `*VIP`/`*Wingman`/`*Squadron`/`*Faction`/
  `*Standard` tags. These play at another commander's carrier; they are
  generic, draw on the general universe themes and lore of Elite Dangerous,
  and reject the officer roles and `fcCaptain` (they keep `fcOwnerCaptain`,
  `fcOwner`, `fcOwnerSquadron`, `fcOwnerFaction` and `stationname`).

## Owner events (9)

| # | Tag | Wiki event tokens | Voices (master/wiki) |
|---|---|---|---|
| 1 | `@FleetCarrierOwnerWelcome` | `<stationname>`, `<fcCaptain>`, `<cmdrname>` | stationname, fcCaptain |
| 2 | `@FleetCarrierOwnerReturn` | `<fcCaptain>` | fcCaptain |
| 3 | `@FleetCarrierOwnerOnDeck` | `<fcCaptain>`, `<stationName>`, `<cmdrname>` | fcCaptain, stationname |
| 4 | `@FleetCarrierOwnerDockingGranted` | `<stationname>`, `<$padNum>`, `<fcCaptain>`, `<stationNick>`, `<cmdraddress>` | stationname, fcCaptain |
| 5 | `@FleetCarrierOwnerDocked` | `<stationname>`, `<stationNick>`, `<cmdrname>`, `<fcCaptain>` | stationname, fcCaptain |
| 6 | `@FleetCarrierOwnerCarrierJumped` | `<fcCaptain>`, `<stationname>`, `<cmdrname>` | fcCaptain, stationname |
| 7 | `@FleetCarrierOwnerLaunch` | `<fcCaptain>`, `<stationname>` | fcCaptain, stationname |
| 8 | `@FleetCarrierOwnerExitFireZone` | `<fcCaptain>`, `<stationname>` | fcCaptain |
| 9 | `@FleetCarrierOwnerGeneralChatter` | none | stationname, fcCaptain and all 13 officer voices |

Notes on the owner events:

- These 9 owner events are owner-side tags: the 13 officer roles and
  `fcCaptain` are allowed here and on the 4 own-FC social events only.
- The master snapshot adds `<CustomStationLaunchResponse>` in
  `@FleetCarrierOwnerLaunch` and `<LAUGH>` in
  `@FleetCarrierOwnerGeneralChatter`: master helper tokens, permitted by the
  validator through the snapshot but not authored against.
- `@FleetCarrierOwnerGeneralChatter` allows the 13 officer voices as well as
  `stationname` and `fcCaptain`.
- Voice names resolve case-insensitively (`fcCaptain`, `stationName` and
  `fccaptain` are the same voice); generated content writes the canonical
  spellings shown in the tables.

## Visitor events (30 = 6 moments x 5 tiers)

| Moment | VIP | Wingman | Squadron | Faction | Standard |
|---|---|---|---|---|---|
| Welcome | `@WelcomeFleetCarrierVIP` | `@WelcomeFleetCarrierWingman` | `@WelcomeFleetCarrierSquadron` | `@WelcomeFleetCarrierFaction` | `@WelcomeFleetCarrierStandard` |
| DockingGranted | `@DockingGrantedFleetCarrierVIP` | `@DockingGrantedFleetCarrierWingman` | `@DockingGrantedFleetCarrierSquadron` | `@DockingGrantedFleetCarrierFaction` | `@DockingGrantedFleetCarrierStandard` |
| Docked | `@DockedFleetCarrierVIP` | `@DockedFleetCarrierWingman` | `@DockedFleetCarrierSquadron` | `@DockedFleetCarrierFaction` | `@DockedFleetCarrierStandard` |
| OnDeck | `@FleetVIPOnDeck` | `@FleetWingmanOnDeck` | `@FleetSquadronOnDeck` | `@FleetFactionOnDeck` | `@FleetStandardOnDeck` |
| Launched | `@LaunchedFleetCarrierVIP` | `@LaunchedFleetCarrierWingman` | `@LaunchedFleetCarrierSquadron` | `@LaunchedFleetCarrierFaction` | `@LaunchedFleetCarrierStandard` |
| ExitFireZone | `@ExitFireZoneFleetCarrierVIP` | `@ExitFireZoneFleetCarrierWingman` | `@ExitFireZoneFleetCarrierSquadron` | `@ExitFireZoneFleetCarrierFaction` | `@ExitFireZoneFleetCarrierStandard` |

- The five Welcome tags are populated in the master; the other 25 visitor tags
  are empty there. All 30 are voice-led.
- Tier wiki tokens (from the Welcome tag) are allowed on every event of that
  tier:
  - VIP: `fcOwnerCaptain`, `cmdrname`, `stationname`
  - Wingman: `fcOwnerCaptain`, `cmdrname`, `fcOwner`, `stationname`
  - Squadron: `fcOwnerCaptain`, `cmdrname`, `fcOwnerSquadron`, `stationname`
  - Faction: `fcOwnerCaptain`, `cmdrname`, `fcOwnerFaction`, `stationname`
  - Standard: `fcOwnerCaptain`, `cmdrname`, `fcOwner`, `stationname`
- Visitor voices: `fcOwnerCaptain` and `stationname` only. The shipped master
  Welcome blocks use `fcOwnerCaptain` and `stationname`. Visitor tags reject
  the 13 officer roles and `fcCaptain` as `voice_unknown`/`token_unknown`;
  they keep `fcOwnerCaptain`, `fcOwner`, `fcOwnerSquadron`, `fcOwnerFaction`
  and `stationname`.
- The master snapshot adds `fcOwnerCaptain` and the tier's `fcOwner*` token to
  the Welcome tags; the other 25 visitor tags inherit their tier's Welcome
  tokens and the visitor voices as described below.
- Visitor events are generic: they draw on the general universe themes and
  lore rather than the owner's carrier plots, and carry no plots unless
  `visitor_plots` is true (see Plot scope and own-FC pools).

## Own-carrier social-space events (4)

| # | Tag | Voices | Notes |
|---|---|---|---|
| 40 | `@SocialSpaceChatterAdsOwnFCExclusive` | AdVoice1-AdVoice6 + officers | every line carries `(forcetannoy)`; when entries exist, ads at your own carrier are ONLY these (no `@SocialSpaceChatterAds`) |
| 41 | `@SocialSpaceChatterAdsOwnFCAdditional` | AdVoice1-AdVoice6 + officers | every line carries `(forcetannoy)`; merged with `@SocialSpaceChatterAds` at your own carrier |
| 42 | `@SocialSpaceChatterOwnFCExclusive` | ship1-ship3 + officers | when entries exist, social chatter at your own carrier is ONLY these (no `@SocialSpaceChatter`/`@SocialSpaceGalnetChatter`) |
| 43 | `@SocialSpaceChatterOwnFCAdditional` | ship1-ship3 + officers | merged with `@SocialSpaceChatter`/`@SocialSpaceGalnetChatter` at your own carrier |

These four are empty in the master; their voice sets mirror the analogous
station events plus the 13 officer voices, and all four are owner-side tags
where the officer roles and `fcCaptain` are allowed. The exclusive tags
replace the general station social pool when they have entries; the additional
tags are merged into it. Own-carrier-only content is never heard at another
commander's carrier, so write it for an audience standing aboard this carrier.
The four tags are two controlled pairs (ads and chatter): `own_fc_ads` and
`own_fc_chatter` are each `exclusive` or `additional` (default `exclusive`),
only one tag per set is generated, and the unselected tag of each pair has
effective target 0.

## Relationship tiers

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

Precedence: VIP > Wingman > Squadron > Faction > Standard. A line for one tier
must not promise another tier's perks, and each tier's lines must stay in
register.

## Plot scope and own-FC pools

- Plots belong to owner-side events by default. When `visitor_plots` is
  false, plot tag scopes may match only owner-side tags (the 9 owner events
  and the 4 own-FC social events); an empty `tags` list means all owner-side
  tags, and a pattern matching any visitor tag is a `rules targets` finding
  (set `visitor_plots` true with `edcfc.py rules set visitor_plots true`, or
  rescope the plot to `FleetCarrierOwner*`/`SocialSpaceChatter*OwnFC*` tags).
- When `visitor_plots` is true, visitor tags may be plot-scoped as well.
- Visitor events use the general universe themes and lore; owner-side events
  carry the carrier's plots and crew lore.
- `own_fc_ads` and `own_fc_chatter` are each `exclusive` or `additional`
  (default `exclusive`). Only one tag per set is generated and the unselected
  tag of each pair has effective target 0.

## Allowed tokens and voices

- **Allowed token set for a tag** = the tag's wiki event tokens (for visitor
  tags, the tier's Welcome tokens) union the shipped master snapshot tokens
  for that tag union the wiki global tokens, plus, on owner-side tags only
  (`FleetCarrierOwner*` and `SocialSpaceChatter*OwnFC*`), both the 13 officer
  tokens and `fcCaptain`. Visitor tags never allow the 13 officer tokens or
  `fcCaptain`; they keep `fcOwnerCaptain`, `fcOwner*` and `stationname`. When
  the master file is present at runtime, its per-tag tokens for the 43 owned
  tags are unioned in (master observations) so a master update does not
  false-flag. When `installed_services` is non-empty, owner-side service
  tokens and voices outside that confirmed list are removed after these
  unions (see Journal service detection and `installed_services`).
- **Wiki global tokens:** `Commander`, `Nice`, `cmdrname`, `cmdraddress`,
  `myshipname`, `fuellevels`, `starsystem`, `randomstarsystem`, `stationname`,
  `shipAIName`, `mycallsign`, `callsign`, `othercallsign`,
  `flightnum`, `shipCorporation`, `shipCorpShipType`, `localdestination`.
- **Owner-side token:** `fcCaptain` is an owner-side base token and voice (not
  a wiki global token), allowed only on owner-side tags. Visitor tags keep
  `fcOwnerCaptain`, `fcOwner`, `fcOwnerSquadron`, `fcOwnerFaction` and
  `stationname`.
- **The 13 officer tokens/voices** are allowed on owner-side tags only (the 9
  owner events and 4 own-FC social events) and usable there both as
  `[<voice>]` tags and inline `<token>` text; visitor tags reject them as
  `token_unknown`/`voice_unknown`:

  | Token / voice | Role |
  |---|---|
  | `fcRefuel` | Refuelling Officer |
  | `fcRepair` | Repair Officer |
  | `fcRearm` | Rearming Officer |
  | `fcCommodities` | Commodities Officer |
  | `fcVoucherRedemption` | Voucher Redemption Officer |
  | `fcExploration` | Universal Cartographics Officer |
  | `fcShipyard` | Shipyard Officer |
  | `fcOutfitting` | Outfitting Officer |
  | `fcCarrierFuel` | Tritium Fuel Officer |
  | `fcBartender` | Bartender |
  | `fcVistaGenomics` | Vista Genomics Officer |
  | `fcBlackMarket` | Black Market representative |
  | `fcPioneerSupplies` | Pioneer Supplies Officer |

- Resolution is case-insensitive. An optional leading `$` is part of the token
  name: `$padNum` is its own allowed token, not `padNum`. Voice tags
  (`[<name>]`) are stripped before token scanning, so voice names are never
  token findings.
- **Allowed voice set for a tag** = the tag's wiki voices (for visitor tags,
  the tier's `fcOwnerCaptain` and `stationname`) union the master snapshot
  voices for that tag union, on owner-side tags only, the 13 officer voices
  and `fcCaptain` (visitor tags allow `fcOwnerCaptain`/`stationname` only),
  plus live master observations; when `installed_services` is non-empty,
  owner-side service voices outside the confirmed list are removed after the
  unions, and an uninstalled officer voice is `voice_unknown`. Voice names
  resolve case-insensitively; a voice name containing whitespace is the error
  `voice_name`.
- **Static baseline and master missing:** the static baseline table (wiki +
  2026-12 master snapshot) ships in the validator. When the master file is
  absent the validator emits one `master_missing` warning; the shipped
  baseline still resolves known tokens and voices, and findings outside the
  allowed set degrade to warnings (`token_unknown` and `voice_unknown` become
  warnings rather than errors) because a stale snapshot cannot be
  distinguished from a bad token.
- **Writing rule:** generated content sticks to literal prose plus the
  documented per-event/global tokens and, on owner-side tags only, the 13
  officer tokens (visitor tags use `fcOwnerCaptain`/`fcOwner*`/`stationname`).
  Master helper tokens observed in the snapshot
  (`<CustomStationLaunchResponse>`, `<LAUGH>`) are permitted by the validator
  but not composed against.

## Journal service detection and `installed_services`

The 14 Elite Dangerous journal `CarrierStats` crew roles map exactly to the
carrier captain and the 13 officer tokens, in canonical service order:

| Journal crew role | Token / voice |
|---|---|
| `Captain` | `fcCaptain` |
| `Refuel` | `fcRefuel` |
| `Repair` | `fcRepair` |
| `Rearm` | `fcRearm` |
| `Commodities` | `fcCommodities` |
| `VoucherRedemption` | `fcVoucherRedemption` |
| `Exploration` | `fcExploration` |
| `Shipyard` | `fcShipyard` |
| `Outfitting` | `fcOutfitting` |
| `CarrierFuel` | `fcCarrierFuel` |
| `VistaGenomics` | `fcVistaGenomics` |
| `PioneerSupplies` | `fcPioneerSupplies` |
| `Bartender` | `fcBartender` |
| `BlackMarket` | `fcBlackMarket` |

The rules key `installed_services` is the human-confirmed list of installed
service tokens (default `[]`):

- **Empty list = unrestricted:** an empty `installed_services` list leaves all
  owner-side officer roles, voices and tokens and `fcCaptain` allowed as
  before (the human has not chosen to restrict services).
- **Non-empty list restricts owner-side tags only:** service tokens outside
  the confirmed list are removed from the allowed token and voice sets of
  owner-side tags (`@FleetCarrierOwner*` and `@SocialSpaceChatter*OwnFC*`)
  after the master-observation unions, so live master observations cannot
  re-add an uninstalled service. A disallowed officer token or voice surfaces
  as `token_unknown` or `voice_unknown`. Visitor tags are unaffected (officer
  roles are owner-side only anyway).
- **Invalid items are a rules finding:** every item must be one of the 14
  service tokens (accepted case-insensitively; blank or unknown items are a
  `rules` finding in `rules targets`, `validate` and `write`).
- **Detection source:** the journals (`CarrierStats` crew entries and later
  `CarrierCrewServices` events) are the read-only detection source for the
  interview's service check; the human confirms or corrects the list and it is
  persisted with `edcfc.py rules list-set installed_services <token> ...` (no
  items clears it back to unrestricted).

## File format and attribution

A block in the generated family file (and in a live block) is:

```
<!-- Prompted-By: <commander>
<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-fleet-carrier-chatter@<version>
@<OwnedTag>
REPLACE
<line 1>
<line 2>
```

- The two attribution comment lines sit directly above `@<OwnedTag>` with no
  blank line between them and the tag. `Prompted-By:` records the commander;
  the `Authored-By:` line records the tool, model and thinking level with the
  skill name and version. The parser splits `(<model>#<thinking_level>)` at
  the last `#`. There is no manifest for this family: the attribution comments
  are the provenance.
- `REPLACE` is a global option for the whole family: it appears as the first
  content line of every block only when the rules' `replace_shipped` is true;
  otherwise it must not appear (`replace_unexpected`), and a missing
  `REPLACE` when `replace_shipped` is true is `replace_missing`. A `REPLACE`
  after the first content line or repeated is `replace_position`.
- Blocks are separated by exactly one blank line; the file ends with one
  trailing newline. The first line of a non-empty family file is the first
  attribution line — there is no file header and no `UPDATEDB`. A blank line
  closes the current tag block (and resets the comment run), so a content line
  after a blank line is `outside_block`; a comment line also closes the
  current block.
- Each phrase is one line; a multi-character conversation is one line with
  `[<voice>]` chunks. `[example]` and `[\example]` are Space Chatter syntax,
  not fleet-carrier syntax: a line containing either is the error
  `example_wrapper`.
- `UPDATEDB` is forbidden in the fleet-carrier-events file: a `UPDATEDB` line
  is the error `updatedb_forbidden`.
- Live-block ownership is decided by the attribution pair's `Authored-By`
  naming `using edcopilot-fleet-carrier-chatter@<version>` directly above the
  `@Tag` line (no blank line between). The `Prompted-By` value does not affect
  ownership.
- `edcfc.py content` parses the family file back. Each returned block carries
  its `tag`, phrase `lines` (`REPLACE` excluded) and `provenance` from the
  attribution pair. A parser finding — including `attribution_missing` or
  `attribution_invalid` — is a refusal: `content` prints the findings on
  stderr and exits 1 with no JSON. Repair the attribution pair (the exact
  two-line form naming this skill) or do a full rewrite.

## Filters, AdVoice conventions and probability prefix

Known filter names are the wiki filter list plus `ignore_if_economy` and
`forcetannoy`: `allbusiness`, `profanity`, `dislikesmining`, `enjoysmining`,
`flirt`, `innuendo`, `alcohol`, `vegan`, `notranslate`, `crime_neutral`,
`crime_dislike`, `crime_like`, `toughlove`, `CMDRisMale`, `CMDRisFemale`,
`AIisMale`, `AIisFemale`, `XenoStance_Anti`, `XenoStance_Peace`,
`XenoStance_Pro`, `homesystem`, `nothomesystem`, `forcetannoy`,
`forceradio`, `ignore_if_economy`. An unknown filter marker is the error
`filter_unknown`.

- **Position:** on every line the filter marker must come after the first
  voice tag (`[<AdVoice1>] (forcetannoy) ...`); a filter before the first
  voice tag is the error `filter_position`.
- Every line in `@SocialSpaceChatterAdsOwnFCExclusive` and
  `@SocialSpaceChatterAdsOwnFCAdditional` must carry `(forcetannoy)`. The
  writer does not auto-insert it; the validator requires `(forcetannoy)` on
  every line of both own-FC ads tags and reports `filter_missing` when it is
  absent.
- `(ignore_if_economy)` is optional on docking and control lines, as the
  master does.
- `(allbusiness)` is not used in generated content: the error `filter_banned`.
- **AdVoice numbering:** own-FC ads lines use `<AdVoice2>`-`<AdVoice6>` for
  ads, with `<AdVoice1>` only for station-announcement-style lines. Do not
  misuse `<AdVoice1>` for an ordinary ad.
- **`{N}` is forbidden anywhere in this family:** a probability prefix is the
  error `probability_forbidden`, malformed or not, because the wiki documents
  none for fleet carrier events and the master's fleet-carrier blocks contain
  none.

## Encoding and line endings

- Content lines are printable ASCII (`0x20`-`0x7E`); a non-ASCII or control
  character in a content line is the error `ascii`. Attribution comment lines
  are exempt from the ASCII rule and may carry the 🤖 emoji.
- Output is UTF-8 without BOM. Every read uses `utf-8-sig`, so a BOM on input
  is tolerated, not a finding.
- The writer preserves the existing family file's dominant newline style; a
  new file uses `os.linesep`. Push preserves the live file's dominant
  newline. The dominant newline policy normalises line-ending style across
  the rebuilt live file (including foreign lines); "preserved verbatim" means
  their content/lines are preserved, not mixed line-ending bytes. The rules
  JSON file is UTF-8 without BOM with LF line endings and schema key order.

## Canon meta-terms and banned words

When the rules' `canon_as_reality` is true (the default), the validator bans
these case-insensitive word-boundary matches in phrase text as the error
`canon_meta`:

`Elite Dangerous`, `game`, `gamer`, `gaming`, `player`, `players`,
`simulation`, `simulated`, `NPC`, `NPCs`, `respawn`, `gameplay`, `developer`,
`developers`.

When `canon_as_reality` is false the built-in list is not applied; the
configured `banned_words` are applied regardless, as whole-word
case-insensitive matches, the error `banned_word`.

Science-fiction shows and books (for example The Expanse, Firefly, Star Trek
and Battlestar Galactica) are tone inspiration only, never a lore fact source
or a source of direct references: no quotations, character or ship name-drops
or crossovers (see the default `tone` rule and
[`writing-brief.md`](writing-brief.md)). This is a review judgement, not a
validator code.

## Counts, targets and duplicates

- The effective target for an owned tag is the `count` of the first
  `target_overrides` entry whose `pattern` matches the tag name
  (case-insensitive `fnmatchcase`, both sides lowercased; the list order is
  its precedence), else `target_total`, except that the unselected tag of each
  own-FC pair (`own_fc_ads`, `own_fc_chatter`) is always target 0 regardless
  of `target_total` or overrides. A target of 0 excludes the tag (no block).
- A count mismatch (each block's phrase-line count must equal its tag's
  effective target), a block missing for a positive target, and a block
  present for target 0 are `count_tag`. In family validation and `write`, an
  owned tag with no configured target is a `rules` finding (`no effective
  target for tag ...`); `validate --live` exempts this requirement (below).
- Exact duplicate phrase lines within one tag are the error `duplicate`.
  Near-duplicates are the reviewer's job ([`review.md`](review.md)).
- A missing target file validates as empty text; bytes that are not valid
  UTF-8 are the error `encoding`.
- `edcfc.py validate --live` validates only blocks in the live SpeechExtensions
  file carrying this skill's attribution (an owned-tag block without it is
  `tag_conflict`); it ignores every other tag and line (station events, system
  content, canned phrases, user content) and does not require owned tags
  absent from live to be present. It also does not run the per-tag target
  requirement, so owned tags with no configured target are not a `rules`
  finding (`no effective target for tag ...`) in live mode.

## The master file is read-only

EDCoPilot's shipped master file
(`<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt`) is used read-only
as the token and voice inventory; the skill never writes it, and EDCoPilot
replaces it on update. When the master file is absent, validation degrades to
the shipped baseline as described above (`master_missing` warning).

Master-file quirks the observer handles:

- an `@<name>` line opens a block only when the name is one of the 43 owned
  tags (any other `@` line closes the current block);
- a blank line closes the block;
- comment, `UPDATEDB`, `REPLACE` and `img_url=` lines are skipped;
- repeated blocks for the same tag are unioned;
- voice names are lowercased and token names are kept as observed (resolution
  is case-insensitive later).

The master is never copied and its malformed or helper-token lines are never
used as generated content.

## Validation codes

Findings print as `error:` or `warning:` lines on stderr. Warnings never fail
(exit 0); any error fails (exit 1).

| Code | Level | Meaning |
|---|---|---|
| `rules` | error | configured rules have a problem, including in family validation and `write` an owned tag with no configured target (`no effective target for tag ...`; `validate --live` exempts it) |
| `encoding` | error | target file is not valid UTF-8 |
| `outside_block` | error | non-blank, non-comment line outside any open tag block (before the first tag, or after a blank line closed a block) |
| `tag_unknown` | error | tag line names no owned tag, or carries `<~>` fields |
| `tag_duplicate` | error | the same tag appears in more than one block |
| `updatedb_forbidden` | error | a `UPDATEDB` line in the file |
| `example_wrapper` | error | `[example]` / `[\example]` in a line (Space Chatter syntax) |
| `attribution_missing` | error | family block has no two-line attribution pair directly above its tag |
| `attribution_invalid` | error | pair is not the two-line form or `Authored-By` does not name this skill |
| `tag_conflict` | error | (`--live` only; push refuses similarly) an owned tag has a live block without this skill's attribution |
| `replace_unexpected` | error | `REPLACE` when `replace_shipped` is false |
| `replace_missing` | error | `replace_shipped` true but the block has no `REPLACE` first content line |
| `replace_position` | error | `REPLACE` after the first content line or repeated |
| `voice_shape` | error | a voice-led line does not begin with an allowed voice |
| `voice_unknown` | error / warning | voice name not allowed for the tag (warning when master missing) |
| `voice_name` | error | voice name contains whitespace |
| `filter_unknown` | error | unknown `(name)` filter marker |
| `filter_position` | error | filter marker before the first voice tag on a line carrying a voice tag |
| `filter_missing` | error | own-FC ads line lacks `(forcetannoy)` |
| `filter_banned` | error | `(allbusiness)` in generated content |
| `probability_forbidden` | error | `{N}` prefix anywhere in this family, or malformed prefix |
| `token_unknown` | error / warning | token not in the tag's allowed set (warning when master missing) |
| `count_tag` | error | content line count for a tag differs from its effective target; block missing for a positive target; block present for target 0 |
| `duplicate` | error | exact duplicate content line within a tag |
| `banned_word` | error | a configured banned word appears (whole-word, case-insensitive) |
| `canon_meta` | error | a canon meta-term appears while `canon_as_reality` is true |
| `ascii` | error | non-ASCII or control character in a content line |
| `master_missing` | warning | SpeechExtensions master file absent; token/voice checks degrade to the baseline |
