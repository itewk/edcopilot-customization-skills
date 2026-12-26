# The space chatter file format

EDCoPilot loads `EDCoPilot\User custom files\EDCoPilot.SpaceChatter.Custom.txt`
on top of its shipped master space-chatter file. This file captures the format
from the EDCoPilot wiki (`custom_space_chatter`, fetched 2026-12-25), the
shipped master sample (`C:\EDCoPilot\working\EDCoPilot.SpaceChatter.txt`), and
the human's 2026-12-26 finding that EDCoPilot rejects comment lines in the
Space Chatter custom file, so the skill works offline — nothing is fetched at
runtime. No comment lines appear in either Space Chatter file (the generated
family file or the live custom file): EDCoPilot rejects comments, and the
generated family file must stay copy-pasteable straight into EDCoPilot. The
writer and validator in `scripts/edcsc` enforce the rules below. Related
references: [`workflow.md`](workflow.md),
[`writing-brief.md`](writing-brief.md), [`lore-sources.md`](lore-sources.md).

## Conversation blocks

A conversation block is:

```
[example]
[<ship1>] text
[<stationname>] text
[\example]
```

- `[example]` and `[\example]` are exact; surrounding whitespace is tolerated.
- Every line inside a block is `[<speaker>] message`.
- Blank lines are ignored everywhere and never produce a finding.
- Comment lines (`<!-- ...`) are not allowed in either file. The parser
  ignores them structurally (so one stray line does not cascade into
  structural errors, and legacy files still parse) and records their line
  numbers; `validate` reports each one as the error `comment_forbidden` in
  the generated family file and with `--live` alike.
- `REPLACE` is not valid in Space Chatter files: EDCoPilot has no replace
  keyword for Space Chatter (the wiki documents `REPLACE` only for speech
  extensions and chit-chat), so custom content always supplements the shipped
  chatter. A non-comment line whose stripped form is exactly `REPLACE`
  (inside or outside a block) is the error `replace_forbidden`. The first
  line of a non-empty file is the first `[example]` block.
- No content is allowed outside blocks except blank lines.

## Speakers

The allowed speaker tags are `[<ship1>]`, `[<ship2>]`, `[<ship3>]`,
`[<ship4>]` and `[<stationname>]`. Validation is case-insensitive, so the
wiki's `<Ship1>` spelling is accepted; generated content writes the tags
lowercase. A speaker tag is not a token and is stripped before token scanning.

## Tokens

`<token>` in message text is substituted at speak time. Every `<name>` in
message text must resolve case-insensitively against the token inventory:

- **Wiki tokens** — the eight tokens EDCoPilot documents on the wiki:
  `<cmdrname>`, `<cmdraddress>`, `<myshipname>`, `<fuellevels>`,
  `<starsystem>`, `<randomstarsystem>`, `<stationname>`, `<fcCaptain>`.
- **Master-file tokens** — the tokens observed in the shipped master file
  (read-only token inventory), unioned with the wiki set. In the 2026-12
  master file that includes `<callsign>`, `<othercallsign>`, `<flightnum>`,
  `<localdestination>`, `<mycallsign>` and `<shipcorporation>`.
- An unknown token is the error `token_unknown` when the master file is
  present. When the master file is missing the validator emits one
  `master_missing` warning and treats unknown tokens as `token_unknown`
  warnings too — it cannot tell "unresolvable" from "no inventory to check
  against".

Comment lines in the master file are skipped when the master token inventory
is scanned, and the leading speaker tag is stripped first so `<ship1>` is never
mistaken for a token.

## Conditions

A line may begin with one or more leading parenthesised conditions after the
speaker tag. The allowed set is exactly `(not-station)`, `(not-planet)` and
`(not-deep-space)`. An unknown leading parenthesised token is the error
`condition_unknown`. Parenthetical text later in a sentence is ordinary prose,
not treated as a condition — the shipped master has `(edited)` in prose.

## Manifest provenance (not comments)

Neither Space Chatter file carries comment lines, so attribution is not
written as comments above blocks. Instead `edcsc.py write` records each
block's resolved provenance in the manifest
(`context/space-chatter/edcopilot-space-chatter.manifest.json`) as a
`provenance` object in every block entry:

- `prompted_by` comes from the payload's `prompted_by`, falling back to the
  content config's `[commander].name`, then `unknown`.
- `model` and `thinking_level` come from the block's effective payload
  provenance (its own block `provenance`, else the top-level payload
  `provenance`).
- Values are strings normalized like the sibling writer's fields: each CR and
  LF becomes a space, the result is stripped, and a blank value reads
  `unknown`; any other characters are allowed (for example `model` may
  contain `provider/model#variant`). Provenance is JSON metadata, not comment
  text.
- Older manifests whose block entries have no `provenance` key (or `null`)
  load with `provenance` as `null`/`None`; a present provenance must be an
  object with non-empty string `prompted_by`, `model` and `thinking_level`.
- `edcsc.py content` returns each block's `provenance` from the manifest when
  the manifest is synced (otherwise `null`).
- Provenance is metadata, not part of the fingerprint: a block's fingerprint
  hashes only its rendered speaker lines, so provenance never changes it.

When re-emitting an existing block in a top-up payload, preserve that block's
`provenance` from `edcsc.py content`; a block whose manifest provenance is
`null` (a legacy manifest) must be given explicit provenance by the human or
agent, or handled with a full rewrite — a top-level payload `provenance` would
otherwise silently stamp the current session's attribution onto blocks it did
not author.

Provenance is a **retrospective record, not a directive**: the model name in a
manifest records which model last wrote or updated that block. Model selection
is the current session's decision, never read out of recorded provenance; when
the writer re-emits a block it stores the provenance of the model that
actually made the change.

