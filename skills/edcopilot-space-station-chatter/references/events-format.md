# The station-events file format

EDCoPilot loads `EDCoPilot\User custom files\EDCoPilot.SpeechExtensions.Custom.txt`
on top of its shipped master SpeechExtensions file. This skill owns 34
SpeechExtensions station-event tags inside that shared live file; its own
generated family file is
`generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`. The format
below captures the wiki phrase lists, the shipped master sample
(`C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt`, 2026-12 snapshot) and
the skill's validation contract, so the skill works offline — nothing is
fetched at runtime. The writer and validator in `scripts/edcsc` enforce the
rules. Related references: [`workflow.md`](workflow.md),
[`writing-brief.md`](writing-brief.md), [`lore-sources.md`](lore-sources.md),
[`events-workflow.md`](events-workflow.md),
[`events-writing-brief.md`](events-writing-brief.md).

## The 34 owned tags and their shapes

Each owned tag has one of three shape classes:

- **plain** — no voice tags allowed on any content line.
- **voice-led** — every content line must begin with an allowed voice tag
  `[<voice>]`; a leading filter before the first voice tag is not allowed.
- **mixed** — a line may be plain or carry voice tags, including inline.

| # | Tag | Shape | Wiki event tokens | Voices (master/wiki) |
|---|---|---|---|---|
| 1 | `@StationChatterDockingRequest` | plain | `<callsign>`, `<localdestination>` | — |
| 2 | `@StationChatterDockingStandby` | plain | `<callsign>` | — |
| 3 | `@StationChatterDockingAccepted` | plain | `<callsign>` | — |
| 4 | `@StationChatterDockingReminder` | plain | `<callsign>` | — |
| 5 | `@StationChatterClearThePad` | plain | `<callsign>` | — |
| 6 | `@StationChatterDockingShipConfirm` | mixed | None | stationname |
| 7 | `@StationChatterReminderResponseHold` | plain | None | — |
| 8 | `@StationChatterReminderResponseGranted` | plain | None | — |
| 9 | `@StationChatterPadExcuse` | plain | None | — |
| 10 | `@StationChatterDockingRejectFCLockdown` | plain | `<callSign>` | — |
| 11 | `@StationChatterMissedTheFCJump` | plain | None | — |
| 12 | `@StationChatterGoingBountyHunting` | plain | None | — |
| 13 | `@StationChatterGoingBountyHuntingResponse` | plain | None | — |
| 14 | `@StationChatterShipDeparting` | plain | `<post>` | — |
| 15 | `@StationChatterShipDeparturePostComment` | mixed | None | stationname |
| 16 | `@StationChatterControlConfirmDeparture` | plain | `<callsign>` | — |
| 17 | `@StationChatterMisc` | mixed | `<post>` | ship1, ship2, stationname |
| 18 | `@StationDockedRepIsAllied` | voice-led | `<cmdrname>` | stationname |
| 19 | `@StationDockedRepIsFriendly` | voice-led | `<cmdrname>`, `<stationFaction>` | stationname |
| 20 | `@StationDockedRepIsNeutral` | voice-led | `<stationFaction>` | stationname |
| 21 | `@StationDockedRepIsUnfriendly` | voice-led | `<cmdrname>` | stationname |
| 22 | `@StationDockedRepIsHostile` | voice-led | `<cmdrname>` | stationname |
| 23 | `@StationDocked_Thargoid_Probing` | voice-led | `<cmdrname>` | stationname |
| 24 | `@StationDocked_UnderAttack` | voice-led | `<cmdrname>` | stationname |
| 25 | `@FullDockingSequenceDialogue` | voice-led | None | ship1, stationname |
| 26 | `@SocialSpaceChatterAds` | voice-led | `AdVoice1`–`AdVoice6` | AdVoice1–AdVoice6 |
| 27 | `@SocialSpaceTopicalAnnouncements` | voice-led | `AdVoice1`–`AdVoice7` | AdVoice1–AdVoice7 |
| 28 | `@SocialSpaceTopicalAnnouncementsPREVIOUS` | voice-led | `AdVoice1`–`AdVoice9` | AdVoice1–AdVoice9 |
| 29 | `@SocialSpaceGalnetChatter` | voice-led | ship1–ship3 | ship1, ship2, ship3 |
| 30 | `@SocialSpaceGalnetChatterPREV` | voice-led | ship1, ship2 | ship1, ship2 |
| 31 | `@SocialSpaceChatter` | voice-led | ship1–ship3 | ship1, ship2, ship3 |
| 32 | `@SocialSpaceChatterPARKED` | voice-led | ship1–ship3 | ship1, ship2, ship3 |
| 33 | `@ConstructionSiteGreeting` | plain | none | — |
| 34 | `@ConstructionStationChatter` | voice-led | dialog characters e.g. `[<ship1>]` | ship1, ship2, stationname |

