# EDCoPilot fleet carrier chatter refactor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split the 43 fleet-carrier events into owner-side events (where plots and officer roles live) and visitor events (general universe themes/lore), make own-FC Exclusive/Additional pools mutually exclusive (default Exclusive), scope officer roles to owner-side events, and add the visitor target/style prompts.

**Architecture:** `state/tags.py` gains `OWNER_SIDE_TAGS` and owner-side token/voice bases; `validate/checks.py` scopes officer roles and `fcCaptain` to owner-side tags; `state/rules.py` grows from 10 to 14 keys (`own_fc_ads`, `own_fc_chatter`, `visitor_plots`, `visitor_tone`), enforces own-FC mode exclusion in `effective_target`, and enforces visitor-plot scope in `resolve_plot_balance`; `cli.py` adds the new `rules set`/`rules list-set` keys; docs/assets/tests are updated for the two event lanes and visitor recommendations.

**Tech Stack:** Python 3.14 stdlib only, pytest hermetic tests under `tests/test_fleet_carrier_chatter/`, `skills-ref validate`.

**Spec:** `docs/superpowers/specs/2026-12-28-fleet-carrier-chatter-refactor-design.md`

## Global Constraints

- Python 3.14+ stdlib only in skill scripts; no cross-skill imports.
- Version stays `3.0.0` (`edcfc.__version__`, SKILL.md metadata, attribution) — branch is pre-release.
- 43 owned tags unchanged in names/order (`OWNER_TAGS` 9, `VISITOR_TAGS` 30, `OWNFC_TAGS` 4); all voice-led.
- Rules schema key order is exactly 14 keys: `replace_shipped`, `target_total`, `target_overrides`, `own_fc_ads`, `own_fc_chatter`, `themes`, `plots`, `visitor_plots`, `tone`, `visitor_tone`, `banned_words`, `lore_sources`, `canon_as_reality`, `language`.
- Defaults: `replace_shipped false`, `target_total null`, `target_overrides []`, `own_fc_ads "exclusive"`, `own_fc_chatter "exclusive"`, `themes []`, `plots []`, `visitor_plots false`, `tone [DEFAULT_TONE_RULE]` (the sci-fi inspiration/no-direct-reference rule), `visitor_tone []`, `banned_words []`, `lore_sources []`, `canon_as_reality true`, `language "English"`. No themes/plots/banned words/lore sources are built in.
- `OWNER_SIDE_TAGS = OWNER_TAGS + OWNFC_TAGS` (13 tags). Officer roles = the 13 `OFFICER_TOKENS`/`OFFICER_VOICES`; `fcCaptain` is also owner-side-only. Visitor tags keep `fcOwnerCaptain`, `fcOwner`, `fcOwnerSquadron`, `fcOwnerFaction`, `stationname`.
- `own_fc_ads`/`own_fc_chatter` accept only `"exclusive"` or `"additional"` (loader/CLI normalise to lowercase). Unselected tag in each pair has effective target 0.
- `visitor_plots` false: plot tag scopes may match only owner-side tags; empty plot `tags` = all owner-side tags; a pattern matching any visitor tag is a `rules targets` finding.
- No author identity strings; SKILL.md body < 500 lines, ten-section spine, existing contract phrases preserved; no suggested plots/themes/tone examples.
- Tests hermetic (`tmp_path`, no network, no real EDCoPilot folders); run with:
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest <args> -q -m "not integration"`.
  `skills-ref` is `F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/skills-ref.exe`.
- Every commit ends with `Co-authored-by: 🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>` (preceded by one blank line).
- Sibling skills (edcg, edcph, edcsc) and the shared `generated/README.md` template are unchanged.
- Do NOT modify the human's context repo content (including `context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`); after verification refresh only the `.agents/skills/edcopilot-fleet-carrier-chatter/` copy.

## Review Focus

1. Older 10-key rules files load with defaults for the new keys (Exclusive modes, `visitor_plots false`, `visitor_tone []`, default tone rule) instead of refusing; unknown keys still drop on save.
2. Own-FC mode exclusion happens before target resolution: the unselected tag in each pair always resolves to 0 even if an override/target_total matches; payload blocks for it are refused (`target 0`) and existing blocks surface as `count_tag` / top-up conflict.
3. Plot scope with `visitor_plots false`: empty `tags` scopes to owner-side tags only; any pattern matching a visitor tag is a rules error; owner-side scope budgets are enforced; `visitor_plots true` restores all-43 scope.
4. Officer role tokens/voices and `fcCaptain` are allowed on owner-side tags and rejected on all 30 visitor tags; `fcOwnerCaptain`/`fcOwner*` tokens/voices still work on visitor tags; master observations still union.
5. No suggested plots/themes/tone content leaks into docs/assets; SKILL.md stays under 500 lines and preserves contract phrases; UAT content repo rules file is untouched.

---

### Task 1: Owner-side/visitor split and officer-role scoping

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/state/tags.py`
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/validate/checks.py`
- Test: `tests/test_fleet_carrier_chatter/test_tags.py`, `tests/test_fleet_carrier_chatter/test_parser.py`, `tests/test_fleet_carrier_chatter/test_validate.py` (fixture/assertion updates)

**Interfaces:**
- Consumes: existing registry constants `OWNER_TAGS`, `VISITOR_TAGS`, `OWNFC_TAGS`, `OFFICER_TOKENS`, `OFFICER_VOICES`, `WIKI_GLOBAL_TOKENS`.
- Produces in `edcfc.state.tags`:
  - `OWNER_SIDE_TAGS = OWNER_TAGS + OWNFC_TAGS` (13 tags, tuple order owner then own-FC)
  - `OWNER_SIDE_TOKENS = frozenset({"fccaptain"})`
  - `OWNER_SIDE_VOICES = frozenset({"fccaptain"})`
  - `WIKI_GLOBAL_TOKENS` without `"fcCaptain"` (17 tokens); `OFFICER_TOKENS`/`OFFICER_VOICES` unchanged (13).
- Produces in `edcfc.validate.checks`: `allowed_event_tokens` and `allowed_event_voices` scope:
  - always: tag's wiki tokens/voices + snapshot tokens/voices + `WIKI_GLOBAL_TOKENS` (tokens only) + master observations;
  - only when `tag in OWNER_SIDE_TAGS`: also `OWNER_SIDE_TOKENS`/`OWNER_SIDE_VOICES` and `OFFICER_TOKENS`/`OFFICER_VOICES`.
  - Everything lowercased as before; master observations union after the scope check.

Pinned behaviour / tests:
- `test_tags.py`: add `test_owner_side_tags_are_owner_and_own_fc` (`OWNER_SIDE_TAGS == OWNER_TAGS + OWNFC_TAGS`, length 13, subset of `OWNED_TAGS`, disjoint from `VISITOR_TAGS`); update/add `test_officer_role_scope_data` (`OWNER_SIDE_TOKENS == OWNER_SIDE_VOICES == {"fccaptain"}`, `"fcCaptain" not in WIKI_GLOBAL_TOKENS`, officer sets still 13); keep existing registry literals checks.
- `test_parser.py`: update `test_allowed_sets_union_wiki_snapshot_global_officers_and_master` (rename if useful) to assert:
  - owner tag `FleetCarrierOwnerDockingGranted` allowed tokens include `$padnum`, `cmdraddress`, `stationnick`, `stationname`, `fcrefuel`, `fccaptain`, and master-only token; voices include `fccaptain`, `stationname`, `fcrefuel`.
  - own-FC tags `SocialSpaceChatterAdsOwnFCExclusive` / `SocialSpaceChatterOwnFCExclusive` include `fcrefuel`/`fcbartender` voices.
  - visitor tag `WelcomeFleetCarrierSquadron` has `fcownersquadron` token, `fcownercaptain` voice, and does NOT have `fcrefuel`, `fcbartender`, or `fccaptain` in tokens or voices; assert for all 30 `VISITOR_TAGS` that `allowed_event_tokens(t) & (set(OFFICER_TOKENS) | {"fccaptain"}) == set()` and `allowed_event_voices(t) & (set(OFFICER_VOICES) | {"fccaptain"}) == set()`.
- `test_validate.py`: update fixtures/helpers so visitor-tag valid lines use visitor voices (`[<fcOwnerCaptain>]` / `[<stationname>]`), not officer voices; add `test_officer_roles_and_fccaptain_owner_side_only`:
  - clean lines with `[<fcRefuel>]` and inline `<fcRefuel>` pass on `FleetCarrierOwnerGeneralChatter` and `SocialSpaceChatterOwnFCExclusive`;
  - same on `WelcomeFleetCarrierVIP` / `DockedFleetCarrierStandard` produce `voice_unknown`/`token_unknown` (error with master present);
  - `[<fcCaptain>]` / `<fcCaptain>` on visitor produces `voice_unknown`/`token_unknown`; `[<fcOwnerCaptain>]` + `<fcOwner>` on visitor pass.
  - Update existing tests that used `[<fcRefuel>]`/`[<fcbartender>]` on visitor tags or expected `fcCaptain` in visitor allowed sets.

Steps:
- [ ] Write/extend failing tests above; run `pytest tests/test_fleet_carrier_chatter/test_tags.py tests/test_fleet_carrier_chatter/test_parser.py tests/test_fleet_carrier_chatter/test_validate.py -q -m "not integration"` and confirm expected failures.
- [ ] Implement tags + allowed-set scope; fix affected fixtures.
- [ ] Re-run tests until green; commit `feat: scope fleet carrier officer roles to owner-side events`.

---

### Task 2: Rules model — 14-key schema, own-FC modes, visitor plot scope, visitor tone

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/state/rules.py`
- Test: `tests/test_fleet_carrier_chatter/test_rules.py`

