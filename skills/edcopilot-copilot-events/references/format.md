# The copilot-events file format

EDCoPilot loads
`EDCoPilot\User custom files\EDCoPilot.SpeechExtensions.Custom.txt` on top of
its shipped master SpeechExtensions file. This skill owns the ship AI's
(Edie's) **333 Edie-spoken tags** inside that shared live file; its own
generated family file per personality profile is
`generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`. The
format below captures the EDCoPilot wiki phrase lists page, the shipped master
sample (`C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt`, 2026-12-29
snapshot) and the skill's validation contract, so the skill works offline —
nothing is fetched at runtime. The writer and validator in `scripts/edcpe`
enforce the rules.

The **333 owned tags** are 209 unique wiki tags from the 21 remaining phrase
groups, 35 master-only Edie tags and 90 `@Event<SampleName>` user-sample tags
(one sample tag, `@EventFrameShiftDriveCharging`, is shared, so
209 + 35 + 90 - 1 = 333). The full coverage table, exclusions, spelling
variants and out-of-scope surfaces live in [`audit.md`](audit.md). Related
references: [`workflow.md`](workflow.md),
[`writing-brief.md`](writing-brief.md), [`lore-sources.md`](lore-sources.md).

## Plain shape: no voice tags

All 333 owned tags are **plain**: the ship AI speaks every line, so a content
line must not carry a `[<voice>]` tag. A plain line that carries a voice tag is
the error `voice_shape`. Character-chatter `[<name>]` syntax is not used in
this family, and a line may carry any number of inline `<token>` tokens. A
leading filter is allowed (see below); voice tags are not.

## Filters: the 21 wiki filters

Only these **21 filters** (the wiki "Filters for refining @tag phrase
selection" section) are allowed. The filter markers are parenthesised names
in a contiguous leading chain, e.g. `(profanity)(innuendo)...`; one or more in
sequence. A marker anywhere else in the line is `filter_position`; an unknown
marker is `filter_unknown`.

| Filter | Eligible when |
|---|---|
| `allbusiness` | All Business Mode ON (and when OFF, only non-allbusiness lines are selectable) |
| `profanity` | Profanity Mode ON |
| `dislikesmining` | Dislikes Mining ON |
| `flirt` | Sweetheart Mode (Setting key `Flirt`) ON |
| `innuendo` | Innuendo ON |
| `alcohol` | Alcohol Free OFF |
| `vegan` | Vegan OFF |
| `toughlove` | Tough Love ON |
| `crime_neutral` / `crime_dislike` / `crime_like` | Attitude to committing crimes = Neutral / Dislikes / Likes |
| `CMDRisMale` / `CMDRisFemale` | Commander Gender = Male / Female |
| `AIisMale` / `AIisFemale` | CoPilot Gender = Male / Female |
| `XenoStance_Anti` / `XenoStance_Peace` / `XenoStance_Pro` | Stance on Xenos = Anti / Peace / Pro |
| `homesystem` / `nothomesystem` | In the home system / not in the home system |
| `notranslate` | Non-gating (translation only); allowed and counted, ignored by the silence report |

Filters outside those 21 (`forcetannoy`, `forceradio`, `ignore_if_economy`,
`enjoysmining` and anything else) are `filter_unknown`.

**All Business special semantics.** `(allbusiness)` is allowed (unlike the
fleet-carrier family). When All Business Mode ON, ONLY lines flagged
`(allbusiness)` are selectable: non-flagged lines are not eligible even when
they carry no other filter. When All Business Mode OFF, allbusiness-flagged
lines are not selectable (only lines without `(allbusiness)` are eligible).
The filter report applies this complement rule for its All Business ON/OFF
rows instead of the generic absent-filter rule.

### Filter plan and quotas

The profile's rules `filters` list is the **filter plan**: each entry has a
canonical filter name and exactly one of `count` or `percent`. Count and
percent entries may mix across filters.

- **Planned lines** for a filter = its `count`, or
  `floor(T * percent / 100)` where **T** is the total phrase lines = the sum
  of every owned tag's effective target (target 0 excluded). Percent quotas
  use exact floor arithmetic; no balance remainder step is applied to
  filters.
- **Overlap is allowed:** a line may carry several filters and counts toward
  each one's quota; quotas may sum over 100% of T. Unfiltered lines count
  toward no filter.
- A filter absent from the plan has quota 0 and must not appear in content.
- A known filter on a line that is absent from the plan is the error
  `filter_unplanned`.
- The actual number of phrase lines carrying each planned filter must equal
  its planned lines; a mismatch is `filter_count`, naming the filter, the
  actual count and the planned count. Lines are counted once per distinct
  planned filter they carry in the leading filter chain.
- `(notranslate)` is allowed and counted but is non-gating in the silence
  report.

## Allowed tokens

- **Allowed token set for a tag** = the tag's per-tag wiki event tokens union
  the filtered 2026-12-29 master snapshot tokens for that tag union the 31
  wiki global tokens union any live master observations for that tag (filtered
  the same way). Resolution is case-insensitive; an optional leading `$` is
  part of the token name (`$bodyShort` is its own allowed token, not
  `bodyShort`).
- **Wiki global tokens (31):** `Commander`, `Nice`, `cmdrname`, `cmdraddress`,
  `myshipname`, `fuellevels`, `starsystem`, `randomstarsystem`, `stationname`,
  `fcCaptain`, `fcRefuel`, `fcRepair`, `fcRearm`, `fcCommodities`,
  `fcVoucherRedemption`, `fcExploration`, `fcShipyard`, `fcOutfitting`,
  `fcCarrierFuel`, `fcBlackMarket`, `fcVistaGenomics`, `fcPioneerSupplies`,
  `fcBartender`, `shipAIName`, `mycallsign`, `callsign`, `othercallsign`,
  `flightnum`, `shipCorporation`, `shipCorpShipType`, `localdestination`.
  `shipAIName` is Edie's spoken name from EDCoPilot Settings; `<Commander>`,
  `<cmdraddress>` and `<cmdrname>` expose the commander's address and
  nicknames.
- **Per-tag wiki event tokens** come from the wiki phrase lists page's Event
  Tokens column (2026-12-29 snapshot), plus the scan gender tokens (`gf`,
  `gfi`, `gfh`, `gp`, `go`, `gfpast`, `g`, `glike`, `gneed`) on the five scan
  tags whose wiki text says "gender tokens (see below)".
- **Master-observed per-tag tokens** come from the 2026-12-29 master snapshot
  for owned tags, filtered to exclude:
  - delivery/emote tokens (`<STYLE:...>` tags never match the token regex;
    `LAUGH`, `SIGH`, `BREATH`, `CLEARTHROAT`, `COUGH` and `YAWN` are
    excluded);
  - user-defined helper token references (tokens whose name is a master tag
    name, e.g. `Custom*`, `CustomStationFarewell`, `PPP`, `Acknowledged`, and
    the undefined suppressors `none`/`none2`).
- **Live master observations:** when the master file is present at runtime,
  its per-owned-tag tokens are unioned in with the same exclusions, so a
  master update does not false-flag. When the master file is absent, one
  `master_missing` warning is emitted and `token_unknown` findings degrade to
  warnings (the shipped baseline still resolves known tokens).
- **Writing rule:** use literal prose plus the tag's documented wiki event
  tokens, the wiki global tokens, and — where the wiki is silent or the master
  shows the real spelling (`<$parmSignalType>`, `<$contentlevel>`,
  `<$hostCommander>`, `<$crewmate>`, `<pirateName>`,
  `<$waypointsRemaining>`, `<$jumpsremaining>`, `<$bookmarkCount>`,
  `<$systemOrSystems>`, `<$systemsOrSystems>`, ...) — the tag's
  master-observed event tokens. Note `$coreMaterial` is the real spelling only
  on `@MiningCoreDetected` and `@MiningCoreFoundFirstAttempt`; the other
  mining tags use the `$`-less `<coreMaterial>`. Never compose against
  user-defined/helper tokens (`<Custom...>`, `<LAUGH>`, etc.).
- **User-defined tokens are out of scope:** `@RandomShipName`, tag pools and
  other user-defined tokens are never authored by this skill.

### Delivery tokens are forbidden

Any `<STYLE:...>` tag or emote token in a content line is the error
`delivery_token_forbidden`. The delivery/emote tokens are `<STYLE:...>` and
`<LAUGH>`, `<SIGH>`, `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`, `<YAWN>`. They
are documented in the master but not on the wiki token page; a backlog item
tracks verifying support across speech providers.

## File format and attribution

A block in the generated family file (and in a live block) is:

```text
<!-- Prompted-By: <commander>
<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-copilot-events@<version>
@<OwnedTag>
REPLACE
<line 1>
<line 2>
```

- The two attribution comment lines sit directly above `@<OwnedTag>` with no
  blank line between them and the tag. `Prompted-By:` records the commander;
  the `Authored-By:` line records the tool, model and thinking level with the
  skill name and version. The parser splits `(<model>#<thinking_level>)` at
  the last `#`. There is no manifest for this family: the attribution comments
  are the provenance.
- `REPLACE` is a global option for the whole family: it appears as the first
  content line of every block only when the rules' `replace_shipped` is true;
  otherwise it must not appear (`replace_unexpected`), and a missing `REPLACE`
  when `replace_shipped` is true is `replace_missing`. A `REPLACE` after the
  first content line or repeated is `replace_position`.
- Blocks are separated by exactly one blank line; the file ends with one
  trailing newline; the first line of a non-empty family file is the first
  attribution line (no file header, no `UPDATEDB`). A blank line closes the
  current tag block (and resets the comment run), so a content line after a
  blank line is `outside_block`; a comment line also closes the current block.
- Each phrase is one line. `[example]` and `[\example]` are Space Chatter
  syntax, not copilot-events syntax: a line containing either is the error
  `example_wrapper`.
- `UPDATEDB` is forbidden in the copilot-events file: a `UPDATEDB` line is
  the error `updatedb_forbidden`.
- **No probability prefix:** `{N}` is forbidden anywhere in this family, in
  every tag and every position; a brace prefix at the start of the line
  (before or after the leading filter chain), malformed or not, is the error
  `probability_forbidden`.
- Live-block ownership is decided by the attribution pair's `Authored-By`
  naming `using edcopilot-copilot-events@<version>` directly above the `@Tag`
  line (no blank line between). The `Prompted-By` value does not affect
  ownership. An owned-tag live block without this skill's attribution is
  `tag_conflict` in `validate --live` and refuses push.
- `edcpe.py content` parses the family file back into blocks: each returned
  block carries its `tag`, phrase `lines` (`REPLACE` excluded) and
  `provenance` from the attribution pair. A parser finding — including
  `attribution_missing` or `attribution_invalid` — is a refusal: `content`
  prints the findings on stderr and exits 1 with no JSON. Repair the pair (the
  exact two-line form naming this skill) or do a full rewrite.

## Encoding and line endings

- Content lines are printable ASCII (`0x20`-`0x7E`); a non-ASCII or control
  character in a content line is the error `ascii`. Attribution comment lines
  are exempt from the ASCII rule and may carry the 🤖 emoji.
- Output is UTF-8 without BOM. Every read uses `utf-8-sig`, so a BOM on input
  is tolerated, not a finding. Bytes that are not valid UTF-8 are the error
  `encoding`.
- The writer preserves the existing family file's dominant newline style; a
  new file uses `os.linesep`. Push preserves the live file's dominant
  newline. The rules JSON file is UTF-8 without BOM with LF line endings and
  schema key order.

## Canon meta-terms and banned words

When the rules' `canon_as_reality` is true (the default), the validator bans
these case-insensitive word-boundary matches in phrase text as the error
`canon_meta`:

`Elite Dangerous`, `game`, `gamer`, `gaming`, `player`, `players`,
`simulation`, `simulated`, `NPC`, `NPCs`, `respawn`, `gameplay`, `developer`,
`developers`.

When `canon_as_reality` is false the built-in list is not applied; the
configured `banned_words` are applied regardless, as whole-word
case-insensitive matches, the error `banned_word`.

## Counts, targets and duplicates

- The effective target for an owned tag is the `count` of the first
  `target_overrides` entry whose `pattern` matches the tag name
  (case-insensitive `fnmatchcase`, both sides lowercased; the list order is
  its precedence), else `target_total`, capped at 2 for the five short
  name/address/acknowledgement tags (`DefaultCommanderAddress`,
  `AdditionalCommanderAddressMale`, `AdditionalCommanderAddressFemale`,
  `AdditionalCommanderAddressNonGender` and `ConfirmedCommander`) when
  `target_total` is an integer greater than 2. A user override always wins
  uncapped; a target of 0 (including `target_total` 0) excludes the tag (no
  block). A configured plan requires an effective target for every owned tag
  (`rules` finding otherwise).
- `edcpe.py rules targets` prints advisory `warning:` lines on stderr for a
  high repetition risk (targets above 8 with no filter register carrying
  lines or fewer than 4 variation sources) while still exiting 0; see the
  variation warning and gate in [`workflow.md`](workflow.md) and the
  first-round sameness audit in [`review.md`](review.md).
- A count mismatch (each block's phrase-line count must equal its tag's
  effective target), a block missing for a positive target, and a block
  present for target 0 are `count_tag`.
- Exact duplicate phrase lines within one tag are the error `duplicate`.
  Near-duplicates are the reviewer's job ([`writing-brief.md`](writing-brief.md)).
- Theme balance (every line belongs to one theme) and filter quotas are
  planning and review rules; filter quotas are also mechanically checked
  (`filter_count`/`filter_unplanned`), themes are not a validator finding
  because the file format has no per-line theme field.

## The master file is read-only

EDCoPilot's shipped master file
(`<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt`) is used read-only
as the token inventory; the skill never writes it, and EDCoPilot replaces it
on update. When the master file is absent, validation degrades to the shipped
baseline (`master_missing` warning).

Master-file quirks the observer handles:

- an `@<name>` line opens a block only when the name is one of the 333 owned
  tags (any other `@` line closes the current block);
- a blank line closes the block;
- comment, `UPDATEDB`, `REPLACE` and `img_url=` lines are skipped;
- repeated blocks for the same tag are unioned;
- token names are kept as observed (resolution is case-insensitive later);
  `<STYLE:...>` tags, delivery tokens, `none`/`none2` and tokens equal to any
  master tag name are excluded.

The master is never copied and its malformed or helper-token lines are never
used as generated content.

## Live mode

`edcpe.py validate --live` validates only blocks in the live SpeechExtensions
file carrying this skill's attribution (an owned-tag block without it is
`tag_conflict`). It ignores every other tag and line (station events, system
content, canned phrases, fleet-carrier events, user content) and does not
require owned tags absent from live to be present. Filter checks still run
over the checked blocks, but are skipped when live holds no attributed blocks
at all (a fresh profile that has never been pushed or after a profile swap
removed them), so the full profile filter plan is not reported as missing.
`--live` against old live blocks can legitimately
report `replace_missing`/`replace_unexpected` or count mismatches after a rule
change until the next push replaces them: validate the generated family first,
push, then re-run `validate --live`.

## Validation codes

Findings print as `error:` or `warning:` lines on stderr. Warnings never fail
(exit 0); any error fails (exit 1).

| Code | Level | Meaning |
|---|---|---|
| `rules` | error | configured profile rules have a problem (in family validation and `write` includes an owned tag with no configured target) |
| `encoding` | error | target file is not valid UTF-8 |
| `outside_block` | error | non-blank, non-comment line outside any open tag block |
| `tag_unknown` | error | tag line names no owned tag, or carries `<~>` fields |
| `tag_duplicate` | error | the same tag appears in more than one block |
| `updatedb_forbidden` | error | a `UPDATEDB` line in the file |
| `example_wrapper` | error | `[example]` / `[\example]` in a line (Space Chatter syntax) |
| `attribution_missing` | error | family block has no two-line attribution pair directly above its tag |
| `attribution_invalid` | error | pair malformed or `Authored-By` does not name this skill |
| `tag_conflict` | error | (`--live` only; push refuses similarly) an owned tag has a live block without this skill's attribution |
| `replace_unexpected` | error | `REPLACE` when `replace_shipped` is false |
| `replace_missing` | error | `replace_shipped` true but the block has no `REPLACE` first content line |
| `replace_position` | error | `REPLACE` after the first content line or repeated |
| `voice_shape` | error | a plain line carries a `[<voice>]` tag (all tags are plain) |
| `filter_unknown` | error | filter marker not one of the 21 canonical filters |
| `filter_position` | error | filter marker after the start of the line / not in the leading filter chain |
| `filter_unplanned` | error | a known filter appears on a line but is not in the profile's filter plan |
| `filter_count` | error | actual line count carrying a planned filter differs from its planned lines |
| `delivery_token_forbidden` | error | a `<STYLE:...>` or emote token (`<LAUGH>`, `<SIGH>`, `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`, `<YAWN>`) appears |
| `probability_forbidden` | error | `{N}` prefix anywhere in this family, or malformed prefix |
| `token_unknown` | error / warning | token not in the tag's allowed set (warning when master missing) |
| `count_tag` | error | content line count for a tag differs from its effective target; block present for target 0; missing block for a positive target |
| `duplicate` | error | exact duplicate content line within a tag |
| `banned_word` | error | a configured banned word appears (whole-word, case-insensitive) |
| `canon_meta` | error | a canon meta-term appears while `canon_as_reality` is true |
| `ascii` | error | non-ASCII or control character in a content line |
| `master_missing` | warning | SpeechExtensions master file absent; token checks degrade to the baseline |