Notes:

- The wiki names `@SocialSpaceTopicalAnnouncementsPREVIOUS` and
  `@SocialSpaceGalnetChatterPREV` without a master block in the 2026-12
  master; their allowed sets come from the wiki table (voices and tokens)
  alone.
- The master's `@SocialSpaceChatter` block puts a filter before the first
  voice tag (`(alcohol)[<ship1>]…`); generated content puts the filter after
  the voice tag, and the validator enforces `filter_position`.
- The wiki Event Tokens column is one source for a tag's per-event tokens; the
  master's own block(s) for the tag are the second source.
- Voice names resolve case-insensitively, so the wiki's `Advoice4` spelling is
  the same voice as `AdVoice4`.

## Allowed tokens and voices per event

- **Allowed token set for a tag** = the wiki Event Tokens for that tag
  (normalised case-insensitively) union the tokens appearing in the master's
  block(s) for that tag (all copies) union the wiki global tokens:
  `Commander`, `Nice`, `cmdrname`, `cmdraddress`, `myshipname`, `fuellevels`,
  `starsystem`, `randomstarsystem`, `stationname`, `fcCaptain`, `shipAIName`,
  `mycallsign`, `callsign`, `othercallsign`, `flightnum`, `shipCorporation`,
  `shipCorpShipType`, `localdestination`. Resolution is case-insensitive;
  voice tags (`[<name>]`) are stripped before token scanning, so voice names
  are never token findings.
- **Allowed voice set for a tag** = the wiki Event Tokens that are voice
  names union the voices appearing in the master's block(s) for that tag.
- The static baseline table (wiki + 2026-12 master snapshot) ships in the
  validator; when the master file is present at runtime, its per-tag tokens
  and voices are unioned in so a master update does not false-flag.
- **Master missing:** the validator emits one `master_missing` warning; the
  shipped baseline table still resolves known tokens and voices, and findings
  outside the allowed set degrade to warnings (`token_unknown` and
  `voice_unknown` become warnings rather than errors) because it cannot
  distinguish a stale snapshot from a bad token.
- Generated content sticks to literal prose plus the event and global
  documented tokens. Helper-token names found in the master are permitted by
  the validator (they are in the master block) but are not authored against
  in this version.

## File format and attribution

A block in the generated events family file (and in a live block) is:

```
<!-- Prompted-By: <commander>
<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-space-station-chatter@<version>
@<OwnedTag>
REPLACE
<line 1>
<line 2>
```

- The two attribution comment lines sit directly above `@<OwnedTag>` with no
  blank line between them and the tag. `Prompted-By:` records the commander;
  the `Authored-By:` line records the tool, model and thinking level with the
  skill name and version. The parser splits `(<model>#<thinking_level>)` at
  the last `#`. Comment lines (`<!-- …`) are allowed structurally (EDCoPilot
  ignores them); the two-line attribution pair is required above every family
  block.
- `REPLACE` appears as the first content line only when the rules'
  `replace_shipped` is true (a global option for every block); otherwise it
  must not appear, and a `REPLACE` line in the wrong place or repeated is a
  finding.
- Blocks are separated by exactly one blank line; the file ends with one
  trailing newline. A blank line closes the current tag block (and resets the
  comment run), so a content line after a blank line is outside any block; a
  comment line also closes the current block. The first line of a non-empty
  family file is the first attribution line — there is no file header and no
  `UPDATEDB`. `edcsc.py events push` reconciles exactly the block the parser
  sees: the owned live region is the two-line attribution pair, the tag line
  and its content lines up to the first blank line, next `@` line, comment
  line or EOF, so a user comment above the pair and any loose content line
  after a blank line are preserved verbatim.
