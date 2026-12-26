# Voice-led System-Colonization lines and content repair — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every spoken System-Colonization line start with `[<Voice>]`, retire the `(allbusiness)` marker and floor, and replace the 50 nonsensical "manifest" lines, with tool rules and docs in the skills repo and house rules/dossiers/content in the context repo.

**Architecture:** Two isolated git worktrees. Skills worktree `C:/Users/Ian/.local/share/opencode/worktree/91bc86/edcg-voice-leads` (branch `fix/edcg-voice-leads-no-allbusiness`): new `syntax.voice_leads` base rule (warn default), `filters.allbusiness` retired (`severity="off"`), `filters.fallback.require_allbusiness_clean=false`, reference docs and tests. Context worktree `C:/Users/Ian/.local/share/opencode/worktree/91bc86/system-colonization-content` (branch `fix/system-colonization-content`): house rules, dossiers, README, then mechanical content repair via `edcg.py rewrite-tag`, then manifest replacements via `edcg.py rewrite-tag`, committed per system.

**Tech Stack:** Python 3.14 (`.venv` at `F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe`), pytest, TOML, `edcg.py` CLI.

**Spec:** `docs/superpowers/specs/2026-12-26-voice-led-lines-and-content-repair-design.md` (skills worktree)

## Global Constraints

- Every commit ends with exactly one trailer, in the final paragraph separated by one blank line:
  `Co-authored-by: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b #xhigh, #minimal, #low, #medium, #high) <noreply@opencode.ai>`
- Never touch the main working trees `F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills` or `.../CMDR-Skyrunner42-EDCoPilot-Customization-Context`.
- No push to EDCoPilot's live file or the runtime repo. No skills-lock re-pin.
- Content file stays UTF-8, CRLF, no BOM; 564 lines; same 24 tag blocks and same phrase counts per block (`baseline-blocks.json`).
- No `(allbusiness)` anywhere in content; no `manifest` (case-insensitive) anywhere in content; every spoken line matches `^\[<[^>\s]+>\]`; voice must be in that system's `system.voices` and dossier §8.
- Station Fact blocks are untouched (pages, not spoken).
- Do not touch `.trailers`/attribution comment pairs; preserve existing non-manifest line text byte-for-byte apart from the mechanical voice-prefix / `(allbusiness)` removal.
- Skills test baseline: `1299 passed, 1 skipped, 9 deselected` (hermetic `-m "not integration"`, ~5 min).

## Review Focus

- A line with a leading `(allbusiness)` or no voice tag slipping through in a block the mechanical map missed.
- A manifest replacement that drops the `[<Voice>]` prefix, uses an undeclared voice, uses a banned filter, or reads as the same paperwork-motif joke with a synonym.
- `write-content`'s README refresh overwriting the context repo's newer space-chatter `generated/README.md` (restore it after every content commit).
- `rewrite-tag` validation suppressing pre-existing errors: the independent `verify_content.py` must be run after every content task and at the end.
- With `filters.allbusiness` off by default, a regression in `rule_filters_fallback` (unfiltered-line half must still error).

---

