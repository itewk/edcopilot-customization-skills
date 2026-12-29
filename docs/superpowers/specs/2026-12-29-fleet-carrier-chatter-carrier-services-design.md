# EDCoPilot fleet carrier chatter — carrier services from journals design

**Date:** 2026-12-29
**Status:** proposed feature update from human request; awaits go-ahead/implementation
**Version target:** 3.0.0 unchanged (branch pre-merge / pre-UAT pass)

## Intent and why

The skill should know which carrier service modules are installed on the
commander's own fleet carrier so generated owner-side speech only talks about
departments that actually exist and only uses officer roles that are really
installed. Elite Dangerous writes this to the player journals:

- `CarrierStats` — full state: `CarrierID`, `CarrierType` (`FleetCarrier` /
  `SquadronCarrier`), `Callsign`, `Name`, `DockingAccess`, `SpaceUsage`,
  `ShipPacks`/`ModulePacks`, and `Crew`: one entry per service role with
  `CrewRole`, `Activated`, `Enabled`, `CrewName`.
- `CarrierCrewServices` — subsequent changes: `CarrierID`, `CrewRole`,
  `Operation` (`Activate`, `Deactivate`, `Replace`, `Resume`), `CrewName`.
  Real journal events carry no `CarrierType`; the scanner matches them to the
  chosen `CarrierStats` carrier by `CarrierID` and (only when an event happens
  to include `CarrierType`) requires it to match the chosen type.

The 14 `CarrierStats` crew roles map exactly to the carrier captain and the 13
officer tokens: `Captain`/`fcCaptain`, `Refuel`/`fcRefuel`,
`Repair`/`fcRepair`, `Rearm`/`fcRearm`, `Commodities`/`fcCommodities`,
`VoucherRedemption`/`fcVoucherRedemption`, `Exploration`/`fcExploration`,
`Shipyard`/`fcShipyard`, `Outfitting`/`fcOutfitting`,
`CarrierFuel`/`fcCarrierFuel`, `VistaGenomics`/`fcVistaGenomics`,
`PioneerSupplies`/`fcPioneerSupplies`, `Bartender`/`fcBartender`,
`BlackMarket`/`fcBlackMarket`.

The human requires the skill to **verify with the user that the detected
services are correct** and then **write according to the confirmed list**.

## Decided by the human

- The skill looks at journal files to know which services/modules are
  installed on the fleet carrier.
- It verifies with the user that those are the correct services.
- It writes content according to the confirmed services.

## Builder decisions (stated, correctable)

- **Journal directory resolution:** `EDCFC_JOURNAL_DIR` → `EDCPH_JOURNAL_DIR` →
  `EDCG_JOURNAL_DIR` → `%USERPROFILE%\Saved Games\Frontier Developments\Elite
  Dangerous` (falling back to `Path.home()` when `USERPROFILE` is unset).
  Empty values count as absent. Read-only; journals are never written.
- **Scanner (`scripts/edcfc/scan/journal.py`, stdlib only):**
  - `find_journal_files(journal_dir) -> list[Path]`: `Journal.*.log` files that
    are files, sorted by mtime then name; missing/unreadable directory -> [].
  - `scan_carrier_services(journal_dir) -> CarrierServicesResult`: parse each
    journal line as JSON (skip malformed/non-object lines); keep the latest
    `CarrierStats` per `(CarrierID, CarrierType)` by timestamp; choose the
    latest `CarrierStats` with `CarrierType == "FleetCarrier"` (the commander's
    own carrier; `SquadronCarrier` and other types are ignored). No journal
    files or no `FleetCarrier` stats -> `found=False` (never an exception).
  - Build role state from the chosen stats `Crew` list in the canonical
    service order (`SERVICE_ROLE_TOKENS`): installed = `Activated` is true;
    `crew_name` = `CrewName` when present. Then replay `CarrierCrewServices`
    events for the same carrier — matched by `CarrierID`, validating
    `CarrierType` only if the event carries one (real events do not) — whose
    timestamp is after the chosen stats timestamp, in journal order:
    `Activate` -> installed true + name when present; `Deactivate` -> installed
    false + name cleared;
    `Replace` -> name updated (installed unchanged); `Resume` -> installed
    true + name when present; unknown operations ignored. A newer later
    `CarrierStats` would already have been chosen as the latest stats.
  - Result: `found`, `journal_dir`, `journal_files`, `carrier_id`,
    `carrier_type`, `callsign`, `name`, `services` (tuple of
    `ServiceStatus(role, token, installed, crew_name)` in canonical order),
    and properties `installed_tokens` / `not_installed_tokens`.
- **Service registry in `state/tags.py`:**
  `SERVICE_ROLE_TOKENS` (ordered tuple of `(CrewRole, lowercase token)` for
  the 14 roles above), `SERVICE_TOKENS = frozenset(tokens)` (includes
  `fccaptain`; equals `OWNER_SIDE_TOKENS | OFFICER_TOKENS`).
