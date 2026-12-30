# Independent review

The validator proves mechanical rule compliance; it cannot prove that the
copilot-event lines make sense, sound in the personality's voice, fit their
events and special tag shapes, are lore-accurate, fit their tokens, avoid
near-duplicates, spread the filter mix, respect the tone, or honour the theme
balance. The independent review is the judgement gate. It is separate from the
session that wrote the content so the author's blind spots are not the only
reader. Related references: [`audit.md`](audit.md), [`format.md`](format.md),
[`writing-brief.md`](writing-brief.md), [`lore-sources.md`](lore-sources.md),
[`workflow.md`](workflow.md).

## Dispatch

Dispatch a reviewer with **fresh context** — a fresh reviewer subagent where
the harness has one — using the filled-in
[`assets/reviewer-prompt.md`](../assets/reviewer-prompt.md). The reviewer is
**never the session that wrote** the content (never the authoring session),
and never let the author approve their own work. Fill in the template's
placeholders with:

- the profile slug (`<profile-slug>`);
- the profile's rules file, `context/copilot-events/profiles/<slug>.json`;
- the rules show output (`edcpe.py rules show`: the twelve-key rules document);
- the rules targets output (`edcpe.py rules targets`: the per-tag targets, the
  theme balance and the filter balance — passed to the reviewer so a reviewer
  without a shell still has the quotas);
- the **filter-report output** (`edcpe.py filter-report`: per-filter usage,
  the setting eligibility rows and the silence warnings);
- the generated family file,
  `generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`;
- [`references/format.md`](format.md);
- [`references/writing-brief.md`](writing-brief.md);
- [`references/lore-sources.md`](lore-sources.md);
- [`references/audit.md`](audit.md).

The reviewer reads those files first, then evaluates **every tag block** in
the generated file — not a sample. If the reviewer subagent cannot run (no
subagent tool, or its model/provider is unreachable), use the fallback in
[Fallback when the reviewer cannot run](#fallback-when-the-reviewer-cannot-run).

## First-round sameness audit (required)

Round 1 of the review — a fresh set or a regenerated/rewritten set — begins
with a **per-tag sameness audit** before the general checklist below. For
every tag block, list the distinct idea behind each line (one short phrase per
line) and count them. A tag is **samey** when 2+ lines express the same idea
in different words, share the same opening/sentence template, or could be
swapped with another line without changing meaning.

The reviewer reports either `Sameness audit: all <N> tag blocks pass` or a
compact table:

| Tag | Lines | Distinct ideas | Verdict |
|---|---|---|---|

and raises a finding for each samey tag with Severity `Critical` (the block is
filler/padding), `Important` (lines interchangeable/repetitive) or `Minor`
(one mild repeat). Each finding carries the usual fields — Severity, Tag,
Line, Issue, Fix — and the Fix must name one or both remedies:

- (a) the suggested lower count, e.g.
  `reduce @Tag to <n> line(s) (rules target-add Tag <n>)`; and/or
- (b) specific variation levers: additional `personality` statements,
  `themes`, `tone`, or filter quotas (name specific filters as options the
  commander may accept — never assume the commander wants swearing/filtering;
  the commander decides).

## Checklist

Mechanical rule compliance (the same rules `edcpe.py validate` enforces):

- every owned block has the two-line attribution pair directly above its `@Tag`
  line, the `@Tag` line names an owned tag, and `REPLACE` is present and first
  only when `replace_shipped` is true;
- plain lines: every tag is plain, so no voice tags `[<voice>]` appear on any
  line (`voice_shape`);
- every token resolves against the tag's allowed tokens (per-tag wiki event
  tokens, filtered master snapshot tokens, wiki global tokens and live master
  observations; `$` is part of the token name; case-insensitive);
- delivery tokens: no `<STYLE:...>` and no emote token (`<LAUGH>`, `<SIGH>`,
  `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`, `<YAWN>`) appears
  (`delivery_token_forbidden`);
- filters: only the 21 wiki filters are used (`filter_unknown`); every filter
  sits in the leading filter chain at the start of the line
  (`filter_position`); each filter belongs to the profile's filter plan
  (`filter_unplanned`); and the lines carrying each planned filter match its
  quota (`filter_count`; the `filter-report` usage rows show actual vs
  planned);
- no probability prefix anywhere (`{N}` is forbidden: `probability_forbidden`),
  no `[example]`/`[\example]` (`example_wrapper`), no `UPDATEDB`
  (`updatedb_forbidden`), exact per-tag counts (`count_tag`), no duplicates
  (`duplicate`), banned words, canon meta-terms and printable ASCII content
  lines.

Judgement (the reason the review exists):

- **makes sense / event fit** — each line fits its event (a docking line is
  about docking, a discovery line is about the discovery, a death line is
  about the death); a line that could be pasted into any other tag fails; no
  non-sequiturs;
- **personality** — every line sounds like the profile's `personality` and
  `tone`: the same ship AI voice, relationship to the commander, humour and
  verbal tics throughout; `<shipAIName>` is used rather than a hardcoded name;
