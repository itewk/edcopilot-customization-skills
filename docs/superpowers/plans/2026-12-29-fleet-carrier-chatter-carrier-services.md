# EDCoPilot fleet carrier chatter — carrier services from journals Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Scan Elite Dangerous journals for the commander's FleetCarrier services, add a `carrier-services` command, verify the detected services with the human in the interview and persist them as `installed_services`, and enforce/guide writing to only use installed services.

**Architecture:** `common/config.py` gains journal-dir resolution; `state/tags.py` gains `SERVICE_ROLE_TOKENS`/`SERVICE_TOKENS`; new `scan/journal.py` parses `CarrierStats`/`CarrierCrewServices` and returns a `CarrierServicesResult`; `state/rules.py` gains `installed_services` (15-key schema) and `validate/checks.py` restricts owner-side officer tokens/voices to the confirmed list; `cli.py` adds `carrier-services`; docs/assets/tests updated.

**Tech Stack:** Python 3.14 stdlib only, pytest hermetic tests under `tests/test_fleet_carrier_chatter/`, `skills-ref validate`.

**Spec:** `docs/superpowers/specs/2026-12-29-fleet-carrier-chatter-carrier-services-design.md`

## Global Constraints

- Python 3.14+ stdlib only; no cross-skill imports; version stays `3.0.0`; 43 tags/order/voice-led unchanged; owner/visitor lanes, own-FC modes, visitor plot scope, default tone rule, `canon_as_reality` unchanged.
- Journal dir resolution: `EDCFC_JOURNAL_DIR` → `EDCPH_JOURNAL_DIR` → `EDCG_JOURNAL_DIR` → `%USERPROFILE%\Saved Games\Frontier Developments\Elite Dangerous` (or `Path.home()` fallback). Empty values ignored; read-only journals; malformed journal lines skipped.
- Rules schema is 15 keys in order: `replace_shipped`, `target_total`, `target_overrides`, `own_fc_ads`, `own_fc_chatter`, `themes`, `plots`, `visitor_plots`, `tone`, `visitor_tone`, `installed_services`, `banned_words`, `lore_sources`, `canon_as_reality`, `language`. `installed_services` default `[]` (unrestricted/unconfirmed); items are service tokens from `SERVICE_TOKENS` (14: `fccaptain` + 13 officer tokens, case-insensitive), invalid items are `rules` findings.
- Non-empty `installed_services` restricts owner-side officer/`fcCaptain` tokens and voices to that set (after master-observation unions); disallowed tokens/voices are `token_unknown`/`voice_unknown`; empty list leaves behavior unchanged; visitor tags unaffected.
- `carrier-services` CLI command exits 0 on found/not-found (usage 2); output formats pinned in the spec; never writes rules/journals.
- No suggested plots/themes/tone content added; SKILL.md body < 500 lines, ten-section spine and contract phrases preserved; no identity strings; context repo content untouched; refresh only `.agents/skills/edcopilot-fleet-carrier-chatter/` after verification.
- Tests hermetic (`tmp_path`); run with:
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest <args> -q -m "not integration"`.
  `skills-ref` is `F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/skills-ref.exe`.
- Every commit ends with `Co-authored-by: 🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>`.

## Review Focus

1. Latest `CarrierStats` per `(CarrierID, CarrierType)` selection chooses latest `FleetCarrier` only (SquadronCarrier ignored); later `CarrierCrewServices` replay only after the stats timestamp and for the same carrier; missing journals/no stats -> found false, exit 0.
2. `installed_services` restriction applies after master-observation unions and only on owner-side tags; empty list = all allowed; visitor tags unaffected; invalid service items are rules findings.
3. Old 14-key rules files load with `installed_services: []`; CLI `rules list-set installed_services` persists/clears; `rules show` 15-key order.
4. `carrier-services` output format exact, role↔token mapping all 14 roles correct, Journal `CrewRole` casing maps case-insensitively; malformed lines skipped.
5. Docs/interview: explicit human confirmation of detected services, correction path, persistence command; writing brief/reviewer enforce installed services; no automatic rules writes or journal writes; UAT content untouched.

---

### Task 1: Journal path config, service registry and journal scanner

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/common/config.py`
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/state/tags.py`
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/scan/__init__.py`, `scripts/edcfc/scan/journal.py`
- Test: `tests/test_fleet_carrier_chatter/test_config.py`, `test_tags.py`, new `test_journal_scan.py`