**Interfaces:**
- Produces in `state/rules.py`:
  - `SCHEMA_KEYS = ("replace_shipped", "target_total", "target_overrides", "own_fc_ads", "own_fc_chatter", "themes", "plots", "visitor_plots", "tone", "visitor_tone", "banned_words", "lore_sources", "canon_as_reality", "language")`
  - `LIST_KEYS = ("tone", "visitor_tone", "banned_words", "lore_sources")`
  - `SCALAR_KEYS = ("replace_shipped", "target_total", "own_fc_ads", "own_fc_chatter", "visitor_plots", "canon_as_reality", "language")`
  - `OWN_FC_MODES = ("exclusive", "additional")`
  - `Rules` dataclass gains `own_fc_ads: str = "exclusive"`, `own_fc_chatter: str = "exclusive"`, `visitor_plots: bool = False`, `visitor_tone: list[str] = field(default_factory=list)`; `to_dict()` follows the 14-key order.
  - `default_rules()` returns the defaults from Global Constraints (tone `[DEFAULT_TONE_RULE]`).
  - `load_rules`: missing new keys inherit defaults; `own_fc_ads`/`own_fc_chatter` must be strings normalising (strip+lower) to `exclusive`/`additional` else `RulesError` naming key/path; `visitor_plots` must be bool else `RulesError`; `visitor_tone` loaded via `_load_string_list` (non-blank string list); old 10-key files load.
  - `_intrinsic_problems`: validates modes, `visitor_plots` bool, `visitor_tone` list items (same as tone) — `rules_problems`/`resolve_targets` report them.
  - `effective_target(rules, tag)`: before override/target_total resolution, force 0 for the unselected tag in each own-FC pair:
    - `own_fc_ads == "exclusive"` -> `SocialSpaceChatterAdsOwnFCAdditional` is 0 (Exclusive selected); `"additional"` -> `SocialSpaceChatterAdsOwnFCExclusive` is 0.
    - `own_fc_chatter` likewise for `SocialSpaceChatterOwnFCExclusive` / `SocialSpaceChatterOwnFCAdditional`.
    - Selected tags resolve via first matching override then `target_total` as today.
  - `resolve_plot_balance(rules, tags, targets, phrase_total)`:
    - When `rules.visitor_plots` is false: allowed scope tags are `[t for t in tags if t in OWNER_SIDE_TAGS]`; visitor tags are `[t for t in tags if t in VISITOR_TAGS]`.
      - empty `plot.tags` -> matched = allowed owner-side tags; scope_budget = sum of their targets.
      - non-empty -> if any pattern matches any visitor tag -> error `plot {name!r} tag scope matches visitor tag(s) but visitor_plots is false` with fix `set visitor_plots true (edcfc.py rules set visitor_plots true) or scope the plot to FleetCarrierOwner*/SocialSpaceChatter*OwnFC* tags`; if no owner-side tag matches -> existing `matches no owned tag` error; else scope_budget = sum of matching owner-side targets.
    - When true: existing all-tags behaviour (empty tags -> phrase_total).
    - `quota > scope_budget` and sum > total checks unchanged.
