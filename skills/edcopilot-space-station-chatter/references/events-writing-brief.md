# Writing brief: station events that make sense

The quality bar is that every station-event phrase or dialogue **makes
sense**: a line that fits its event, sounds in character, uses its tokens
naturally and follows the master's shape. Mechanical checks cannot prove
that, so the judgement check is the "make sense" checklist below plus the
independent review ([`review.md`](review.md)). Format rules are in
[`events-format.md`](events-format.md); where facts may come from is in
[`lore-sources.md`](lore-sources.md); the workflow is in
[`events-workflow.md`](events-workflow.md).

## The "make sense" checklist

Read every tag block against every item before it leaves your hands.

1. **Each line fits its event.** A docking request is a ship asking station
   control for clearance; a pad excuse is an apology for a delay; an
   under-attack line is an emergency; an ad advertises something; a
   construction line is about a build site. A line that could be pasted into
   any other tag fails this item.
2. **Voices in character.** Station control sounds procedural and clipped;
   ships sound like their operators (trader, miner, hauler, explorer,
   passenger ship); `AdVoice` announcers sound like station announcements;
   construction crews sound like a worksite. Each voice in a block must be in
   character for its tag.
3. **A dialogue reads as an exchange.** When a line carries multiple
   `[<voice>]` chunks, the reply answers the previous chunk: no non-sequitur,
   no line that ignores what was just said, a natural close.
4. **Token substitution fitness.** Read every line aloud with plausible
   values: substitute real-ish callsigns, commanders, stations, factions,
   destinations, post names and star systems, and the sentence must still read
   naturally. No doubled nouns ("the `<stationname>` station"), no token in a
   grammatical slot it does not fit, no literal where a token belongs, no
   invented token.
5. **Literal prose plus documented tokens.** Write literal prose with the
   per-event and wiki global documented tokens. Do not compose from the
   master's user-defined helper-token library (`<Thanks>`, `<IllCULater>`,
   `<Constructionsitethanks>` and the like): the validator permits helper
   names observed in the master but this version does not author against
   them. There is no helper-token library for generated content.
6. **Follow the master shape.** Respect the tag's shape class: `plain` means
   no voice tags at all; `voice-led` means every line begins with an allowed
   `[<voice>]` tag (no leading filter); `mixed` allows plain lines or lines
   with voice tags, including inline. Write voice names in the canonical
   lowercase spelling (`[<ship1>]`, `[<stationname>]`, `[<AdVoice2>]`).
7. **Filters.** Use known filter names only. On a line with a voice tag every
   filter marker follows the first voice tag; on a voice-less line a filter
   may lead the line. Every `@SocialSpaceChatterAds` /
   `@SocialSpaceTopicalAnnouncements*` line must carry `(forcetannoy)`.
   Docking/control lines may carry `(ignore_if_economy)`. Never use
   `(allbusiness)`.
8. **`{N}` probability prefix.** Allowed only at the start of a line in
   `@StationChatterMisc`, with N a positive integer. Never use `{N}` on any
   other tag.
9. **AdVoice numbering.** `@SocialSpaceChatterAds` uses `<AdVoice2>`–`<AdVoice6>`
   for ads, with `<AdVoice1>` only for station-announcement-style lines.
   `@SocialSpaceTopicalAnnouncements` uses `<AdVoice1>`–`<AdVoice7>`;
   `@SocialSpaceTopicalAnnouncementsPREVIOUS` uses `<AdVoice1>`–`<AdVoice9>`.
10. **No helper-token library.** Stick to literal prose and the documented
    per-event/global tokens; do not invent helper token names or rely on
    master helper tokens.
11. **Canon as reality.** Elite Dangerous canon is literal reality: no fourth
    wall, and no `Elite Dangerous`, `game`, `gamer`, `gaming`, `player`,
    `players`, `simulation`, `simulated`, `NPC`, `NPCs`, `respawn`,
    `gameplay`, `developer` or `developers` wording (the exact list is in
    [`events-format.md`](events-format.md)).
12. **Tone and banned words.** Match the configured tone and avoid every
    configured banned word (case-insensitive whole word).
13. **ASCII.** Every content line is printable ASCII (0x20–0x7E): plain
    apostrophes and hyphens, no smart quotes, em dashes, ellipsis characters
    or accented letters.
