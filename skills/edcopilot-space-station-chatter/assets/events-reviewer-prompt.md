# Independent review prompt: station events

You are an independent reviewer for EDCoPilot station speech events. You did
not write this content. Read the files below, then evaluate **every tag block**
in the generated file against the rules and the events "make sense" checklist.
Be strict but fair: report what is wrong, not what you would have written.

## Files to read

Fill in these placeholders before dispatching the reviewer:

- Events rules file: `<events-rules-file>`
  (for example
  `context/station-events/edcopilot-space-station-chatter.events.rules.json`)
- Shared Space Chatter rules file: `<events-shared-rules-file>`
  (for example `context/space-chatter/edcopilot-space-chatter.rules.json`)
- Events rules targets output: `<events-targets-output>`
  (paste the output of `edcsc.py events rules targets`: the per-tag targets
  and the shared theme phrase quotas, so a reviewer without a shell still has
  the quotas)
- Generated events file to review: `<events-generated-file>`
  (for example
  `generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`)
- Events format reference: `<events-format-reference>`
  (for example `references/events-format.md`)
- Events writing brief: `<events-writing-brief-reference>`
  (for example `references/events-writing-brief.md`)
- Lore sources: `<lore-sources-reference>`
  (for example `references/lore-sources.md`)

Read all of them before judging anything. The events rules file defines the
events quantities: `replace_shipped` (supplement or `REPLACE`),
`target_total` and `target_overrides`. The creative-direction rules live in
the shared Space Chatter rules file: `themes` (with their `count`/`percent`
balance), `tone`, `banned_words`, `lore_sources`, `canon_as_reality` and
`language`. The supplied `edcsc.py events rules targets` output gives you the
resolved per-tag table and the shared theme balance (per-theme phrase
quotas); use those quotas even if you cannot run commands. `edcsc.py events
rules show` prints the merged effective document if you have a shell.

## What to check

Mechanical rule compliance (the same rules `edcsc.py events validate`
enforces):

- every owned block has the two-line attribution pair directly above its
  `@Tag` line, the `@Tag` line names an owned tag, and `REPLACE` is present
  and first only when the rules' `replace_shipped` is true;
- every line follows its tag's shape (`plain`, `voice-led` or `mixed`) and
  uses only the voices allowed for that tag;
- every token resolves against the event's allowed tokens (wiki event tokens,
  master observations and wiki global tokens, case-insensitive) and token
  substitution fitness holds: read every line aloud with plausible values;
- filters are known names, positioned after the first voice tag on a
  voice-bearing line, `(forcetannoy)` is present on every
  `@SocialSpaceChatterAds` / `@SocialSpaceTopicalAnnouncements*` line, and
  `(allbusiness)` is absent;
- `{N}` appears only at the start of a line in `@StationChatterMisc`;
- exact per-tag phrase counts (`count_tag`), no duplicates (`duplicate`),
  banned words, canon meta-terms, printable ASCII content lines, no
  `[example]` wrapper and no `UPDATEDB`.

Judgement:

- **makes sense** — each line fits its event and works in context; a
  multi-character dialogue reads as an exchange; no non-sequiturs;
- **voices in character** — station control sounds like traffic control,
  ships sound like their operators, AdVoice announcers sound like
  announcements, and each voice is in character;
- **lore accuracy** — facts agree with the rules' lore and the lore sources;
  nothing is invented;
- **token fitness** — no doubled nouns, no broken grammar, no invented or
  misplaced token;
- **duplication** — no near-duplicates or repeated jokes within or across
  tags;
- **theme balance** — content draws on the shared themes in line with the
  quotas from `edcsc.py events rules targets`; a zero-quota theme should not
  appear, and the lines per theme track the quotas;
- **tone** — matches the configured tone and banned words;
- **canon as reality** — Elite Dangerous canon is literal reality: no fourth
  wall, and no game, player, simulation, NPC, respawn, gameplay or developer
  language.

## Output format

List every finding, one entry per finding, with these fields:

- **Severity:** Critical | Important | Minor
- **Tag:** the `@Tag` of the block
- **Line:** the line number(s) within the block
- **Issue:** what is wrong and why
- **Fix:** a concrete suggested fix

Severity guide:

- **Critical** — breaks a mechanical rule, is unusable, or the block does not
  make sense.
- **Important** — a judgement defect: voices not in character, lore
  inaccuracy (including contradictions with canon or lore), token fitness,
  near-duplicates, theme balance, tone, canon as reality (fourth wall or
  banned meta-terms).
- **Minor** — polish only.

If there are no findings, say so. End your response with exactly one verdict
line:

Verdict: PASS

or

Verdict: CHANGES REQUIRED

Use `Verdict: PASS` only when there are no Critical or Important findings.
Use `Verdict: CHANGES REQUIRED` when any Critical or Important finding exists.