**Interfaces:**
- `config.py`: `JOURNAL_DIR_ENV_NAMES = ("EDCFC_JOURNAL_DIR", "EDCPH_JOURNAL_DIR", "EDCG_JOURNAL_DIR")`; `journal_dir(env: Mapping[str, str]) -> Path`: first env value, else `Path(USERPROFILE)/Saved Games/Frontier Developments/Elite Dangerous`, else `Path.home()/...`.
- `state/tags.py`: `SERVICE_ROLE_TOKENS` ordered tuple of 14 `(CrewRole, token)` pairs (Captain/fccaptain, Refuel/fcrefuel, Repair/fcrepair, Rearm/fcrearm, Commodities/fccommodities, VoucherRedemption/fcvoucherredemption, Exploration/fcexploration, Shipyard/fcshipyard, Outfitting/fcoutfitting, CarrierFuel/fccarrierfuel, VistaGenomics/fcvistagenomics, PioneerSupplies/fcpioneersupplies, Bartender/fcbartender, BlackMarket/fcblackmarket); `SERVICE_TOKENS = frozenset(tokens)`.
- `scan/journal.py`: `JOURNAL_GLOB = "Journal.*.log"`; dataclasses `ServiceStatus(role: str, token: str, installed: bool, crew_name: str | None)` and `CarrierServicesResult(found: bool, journal_dir: Path, journal_files: int, carrier_id: int | None = None, carrier_type: str | None = None, callsign: str | None = None, name: str | None = None, services: tuple[ServiceStatus, ...] = ())` with properties `installed_tokens` / `not_installed_tokens`; `find_journal_files(journal_dir) -> list[Path]`; `scan_carrier_services(journal_dir) -> CarrierServicesResult`.
- Scanner semantics exactly as spec: latest `CarrierStats` per `(CarrierID, CarrierType)` by timestamp; choose latest `CarrierType == "FleetCarrier"`; build state from `Crew` list (installed = `Activated is True`; `crew_name` = `CrewName`); replay later `CarrierCrewServices` for same carrier ordered by timestamp: Activate -> installed true + name if given; Deactivate -> installed false + name None; Replace -> name update; Resume -> installed true + name if given; unknown ignored; missing dir/no files/no FleetCarrier stats -> found False; malformed lines/JSON skipped.

Tests:
- `test_config.py`: `test_journal_dir_resolution_order_and_default` (EDCFC > EDCPH > EDCG > USERPROFILE default > Path.home fallback; empty ignored).
- `test_tags.py`: `test_service_role_tokens_cover_14_roles_and_match_officer_tokens` (14 unique roles/tokens, `SERVICE_TOKENS == OWNER_SIDE_TOKENS | OFFICER_TOKENS`, includes fccaptain + 13).
- `test_journal_scan.py`: missing dir -> found False/journal_files 0; empty journal -> found False; `CarrierStats` FleetCarrier -> found True/name/callsign/id/services with installed flags+crew names; SquadronCarrier ignored; latest CarrierStats wins (per carrier + two carriers); later `CarrierCrewServices` Activate/Deactivate/Replace/Resume replay (only after stats timestamp, same carrier, correct name/installed transitions; older events ignored; other carrier ignored); malformed JSON/non-dict lines skipped; canonical service order; installed/not-installed token properties; missing Crew entries default not installed.

Steps: write failing tests; implement; focused tests green; commit `feat: scan fleet carrier services from journals`.

---

### Task 2: Rules `installed_services` and validator restriction

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/state/rules.py`
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/validate/checks.py`
- Test: `tests/test_fleet_carrier_chatter/test_rules.py`, `test_validate.py`, `test_parser.py`