- Tests (`test_rules.py`):
  - `test_default_rules_have_14_key_schema_and_new_defaults`: `SCHEMA_KEYS` order; defaults (`own_fc_ads == own_fc_chatter == "exclusive"`, `visitor_plots is False`, `visitor_tone == []`, `tone == [DEFAULT_TONE_RULE]`, themes/plots/banned/lore empty, etc.); `list(rules.to_dict())` order.
  - `test_load_old_10_key_file_inherits_new_defaults` (write old document, load -> new keys defaults).
  - `test_load_rejects_bad_modes_visitor_plots_and_visitor_tone` (non-string/bad mode; non-bool visitor_plots; visitor_tone non-list/blank/non-string raise `RulesError`); valid `" EXCLUSIVE "` normalises to `"exclusive"`.
  - `test_effective_target_own_fc_modes_exclude_unselected_pairs`: default Exclusive: `...Exclusive` uses target_total/override, `...Additional` == 0 even with override; `own_fc_ads="additional"` flips ads pair only; `own_fc_chatter="additional"` flips chatter pair only; both pairs independent.
  - `test_rules_problems_checks_new_keys`; update existing schema/default assertions in this file.
  - `test_plot_balance_visitor_plots_false_owner_side_scope_and_errors`: empty tags scope to owner-side budget (sum owner tags, not visitor); owner-only pattern works; pattern matching visitor tag (`Fleet*OnDeck`, `WelcomeFleetCarrier*`) or both lanes errors with visitor_plots message; `visitor_plots=True` allows visitor scope and empty tags = phrase_total; existing quota checks still work.
  - Keep existing theme/mode/target tests adjusted for the 14-key defaults.

