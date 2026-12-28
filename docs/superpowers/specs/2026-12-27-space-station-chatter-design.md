# EDCoPilot space station chatter skill design (rename + station events family)

**Date:** 2026-12-27
**Status:** approved by the human through the 2026-12-27 interview; builder
decisions are marked as correctable
**Version target:** 2.0.0 (rename of `edcopilot-space-chatter`; adds the
SpeechExtensions station events family to the same skill)

## Intent and why

EDCoPilot's station speech lives in two different custom files:

- `EDCoPilot.SpaceChatter.Custom.txt` — static station Space Chatter
  conversations (`[example]` blocks, one speaking turn per line). The
  `edcopilot-space-chatter` skill (1.0.0) already authors it whole.
- `EDCoPilot.SpeechExtensions.Custom.txt` — the SpeechExtensions event
  tags: **Station Chatter Events**, **Station Social Chatter Events**,
  **Construction Chatter Events**, and `@FullDockingSequenceDialogue`. These
  use a different syntax (one `@Tag` line followed by single-line candidate
  phrases; multi-character conversations are one line with `[<voice>]`
  chunks; `(filter)` markers; `{N}` probability prefixes; `REPLACE`; optional
  attribution comments). The `edcopilot-system-content` skill (edcg) and the
  `edcopilot-canned-phrases` skill (edcph) already author their own managed
  families into that live file.

The human's ruling (2026-12-27): EDCoPilot's file separation does not align
with how the skills should be organised. The skill is renamed
`edcopilot-space-station-chatter` and owns everything spoken around a space
station: its existing Space Chatter family and the new SpeechExtensions
station events family. Future skills (crew chatter, chit-chat) come
separately, even where they write the same or similarly-named EDCoPilot
files. The new family gets its own generated family file in the content
repository so another user can copy just that content.

The quality bar stays the one from the space-chatter skill: content must
**make sense**, stay in character, fit its tokens and respect the master's
per-event shape; a deterministic validator plus an independent reviewer
guard it.

## Goals

- Rename the skill identity to `edcopilot-space-station-chatter`
  (folder + `name:` frontmatter + version 2.0.0 + docs/CI references).
  **Identity only**: launcher `scripts/edcsc.py`, package `edcsc/`,
  `EDCSC_*` env vars, `context/space-chatter/*` paths and
  `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt` stay
  unchanged so existing content repositories and tests keep working.
- Keep the Space Chatter family's behaviour byte-compatible (rules/manifest
  schemas, commands, outputs, whole-file push semantics).
- Add the SpeechExtensions station events family inside the same skill:
  - Owned tags: 34 (the wiki's Station Chatter Events, Station Social
    Chatter Events, Construction Chatter Events, plus
    `@FullDockingSequenceDialogue`).
  - Own generated family file
    `generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`.
  - Own rules file
    `context/station-events/edcopilot-space-station-chatter.events.rules.json`.
  - Parallel command group `edcsc.py events rules|status|content|validate|write|push`
    with `doctor` shared.
  - Surgical push into the shared live
    `EDCoPilot.SpeechExtensions.Custom.txt`, scoped by the skill's two-line
    attribution pair, refusing foreign owned-tag blocks, preserving every
    other line.
- The events family follows each event's shape as shipped in
  `C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt` and as documented on
  the wiki phrase-lists page, especially which tokens and voices are
  permitted per event.
- Interview → rules → preview gate → generate → write → validate →
  independent review → push → commit/restart/test, mirroring the space
  chatter flow for the events family too.
- Code reuse by copy/adapt from edcg into the skill's package: skills stay
  self-contained (no cross-skill imports, no shared module, no build step).
- Tests: hermetic pytest suite, `skills-ref validate`, README/backlog/CI
  updates and the shared `generated/README.md` template updated in all three
  skills.

## Non-goals

- Per-station `@StationChatter<~>{system}<~>{station}` tags (edcg authors
  these for colonised systems).
- `@FullDockingSequenceDialogue` is in scope; other Docking & Starport
  Events (e.g. `@StationGreeting<~>`, `@AutomatedDocking`) are not.
- `@StationDockedControlledByOwnFaction` (wiki "future placeholder").
- Master-only variants for v1: `@SocialSpace*OwnFCExclusive` /
  `…OwnFCAdditional`, all `…IfDateIs<MM-DD>` date tags (incl.
  `@StationChatterMiscIfDateIs…`), and the master's helper-token tags
  (`@Constructionsitethanks`, `@Constructionsitegreeting`, …). The rules
  schema leaves room to allow them later.
- Authoring against the master's user-defined token library (`<Thanks>`,
  `<IllCULater>`, `<Constructionsitethanks>` …) — a later topic; generated
  lines use literal prose plus the per-event/global documented tokens.
- Per-tag replace overrides (the global supplement/REPLACE option is now;
  per-tag is a later extension).
- `UPDATEDB` database upload from this skill (edcg owns the marker cycle for
  its systems; this family never writes `UPDATEDB`).
- Changing the sibling skills' behaviour. The only shared-file edits are the
  `generated/README.md` template in all three skills and its tests, plus
  docs/CI listing the renamed skill and the new family.

## Decided by the human (2026-12-27 interview)

- **Rename scope:** identity only (`edcopilot-space-station-chatter`, 2.0.0);
  launcher/package/env vars/existing content paths unchanged.
- **One skill, two families:** Space Chatter conversations and Station
  speech events coexist in `edcopilot-space-station-chatter`; later crew
  chatter etc. are separate skills.
- **New family names:** family file
  `generated/EdCoPilot.SpeechExtensions.Custom/Station-Events.txt`; state
  `context/station-events/`; commands `edcsc.py events rules|status|content|validate|write|push`;
  `doctor` shared.
