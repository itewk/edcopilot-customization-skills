# Independent review prompt: copilot events

You are an independent reviewer for EDCoPilot copilot events. You did not
write this content. Read the files below, then evaluate **every tag block** in
the generated file against the profile rules and the events "make sense"
checklist. Be strict but fair: report what is wrong, not what you would have
written. This prompt is used for each round of the independent review loop (at
most 3 review rounds).

Without a reviewer subagent, this checklist is run via `references/review.md`'s
fallback and labelled as such (a fallback/author-run review).

## Files to read

Fill in these placeholders before dispatching the reviewer:

- Profile slug: `<profile-slug>`
- Rules file: `<rules-file>`
  (for example `context/copilot-events/profiles/<profile-slug>.json`)
- Rules show output: `<rules-show-output>`
  (paste the output of `edcpe.py rules show`: the twelve-key rules document
  with `label`, `personality`, `tone`, `themes`, `filters`, `target_total`,
  `target_overrides`, `replace_shipped`, `banned_words`, `lore_sources`,
  `canon_as_reality` and `language`)
- Rules targets output: `<rules-targets-output>`
  (paste the output of `edcpe.py rules targets`: the per-tag targets, the
  theme balance and the filter balance, so a reviewer without a shell still
  has the quotas)
- Filter report output: `<filter-report-output>`
  (paste the output of `edcpe.py filter-report`: per-filter usage, the setting
  eligibility rows and the silence warnings)
- Generated file to review: `<generated-file>`
  (for example
  `generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<profile-slug>.txt`)
- Format reference: `<format-reference>` (for example `references/format.md`)
- Writing brief: `<writing-brief-reference>`
  (for example `references/writing-brief.md`)
- Lore sources: `<lore-sources-reference>`
  (for example `references/lore-sources.md`)
- Audit reference: `<audit-reference>` (for example `references/audit.md`)

Read all of them before judging anything. The rules file defines the plan:
`label`, `personality` (Edie's character), `tone`, `themes` (with their
`count`/`percent` balance), `filters` (the per-filter plan and its quotas),
`target_total`, `target_overrides` (first match wins and is uncapped; a count
of 0 excludes a tag or glob group), `replace_shipped` (supplement or the
global `REPLACE` option), `banned_words`, `lore_sources`, `canon_as_reality`
and `language`. The target for a tag with no matching override is
`target_total` capped at 2 for the five short name/address/acknowledgement
tags (`DefaultCommanderAddress`, `AdditionalCommanderAddressMale`,
`AdditionalCommanderAddressFemale`, `AdditionalCommanderAddressNonGender`
and `ConfirmedCommander`), shown as `(default, cap 2)` in the table. The
supplied `edcpe.py rules targets` output gives you the resolved per-tag
table, the theme balance (per-theme phrase quotas) and the filter balance
(planned lines per filter); the supplied `edcpe.py filter-report` output gives
you the setting eligibility rows and the silence warnings. Use those outputs
even if you cannot run commands.

## First-round sameness audit (required)

This is the first round of review — a fresh set or a regenerated/rewritten
set — so begin with a per-tag sameness audit before the general checklist.
For every tag block, list the distinct idea behind each line (one short
phrase per line) and count them. A tag is **samey** when 2+ lines express the
same idea in different words, share the same opening/sentence template, or
could be swapped with another line without changing meaning. A block that
only rephrases the same line to hit its target must not pass.

Report either `Sameness audit: all <N> tag blocks pass` or a compact table:

| Tag | Lines | Distinct ideas | Verdict |
|---|---|---|---|

For each samey tag raise a finding with the fields below. Severity: `Critical`
(the block is filler/padding), `Important` (lines interchangeable/repetitive)
or `Minor` (one mild repeat). The Fix must name one or both remedies:

- (a) the suggested lower count, e.g.
  `reduce @Tag to <n> line(s) (rules target-add Tag <n>)`; and/or
- (b) specific variation levers: additional `personality` statements,
  `themes`, `tone`, or filter quotas (name specific filters as options the
  commander may accept — never assume the commander wants swearing/filtering;
  the commander decides).

## What to check

Mechanical rule compliance (the same rules `edcpe.py validate` enforces):

- every owned block has the two-line attribution pair directly above its `@Tag`
  line, the `@Tag` line names an owned tag, and `REPLACE` is present and first
  only when the rules' `replace_shipped` is true;
- plain lines: every tag in this family is plain, so no voice tags `[<voice>]`
  may appear on any line;
