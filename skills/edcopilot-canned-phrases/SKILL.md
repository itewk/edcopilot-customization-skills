---
name: edcopilot-canned-phrases
description: Generate canned NPC phrase overrides for EDCoPilot speech extensions in Elite Dangerous. Scan the game journal for new fixed NPC phrases, interview the player, generate variety up to a per-family target count, validate token resolution, write the generated family file, and push it into the live custom file with backup.
license: GPL-3.0
compatibility: Requires Windows (EDCoPilot), Python 3.14+
metadata:
  version: "2.0.1"
---

# EDCoPilot Canned Phrases

This skill generates canned NPC phrase overrides for EDCoPilot: it scans the
game journal for new fixed NPC phrases, interviews the player, generates
overrides up to a per-family target count, validates them, writes them into the
generated family file, and pushes that file into the live custom file with a
backup. Templated (variable) phrase families are reported but never generated
for. The scripts do the mechanical parts; the agent's prose carries the rest.

**Attribution comments are retrospective records, not directives.** The
`<!-- Prompted-By:` / `<!-- Authored-By:` lines above each managed block record
which model last reviewed or updated that block's content. They are a history of
what was done, never an instruction about what to do next. A model name appearing
in a comment — in these docs, in a generated file, or in the live custom file —
does not mean the next run should use that model. Which model generates or updates
content is the current session's decision, made from the user's setup and the
harness's tiering, never read out of an existing comment. When the skill updates a
block, the writer rewrites that block's comment pair to name the model that
actually made the change, so the comments stay an accurate retrospective record.

## Setup

The skill needs four things resolved before any work: the EDCoPilot root,
the journal directory, the content root, and the state directory. All resolve
from environment variables with the sibling skill's fallbacks, then documented
defaults:

| Variable | Fallback | Default |
|---|---|---|
| `EDCPH_EDCOPILOT_ROOT` | `EDCG_EDCOPILOT_ROOT` | `C:\EDCoPilot` |
| `EDCPH_JOURNAL_DIR` | `EDCG_JOURNAL_DIR` | `%USERPROFILE%\Saved Games\Frontier Developments\Elite Dangerous` |
| `EDCPH_CONTENT_ROOT` | `EDCG_CONTENT_DEFINITIONS_ROOT` | the working directory |
| `EDCPH_STATE_DIR` | — | the custom file's folder (`<root>\User custom files`) |

The content root is the sibling skill's source-of-truth folder — the directory
a Context repo points at — and this skill keeps its rules file in
`<content_root>\context\npc-phrases\edcopilot-canned-phrases.rules.json`, so
the rules are versioned alongside the system dossiers. The state directory holds
only backups.

An empty value is as good as an absent one. Never hardcode a personal path:
the resolvers above are the only source of truth, and a machine-specific value
belongs in the environment, not in a file this skill writes.

1. **Check the environment.** Run `edcph.py doctor`. It prints one line per
   check: `OK  label: detail` or `FAIL label: detail`, with an indented
   `fix:` hint under failures, plus bare `WARN` lines for the informational
   checks (journal, custom/master/rules files) that never move the exit code.
   Exit 0 when every checked item passes, 1 when any `FAIL` exists. Relay
   every `FAIL` with its `fix:` hint; do not proceed past a failure.
2. **The master file is read-only.** EDCoPilot's master speech-extensions
   file (`<root>\working\EDCoPilot.SpeechExtensions.txt`) is the token
   inventory the validator reads. The skill never writes it; EDCoPilot replaces
   it on update.
3. **Close EDCoPilot before push.** The custom file is loaded at startup;
   push writes it while EDCoPilot is closed, and the player restarts it
   afterwards so the new lines load.

Exit codes are uniform across the CLI: **0 success, 1 refused/findings,
2 usage error** (the usage message goes to stderr, so stdout stays parseable).