- **Scope (34 tags):** generic Station Chatter events (17), docked-state
  events (7: 5 reputation tags, Thargoid probing, under attack), Social
  Space (7: Ads, Topical, TopicalPREVIOUS, Galnet, GalnetPREV, Chatter,
  PARKED), Construction (2: `@ConstructionSiteGreeting`,
  `@ConstructionStationChatter`), and `@FullDockingSequenceDialogue` (the
  human explicitly added it). Per-station `@StationChatter<~>`,
  `@StationDockedControlledByOwnFaction`, master-only variants and helper
  tokens are out.
- **REPLACE:** the skill asks the user in the interview whether to supplement
  the shipped lines or `REPLACE` them; a single **global** option in the
  rules (`replace_shipped`); per-tag later.
- **Shape/style:** follow the master's shipped shape and the wiki phrase
  lists, especially which tokens and voices are permitted per event.
- **Tokens:** literal prose plus per-event/global documented tokens; the
  master's user-defined token library is not authored against (later).
- **Filters / probability / AdVoice numbering:** known filters only
  (wiki + `ignore_if_economy` + `forcetannoy`); ads/topical always carry
  `(forcetannoy)`; docking lines may carry `(ignore_if_economy)` as the
  master does (not mandated); `(allbusiness)` not used; `{N}` allowed only in
  `@StationChatterMisc`; AdVoice numbering follows the newer master
  (`@SocialSpaceChatterAds` AdVoice2–6 for ads, AdVoice1 only for
  station-announcement lines; Topical AdVoice1–7;
  TopicalPREVIOUS AdVoice1–9).
- **Push:** surgical merge into `EDCoPilot.SpeechExtensions.Custom.txt`,
  attribution-scoped; refuse if an owned tag exists without the skill's
  attribution; same runtime deploy flow as today's space-chatter push.
- **Content plan/rules/gates:** per-tag targets (default + overrides) and
  themes/topics as guidance; same four-phase interview, preview gate, 3-round
  fresh-context review loop; top-up default (never trim) with full rewrite
  offered; no manifest for the events family (family file + rules are the
  state); two-line attribution comments in the family file.
- **Shared creative-direction rules (follow-up, 2026-12-27):** the themes
  (with their count/percent balance), tone, banned words, lore sources,
  canon-as-reality and language are shared by both families in the Space
  Chatter rules file; the counts stay per family (Space Chatter conversations
  and turns; Station Events per-tag targets, e.g. a default per tag with a
  `@FullDockingSequenceDialogue` override of 40). The same theme balance
  applies to both families' content; see "Revision 2026-12-27b".
- **Validation:** as listed in this document (structure, per-event
  tokens/voices, filters, `{N}`, counts, duplicates, ASCII, canon terms,
  banned words, master-missing degradation).
- **Code reuse:** copy/adapt the SpeechExtensions syntax helpers from edcg
  into this skill's package; no shared/stamped module.
- **Delivery:** spec + plan, worktree, subagent-driven work, README/backlog/CI
  and shared template updates, install into the context repo for the human's
  fresh-context test, then one commit on `main` (no remote push).
- **Models:** DeepSeek V4.1 Flash 1214 (`opencode/deepseek-v4.1-flash`) for
  development; `opencode/claude-sonnet-5-6` only for review dispatches.

## Decided by the builder (stated, correctable)

- Events rules JSON schema key order and defaults (below); target resolution
  order (override list first match wins, else `target_total`).
- Events rules CLI surface: `rules show`, `rules set`, `rules list-set`,
  `rules target-add <pattern> <count>`, `rules target-remove <pattern>`,
  `rules targets`, `rules theme-add <name> --description <text> [--lore <text>]`,
  `rules theme-edit <name> [...]`, `rules theme-remove <name>`.
- The exact validation codes (below).
- Attribution pair rendered for every events block:
  `<!-- Prompted-By: <commander>` then
  `<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-space-station-chatter@<version>`
  directly above the `@Tag` line; the two lines are parsed back by
  `events content` for top-up provenance preservation.
- Push reconciliation details: the family file is the complete content set
  for the owned tags, so push also removes this skill's attributed blocks for
  owned tags absent from the family file (target 0); runtime commit subject
  `feat: deploy station events custom file`.
- Doctor/status wording for the events lines (below).
- Shared template `assets/generated-readme.md` in all three skills gets a new
  mapping row and push/manual-copy text; tests extended.
- Tests layout: new `tests/test_station_events/` (or files under
  `tests/test_space_chatter/`); implementation choice, both hermetic.

## Skill identity and structure

- Folder and `name:` become `edcopilot-space-station-chatter`.
- Version 2.0.0 in SKILL.md `metadata.version`, `edcsc.__version__`, and the
  events attribution `Authored-By` line.
- `common/config.py` `SKILL_NAME` becomes `edcopilot-space-station-chatter`;
  all path constants for the existing Space Chatter family are untouched.
- SKILL.md keeps the ten-section spine (Setup, Process, Resume rule,
  Interview, Preview gate, Independent review, Write and push, Commit
  conventions, Human gates, References), under 500 lines, extended with a
  family-routing overview: the user's intent picks the Space Chatter family
  or the Station Events family (`edcsc.py events …`), each with its own
  rules state and generated file. Doctor is shared.
