# Lore sources

Fleet-carrier chatter grounded in the carrier's character needs facts to stand
on. These are the sources to check before writing; when sources disagree, say
so and let the player decide, and never invent a fact to fill a gap. Writing
guidance is in [`writing-brief.md`](writing-brief.md); the interview asks for
each theme's and plot's lore notes ([`interview.md`](interview.md)); the
format rules are in [`format.md`](format.md).

## This skill's own rules

The fleet-carrier rules file is this skill's first lore source and is not
shared with Space Chatter:

- `context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json` —
  its `lore_sources` list names the sources the player has chosen; its
  `themes` carry a `description` and `lore` string for the world and tone of
  the carrier; its `plots` carry a `description` and `lore` string for the
  running storylines and gags. Keep every line consistent with those texts.

## Owner-side and visitor lanes

Owner-side events (the 9 owner events and the 4 own-FC social events) carry
the owner's carrier plots, crew lore and running gags. Visitor events (the 30
`*VIP`/`*Wingman`/`*Squadron`/`*Faction`/`*Standard` tags at other
commanders' carriers) use the general universe themes and lore of Elite
Dangerous: draw on stable canon and the general setting, not the owner's
carrier plots or crew lore, unless `visitor_plots` is true. Never invent facts
for either lane.

## Local context repository

The content repository is the source the player curates:

- `context/systems/*.md` — the system dossiers: names, stations, factions,
  bodies, identities, plot threads and local history written for the player's
  systems.
- `context/systems/all.rules.toml` — house rules, including the lore and
  content policy the lines must respect.
- `context/fleet-carrier-events/` — this skill's own notes beside the rules
  file, if the player keeps any.
- existing fleet carrier content
  (`generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`) —
  what has already been said, so new blocks stay continuous with it and do
  not contradict or repeat it.
- existing sibling content in the shared live SpeechExtensions file (station
  events, system content, canned phrases) — context for what else is heard in
  the same galaxy, never edited by this skill's push.

## The player's play history

Ask the player what they have actually seen and done with their carrier:
where it has been, who crews it, what departments they favour, which systems
and factions it serves, and what running stories they want aboard. Their
account is ground truth for their carrier and galaxy; when a dossier and the
player disagree, ask which is current and follow their answer.

## Stable Elite Dangerous canon

Long-standing Elite Dangerous canon is safe background: the Federation, the
Empire and the Alliance; the Powers; the Pilots Federation; Thargoids and
Guardians as established setting history; fleet carrier operations, tritium
fuel, Universal Cartographics, Vista Genomics and Pioneer Supplies as ordinary
galaxy life. Use it for texture, not for specific claims you cannot verify:
anything concrete (a system's status, a faction's leader, an event's outcome)
comes from the context repository or the player.

## Sci-fi media is tone inspiration only

Science-fiction shows and books (for example The Expanse, Firefly, Star Trek
and Battlestar Galactica) are tone inspiration only, per the default `tone`
rule. They are never a lore fact source and never a source of direct
references: do not quote them or name-drop their characters, ships, factions
or places, and never write crossovers. Elite Dangerous is the only reality.

## Journals are a service inventory, not a lore source

The Elite Dangerous journals are a read-only service inventory source, not a
lore source. The skill scans them (via `edcfc.py carrier-services`) only to
detect which service modules are installed on the commander's own carrier;
journals are never written and are never a source for names, dates, events or
other lore facts. Installed services come from the confirmed rules
(`installed_services` in this skill's rules file, confirmed by the human in
the interview), not from the journals directly.

## Never invent facts

- Never invent specific names, dates or events: no made-up system names,
  station names, commanders, factions, dates, battle outcomes or quotes.
- If a line needs a fact you do not have, ask the player or check the sources
  above; or write the line with a token or general phrasing instead.
- Where sources disagree, say so and let the player decide.
- Keep each theme's and plot's `lore` text and the generated lines consistent
  with the sources: the reviewer checks lore accuracy ([`review.md`](review.md)).
