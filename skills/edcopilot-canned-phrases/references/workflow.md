# The loop

One run is one pass of the loop:

**scan → report new fixed phrases → interview → generate → validate → write →
push → report.**

The rules file makes repeat runs start from "same as last time": every run
pre-fills the interview from the persisted rules and confirms the answers with
the player before generating anything. It lives in `<content_root>/context/npc-phrases/` —
the content root resolves `EDCPH_CONTENT_ROOT` →
`EDCG_CONTENT_DEFINITIONS_ROOT` → the working directory, the same root the
sibling skill uses — so a Context repo version-controls the rules alongside
the system dossiers. The loop's invariants:

- **Fixed phrases only.** Templated (variable) phrase families are reported by
  the scan but never generated for. The `@Associate` match key is an exact
  literal match, so covering every expansion of a templated family would grow
  the custom file with every system the player visits. The scan groups
  templated texts by normalised shape (digit runs collapsed) and reports the
  families so the player can eyeball them — visibility, not generation.
- **N is asked per run, never hardcoded.** The target count per phrase is an
  interview question with two layers: a **default** (`target_total`) and
  optional per-family **overrides** (`target_overrides`). The rules file
  stores the last answers as a starting point, and the run confirms them
  before generating.
- **Per-family counts.** An override is a case-insensitive fnmatch glob over
  tag names (`CruiseLinerSCPatrol*`) with its own count. A tag's **effective**
  count is the first override pattern that matches it; a tag no pattern matches
  takes the default. The override list's order is its precedence, and it is
  edited with `edcph.py rules target-add <pattern> <count>`,
  `target-remove <pattern>` and `targets` — never with `rules set`.
- **include-original defaults yes.** With it yes: a new phrase gets the
  original plus N−1 generated lines; an existing phrase is topped up to N
  including the original. With it no: the tag carries N generated lines and
  the original is never spoken for that event. N is the tag's effective count.
- **Top-up is additive, never trim.** A tag already at or above its effective
  count is left untouched; the skill never removes a phrase to make a count
  fit.

## 1. Scan

`edcph.py scan` reads the journal directory (`ReceiveText` events on the `npc`
channel), classifies each distinct text, and prints one JSON report on stdout:

- `new_fixed_phrases` — fixed texts not yet covered by an `@Associate` key in
  the custom file (exact literal match, so the diff is exact).
- `templated_families` — the variable families, grouped by shape, with
  occurrence and expansion counts and samples. Reported, never generated for.
- `channel_counts` — every channel seen in the journals (npc, wing,
  starsystem, player, local, ...). Only `npc` is overridden; the rest are
  visibility.
- `coverage` — `scanned`, `covered`, `new`; `new == scanned - covered` holds
  by construction.

An empty or missing journal directory is a valid result (exit 0, empty lists),
not an error. Usage errors exit 2 with the message on stderr and nothing on
stdout.

## 2. Report the new fixed phrases

Tell the player what the scan found: the new fixed phrases, the templated
families it saw and skipped, and the coverage numbers. The player can eyeball
the classification — a text the scanner called templated but the player knows
is fixed (or vice versa) is the player's call, and the scan report is where
they make it.

## 3. Interview

One question at a time; wait for answers. The interview covers:

- **Voice** — the worked example in [`voice.md`](voice.md) or the player's
  own; themes and content limits with it.
- **Lore** — which factions, powers, events and references the lines should
  draw on ([`lore-sources.md`](lore-sources.md)); the player's play history
  is the best source.
- **N** — the target count per phrase, as a default plus optional per-family
  overrides. Asked every run; the rules file's stored values are the pre-fill,
  not the answer.
- **include-original** — defaults yes; see the semantics above.

Persist the answers with `edcph.py rules set <key> <value>` and
`edcph.py rules target-add <pattern> <count>` so the next run pre-fills from
them.

## 4. Generate

The agent writes the phrases: voice per [`voice.md`](voice.md), lore per
[`lore-sources.md`](lore-sources.md), format per [`format.md`](format.md).
Generated lines are ASCII-safe; the master file's tokens add variety from run
one.

**Batching large runs.** The original work this skill captured used ten batch
sessions; a large run (many new phrases, or a big top-up) should be generated
in batches by tag or family, validating after each batch rather than once at
the end. A batch that fails validation is fixed before the next starts, so a
bad voice decision never propagates through the whole run. Batching is prose
guidance, not a script — the agent splits the work and keeps the batches
small enough to review.

## 5. Validate

`edcph.py validate` checks the custom file: structure (every `@Associate` key
has a matching block, tag names, `REPLACE` placement), per-tag counts against
each tag's effective N (its override when a pattern matches, otherwise
`target_total`), ASCII cleanliness, and token resolution (every `<token>`
resolves to a master-file token, a custom-file tag, an EDCoPilot core
built-in derived from the master file's content, or one of EDCoPilot's
wiki-documented global tokens). Every check is
scoped intrinsically: a block is checked only when it carries at least
one `@Associate` line, so sibling-skill content in the shared custom file is
never flagged. Findings print as
`error:`/`warning:` lines on stderr; exit 1 when any error-level finding
exists, 0 when clean (warnings alone do not fail), 2 on usage error. Fix every
error and repeat until clean; understand the warnings, do not ignore them.

## 6. Write and push

`edcph.py write --payload <file>` (or `--payload -` for stdin) writes the
payload's managed blocks into the generated family file
(`generated/EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt`);
`edcph.py push` deploys that file into the live custom file:

- The payload is `{"blocks": [...], "provenance": {...}}` —
  see [`format.md`](format.md) for the block shape. There is no `replace`
  field: the `@Associate` mechanism already performs the replacement. Set
  `provenance.prompted_by` to the commander name to attribute to (e.g.
  "CMDR Skyrunner42"), and carry the structured attribution fields
  `provenance.model` (the full `provider/model` id of the model that
  generated the content, e.g. "lmstudio/qwen/qwen4-35b-a3b") and
  `provenance.thinking_level` (that model's reasoning effort, e.g.
  "medium"); the writer renders them as the Authored-By comment
  `<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using
  edcopilot-canned-phrases@2.0.1`.
- **Surgical replacement**: every non-managed line is preserved verbatim —
  header comments, system-content tags, blank lines. Managed blocks are
  replaced in place, position preserved; new managed blocks are appended.
- **Backup**: the previous custom file is copied to
  `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<timestamp>.txt`
  before writing; a missing file is not backed up.
- **Encoding**: output is UTF-8 without BOM, preserving the dominant newline
  style.
- Exit 0 on success; 1 on refusal (an invalid payload prints aggregated
  `error:`/`fix:` lines, never a traceback); 2 on usage error.

Attribution comments are **retrospective records, not directives**:
`provenance.model` + `provenance.thinking_level` record which model actually
generated or updated the content — a history of what was done, updated with
the last model to review or change each block. It is never an instruction
about which model to use next; model selection is the current session's
decision, made independently of any existing comment.

Close EDCoPilot while push writes the live file, and restart it afterwards so
the new lines load.

## 7. Report

Tell the player what happened: the push result (blocks written, tags
preserved, backup path), the validation findings that were fixed, and the
coverage numbers. Remind them to restart EDCoPilot and
test in game; a phrase that never fires is usually an `@Associate` key that
does not exactly match the spoken text (see the translation considerations
in [`format.md`](format.md)).