Steps:
- [ ] Write/extend failing tests; run `test_rules.py`; confirm RED.
- [ ] Implement schema/fields/validation/effective_target/plot balance.
- [ ] Re-run until green; commit `feat: add owner/visitor rules modes and visitor plot scope`.

---

### Task 3: CLI rules commands for the new keys

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/cli.py`
- Test: `tests/test_fleet_carrier_chatter/test_rules_cli.py`, `tests/test_fleet_carrier_chatter/test_cli.py` (fixture/default updates)

**Interfaces:**
- `rules set`:
  - `own_fc_ads`, `own_fc_chatter`: strip/lowercase the value; accept only `exclusive`/`additional`, invalid -> refusal `error:`/`fix:` exit 1; store lowercase; print `edcfc: <key> = "<value>"` (JSON string).
  - `visitor_plots`: parse bool via `_parse_bool` (bad bool usage 2 like `replace_shipped`); print `edcfc: visitor_plots = true|false`.
  - `rules` unknown-key usage message lists the new scalar keys; `rules list-set` accepts `visitor_tone` and prints `edcfc: visitor_tone = <json list>`.
- `rules show` includes the 14 keys in schema order; `rules targets` reflects own-FC mode exclusions and visitor plot scope errors automatically (no output-shape change).
- Tests (`test_rules_cli.py`):
  - update `default_document()` to 14 keys/defaults;
  - `test_rules_set_own_fc_modes_visitor_plots_and_errors` (both modes, case-insensitive input stored lowercase, invalid mode refusal 1, visitor_plots true/false, bad bool usage 2, file created from defaults when missing);
  - `test_rules_list_set_visitor_tone_replaces_clears_and_refuses_blanks`;
  - `test_rules_targets_reflects_own_fc_modes_and_visitor_plots` (default Exclusive makes Additional target 0 even with override; set own_fc_ads additional flips; plot with visitor pattern fails with visitor_plots false and passes after `rules set visitor_plots true`);
  - update existing tests expecting 10-key defaults/targets for new defaults; adjust fixtures targeting Additional tags or visitor plots.

Steps:
- [ ] Write/extend failing tests; run `test_rules_cli.py`; confirm RED.
- [ ] Implement CLI changes; fix `test_cli.py`/other fixture defaults if needed.
- [ ] Re-run `tests/test_fleet_carrier_chatter/test_rules_cli.py tests/test_fleet_carrier_chatter/test_cli.py`; commit `feat: add fleet carrier rules CLI keys for modes, visitor plots and visitor tone`.

---

### Task 4: Docs and asset updates for the two event lanes

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/assets/rules-example.json`
- Modify: `skills/edcopilot-fleet-carrier-chatter/SKILL.md`, `references/format.md`, `references/workflow.md`, `references/interview.md`, `references/writing-brief.md`, `references/review.md`, `references/lore-sources.md`, `assets/reviewer-prompt.md`
- Test: `tests/test_fleet_carrier_chatter/test_assets.py`, `tests/test_fleet_carrier_chatter/test_references.py`, `tests/test_fleet_carrier_chatter/test_skill_md.py`

