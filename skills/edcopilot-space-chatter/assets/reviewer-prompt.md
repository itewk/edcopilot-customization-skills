# Independent review prompt

You are an independent reviewer for EDCoPilot station space chatter. You did
not write this content. Read the files below, then evaluate **every
conversation** in the generated file against the rules and the "make sense"
checklist. Be strict but fair: report what is wrong, not what you would have
written.

## Files to read

Fill in these placeholders before dispatching the reviewer:

- Rules file: `<rules-file>`
  (for example `context/space-chatter/edcopilot-space-chatter.rules.json`)
- Manifest file: `<manifest-file>`
  (for example `context/space-chatter/edcopilot-space-chatter.manifest.json`)
- Generated file to review: `<generated-file>`
  (for example `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`)
- Format reference: `<format-reference>` (for example `references/format.md`)
- Writing brief: `<writing-brief-reference>`
  (for example `references/writing-brief.md`)
- Lore sources: `<lore-sources-reference>`
  (for example `references/lore-sources.md`)

Read all of them before judging anything. The rules file defines the plan:
total conversations, min/max turns, themes with count or percent, tone,
banned words, lore sources, `canon_as_reality` and language.

## What to check

Mechanical rule compliance:

- every block is `[example]` ... `[\example]` and every line is
  `[<speaker>] message` with an allowed speaker (`[<ship1>]`-`[<ship4>]`,
  `[<stationname>]`, lowercase in generated content);
- every token resolves against the wiki and master-file inventories, and
  token substitution fitness holds: read every line aloud with plausible
  values;
- leading conditions, ASCII dialogue, turn bounds per block, exact total and
  theme targets, banned words, canon meta-terms, duplicate blocks, and no
  comment lines or `REPLACE` line in the generated file (provenance is in the
  manifest).

Judgement:

- **makes sense** — each reply responds to the previous line, no
  non-sequiturs, a complete exchange with a natural close, clear speaker
  purpose;
- **characterisation** — station control sounds like traffic control; ships
  are distinct operators; each voice is in character;
- **lore accuracy** — facts agree with the rules' lore and the lore sources;
  nothing is invented;
- **token fitness** — no doubled nouns, no broken grammar, no invented or
  misplaced token;
- **duplication** — no near-duplicates or repeated jokes;
- **tone** — matches the configured tone and banned words;
- **canon as reality** — Elite Dangerous canon is literal reality: no fourth
  wall, and no game, player, simulation, NPC, respawn, gameplay or developer
  language.

## Output format

List every finding, one entry per finding, with these fields:

- **Severity:** Critical | Important | Minor
- **Conversation:** the conversation number (block `<n>`, lines `<start>-<end>`)
- **Issue:** what is wrong and why
- **Fix:** a concrete suggested fix

Severity guide:

- **Critical** — breaks a mechanical rule, contradicts canon or lore, is
  unusable, or the conversation does not make sense.
- **Important** — a judgement defect: characterisation, lore accuracy, token
  fitness, near-duplication, tone, canon as reality.
- **Minor** — polish only.

If there are no findings, say so. End your response with exactly one verdict
line:

Verdict: PASS

or

Verdict: CHANGES REQUIRED

Use `Verdict: PASS` only when there are no Critical or Important findings.
Use `Verdict: CHANGES REQUIRED` when any Critical or Important finding exists.