- **New CLI command `edcfc.py carrier-services`:** reads the journal directory
  and prints the detected FleetCarrier state; always exit 0 (query command,
  usage errors still exit 2). Output:
  - found:
    - `edcfc: carrier: <name> (<callsign>, FleetCarrier <carrier_id>)`
    - `edcfc: installed services: <Role> (<token>, <CrewName>), ...` (installed
      roles in canonical order; omit CrewName inside parens when absent)
    - `edcfc: not installed: <Role>, <Role>, ...` (`none` when all installed)
    - `edcfc: installed tokens: <token>, <token>, ...` (installed tokens in
      canonical order)
  - not found: `edcfc: no fleet carrier services found in journals: <journal_dir>`
    (exit 0). The interview tells the agent to ask the human for the services
    in that case.
- **Rules schema grows from 14 to 15 keys:** add `installed_services` (list of
  service tokens, default `[]`) after `visitor_tone`:
  `replace_shipped`, `target_total`, `target_overrides`, `own_fc_ads`,
  `own_fc_chatter`, `themes`, `plots`, `visitor_plots`, `tone`,
  `visitor_tone`, `installed_services`, `banned_words`, `lore_sources`,
  `canon_as_reality`, `language`.
  - `LIST_KEYS = ("tone", "visitor_tone", "installed_services", "banned_words",
    "lore_sources")`.
  - `installed_services` items must be service tokens from `SERVICE_TOKENS`
    (accepted case-insensitively; values are non-blank strings); invalid items
    are a `rules` finding (`rules_problems` / `rules targets` / `validate` /
    `write`). Empty list = unrestricted/unconfirmed (all officer roles and
    `fcCaptain` allowed as today).
  - Non-empty list: `allowed_event_tokens`/`allowed_event_voices` on
    owner-side tags remove service tokens not in the confirmed list (after
    master-observation unions, so the restriction wins); disallowed officer
    tokens/voices surface as `token_unknown`/`voice_unknown`. Visitor tags are
    unaffected (officer roles already owner-side only).
  - `rules list-set installed_services <token> ...` persists the confirmed
    list; no items clears it (returns to unrestricted).
- **Interview verification:** Phase 2 content plan begins with a carrier
  services check:
  1. Run `edcfc.py carrier-services`.
  2. Show the human the detected carrier and installed/not-installed services
     (with crew names, if any). Ask explicitly whether these are the correct
     services; if journals were not found, ask the human which services are
     installed.
  3. If the human corrects the list, use their corrected list. Persist the
     confirmed service tokens with `edcfc.py rules list-set installed_services
     <tokens...>`. Show the persisted list (`edcfc.py rules show`) and
     confirm.
  4. Never silently trust the journal scan; never write content for services
     not in the confirmed list. Empty `installed_services` means the human has
     not chosen to restrict services (all owner-side officer roles allowed).
- **Writing and review:** `references/writing-brief.md` adds a checklist item
  and section: when `installed_services` is non-empty, only use officer
  roles/voices/tokens and department references for the confirmed installed
  services; do not mention uninstalled departments (e.g. no bartender, Vista
  Genomics or Universal Cartographics lines if those services are not
  installed); the human confirmed the list. `references/review.md` and
  `assets/reviewer-prompt.md` check the same. `references/format.md` lists the
  14 service roles ↔ tokens and the restriction; `references/workflow.md`
  documents the journal env var, scanner command, 15-key schema,
  `installed_services` semantics and migration defaults; `SKILL.md` adds the
  command/step; `references/lore-sources.md` notes journals are a service
  inventory aid, not a lore source; `assets/rules-example.json` equals the
  new `default_rules().to_dict()` (installed_services []).
- **No automatic rules mutation:** scanning and `carrier-services` never write
  the rules file; only the agent persists after human confirmation. No
  journal writes; no context-repo content changes; old rules files missing
  `installed_services` inherit `[]` (unrestricted).

## Goals

- New journal scanner + config journal path + service role registry.
- `carrier-services` CLI command and tests (hermetic synthetic journals).
- `installed_services` rules key/validation/validator restriction/CLI.
- Interview verification step, writing/reviewer guidance, docs and assets.
- Full hermetic suite + skills-ref green; UAT copy refreshed byte-identically
  (context repo content untouched).

## Non-goals

- Using SquadronCarrier state for the commander's own carrier; reading
  EDCoPilot's own save-data files as a second source; auto-installing or
  changing services.
- Journal-based detection of carrier stored ships/modules (`ShipPacks` /
  `ModulePacks`) beyond ignoring them.
- Changing visitor lane behavior, officer owner-side scoping, own-FC modes,
  visitor plot scope, or the default sci-fi inspiration rule.
- Writing locked/unknown journal formats; malformed lines are skipped.

## Acceptance checklist

- [ ] `carrier-services` detects the latest FleetCarrier `CarrierStats` and
      replays later `CarrierCrewServices` events; missing journals/no stats
      report not found with exit 0.
- [ ] Service roles map to all 14 tokens (`fccaptain` + 13 officers).
- [ ] Rules schema is 15 keys with `installed_services` default `[]`; old
      files inherit it; invalid items are rules findings.
- [ ] Non-empty `installed_services` restricts owner-side officer/`fcCaptain`
      tokens and voices to the confirmed set in `validate`/`write`; empty list
      behaves as before; visitor tags unaffected.
- [ ] Interview Phase 2 explicitly scans, asks the human to confirm/correct,
      persists confirmed tokens, and writing/reviewer enforce the list.
- [ ] No suggested plots/themes/tone content; SKILL.md < 500 lines; UAT copy
      refreshed.
