# Voice-led System-Colonization lines and content repair — design

Date: 2026-12-26

## Problem

The generated `CMDR-Skyrunner42-EDCoPilot-Customization-Context` System-Colonization
content has two defects reported by the user:

1. Spoken lines do not all start with a speaker tag. Some lines start with
   `(allbusiness)` (EDCoPilot reads the marker aloud, because a filter marker
   ahead of the first voice tag is spoken as its own phrase), and some spoken
   lines carry no voice tag at all. The user's ruling: every spoken line must
   start with a voice tag `[<CharacterName>]`, and the `(allbusiness)` markers
   must be removed — those tags do not work in System Colonization content.
2. A cluster of 50 spoken lines across the OB-K b1-8 and SX-F c12 blocks is an
   invented "manifest" running gag that makes no sense in the dossiers' lore.
   The user's ruling: replace those lines with sensible, in-character lines.

The work must be isolated: a worktree of the skills repository (`fix/edcg-voice-leads-no-allbusiness`)
for the tool/rule/doc changes, then a worktree of the context repository
(`fix/system-colonization-content`) for the house rules, dossiers and generated
content. The user has concurrent work in both repositories; the main working
trees must not be touched.

## Rulings

- **R1 — Spoken-line voices.** Every phrase under a spoken tag kind
  (`SystemGreeting`, `SystemBroadcast`, `StationGreeting`, `StationChatter`)
  starts with a voice tag, `[<Name>]`, at column 0. Station Fact blocks are
  prose pages, not spoken phrases, so they stay untagged (existing rule model:
  `[kinds].spoken`).
- **R2 — `(allbusiness)` retired.** `(allbusiness)` markers are removed from all
  System-Colonization content and banned by the context repository's house
  rules. The base `filters.allbusiness` floor is retired by default
  (`severity = "off"`); `filters.fallback.require_allbusiness_clean` defaults to
  `false`. The rule implementations remain so a house rules file can re-enable
  them. One unfiltered line per spoken tag (`filters.fallback`) still applies.
- **R3 — `syntax.voice_leads` rule.** A new rule implementation
  `rule_syntax_voice_leads` is registered in the validation engine and declared
  in `base.toml` with `severity = "warn"` (the `syntax.voice_name` precedent:
  existing content keeps validating). The context repository's `all.rules.toml`
  patches `severity = "error"` because its content has migrated. The rule
  exempts non-spoken kinds (Station Facts).
- **R4 — Manifest replacement.** All 50 manifest lines are replaced. No spoken
  content line may contain `manifest` (case-insensitive). Every non-manifest
  line stays byte-identical apart from the R1/R2 mechanical change (voice-tag
  prefix and marker removal). Tag blocks, line counts, bounds, attribution
  comments and Station Fact blocks are unchanged. Replacements use only voices
  declared for that system, keep the dossier's tone rules (OBK/VG-W: no naming
  the experiment as an experiment, no ground, bridge rivalry; SX-F: nobody names
  the experiment, restaurant forever under construction, no cross-system
  chatter, no ground where none exists), and use the token vocabulary.
- **R5 — Isolation and scope.** Skills work is on branch
  `fix/edcg-voice-leads-no-allbusiness`; context work is on branch
  `fix/system-colonization-content`. No push to EDCoPilot's live file or the
  runtime repo, no skills-lock re-pin (release-time step). The context
  `generated/README.md` is newer than the skills 2.0.1 asset (space-chatter
  work); it must not be overwritten by `write-content`'s template refresh.
- **R6 — Documentation.** `writing-brief.md`, `rules.md`,
  `new-system-interview.md` document the new rule, the retired floor and a
  grounding note against inventing recurring motifs not in the dossier.
- **R7 — Context design records.** `context/systems/all.rules.toml` records the
  banned `allbusiness` marker and the raised `syntax.voice_leads` severity;
  the three dossiers record the corrections in §5, update the stale §7 notes
  and add the voice-tag reminder in §8. `validate-definition` passes for all
  three systems.

## Global constraints

- Content file stays CRLF with no BOM; UTF-8.
- No banned filters (`profanity`, `flirt`, `innuendo`, `alcohol`, `allbusiness`).
- No hardcoded `Commander`; use `<Commander>`, `<cmdrname>`, `<myshipname>`.
- Voice tags single-token names from the system's declared voices.
- No links in spoken content; Station Fact rules untouched.
- Skills test suite (`python -m pytest -q -m "not integration"`) passes.