### Task 1: `syntax.voice_leads` base rule

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/rules/validation.py`
- Modify: `skills/edcopilot-system-content/scripts/edcg/rules/data/base.toml`
- Test: `tests/test_rules_layer/test_validation.py`, `tests/test_rules_layer/test_rules_loading.py`

**Interfaces:**
- Produces: rule id `syntax.voice_leads`, impl `rule_syntax_voice_leads`, base severity `"warn"`; function `rule_syntax_voice_leads(ctx: Context) -> None` registered in `RULE_FUNCTIONS`.

- [ ] **Step 1: Write failing tests**. In `tests/test_rules_layer/test_validation.py` add `class TestSyntaxVoiceLeads` using the existing `validate_content(...)` helper style (system `SYSTEM`, `HOUSE_RULES`, `SYSTEMS_DIR`):
  - `test_untagged_spoken_line_is_warn`: content `"""<!-- provenance: tool=test model=test -->\n@SystemGreeting<~>Test System\nWelcome to the system.\n"""`, CRLF write; finding rule `syntax.voice_leads` count 1, severity `"warn"`, `"does not start with a voice tag" in message`.
  - `test_voice_led_line_passes`: `@SystemGreeting<~>Test System\r\n[<Foreman>]Welcome to the system.` → 0 `syntax.voice_leads` findings.
  - `test_filter_before_voice_tag_warns`: `@SystemBroadcast<~>Test System\r\n(allbusiness)[<Voice>]Text.` → 1 finding (and filter_leads also fires; assert voice_leads count 1).
  - `test_station_fact_is_exempt`: untagged StationFact paragraph → 0 findings.
  - `test_every_untagged_line_reported`: two untagged lines in one spoken tag → 2 findings.
  In `tests/test_rules_layer/test_rules_loading.py`, add `"voice_leads"` to `expected_syntax_rules` and assert `rules["rules"]["syntax"]["voice_leads"]["severity"] == "warn"`.
- [ ] **Step 2: Run tests** — `& $py -m pytest tests/test_rules_layer/test_validation.py::TestSyntaxVoiceLeads tests/test_rules_layer/test_rules_loading.py -q`; expect failure (unknown rule/impl).
- [ ] **Step 3: Implement**. In `validation.py` add:
  ```python
  def rule_syntax_voice_leads(ctx: Context) -> None:
      """Every spoken phrase line must start with a voice tag."""
      cfg = ctx.rule("syntax.voice_leads")
      for tag in ctx.content.authored_tags():
          if not tag.spoken:
              continue
          for p in tag.phrases:
              if VOICE_RE.match(p.raw):
                  continue
              ctx.add("syntax.voice_leads", cfg["severity"], p.line,
                      f"{tag.label} line does not start with a voice tag [<Name>] - "
                      "EDCoPilot speaks the untagged text (and any leading filter) aloud")
  ```
  Register `"rule_syntax_voice_leads": rule_syntax_voice_leads` in `RULE_FUNCTIONS`. In `base.toml` after `[rules.syntax.filter_leads]` add:
  ```toml
  [rules.syntax.voice_leads]
  impl = "rule_syntax_voice_leads"
  severity = "warn"
  why = """
  A spoken phrase's first character must be a voice tag, [<Name>], so EDCoPilot
  attributes the line to a speaker. A spoken kind is SystemGreeting,
  SystemBroadcast, StationGreeting or StationChatter; a Station Fact is a page,
  not a spoken phrase, so it carries no voice tag. A line without a leading voice
  tag is spoken in the default voice, and any filter marker or other text ahead
  of the first tag is read aloud as a phrase of its own.

  This starts as a warning so existing content keeps validating. Raise it to an
  error in house rules (all.rules.toml) once the content repository's spoken
  lines are voice-tagged.
  """
  ```
- [ ] **Step 4: Run tests** — same command; expect pass. Also run `& $py -m pytest tests/test_rules_layer -q` and confirm no new failures (warn does not flip `passed`).
- [ ] **Step 5: Commit** — `git add ...; git commit -m "feat(edcg): add syntax.voice_leads rule requiring a leading voice tag"` + trailer.

### Task 2: Retire the `(allbusiness)` floor by default

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/rules/data/base.toml`
- Test: `tests/test_rules_layer/test_validation.py`, `tests/test_rules_layer/test_content_validation.py`, `tests/test_rules_layer/test_rules_loading.py`

**Interfaces:**
- Produces: `filters.allbusiness` default `severity = "off"` (impl `rule_filters_allbusiness`, `warn_below`, `applies_to` kept); `filters.fallback.require_allbusiness_clean = false`; both remain usable when a house-rules file patches them.