- Each phrase is one line; a multi-character conversation is one line with
  `[<voice>]` chunks (`[<ship1>]…[<station2>]…`). `[example]` and
  `[\example]` are Space Chatter syntax, not events syntax: a line containing
  either is the error `example_wrapper`.
- `UPDATEDB` is forbidden in the station-events file: a `UPDATEDB` line is
  the error `updatedb_forbidden`.
- Live-block ownership is decided by the attribution pair's `Authored-By`
  naming `using edcopilot-space-station-chatter@<version>` directly above the
  `@Tag` line (no blank line between). The `Prompted-By` value does not
  matter for ownership.
- `edcsc.py events content` parses the family file back. Each returned block
  carries its `tag`, phrase `lines` (`REPLACE` excluded) and `provenance`
  from the attribution pair. A parser finding — including
  `attribution_missing` or `attribution_invalid` — is a refusal: `events
  content` prints the findings on stderr and exits 1 with no JSON. Repair the
  attribution pair (the exact two-line form naming this skill) or do a full
  rewrite.

## Filters and AdVoice conventions

Known filter names are the wiki filter list plus `ignore_if_economy` and
`forcetannoy`: `allbusiness`, `profanity`, `dislikesmining`, `enjoysmining`,
`flirt`, `innuendo`, `alcohol`, `vegan`, `notranslate`, `crime_neutral`,
`crime_dislike`, `crime_like`, `toughlove`, `CMDRisMale`, `CMDRisFemale`,
`AIisMale`, `AIisFemale`, `XenoStance_Anti`, `XenoStance_Peace`,
`XenoStance_Pro`, `homesystem`, `nothomesystem`, `forcetannoy`,
`forceradio`, `ignore_if_economy`. An unknown filter marker is the error
`filter_unknown`.

- **Position:** on a line carrying a voice tag, every filter marker must
  follow the first voice tag (`[<AdVoice1>] (forcetannoy)…`); a filter before
  the first voice tag is the error `filter_position`. On a voice-less line a
  filter may lead the line (`(ignore_if_economy)Control, …`).
- `@SocialSpaceChatterAds`, `@SocialSpaceTopicalAnnouncements` and
  `@SocialSpaceTopicalAnnouncementsPREVIOUS` lines always carry
  `(forcetannoy)`. The writer does not auto-insert it; the validator requires
  `(forcetannoy)` on every line of those tags and reports `filter_missing`
  when it is absent.
- Docking and control lines may carry `(ignore_if_economy)` (optional, as the
  master does).
- `(allbusiness)` is not used in generated content: the error `filter_banned`.
- **AdVoice numbering:** `@SocialSpaceChatterAds` lines use `<AdVoice2>`–`<AdVoice6>`
  for ads, with `<AdVoice1>` only for station-announcement-style lines;
  `@SocialSpaceTopicalAnnouncements` uses `<AdVoice1>`–`<AdVoice7>`;
  `@SocialSpaceTopicalAnnouncementsPREVIOUS` uses `<AdVoice1>`–`<AdVoice9>`.

## Probability prefix `{N}`

`{N}` (a probability prefix where N is a positive integer without leading
zeroes) is allowed only at the start of a line in `@StationChatterMisc`.
Anywhere else, or malformed, it is the error `probability_forbidden`.

## Encoding and line endings

- Content lines are printable ASCII (`0x20`–`0x7E`); a non-ASCII or control
  character in a content line is the error `ascii`. Attribution comment lines
  are exempt and may carry the 🤖 emoji.
- Output is UTF-8 without BOM. Every read uses `utf-8-sig`, so a BOM on input
  is tolerated, not a finding.
- The writer preserves the existing family file's dominant newline style; a
  new file uses `os.linesep`. The rules JSON file is UTF-8 without BOM with
  LF line endings and schema key order.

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

## Counts, targets and duplicates

