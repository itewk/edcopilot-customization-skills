# Canned NPC phrases skill design

**Date:** 2026-12-20
**Status:** awaiting human approval
**Version target:** 1.0.0 (new skill, first release)

## Intent and why

The canned-NPC-phrase override work from October 2026 (session "Expanding EDCoPilot
canned phrases with themed options", ten "Write canned lines batch N" sessions, three
review sessions) produced the user's live `EDCoPilot.SpeechExtensions.Custom.txt`
(402 tags) but was never captured as a skill — the workflow exists only as session
history and a local-only content repo. This design turns that workflow into a
shareable skill so any EDCoPilot user can generate their own canned NPC phrase
overrides against their own play.

The mechanism being automated (EDCoPilot wiki, custom_speech_extensions):
`@Associate:<tag>=<exact game text>` tells EDCoPilot to replace a specific canned NPC
string with a random pick from the `@<tag>` block below it. Tag names are free-form;
lines may carry `<tokens>`; EDCoPilot reads the file from the user's custom files
directory.

## Goals

- New sibling skill `skills/edcopilot-canned-phrases`, installable via
  `npx skills add itewk/edcopilot-customization-skills` (default branch `main`).
- The loop the user described as done: scan the latest journals for NPC phrases not
  yet covered → report what new ones were found → generate for every new phrase →
  top up existing phrases to a target total → validate → install with backup.
- The target total N is a variable asked of the player each run, never hardcoded.
  The player is also asked whether the original canned line counts toward N
  (default yes).
- An interview for lore/rules/themes is part of the loop (asked when generating new
  or updating), persisted in a rules file so repeat runs start from "same as last
  time".
- Token substitution is a first-class variety lever, auto-managed by default: the
  skill creates and reuses token pools as it sees fit (e.g. `@SomewhereSpecial`,
  `@MurderAlts`), persists them in the rules file, writes them into the custom
  file as `@tag` blocks, and offers an optional audit where the player can
  suggest additional pools or substitutions. Pools may nest: a pool's member
  lines can themselves contain `<tokens>` (master-file tokens or other pools),
  exactly as EDCoPilot's own master file does — its `@hungry` tag contains
  `<intensifier> hungry` and the master file uses 20+ nested tokens. The skill
  supports and may use nesting as a variety lever, reusing master-file tokens
  inside pools rather than duplicating them.