- **special shapes** — honour the tag shapes in
  [`writing-brief.md`](writing-brief.md): commander-address tags hold
  names/addresses not sentences; `@InsultsFor*` and `@InsultAdjectives` hold
  insult nouns and adjective fragments; `@Crime_stationTamperingMinor` is a
  gerund crime description, not a sentence; `@PowerSalute_*` and
  `@PowerComment_*` are salutes and opinions about powers; `@Event*` tags are
  short event one-liners; spaced tag names such as
  `@EventDropAtStation - Coriolis` keep their folder name;
- **token fitness** — no doubled nouns, no broken grammar, no invented or
  misplaced token; read every line aloud with plausible values;
- **delivery tokens** — none appear;
- **filter mix spread** — where quotas allow, each event carries a mix of the
  planned filters rather than bunching all filtered lines in one tag;
- **near-duplicates** — no near-duplicate lines or repeated jokes within or
  across tags;
- **theme balance** — lines draw on the themes in line with the quotas from
  `edcpe.py rules targets`; a zero-quota theme should not appear, and every
  line still belongs to a theme;
- **canon as reality** — when `canon_as_reality` is true (the default), no
  fourth wall and no game, player, simulation, NPC, respawn, gameplay or
  developer language;
- **tone and banned words** — matches the configured `tone` and `language`,
  and avoids every configured banned word (whole-word, case-insensitive);
- **probability** — no `{N}` prefix anywhere;
- **ASCII** — every content line is printable ASCII (0x20-0x7E);
- **lore accuracy** — facts agree with the rules' lore and the lore sources;
  nothing is invented.

## Findings format

Every finding carries:

- **Severity:** `Critical`, `Important` or `Minor`;
- **Tag:** the `@Tag` of the block;
- **Line:** the line number(s) within the block;
- **Issue:** what is wrong and why;
- **Fix:** a concrete suggested fix.

Severity guide:

- **Critical** — breaks a mechanical rule, contradicts canon or lore, is
  unusable, the block does not make sense, or a samey block is filler/padding.
- **Important** — a judgement defect: personality, event fit, special shapes,
  token fitness, delivery tokens, filter plan or mix spread, near-duplicates,
  samey/interchangeable lines, theme balance, tone, banned words, canon as
  reality.
- **Minor** — polish only; the content works without it.

The review ends with exactly one verdict line: `Verdict: PASS` or
`Verdict: CHANGES REQUIRED`. `PASS` means no Critical or Important findings;
`CHANGES REQUIRED` means at least one such finding exists.

## Fix loop

**Sameness gate.** For sameness findings on the first review pass, do **not**
silently rewrite the lines to the same count and **never pad**. Take the
finding to the human at the review gate with the options:

- **Lower the affected tags' targets.** Apply the new count with
  `edcpe.py rules target-add <pattern> <count>`, then remove the excess lines
  from those tags. This is the only human-approved trimming exception to
  top-up's never-trim rule.
- **Add variation levers.** Add `personality` statements, `themes`, `tone` or
  filter quotas the commander accepts, then regenerate/preview again.
- **Accept as-is.** Keep the lines with the sameness noted.

After the human chooses, record the choice, then write/validate/re-review
within the 3-round cap.

1. Fix every Critical and Important finding (Minor findings are discretionary
   unless the human asks for them), except sameness findings on the first
   pass, which follow the sameness gate above. Edit the payload and re-run
   `edcpe.py write --payload <file>`, then re-run `edcpe.py validate` and
   `edcpe.py filter-report`.
2. Re-review the revised generated file with a fresh reviewer and the same
   prompt (including the refreshed `filter-report` output).
3. Repeat, with at most **3 review rounds** in total. If findings remain
   after 3 review rounds, stop and present the unresolved findings —
   severity, tag, line numbers, issue and evidence — to the human, and let
   them decide: accept, adjust the rules, or change the content. Never push
   over an unresolved Critical or Important finding without the human's
   explicit acceptance.

## Fallback when the reviewer cannot run

When the reviewer subagent cannot run — because the harness has **no subagent**
tool or the configured reviewer model/provider is unreachable — the independent
review still happens, and the run says which fallback it used:

- retry with the documented model fallback chain as a fresh reviewer; or
- open a **fresh session** (a new conversation with no authoring context) and
  give it the filled-in `assets/reviewer-prompt.md`; or
- when no fresh session is available, do an **explicit checklist** pass: read
  the generated file against every item in the checklist above and record
  each finding in the findings format, stating that the fallback was used.

The explicit checklist pass fallback may issue `Verdict: PASS` when no
Critical or Important findings remain, and it must state that it is the
fallback/author-run review; the review gate still requires human acceptance.
The fallback is **never silent self-approval**: an author reviewing its own
output must say so, follow the explicit checklist, and still stop at the
review gate for the human's decision. Never skip the review when the reviewer
is unreachable, and never report a `PASS` verdict that was not produced by a
review.
