# Writing brief: conversations that make sense

The quality bar is that every conversation **makes sense**: a coherent,
in-character exchange where each line answers the previous one and station
control sounds like traffic control. Mechanical checks cannot prove that, so
the judgement check is the "make sense" checklist below plus the independent
review ([`review.md`](review.md)). Format rules are in
[`format.md`](format.md); where facts may come from is in
[`lore-sources.md`](lore-sources.md).

## The "make sense" checklist

Read every conversation against every item before it leaves your hands.

1. **Each reply responds to the previous line.** Every answer addresses what
   was just said; the exchange moves because of what the previous speaker
   said.
2. **No non-sequiturs.** No line that could be pasted into any other
   conversation, no abrupt topic jump without a bridge, no comment that
   ignores what was just said.
3. **A complete exchange with a natural close.** Every conversation starts
   for a reason and ends when the exchange is finished; no line that leaves
   the other speaker owing a reply, no abrupt stop mid-thought.
4. **Clear speaker purpose.** Every speaker is after something in the
   exchange: a pad, a clearance, a delay, a clarification, a warning.
5. **Station control sounds like traffic control.** Procedural, clipped and
   functional: clearances, vectors, pad assignments, holds, traffic
   advisories, refuelling and repair notes. Not a tour guide, not a chatty
   friend.
6. **Ships are distinct operators.** A trader, miner, bounty hunter, passenger
   ship, explorer, hauler and patrol ship should not sound interchangeable;
   vary role, concerns, register and rhythm across `[<ship1>]`–`[<ship4>]`.
   Who says what should make sense for the operator's role.
7. **Token substitution fitness.** Read every line aloud with plausible
   values: substitute real-ish names, stations, ship names, fuel levels and
   star systems and the sentence must still read naturally. No doubled nouns
   ("the `<stationname>` station"), no token in a grammatical slot it does not
   fit, no literal where a token belongs, no invented token.
8. **Theme and lore fidelity.** Each conversation belongs to its assigned
   theme, uses that theme's description and lore, and stays consistent with
   the lore sources. Never invent a fact to fill a gap.
9. **Canon as reality.** Elite Dangerous canon is literal reality: no fourth
   wall, and no game, player, simulation, NPC, respawn, gameplay or developer
   words (the exact list is in [`format.md`](format.md)).
10. **Tone and banned words.** Match the configured tone and avoid every
    configured banned word (case-insensitive whole word).
11. **Variety and no repeated jokes.** No repeated premises, punchlines or
    phrasings across blocks; vary openings, cadence, ship roles and outcomes.
    The validator catches exact duplicates only; near-duplicates are a review
    finding.
12. **ASCII.** Every dialogue line is printable ASCII (0x20–0x7E): plain
    apostrophes and hyphens, no smart quotes, em dashes, ellipsis characters
    or accented letters.
13. **Turn bounds.** Every block's speaker-line count is within
    `[min_turns, max_turns]`; total blocks equal `total_conversations`; each
    theme's count equals its resolved target. Every line is
    `[<speaker>] message` with a speaker from `[<ship1>]`–`[<ship4>]` or
    `[<stationname>]`.

## Token substitution fitness

Allowed tokens are the wiki tokens (`<cmdrname>`, `<cmdraddress>`,
`<myshipname>`, `<fuellevels>`, `<starsystem>`, `<randomstarsystem>`,
`<stationname>`, `<fcCaptain>`) plus the master-file tokens the validator
observes (`<callsign>`, `<othercallsign>`, `<flightnum>`,
`<localdestination>`, `<mycallsign>`, `<shipcorporation>` in the 2026-12
master). Use them where the sentence still works when the value is
substituted:

- `<cmdrname>` — the player is addressed by name, or spoken about by name;
  `<cmdraddress>` — a formal address to the commander.
- `<myshipname>` — the ship's name, the subject of a sentence about the ship.
- `<starsystem>` — the current system; `<randomstarsystem>` — some other
  system; `<stationname>` — the station's name.
- `<fuellevels>` — the fuel quantity; `<fcCaptain>` — the fleet carrier's
  captain.
- `<callsign>` — a ship's callsign; `<othercallsign>` — another ship's
  callsign; `<flightnum>` — a flight number; `<localdestination>` — a local
  destination; `<mycallsign>` — the player's own callsign;
  `<shipcorporation>` — a corporation name.

Read every line aloud with plausible values; if a value breaks the grammar or
reads awkwardly, rewrite the line. Tokens resolve case-insensitively, but
generated content writes the canonical lowercase spellings.

## Canon as reality

When `canon_as_reality` is true (the default), treat Elite Dangerous canon as
literal reality: the speakers live in the galaxy, not in a game. Write no
fourth-wall moment and use none of the meta-terms banned by the validator:
`Elite Dangerous`, `game`, `gamer`, `gaming`, `player`, `players`,
`simulation`, `simulated`, `NPC`, `NPCs`, `respawn`, `gameplay`, `developer`,
`developers`. A ship is never a "player"; traffic is never "NPCs"; nothing is
a "simulation".

## Sample sizes and turn bounds

- Preview: 1–2 sample conversations per major theme, approved before the full
  run.
- Full set: exactly the manifest theme targets (fixed counts plus resolved
  percentages), summing to `total_conversations`; every block carries a theme
  and provenance.
- Each block: between `min_turns` and `max_turns` speaker lines, inclusive.
- Never pad the count with filler blocks: a block that does not make sense
  fails review.

## Good example

```
[example]
[<ship1>] Traffic control, this is <callsign>, inbound from <starsystem> requesting a pad for a <myshipname>.
[<stationname>] <callsign>, traffic control. Offer pad two in the inner ring. Hold at twelve kilometres until the outbound hauler clears the slot.
[<ship1>] Pad two, twelve kilometres, holding. <myshipname> is running light on fuel, so a refuel on arrival would be appreciated.
[<stationname>] Copy, <callsign>. Pad two is yours after the hauler. Refuel truck will meet you at the pad; keep your beacon on.
[\example]
```

Why it works: the request is answered with a pad and a hold; the ship's
second line replies to the hold and adds a fuel request; the controller
answers with the clearance and a concrete next step; the exchange closes
naturally. Station control sounds like traffic control, the ship has a clear
purpose, and every token reads naturally once substituted.

## Bad example

```
[example]
[<ship1>] Traffic control, this is <callsign>, requesting a landing pad for a <myshipname>.
[<stationname>] Have you ever considered that the Thargoids might just want a hug?
[<ship1>] Anyway, my fuel is fine.
[\example]
```

Why it fails: the station's first line is a non-sequitur that ignores the
request (it does not answer the previous line); the ship's reply ignores the
station and changes the subject; there is no natural close; station control
does not sound like traffic control; every speaker's purpose is unclear.

Two more failures worth catching:

- **Token fitness:** `[<ship2>] I flew my <myshipname> ship to the
  <stationname> station yesterday.` — substitutes to "my *Vulture* ship to the
  *Abraham Lincoln* station", doubled nouns; write `<myshipname>` and
  `<stationname>` without the noun after them.
- **Canon as reality:** `[<ship3>] This game spawns so many players at this
  station.` — `game` and `players` are canon meta-terms, and the line breaks
  the fourth wall.