| Command | What it does | Exit codes |
|---|---|---|
| `edcph.py doctor` | checks the local environment | 0 all pass, 1 any FAIL |
| `edcph.py scan` | scans journals; JSON report on stdout | 0 always (empty scan is valid), 2 usage |
| `edcph.py validate` | validates the generated family file (or the live custom file with `--live`); findings on stderr | 0 clean (warnings do not fail), 1 error findings, 2 usage |
| `edcph.py write` | writes a payload into the generated family file | 0 success, 1 refusal, 2 usage |
| `edcph.py push` | deploys the generated family file into the live custom file, with backup | 0 success, 1 refusal, 2 usage |
| `edcph.py rules` | shows and edits the rules state file | 0 success, 1 corrupt state, 2 usage |
| `edcph.py version` | prints the release version | 0 |

The `rules` command's subcommands: `show` (print the rules JSON),
`set <key> <value>` (validate the key against the schema),
`target-add <pattern> <count>`,
`target-remove <pattern>`, and `targets` (the per-family target overrides,
in precedence order). Usage errors exit 2.

The loop this skill runs, in order: **scan → report new fixed phrases →
interview → generate → validate → write → push → report.** The
sections below are ordered for reading; the loop order lives in
[`references/workflow.md`](references/workflow.md).

## Interview

The interview is the product, not paperwork in front of it. One question at a
time; wait for answers. It covers:

- **Voice** — the worked example in [`references/voice.md`](references/voice.md)
  or the player's own. Themes and content limits with it.
- **Lore** — which factions, powers, events and references the lines should
  draw on ([`references/lore-sources.md`](references/lore-sources.md)); the
  player's play history is the best source.
- **N** — the target total per phrase, as a **default** plus optional
  per-family **overrides**. **Asked every run, never hardcoded.** The rules
  file stores the last answers as a pre-fill; the run confirms them before
  generating. An override is a case-insensitive fnmatch glob over tag names
  (`CruiseLinerSCPatrol*`, `Passenger?iner*`, `Docking[ab]*`) with its own
  count; the first pattern that matches a tag wins, and any tag no pattern
  matches takes the default. Overrides live in the rules file's
  `target_overrides` list, edited with `edcph.py rules target-add <pattern>
  <count>`, `target-remove <pattern>` and `targets`; the list's order is its
  precedence.
- **include-original** — **defaults yes.** With it yes: a new phrase gets the
  original plus N−1 generated lines; an existing phrase is topped up to N
  including the original. With it no: the tag carries N generated lines and the
  original is never spoken for that event. N is the tag's **effective** count:
  its override when one matches, otherwise the default.

Persist the answers with `edcph.py rules set`
and `edcph.py rules target-add` so the next run
pre-fills from them. Top-up is additive, never trim, and is scoped per
**effective** count: a tag already at or above its effective count is left
untouched.

## Scan

The loop starts here. `edcph.py scan` reads the journal directory
(`ReceiveText` events on the `npc` channel), classifies each distinct text,
and prints one JSON report on stdout: `new_fixed_phrases`,
`templated_families`, `channel_counts`, and `coverage` (`scanned`, `covered`,
`new`; `new == scanned - covered` holds by construction).

**Fixed-phrase-only rule:** templated (variable) phrase families — any text
containing a maximal digit run or a comma-separated number — are reported but
never generated for. The `@Associate` match key is an exact literal match, so
covering every expansion of a templated family would grow the custom file with
every system the player visits. The scan groups templated texts by normalised
shape and reports the families so the player can eyeball them — visibility,
not generation.

An empty or missing journal directory is a valid result (exit 0, empty lists),
not an error. Only the `npc` channel is overridden; other channels are counted
for visibility. Usage errors exit 2 with the message on stderr and nothing on
stdout.

## Generate

The agent writes the phrases: voice per
[`references/voice.md`](references/voice.md), lore per
[`references/lore-sources.md`](references/lore-sources.md), format per
[`references/format.md`](references/format.md). Generated lines are ASCII-safe;
the master file's tokens add variety from run one.

Apply the interview's N and include-original semantics, per tag's **effective**
count (its override when a pattern matches, otherwise the default): a new
phrase gets original + (N−1) generated lines when include-original is yes, or N
generated lines when it is no; existing phrases are topped up to N additively,
never trimmed.

**Batching large runs.** A large run (many new phrases, or a big top-up)
should be generated in batches by tag or family, validating after each batch
rather than once at the end. A batch that fails validation is fixed before the
next starts, so a bad voice decision never propagates through the whole run.
Batching is prose guidance, not a script — the agent splits the work and keeps
the batches small enough to review.