- [ ] **Step 1: Implement base change**. In `base.toml`: set `severity = "off"` in `[rules.filters.allbusiness]`, keep `warn_below = 1` and `applies_to`, and append to its `why`: retirement paragraph stating the 2026-12-26 user ruling — `(allbusiness)` markers do not work in System-Colonization content (a marker ahead of the first voice tag is read aloud) and were removed from content; a house rules file can re-enable the floor with `severity = "error"`. In `[rules.filters.fallback]` set `require_allbusiness_clean = false` and append to `why`: the clean-`(allbusiness)` half is off by default now that the marker is retired; set it `true` in house rules to require a line carrying `(allbusiness)` alone. Keep the unfiltered-line requirement.
- [ ] **Step 2: Update tests**.
  - `test_rules_loading.py::test_allbusiness_rule_exists`: assert `severity == "off"`, keep impl/warn_below/applies_to assertions; `test_fallback_rule_exists`: assert `require_allbusiness_clean is False`.
  - `test_validation.py::TestFiltersAllbusiness`: default tests now assert zero `filters.allbusiness` findings for content with no `(allbusiness)` lines (tag is no longer required); retain implementation coverage with a tmp `all.rules.toml` written as `[rules.filters.allbusiness]\nseverity = "error"\nwarn_below = 2\nwarn_below_by_kind = { StationGreeting = 1 }\n` passed via `house_rules_path=` and assert the old "no (allbusiness) line" error and the `1 (allbusiness) line(s)` warn still fire when re-enabled. StationFact exempt test stays.
  - `test_validation.py::TestFiltersFallback`: `test_no_clean_allbusiness_is_error` becomes "no error by default" and add a re-enable test with tmp house rules `[rules.filters.fallback]\nrequire_allbusiness_clean = true` asserting `"no line carrying (allbusiness) alone"`. Keep `test_no_unfiltered_line_is_error` (must still error) and `test_has_fallback_passes`.
  - `test_content_validation.py::TestValidateContentFilterRules`: `test_no_allbusiness_is_error` → assert `passed` and zero `filters.allbusiness` findings; `test_no_clean_allbusiness_is_error` → assert zero `filters.fallback` findings by default (or retarget to `test_no_fallback_is_error` which stays error); `test_multiple_provenance_validates_latest_only` comment can note retired floor; `test_station_fact_exempt_from_allbusiness` stays.
  - Run `& $py -m pytest tests/test_rules_layer -q`; fix any other test that pinned the old error default (do not weaken unrelated assertions).
- [ ] **Step 3: Verify** targeted tests pass; `& $py -m pytest tests/test_rules_layer/test_validation.py tests/test_rules_layer/test_content_validation.py tests/test_rules_layer/test_rules_loading.py -q`.
- [ ] **Step 4: Commit** — `git commit -m "feat(edcg): retire the allbusiness floor by default"` + trailer.

### Task 3: Update skills references and reference tests

**Files:**
- Modify: `skills/edcopilot-system-content/references/writing-brief.md`, `references/rules.md`, `references/new-system-interview.md`
- Test: `tests/test_skill/test_references.py`

**Interfaces:**
- Produces docs that state: every spoken line starts with a voice tag; Station Facts carry none; `(allbusiness)` is retired and banned in this project; `syntax.voice_leads` replaces `filters.allbusiness` in rule pointers; grounding guidance.