**Interfaces:**
- `rules.py`: insert `installed_services` into `SCHEMA_KEYS` after `visitor_tone` (15 keys); add to `LIST_KEYS`; `Rules.installed_services: list[str] = field(default_factory=list)`; `to_dict()` order; `default_rules()` []; `load_rules` old 14-key files inherit [] (LIST_KEYS loader validates non-blank strings); `_intrinsic_problems` checks each item lower is in `SERVICE_TOKENS` (import from tags) else error/fix naming valid tokens; empty list valid.
- `validate/checks.py`: `allowed_event_tokens(tag, master_tokens=None, installed_services=None)` and `allowed_event_voices(tag, master_voices=None, installed_services=None)` accept optional iterable of confirmed tokens; after building the union (including master observations), if `installed_services is not None` (non-empty confirmed set), remove `SERVICE_TOKENS` tokens not in the lowercased confirmed set (owner-side only scope already handles visitor). `validate_events_content` derives `confirmed = None if not rules.installed_services else {lower items}` and passes it to both allowed-set calls.
- Tests:
  - `test_rules.py`: update 15-key literals (`EXPECTED_SCHEMA_KEYS`, `default_document`, schema-order assertions elsewhere); defaults include `installed_services == []`; old 14-key file inherits []; `test_installed_services_validates_items` (valid lower/mixed-case tokens accepted; unknown/non-string/blank items are rules_problems errors; empty valid).
  - `test_parser.py`: `test_allowed_sets_installed_services_restriction` (owner tag with `installed_services={"fccaptain","fcrefuel"}` has fccaptain/fcrefuel but not fcrepair/fcbartender; master observations cannot re-add removed service; visitor tags unchanged; None/empty-before-call unrestricted).
  - `test_validate.py`: `test_installed_services_restricts_owner_side_officer_tokens_and_voices`: rules with `installed_services=["fccaptain","fcrefuel"]`; clean line with `[<fcRefuel>]` + inline `<fcRefuel>` on owner tag passes; `[<fcRepair>]`/`<fcRepair>` on owner tag gives `voice_unknown`/`token_unknown` (error with master); visitor tag unchanged (`fcOwnerCaptain` clean); empty `installed_services` leaves all allowed; invalid item yields `rules` finding via `rules_problems`.

Steps: failing tests; implement; focused green; commit `feat: restrict officer services to confirmed installed services`.

---

### Task 3: CLI `carrier-services` command and `installed_services` list-set

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/cli.py`
- Test: `tests/test_fleet_carrier_chatter/test_cli.py` (or new `test_carrier_services_cli.py`), `test_rules_cli.py`, `test_cli_basic.py`/help checks, `test_skill_md.py` command registration if needed.

**Interfaces:**
- New top-level subcommand `carrier-services` (`func=_carrier_services`, help text); `build_parser()` registers it. Handler: `journal_dir = config.journal_dir(env)`; `result = scan_carrier_services(journal_dir)`; print exact lines:
  - found:
    - `edcfc: carrier: <name> (<callsign>, FleetCarrier <carrier_id>)`
    - `edcfc: installed services: <Role> (<token>, <CrewName>), ...` (installed roles canonical order; omit `, <CrewName>` when no crew_name)
    - `edcfc: not installed: <Role>, <Role>, ...` (or `none`)
    - `edcfc: installed tokens: <token>, <token>, ...` (canonical order)
  - not found: `edcfc: no fleet carrier services found in journals: <journal_dir>`
  - exit 0 both; no stdout/stderr other than these lines; never writes rules.
- `rules list-set installed_services <tokens...>` works via `LIST_KEYS` (prints `edcfc: installed_services = <json list>`; no items clears; blank items refused; unknown list key message includes installed_services). `rules show` uses 15 keys; default docs updated.
- Tests:
  - CLI `carrier-services` with synthetic journal dir via `EDCFC_JOURNAL_DIR` env in `tmp_path`: found output exact lines (FleetCarrier with installed/not installed + crew names), not-found output with missing dir/empty dir, no rules file created; help mentions `carrier-services`.
  - `test_rules_cli.py`: `default_document()` 15 keys; list-set installed_services set/clear/blank refusal; rules show defaults; maybe rules targets invalid installed item as `rules` finding.
  - `test_cli_basic.py` epilog/help unaffected; `test_skill_md.py` command list includes `edcfc.py carrier-services` once docs updated (Task 4).

Steps: failing tests; implement; focused green; commit `feat: add carrier-services command and installed_services CLI`.

---

### Task 4: Docs and assets for carrier services confirmation and writing rules

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/assets/rules-example.json` (15-key defaults, `installed_services: []`)
- Modify: `SKILL.md`, `references/format.md`, `references/workflow.md`, `references/interview.md`, `references/writing-brief.md`, `references/review.md`, `references/lore-sources.md`, `assets/reviewer-prompt.md`
- Test: `test_assets.py`, `test_references.py`, `test_skill_md.py`

