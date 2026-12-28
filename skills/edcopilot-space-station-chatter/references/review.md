# Independent review

The validator proves mechanical rule compliance; it cannot prove that the
conversations make sense, stay in character, are lore-accurate, fit their
tokens, avoid near-duplicates, or respect the tone. The independent review is
the judgement gate. It is separate from the session that wrote the content so
the author's blind spots are not the only reader. Related references:
[`format.md`](format.md), [`writing-brief.md`](writing-brief.md),
[`lore-sources.md`](lore-sources.md), [`workflow.md`](workflow.md).

## Dispatch

Dispatch a reviewer with **fresh context** — a fresh reviewer subagent where
the harness has one — using the filled-in
[`assets/reviewer-prompt.md`](../assets/reviewer-prompt.md). Never review the
content in the session that wrote it, and never let the author approve their
own work. Fill in the template's placeholders with:

- the rules file, `context/space-chatter/edcopilot-space-chatter.rules.json`;
- the manifest,
  `context/space-chatter/edcopilot-space-chatter.manifest.json` (per-block
  provenance);
- the generated family file,
  `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`;
- [`references/format.md`](format.md);
- [`references/writing-brief.md`](writing-brief.md);
- [`references/lore-sources.md`](lore-sources.md) (for the lore themes).

The reviewer reads those files first, then evaluates **every conversation**
in the generated file — not a sample.

## Checklist

Mechanical rule compliance (the same rules `edcsc.py validate` enforces):

- `[example]`/`[\example]` structure, allowed speakers in lowercase,
  `[<speaker>] message` line shape, leading conditions;
- every token resolves and fits its substitution (token fitness);
- no comment lines and no `REPLACE` line in the generated file
  (`comment_forbidden` / `replace_forbidden`; provenance is in the manifest);
- ASCII dialogue, turn bounds per block, exact total and theme targets;
- banned words and canon meta-terms;
- no duplicate blocks.

Judgement (the reason the review exists):

- **makes sense** — each reply responds to the previous line, no
  non-sequiturs, a complete exchange with a natural close, clear speaker
  purpose;
- **characterisation** — station control sounds like traffic control; ships
  are distinct operators; each voice is in character;
- **lore accuracy** — facts agree with the rules' lore and the lore sources;
  nothing is invented;
- **token fitness** — read each line aloud with plausible values; no doubled
  nouns or broken grammar;
- **duplication** — no near-duplicates or repeated jokes;
- **tone** — matches the configured tone and banned words;
- **canon as reality** — no fourth wall, no game/player/simulation language.

## Findings format

Every finding carries:

- **Severity:** `Critical`, `Important` or `Minor`;
- **Conversation:** the conversation number (with the block and line numbers);
- **Issue:** what is wrong and why;
- **Fix:** a concrete suggested fix.

Severity guide:

- **Critical** — breaks a mechanical rule, contradicts canon or lore, is
  unusable, or the conversation does not make sense.
- **Important** — a judgement defect: characterisation, lore accuracy, token
  fitness, near-duplication, tone, canon as reality.
- **Minor** — polish only; the content works without it.

The review ends with exactly one verdict line: `Verdict: PASS` or
`Verdict: CHANGES REQUIRED`. `PASS` means no Critical or Important findings;
`CHANGES REQUIRED` means at least one such finding exists.

## Fix loop

1. Fix every Critical and Important finding (Minor findings are discretionary
   unless the human asks for them). Edit the payload and re-run
   `edcsc.py write --payload <file>`, then re-run `edcsc.py validate`.
2. Re-review the revised generated file with a fresh reviewer and the same
   prompt.
3. Repeat, with at most 3 review rounds in total. If findings remain after 3
   review rounds, stop and present the unresolved findings — severity,
   conversation, line numbers, issue and evidence — to the human, and let
   them decide: accept, adjust the rules, or change the content. Never push
   over an unresolved Critical or Important finding without the human's
   explicit acceptance.

## Events review

The SpeechExtensions station-events family has its own reviewer template,
[`assets/events-reviewer-prompt.md`](../assets/events-reviewer-prompt.md),
and its own inputs: the merged rules document (`edcsc.py events rules show`),
the events rules file
(`context/station-events/edcopilot-space-station-chatter.events.rules.json`),
the shared Space Chatter rules file
(`context/space-chatter/edcopilot-space-chatter.rules.json`, which holds the
shared creative-direction rules), the `edcsc.py events rules targets` output
(the per-tag table and the shared theme phrase quotas — pass this to the
reviewer so a reviewer without a shell still gets the quotas), the generated
events family file
(`generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`),
[`references/events-format.md`](events-format.md),
[`references/events-writing-brief.md`](events-writing-brief.md) and
[`references/lore-sources.md`](lore-sources.md). The reviewer reads those files
first, then evaluates **every tag block** in the generated events file (not a
sample) with the same mechanical-plus-judgement split, the same severities
and the same verdicts:

- mechanical compliance (the same rules `edcsc.py events validate` enforces):
  block attribution and tag, shapes, allowed voices and tokens, filters and
  `(forcetannoy)`, `{N}` only in `@StationChatterMisc`, ASCII, per-tag counts,
  banned words, canon meta-terms and no duplicates;
- judgement: each line fits its event, voices in character, a dialogue reads
  as an exchange, lore accuracy, token fitness, near-duplicates, theme
  balance, tone and canon as reality.

Findings carry Severity, Tag, Line, Issue and Fix; the verdict is
`Verdict: PASS` or `Verdict: CHANGES REQUIRED`. Fix Critical and Important
findings, re-run `edcsc.py events write --payload <file>` and
`edcsc.py events validate`, then re-review; at most 3 review rounds, after
which the human decides. The Space Chatter prompt and inputs above stay the
default for the Space Chatter family.

## Fallback without a subagent tool

When the harness has no subagent tool, the independent review still happens:

- open a **fresh session** (a new conversation with no authoring context) and
  give it the filled-in `assets/reviewer-prompt.md`; or
- when no fresh session is available, do an **explicit checklist** pass: read
  the generated file against every item in the checklist above and record
  each finding in the findings format, stating that the fallback was used.

The fallback is never silent self-approval: an author reviewing its own
output must say so, follow the explicit checklist, and still stop at the
review gate for the human's decision. Never report a `PASS` verdict that was
not produced by a review.