Content requirements:
- `assets/rules-example.json`: 14-key defaults document exactly equal to `default_rules().to_dict()`: empty themes/plots/target_overrides/banned_words/lore_sources/visitor_tone; `own_fc_ads`/`own_fc_chatter` `"exclusive"`; `visitor_plots` false; `tone` `[DEFAULT_TONE_RULE]`; `canon_as_reality` true; `language` "English"; `target_total` null; `replace_shipped` false. Keep no suggested plots/themes/tone beyond the default sci-fi rule.
- `references/workflow.md`: 14-key schema block/defaults/note; new sections for own-FC pools (modes exclusive/additional, unselected tag target 0, confirmation default exclusive), visitor plots (`visitor_plots` false/true scope semantics, empty tags owner-side only), `visitor_tone`, visitor target recommendation 5 (interview guidance, persist examples with `target_total 5` + owner overrides `FleetCarrierOwner*`/`SocialSpaceChatter*OwnFC*`), migration note for old rules files/top-up conflicts; commands table updated for new `rules set`/`list-set` keys.
- `references/format.md`: owner-side (9 owner + 4 own-FC social) vs visitor (30) lanes; officer role tokens/voices and `fcCaptain` only on owner-side; visitor tags keep `fcOwnerCaptain`/`fcOwner*`/`stationname` and reject officer roles/`fcCaptain`; allowed token/voice formula updated; plot scope: owner-side default, visitor plots only with `visitor_plots true`; exclusive/additional one per set; visitor events generic universe themes/lore.
- `references/interview.md`: Phase 2 asks own-FC ads/chatter mode (default/recommended Exclusive, confirm; `rules set own_fc_ads|own_fc_chatter`); recommends 5 lines for visitor tags and shows persistence; asks whether visitor-specific plots are wanted (recommendation no; persist `rules set visitor_plots true|false`); explains plots belong to owner-side events by default and empty plot tags = owner-side; Phase 3 asks other commanders' carriers style (all business / humour / other elements; persist `rules list-set visitor_tone`); keep no suggested plots and no pre-filled tone except default sci-fi rule note.
- `references/writing-brief.md`: owner vs visitor lanes; plots and officer roles only owner-side by default; visitor events use general universe themes/lore and `visitor_tone` (falling back to `tone`), no plots unless `visitor_plots true`; exclusive/additional only selected mode; visitor lines generic, target 5 recommendation; keep checklist/sections and sci-fi rule.
- `references/review.md` + `assets/reviewer-prompt.md`: add checks: officer roles/`fcCaptain` only owner-side events; visitor events carry no plots unless `visitor_plots true`; only the selected Exclusive/Additional tag has lines; visitor lines follow `visitor_tone`/general tone and general universe themes/lore; visitor plot scopes valid per `rules targets`.
- `references/lore-sources.md`: note visitor events use general universe themes/lore, owner-side plots/crew lore stay on the owner's carrier; no invented facts.
- `SKILL.md`: overview two lanes (owner-side vs visitor; plots officer roles owner-side; visitor generic/recommendation 5), rules summary 14 keys/defaults + new commands, interview summary, writing/review gates, references table row for rules-example; keep under 500 lines and all existing section spine/command/contract phrases.
- Tests:
  - `test_assets.py`: update schema key list (14), default equality, new default assertions; keep no-plot guard.
  - `test_references.py`: update schema keys list to 14; defaults assertions; add tests pinning exclusive/additional confirmation, visitor_plots question/recommendation no, visitor target recommendation 5, visitor_tone question, owner-side officer scope, visitor lane/generic titles, writing-brief/review/reviewer checks; keep all existing contract phrases green.
  - `test_skill_md.py`: add/update command tokens for new rules keys and ensure Process names them; keep existing checks.