- Shareable: no personal paths; EDCoPilot install and journal directories resolved
  generically (sibling skill's roots pattern: config + env override + interview).

## Non-goals

- ChitChat / CrewChatter / DeepSpaceChatter / SpaceChatter files (user scoped the
  skill to canned NPC phrases only).
- The sibling skill's system-content tokens (`StationGreeting`, `StationFact`, ...):
  the live custom file mixes both; the canned-phrase skill must preserve every
  non-canned tag verbatim and never rewrite them.
- Editing EDCoPilot's master file (`EDCoPilot.SpeechExtensions.txt` in `working\`)
  — read-only as a token inventory source, never written.
- The user's local `edcopilot-cannedphrases` content repo — the skill works from
  journals + the live custom file; that repo stays a historical artifact.
- Templated/variable phrase families (e.g. "Entered Channel: \<system\>",
  credit-amount ransom lines): skipped per the human — the skill covers fixed
  NPC phrases only. The scan groups and reports families for visibility but
  generates nothing for them, so the file stays bounded. (The wiki confirms
  `@Associate` keys are exact literal matches — no wildcards or tokens — so
  covering every expansion would grow the file with every system visited.)
- Translation/localisation handling beyond documenting the consideration (the
  `@Associate` match key is the player's game language; the skill generates for
  whatever language the journals are in).

## Constraints

- Windows, EDCoPilot, Python 3.14; hermetic tests only (tmp_path fixtures, no
  network, no real EDCoPilot folders).
- Repo conventions: conventional commit subjects; exactly one
  `Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>` trailer;
  CI validates every directory under `skills/` with skills-ref; structural tests
  mirror `tests/test_skill/`.
- Output encoding: UTF-8 without BOM; generated phrase lines kept ASCII-safe (the
  content repo's `??`-mojibake provenance comments are the cautionary tale).
- Format rules baked into `references/` (the wiki is the authority; the skill must
  not fetch it at runtime). The pool collision check reads the master file's tag
  inventory at runtime (it ships with EDCoPilot and changes with updates), not a
  frozen list baked into the skill.

## Decided by the human

- Scope: canned NPC phrases only.
- Done = a shareable skill others can install and run against their own install.
- Loop: scan latest journals → new phrases → generate for all of them → top up
  everything to N; report what new ones were found.
- N = target total per phrase (variable, asked); include-original question,
  default yes. If yes: a new phrase gets original + (N−1) generated lines;
  existing phrases topped up to N including the original. If no: the pool is
  N generated lines and the original is never spoken for that event.
- Interview for lore/rules/themes is part of the loop.
- Generate for every new phrase the scan finds; no pruning gate.
- Templated/variable phrase families are skipped/ignored: fixed NPC phrases
  only. The scan still reports the families it found.
- Token substitution and user-defined tokens are included in this release (not an
  RFE): pools add variety to generated lines from run one. Pools are
  auto-created and reused by default; the player audits and suggests additions
  optionally, never as a gate.
- Nested tokens are a supported possibility: tokens can include other tokens (the
  master file's `@hungry` demonstrates it). The skill may use nesting in pools
  and generated lines; the validator checks every token name used anywhere
  resolves.
- The skill must not duplicate already-defined tokens and must use already-defined
  tokens where appropriate. The EDCoPilot master file
  (`EDCoPilot\working\EDCoPilot.SpeechExtensions.txt`) ships an extensive token
  set; the skill reads it (read-only) to build the inventory before creating
  pools or generating lines.

## Decided by the builder (stated, correctable)

- Name `edcopilot-canned-phrases`; frontmatter mirrors the sibling
  (license GPL-3.0, compatibility, metadata.version "1.0.0").
- Top-up is additive only; tags already at or above N are untouched; never trim.
- Scan source: journal `ReceiveText` events with `Channel: npc`; match key is the
  spoken text (`Message_Localised`, falling back to `Message`); coverage diff is
  against the `@Associate` keys in the player's custom file (exact literal
  match, per the wiki). Fixed-vs-templated classification is per-text: a distinct
  text containing a maximal digit run or a comma-separated number is templated
  (reported, skipped); every other text is fixed (generated). The scanner groups
  templated texts by normalised shape (digit runs collapsed to `#`) for the
  report's family view. The scan report shows the classification so the player
  can eyeball it.
- Other channels found in the journals (wing, starsystem, player, local) are
  reported in the scan report but not overridden — npc is the canned-announcement
  channel the wiki mechanism describes.
- Output written to the player's `EDCoPilot.SpeechExtensions.Custom.txt` with a
  backup of the previous version; skill instructs restart/reload afterwards.
- Rules file persists interview answers (themes, references, lore, content limits,
  filters, N, include-original); each run pre-fills and confirms.
- Persistent state (rules file, backups) lives next to the custom file
  (`EDCoPilot\User custom files\`, env-var override) — machine-stable, survives
  `npx skills update`, backed up with the EDCoPilot folder. The skill folder is
  wiped on update, so it holds no state.
- Token pools: auto-created by default — the agent creates a pool when it sees a
  repeated variable element (place names, synonym sets) that would add variety,
  and reuses existing pools when generating. Pool definitions (tag name → list
  of alternatives, with provenance: auto or user) live in the rules file and are
  written into the custom file as `@tag` blocks so EDCoPilot resolves them at
  runtime. Each run reports the pool inventory; the player may audit and suggest
  additions/substitutions at any time (optional, never a gate). Before
  auto-creating a pool, the skill checks the EDCoPilot master file and the custom
  file for an existing token with the same name or purpose; it never duplicates
  one and uses existing tokens where appropriate. Naming convention: pool tag
  names are free-form, but the validator rejects any pool tag that collides with
  a token defined in the master file or an existing tag in the custom file
  (managed or not) — the inventory is read at runtime, not a frozen list. The
  validator checks every `<token>` used in a generated line **or inside a pool's
  member lines** resolves (master-file token, custom-file tag, or pool).
- Roots resolution follows the sibling's config/env pattern.
- Batch guidance for large generation runs (the original work used ten batch
  sessions); batching is SKILL.md prose guidance, not a script.
- Validator checks: structure (`@Associate:tag=text`, `@tag` blocks), per-tag
  counts vs N, ASCII cleanliness, token sanity, encoding.
- README + backlog updates; version-alignment test extended if the new skill's
  version needs pinning.

## Left to the builder (how)

- Script design: journal scanner, coverage differ, format validator, installer
  (backup + write) — one script with subcommands or several small ones.
- SKILL.md workflow prose and references content (format spec, voice worked
  example, ED lore sources).
- Test strategy and CI integration details.