- The effective target for an owned tag is the `count` of the first
  `target_overrides` entry whose `pattern` matches the tag name
  (case-insensitive `fnmatchcase`, both sides lowercased; the list order is
  its precedence), else `target_total`. A target of 0 excludes the tag (no
  block).
- Each block's phrase-line count must equal its tag's effective target
  (`count_tag`); a block present for target 0 and a required target missing
  are `count_tag` too.
- Exact duplicate phrase lines within one tag are the error `duplicate`.
  Near-duplicates are the reviewer's job ([`review.md`](review.md)).
- A missing target file validates as empty text; bytes that are not valid
  UTF-8 are the error `encoding`.
- `edcsc.py events validate --live` validates only blocks in the live
  SpeechExtensions file carrying this skill's attribution (an owned-tag block
  without it is `tag_conflict`); it ignores every other tag and line (edcg,
  edcph, user content) and does not require owned tags absent from live to be
  present.

## The master file is read-only

EDCoPilot's shipped master file
(`<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt`) is used
read-only as the token and voice inventory; the skill never writes it, and
EDCoPilot replaces it on update. When the master file is absent, validation
degrades to the shipped baseline as described above (`master_missing`
warning). Master-file quirks the observer handles: an `@<name>` line opens a
block only when the name is one of the 34 owned tags (any other `@` line
closes the current block); a blank line closes the block; comment, `UPDATEDB`,
`REPLACE` and `img_url=` lines are skipped; repeated blocks for the same tag
are unioned; voice names are lowercased. The master is never copied and its
malformed or helper-token lines are never used as generated content.

## Validation codes

Findings print as `error:` or `warning:` lines on stderr. Warnings never fail
(exit 0); any error fails (exit 1).

| Code | Level | Meaning |
|---|---|---|
| `rules` | error | configured events rules have a problem |
| `encoding` | error | target file is not valid UTF-8 |
| `outside_block` | error | non-blank, non-comment line outside any open tag block (before the first tag, or after a blank line closed a block) |
| `tag_unknown` | error | tag line names no owned tag, or carries `<~>` fields |
| `tag_duplicate` | error | the same tag appears in more than one block |
| `updatedb_forbidden` | error | a `UPDATEDB` line in the file |
| `example_wrapper` | error | `[example]` / `[\example]` in a line (Space Chatter syntax) |
| `attribution_missing` | error | family block has no two-line attribution pair directly above its tag |
| `attribution_invalid` | error | pair is not the two-line form or `Authored-By` does not name the skill |
| `tag_conflict` | error | (`--live` only; push refuses similarly) an owned tag has a live block without this skill's attribution |
| `replace_unexpected` | error | `REPLACE` when `replace_shipped` is false |
| `replace_missing` | error | `replace_shipped` true but the block has no `REPLACE` first content line |
| `replace_position` | error | `REPLACE` after the first content line or repeated |
| `voice_shape` | error | plain tag carries a voice tag; voice-led line does not start with an allowed voice; mixed allows both |
| `voice_unknown` | error / warning | voice name not allowed for the tag (warning when master missing) |
| `voice_name` | error | voice name contains whitespace |
| `filter_unknown` | error | unknown `(name)` filter marker |
| `filter_position` | error | filter marker before the first voice tag on a line carrying a voice tag |
| `filter_missing` | error | `@SocialSpaceChatterAds` / `@SocialSpaceTopicalAnnouncements*` line lacks `(forcetannoy)` |
| `filter_banned` | error | `(allbusiness)` in generated content |
| `probability_forbidden` | error | `{N}` prefix outside `@StationChatterMisc`, or malformed prefix |
| `token_unknown` | error / warning | token not in the event's allowed set (warning when master missing) |
| `count_tag` | error | content line count for a tag differs from its effective target; block present for target 0; required target missing |
| `duplicate` | error | exact duplicate content line within a tag |
| `banned_word` | error | a configured banned word appears (whole-word, case-insensitive) |
| `canon_meta` | error | a canon meta-term appears while `canon_as_reality` is true |
| `ascii` | error | non-ASCII or control character in a content line |
| `master_missing` | warning | SpeechExtensions master file absent; token/voice checks degrade to the wiki and snapshot sets |