## Encoding and line endings

- There is no comment-line exemption: comment lines are errors
  (`comment_forbidden`) in either file. Dialogue lines are printable ASCII
  (0x20–0x7E); a non-ASCII or control character in a content line is the
  error `ascii`; use plain apostrophes and hyphens.
- Output is UTF-8 without BOM. Every read uses `utf-8-sig`, so a BOM on input
  is tolerated, not a finding.
- The writer preserves the existing generated family file's dominant newline
  style; a new file uses `os.linesep`. `push` copies the generated family
  file's bytes verbatim to the live file (no newline or BOM translation; the
  family file carries no comment lines).
- The rules and manifest JSON files are UTF-8 without BOM with LF line endings
  and schema key order.

## Canon meta-terms and banned words

When the rules' `canon_as_reality` is true (the default), the validator bans
these case-insensitive word-boundary matches in message text as the error
`canon_meta`:

`Elite Dangerous`, `game`, `gamer`, `gaming`, `player`, `players`,
`simulation`, `simulated`, `NPC`, `NPCs`, `respawn`, `gameplay`, `developer`,
`developers`.

When `canon_as_reality` is false the built-in list is not applied; the
configured `banned_words` are applied regardless, as whole-word
case-insensitive matches, the error `banned_word`.

## Counts, turns and duplicates

- Each block's speaker-line count must be within `[min_turns, max_turns]`
  (`turns_min`, `turns_max`).
- The block count must equal `total_conversations` (`count_total`).
- Per-theme counts come from the manifest and must equal the resolved targets
  (`theme_count`).
- Exact duplicate conversation content (normalised speaker and message lines)
  is the error `duplicate`. Near-duplicates are the reviewer's job
  ([`review.md`](review.md)).
- The manifest is a JSON object with the top-level `"version": 1` key
  (`load_manifest` requires it) and a `"blocks"` list holding one
  `{"theme", "fingerprint", "provenance"}` entry per block in file order:

  ```json
  {
    "version": 1,
    "blocks": [
      {
        "theme": "traffic-control",
        "fingerprint": "<sha256 hex>",
        "provenance": {
          "prompted_by": "CMDR Example",
          "model": "opencode/deepseek-v4.1-flash#high",
          "thinking_level": "high"
        }
      }
    ]
  }
  ```

  `fingerprint` = sha256 of the UTF-8
  `"\n".join(line.strip() for line in block_lines)`. Provenance is metadata
  and not part of the fingerprint. A missing manifest is
  `manifest_missing` (an error on the generated file, a warning with
  `--live`); a corrupt, mis-sized, mismatched or unknown-theme manifest gives
  `manifest_invalid`, `manifest_blocks`, `manifest_fingerprint` or
  `manifest_theme`.
- A missing target file validates as empty text and therefore produces
  findings (such as the total mismatch). Bytes that are not valid UTF-8 are
  the error `encoding`, and parsing is skipped.

## The master file is read-only

EDCoPilot's shipped master file
(`<EDCoPilot root>/working/EDCoPilot.SpaceChatter.txt`) is used read-only as
the token inventory; the skill never writes it, and EDCoPilot replaces it on
update. The shipped sample has its own malformed lines — for example
`[\example] (edited)` and `[<\example>]` exist in the shipped sample — so the
master is never copied, never validated as content and never used as a block
model; only `<...>` tokens are read from it. Never copy those malformed lines
into generated content.

## Validation codes

Findings print as `error:` or `warning:` lines on stderr. Structural parser
findings:

| Code | Level | Meaning |
|---|---|---|
| `replace_forbidden` | error | a non-comment `REPLACE` line (Space Chatter has no replace keyword) |
| `example_nested` | error | a second `[example]` while a block is open |
| `example_stray` | error | `[\example]` with no block open |
| `example_unclosed` | error | end of file with a block still open |
| `outside_block` | error | non-blank, non-comment line outside a block |
| `line_malformed` | error | an inside-block line that is not `[<speaker>] message` |
| `speaker_unknown` | error | speaker outside the allowed set |
| `condition_unknown` | error | leading condition outside the allowed set |
| `message_empty` | error | no message text after the tag and conditions |
| `block_empty` | error | closed block with no lines |

Content findings:

| Code | Level | Meaning |
|---|---|---|
| `rules` | error | the configured rules have a problem |
| `comment_forbidden` | error | a `<!--` comment line in a Space Chatter file |
| `master_missing` | warning | master file not found; token checks degrade to the wiki list |
| `token_unknown` | error / warning | token not in the wiki or master inventory (warning when the master is missing) |
| `turns_min` | error | block has fewer lines than `min_turns` |
| `turns_max` | error | block has more lines than `max_turns` |
| `count_total` | error | block count differs from `total_conversations` |
| `banned_word` | error | a configured banned word appears in message text |
| `canon_meta` | error | a canon meta-term appears while `canon_as_reality` is true |
| `ascii` | error | non-ASCII or control character in a dialogue line |
| `duplicate` | error | exact duplicate conversation content |
| `manifest_missing` | error / warning | manifest missing (error on the generated file, warning with `--live`) |
| `manifest_invalid` | error | manifest is corrupt and cannot be read |
| `manifest_blocks` | error | manifest block count differs from the file |
| `manifest_fingerprint` | error | a manifest fingerprint does not match its parsed block |
| `manifest_theme` | error | a manifest theme is not in the rules themes |
| `theme_count` | error | a theme's count differs from its resolved target |
| `encoding` | error | the file is not valid UTF-8 |