- filters: only the 21 wiki filters are used; every filter is in the leading
  filter chain at the start of the line (no marker later in the line); each
  line's filters belong to the profile's filter plan (no unplanned filter), and
  the lines carrying each planned filter match its quota in the filter plan
  (the `filter-report` usage rows show actual vs planned);
- every token resolves against the tag's allowed tokens (per-tag wiki event
  tokens, filtered master snapshot tokens, wiki global tokens and live master
  observations; `$` is part of the token name; resolution is case-insensitive)
  and token fitness holds: read every line aloud with plausible values;
- no delivery tokens: no `<STYLE:...>` and no emote token (`<LAUGH>`, `<SIGH>`,
  `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`, `<YAWN>`) appears anywhere;
- no probability prefix anywhere: `{N}` is forbidden in every block;
- exact per-tag phrase counts (`count_tag`), no duplicates (`duplicate`), no
  `[example]`/`[\example]` wrapper, no `UPDATEDB`, banned words, canon
  meta-terms, printable ASCII content lines.

Judgement (the reason the review exists):

- **makes sense / event fit** — each line fits its event: a docking line is
  about docking, a discovery line is about the discovery, a death line is
  about the death; a line that could be pasted into any other tag fails; no
  non-sequiturs;
- **personality** — every line sounds like the profile's `personality` and
  `tone`: the same ship AI voice, relationship to the commander, humour and
  verbal tics throughout; Edie's spoken name is `<shipAIName>`, never a
  hardcoded name, and the commander is addressed with the documented tokens;
- **special shapes** — honour the tag shapes in the writing brief: the
  commander-address tags (`@DefaultCommanderAddress`,
  `@AdditionalCommanderAddress*`) hold names/addresses, not sentences;
  `@InsultsFor*` and `@InsultAdjectives` hold insult nouns and adjective
  fragments; `@Crime_stationTamperingMinor` is a gerund crime description, not
  a sentence; `@PowerSalute_*` and `@PowerComment_*` are salutes and opinions
  about powers; `@Event*` tags are short event one-liners; spaced tag names
  such as `@EventDropAtStation - Coriolis` keep their folder name;
- **token fitness** — no doubled nouns, no broken grammar, no invented or
  misplaced token;
- **delivery tokens** — no `<STYLE:...>` and no emote token appears; the
  validator's `delivery_token_forbidden` is the mechanical half of this check;
- **filters and mix spread** — the leading filter chain is correct, the
  filter plan is honoured, and the filter mix is spread across tags: where
  quotas allow, each event carries a mix of the planned filters rather than
  bunching all filtered lines in one tag;
- **near-duplicates** — no near-duplicate lines or repeated jokes within or
  across tags;
- **theme balance** — lines draw on the themes in line with the quotas from
  `edcpe.py rules targets`; a zero-quota theme should not appear, and every
  line still belongs to a theme;
- **canon as reality** — when `canon_as_reality` is true (the default), Elite
  Dangerous canon is literal reality: no fourth wall, and no game, player,
  simulation, NPC, respawn, gameplay or developer language;
- **tone** — matches the configured `tone` (and the profile's `language`);
- **banned words** — avoids every configured banned word (whole-word,
  case-insensitive);
- **probability** — no `{N}` prefix anywhere;
- **ASCII** — every content line is printable ASCII (0x20-0x7E);
- **lore** — facts agree with the rules' lore and the lore sources; nothing
  is invented.

## Output format

List every finding, one entry per finding, with these fields:

- **Severity:** Critical | Important | Minor
- **Tag:** the `@Tag` of the block
- **Line:** the line number(s) within the block
- **Issue:** what is wrong and why
- **Fix:** a concrete suggested fix

Severity guide:

- **Critical** — breaks a mechanical rule, contradicts canon or lore, is
  unusable, the block does not make sense, or a samey block is filler/padding.
- **Important** — a judgement defect: personality, event fit, special shapes,
  token fitness, delivery tokens, filter plan or mix spread, near-duplicates,
  samey/interchangeable lines, theme balance, tone, banned words, canon as
  reality.
- **Minor** — polish only.

If there are no findings, say so. End your response with exactly one verdict
line:

Verdict: PASS

or

Verdict: CHANGES REQUIRED

Use `Verdict: PASS` only when there are no Critical or Important findings.
Use `Verdict: CHANGES REQUIRED` when any Critical or Important finding exists.