Content requirements:
- `rules-example.json`: 15-key defaults exactly equal to `default_rules().to_dict()`; no suggested plots/themes; tone default sci-fi rule; installed_services [].
- `format.md`: add 14 service role↔token table (`Captain`/`fcCaptain` + 13 officers); explain `installed_services` list restriction (owner-side only, after master obs; invalid items rules finding; empty = unrestricted); journal as detection source; visitor unaffected.
- `workflow.md`: env var `EDCFC_JOURNAL_DIR`/`EDCPH_JOURNAL_DIR`/`EDCG_JOURNAL_DIR`/default path; `carrier-services` command row/output (found/not found, exit 0, read-only/no rules write); 15-key schema block/defaults (installed_services after visitor_tone, default []); `installed_services` semantics + `rules list-set installed_services`; migration old files inherit []; journal scanning notes (latest FleetCarrier CarrierStats + CarrierCrewServices replay; SquadronCarrier ignored; malformed lines skipped).
- `interview.md`: Phase 2 first item "Carrier services check": run `edcfc.py carrier-services`; show detected carrier name/callsign and installed/not-installed services (with crew names/tokens) to the human; ask explicitly whether these are the correct services; if none found, ask the human which services are installed; use the human's corrected list; persist confirmed tokens with `edcfc.py rules list-set installed_services <tokens...>`; show persisted list and confirm; never silently trust journals; never write content for uninstalled services; empty list = unrestricted. Keep four PHASE headings; update persist summary (`installed_services` in list keys). Note interactive Phase 2 rest unchanged.
- `writing-brief.md`: add checklist item + section "Installed carrier services": when `installed_services` is non-empty, only use officer roles/voices/tokens and department references for confirmed services; do not write lines about uninstalled departments; visitor events never use officer roles; empty list means no restriction. Note human-confirmed list comes from the interview/journal check.
- `review.md` + `reviewer-prompt.md`: check officer roles/voices/tokens/department mentions match non-empty `installed_services`; flag uninstalled-service mentions; no reliance on journals beyond rules; keep existing checks.
- `lore-sources.md`: journals are a read-only service inventory source, not a lore source; installed services come from confirmed rules.
- `SKILL.md`: overview/Setup/Process mention `edcfc.py carrier-services`, `installed_services` (15-key schema), Phase 2 services confirmation; commands list/registration; references row descriptions; keep < 500 lines and spine.
- Tests:
  - `test_assets.py`: schema 15 keys, defaults/equality, installed_services [].
  - `test_references.py`: schema key list 15, defaults; add tests for journal env/command output/entry, service role/token table, installed_services restriction docs, interview confirmation/correction/persist wording, writing/review checks; keep existing contract phrases.
  - `test_skill_md.py`: command `edcfc.py carrier-services` documented; new rules key/command tokens (`rules list-set installed_services`) if process references; keep <500 lines/spine.

Steps: failing tests; docs/assets; green; commit `docs: document carrier services detection and confirmation`.

---

### Task 5: Fixtures, end-to-end coverage, full verification

**Files:**
- Modify fleet tests/fixtures as needed (`test_rules_cli.py` default_document, `test_assets.py`, `test_references.py`, `test_end_to_end.py`, etc.).
- Add end-to-end/journal test coverage.

Steps:
- [ ] Run fleet suite; update all 15-key defaults/fixtures.
- [ ] Add tests:
  - `test_end_to_end_carrier_services_flow`: synthetic journal dir env + content root; write journal with FleetCarrier CarrierStats + later CarrierCrewServices; run `carrier-services` CLI; persist confirmed `installed_services` via `rules list-set`; rules targets; write family using installed officer only; validate clean; a line using uninstalled officer token/voice fails validate (or payload refused write); clear installed_services -> allowed again; verify journal file unchanged and rules file unchanged by `carrier-services`.
  - Config/scanning edge tests already in Task 1.
- [ ] Run full hermetic suite:
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest tests/ -q -m "not integration"`; `skills-ref validate skills/edcopilot-fleet-carrier-chatter`; smoke `edcfc.py version` -> 3.0.0.
- [ ] Commit `test: cover journal carrier services flow`.

---

### Task 6: Review and UAT refresh

- [ ] Fresh-context review of the feature diff; fix Critical/Important findings; scoped re-review.
- [ ] Fresh final verification (full suite, skills-ref).
- [ ] Refresh `.agents/skills/edcopilot-fleet-carrier-chatter/` in the context repo byte-identically (24 files tracked + any new `scan` files; 0 hash mismatches); do not touch `context/fleet-carrier-events/` or other context content.
- [ ] Report readiness for UAT with branch commits, test evidence, and the services verification flow.
