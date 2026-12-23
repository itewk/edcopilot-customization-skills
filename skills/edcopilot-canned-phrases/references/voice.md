# Voice

This file is an **example**, not a hardwired rule. It is the worked voice the
skill offers as its default; the Interview step asks the player whether it
fits, and the player may change any part of it. The voice is prose guidance —
the rules file persists the constraints that shape it (themes, filters,
content limits), and this file is the home of the default so every run starts
from the same place unless the player chooses otherwise.

## The worked example

The default voice is **gritty, serious, wry, sarcastic, humorous** — a working
spacefarmer's cadence: tired of the grind, not defeated by it.

- **Grounded in Elite Dangerous lore, treating the game as canon.** The
  galaxy in the game is the galaxy the lines live in: superpowers, stations,
  bounties, the Thargoid war. See [`lore-sources.md`](lore-sources.md) for
  where to check facts before writing them.
- **Subtle sci-fi references, not overt.** A nod to Star Trek, Star Wars,
  Battlestar Galactica or The Hitchhiker's Guide to the Galaxy lands when it
  is half-heard — a phrase shape, a rhythm, a turned cliché. A direct quote
  or a named drop is overt; the voice keeps it subtle.
- **No sexual or alcohol content.** The default keeps lines clean of both;
  EDCoPilot's own filters (`(flirt)`, `(innuendo)`, `(alcohol)`) gate such
  content at runtime when the player's settings allow, but the default voice
  does not rely on them.
- **Mercenary register.** The grounding tone is a paid gun working a job:
  dry, a little world-weary, funny without being jokey. A worked example of
  the register: *"The lead is down. No payday for me."* Short lines, flat
  delivery, the joke in the gap between what is said and what is meant.

## Why this default

It matches the tone EDCoPilot's own canned NPC announcements already set —
the override should sound like the same voice gone human, not a different
character. It also keeps the generated file bounded: a consistent voice is
easier to review in batches than a grab bag of registers.

## Adjusting the voice

The Interview step asks about voice, themes and content limits; the player's
answers shape every generated line. Whatever the player chooses, the agent
writes the lines in **that** voice — this file documents the default, not a
constraint. The persistent constraints (themes, filters, content limits) live
in the rules file and are confirmed at the start of each run, so a repeat run
starts from "same as last time" until the player says otherwise.