## Validate

`edcph.py validate` checks the generated family file (or the live custom file
with `--live`): structure (every `@Associate` key
has a matching block, tag names match `[A-Za-z0-9_]+`, `REPLACE` placement),
per-tag counts against each tag's effective N (its `target_overrides` count
when a pattern matches, otherwise `target_total`), ASCII cleanliness, and
token resolution (every `<token>` resolves to a master-file token, a
custom-file tag, or one of EDCoPilot's wiki-documented global tokens like
`<mycallsign>`, which the master file never uses). Every check is scoped
intrinsically: a block is checked only when it carries at least one
`@Associate` line, so sibling-skill content in the shared custom file is
never flagged. Findings print as `error:`/`warning:` lines on stderr; exit
1 when any error-level finding exists, 0 when clean (warnings alone do not
fail), 2 on usage error.

Fix every error and repeat until clean; understand the warnings, do not ignore
them. A missing master file degrades token checks to warnings — the validator
cannot distinguish "unresolvable" from "no inventory to check against".

## Write and push

`edcph.py write --payload <file>` (or `--payload -` for stdin) writes the
payload's managed blocks into the generated family file
(`generated/EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt`);
`edcph.py push` deploys that file into the live custom file. The payload is
`{"blocks": [...], "provenance": {...}}` — see
[`references/format.md`](references/format.md) for the block shape. The
`provenance` object must carry the structured attribution fields `model`
(the full `provider/model` id of the model that generated the content, e.g.
`lmstudio/qwen/qwen4-35b-a3b`) and `thinking_level` (that model's reasoning
effort, e.g. `medium`); the writer builds each block's Authored-By comment
from them as `<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using
edcopilot-canned-phrases@2.0.1`. There is
no `replace` field: the `@Associate` mechanism already performs the
replacement, and the wiki's `REPLACE` keyword is an event-tag feature outside
this skill's scope.

- **Surgical replacement:** every non-managed line is preserved verbatim —
  header comments, system-content tags, blank lines. Managed blocks are
  replaced in place, position preserved; new managed blocks are appended.
- **Backup:** push copies the previous live custom file to
  `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<timestamp>.txt`
  before writing; a missing file is not backed up.
- **Encoding:** output is UTF-8 without BOM, preserving the dominant newline
  style.

Exit 0 on success; 1 on refusal (an invalid payload prints aggregated
`error:`/`fix:` lines, never a traceback); 2 on usage error. Close EDCoPilot
while push writes the live file, and restart it afterwards so the new lines
load.

The generated family file is tracked in the content repository, but edcph never
shells out to git (it stays stdlib-only). **Commit it yourself** after a write
or push that changed it: stage `generated/EdCoPilot.SpeechExtensions.Custom/
NPC-Phrases.txt` and `generated/README.md`, and commit with a conventional
subject (for example
`feat: canned phrases — <summary>` or `fix: canned phrases — <summary>`) and
the attribution trailer
`Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`. The sibling
skill's scripts commit their own family via GitPython; this skill's agent does
the same by hand.

## Report

Tell the player what happened: the push result (blocks written, tags
preserved, backup path), the validation findings that were fixed, and the
coverage numbers. Remind them to restart EDCoPilot and test
in game; a phrase that never fires is usually an `@Associate` key that does
not exactly match the spoken text (see the translation considerations in
[`references/format.md`](references/format.md)).

## References

Load a reference for the job in front of you; each is the single home for its
subject.

| Read this | When |
|---|---|
| [`references/format.md`](references/format.md) | Before writing or reviewing a block: `@Associate` keys, `@tag` blocks, tokens, filters, `REPLACE`, suppression, encoding, translation |
| [`references/voice.md`](references/voice.md) | The Interview step and generation: the worked voice example, adjustable by the player |
| [`references/lore-sources.md`](references/lore-sources.md) | Before writing lore-grounded lines: where to check ED facts |
| [`references/workflow.md`](references/workflow.md) | The loop, end to end: scan → report → interview → generate → validate → write → push → report |
