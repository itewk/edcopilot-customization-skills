# Lore sources

Conversations grounded in lore need facts to stand on. These are the sources
to check before writing; when sources disagree, say so and let the player
decide, and never invent a fact to fill a gap. Writing guidance is in
[`writing-brief.md`](writing-brief.md); the interview asks for each theme's
lore notes ([`interview.md`](interview.md)); the format rules are in
[`format.md`](format.md).

## Local context repository

The content repository is the first source and the one the player curates:

- `context/systems/*.md` — the system dossiers: names, stations, factions,
  bodies, identities, plot threads and local history written for the
  player's colonisation systems.
- `context/systems/all.rules.toml` — house rules, including the lore and
  content policy the conversations must respect.
- `context/space-chatter/` — the skill's own notes: the rules file's theme
  descriptions and `lore` strings, plus any lore notes kept beside the rules
  and manifest.
- `context/station-events/` — the station-events family's own notes: the
  events rules file's three events quantities; the shared theme descriptions
  and `lore` strings live in the Space Chatter rules file at
  `context/space-chatter/edcopilot-space-chatter.rules.json` (see
  [`events-interview.md`](events-interview.md) and
  [`events-format.md`](events-format.md)).
- existing conversation content
  (`generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt` and its
  manifest) — what has already been said, so new blocks stay continuous with
  it and do not contradict or repeat it.
- existing station-events content
  (`generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`) — what
  the events family has already said, so new lines stay continuous with it
  and do not contradict or repeat it.

## The player's play history

Ask the player what they have actually seen and done: systems visited,
factions and powers they have met, colonisation projects, fleet carriers,
conflicts and discoveries. Their account is ground truth for their galaxy;
when a dossier and the player disagree, ask which is current and follow their
answer.

## Stable Elite Dangerous canon

Long-standing Elite Dangerous canon is safe background: the Federation, the
Empire and the Alliance; the Powers; the Pilots Federation; Thargoids and
Guardians as established setting history; station and ship manufacturers;
colonisation, fleet carriers, engineering and the fuel scoop as ordinary
galaxy life. Use it for texture, not for specific claims you cannot verify:
anything concrete (a system's status, a faction's leader, an event's outcome)
comes from the context repository or the player.

## Never invent facts

- Never invent specific names, dates or events: no made-up system names,
  station names, commanders, factions, dates, battle outcomes or quotes.
- If a line needs a fact you do not have, ask the player or check the sources
  above; or write the line with a token or general phrasing instead.
- Where sources disagree, say so and let the player decide.
- Keep each theme's `lore` text and the conversations consistent with the
  sources: the reviewer checks lore accuracy ([`review.md`](review.md)).

## Out of scope: Galnet and news

Galnet- or news-driven chatter is out of scope for this skill: it makes no
network calls and has no article recency or article awareness. A separate
future skill will handle Galnet/news-driven chatter. This skill keeps its
rules and interview structure source-agnostic enough to coexist with it, but
builds no fetching, recency or article awareness.