- [ ] **Step 1: Edit `writing-brief.md`**:
  - Add to FORMAT REMINDERS a new item (exact wording): `3. **Voice leads every spoken line** — every line in a spoken tag starts with its voice tag, \`[<Voice>]text\`, never bare text and never a \`(filter)\` marker. Station Facts are pages and carry no voice tag.` Renumber following items.
  - In the filter marker reminder, add: `\`(allbusiness)\` is retired: do not write it anywhere. Other filter markers are written only where the content needs them and the house rules do not ban them.`
  - Add a section `## STAY GROUNDED IN THE DOSSIER` after FORMAT REMINDERS: every line must be supported by the dossier (§2 lore, §3 tone rules, §8 voices, §9 threads); do not invent a running motif, catchphrase or verbal tic the dossier does not establish or repeat an invented idea across tags — rewrite from the dossier instead.
  - Replace the `### (allbusiness) — All Business Mode` block with `### (allbusiness) — retired` stating: base `filters.allbusiness` is retired by default (`severity = "off"`) because the marker does not work in System-Colonization content (a marker ahead of a voice tag is read aloud) and the 2026-12-26 ruling removes it; write no `(allbusiness)` markers; All Business mode silence is accepted; house rules may list it under BANNED FILTERS or re-enable the floor with `severity = "error"` + `warn_below`; `require_allbusiness_clean` is off by default. Keep: every spoken tag MUST have at least 1 line with NO filters (`filters.fallback`), vegan/alcohol/profanity/flirt/innuendo rules, Station Facts take no filters, banned filters.
  - RULE POINTERS: replace `filters.allbusiness` entry with `syntax.voice_leads — every spoken line starts with a voice tag (Station Facts exempt)`.
  - SECTION SIZE: change "INCLUDE the filter-mandated lines, so a minimum of 3 leaves one creative line" to "INCLUDE any mandatory filter lines; every spoken tag keeps at least one unfiltered line, so a minimum of 3 leaves two creative lines".
- [ ] **Step 2: Edit `rules.md`**:
  - Catalogue: add `syntax.voice_leads — every spoken line starts with a voice tag [<Name>]; Station Facts are exempt.` Change `filters.allbusiness` to retired by default (`severity = "off"`), re-enableable via house rules; note `filters.fallback` requires an unfiltered line (clean-allbusiness half off by default).
  - Bounds section: "Counts are inclusive of the **filter-mandated lines**" wording → note any mandatory filter lines and that every spoken tag keeps one unfiltered line; keep the phrase `filter-mandated lines` somewhere for the existing reference test.
- [ ] **Step 3: Edit `new-system-interview.md`**:
  - Phase 2 line 83-84 filters example: `(vegan, alcohol, and so on — (allbusiness) is retired and not used)`.
  - Phase 4 Section size: "**includes the filter-mandated lines**, so a minimum of 3 leaves one creative line" → "**include any filter-mandated lines**; every spoken tag keeps at least one unfiltered line, so a minimum of 3 leaves two creative lines".
- [ ] **Step 4: Update `tests/test_skill/test_references.py`**:
  - `test_phase_4_asks_the_bounds_interview`: replace `assert "include the filter-mandated lines" in phase.replace(...)` with a check matching the new text (`"include any filter-mandated lines"`).
  - `test_format_reminders_are_carried_over`: add assertions for `"Voice leads every spoken line"`, `"Station Facts are pages and carry no voice tag"`; keep existing ones that still hold ("after the voice tag", "NO `[example]` wrapper", etc.).
  - `test_filter_requirements_are_carried_over`: assert `(allbusiness)` mentioned as retired (`"retired" in lowered`), `"at least 1 line with NO filters"` (case-insensitive) present, keep `(vegan)`/`(alcohol)`/`(profanity)`/`(flirt)`/`(innuendo)`, `"station facts take no filters"`, `"banned filters"`, `"warn_below"`; remove stale `"only \`(allbusiness)\`"` assertion.
  - `test_section_bounds_are_carried_over`: update `"INCLUDE the filter-mandated lines"` to `"INCLUDE any mandatory filter lines"`.
  - `test_rule_ids_appear_in_the_brief`: replace `filters.allbusiness` with `syntax.voice_leads`.
  - Add `test_grounding_guidance_is_present`: assert `"STAY GROUNDED IN THE DOSSIER"` and `"running motif"` in writing brief.
  - `TestRulesReference::test_bounds_semantics_are_explained` keeps checking `filter-mandated`; ensure rules.md still contains it.