14. **No duplicates.** No duplicate phrase lines within a tag (the validator
    catches exact duplicates; near-duplicates and repeated jokes are a review
    finding). Vary premises, openings and cadence.

## Token substitution fitness

Allowed tokens come from the wiki event tokens, the master observations and
the wiki global tokens; every token resolves case-insensitively, and voice
tags are stripped before token scanning. Use `<callsign>` where a ship's
callsign belongs, `<cmdrname>` when the commander is addressed or named,
`<stationname>` for the station's name, `<localdestination>` for a local
destination, `<post>` for a post name, and so on — read every line aloud with
plausible values and rewrite anything that reads awkwardly.

## Canon as reality

When `canon_as_reality` is true (the default), treat Elite Dangerous canon as
literal reality: the speakers live in the galaxy, not in a game. Write no
fourth-wall moment and use none of the banned meta-terms listed in the
checklist above. A ship is never a "player"; traffic is never "NPCs"; nothing
is a "simulation".

## Sample sizes and counts

- **Preview:** 1–2 sample lines/dialogues per major tag, approved before the
  full run.
- **Full set:** exactly the resolved per-tag targets (`target_total`, or the
  first matching `target_overrides` count); a target of 0 excludes the tag.
  When `replace_shipped` is true the writer puts `REPLACE` as the first
  content line of every block — do not add it to payload `lines`.
- **Theme balance:** plan the lines per shared theme to the per-theme phrase
  quotas printed by `edcsc.py events rules targets`; a zero-quota theme
  should not appear. The events file has no mechanical theme field, so
  `edcsc.py events validate` does not check theme quotas — the independent
  reviewer checks the theme balance.
- **Never pad** the count with filler lines: a line that does not make sense
  fails review.

## Good example

```
@StationChatterDockingRequest
Control, this is <callsign>, inbound from <starsystem> and requesting docking clearance for <localdestination>.

@SocialSpaceChatterAds
[<AdVoice2>] (forcetannoy) Looking for a better price on your cargo? The station exchange is buying today.

@SocialSpaceChatter
[<ship1>] That queue at the commodity desk is moving slowly this morning. [<ship2>] It always does when a hauler parks at the wrong end of the concourse.

@ConstructionStationChatter
[<ship1>] Construction site, this is <callsign>, inbound with a full load of building supplies. [<stationname>] Copy, <callsign>. Dock at pad one and the site crew will start unloading as soon as you are down.
```

Why it works: each phrase is one line that fits its event — a multi-character
dialogue is one line with `[<voice>]` chunks, not several lines; the docking
request is a clear request to station control; the ad uses `<AdVoice2>` (an ad
voice) with `(forcetannoy)` after the voice tag; in the social and
construction lines the second `[<voice>]` chunk answers the first, so a single
phrase line reads as an exchange; the construction dialogue has distinct
voices and a natural close; every token reads naturally when substituted; no
line breaks canon or repeats another.

## Bad example

```
@SocialSpaceChatterAds
[<AdVoice1>] (forcetannoy) This game has so many players buying ships at this station!

@SocialSpaceTopicalAnnouncements
[<AdVoice1>] Station news: the bar is open.

@StationChatterDockingRequest
(ignore_if_economy)[<ship1>] Control, this is <callsign>, requesting a landing pad.

@StationChatterMisc
{01000} credits says I can land this game ship before you do, player!
```

Why it fails: `@SocialSpaceChatterAds` uses `<AdVoice1>` for an ad (reserved
for station-announcement-style lines) and says "game" and "players" — canon
meta-terms that break the fourth wall; `@SocialSpaceTopicalAnnouncements` lacks
the required `(forcetannoy)` (`filter_missing`); the plain
`@StationChatterDockingRequest` carries a voice tag (`voice_shape`), puts the
filter before the voice tag (`filter_position`) and the tag does not allow a
`ship1` voice; `@StationChatterMisc` uses a malformed probability prefix
(`probability_forbidden`), "the game ship" and "player" (`canon_meta`), and
reads as a non-sequitur rather than a station event. A line that ignores its
event or does not answer the exchange fails review even when the mechanical
checks pass.
