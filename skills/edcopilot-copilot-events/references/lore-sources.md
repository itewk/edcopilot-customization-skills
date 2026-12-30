# Lore sources

Copilot-event lines grounded in the profile's world need facts to stand on.
These are the sources to check before writing; when sources disagree, say so
and let the player decide, and never invent a fact to fill a gap. Writing
guidance is in [`writing-brief.md`](writing-brief.md); the interview asks for
the profile's personality and each theme's lore notes ([`interview.md`](interview.md));
the format rules are in [`format.md`](format.md); the reviewer checks lore
accuracy ([`review.md`](review.md)).

## This profile's own rules

The selected profile's rules file is this skill's first lore source:

- `context/copilot-events/profiles/<slug>.json` — its `lore_sources` list
  names the sources the player has chosen; its `themes` carry a `description`
  and `lore` string for the world and tone of the profile; its `personality`
  and `tone` describe who Edie is and how Edie speaks. Keep every line
  consistent with those texts.

## Local context repository

The content repository is the source the player curates:

- `context/systems/*.md` — the system dossiers: names, stations, factions,
  bodies, identities, plot threads and local history written for the player's
  systems.
- `context/systems/all.rules.toml` — house rules, including the lore and
  content policy the lines must respect.
- `context/copilot-events/` — this skill's own profile files and any notes the
  player keeps beside them.
- existing copilot events content
  (`generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`) —
  what this profile has already said, so new blocks stay continuous with it
  and do not contradict or repeat it.
- existing sibling content in the shared live SpeechExtensions file (station
  events, system content, canned phrases, fleet-carrier events) — context for
  what else is heard in the same galaxy, never edited by this skill's push.

## The player's play history

Ask the player what they have actually seen and done: their commander's
story, their ship and fleet, the places they have been, the factions and
Powers they favour, and the tone they want their ship AI to have. Their
account is ground truth for their galaxy; when a dossier and the player
disagree, ask which is current and follow their answer.

## Stable Elite Dangerous canon

Long-standing Elite Dangerous canon is safe background: the Federation, the
Empire and the Alliance; the Powers; the Pilots Federation; Thargoids and
Guardians as established setting history; starports, fleet carriers, tritium
fuel, Universal Cartographics, Vista Genomics and Pioneer Supplies as ordinary
galaxy life. Use it for texture, not for specific claims you cannot verify:
anything concrete (a system's status, a faction's leader, an event's outcome)
comes from the context repository or the player.

## Never invent facts

- Never invent specific names, dates or events: no made-up system names,
  station names, commanders, factions, dates, battle outcomes or quotes.
- If a line needs a fact you do not have, ask the player or check the sources
  above; or write the line with a token or general phrasing instead.
- Where sources disagree, say so and let the player decide.
- Keep each theme's `lore` text and the generated lines consistent with the
  sources: the reviewer checks lore accuracy ([`review.md`](review.md)).

## User-defined tokens are out of scope

User-defined tokens are **out of scope** for this skill: `@RandomShipName`,
tag pools and other user-defined tokens are not authored, and lines do not
depend on them existing in the live file. Do not invent a user-defined token
or write a helper-token reference; use only the documented and
master-observed event tokens and the wiki global tokens
([`format.md`](format.md)).