- [ ] **Step 5: Run tests** — `& $py -m pytest tests/test_skill -q`; fix drift. Then full hermetic suite: `& $py -m pytest -q -m "not integration"` (expect all pass; ~5 min).
- [ ] **Step 6: Commit** — `git commit -m "docs(edcg): document voice-led lines and the retired allbusiness floor"` + trailer.

### Task 4: Context house rules, dossiers, README

**Worktree:** `C:/Users/Ian/.local/share/opencode/worktree/91bc86/system-colonization-content` (branch `fix/system-colonization-content`; `edcopilot-customization-generator.toml` already copied untracked/gitignored). Use the new skills script: `$edcg = "<skills-wt>/skills/edcopilot-system-content/scripts/edcg.py"` run with the shared venv python.

**Files:** `context/systems/all.rules.toml`, `context/systems/bleia-eohn-ob-k-b1-8.md`, `context/systems/bleia-eohn-vg-w-a1-4.md`, `context/systems/bleia-eohn-sx-f-c12.md`, `README.md`.

- [ ] **Step 1: Edit `all.rules.toml`**:
  - `[rules.filters.banned] tokens = ["profanity", "flirt", "innuendo", "alcohol", "allbusiness"]`; update the section comment and `why` to say `(allbusiness)` is banned (user decision 2026-12-26: the marker is read aloud in System-Colonization content and was removed everywhere).
  - Remove the `[rules.filters.allbusiness]` and `[rules.filters.fallback]` override blocks and their comments; replace with:
    ```toml
    # Every spoken line starts with a voice tag ([<Name>]); the base rule ships as
    # a warning so other content repositories keep validating, and this project
    # raises it to an error (user decision, 2026-12-26).
    [rules.syntax.voice_leads]
    severity = "error"
    ```
  - Update the top-of-file comment "No profanity, flirt, innuendo or alcohol..." to include `(allbusiness)`.
- [ ] **Step 2: Edit the three dossiers** (keep the nine spine section titles/order; small in-place edits):
  - §5 Corrections log: add rows for `(allbusiness)` markers removed and banned (all three); add a manifest-running-gag row in OBK and SX-F ("the 'manifest' running gag | replaced | user decision 2026-12-26: lines were nonsensical, not in this dossier's lore; do not reintroduce"). VGW has no manifest lines.
  - §7 Coverage: remove the stale "The greeting carries no character voice" wording in OBK/VGW and the "(allbusiness)" house-policy sentences; state every spoken line carries a voice tag and `(allbusiness)` is banned by house policy.
  - §8 Voices/Format reminder: add "Every spoken line starts with its voice tag, and no line carries an `(allbusiness)` marker." Replace "manifests" in the formal/official list with "docking records" in all three dossiers.
- [ ] **Step 3: Edit `README.md`** table row for `all.rules.toml`: `House rules for every system: banned filters (including allbusiness), fact-image policy, voice-tag enforcement`.
- [ ] **Step 4: Validate definitions** with the new skill scripts (from context worktree root), one system at a time, e.g.:
  `'{"system_name":"Bleia Eohn OB-K b1-8"}' | & $py <skills-wt>\skills\edcopilot-system-content\scripts\edcg.py validate-definition --dossier-file context/systems/bleia-eohn-ob-k-b1-8.md --rules-file context/systems/bleia-eohn-ob-k-b1-8.rules.toml --all-rules-file context/systems/all.rules.toml`
  Repeat for VGW and SX-F; all must print `"passed": true`. Fix any errors.
- [ ] **Step 5: Save definitions** with `save-definition` per system (`--dossier-file`, `--rules-file`, stdin `{"system_name": "...", "commit_co_author": "🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b #xhigh, #minimal, #low, #medium, #high) <noreply@opencode.ai>"}`); this makes three `edcg: update <system> - ...` commits. Then commit `context/systems/all.rules.toml` + `README.md` with `git commit -m "docs(context): ban allbusiness markers and raise voice-lead rule"` + trailer. Verify `git status --short` clean and `git log --oneline -6`.
- [ ] **Step 6: Stop if validation fails** and report NEEDS_CONTEXT/BLOCKED rather than editing the skill.

