# The interview

The interview is four phases, run **one phase at a time**: ask the questions
of one phase, wait for the human's answers, persist them, and only then move
to the next phase. Never merge phases or ask ahead. Pre-fill from the
persisted rules (`edcsc.py rules show` — the rules file, or the defaults when
it does not exist yet) and, for the update mode, from `edcsc.py content`; the
preview phase has no persisted answer. Show the pre-fill and confirm it with
the human — a pre-fill is never an assumption.

Persist as you go:

- scalar keys with `edcsc.py rules set <key> <value>`;
- list keys (`tone`, `banned_words`, `lore_sources`) with
  `edcsc.py rules list-set <key> [<item> ...]` (no items clears the list);
- themes with `edcsc.py rules theme-add`, `edcsc.py rules theme-edit` and
  `edcsc.py rules theme-remove`;
- check the plan with `edcsc.py rules targets`.

Never invent lore facts; ask the human or check
[`lore-sources.md`](lore-sources.md). Format rules are in
[`format.md`](format.md), writing guidance in
[`writing-brief.md`](writing-brief.md), the review loop in
[`review.md`](review.md) and the commands in [`workflow.md`](workflow.md).

## PHASE 1: MODE & UPDATE

Space Chatter custom content always supplements EDCoPilot's shipped space
chatter: there is no replace keyword for Space Chatter (a `REPLACE` line is
invalid), so there is no append-vs-replace question to ask.

1. **Top-up or full rewrite.** Read `edcsc.py content` first to see the
   existing generated conversations. If there is existing content, the
   default update mode is top-up: keep every existing conversation and add
   blocks until each theme target is met; never trim, never delete an
   existing block. Offer the alternative: a full rewrite, which replaces the
   set from scratch.

   Top-up is only possible when the existing content already fits the rules:
   every existing block's theme still exists in the rules, every existing
   theme count is at most its resolved target, and the existing total is at
   most `total_conversations`. If existing content exceeds a target or uses a
   theme removed from the rules (or the new rules reduce the plan), do not
   delete anything: report the exact conflicts, stop and ask the human to
   choose either a full rewrite or adjusted rules targets/themes, then
   continue. A fresh content root starts from scratch without this choice.

## PHASE 2: CONTENT PLAN

Ask for the plan and persist every answer:

1. **Total conversations.** A positive integer, persisted with
   `edcsc.py rules set total_conversations <n>`.

2. **Turn bounds.** `min_turns` and `max_turns` (integers of at least 1,
   `min_turns <= max_turns`): the number of speaker lines each conversation
   block must have. Persist with `edcsc.py rules set min_turns <n>` and
   `edcsc.py rules set max_turns <n>`.

3. **Themes.** For each theme ask for:
   - a unique non-empty `name`;
   - a non-empty `description` of the conversations it covers;
   - `lore`: the local lore notes that ground it (may be empty; see
     [`lore-sources.md`](lore-sources.md));
   - exactly one amount: `count` (integer >= 0) or `percent` (number,
     0 < percent <= 100) of the total.

   Add each theme with `edcsc.py rules theme-add <name> --description <text>
   (--count <n> | --percent <p>) [--lore <text>]`. Change one in place with
   `edcsc.py rules theme-edit <name> [--description <text>] [--lore <text>]
   (--count <n> | --percent <p>)` (switching the amount clears the other;
   renaming is not supported — remove and add). Remove one with
   `edcsc.py rules theme-remove <name>` (an unknown name is a refusal).

4. **Check the targets.** Run `edcsc.py rules targets`. It resolves fixed
   counts and percentage shares (floored, remaining slots by largest
   fractional remainder, ties by declaration order) and prints the target
   table; it exits 1 with `error:`/`fix:` findings while the plan is
   incomplete or does not add up to `total_conversations`. Adjust counts,
   percents or the total with the rules commands until it prints a clean
   table, and show the table to the human for confirmation.

## PHASE 3: VOICE, TONE & LORE RULES

Ask for the voice and limits, then persist with `edcsc.py rules list-set`
and `edcsc.py rules set`:

- **Tone.** For example procedural, dry station traffic control. Persist with
  `edcsc.py rules list-set tone <item> ...`.
- **Banned words.** Words or phrases that must never appear in dialogue.
  Persist with `edcsc.py rules list-set banned_words <item> ...`.
- **Lore sources.** Where the conversations may draw facts from (for example
  the local context files, the player's play history and stable canon; see
  [`lore-sources.md`](lore-sources.md)). Persist with
  `edcsc.py rules list-set lore_sources <item> ...`.
- **Canon as reality.** Default **yes**: ask, and keep the default unless the
  human explicitly declines. With it yes, treat Elite Dangerous canon as
  literal reality — never a game or a simulation, no fourth wall, and none of
  the canon meta-terms listed in [`format.md`](format.md). Persist with
  `edcsc.py rules set canon_as_reality true|false`.
- **Language.** The language the conversations are written in (default
  `English`). Persist with `edcsc.py rules set language <name>`.

Never invent lore facts; ask the human or check the sources in
[`lore-sources.md`](lore-sources.md). Clear a list by running
`edcsc.py rules list-set <key>` with no items.

## PHASE 4: PREVIEW

Show **1–2 sample conversations per major theme** for approval before full
generation. Use the themes with the largest targets as the major themes; when
there are only a few themes, cover each one. Each sample follows
[`writing-brief.md`](writing-brief.md) and [`format.md`](format.md) exactly —
`[example]`/`[\example]` blocks, allowed lowercase speakers, resolvable
tokens, ASCII dialogue, turn bounds, the agreed tone and canon as reality.
Accepted samples may be kept as part of the final set; they count toward the
theme targets.

Take feedback, revise the samples and show them again. **Do not proceed** to
full generation until the human explicitly approves the preview samples.
