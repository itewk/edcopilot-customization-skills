# The custom phrases file format

EDCoPilot loads `EDCoPilot\User custom files\EDCoPilot.SpeechExtensions.Custom.txt`
on top of its master file. This file captures the format from the EDCoPilot wiki
(the `custom_speech_extensions` page) so the skill works offline — nothing is
fetched at runtime. The wiki remains the authority if it ever changes; the
writer and validator in `scripts/edcph` enforce the rules below.

## @Associate lines map exact game text to a tag

`@Associate:<tag>=<exact game text>` tells EDCoPilot to replace that exact
canned NPC string with a random pick from the `@<tag>` block below it.

- The match key is an **exact literal match**: no wildcards, no tokens, no
  partial matching. The key must be the text EDCoPilot would speak, character
  for character, in the player's game language (see
  [Translation considerations](#translation-considerations)).
- Tag names are free-form; the validator requires `[A-Za-z0-9_]+`.
- Several `@Associate` lines may feed one tag; the writer replaces the whole
  run of associate lines plus the block in place, as one unit.

## @tag blocks

An `@<tag>` header line opens a block; the lines below it are the candidate
phrases. EDCoPilot picks one at random when the event fires. One phrase per
line — a multi-part exchange belongs on a single line.

## Token substitution

`<token>` in angle brackets is replaced at speak time with the token's value:

- **Master-file tokens** are defined in EDCoPilot's master file
  (`EDCoPilot\working\EDCoPilot.SpeechExtensions.txt`) and are global. The
  master file is read-only: the validator reads it as the token inventory, the
  skill never writes it. Reuse its tokens rather than duplicating them.
- **Built-in tokens** are EDCoPilot core's own: tokens the master file's
  content lines use (`<Commander>`, `<flightnum>`, ...) without any `@` header
  defining them. The validator derives that set from the master file itself —
  referenced-in-content minus defined-as-tag — and resolves them, so custom
  content may reuse `<Commander>` without defining it.
- **Wiki global tokens** are the core tokens EDCoPilot documents on its wiki
  (`speech_extensions_tokens`: `<Commander>`, `<mycallsign>`,
  `<shipCorporation>`, `<fcCaptain>`, ...). The validator knows this list
  verbatim (`WIKI_GLOBAL_TOKENS` in `validate/checks.py`), so they resolve
  even when the master file never uses them — `<mycallsign>` and
  `<shipCorporation>` are such cases. A token that is in none of the three
  sets (not a master-file token, not a custom-file tag, not a wiki global)
  still errors.
- **Master-file nesting** is an EDCoPilot property: the master file's own
  content lines reference other tokens (`@hungry` contains `<intensifier>
  hungry`), and EDCoPilot resolves those at speak time. The validator's token
  check is flat — every `<token>` in a managed line must resolve to a
  master-file token, a custom-file tag, a built-in, or a wiki global — so a
  managed line reusing a master-file token is checked once, against that
  inventory.

## (filter) prefixes

A phrase line may begin with `(filter)` to gate it on the player's EDCoPilot
settings: the line is only considered when the matching preference is on. The
common ones:

| Filter | Gates on |
|---|---|
| `(allbusiness)` | All Business mode on — when it is on, only `(allbusiness)` lines play |
| `(profanity)` | Profanity mode enabled |
| `(flirt)` / `(innuendo)` | Sweetheart / innuendo modes enabled |
| `(alcohol)` | Alcohol Free mode off |
| `(vegan)` | Vegan mode off |
| `(crime_neutral)` / `(crime_dislike)` / `(crime_like)` | Attitude To Crime setting |
| `(homesystem)` / `(nothomesystem)` | Whether the player is in their home system |

No filter means the line is always available. The full list lives in the wiki
and in EDCoPilot's settings; the skill's default voice
([`voice.md`](voice.md)) avoids the content categories the filters gate.

## The REPLACE keyword

`REPLACE` as the **first line** of a block tells EDCoPilot to ignore all
built-in phrases for that event tag, so only the block's lines play. It is an
event-tag feature; the write payload intentionally has no `replace` field —
the `@Associate` mechanism already performs the replacement this skill needs,
and adding a replace field would be scope creep. The validator flags a
`REPLACE` line that is not the first line of a managed block (a block
carrying `@Associate` lines); foreign bare blocks are not this skill's to
judge.

## The suppression trick

To suppress a canned phrase entirely, the wiki's trick is an `@@Associate:`
line (note the double `@`) plus a block whose only line is a token that is
defined nowhere:

```
@@Associate:NoFireZoneExited=No fire zone exited
@NoFireZoneExited
<DummyToken>
```

The undefined `<DummyToken>` resolves to the empty string, so nothing is
spoken. This is a **manual-file technique**: the validator does not police it.
The `@@...` line and the block that follows carry no `@Associate` lines, so
every check is scoped past them as unmanaged content — `edcph.py validate`
stays silent. Use it deliberately, by hand.

## Encoding rules

- The custom file is **UTF-8 without BOM**: the writer strips an input BOM
  and never writes one. Reads are tolerant (see below) — a BOM on input is not
  a finding.
- Tracked **phrase** lines are **ASCII**: the validator flags a non-ASCII
  line in a block that carries `@Associate` lines as an error. Attribution
  comments are the exception — they use
  the user's two-line unclosed convention,
  `<!-- Prompted-By: ...` / `<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-canned-phrases@2.0.0`,
  and the parser skips `<!--` lines, so the emoji never draws a finding.
- The writer preserves the file's dominant newline style (CRLF or LF); a new
  file uses the platform separator.
- **Read tolerance**: every read site (custom file, master file, rules file,
  journal file) opens with `utf-8-sig`, so a BOM on input is silently
  stripped rather than diagnosed. Writes remain UTF-8 without BOM.

Attribution comments are **retrospective records, not directives**: the model
name in an `<!-- Authored-By:` line records which model last reviewed or updated
that block. It is a history of what was done, never an instruction about which
model a future run should use — model selection is the current session's decision,
made independently of any existing comment.

## Translation considerations

For non-English users playing with a translation service (DeepL or
GoogleTranslate), two things matter:

- **The match key is the player's game language.** The journal's
  `ReceiveText` events carry `Message` (the English source) and
  `Message_Localised` (the translated text, present when translation is on).
  The scanner prefers `Message_Localised` and falls back to `Message`, so the
  skill generates for whatever language the journals are in — and the
  `@Associate` key must match the text EDCoPilot actually speaks, or the
  replacement never fires.
- **Built-in tokens resolve as English.** The wiki advises: either make the
  string completely English so it is constructed properly before the
  translation service sees it, or write it in the preferred language using
  **only custom tokens that are also in that language**. A mixed-language
  string sent to the translation service can come back mangled.