Steps:
- [ ] Update/extend failing tests; run `test_assets.py test_references.py test_skill_md.py`; confirm RED.
- [ ] Update asset + docs; keep SKILL.md < 500 lines.
- [ ] Re-run tests until green; commit `docs: document owner and visitor fleet carrier event lanes`.

---

### Task 5: Fixtures, end-to-end coverage, full verification

**Files:**
- Modify: `tests/test_fleet_carrier_chatter/test_end_to_end.py`, `test_cli.py`, `test_status.py`, `test_content.py`, `test_writer.py`, `test_push.py`, `test_doctor.py` and any other fleet test whose fixture creates own-FC Additional blocks, visitor officer voices, visitor-scoped plots, or 10-key rules documents.
- Test additions in `test_end_to_end.py`/`test_rules.py`/`test_cli.py`.

Steps:
- [ ] Run `pytest tests/test_fleet_carrier_chatter -q -m "not integration"` and fix every fixture broken by the new defaults (e.g. lines using officer voices on visitor tags -> `[<fcOwnerCaptain>]`; default rules dicts -> 14 keys; own-FC Additional tags targeted by default Exclusive -> update/set modes; visitor-scoped plots -> set `visitor_plots true` or rescope).
- [ ] Add tests:
  - `test_old_rules_file_gets_new_defaults_and_targets_reflect_modes` (load old 10-key file through CLI `status`/`rules show` or `load_rules`; own-FC Additional target 0 with default Exclusive; switching mode flips).
  - `test_end_to_end_owner_visitor_lanes` — fresh root; `rules set target_total 5`, owner overrides for `FleetCarrierOwner*`/`SocialSpaceChatter*OwnFC*`; set `visitor_tone`; default visitor_plots false; write a valid set using owner and visitor lines (visitor lines use `[<fcOwnerCaptain>]`/`<stationname>` and no officer tokens; plots owner-side only); validate; try rules with visitor-scoped plot while visitor_plots false -> `rules targets` exit 1; set true -> clean; write block for unselected ownFC tag -> refused (target 0); switch mode -> succeeds.
- [ ] Run full hermetic suite:
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest tests/ -q -m "not integration"` -> all pass;
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/skills-ref.exe" validate skills/edcopilot-fleet-carrier-chatter` -> exit 0; smoke `edcfc.py version` -> 3.0.0.
- [ ] Commit `test: cover owner/visitor lanes and own-FC mode behavior`.

---

### Task 6: Review and UAT refresh

Steps:
- [ ] Dispatch a fresh-context task reviewer over the full refactor diff (`a2fcb85..HEAD` includes Task 13–14 too? use the last accepted head as base per ledger); fix Critical/Important findings and re-review.
- [ ] Refresh UAT copy: remove and copy tracked files from `skills/edcopilot-fleet-carrier-chatter/` to `F:\Users\Ian\Development\EDCoPilot-customization\CMDR-Skyrunner42-EDCoPilot-Customization-Context\.agents\skills\edcopilot-fleet-carrier-chatter\`, verify byte-identical (0 hash mismatches), do not touch `context/fleet-carrier-events/` or other tracked context files.
- [ ] Report the branch state, test/skills-ref evidence, and migration note for the existing UAT rules file (it must be updated for owner-side plots / exclusive modes / visitor tone through the skill).