- New references (names are builder's call):
  - `references/events-format.md` — the events format, 34-tag table, shapes,
    tokens/voices per event, filters, `{N}`, REPLACE, attribution,
    validation codes.
  - `references/events-workflow.md` — events commands, rules model, payload,
    write, push, surgical merge, runtime git/backups, status.
  - `references/events-interview.md` — events interview phases.
  - `references/events-writing-brief.md` — writing guidance and examples for
    the events family.
  - Existing `references/format.md`, `workflow.md`, `interview.md`,
    `writing-brief.md`, `review.md` stay the Space Chatter references;
    `lore-sources.md` is shared by both families (updated to mention the
    events family). `review.md` gains the events review inputs/checklist or
    points to the events reviewer prompt.
- New assets: `assets/events-rules-example.json`,
  `assets/events-reviewer-prompt.md`; existing `assets/rules-example.json`,
  `assets/reviewer-prompt.md`, `assets/generated-readme.md` stay.

## Family A — Space Chatter (unchanged)

Behaviour, CLI, state files, outputs, whole-file push, manifest provenance
and tests stay as shipped in the 2026-12-25 design (with its 2026-12-26
corrections). The only changes are the skill folder/name/version and doc
references. Paths stay:

- rules `context/space-chatter/edcopilot-space-chatter.rules.json`
- manifest `context/space-chatter/edcopilot-space-chatter.manifest.json`
- family `generated/EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt`
- live `<EDCoPilot root>/User custom files/EDCoPilot.SpaceChatter.Custom.txt`
- master `<EDCoPilot root>/working/EDCoPilot.SpaceChatter.txt`

## Family B — SpeechExtensions station events

### The 34 owned tags and their shapes

Shape classes: **plain** — no voice tags allowed; **voice-led** — every
content line must begin with `[<allowed voice>]` (no leading filter);
**mixed** — a line may be plain or carry voice tags (including inline).

| # | Tag | Shape | Wiki Event Tokens (phrase-lists) | Voices (master/wiki) |
|---|---|---|---|---|
| 1 | `@StationChatterDockingRequest` | plain | `<callsign>`, `<localdestination>` | — |
| 2 | `@StationChatterDockingStandby` | plain | `<callsign>` | — |
| 3 | `@StationChatterDockingAccepted` | plain | `<callsign>` | — |
| 4 | `@StationChatterDockingReminder` | plain | `<callsign>` | — |
| 5 | `@StationChatterClearThePad` | plain | `<callsign>` | — |
| 6 | `@StationChatterDockingShipConfirm` | mixed | None | stationname |
| 7 | `@StationChatterReminderResponseHold` | plain | None | — |
| 8 | `@StationChatterReminderResponseGranted` | plain | None | — |
| 9 | `@StationChatterPadExcuse` | plain | None | — |
| 10 | `@StationChatterDockingRejectFCLockdown` | plain | `<callSign>` | — |
| 11 | `@StationChatterMissedTheFCJump` | plain | None | — |
| 12 | `@StationChatterGoingBountyHunting` | plain | None | — |
| 13 | `@StationChatterGoingBountyHuntingResponse` | plain | None | — |
| 14 | `@StationChatterShipDeparting` | plain | `<post>` | — |
| 15 | `@StationChatterShipDeparturePostComment` | mixed | None | stationname |
| 16 | `@StationChatterControlConfirmDeparture` | plain | `<callsign>` | — |
| 17 | `@StationChatterMisc` | mixed | `<post>` | ship1, ship2, stationname |
| 18 | `@StationDockedRepIsAllied` | voice-led | `<cmdrname>` | stationname |
| 19 | `@StationDockedRepIsFriendly` | voice-led | `<cmdrname>`, `<stationFaction>` | stationname |
| 20 | `@StationDockedRepIsNeutral` | voice-led | `<stationFaction>` | stationname |
| 21 | `@StationDockedRepIsUnfriendly` | voice-led | `<cmdrname>` | stationname |
| 22 | `@StationDockedRepIsHostile` | voice-led | `<cmdrname>` | stationname |
| 23 | `@StationDocked_Thargoid_Probing` | voice-led | `<cmdrname>` | stationname |
| 24 | `@StationDocked_UnderAttack` | voice-led | `<cmdrname>` | stationname |
| 25 | `@FullDockingSequenceDialogue` | voice-led | None | ship1, stationname |
| 26 | `@SocialSpaceChatterAds` | voice-led | `AdVoice1`–`AdVoice6` (wiki also lists `Advoice4`) | AdVoice1–AdVoice6 |
| 27 | `@SocialSpaceTopicalAnnouncements` | voice-led | `AdVoice1`–`AdVoice7` | AdVoice1–AdVoice7 |
| 28 | `@SocialSpaceTopicalAnnouncementsPREVIOUS` | voice-led | `AdVoice1`–`AdVoice9` | AdVoice1–AdVoice9 |
| 29 | `@SocialSpaceGalnetChatter` | voice-led | ship1–ship3 | ship1, ship2, ship3 |
| 30 | `@SocialSpaceGalnetChatterPREV` | voice-led | ship1, ship2 | ship1, ship2 |
| 31 | `@SocialSpaceChatter` | voice-led | ship1–ship3 | ship1, ship2, ship3 |
| 32 | `@SocialSpaceChatterPARKED` | voice-led | ship1–ship3 | ship1, ship2 |
| 33 | `@ConstructionSiteGreeting` | plain | none | — |
| 34 | `@ConstructionStationChatter` | voice-led | dialog characters e.g. `[<ship1>]` | ship1, ship2, stationname |

Notes:
- Wikipedia names `@SocialSpaceTopicalAnnouncementsPREVIOUS` and
  `@SocialSpaceGalnetChatterPREV` have no master block in the 2026-12 master;
  their allowed sets come from the wiki table (voices/tokens) alone.
- `@SocialSpaceChatter`'s master contains 31 lines with a filter before the
  first voice tag (`(alcohol)[<ship1>]…`); generated content must put the
  filter after the voice tag (the readable-prefix bug edcg documented) —
  the validator enforces `filter_position` and the shape is voice-led.
- The wiki Event Tokens column is the wiki's per-event list; the master's own
  block(s) for the event are the second source.

### Allowed tokens and voices per event

- **Allowed token set for a tag** = the wiki Event Tokens for that tag
  (normalised case-insensitively) ∪ the tokens appearing in the master's
  block(s) for that tag (all copies) ∪ the wiki global tokens
  (`Commander`, `Nice`, `cmdrname`, `cmdraddress`, `myshipname`,
  `fuellevels`, `starsystem`, `randomstarsystem`, `stationname`,
  `fcCaptain`, `shipAIName`, `mycallsign`, `callsign`, `othercallsign`,
  `flightnum`, `shipCorporation`, `shipCorpShipType`, `localdestination`).
  Resolution is case-insensitive; voice tags (`[<name>]`) are stripped
  before token scanning, so voice names are never token findings.
- **Allowed voice set for a tag** = the wiki Event Tokens that are voice
  names ∪ the voices appearing in the master's block(s) for that tag.
  The static baseline table (wiki + 2026-12 master snapshot) ships in the
  validator; when the master file is present at runtime, its per-tag tokens
  and voices are unioned in so a master update does not false-flag.
- **Master missing:** one `master_missing` warning; the shipped baseline
  table (wiki + 2026-12 snapshot) still resolves known tokens/voices, and
  findings outside the allowed set degrade to warnings rather than errors
  (the validator cannot distinguish a stale snapshot from a bad token).
- Generated content sticks to literal prose plus the event/global tokens;
  helper-token names found in the master are permitted by the validator
  (they are in the master block) but are not authored against in this
  version.

### File format (family file and live blocks)

- Block shape (family file):
  ```
  <!-- Prompted-By: <commander>
  <!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-space-station-chatter@<version>
  @<OwnedTag>
  [(REPLACE)]            (only when rules.replace_shipped is true; first content line)
  <line 1>
  <line 2>
  ```
  Blocks are separated by exactly one blank line; the file ends with one
  trailing newline. The first line of a non-empty family file is the first
  attribution line (no file header, no `UPDATEDB`).
- Each phrase is one line; a multi-character conversation is one line with
  `[<voice>]` chunks (`[<ship1>]…[<station2>]…`); `[example]`/`[\example]`
  are not valid here (Space Chatter syntax only).
- Comment lines (`<!-- …`) are allowed structurally (EDCoPilot ignores them);
  the two-line attribution pair is required above every family block.
- Content lines are printable ASCII (0x20–0x7E); attribution comment lines
  may carry the 🤖 emoji. Output UTF-8 without BOM; the writer preserves the
  existing family file's dominant newline (a new file uses `os.linesep`).
- `{N}` probability prefix (N a positive integer) is allowed only at the
  start of a line in `@StationChatterMisc`.

### Filters and AdVoice conventions

- Known filter names: the wiki filter list plus `ignore_if_economy` and
  `forcetannoy` (undocumented but used by the master). Unknown filters are
  `filter_unknown` errors.
- Position: on a line carrying a voice tag, every filter marker must follow
  the first voice tag (`[<AdVoice1>] (forcetannoy)…`); a filter before the
  first voice tag is `filter_position` error. On a voice-less line a filter
  may lead the line (`(ignore_if_economy)Control, …`).
- `@SocialSpaceChatterAds` and `@SocialSpaceTopicalAnnouncements*` lines
  always carry `(forcetannoy)` (the writer does not auto-insert it; the
  validator requires it on those tags — `filter_missing` error when absent;
  the writing brief states it). Docking/control lines may carry
  `(ignore_if_economy)` (optional, as in the master).
- `(allbusiness)` is not used in generated content (`filter_banned` error
  when present).
- AdVoice numbering: `@SocialSpaceChatterAds` lines use `<AdVoice2>`–`<AdVoice6>`
  for ads, `<AdVoice1>` only for station-announcement-style lines;
  `@SocialSpaceTopicalAnnouncements` `<AdVoice1>`–`<AdVoice7>`;
  `@SocialSpaceTopicalAnnouncementsPREVIOUS` `<AdVoice1>`–`<AdVoice9>`.

### Attribution pair and provenance

- Every family block is written by `events write` with the resolved
  provenance (top-level payload default, per-block override):
  `prompted_by` from payload or content config `[commander].name` or
  `unknown`; `model`/`thinking_level` from payload (required non-empty);
  fields normalised like the sibling writers (CR/LF → space, strip, blank →
  `unknown`).
- `events content` parses the family file back, returning each block's tag,
  lines and parsed provenance (`Prompted-By:` value; `model` =
  `(<model>#<thinking>)` split at the last `#`; unparseable pair → provenance
  `null`, which a top-up must handle by explicit provenance or full rewrite).
- **Top-up provenance ruling (builder check, 2026-12-27):** a block carried
  over unchanged keeps its parsed provenance; a block whose content changed
  (lines added, removed or edited) is stamped with the current payload's
  provenance, because the attribution pair is a retrospective record of the
  model that last wrote that block. Top-up that adds lines to an existing
  tag block is therefore a modified block and takes the current session's
  provenance; untouched blocks keep theirs.
- Live-block ownership is decided by the attribution pair's `Authored-By`
  naming `using edcopilot-space-station-chatter@<version>` directly above
  the `@Tag` line (no blank line between). The `Prompted-By` value does not
  matter for ownership.

### Events rules model

> **Revised by "Revision 2026-12-27b" below:** the on-disk events rules file
> holds only the three events quantities (`replace_shipped`, `target_total`,
> `target_overrides`); the themes/tone/banned_words/lore_sources/
> canon_as_reality/language keys are shared with the Space Chatter rules file
> and read from there. The schema below is the merged `events rules show`
> document.

`context/station-events/edcopilot-space-station-chatter.events.rules.json`,
merged with the shared keys from `context/space-chatter/edcopilot-space-chatter.rules.json`,
one effective JSON document, keys in this order:

```json
{
  "replace_shipped": false,
  "target_total": 8,
  "target_overrides": [
    {"pattern": "SocialSpace*", "count": 12}
  ],
  "themes": [
    {
      "name": "station-life",
      "description": "Everyday station traffic, docking and control exchanges.",
      "lore": ""
    }
  ],
  "tone": ["procedural, dry station traffic control"],
  "banned_words": [],
  "lore_sources": ["context/systems/"],
  "canon_as_reality": true,
  "language": "English"
}
```

- Defaults before configuration: `replace_shipped` false; `target_total`
  null; `target_overrides` empty; `themes` empty; `tone`, `banned_words`,
  `lore_sources` empty; `canon_as_reality` true; `language` "English".
- `target_total`: integer ≥ 0 or null. Effective target for an owned tag =
  the `count` of the first `target_overrides` entry whose `pattern` matches
  the tag name (case-insensitive `fnmatchcase`, both sides lowercased; the
  list's order is its precedence), else `target_total`. A target of 0 means
  the tag is excluded (no block). A configured plan requires an effective
  target for every owned tag (`rules` finding when `target_total` is null and
  a tag has no override).
- `target_overrides`: ordered list of `{"pattern": non-empty string,
  "count": integer ≥ 0}`; duplicates are allowed but first wins.
- `themes`: guidance only (no allocation): unique case-insensitive
  non-empty `name`, non-empty `description`, string `lore`.
- `tone`, `banned_words`, `lore_sources`: lists of strings, same semantics
  as the Space Chatter family.
- `canon_as_reality` and `language`: same as Space Chatter.

### Commands (events group)

Uniform exit codes as the rest of the CLI: **0 success, 1 refused/findings,
2 usage error** (message on stderr). Existing top-level Space Chatter
commands stay unchanged; `doctor` checks both families.

| Command | Purpose |
|---|---|
| `edcsc.py doctor` | existing checks plus the events family: events rules/generated files as WARN when missing, SpeechExtensions master (WARN when missing), SpeechExtensions live file (WARN when missing), the existing runtime-repo line. FAIL only on the environment essentials as today. |
| `edcsc.py events rules show` | print the merged effective events rules JSON (nine keys: events keys merged with the shared keys read from the Space Chatter rules file), defaults when missing (progress in schema order, indent 2) |
| `edcsc.py events rules set <key> <value>` | scalar keys `replace_shipped`, `target_total` (events rules file) and `canon_as_reality`, `language` (shared Space Chatter rules file); other keys are usage errors (incl. `target_overrides`/`themes`) |
| `edcsc.py events rules list-set <key> [<item>...]` | replace `tone`, `banned_words`, `lore_sources` in the shared Space Chatter rules file; no items clears |
| `edcsc.py events rules target-add <pattern> <count>` | add an override to the events rules file (append) |
| `edcsc.py events rules target-remove <pattern>` | remove an override by exact pattern from the events rules file |
| `edcsc.py events rules targets` | print the resolved per-tag target table and the shared theme balance (per-theme event phrase quotas), or `error:`/`fix:` findings (exit 1) |
| `edcsc.py events rules theme-add <name> --description <text> (--count <n> \| --percent <p>) [--lore <text>]` | add a theme to the shared Space Chatter rules file (count or percent required, as `rules theme-add`) |
| `edcsc.py events rules theme-edit <name> [--description <text>] [--lore <text>] [--count <n> \| --percent <p>]` | edit a shared theme in place (at least one option; `--count` clears percent, `--percent` clears count) |
| `edcsc.py events rules theme-remove <name>` | remove a shared theme by case-insensitive name |
| `edcsc.py events validate [--live]` | validate the events family file (default) or the skill's attributed blocks in the live SpeechExtensions file (`--live`); findings `error:`/`warning:` on stderr; exit 1 on any error |
| `edcsc.py events content` | print the generated events content JSON: `present`, `family_path`, `blocks` (`tag`, `lines`, `provenance`), `tags` counts |
| `edcsc.py events write --payload <file\|->` | validate payload + rules, write family file atomically, refresh `generated/README.md`; invalid → aggregated `error:`/`fix:`, exit 1, nothing written |
| `edcsc.py events push [--co-author <value>]` | re-validate the family file and surgically reconcile its blocks into the live `EDCoPilot.SpeechExtensions.Custom.txt` (see Push) |
| `edcsc.py events status` | prose state summary for the events family; always exits 0 |

### Write payload (events)

```json
{
  "blocks": [
    {
      "tag": "StationChatterDockingRequest",
      "lines": [
        "(ignore_if_economy)Control, this is <callsign>. Requesting docking clearance."
      ],
      "provenance": {
        "prompted_by": "CMDR Example",
        "model": "opencode/deepseek-v4.1-flash",
        "thinking_level": "high"
      }
    }
  ],
  "provenance": {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash",
    "thinking_level": "high"
  }
}
```

- The payload is the **complete** content set for the events family file;
  top-up is assembled by the agent from `events content` output plus new
  lines, preserving existing blocks' provenance.
- Each block: non-empty `tag` (one of the 34), non-empty `lines` list of
  non-empty strings (blank lines rejected), optional per-block `provenance`;
  top-level `provenance` is the fallback. Every block needs effective
  provenance with non-empty `model` and `thinking_level`; `prompted_by`
  falls back to the content config's `[commander].name`, then `unknown`.
- The writer rejects duplicate tag blocks, unknown tags, and any block whose
  tag has effective target 0; required targets missing from the payload are
  `count_tag` findings (via the content validation).
- `events write` renders attribution pair + `@Tag` + (optional `REPLACE`) +
  lines per block in the payload's tag order, validates the rendered text
  with the same validator as `events validate`, and writes atomically;
  refreshes `generated/README.md` byte-identically.

### Validation findings (events)

Findings print as `error:`/`warning:` lines on stderr; warnings never fail
(exit 0), any error fails (exit 1). Codes:

| Code | Level | Meaning |
|---|---|---|
| `rules` | error | configured events rules have a problem |
| `encoding` | error | target file is not valid UTF-8 |
| `outside_block` | error | non-blank, non-comment line before the first tag block |
| `tag_unknown` | error | tag line names no owned tag, or carries `<~>` fields |
| `tag_duplicate` | error | the same tag appears in more than one block |
| `updatedb_forbidden` | error | a `UPDATEDB` line in the file |
| `example_wrapper` | error | `[example]` / `[\example]` in a line ("Space Chatter syntax") |
| `attribution_missing` | error | family block has no two-line attribution pair directly above its tag |
| `attribution_invalid` | error | pair is not the two-line form or `Authored-By` does not name the skill |
| `tag_conflict` | error | (`--live` only; push refuses similarly) an owned tag has a live block without this skill's attribution |
| `replace_unexpected` | error | `REPLACE` when `replace_shipped` is false |
| `replace_missing` | error | `replace_shipped` true but the block has no `REPLACE` first content line |
| `replace_position` | error | `REPLACE` after the first content line or repeated |
| `voice_shape` | error | plain tag carries a voice tag; voice-led line does not start with an allowed voice; mixed allows both |
| `voice_unknown` | error / warning | voice name not allowed for the tag (warning when master missing) |
| `voice_name` | error | voice name contains whitespace |
| `filter_unknown` | error | unknown `(name)` filter marker |
| `filter_position` | error | filter marker before the first voice tag on a line carrying a voice tag |
| `filter_missing` | error | `@SocialSpaceChatterAds` / `@SocialSpaceTopicalAnnouncements*` line lacks `(forcetannoy)` |
| `filter_banned` | error | `(allbusiness)` in generated content |
| `probability_forbidden` | error | `{N}` prefix outside `@StationChatterMisc`, or malformed prefix |
| `token_unknown` | error / warning | token not in the event's allowed set (warning when master missing) |
| `count_tag` | error | content line count for a tag ≠ its effective target; block present for target 0; required target missing |
| `duplicate` | error | exact duplicate content line within a tag |
| `banned_word` | error | a configured banned word appears (whole-word, case-insensitive) |
| `canon_meta` | error | a canon meta-term appears while `canon_as_reality` is true (same list as Space Chatter) |
| `ascii` | error | non-ASCII or control character in a content line |
| `master_missing` | warning | SpeechExtensions master file absent; token/voice checks degrade to wiki sets |

`events validate --live` validates only blocks in the live file carrying
this skill's attribution (or owned-tag blocks → `tag_conflict`), ignores
every other tag/line (edcg, edcph, user content) and does not require owned
tags absent from live to be present.

### Write, push, surgical merge and runtime deploy

- `events push --co-author "<value>"` re-validates the family file first;
  any error finding (or invalid/missing rules) refuses before any write,
  backup or commit.
- The live target is `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt`;
  its folder is the runtime repository when a `.git` entry sits directly in
  it (same detection as the Space Chatter family).
- **Surgical reconciliation** of the owned tags:
  - Family block for an owned tag whose live tag block is absent → append
    the block (attribution pair + tag + optional REPLACE + lines) at EOF.
  - Family block for an owned tag whose live tag block carries this skill's
    attribution pair → replace the live region (the two attribution comment
    lines directly above the tag, the tag line and its content lines up to
    the first blank line, the next `@` line, comment line, or EOF) in place
    with the rendering.
  - An owned tag with an existing live block **without** this skill's
    attribution → refuse (`error:`/`fix:` naming the tag and the line),
    leaving live untouched; the user resolves the conflict (manual edit or
    another skill's block).
  - A duplicate attributed live block for the same owned tag → refuse
    (`tag_conflict`/`PushError` naming the tag, the duplicate line and the
    first line) before any write, backup or commit; the user removes one
    duplicate block by hand and pushes again.
  - An owned tag with a block attributed to this skill in live but absent
    from the family file (target 0) → remove that block's owned region (the
    same attribution pair, tag line and content lines), because the family
    file is this skill's complete set for the owned tags.
  - Every other line (edcg's `System-Colonization` blocks, edcph's
    `NPC-Phrases` blocks, user header, user comments above the attribution
    pair, loose content lines after a blank line, user-defined tokens,
    foreign comments, blank lines) is preserved verbatim; the file's
    dominant newline style is preserved; output UTF-8 without BOM; writes
    are atomic (temp sibling + `os.replace`).
  - If the reconciled result equals the current live bytes → no-op (no
    write, no backup, no commit), exit 0.
- **Runtime repository** (live folder is git-backed), same contract as the
  Space Chatter push: dirty tree refuses before writing; `--co-author`
  required/validated when auto-commit is on; commit subject
  `feat: deploy station events custom file`, blank line, `Co-authored-by:
  <value>`; stages only the live file; a failed stage/commit restores the
  previous live bytes and unstages; no timestamped backup; `EDCSC_AUTO_COMMIT`
  off writes without committing.
- **Non-git runtime folder:** if the existing live file is non-empty, back
  up its exact bytes to
  `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`
  (UTC, same-second collision suffix `-1`, `-2`, …), then write atomically;
  missing/0-byte live is not backed up.
- CLI output lines follow the Space Chatter pattern:
  `edcsc: pushed <N> tag block(s); runtime commit: <short-sha>`,
  `...; auto-commit disabled: commit the live file in the runtime repository`,
  `...; backup: <path>`, `...; no previous live content to back up`,
  `edcsc: live station-events blocks already up to date (<N> block(s)); no backup or commit`.

### Status and doctor

- `events status` always exits 0 and prints prose lines: `content root`,
  `edcopilot root`, `events rules` (`not configured`, `invalid` with first
  problem, or `configured (<N> tag(s) with targets, target <default>,
  replace`/`supplement`)`), `events generated` (`missing`, `invalid` with
  first problem, or `<N> tag(s), <M> phrase(s)`), `events live` (`missing`,
  `in sync with generated (<N> block(s))`, or `differs from generated`
  comparing the skill's attributed blocks in live with the family
  rendering).
- `doctor` adds the events checks (below the Space Chatter ones): `events
  rules`, `events generated`, `speech extensions master`, `speech
  extensions live`. Missing optional files are bare WARN lines; a corrupt
  events rules file is a FAIL with a `fix:` hint (same policy as the Space
  Chatter rules file); the events generated file is existence-checked only
  (OK present / WARN missing), like the Space Chatter generated file; a
  missing SpeechExtensions master is a WARN (token/voice checks degrade).
  Environment essentials (Python, roots, custom files folder) stay FAIL as
  today.

## Interview, preview and review (events family)

- **Interview (four phases, one at a time, pre-filled from `events rules
  show`, persisted as you go):**
  1. **Mode & update** — top-up (default, never trim) or full rewrite;
     supplement vs `REPLACE` (`rules set replace_shipped true|false`).
  2. **Content plan** — default phrase target per tag (`target_total`),
     per-tag overrides (`target-add` / `target-remove`, count 0 excludes a
     tag), themes/topics (`theme-add`/`theme-edit`/`theme-remove`), confirm
     with `rules targets`.
  3. **Voice, tone and lore rules** — `tone`, `banned_words`,
     `lore_sources`, `canon_as_reality` (default true), `language`.
  4. **Preview** — 1–2 sample lines/dialogues per major tag before full
     generation; accepted samples may be kept.
- **Top-up preconditions (never trim):** read `events content` first; every
  existing block's tag must have an effective target ≥ its existing line
  count (and tags with target 0 must have no existing block); if existing
  content exceeds a target or a tag's target became 0, stop and ask the
  human to choose a full rewrite or adjusted targets; never delete lines
  without that choice. Preserve existing blocks' provenance when re-emitting.
- **Preview gate:** no full generation until the human approves samples;
  take feedback and re-show.
- **Independent review loop:** fresh-context reviewer (in this session
  `opencode/claude-sonnet-5-6`; never the authoring session) using
  `assets/events-reviewer-prompt.md`, inputs: events rules,
  `Station-Events.txt`, `references/events-format.md`,
  `references/events-writing-brief.md`, `references/lore-sources.md`.
  Checks: mechanical compliance + judgement (lines make sense in the
  event's context, voices/voices in character, lore accuracy, token
  fitness, no near-duplicates, tone, canon as reality). Findings carry
  severity (Critical/Important/Minor), tag/line, issue, fix; verdict
  `Verdict: PASS` or `Verdict: CHANGES REQUIRED`. Fix Critical/Important,
  re-run write + validate, re-review; max 3 rounds, then the human decides.
- **Writing brief (events):** follow the tag's shape; a line is one spoken
  turn (or one `[<voice>]` dialogue); use allowed tokens where the sentence
  still reads with the substitution; no master helper-token composition;
  filters as specified; no `(allbusiness)`; avoid duplicates; ASCII; canon
  as reality; tone and banned words; good/bad examples per shape.

## Repo integration

- **Rename:** move `skills/edcopilot-space-chatter` →
  `skills/edcopilot-space-station-chatter`, update `name:`/version/metadata,
  SKILL.md text, reference links, `SKILL_NAME`; update every test/doc path
  that names the old folder; update README, CONTRIBUTING (layout + family
  row), docs/backlog.md (record the rename and events family; keep item 19
  history), `.github/workflows/ci.yml` smoke paths (and add an
  `edcsc.py events --help`/`version` smoke line).
- **New code (copy/adapt from edcg, self-contained):** tag/phrase parsing
  (`@Tag`, `<~>` fields, comments, `UPDATEDB`, blank-line boundaries),
  `[<voice>]` chunk parsing, filter/token/voice regexes, two-line
  attribution helpers, managed-region walk for surgical merge. Events-
  specific modules/tests live under `edcsc` (e.g. `state/events_rules.py`,
  `validate/events_checks.py`, `write/events_writer.py`, `events/` CLI
  handlers).
- **Shared `generated/README.md` template:** all three skills ship the same
  new bytes: new family row
  `EdCoPilot.SpeechExtensions.Custom/Station-Events.txt` (edcsc, station
  events) → `EDCoPilot.SpeechExtensions.Custom.txt`, `edcsc.py events push`
  surgical-merge text, `context/station-events/` mention, "all three
  skills" wording unchanged. Update `tests/test_assets/test_generated_readme.py`
  (identity, substrings, idempotence with the events writer).
- **Tests:**
  - Existing `tests/test_space_chatter/*` updated for the new folder/name and
    v2.0.0; space-chatter behaviour assertions unchanged otherwise.
  - New hermetic tests for the events family: config paths, rules
    load/save/schema/defaults/targets CLI, payload validation, parser and
    shapes, every validation code, attribution parse/round-trip,
    content reader, writer rendering (REPLACE on/off, blank lines, newline,
    ASCII), surgical push (replace in place, append, remove target-0 block,
    foreign-block refusal, preservation of edcg/edcph/user lines, unchanged
    no-op, dirty tree, co-author validation, auto-commit off, non-git
    backup naming/collision, failure restore), status/doctor/CLI exit codes,
    skill structure (section spine, reference links, command registration
    guard, identity neutrality), version alignment.
  - `skills-ref validate` clean on the renamed skill.
- **Sibling invariant:** edcg and edcph behaviour must remain byte-identical
  except the shared `generated/README.md` template bytes and its tests.

## Revision 2026-12-27b: shared creative-direction rules and theme balance

Human direction after the first implementation pass: the two families are both
about station life and must stay cohesive. The creative-direction rules are
shared, and the shared themes' count/percent balance applies to both families;
only the quantities stay per family (Space Chatter conversations and turns,
Station Events per-tag targets). Where this section conflicts with earlier
text in this document, this section wins.

- **Shared source of truth:** the Space Chatter rules file
  `context/space-chatter/edcopilot-space-chatter.rules.json` (unchanged
  schema) holds the shared keys: `themes` (name, description, lore, count,
  percent), `tone`, `banned_words`, `lore_sources`, `canon_as_reality`,
  `language`. Its Space Chatter-only keys (`total_conversations`, `min_turns`,
  `max_turns`) stay Space Chatter-only, and Space Chatter behaviour is
  unchanged.
- **Events rules file:** `context/station-events/edcopilot-space-station-chatter.events.rules.json`
  stores only the events quantities, keys in order: `replace_shipped` (bool,
  default false), `target_total` (int >= 0 | null, default null),
  `target_overrides` (ordered list of `{"pattern", "count"}`, default []).
  Other keys (including legacy `themes`/`tone`/... left by the earlier 2.0.0
  draft) are tolerated and ignored on load and dropped on save.
- **Merged events rules:** `events rules show` prints the effective events
  rules document in the nine-key order: the three events keys from the events
  rules file plus the shared keys from the Space Chatter rules file, with
  shared themes in their shared shape (`name`, `description`, `lore`, `count`,
  `percent`). A missing Space Chatter rules file gives shared defaults (empty
  lists, `canon_as_reality` true, `language` "English"); a corrupt Space
  Chatter rules file is a refusal (exit 1, `error:`/`fix:` naming the file)
  for every events command that reads rules (`events status` reports it in
  prose and still exits 0). Validation uses the merged values (`banned_words`
  and `canon_as_reality` now come from the shared file).
- **Editing shared keys through the events CLI writes the shared file:**
  `events rules set canon_as_reality|language ...`,
  `events rules list-set tone|banned_words|lore_sources [...]`,
  `events rules theme-add <name> --description <text> (--count <n> | --percent <p>) [--lore <text>]`
  (count OR percent required, same value rules and duplicate/blank refusals as
  `edcsc.py rules theme-add`),
  `events rules theme-edit <name> [--description <text>] [--lore <text>] [--count <n> | --percent <p>]`
  (at least one option; `--count` clears percent, `--percent` clears count) and
  `events rules theme-remove <name>` edit
  `context/space-chatter/edcopilot-space-chatter.rules.json` atomically
  through the Space Chatter rules serialisation, preserving every other Space
  Chatter key. `events rules set replace_shipped|target_total`, `target-add`
  and `target-remove` edit the events rules file as before. Edits are shared:
  changing a theme, tone, banned word, language or canon setting through
  either family's commands changes both families.
- **Theme balance:** the shared themes' count/percent allocation is the
  balance for both families. Space Chatter allocates `total_conversations`
  across themes as before. Station Events allocates its total phrase lines -
  the sum of the per-tag effective targets (`target_total` default per tag
  plus `target_overrides`, e.g. 20 per tag with 40 for
  `@FullDockingSequenceDialogue`) - across the same shared themes by the same
  balance. Conversion: theme weights are `count` when set, else `percent`
  (when both kinds occur, percent themes are converted with
  `total_conversations`; mixed kinds with no `total_conversations` is a
  finding). Shares are weight/sum(weights). Per-theme event quotas are
  floor(total * share) with the leftover distributed one each by largest
  fractional remainder (ties in declaration order), summing exactly to the
  events total. `events rules targets` prints the per-tag table and then the
  theme balance: one line per shared theme with its resolved phrase quota and
  allocation source (`count <n>` or `percent <p>`), plus a themed-total line;
  it exits 1 with `error:`/`fix:` findings when the shared themes are missing
  or cannot produce a balance (no themes, a theme with neither count nor
  percent, weights sum to zero, or mixed count/percent without
  `total_conversations`).
- **Balance is a planning/review rule, not a validator finding:** the events
  file format has no per-line theme field, so `events validate`/`write` do not
  check theme quotas; the interview, preview gate, writing brief and
  independent reviewer use the quotas from `events rules targets`.
- **Docs/tests:** `references/events-workflow.md`, `events-interview.md`,
  `events-writing-brief.md`, `references/workflow.md` (shared-fields note),
  `SKILL.md` (rules summary, family routing), `assets/events-rules-example.json`
  (the on-disk three-key events rules file), `assets/events-reviewer-prompt.md`
  (theme-balance check) and `tests/test_space_chatter/*` (including
  `test_assets.py`) are updated to match.

## Delivery

- Work in an isolated worktree on branch
  `feat/edcopilot-space-station-chatter`; development commits allowed.
- After the human's fresh-context test passes, squash the worktree branch
  into one commit on `main` (no remote push).
- At the pause point, copy the renamed skill into
  `F:\Users\Ian\Development\EDCoPilot-customization\CMDR-Skyrunner42-EDCoPilot-Customization-Context\.agents\skills\edcopilot-space-station-chatter\`
  and remove the old `edcopilot-space-chatter` copy there.