### Task 5: Mechanical content repair (voice tags + remove allbusiness)

**Worktree:** context worktree only. Workspace helpers (read-only):
- `.../edcg-voice-leads/.superpowers/sdd/edcg-voice-leads/mechanical-replacements.json` — `{tag: {old_line: new_line}}` for all 87 changed lines across 16 tags.
- `apply_rewrite.py <skills-wt> <context-wt> <replacements.json>` runs `edcg.py rewrite-tag` per tag.
- `verify_content.py <skills-wt> <context-wt>` — structural checks + whole-file validation.

- [ ] **Step 1:** Split `mechanical-replacements.json` by system (OBK tags, VGW tags, SX-F tags); for each system in order:
  - Run `apply_rewrite.py` on that system's replacements from the context worktree. Every tag must report `replaced` equal to its map size, no failure.
  - Commit the family file as `edcg: content <system>` using `write-content` with an empty `content_block` and the trailer value, e.g. `'{"system_name":"Bleia Eohn OB-K b1-8","commit_co_author":"🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b #xhigh, #minimal, #low, #medium, #high) <noreply@opencode.ai>"}' | & $py <skills-wt>\...\edcg.py write-content`. Then `git checkout -- generated/README.md` if `git status --short` shows it modified (the 2.0.1 asset is older than the space-chatter README; must not be clobbered). Verify commit hash with `git log -1 --oneline`.
- [ ] **Step 2:** Run `verify_content.py <skills-wt> <context-wt> --allow-manifest` — expect `OK`, structural checks clean and 0 validation errors; the 50 manifest `INFO` lines are expected until Tasks 6-8. Confirm `git diff HEAD~1 --stat` shows only `System-Colonization.txt` (plus no README change in commit).
- [ ] **Step 3:** Self-review: `git log --oneline -4`; ensure 3 content commits, clean tree.

### Task 6: Manifest replacements — OBK b1-8 (6 lines)

**Files:** `generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt` (via `rewrite-tag`), context worktree.

**Inputs:** `manifest-obk.json` (6 entries: 2 tags, fields `tag`, `old_raw`, `after_mechanical`). Author replacements for `after_mechanical` lines (the file now holds those after Task 5).

- [ ] **Step 1:** Write `obk-replacements.json` `{tag: {after_mechanical: replacement}}` for all 6 entries. Rules for every replacement line:
  - one line per entry, no added/removed lines; starts with `[<Voice>]`; all voices in `Engineer, Mechanic, Supervisor, Patrol, SysAuto, VGW`; multi-character format `[<A>]text[<B>]text`; no filters of any kind; no literal `Commander` (use `<Commander>`, `<cmdrname>`, `<myshipname>`); no `manifest`; no new running motif; grounded in OBK dossier lore (first step / bridge systems, SX-F redirect, geysers, wrench/wonder, VG-W rivalry; no ground, no naming the experiment as an experiment, no banned subjects). Keep each line's voice set consistent with OBK voices and tone (routine first, wonder second, work gets the last word). Exact duplicate old lines may share a replacement.
  - Example shape (do not copy): `[<Supervisor>]Inventory's counted and the seals are tight. [<Mechanic>]All but one crate. [<Supervisor>]All but one. [<Mechanic>]It's always all but one.` is acceptable only if it is not a renamed manifest joke — prefer a genuine wrench/geyser/bridge exchange.
- [ ] **Step 2:** Apply with `apply_rewrite.py <skills-wt> <context-wt> obk-replacements.json`; expect 6 replaced, no failures. Commit `edcg: content Bleia Eohn OB-K b1-8` via `write-content` empty block; restore `generated/README.md` if touched.
- [ ] **Step 3:** Verify: `git diff HEAD~1 -- generated/.../System-Colonization.txt` shows exactly 6 changed spoken lines in OBK tags (no other lines); run `verify_content.py` and confirm no manifest remains in OBK blocks (manifest errors should drop from 50 to 44).

### Task 7: Manifest replacements — SX-F SystemBroadcast (20 lines)

**Inputs:** `manifest-sxf-broadcast.json` (20 entries, single tag `@SystemBroadcast<~>Bleia Eohn SX-F c12`).

- [ ] **Step 1:** Write `sxf-broadcast-replacements.json` mapping `after_mechanical` → replacement for all 20 entries. Rules: same constraints as Task 6; voices from `Sarge, Rookie, Captain, Bosun, Dockmaster, Foreman, Clerk, Warden, Surveyor, Scientist, Tech, Farmer, Farmhand, SysAuto`; SX-F tone rules: nobody names the experiment as an experiment; restaurant forever under construction; standoff comedy; no cross-system chatter; no ground where none exists; no banned filters; no invented recurring motif (do not replace "manifest" with another paperwork/registration tic; use existing dossier threads: standoff, farms vs farms, restaurant, view rivalry, cannibalisation hypothesis, bridge easter eggs). Multi-voice conversations allowed and encouraged where the old line was one; keep it one line.
- [ ] **Step 2:** Apply with `apply_rewrite.py`; expect 20 replaced, no failures. Commit `edcg: content Bleia Eohn SX-F c12` via `write-content` empty block; restore generated/README.md if touched.
- [ ] **Step 3:** Verify diff shows exactly 20 changed lines in the broadcast tag; `verify_content.py` manifest errors drop to 24; no validation errors.

### Task 8: Manifest replacements — SX-F station blocks (24 lines)

**Inputs:** `manifest-sxf-stations.json` (24 entries: Refined Industrial StationGreeting 4 + StationChatter 17, Cold Probabilities StationChatter 2, Infinite Redshirts StationChatter 1).

- [ ] **Step 1:** Write `sxf-stations-replacements.json` for all 24 entries (same constraints as Task 7; match each station's voices/dossier: Refined Industrial = Dockmaster/Foreman/Clerk/SysAuto + system voices; Cold = Warden/Surveyor/SysAuto; Infinite Redshirts = Sarge/Rookie/Captain/Bosun/SysAuto; keep line's tag-appropriate tone; station greetings must still welcome `Commander` appropriately). For Refined Industrial StationGreeting lines, the old lines include manifest references at the end; rewrite the whole line, not just the word.
- [ ] **Step 2:** Apply with `apply_rewrite.py`; expect 24 replaced, no failures. Commit `edcg: content Bleia Eohn SX-F c12` via `write-content` empty block; restore generated/README.md if touched.
- [ ] **Step 3:** Verify:
  - `verify_content.py <skills-wt> <context-wt>` exits 0 with 0 errors, 0 `manifest` hits, 564 lines, 24 blocks and baseline counts.
  - `git log --oneline main..HEAD` in context worktree shows the intended commits (3 update + 1 house docs + 3 mechanical + 3 manifest) and `git status --short` is clean (generated/README.md untouched vs main).
  - `git diff main...HEAD --stat` shows only expected files.
  - Run `get-content` for each system via new skills script and confirm tag counts & bounds unchanged (counts within min/max, same as baseline).
- [ ] **Step 4:** Report status, commits, verification output, and any concerns.

---

## Final verification (coordinator)

- Skills worktree: `& $py -m pytest -q -m "not integration"` → all pass (baseline 1299 pass / 1 skip; new tests add a few).
- Context worktree: `verify_content.py` clean; `validate-definition` all three systems passed; `git status` clean in both worktrees; main worktrees untouched.
- Final whole-branch review (reviewer) over both worktree diffs; fix wave if needed; report rulings to human.
