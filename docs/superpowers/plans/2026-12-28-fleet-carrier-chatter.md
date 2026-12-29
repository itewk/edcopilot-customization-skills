# EDCoPilot fleet carrier chatter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a new self-contained skill, `edcopilot-fleet-carrier-chatter`, that authors, validates, reviews and surgically deploys the 43 Fleet Carrier SpeechExtensions events with its own themes, plots, lore, officer tokens and generated family file.

**Architecture:** A single-family stdlib-only Python skill (`edcfc`): `common/config.py` (roots/paths/env), `state/tags.py` (pinned 43-tag registry and token/voice data), `state/rules.py` (one rules JSON with themes, plots and balances), `common/attribution.py` (two-line attribution pair naming the skill), `validate/checks.py` (parser, master observation, validation), `write/writer.py` (payload validation, render, write, content read, surgical push), `write/runtime_git.py` (runtime-repo git helpers) and `cli.py` (top-level single-family commands). SpeechExtensions syntax/validation/push logic is copy/adapted from the `edcsc` station-events modules into this skill's own package; no cross-skill imports.

**Tech Stack:** Python 3.14 stdlib only (`argparse`, `json`, `re`, `pathlib`, `subprocess` for git in push, `fnmatch`, `fractions`), pytest hermetic tests under `tests/test_fleet_carrier_chatter/`, `skills-ref validate`.

**Spec:** `docs/superpowers/specs/2026-12-28-fleet-carrier-chatter-design.md`

## Global Constraints

- Python 3.14+ stdlib only in skill scripts (no third-party imports; `git` via stdlib `subprocess` only in runtime-repo push). Scripts never commit the content repository.
- Skill folder `skills/edcopilot-fleet-carrier-chatter`; launcher `scripts/edcfc.py`; package `edcfc`; env vars `EDCFC_*` with `EDCG_*` fallbacks (`EDCFC_EDCOPILOT_ROOT`, `EDCG_EDCOPILOT_ROOT`, `EDCFC_CONTENT_ROOT`, `EDCG_CONTENT_DEFINITIONS_ROOT`, `EDCFC_STATE_DIR`, `EDCFC_AUTO_COMMIT`).
- Version `3.0.0` in SKILL.md `metadata.version`, `edcfc.__version__`, and the attribution line `using edcopilot-fleet-carrier-chatter@3.0.0`.
- Exit codes: 0 success, 1 refused/findings, 2 usage error (usage message on stderr, nothing on stdout).
- Paths: rules `context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`; family `generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`; live `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt`; master (read-only) `<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt`; non-git backups `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`.
- Output UTF-8 without BOM, dominant newline preserved; reads `utf-8-sig`; content lines printable ASCII 0x20-0x7E; attribution comment lines may carry 🤖; writes atomic (temp sibling + `os.replace`); rules JSON LF UTF-8 no BOM in schema order, indent 2.
- 43 owned tags, all voice-led; tokens/voices/filters/officer globals/REPLACE rules exactly as the spec and Task 1's pinned registry data.
- No author identity strings (`skyrunner`, `ii-42`, case-insensitive) anywhere in the skill folder. SKILL.md body < 500 lines, every reference/asset linked, every relative link resolves.
- Tests hermetic (no network, no real EDCoPilot folders, `tmp_path` only). Run tests with the repo venv interpreter:
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest <args> -q -m "not integration"`.
  `skills-ref` is `F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/skills-ref.exe`.
- Every commit ends with the trailer `Co-authored-by: 🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>` (blank line before it; never add twice).
- Sibling skills (edcg, edcph, edcsc) behaviour unchanged; the only shared edits are the identical `assets/generated-readme.md` template and shared tests/docs.

## Review Focus

1. Live `EDCoPilot.SpeechExtensions.Custom.txt` contains edcsc station-events blocks, edcg (`System-Colonization`), edcph (`NPC-Phrases`) blocks, header comments and user tokens - fleet-carrier push must preserve every line outside its owned regions (Task 6).
2. CRLF/LF dominance and no-BOM preservation on family write and live surgical rewrite (Tasks 5, 6).
3. Missing SpeechExtensions master file - validation must not crash and token/voice findings degrade to warnings with one `master_missing` warning (Tasks 3, 4, 8).
4. Existing live block for an owned tag without this skill's attribution (including an edcsc station-events attribution on a fleet-carrier tag) - push refuses before any write/backup/commit (Task 6).
5. Attribution pair round-trip when the model id contains `#` or the pair is malformed; `content` returns valid provenance or refuses cleanly, never crashes (Tasks 3, 5).

---

### Task 1: Skill skeleton, config paths and 43-tag registry

**Files:**
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc.py`
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/__init__.py`
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/common/__init__.py`, `state/__init__.py`, `validate/__init__.py`, `write/__init__.py` (empty)
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/common/config.py`
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/state/tags.py`
- Create: `skills/edcopilot-fleet-carrier-chatter/assets/generated-readme.md` (copy of the current shared template from `skills/edcopilot-space-station-chatter/assets/generated-readme.md`; updated identically across all four skills in Task 10)
- Test: `tests/test_fleet_carrier_chatter/__init__.py`, `tests/test_fleet_carrier_chatter/conftest.py`, `tests/test_fleet_carrier_chatter/test_config.py`, `tests/test_fleet_carrier_chatter/test_tags.py`

**Interfaces:**
- Consumes: nothing.
- Produces in `edcfc.common.config`:
  - `SKILL_NAME = "edcopilot-fleet-carrier-chatter"`; `EDCOPILOT_ROOT_ENV_NAMES = ("EDCFC_EDCOPILOT_ROOT", "EDCG_EDCOPILOT_ROOT")`; `DEFAULT_EDCOPILOT_ROOT = Path("C:/EDCoPilot")`; `CONTENT_ROOT_ENV_NAMES = ("EDCFC_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")`; `CONFIG_FILE_NAME = "edcopilot-customization-generator.toml"`; `CUSTOM_FILES_DIR_NAME = "User custom files"`; `CONTEXT_DIR_FRAGMENT = "context/fleet-carrier-events"`; `GENERATED_DIR_NAME = "generated"`; `DESTINATION_DIR_NAME = "EdCoPilot.SpeechExtensions.Custom"`; `FAMILY_FILE_NAME = "Fleet-Carrier-Events.txt"`; `RULES_FILE_NAME = "edcopilot-fleet-carrier-chatter.rules.json"`; `SPEECH_EXTENSIONS_LIVE_FILE_NAME = "EDCoPilot.SpeechExtensions.Custom.txt"`; `SPEECH_EXTENSIONS_MASTER_FILE_NAME = "EDCoPilot.SpeechExtensions.txt"`; `AUTO_COMMIT_ENV_NAME = "EDCFC_AUTO_COMMIT"`.
  - Functions (signatures as in `edcsc/common/config.py`): `ContentRootError(Exception)`; `env_value(env, name) -> str | None`; `content_root(env) -> Path`; `content_root_source(env) -> str`; `config_file_path(env) -> Path`; `edcopilot_root(env) -> Path`; `edcopilot_root_source(env) -> str`; `custom_files_dir(env) -> Path`; `state_dir(env) -> Path`; `auto_commit(env) -> bool`; `rules_file_path(env) -> Path`; `family_file_path(env) -> Path`; `generated_readme_path(env) -> Path`; `speech_extensions_custom_file_path(env) -> Path`; `speech_extensions_master_file_path(env) -> Path`; `commander_name(env) -> str | None`; `probe_writable(directory: Path) -> None`.
- Produces in `edcfc.state.tags`: the pinned registry literals below (`OWNER_TAGS`, `VISITOR_TAGS`, `OWNFC_TAGS`, `OWNED_TAGS`, `EVENT_SHAPES`, `WIKI_EVENT_TOKENS`, `WIKI_EVENT_VOICES`, `SNAPSHOT_TOKENS`, `SNAPSHOT_VOICES`, `WIKI_GLOBAL_TOKENS`, `OFFICER_TOKENS`, `OFFICER_VOICES`, `KNOWN_FILTERS`, `FORCE_TANNOY_TAGS`).
- Produces in `edcfc/__init__.py`: `__version__ = "3.0.0"`.

Pin the registry exactly as below in `state/tags.py` (owner tags = first 9 of `OWNED_TAGS`, visitor = next 30, own-FC social = last 4; `OWNER_TAGS`, `VISITOR_TAGS`, `OWNFC_TAGS` are tuples of those slices in the same order):

```python
OWNED_TAGS = (
    'FleetCarrierOwnerWelcome',
    'FleetCarrierOwnerReturn',
    'FleetCarrierOwnerOnDeck',
    'FleetCarrierOwnerDockingGranted',
    'FleetCarrierOwnerDocked',
    'FleetCarrierOwnerCarrierJumped',
    'FleetCarrierOwnerLaunch',
    'FleetCarrierOwnerExitFireZone',
    'FleetCarrierOwnerGeneralChatter',
    'WelcomeFleetCarrierVIP',
    'WelcomeFleetCarrierWingman',
    'WelcomeFleetCarrierSquadron',
    'WelcomeFleetCarrierFaction',
    'WelcomeFleetCarrierStandard',
    'DockingGrantedFleetCarrierVIP',
    'DockingGrantedFleetCarrierWingman',
    'DockingGrantedFleetCarrierSquadron',
    'DockingGrantedFleetCarrierFaction',
    'DockingGrantedFleetCarrierStandard',
    'DockedFleetCarrierVIP',
    'DockedFleetCarrierWingman',
    'DockedFleetCarrierSquadron',
    'DockedFleetCarrierFaction',
    'DockedFleetCarrierStandard',
    'FleetVIPOnDeck',
    'FleetWingmanOnDeck',
    'FleetSquadronOnDeck',
    'FleetFactionOnDeck',
    'FleetStandardOnDeck',
    'LaunchedFleetCarrierVIP',
    'LaunchedFleetCarrierWingman',
    'LaunchedFleetCarrierSquadron',
    'LaunchedFleetCarrierFaction',
    'LaunchedFleetCarrierStandard',
    'ExitFireZoneFleetCarrierVIP',
    'ExitFireZoneFleetCarrierWingman',
    'ExitFireZoneFleetCarrierSquadron',
    'ExitFireZoneFleetCarrierFaction',
    'ExitFireZoneFleetCarrierStandard',
    'SocialSpaceChatterAdsOwnFCExclusive',
    'SocialSpaceChatterAdsOwnFCAdditional',
    'SocialSpaceChatterOwnFCExclusive',
    'SocialSpaceChatterOwnFCAdditional',
)

OWNER_TAGS = OWNED_TAGS[:9]
VISITOR_TAGS = OWNED_TAGS[9:39]
OWNFC_TAGS = OWNED_TAGS[39:]

EVENT_SHAPES = {tag: 'voice-led' for tag in OWNED_TAGS}

WIKI_GLOBAL_TOKENS = frozenset({
    'Commander', 'Nice', 'cmdrname', 'cmdraddress', 'myshipname', 'fuellevels',
    'starsystem', 'randomstarsystem', 'stationname', 'fcCaptain', 'shipAIName',
    'mycallsign', 'callsign', 'othercallsign', 'flightnum', 'shipCorporation',
    'shipCorpShipType', 'localdestination',
})

OFFICER_TOKENS = frozenset({
    'fcrefuel', 'fcrepair', 'fcrearm', 'fccommodities',
    'fcvoucherredemption', 'fcexploration', 'fcshipyard', 'fcoutfitting',
    'fccarrierfuel', 'fcbartender', 'fcvistagenomics', 'fcblackmarket',
    'fcpioneersupplies',
})
OFFICER_VOICES = OFFICER_TOKENS

KNOWN_FILTERS = frozenset({
    'allbusiness', 'profanity', 'dislikesmining', 'enjoysmining', 'flirt',
    'innuendo', 'alcohol', 'vegan', 'notranslate', 'crime_neutral',
    'crime_dislike', 'crime_like', 'toughlove', 'CMDRisMale', 'CMDRisFemale',
    'AIisMale', 'AIisFemale', 'XenoStance_Anti', 'XenoStance_Peace',
    'XenoStance_Pro', 'homesystem', 'nothomesystem', 'forcetannoy',
    'forceradio', 'ignore_if_economy',
})

FORCE_TANNOY_TAGS = (
    'SocialSpaceChatterAdsOwnFCExclusive',
    'SocialSpaceChatterAdsOwnFCAdditional',
)

WIKI_EVENT_TOKENS = {
    'FleetCarrierOwnerWelcome': ('stationname', 'fccaptain', 'cmdrname'),
    'FleetCarrierOwnerReturn': ('fccaptain',),
    'FleetCarrierOwnerOnDeck': ('fccaptain', 'stationname', 'cmdrname'),
    'FleetCarrierOwnerDockingGranted': ('stationname', '$padnum', 'fccaptain', 'stationnick', 'cmdraddress'),
    'FleetCarrierOwnerDocked': ('stationname', 'stationnick', 'cmdrname', 'fccaptain'),
    'FleetCarrierOwnerCarrierJumped': ('fccaptain', 'stationname', 'cmdrname'),
    'FleetCarrierOwnerLaunch': ('fccaptain', 'stationname'),
    'FleetCarrierOwnerExitFireZone': ('fccaptain', 'stationname'),
    'FleetCarrierOwnerGeneralChatter': (),
    'WelcomeFleetCarrierVIP': ('fcownercaptain', 'cmdrname', 'stationname'),
    'WelcomeFleetCarrierWingman': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'WelcomeFleetCarrierSquadron': ('fcownercaptain', 'cmdrname', 'fcownersquadron', 'stationname'),
    'WelcomeFleetCarrierFaction': ('fcownercaptain', 'cmdrname', 'fcownerfaction', 'stationname'),
    'WelcomeFleetCarrierStandard': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'DockingGrantedFleetCarrierVIP': ('fcownercaptain', 'cmdrname', 'stationname'),
    'DockingGrantedFleetCarrierWingman': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'DockingGrantedFleetCarrierSquadron': ('fcownercaptain', 'cmdrname', 'fcownersquadron', 'stationname'),
    'DockingGrantedFleetCarrierFaction': ('fcownercaptain', 'cmdrname', 'fcownerfaction', 'stationname'),
    'DockingGrantedFleetCarrierStandard': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'DockedFleetCarrierVIP': ('fcownercaptain', 'cmdrname', 'stationname'),
    'DockedFleetCarrierWingman': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'DockedFleetCarrierSquadron': ('fcownercaptain', 'cmdrname', 'fcownersquadron', 'stationname'),
    'DockedFleetCarrierFaction': ('fcownercaptain', 'cmdrname', 'fcownerfaction', 'stationname'),
    'DockedFleetCarrierStandard': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'FleetVIPOnDeck': ('fcownercaptain', 'cmdrname', 'stationname'),
    'FleetWingmanOnDeck': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'FleetSquadronOnDeck': ('fcownercaptain', 'cmdrname', 'fcownersquadron', 'stationname'),
    'FleetFactionOnDeck': ('fcownercaptain', 'cmdrname', 'fcownerfaction', 'stationname'),
    'FleetStandardOnDeck': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'LaunchedFleetCarrierVIP': ('fcownercaptain', 'cmdrname', 'stationname'),
    'LaunchedFleetCarrierWingman': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'LaunchedFleetCarrierSquadron': ('fcownercaptain', 'cmdrname', 'fcownersquadron', 'stationname'),
    'LaunchedFleetCarrierFaction': ('fcownercaptain', 'cmdrname', 'fcownerfaction', 'stationname'),
    'LaunchedFleetCarrierStandard': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'ExitFireZoneFleetCarrierVIP': ('fcownercaptain', 'cmdrname', 'stationname'),
    'ExitFireZoneFleetCarrierWingman': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'ExitFireZoneFleetCarrierSquadron': ('fcownercaptain', 'cmdrname', 'fcownersquadron', 'stationname'),
    'ExitFireZoneFleetCarrierFaction': ('fcownercaptain', 'cmdrname', 'fcownerfaction', 'stationname'),
    'ExitFireZoneFleetCarrierStandard': ('fcownercaptain', 'cmdrname', 'fcowner', 'stationname'),
    'SocialSpaceChatterAdsOwnFCExclusive': (),
    'SocialSpaceChatterAdsOwnFCAdditional': (),
    'SocialSpaceChatterOwnFCExclusive': (),
    'SocialSpaceChatterOwnFCAdditional': (),
}

WIKI_EVENT_VOICES = {
    'FleetCarrierOwnerWelcome': ('stationname', 'fccaptain'),
    'FleetCarrierOwnerReturn': ('fccaptain',),
    'FleetCarrierOwnerOnDeck': ('fccaptain', 'stationname'),
    'FleetCarrierOwnerDockingGranted': ('stationname', 'fccaptain'),
    'FleetCarrierOwnerDocked': ('stationname', 'fccaptain'),
    'FleetCarrierOwnerCarrierJumped': ('fccaptain', 'stationname'),
    'FleetCarrierOwnerLaunch': ('fccaptain', 'stationname'),
    'FleetCarrierOwnerExitFireZone': ('fccaptain', 'stationname'),
    'FleetCarrierOwnerGeneralChatter': (),
    'WelcomeFleetCarrierVIP': ('fcownercaptain', 'stationname'),
    'WelcomeFleetCarrierWingman': ('fcownercaptain', 'stationname'),
    'WelcomeFleetCarrierSquadron': ('fcownercaptain', 'stationname'),
    'WelcomeFleetCarrierFaction': ('fcownercaptain', 'stationname'),
    'WelcomeFleetCarrierStandard': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierVIP': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierWingman': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierSquadron': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierFaction': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierStandard': ('fcownercaptain', 'stationname'),
    'DockedFleetCarrierVIP': ('fcownercaptain', 'stationname'),
    'DockedFleetCarrierWingman': ('fcownercaptain', 'stationname'),
    'DockedFleetCarrierSquadron': ('fcownercaptain', 'stationname'),
    'DockedFleetCarrierFaction': ('fcownercaptain', 'stationname'),
    'DockedFleetCarrierStandard': ('fcownercaptain', 'stationname'),
    'FleetVIPOnDeck': ('fcownercaptain', 'stationname'),
    'FleetWingmanOnDeck': ('fcownercaptain', 'stationname'),
    'FleetSquadronOnDeck': ('fcownercaptain', 'stationname'),
    'FleetFactionOnDeck': ('fcownercaptain', 'stationname'),
    'FleetStandardOnDeck': ('fcownercaptain', 'stationname'),
    'LaunchedFleetCarrierVIP': ('fcownercaptain', 'stationname'),
    'LaunchedFleetCarrierWingman': ('fcownercaptain', 'stationname'),
    'LaunchedFleetCarrierSquadron': ('fcownercaptain', 'stationname'),
    'LaunchedFleetCarrierFaction': ('fcownercaptain', 'stationname'),
    'LaunchedFleetCarrierStandard': ('fcownercaptain', 'stationname'),
    'ExitFireZoneFleetCarrierVIP': ('fcownercaptain', 'stationname'),
    'ExitFireZoneFleetCarrierWingman': ('fcownercaptain', 'stationname'),
    'ExitFireZoneFleetCarrierSquadron': ('fcownercaptain', 'stationname'),
    'ExitFireZoneFleetCarrierFaction': ('fcownercaptain', 'stationname'),
    'ExitFireZoneFleetCarrierStandard': ('fcownercaptain', 'stationname'),
    'SocialSpaceChatterAdsOwnFCExclusive': ('advoice1', 'advoice2', 'advoice3', 'advoice4', 'advoice5', 'advoice6'),
    'SocialSpaceChatterAdsOwnFCAdditional': ('advoice1', 'advoice2', 'advoice3', 'advoice4', 'advoice5', 'advoice6'),
    'SocialSpaceChatterOwnFCExclusive': ('ship1', 'ship2', 'ship3'),
    'SocialSpaceChatterOwnFCAdditional': ('ship1', 'ship2', 'ship3'),
}

SNAPSHOT_TOKENS = {
    'FleetCarrierOwnerWelcome': ('cmdrname', 'fcCaptain'),
    'FleetCarrierOwnerReturn': (),
    'FleetCarrierOwnerOnDeck': ('cmdrname',),
    'FleetCarrierOwnerDockingGranted': ('$padNum', 'cmdraddress', 'stationNick'),
    'FleetCarrierOwnerDocked': ('cmdrname', 'stationNick'),
    'FleetCarrierOwnerCarrierJumped': ('cmdrname',),
    'FleetCarrierOwnerLaunch': ('CustomStationLaunchResponse',),
    'FleetCarrierOwnerExitFireZone': (),
    'FleetCarrierOwnerGeneralChatter': ('LAUGH',),
    'WelcomeFleetCarrierVIP': ('cmdrname', 'fcOwnerCaptain'),
    'DockingGrantedFleetCarrierVIP': (),
    'DockedFleetCarrierVIP': (),
    'FleetVIPOnDeck': (),
    'LaunchedFleetCarrierVIP': (),
    'ExitFireZoneFleetCarrierVIP': (),
    'WelcomeFleetCarrierWingman': ('cmdrname', 'fcOwner', 'fcOwnerCaptain'),
    'DockingGrantedFleetCarrierWingman': (),
    'DockedFleetCarrierWingman': (),
    'FleetWingmanOnDeck': (),
    'LaunchedFleetCarrierWingman': (),
    'ExitFireZoneFleetCarrierWingman': (),
    'WelcomeFleetCarrierSquadron': ('cmdrname', 'fcOwnerCaptain', 'fcOwnerSquadron'),
    'DockingGrantedFleetCarrierSquadron': (),
    'DockedFleetCarrierSquadron': (),
    'FleetSquadronOnDeck': (),
    'LaunchedFleetCarrierSquadron': (),
    'ExitFireZoneFleetCarrierSquadron': (),
    'WelcomeFleetCarrierFaction': ('cmdrname', 'fcOwnerCaptain', 'fcOwnerFaction'),
    'DockingGrantedFleetCarrierFaction': (),
    'DockedFleetCarrierFaction': (),
    'FleetFactionOnDeck': (),
    'LaunchedFleetCarrierFaction': (),
    'ExitFireZoneFleetCarrierFaction': (),
    'WelcomeFleetCarrierStandard': ('cmdrname', 'fcOwner', 'fcOwnerCaptain'),
    'DockingGrantedFleetCarrierStandard': (),
    'DockedFleetCarrierStandard': (),
    'FleetStandardOnDeck': (),
    'LaunchedFleetCarrierStandard': (),
    'ExitFireZoneFleetCarrierStandard': (),
    'SocialSpaceChatterAdsOwnFCExclusive': (),
    'SocialSpaceChatterAdsOwnFCAdditional': (),
    'SocialSpaceChatterOwnFCExclusive': (),
    'SocialSpaceChatterOwnFCAdditional': (),
}

SNAPSHOT_VOICES = {
    'FleetCarrierOwnerWelcome': ('stationname', 'fccaptain'),
    'FleetCarrierOwnerReturn': ('fccaptain',),
    'FleetCarrierOwnerOnDeck': ('fccaptain', 'stationname'),
    'FleetCarrierOwnerDockingGranted': ('stationname', 'fccaptain'),
    'FleetCarrierOwnerDocked': ('stationname', 'fccaptain'),
    'FleetCarrierOwnerCarrierJumped': ('fccaptain', 'stationname'),
    'FleetCarrierOwnerLaunch': ('fccaptain', 'stationname'),
    'FleetCarrierOwnerExitFireZone': ('fccaptain',),
    'FleetCarrierOwnerGeneralChatter': ('stationname', 'fccaptain', 'fcrefuel', 'fcrepair', 'fcrearm', 'fccommodities', 'fcvoucherredemption', 'fcbartender', 'fcexploration', 'fcvistagenomics', 'fcshipyard', 'fcoutfitting', 'fccarrierfuel', 'fcblackmarket', 'fcpioneersupplies'),
    'WelcomeFleetCarrierVIP': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierVIP': (),
    'DockedFleetCarrierVIP': (),
    'FleetVIPOnDeck': (),
    'LaunchedFleetCarrierVIP': (),
    'ExitFireZoneFleetCarrierVIP': (),
    'WelcomeFleetCarrierWingman': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierWingman': (),
    'DockedFleetCarrierWingman': (),
    'FleetWingmanOnDeck': (),
    'LaunchedFleetCarrierWingman': (),
    'ExitFireZoneFleetCarrierWingman': (),
    'WelcomeFleetCarrierSquadron': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierSquadron': (),
    'DockedFleetCarrierSquadron': (),
    'FleetSquadronOnDeck': (),
    'LaunchedFleetCarrierSquadron': (),
    'ExitFireZoneFleetCarrierSquadron': (),
    'WelcomeFleetCarrierFaction': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierFaction': (),
    'DockedFleetCarrierFaction': (),
    'FleetFactionOnDeck': (),
    'LaunchedFleetCarrierFaction': (),
    'ExitFireZoneFleetCarrierFaction': (),
    'WelcomeFleetCarrierStandard': ('fcownercaptain', 'stationname'),
    'DockingGrantedFleetCarrierStandard': (),
    'DockedFleetCarrierStandard': (),
    'FleetStandardOnDeck': (),
    'LaunchedFleetCarrierStandard': (),
    'ExitFireZoneFleetCarrierStandard': (),
    'SocialSpaceChatterAdsOwnFCExclusive': (),
    'SocialSpaceChatterAdsOwnFCAdditional': (),
    'SocialSpaceChatterOwnFCExclusive': (),
    'SocialSpaceChatterOwnFCAdditional': (),
}
```

- [ ] **Step 1: Write the failing tests**

`tests/test_fleet_carrier_chatter/conftest.py` mirrors `tests/test_space_chatter/conftest.py`: insert `skills/edcopilot-fleet-carrier-chatter/scripts` into `sys.path`; `clean_env(monkeypatch, tmp_path)` chdirs to `tmp_path` and deletes `EDCFC_EDCOPILOT_ROOT`, `EDCFC_CONTENT_ROOT`, `EDCFC_STATE_DIR`, `EDCFC_AUTO_COMMIT`, `EDCG_EDCOPILOT_ROOT`, `EDCG_CONTENT_DEFINITIONS_ROOT`.

`tests/test_fleet_carrier_chatter/test_config.py`:
- `test_rules_file_path_under_context_fleet_carrier_events` — with `EDCFC_CONTENT_ROOT=tmp`, `<tmp>/context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`.
- `test_family_file_path_uses_speech_extensions_destination` — `<tmp>/generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt`.
- `test_generated_readme_path_is_generated_readme` — `<tmp>/generated/README.md`.
- `test_speech_extensions_custom_file_path_under_user_custom_files` — with `EDCFC_EDCOPILOT_ROOT=<root>`, `<root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt`.
- `test_speech_extensions_master_file_path_under_working` — `<root>/working/EDCoPilot.SpeechExtensions.txt`.
- `test_content_root_resolution_order_and_empty_values` — `EDCFC_CONTENT_ROOT` wins over `EDCG_CONTENT_DEFINITIONS_ROOT`, empty `EDCFC_CONTENT_ROOT=""` falls through, cwd default; `content_root_source` matches.
- `test_edcopilot_root_resolution_order_config_and_default` — `EDCFC_EDCOPILOT_ROOT` > `EDCG_EDCOPILOT_ROOT` > content config `[roots].edcopilot` (relative resolves against content root) > `C:/EDCoPilot`; `edcopilot_root_source` returns env name/`config`/`default`.
- `test_state_dir_and_auto_commit_resolution` — `EDCFC_STATE_DIR` override, default custom files folder; `EDCFC_AUTO_COMMIT` unset/blank/`true`/`yes` on, `false`/`0`/`no`/`off` (case-insensitive, whitespace) off.
- `test_commander_name_reads_config_and_ignores_corrupt` — `[commander].name` stripped; missing/blank/corrupt TOML/Unicode error -> `None`.

`tests/test_fleet_carrier_chatter/test_tags.py`:
- `test_registry_has_43_owned_tags_in_canonical_order` — `len(OWNED_TAGS) == 43`, `len(OWNER_TAGS) == 9`, `len(VISITOR_TAGS) == 30`, `len(OWNFC_TAGS) == 4`, `OWNED_TAGS == OWNER_TAGS + VISITOR_TAGS + OWNFC_TAGS`, all unique, first/last names as pinned.
- `test_every_tag_is_voice_led` — `EVENT_SHAPES == {tag: 'voice-led' for tag in OWNED_TAGS}`.
- `test_every_tag_has_wiki_and_snapshot_entries` — `set(WIKI_EVENT_TOKENS) == set(WIKI_EVENT_VOICES) == set(SNAPSHOT_TOKENS) == set(SNAPSHOT_VOICES) == set(OWNED_TAGS)`.
- `test_officer_globals_are_the_13_supported_tokens` — `OFFICER_TOKENS == OFFICER_VOICES`, len 13, contains `fcrefuel`, `fcrepair`, `fcrearm`, `fccommodities`, `fcvoucherredemption`, `fcexploration`, `fcshipyard`, `fcoutfitting`, `fccarrierfuel`, `fcbartender`, `fcvistagenomics`, `fcblackmarket`, `fcpioneersupplies`.
- `test_forced_tannoy_tags_are_the_two_own_fc_ads_tags` — equals the two AdsOwnFC tags; all in `OWNFC_TAGS`.
- `test_visitor_tiers_carry_their_tier_tokens_and_voices` — every `VISITOR_TAGS` tag has voices `('fcownercaptain', 'stationname')`; VIP tags include `fcownercaptain`, `cmdrname`, `stationname`; Wingman and Standard include `fcowner`; Squadron includes `fcownersquadron`; Faction includes `fcownerfaction`, and tier tokens match across all six moments of a tier.
- `test_own_fc_social_voices_and_owner_tokens` — HomeFC ads voices `advoice1`-`advoice6`, chatter voices `ship1`-`ship3`; `FleetCarrierOwnerDockingGranted` wiki tokens include `$padnum`; owner snapshot tokens/voices match the pinned tables.

- [ ] **Step 2: Run tests to verify they fail**

Run: `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest tests/test_fleet_carrier_chatter -q -m "not integration"`
Expected: FAIL (`ImportError` / missing skill scripts).

- [ ] **Step 3: Implement the skeleton, `config.py`, `tags.py` and the temporary shared README asset**

- `edcfc/__init__.py`: docstring + `__version__ = "3.0.0"`.
- `common/config.py`: adapt `edcsc/common/config.py` (drop Space Chatter/events constants and manifest; use only the constants/resolvers listed in Interfaces; `_PROBE_PREFIX = ".edcfc_probe_"`; `AUTO_COMMIT_ENV_NAME = "EDCFC_AUTO_COMMIT"`; `edcopilot_root` config resolution as edcsc; `commander_name` falls back to `None`; `probe_writable` mkstemp cleanup).
- `state/tags.py`: the pinned literals above.
- `assets/generated-readme.md`: copy the current edcsc template bytes unchanged for now.
- `scripts/edcfc.py`: thin launcher (`from edcfc.cli import main` / `raise SystemExit(main())`); it will fail to import `edcfc.cli` until Task 7, which is fine (not exercised by this task's tests).

- [ ] **Step 4: Run tests to verify they pass**

Run: `... -m pytest tests/test_fleet_carrier_chatter/test_config.py tests/test_fleet_carrier_chatter/test_tags.py -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

`git add skills/edcopilot-fleet-carrier-chatter tests/test_fleet_carrier_chatter && git commit -m "feat: add fleet carrier chatter skeleton, config and tag registry"`

---

### Task 2: Rules model (themes, plots, balances)

**Files:**
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/state/rules.py`
- Test: `tests/test_fleet_carrier_chatter/test_rules.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - Constants `SCHEMA_KEYS = ("replace_shipped", "target_total", "target_overrides", "themes", "plots", "tone", "banned_words", "lore_sources", "canon_as_reality", "language")`; `TARGET_OVERRIDE_KEYS = ("pattern", "count")`; `THEME_KEYS = ("name", "description", "lore", "count", "percent")`; `PLOT_KEYS = ("name", "description", "lore", "count", "percent", "tags")`; `LIST_KEYS = ("tone", "banned_words", "lore_sources")`; `SCALAR_KEYS = ("replace_shipped", "target_total", "canon_as_reality", "language")`.
  - `RulesError(Exception)`; dataclasses `TargetOverride(pattern: str, count: int)`, `Theme(name: str, description: str, lore: str = "", count: int | None = None, percent: int | float | None = None)` with `to_dict() -> dict`, `Plot(name: str, description: str, lore: str = "", count: int | None = None, percent: int | float | None = None, tags: list[str] = field(default_factory=list))` with `to_dict() -> dict`, `Rules(replace_shipped: bool = False, target_total: int | None = None, target_overrides: list[TargetOverride] = [], themes: list[Theme] = [], plots: list[Plot] = [], tone: list[str] = [], banned_words: list[str] = [], lore_sources: list[str] = [], canon_as_reality: bool = True, language: str = "English")`.
  - `default_rules() -> Rules`; `load_rules(path: Path) -> Rules`; `save_rules(path: Path, rules: Rules) -> None`; `format_rules_json(rules: Rules) -> str`; `effective_target(rules: Rules, tag: str) -> int | None`; `matched_override(rules: Rules, tag: str) -> str | None`; `resolve_targets(rules: Rules, tags: Sequence[str]) -> tuple[dict[str, int], list[tuple[str, str]]]`; `rules_problems(rules: Rules, tags: Sequence[str] = ()) -> list[tuple[str, str]]`; `resolve_theme_balance(rules: Rules, phrase_total: int) -> tuple[dict[str, int], list[tuple[str, str]]]`; `resolve_plot_balance(rules: Rules, tags: Sequence[str], targets: Mapping[str, int], phrase_total: int) -> tuple[dict[str, int], list[tuple[str, str]]]`.

Pinned behaviour:
- `load_rules`: missing file -> `default_rules()`; invalid JSON / not an object -> `RulesError` naming the file; wrong types or value rules raise `RulesError` naming key/path (see validations below); unknown keys are tolerated on load and dropped on the next save; JSON key order is preserved as file order (format uses `SCHEMA_KEYS` order regardless).
- Validation rules (`load_rules` and `rules_problems`):
  - `replace_shipped` bool; `target_total` null or int >= 0 (bool rejected); `target_overrides` list of `{"pattern": non-empty string, "count": int >= 0}`; `tone`/`banned_words`/`lore_sources` lists of non-blank strings (blank/empty list item invalid? lists of strings; blank entries rejected in CLI; in rules validation reject non-strings and blank-after-strip items); `canon_as_reality` bool; `language` non-blank string.
  - themes: unique case-insensitive non-empty `name`, non-empty `description`, string `lore`, exactly one of `count` (int >= 0) or `percent` (number > 0 and <= 100); `count` and `percent` must be exactly one non-null (bool rejected as number/int). `rules_problems` returns `(error, fix)` pairs (e.g. error naming the theme/key, fix naming `edcfc.py rules theme-edit <name> --count <n>` / `--percent <p>`).
  - plots: unique case-insensitive non-empty `name` (within plots), non-empty `description`, string `lore`, exactly one of `count`/`percent` same rules, `tags` list of non-empty strings (globs; empty list = all tags); `rules_problems` returns pairs with plot fix hints (`edcfc.py rules plot-edit <name> ...`).
  - `rules_problems(rules, tags)` includes `resolve_targets` problems when `tags` is provided (each unresolved tag -> error/fix naming `target_total`/`target-add`).
- `format_rules_json`: `json.dumps(data, indent=2, ensure_ascii=False) + "\n"`; data built in `SCHEMA_KEYS` order; `to_dict()` uses schema key order for overrides/themes/plots; output has LF and no BOM.
- `save_rules`: atomic (temp sibling via `tempfile.mkstemp` + `os.replace`), UTF-8 no BOM, LF, `format_rules_json`.
- `effective_target`: first override whose `pattern` matches tag via `fnmatch.fnmatchcase(tag.lower(), pattern.lower())`, else `target_total` (possibly `None`); `matched_override` returns that pattern or None.
- `resolve_targets`: returns `(targets, problems)` with resolved dict for tags whose effective target is not None and intrinsic+unresolved problems.
- `resolve_theme_balance`: no themes -> problem; any theme invalid/duplicate -> problem (or rely on rules_problems but re-check); mixed count and percent themes -> problem with fix "use all counts or all percents"; weight sum <= 0 -> problem; all counts -> weights counts, all percents -> weights percents; quota = `floor(phrase_total * weight / sum(weights))` + leftover distributed one per largest fractional remainder, ties in declaration order, using `fractions.Fraction`; sum equals `phrase_total`; returns `(quotas_by_theme_name, problems)` in declaration order; `phrase_total == 0` gives all 0.
- `resolve_plot_balance`: validates plots (invalid -> problems); quota: `count` -> count; `percent` -> `floor(Fraction(phrase_total) * percent / 100)`; tags empty -> all owned tags, scope budget `phrase_total`; else matched = owned tags matching any pattern (case-insensitive `fnmatchcase`); no match -> problem; scope budget = sum of `targets[t]` for matched tags; quota > scope budget -> problem; sum of quotas > phrase_total -> problem; `phrase_total == 0` -> quotas 0; returns `(quotas_by_plot_name, problems)`; plots empty -> `({}, [])`.

- [ ] **Step 1: Write the failing tests** in `test_rules.py`:
  - `test_missing_file_loads_defaults` — all defaults from the spec (empty lists, `canon_as_reality True`, `language "English"`).
  - `test_save_writes_schema_key_order_lf_no_bom` — `list(json.loads(text)) == list(SCHEMA_KEYS)`; theme keys `name, description, lore, count, percent`; plot keys `name, description, lore, count, percent, tags`; override keys `pattern, count`; bytes no BOM and no `\r`; trailing newline.
  - `test_load_rejects_corrupt_json_and_bad_types` — invalid JSON, non-object, `replace_shipped: "yes"`, `target_total: -1`, `target_total: "8"`, override blank pattern/negative count, theme duplicate name (case-insensitive)/blank name/blank description/non-string lore/neither amount/both amounts/negative count/percent 0/percent 101/bool count, plot duplicate name/both amounts/blank tag pattern/tags not a list, non-bool `canon_as_reality`, blank `language`, blank list item each raise `RulesError`.
  - `test_unknown_keys_load_and_drop_on_save`.
  - `test_effective_target_precedence_and_glob` — target_total 5, overrides `[{"pattern": "WelcomeFleetCarrier*", "count": 12}, {"pattern": "welcomefleetcarriervip", "count": 99}]` -> `effective_target("WelcomeFleetCarrierVIP") == 12`, `effective_target("FleetCarrierOwnerWelcome") == 5`, matched override pattern `WelcomeFleetCarrier*`.
  - `test_resolve_targets_reports_unresolved_tags` — target_total None/no overrides with tags ("A","B") -> problem pair per tag; overrides for both -> no problems; count 0 resolves to 0.
  - `test_rules_problems_checks_theme_and_plot_rules` — invalid themes/plots produce `(error, fix)` pairs; a valid rules object returns `[]` with tags resolving.
  - `test_theme_balance_counts_percents_largest_remainder_and_errors` — counts `[1,1,1]` total 10 -> quotas `{a:4,b:3,c:3}` (ties declaration order); percents `[60,40]` total 10 -> `{a:6,b:4}`; mixed kinds -> problem; zero weights -> problem; no themes -> problem; total 0 -> zeros.
  - `test_plot_balance_counts_percents_scope_and_errors` — plots count 2 + percent 10 of total 20 -> quotas 2 and 2; tags scope `["WelcomeFleetCarrier*"]` with target_total 0 and override `WelcomeFleetCarrier*` 4 -> quota 3 fits; quota 5 exceeds scope budget -> problem; pattern matching no tag -> problem; sum > total -> problem; empty tags -> all; mixed count/percent allowed; plot count 0 -> 0 allowed.

- [ ] **Step 2: Run tests to verify they fail** — FAIL (`ImportError`).

- [ ] **Step 3: Implement `state/rules.py`** per the pinned behaviour (atomic save pattern copied from `edcsc/state/events_rules.py`; `fnmatch` and `Fraction`; helper validators `_is_int`/`_is_number` rejecting bools; helpers to build problem pairs; `Theme`/`Plot` `to_dict` methods).

- [ ] **Step 4: Run tests to verify they pass** — PASS.

- [ ] **Step 5: Commit** `feat: add fleet carrier chatter rules model with themes and plots`

---

### Task 3: Attribution, master observations and family parser

**Files:**
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/common/attribution.py`
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/validate/checks.py` (Finding, master observations, allowed sets, parser)
- Test: `tests/test_fleet_carrier_chatter/test_attribution.py`, `tests/test_fleet_carrier_chatter/test_parser.py`

**Interfaces:**
- Consumes: `edcfc.state.tags` registry constants.
- Produces in `edcfc.common.attribution`: `ATTRIBUTION_SKILL = "edcopilot-fleet-carrier-chatter"`, `PROMPTED_BY_PREFIX = "<!-- Prompted-By:"`, `AUTHORED_BY_PREFIX = "<!-- Authored-By:"`, `Attribution(prompted_by, model, thinking_level, skill, version)`, `render_attribution(prompted_by, model, thinking_level, version) -> tuple[str, str]`, `parse_attribution(comment_run: Sequence[str]) -> tuple[str, Attribution | None]` (state `"none" | "invalid" | "valid"`).
- Produces in `edcfc.validate.checks`:
  - `Finding(level: str, code: str, message: str)` (frozen dataclass); `CANON_META_TERMS` tuple (same 14 terms as edcsc).
  - `master_event_observations(master_path: Path) -> tuple[dict[str, set[str]], dict[str, set[str]], bool]` — `(tokens_by_tag, voices_by_tag, present)`; missing/unreadable master returns `({}, {}, False)`; reads `utf-8-sig`, normalises line endings; a line starting `@<name>` opens a block only when `<name>` is in `OWNED_TAGS` (any other `@` line closes the current block); blank line closes; skips comment (`<!--`), `UPDATEDB`, `REPLACE`, `img_url=`; voices from `\[<([^>]+)>\]` lowercased; tokens from `<(\$?[A-Za-z][A-Za-z0-9_]*)>` on the line with voice tags stripped; unions every block for a tag.
  - `allowed_event_tokens(tag: str, master_tokens: Mapping[str, set[str]] | None = None) -> set[str]` — lowercased union of `WIKI_EVENT_TOKENS[tag]`, `SNAPSHOT_TOKENS[tag]`, `WIKI_GLOBAL_TOKENS`, `OFFICER_TOKENS`, `master_tokens.get(tag, set())`.
  - `allowed_event_voices(tag: str, master_voices: Mapping[str, set[str]] | None = None) -> set[str]` — lowercased union of `WIKI_EVENT_VOICES[tag]`, `SNAPSHOT_VOICES[tag]`, `OFFICER_VOICES`, `master_voices.get(tag, set())`.
  - Parser: dataclasses `EventsBlock(tag, tag_line, known, attribution_state, attribution, content_lines)` (content_lines = list of `(lineno, text)`, properties `phrase_lines` excluding stripped `REPLACE`, `replace_lines`), `EventsParseResult(blocks, findings)`, `parse_events_file(text: str, *, live: bool = False) -> EventsParseResult`.

Pinned parser behaviour (mirror `edcsc/validate/events_checks.py` parser adapted to the 43 tags):
- Normalise line endings, split lines 1-based, drop trailing empty. Track consecutive `<!--` comment run reset by blank or non-comment line. `@` line: `tag = s[1:].strip()`, `known = tag in OWNED_TAGS`, attribution state via `parse_attribution(comment_run)`, open block. Content line inside a block appends to that block; content line outside any block is family `outside_block` (in live mode quiet). A comment line closes the current block and starts a new comment run.
- Family mode findings: `outside_block`, `tag_unknown` (unknown tag or tag containing `<~>`), `tag_duplicate` (duplicate owned tag), `attribution_missing` (owned block, state `"none"`), `attribution_invalid` (owned block, state `"invalid"`), all with `line <n>` in message. Live mode emits no parser findings.
- Attribution must be the last two lines of the comment run immediately above the tag line (blank line between pair and tag -> no attribution).

- [ ] **Step 1: Write the failing tests**

`test_attribution.py`:
- `test_render_attribution_pair_exact` — `render_attribution("CMDR Example", "opencode/deepseek-v4.1-flash", "high", "3.0.0") == ("<!-- Prompted-By: CMDR Example", "<!-- Authored-By: 🤖 OpenCode (opencode/deepseek-v4.1-flash#high) using edcopilot-fleet-carrier-chatter@3.0.0")`.
- `test_parse_attribution_round_trip` — state `"valid"` with prompted_by/model/thinking_level/skill/version as above.
- `test_parse_attribution_model_containing_hash` — model `"opencode/flash#high"` + thinking `"high"` splits at last `#`.
- `test_parse_attribution_rejects_malformed_pair` — one line, wrong order, missing suffix, different skill (`edcopilot-space-station-chatter`) -> `"invalid"`; non-attribution comment -> `"none"`.

`test_parser.py`:
- `test_allowed_sets_union_wiki_snapshot_global_officers_and_master` — for `FleetCarrierOwnerDockingGranted`: allowed tokens include `$padnum`, `cmdraddress`, `stationnick`, `stationname`, `fcrefuel`, and a master-only token passed in; allowed voices include `fccaptain`, `stationname`, `fcrefuel`; for `WelcomeFleetCarrierSquadron`: tokens include `fcownersquadron`, voices include `fcownercaptain`, `fcbartender`; for `SocialSpaceChatterAdsOwnFCExclusive`: voices include `advoice1`-`advoice6`, `fcrefuel`, not `ship1`; for `SocialSpaceChatterOwnFCExclusive`: voices include `ship1`-`ship3`, `fcbartender`, not `advoice1`.
- `test_parse_simple_family_block` — attribution pair + `@FleetCarrierOwnerWelcome` + line -> one known block, attribution valid, content lines with line numbers.
- `test_parse_splits_blocks_on_at_comment_and_blank` — two blocks separated by blank parse as two; a comment line ends a block.
- `test_parse_family_findings` — `outside_block`, `tag_unknown` for `@Nope` and `@FleetCarrierOwnerWelcome<~>Sys`, `tag_duplicate`, `attribution_missing`, `attribution_invalid`.
- `test_parse_live_mode_is_quiet_about_foreign_blocks` — realistic live mix (header comment, `@RandomShipName`, edcg `@SystemGreeting<~>Sys`, edcph `@Associate:...`+`@Tag`, edcsc attributed `@StationChatterDockingRequest`, then attributed `@FleetCarrierOwnerWelcome`) parses with `live=True` and no findings; known blocks include the fleet-carrier block.
- `test_attribution_must_be_directly_above_tag` — blank line between pair and tag -> state `"none"`/`attribution_missing`.
- `test_master_event_observations_collects_tokens_and_voices` — tmp master with two blocks for `FleetCarrierOwnerWelcome` (voices `[<stationname>]`, `[<fcCaptain>]`, tokens `<cmdrname>` and `<$padNum>`), another owned tag and an unowned tag -> maps contain owned tags only, present True, voices lowercased, `$padnum` token captured; missing path -> `({}, {}, False)`.

- [ ] **Step 2: Run tests to verify they fail** — FAIL (`ImportError`).

- [ ] **Step 3: Implement `common/attribution.py` and the parser/observation half of `validate/checks.py`** (copy/adapt from `edcsc`, changing the skill name and registry imports; token regex supports optional `$`).

- [ ] **Step 4: Run tests to verify they pass** — PASS.

- [ ] **Step 5: Commit** `feat: add fleet carrier chatter attribution, master observations and parser`

---

### Task 4: Validation checks (`validate_events_content`)

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/validate/checks.py`
- Test: `tests/test_fleet_carrier_chatter/test_validate.py`

**Interfaces:**
- Consumes: Task 2 `Rules` / `effective_target`, Task 3 parser/registry/attribution.
- Produces: `validate_events_content(text: str, rules: Rules, *, master_tokens: Mapping[str, set[str]] | None = None, master_voices: Mapping[str, set[str]] | None = None, master_present: bool, live: bool = False) -> list[Finding]`.

Findings and rule details exactly as the spec table, adapted from `edcsc` events validation:
- Order: `master_missing` warning when `not master_present`, parser findings, `rules` problems, per-block findings, `count_tag`, `duplicate`, `banned_word`/`canon_meta`, `ascii`.
- All 43 tags are voice-led: a line must begin with `[<allowed voice>]` (after stripping leading filter markers only to classify `filter_position`; copy the edcsc voice-led helper). A leading filter before the first voice tag yields `filter_position`, not `voice_shape`; a voice-less line yields `voice_shape`; every `[<voice>]` in a line must be an allowed voice. No plain/mixed handling needed but keep message format similar (`line <n>: @<tag>: ...`).
- `voice_name`: whitespace in voice name. `voice_unknown`: error when `master_present`, warning otherwise; case-insensitive. `token_unknown`: token (optional `$` prefix) not in `allowed_event_tokens(tag, master_tokens)`; error when `master_present`, warning otherwise; scanned on text with voice tags stripped and filter chunks removed; case-insensitive.
- `probability_forbidden`: any leading `{...}` prefix on any line (malformed or well-formed) is the error; no tag allows `{N}`.
- `filter_unknown`, `filter_banned` (`allbusiness`), `filter_position`, `filter_missing` (every line of `FORCE_TANNOY_TAGS` must carry `forcetannoy`), using the same regexes as edcsc; known filters from `KNOWN_FILTERS`.
- `replace_unexpected` / `replace_missing` / `replace_position`; `updatedb_forbidden`; `example_wrapper` (`[example]`/`[\example]`); `ascii` (chars outside 0x20-0x7E in content lines only); `duplicate` within a tag; `banned_word` (configured words whole-word case-insensitive on stripped prose); `canon_meta` (when `rules.canon_as_reality`, `CANON_META_TERMS` word-boundary case-insensitive); `count_tag` (family mode: per owned tag required target vs block count/missing/present-for-0; live mode: only present attributed blocks checked).
- Live mode: owned tag block with `attribution_state != "valid"` or `attribution.skill != ATTRIBUTION_SKILL` -> `tag_conflict` and skip its content checks; duplicate attributed blocks for one tag -> `tag_conflict`; unowned blocks ignored; no parser findings; missing owned tags not required.
- Rules problems: `rules_problems(rules, OWNED_TAGS)` findings as `rules` errors.

- [ ] **Step 1: Write the failing tests** (`test_validate.py` with helpers `base_rules(target_total=1)` and `family_text(...)` building attribution pair + `@tag` + lines; use `master_present=True` except master-missing tests):
  - `test_clean_family_passes` (targets with `target_total=0` and overrides for two tags, or target_total=1 for chosen tags? Use rules with overrides for each tag present; blocks generated for each target > 0 and none for target 0).
  - `test_count_tag_missing_present_and_mismatch`
  - `test_replace_codes`
  - `test_voice_led_requires_leading_allowed_voice` (plain line -> `voice_shape`; leading `(forcetannoy)` before voice on OwnFC ads -> `filter_position` not `voice_shape`; unknown voice -> `voice_unknown`; whitespace voice -> `voice_name`)
  - `test_officer_token_usable_as_voice_and_inline` (clean lines with `[<fcRefuel>]` and inline `<fcRefuel>` on several tags; unknown token error/warning)
  - `test_dollar_token_supported` (`<$padNum>` allowed on owner DockingGranted; `$padNum` unknown elsewhere? Actually SNAPSHOT tokens only owner DockingGranted; wiki globals don't include; so test clean there)
  - `test_master_missing_warning_and_degraded_unknowns` (one `master_missing` warning; `token_unknown`/`voice_unknown` become warnings)
  - `test_filters_unknown_banned_missing` (unknown filter error; `(allbusiness)` `filter_banned`; own-FC ads line missing `(forcetannoy)` -> `filter_missing`; present passes)
  - `test_probability_forbidden_everywhere` (`{5}` at start of a voice-led line? line starting `{5}[<fcCaptain>]...` -> `probability_forbidden`; test another tag too)
  - `test_example_wrapper_and_updatedb_forbidden`
  - `test_duplicate_within_tag`
  - `test_banned_word_and_canon_meta`
  - `test_ascii_rejects_non_ascii_content_line`
  - `test_live_mode_reports_tag_conflict_for_foreign_owned_block` (foreign or edcsc attribution on an owned tag -> `tag_conflict`; duplicate attributed blocks -> `tag_conflict`)
  - `test_live_mode_validates_only_attributed_owned_blocks` (edcsc/edcg/edcph/unowned blocks ignored; owned attributed block checked; missing tags not findings)
  - `test_master_observations_extend_allowed_tokens_and_voices`

- [ ] **Step 2: Run tests to verify they fail** — FAIL.

- [ ] **Step 3: Implement `validate_events_content` and helpers in `validate/checks.py`** (copy/adapt from `edcsc/validate/events_checks.py`; keep regex helpers local; use `Finding(level, code, message)`).

- [ ] **Step 4: Run tests to verify they pass** — PASS.

- [ ] **Step 5: Commit** `feat: add fleet carrier chatter validation checks`

---

### Task 5: Writer and content reader

**Files:**
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/write/writer.py`
- Test: `tests/test_fleet_carrier_chatter/test_writer.py`, `tests/test_fleet_carrier_chatter/test_content.py`

**Interfaces:**
- Consumes: `edcfc.state.rules` (`Rules`, `rules_problems`, `OWNED_TAGS` from tags), `edcfc.validate.checks` (`validate_events_content`, `parse_events_file`, `Finding`), `edcfc.common.attribution` (render/parse/skill name).
- Produces:
  - Helpers (adapted from `edcsc/write/writer.py`): `_normalize_provenance(value: dict | None, default_prompted_by: str | None) -> dict` returning `{"prompted_by", "model", "thinking_level"}` normalised (CR/LF -> space, strip, blank -> `unknown`); `_existing_family_text(path: Path) -> str | None`; `_dominant_newline(text: str | None) -> str`; `_atomic_write_bytes(path: Path, data: bytes) -> None`; `refresh_generated_readme(readme_path: Path) -> None` (copies `assets/generated-readme.md` byte-for-byte, creates parent dirs).
  - `EventsPayloadError(Exception)` with `.errors: list[tuple[str, str]]`; `EventsContentError(Exception)` with `.findings: list[Finding]`; `EventsWriteResult(file_path: Path, blocks_written: int, tags: dict[str, int])`; `ReadEventsBlock(tag: str, lines: list[str], provenance: dict | None)`; `EventsContentResult(present: bool, family_path: Path, blocks: list[ReadEventsBlock], tags: dict[str, int])`.
  - `validate_events_payload(payload) -> list[tuple[str, str]]`; `render_events_family(blocks: list[dict], *, replace_shipped: bool, version: str, newline: str = "\n") -> str`; `write_events_content(payload: dict, *, family_path: Path, rules: Rules, master_tokens: Mapping[str, set[str]], master_voices: Mapping[str, set[str]], master_present: bool, default_prompted_by: str | None, version: str) -> EventsWriteResult`; `read_events_content(family_path: Path) -> EventsContentResult`.

Pinned behaviour:
- `validate_events_payload`: payload object with `blocks` list; each block object with non-empty string `tag` in `OWNED_TAGS`, no duplicate tags, non-empty `lines` list of non-empty strings (blank-after-strip and embedded CR/LF rejected; lines starting with `<!--` or `@` rejected), optional per-block `provenance` object (`model`, `thinking_level` non-empty strings; `prompted_by` optional string/null); top-level `provenance` fallback; every block needs effective provenance with non-empty model+thinking_level; unknown keys ignored; errors aggregated as `(error, fix)` pairs.
- `render_events_family`: per block `render_attribution(prompted_by, model, thinking_level, version)` lines, `@<tag>`, `REPLACE` when `replace_shipped`, then stripped lines; blocks separated by one blank line; one trailing newline; `""` for no blocks; uses `newline` for joins.
- `write_events_content`: payload validation errors -> `EventsPayloadError`; `rules_problems(rules, tags=OWNED_TAGS)` -> `EventsPayloadError`; resolve provenance (per-block else top-level via `_normalize_provenance(..., default_prompted_by)`); render with `newline="\n"`, validate via `validate_events_content(..., live=False)`; error findings -> `EventsPayloadError([(f.message, "fix the fleet-carrier content or rules so this finding clears") ...])`; render with existing family file's dominant newline; write atomically UTF-8; no manifest; return `EventsWriteResult` with `blocks_written=len(blocks)` and `tags` phrase counts.
- `read_events_content`: missing file -> `present=False`, empty blocks/tags; decode with `utf-8-sig` via `_existing_family_text`; parse with `parse_events_file(text)`; any parser finding -> raise `EventsContentError(findings)`; blocks = `ReadEventsBlock(tag, [line for _, line in block.phrase_lines], provenance_dict_or_None)` (provenance from valid `Attribution` -> `{"prompted_by", "model", "thinking_level"}`); `tags` counts phrase lines per tag; REPLACE lines excluded from lines.

- [ ] **Step 1: Write the failing tests**

`test_writer.py`:
- `test_validate_events_payload_aggregates_errors` — every invalid shape from the pinned list yields an `(error, fix)` pair; valid payload returns `[]`; unknown keys ignored; embedded newline/comment/`@` line rejected.
- `test_render_events_family_supplement_and_replace` — exact string: attribution pair lines, `@FleetCarrierOwnerWelcome`, lines; blank line between blocks; trailing newline; `replace_shipped=True` inserts `REPLACE` after the tag line; `newline="\r\n"` joins with CRLF.
- `test_write_events_content_writes_family_and_validates` — tmp content root; rules `target_total=0` + override one tag count 1 (valid voice-led line); returns result; file exists UTF-8 no BOM with attribution pair and tag/lines; no manifest file.
- `test_write_events_content_preserves_dominant_newline_and_refuses_on_error` — existing CRLF family stays CRLF; invalid content (count mismatch / unknown token with master present) raises `EventsPayloadError` and leaves file unchanged.
- `test_write_events_content_provenance_fallbacks` — per-block provenance overrides top-level; `prompted_by` falls back to `default_prompted_by` then `unknown`; CR/LF in values become spaces.
- `test_write_events_content_rejects_invalid_rules` — `target_total None` (no overrides) -> `EventsPayloadError` mentioning no effective target.
- `test_refresh_generated_readme_copies_asset_bytes` — copies asset byte-identically, creates directories.

`test_content.py`:
- `test_read_missing_file_is_present_false`.
- `test_read_round_trip_returns_blocks_and_provenance` — write then read returns tag, lines (REPLACE excluded), provenance dict from attribution, tag counts.
- `test_read_attribution_findings_raise_content_error` — missing pair -> `EventsContentError` with `attribution_missing`; pair naming another skill -> `attribution_invalid`.
- `test_read_parse_error_raises_content_error` — unknown tag / outside block -> `EventsContentError` with findings.

- [ ] **Step 2: Run tests to verify they fail** — FAIL.

- [ ] **Step 3: Implement `write/writer.py`** (copy/adapt helpers from `edcsc/write/writer.py` and payload/render/read logic from `edcsc/write/events_writer.py`).

- [ ] **Step 4: Run tests to verify they pass** — PASS.

- [ ] **Step 5: Commit** `feat: add fleet carrier chatter writer and content reader`

---

### Task 6: Surgical push and runtime git

**Files:**
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/write/runtime_git.py`
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/write/writer.py` (add `EventsPushResult` and `push_events_family`)
- Test: `tests/test_fleet_carrier_chatter/test_push.py`

**Interfaces:**
- Consumes: `edcfc.write.runtime_git` (`is_git_repo`, `ensure_clean`, `validate_co_author`, `commit_live_file`, `unstage_live_file`, `PushError`), `edcfc.validate.checks` (`parse_events_file`, `parse_attribution`, `ATTRIBUTION_SKILL`), writer helpers `_atomic_write_bytes`, `_dominant_newline`, `render_attribution`.
- Produces:
  - `runtime_git.py`: copied/adapted from `edcsc/write/runtime_git.py` with `RUNTIME_COMMIT_SUBJECT = "feat: deploy fleet carrier events custom file"` and `commit_live_file(repo_root, live_path, co_author, subject=RUNTIME_COMMIT_SUBJECT)` (same dirty check, co-author validation, stage-only-live-path, restore/unstage behaviour; git via stdlib `subprocess` argument lists).
  - In `writer.py`: `EventsPushResult(file_path: Path, backup_path: Path | None, bytes_written: int, blocks_written: int, commit_hash: str | None = None, unchanged: bool = False, runtime_repo: bool = False)` and `push_events_family(family_path: Path, live_path: Path, backup_dir: Path, *, auto_commit: bool = True, co_author: str | None = None) -> EventsPushResult`.

Pinned behaviour (same contract as `edcsc` station-events push, scoped to this skill):
- Read family bytes/text (`utf-8-sig`), parse family blocks in order; each family block's rendering = its two attribution lines (exactly as in family) + tag line + optional `REPLACE` + phrase lines. Missing family file -> `FileNotFoundError`.
- Read live bytes if present, edit in `\n` space, output with the live file's dominant newline (`_dominant_newline(None)` -> `os.linesep`? Use `os.linesep` as in edcsc for a missing live file). Live block detection and owned region span exactly as edcsc events push: attribution pair directly above the `@Tag` line (last two lines of consecutive comment run when other comments are above), tag line and content lines up to the first blank line, next `@` line, comment line, or EOF. User comment above the pair and loose content lines after a blank are outside the region and preserved verbatim.
- For every owned tag:
  - live has an owned-tag block with valid attribution naming `edcopilot-fleet-carrier-chatter` -> replace its owned region in place with family rendering; if family has no block for that tag (target 0) -> remove its owned region and collapse blank separation at removal site.
  - live has an owned-tag block without this skill's attribution (including an `edcopilot-space-station-chatter` attribution on an owned tag) -> raise `PushError(f"line {n}: @{tag} is owned by this skill but the live block has no edcopilot-fleet-carrier-chatter attribution", "remove or rename the conflicting block by hand (or move it to another tag), then push again")` before any write/backup/commit.
  - live has duplicate attributed blocks for one owned tag -> raise `PushError(f"line {n}: duplicate attributed live block for @{tag} (first at line {first})", "remove one duplicate block by hand, then push again")` before any write/backup/commit.
  - family has an owned tag not present in live -> append rendering at EOF separated by exactly one blank line.
- Every other line (edcsc station-events blocks, edcg `System-Colonization` blocks, edcph `NPC-Phrases` blocks, header, user comments above pair, loose content lines after a blank, user-defined tokens, foreign comments, blank lines outside the owned region) preserved verbatim; dominant newline preserved; UTF-8 without BOM; atomic write.
- If rebuilt bytes equal current live bytes (or original missing and rebuilt empty) -> `EventsPushResult(..., bytes_written=0, unchanged=True, runtime_repo=is_git_repo(live_path.parent), blocks_written=len(family_blocks))`, no write/backup/dirty check/commit.
- Runtime repo (live folder directly contains `.git`): `ensure_clean`; when `auto_commit` validate `co_author`; write atomically; commit via `commit_live_file(repo_root, live_path, co_author, subject=RUNTIME_COMMIT_SUBJECT)`; on `PushError` restore previous bytes (or unlink newly created live file), unstage, re-raise; `auto_commit False` writes with no commit; no timestamped backup. `blocks_written` = family blocks deployed.
- Non-git folder: back up previous non-empty live bytes to `<backup_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` (UTC; same-second collisions `-1`, `-2`, ...); skip missing/0-byte; write atomically.

- [ ] **Step 1: Write the failing tests** (`test_push.py`; fixture builds a family with 2 blocks e.g. `@FleetCarrierOwnerWelcome` and `@SocialSpaceChatterAdsOwnFCExclusive`; live file contains header comments, `@RandomShipName` user token block, an edcg block (`System-Colonization` attribution), an edcsc station-events attributed block for `@StationChatterDockingRequest`, an edcph block (`@Associate:...` + `@Tag`), and an old attributed fleet-carrier block for `@FleetCarrierOwnerWelcome`):
  - `test_push_replaces_attributed_block_and_appends_missing_tag`
  - `test_push_removes_our_block_for_absent_owned_tag` (no double blank lines)
  - `test_push_refuses_foreign_block_on_owned_tag` (no attribution or edcsc attribution on an owned tag -> `PushError`, live bytes unchanged, no backup, no commit)
  - `test_push_refuses_duplicate_attributed_live_blocks`
  - `test_push_leaves_station_events_edcg_and_edcph_blocks_untouched_byte_for_byte`
  - `test_push_unchanged_is_noop`
  - `test_push_noop_does_not_check_dirty_tree`
  - `test_push_git_backed_commits_with_subject_and_trailer` (`feat: deploy fleet carrier events custom file`, `Co-authored-by: ...`, only live file staged, short sha, no backup)
  - `test_push_git_backed_refuses_dirty_tree`
  - `test_push_git_backed_requires_co_author_when_auto_commit`
  - `test_push_git_backed_auto_commit_off_writes_without_commit`
  - `test_push_git_commit_failure_restores_previous_live_and_unstages`
  - `test_push_non_git_backs_up_nonempty_live_and_names_backup` (path pattern + exact previous bytes; missing/0-byte -> `backup_path None`)
  - `test_push_backup_collision_suffix`
  - `test_push_preserves_dominant_newline` (CRLF stays CRLF, LF stays LF)

- [ ] **Step 2: Run tests to verify they fail** — FAIL.

- [ ] **Step 3: Implement `runtime_git.py` and `push_events_family`** (copy/adapt from `edcsc/write/runtime_git.py` and `edcsc/write/events_writer.py`, changing the skill name and commit subject; backup base `EDCoPilot.SpeechExtensions.Custom`).

- [ ] **Step 4: Run tests to verify they pass** — PASS.

- [ ] **Step 5: Commit** `feat: add fleet carrier chatter surgical push`

---

### Task 7: CLI skeleton, `version` and `rules` commands

**Files:**
- Create: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/cli.py`
- Test: `tests/test_fleet_carrier_chatter/test_cli_basic.py`, `tests/test_fleet_carrier_chatter/test_rules_cli.py`

**Interfaces:**
- Consumes: `edcfc.__version__`, `config`, `state.rules` API, `state.tags.OWNED_TAGS`.
- Produces: `build_parser() -> argparse.ArgumentParser` with `prog="edcfc"`, epilog `"Exit codes: 0 success, 1 refused/findings, 2 usage error."`, subcommands `doctor`, `rules`, `status`, `content`, `validate`, `write`, `push`, `version`; `main(argv: list[str] | None = None) -> int`; `rules` group handlers; `command_version(args) -> int`; helper functions in `cli.py` analogous to edcsc (`_diagnose(error, fix) -> int`, `_report_line`, `_warn_line`, `_parse_bool`, `_parse_int`, `_normalize_percent`, `_format_percent`, `_save_rules_or_refuse`, `_read_payload`). `scripts/edcfc.py` launcher now works.

Pinned CLI behaviour:
- `main([])` prints help to stdout and exits 0; `version` prints `3.0.0\n`; parser epilog as above.
- `rules` with no subcommand -> usage error to stderr exit 2 (`edcfc rules: a subcommand is required (...)`).
- `rules show`: defaults when missing (schema order, indent 2); corrupt rules -> `edcfc: <error>` stderr exit 1.
- `rules set <key> <value>`: keys `replace_shipped` (bool, usage 2 on bad bool), `target_total` (int >= 0; negative refusal 1; non-int usage 2), `canon_as_reality` (bool), `language` (non-blank; blank refusal 1); other key usage 2 naming allowed keys; creates file from defaults when missing; atomic save; prints `edcfc: <key> = <json value>`.
- `rules list-set <key> [items...]`: keys `tone`, `banned_words`, `lore_sources`; replace list, no items clears, blank item refusal 1, unknown key usage 2; prints `edcfc: <key> = <json list>`.
- `rules target-add <pattern> <count>`: blank pattern refusal 1, non-int count usage 2, negative refusal 1; appends; prints `edcfc: target override: <pattern> = <count>`.
- `rules target-remove <pattern>`: remove first exact match; unknown refusal 1; prints `edcfc: removed target override: <pattern>`.
- `rules targets`: load rules; resolve targets for `OWNED_TAGS`; if any target/theme/plot problems print aggregated `error:`/`fix:` pairs and exit 1. Clean plan prints, in order:
  - one line per owned tag `edcfc: <tag>: <target> (override: <pattern>` or `default)`;
  - `edcfc: <N> tag(s), <M> phrase(s)` (N = tags with target > 0, M = sum);
  - theme balance: one line per theme in declaration order `edcfc: theme <name>: <quota> phrase(s) (count N)` or `(percent P)`; `edcfc: themed phrases: <sum>/<phrase_total>`;
  - plot balance (only when plots exist): one line per plot `edcfc: plot <name>: <quota> phrase(s) (count N)` or `(percent P)` plus `; tags: <pat1>, <pat2>` when scoped; `edcfc: plotted phrases: <sum>/<phrase_total>`.
- `rules theme-add <name> --description <text> (--count <n> | --percent <p>) [--lore <text>]`: argparse mutually exclusive required amount group (missing/both -> exit 2); blank name/description refusal 1; duplicate name case-insensitive refusal 1 (hint edit/remove); negative count refusal 1; percent must be `0 < p <= 100` after `_normalize_percent` (refusal 1); prints `edcfc: added theme: <name>`.
- `rules theme-edit <name> [--description <text>] [--lore <text>] [--count <n> | --percent <p>]`: at least one option else usage 2; unknown name refusal 1; `--count` sets count and clears percent; `--percent` sets percent and clears count; preserve order; prints `edcfc: updated theme: <name>`.
- `rules theme-remove <name>`: case-insensitive remove; unknown refusal 1; prints `edcfc: removed theme: <name>`.
- `rules plot-add <name> --description <text> (--count <n> | --percent <p>) [--lore <text>] [--tag <pattern>]...`: `--tag` `action="append"` repeatable; blank tag pattern refusal 1; duplicate name refusal 1; amount rules as theme; prints `edcfc: added plot: <name>`.
- `rules plot-edit <name> [--description <text>] [--lore <text>] [--count <n> | --percent <p>] [--tag <pattern>]... [--all-tags]`: at least one option else usage 2; `--all-tags` and `--tag` together usage 2; `--tag` replaces scope; `--all-tags` clears scope; blank pattern refusal 1; unknown name refusal 1; prints `edcfc: updated plot: <name>`.
- `rules plot-remove <name>`: case-insensitive remove; unknown refusal 1; prints `edcfc: removed plot: <name>`.

- [ ] **Step 1: Write the failing tests**

`test_cli_basic.py` mirrors edcsc's: `test_version_prints_3_0_0`, `test_no_command_prints_help_and_exits_0`, `test_parser_epilog_names_exit_codes`.

`test_rules_cli.py` (call `cli.main([...])` with `monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(tmp_path))`, `capsys`):
- `test_rules_show_defaults_and_corrupt_rules`
- `test_rules_set_scalars_and_errors` (including file creation, json value output, blank language)
- `test_rules_set_unknown_key_is_usage_error`
- `test_rules_list_set_replaces_clears_and_refuses_blanks`
- `test_rules_target_add_remove_and_errors`
- `test_rules_targets_prints_table_theme_and_plot_balance` (rules with themes all counts and plots count/percent + scope; assert lines and order, summary, themed phrases, plotted phrases)
- `test_rules_targets_problems_exit_1` (unresolved targets; no themes; mixed theme kinds; plot quota over total/scope)
- `test_rules_theme_add_edit_remove` (count/percent, duplicate, missing/both amount usage 2, --count clears percent, --percent clears count, edit no options usage 2, remove unknown)
- `test_rules_plot_add_edit_remove_and_tag_scope` (repeatable --tag, omitted tags empty, edit --tag replaces, --all-tags clears, --tag with --all-tags usage 2, blank tag refusal, amount rules, remove unknown)
- `test_rules_without_subcommand_is_usage_error_exit_2`

- [ ] **Step 2: Run tests to verify they fail** — FAIL (`ImportError`).

- [ ] **Step 3: Implement `cli.py` parser and rules handlers** (adapt edcsc `_rules`, `_theme_add`, `_theme_edit`, `_theme_remove`, `_targets`, etc. to one rules file; add `_plot_add`, `_plot_edit`, `_plot_remove`; wire `scripts/edcfc.py`).

- [ ] **Step 4: Run tests to verify they pass** — PASS.

- [ ] **Step 5: Commit** `feat: add fleet carrier chatter CLI and rules commands`

---

### Task 8: CLI family commands, status, doctor and end-to-end

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/scripts/edcfc/cli.py` (add `doctor`, `status`, `content`, `validate`, `write`, `push` handlers and parser entries)
- Test: `tests/test_fleet_carrier_chatter/test_cli.py`, `tests/test_fleet_carrier_chatter/test_status.py`, `tests/test_fleet_carrier_chatter/test_doctor.py`, `tests/test_fleet_carrier_chatter/test_end_to_end.py`

**Interfaces:**
- Consumes: Tasks 2-7 APIs plus `edcfc.write.writer` (`EventsContentError`, `EventsPayloadError`, `read_events_content`, `write_events_content`, `push_events_family`, `refresh_generated_readme`), `edcfc.validate.checks` (`master_event_observations`, `validate_events_content`, `parse_events_file`), `edcfc.common.attribution` (`ATTRIBUTION_SKILL`, `render_attribution`), `edcfc.write.runtime_git.is_git_repo`.
- Produces: `doctor`, `status`, `content`, `validate [--live]`, `write --payload <file|->`, `push [--co-author <value>]` handlers; `_status_rules_line(env)`, `_status_generated_line(env)`, `_status_live_line(env)`-style helpers.

Pinned behaviour:
- Every family command loads rules from `config.rules_file_path(env)` and master observations from `config.speech_extensions_master_file_path(env)`.
- `validate [--live]`: target = family file (default) or `speech_extensions_custom_file_path(env)` (`--live`); missing file validates as empty text; decode error -> `Finding("error", "encoding", f"{target} is not valid UTF-8: {exc}")`; corrupt rules -> findings/error on stderr exit 1; findings printed as `f"{level}: {message}"` on stderr; exit 1 if any error else 0.
- `content`: `read_events_content(family_file_path(env))`; print JSON `{"present", "family_path", "blocks": [{"tag", "lines", "provenance"}], "tags"}` indent 2 `ensure_ascii=False`; missing -> `present: false` exit 0; `EventsContentError` findings on stderr exit 1; OS/decode error diagnosed exit 1.
- `write --payload <file|->`: unreadable payload / bad JSON diagnosed exit 1; corrupt rules diagnosed exit 1; `EventsPayloadError` -> each `(error, fix)` pair as `error:`/`fix:` lines on stderr exit 1; calls `write_events_content(..., version=edcfc.__version__)`; then `refresh_generated_readme(config.generated_readme_path(env))`; success prints `edcfc: wrote <N> tag block(s), <M> phrase(s); file: <path>` (M = sum of `tags.values()`).
- `push [--co-author VALUE]`: missing family -> diagnose `generated fleet-carrier family file not found: <path>` / `run edcfc write --payload <file> first...`; unreadable/utf-8 error diagnosed; corrupt rules diagnosed; `validate_events_content(..., live=False)` error findings -> print findings then diagnose `refusing to push: the generated fleet-carrier family file does not validate`; call `push_events_family(family_path, live_path, config.state_dir(env), auto_commit=config.auto_commit(env), co_author=args.co_author)`; `PushError` -> `_diagnose(exc.error, exc.fix)`; output lines:
  - unchanged: `edcfc: live fleet-carrier blocks already up to date (<N> block(s)); no backup or commit`
  - runtime commit: `edcfc: pushed <N> tag block(s); runtime commit: <sha>`
  - auto-commit off: `edcfc: pushed <N> tag block(s); auto-commit disabled: commit the live file in the runtime repository`
  - backup: `edcfc: pushed <N> tag block(s); backup: <path>`
  - no previous live: `edcfc: pushed <N> tag block(s); no previous live content to back up`
- `status` always exits 0 and prints five prose lines:
  - `content root: <path> (source: <source>)`
  - `edcopilot root: <path> (source: <source>)`
  - `rules: not configured (<path>)` | `rules: invalid (<path>): <first problem>` | `rules: configured (<N> tag(s) targeted, <U> override(s), <T> theme(s), <P> plot(s), <supplement|replace>)` (N = owned tags with effective target > 0; U = number of overrides; T/P counts)
  - `generated: missing (<path>)` | `generated: invalid (<path>): <first finding message>` | `generated: <N> tag(s), <M> phrase(s)`
  - `live: missing (<path>)` | `live: in sync with generated (<N> block(s))` | `live: differs from generated` (compare family block renderings against live blocks attributed to this skill; conflicts/extra/missing/different -> differs; corrupt/missing family handled without raising)
- `doctor` checks in order with `OK`/`FAIL`/`WARN` lines and indented `fix:` hints under FAIL:
  - `python` (3.14+; FAIL hint to install Python 3.14+)
  - `content root` writable probe (FAIL hint mention `EDCFC_CONTENT_ROOT` / `EDCG_CONTENT_DEFINITIONS_ROOT`)
  - `edcopilot root` directory (FAIL hint mention `EDCFC_EDCOPILOT_ROOT` / `EDCG_EDCOPILOT_ROOT` / config)
  - `custom files folder` directory (FAIL hint create 'User custom files' under EDCoPilot root or check root)
  - `runtime repo` after custom folder exists: OK with `(git repository; auto-commit on|off)` when git-backed, WARN non-git backups under `<state_dir>/backups`
  - `speech extensions master`: OK present / WARN `not found - <path> (token validation limited to the shipped baseline)`
  - `rules`: WARN `not found - <path>` / `load_rules` `RulesError` -> FAIL with fix hint / OK
  - `generated`: OK present / WARN `not found - <path>`
  - `speech extensions live`: OK present / WARN `not found - <path>`
  - Exit 0 when no FAIL, 1 on any FAIL; bare WARN never moves exit code.

- [ ] **Step 1: Write the failing tests**

`test_cli.py`:
- `test_validate_clean_and_error_exit_codes`
- `test_validate_live_ignores_foreign_content`
- `test_validate_missing_file_treated_as_empty`
- `test_validate_corrupt_rules_exit_1`
- `test_content_json_and_missing`
- `test_write_success_refreshes_readme_and_prints_summary`
- `test_write_invalid_payload_prints_error_fix_pairs_and_writes_nothing`
- `test_write_bad_json_exit_1`
- `test_push_success_prints_output_and_validates_first`
- `test_push_refuses_on_validation_error_before_writing`
- `test_push_unchanged_prints_up_to_date`
- `test_push_usage_error_exit_2_without_output`
- `test_help_mentions_examples`

`test_status.py`:
- `test_status_reports_not_configured_and_missing`
- `test_status_reports_configured_and_counts` (themes/plots counts, replace/supplement)
- `test_status_reports_invalid_rules_and_corrupt_family`
- `test_status_live_in_sync_and_differs`
- `test_status_always_exits_0`

`test_doctor.py`:
- `test_doctor_reports_ok_and_warns_when_absent` (fake content root + EDCoPilot root with User custom files + working master; rules/generated/live missing -> WARN, exit 0)
- `test_doctor_corrupt_rules_fails_with_fix`
- `test_doctor_missing_custom_files_folder_fails`
- `test_doctor_runtime_repo_git_and_non_git_lines` (auto-commit on/off in OK line; non-git WARN)

`test_end_to_end.py`:
- `test_full_authoring_flow_hermetic` — tmp content root + fake EDCoPilot root (master copied fixture with fleet-carrier tags, live file with edcsc/edcg/edcph/user lines); run rules set target_total 0, add override for one tag, add theme count, add plot percent + scope, tone/banned words via CLI; write payload for the targeted tag; `content` returns it; `validate` clean; `push` non-git backs up live and surgically inserts/replaces; `validate --live` clean; `status` reports in sync; rerun `push` unchanged no-op.

- [ ] **Step 2: Run tests to verify they fail** — FAIL.

- [ ] **Step 3: Implement CLI handlers/parser entries** following edcsc patterns (no Space Chatter leftovers; single family).

- [ ] **Step 4: Run tests to verify they pass** — PASS.

- [ ] **Step 5: Commit** `feat: add fleet carrier chatter CLI commands, status and doctor`

---

### Task 9: SKILL.md, references and assets

**Files:**
- Create: `skills/edcopilot-fleet-carrier-chatter/SKILL.md`
- Create: `skills/edcopilot-fleet-carrier-chatter/references/format.md`, `workflow.md`, `interview.md`, `writing-brief.md`, `review.md`, `lore-sources.md`
- Create: `skills/edcopilot-fleet-carrier-chatter/assets/rules-example.json`, `assets/reviewer-prompt.md`
- Test: `tests/test_fleet_carrier_chatter/test_skill_md.py`, `tests/test_fleet_carrier_chatter/test_references.py`, `tests/test_fleet_carrier_chatter/test_assets.py`

**Interfaces:**
- Consumes: the spec's domain format, rules model, validation codes, commands and workflow.
- Produces: agent-facing SKILL.md, six references and two new assets; structural tests pinning the contract.

Content requirements (tests assert these substrings):
- `SKILL.md`: frontmatter `name: edcopilot-fleet-carrier-chatter`; description includes activation keywords lowercased: `fleet carrier`, `carrier chatter`, `fleet carrier events`, `owner`, `vip`, `wingman`, `squadron`, `faction`, `standard`, `speech extension`, `edcopilot`, `elite dangerous`, `fleet-carrier`, `theme`, `plot`, `lore`, `custom`, `update`, `replace`, `review`, `push`; `license: GPL-3.0`; compatibility `Requires Windows (EDCoPilot), Python 3.14+, and git`; `metadata.version: "3.0.0"`. Ten spine `##` sections in order: `Setup`, `Process`, `Resume rule`, `Interview`, `Preview gate`, `Independent review`, `Write and push`, `Commit conventions`, `Human gates`, `References`. Body under 500 lines. Process names inline the commands: `edcfc.py doctor`, `edcfc.py rules show`, `edcfc.py rules set`, `edcfc.py rules list-set`, `edcfc.py rules target-add`, `edcfc.py rules target-remove`, `edcfc.py rules targets`, `edcfc.py rules theme-add`, `edcfc.py rules theme-edit`, `edcfc.py rules theme-remove`, `edcfc.py rules plot-add`, `edcfc.py rules plot-edit`, `edcfc.py rules plot-remove`, `edcfc.py status`, `edcfc.py content`, `edcfc.py validate`, `edcfc.py validate --live`, `edcfc.py write --payload`, `edcfc.py push --co-author`, and references table links all six `.md` references and three assets (`assets/generated-readme.md`, `assets/rules-example.json`, `assets/reviewer-prompt.md`); every documented command must exist in the parser (registration guard analogous to `tests/test_space_chatter/test_skill_md.py`, no invented subcommand passes). Mention relationship tiers, plots/themes/quota balances, 13 officer tokens, surgical push, top-up never-trim, attribution comments, REPLACE global option, preview/review gates, no manifest, out-of-scope families (station events/chatter, system content, canned phrases).
- `references/format.md`: all 43 tag names present grouped owner (9), visitor (30 = 6 moments x 5 tiers), own-FC social (4); tier definitions verbatim (VIP/Wingman/Squadron/Faction/Standard + precedence); all 13 officer tokens listed with roles; allowed token/voice formula (wiki + snapshot + wiki globals + officer globals + master observations; case-insensitive; optional `$` token; voices stripped before token scan); snapshot baseline + master-missing degradation; all-voice-led shape; attribution pair exact line `<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-fleet-carrier-chatter@<version>` and `Prompted-By:` line; REPLACE global; filters (known list, position, `(forcetannoy)` on both own-FC ads tags, `(allbusiness)` banned, `(ignore_if_economy)` optional); no `{N}` anywhere; no `[example]`; no `UPDATEDB`; ASCII 0x20-0x7E; UTF-8 no BOM / `utf-8-sig`; master read-only quiz; canon meta-term list verbatim; every validation code from the spec table verbatim (including `master_missing`, `tag_conflict`, `replace_unexpected`, `attribution_missing`, `count_tag`, `probability_forbidden`, `filter_missing`); links to `workflow.md`, `writing-brief.md`, `lore-sources.md`.
- `references/workflow.md`: env vars (`EDCFC_EDCOPILOT_ROOT`, `EDCG_EDCOPILOT_ROOT`, `EDCFC_CONTENT_ROOT`, `EDCG_CONTENT_DEFINITIONS_ROOT`, `EDCFC_STATE_DIR`, `EDCFC_AUTO_COMMIT`), all paths, rules model (10 keys in order incl. themes five-key and plots six-key with `tags`; defaults; theme single-kind balance; plot quota/scope rules), every command in the CLI table, exit codes, payload shape (`"tag"`, `"lines"`, `"provenance"`), write/push/surgical merge semantics (append, replace in place, remove target-0 block, refuse foreign block, preserve edcsc/edcg/edcph/user lines), runtime commit subject `feat: deploy fleet carrier events custom file`, backups `EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` under `<state_dir>/backups/`, no-op, top-up preconditions and provenance ruling, status/doctor lines, EDCoPilot closed before push/restart after.
- `references/interview.md`: exactly four `## PHASE` headings in order (`PHASE 1: MODE & UPDATE`, `PHASE 2: CONTENT PLAN`, `PHASE 3: VOICE, TONE & LORE RULES`, `PHASE 4: PREVIEW`), one phase at a time, pre-filled from `edcfc.py rules show`/`edcfc.py content`, persist commands, `replace_shipped` question, `target_total`/overrides/`0` excludes, themes (every line belongs to a theme), plots (running storylines/gags; name/description/lore/count or percent/optional `--tag` scope; a line carries at most one plot; plan quotas may cover part of the set), `rules targets` confirmation, tone/banned/lore/canon/language (this skill's own rules file, not shared), preview 1-2 samples per major tag/theme/plot, never invent lore.
- `references/writing-brief.md`: make-sense checklist for fleet-carrier events: line fits its event and tier; owner vs visitor vs own-FC content; relationship-tier register (VIP honoured ally, Wingman wingmate ally, Squadron fellow member with fcOwnerSquadron, Faction same-faction with fcOwnerFaction, Standard polite general visitor no perks); officer characterisation; dialogue reads as an exchange; token substitution fitness; literal prose + documented/global/officer tokens (no master helper library); every line starts with an allowed voice; filters; no probability prefix; no AdVoice misuse (own-FC ads AdVoice2-6 for ads, AdVoice1 announcement-style); canon as reality; banned words; ASCII; no duplicates; plot weaving (a plotted line clearly belongs to its plot, respects tag scope, keeps running gags consistent, does not hijack the event; unplotted lines stay on-theme); theme/plot pacing per quotas; good and bad examples with `Good example` and `Bad example` headings.
- `references/review.md`: independent review loop: fresh-context reviewer (never authoring session), dispatch with `assets/reviewer-prompt.md`, inputs (rules file, `rules targets` output, family file, format/writing-brief/lore-sources references), checklist (mechanical + judgement incl. tier fit, theme balance, plot balance/scope), severities Critical/Important/Minor, verdict `Verdict: PASS`/`Verdict: CHANGES REQUIRED`, fix loop max 3 rounds, fallback when no subagent tool.
- `references/lore-sources.md`: where fleet-carrier lore facts may come from (this skill's rules `lore_sources`/themes/plots; content-repo context; stable canon; never invent named facts) and the no-invented-facts rule; links to siblings.
- `assets/rules-example.json`: valid rules document; `list(data) == SCHEMA_KEYS`; override keys, theme keys, plot keys in schema order; themes all one kind and balance to a target plan; at least one plot with non-empty `tags`; neutral, not first-person; valid under `load_rules` and `rules_problems` with tags resolving (target_total/overrides cover all 43 tags via override pattern? E.g. `target_total: 8`, overrides `[{"pattern": "FleetCarrierOwnerGeneralChatter", "count": 12}]`, themes count balanced, plot percent 10 with tags `["FleetCarrierOwner*"]`).
- `assets/reviewer-prompt.md`: placeholders `<rules-file>`, `<rules-show-output>`, `<rules-targets-output>`, `<generated-file>`, `<format-reference>`, `<writing-brief-reference>`, `<lore-sources-reference>`; finding fields `Severity`, `Tag`, `Line`, `Issue`, `Fix`; severities Critical/Important/Minor; verdict strings `Verdict: PASS` / `Verdict: CHANGES REQUIRED`; checks every tag block; voice-led shape/voices; tier definitions/register; token fitness; near-duplicates; theme balance; plot balance and scope; canon as reality; tone/banned words; no probability prefix; own-FC ads `(forcetannoy)`; ASCII.
- `tests/test_skill_md.py`: mirrors `tests/test_space_chatter/test_skill_md.py` structure: frontmatter parsing, version `"3.0.0"`, description keywords, spine sections order, process commands exist and are documented, references table lists every reference/asset on disk and no missing links, body < 500 lines, registration guard catches invented `rules plot-rename` / `rules theme-rename` commands, identity neutrality across skill folder.
- `tests/test_references.py`: every file has relative links, required contract phrases per reference, tag names all present, officer tokens present, validation codes present.
- `tests/test_assets.py`: required assets exist (`rules-example.json`, `generated-readme.md`, `reviewer-prompt.md`), no identity strings in skill folder, rules example not first-person + schema order + valid, reviewer prompt placeholders/verdicts/fields, generated-readme required current phrases still present.

- [ ] **Step 1: Write failing tests** in the three test modules (missing files/links fail).
- [ ] **Step 2: Run tests to verify they fail** — FAIL.
- [ ] **Step 3: Write SKILL.md, six references and two assets** per the content requirements; keep SKILL.md under 500 lines and neutral (no personal path/identity).
- [ ] **Step 4: Run tests to verify they pass** — `pytest tests/test_fleet_carrier_chatter/test_skill_md.py tests/test_fleet_carrier_chatter/test_references.py tests/test_fleet_carrier_chatter/test_assets.py -q -m "not integration"` PASS.
- [ ] **Step 5: Commit** `docs: add fleet carrier chatter skill docs and assets`

---

### Task 10: Shared template, repo docs, CI, version alignment and full verification

**Files:**
- Modify: `skills/edcopilot-fleet-carrier-chatter/assets/generated-readme.md`, `skills/edcopilot-space-station-chatter/assets/generated-readme.md`, `skills/edcopilot-system-content/assets/generated-readme.md`, `skills/edcopilot-canned-phrases/assets/generated-readme.md` (byte-identical)
- Modify: `tests/test_assets/test_generated_readme.py`, `tests/test_version_alignment.py`
- Modify: `README.md`, `CONTRIBUTING.md`, `docs/backlog.md`, `.github/workflows/ci.yml`

**Interfaces:**
- Consumes: all prior tasks; spec sections "Repo integration".
- Produces: shared template bytes, updated repo docs/CI and aligned version tests; full suite green; `skills-ref validate` clean.

Requirements:
- Shared `generated-readme.md` template (all four files identical): change "all three skills" wording to "all four skills"; context list adds `context/fleet-carrier-events/`; family map row `| EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt (edcfc, fleet carrier events) | EDCoPilot.SpeechExtensions.Custom.txt |`; "The three speech-extension family files" -> "The four speech-extension family files"; deploying section adds `edcfc.py push` (validates `Fleet-Carrier-Events.txt` and surgically reconciles its attributed blocks into the shared live `EDCoPilot.SpeechExtensions.Custom.txt`, same append/replace/remove/preserve semantics, same git-backed commit / non-git backup semantics); manual-copy paragraph mentions fleet-carrier family file blocks too; keep every existing phrase required by `tests/test_assets/test_generated_readme.py` and `tests/test_space_chatter/test_assets.py` (e.g. "no comment lines", "no `replace` line", "comment-free", "copy-pasteable", "provenance", "manifest", "manual copy", "validates", "attribution comments", "git repository", "git history is the rollback", `<state_dir>/backups/`, "edcsc.py push", "context/space-chatter/").
- `tests/test_assets/test_generated_readme.py`: add EDFC scripts path + import `edcfc_refresh`; four identical assets; new required substrings (`Fleet-Carrier-Events.txt`, `edcfc.py push`, `context/fleet-carrier-events/`); idempotence across skills: call `edcfc` write (rules target_total 0 + one override) and/or `edcfc_refresh(readme)` and assert bytes unchanged and other family files untouched; identity check includes new asset path.
- `tests/test_version_alignment.py`: add `"edcopilot-fleet-carrier-chatter"` to `SKILL_NAMES`, add `test_fleet_carrier_chatter_version_strings_are_aligned` importing `edcfc.__version__` and asserting metadata version + `=="3.0.0"` (update `_add_scripts_to_path` to include it automatically via SKILL_NAMES).
- `README.md`: add `### edcopilot-fleet-carrier-chatter` Available skills section (description + use-when bullets: create fleet carrier speech set; themes/plots/lore; visitor tier greetings; remove plots; review/top-up; push into speech extension file), Requirements note updated (edcfc stdlib-only), Usage paragraph, structure tree entry (Fourth skill folder `edcopilot-fleet-carrier-chatter`).
- `CONTRIBUTING.md`: v2 layout shows `context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json`, row `EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt (edcfc, fleet carrier events)`; "The three speech-extension family files" -> four and list new file; keep no hardcoded suite counts.
- `docs/backlog.md`: append a shipped record for the new skill (3.0.0 bundle, spec + plan paths).
- `.github/workflows/ci.yml`: add smoke lines `python skills/edcopilot-fleet-carrier-chatter/scripts/edcfc.py version` and `python skills/edcopilot-fleet-carrier-chatter/scripts/edcfc.py --help`.
- `tests/test_space_chatter/test_assets.py`: if any assertion on generated-readme wording breaks (e.g. "all three"), update only the shared-template wording assertion while keeping all no-comment/space-chatter requirements intact.

- [ ] **Step 1: Write/extend failing tests** — update `test_generated_readme.py`, `test_version_alignment.py`; run them and see them fail against old template/version list.
- [ ] **Step 2: Update the four template files identically and update README/CONTRIBUTING/backlog/CI.**
- [ ] **Step 3: Run targeted tests** — `pytest tests/test_fleet_carrier_chatter tests/test_assets tests/test_space_chatter/test_assets.py tests/test_version_alignment.py -q -m "not integration"` PASS.
- [ ] **Step 4: Full suite + skills-ref + smoke** — full hermetic suite:
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest tests/ -q -m "not integration"` -> all pass (0 failures). Then `"F:/.../.venv/Scripts/skills-ref.exe" validate skills/edcopilot-fleet-carrier-chatter` -> exit 0; `python skills/edcopilot-fleet-carrier-chatter/scripts/edcfc.py version` prints `3.0.0`; `... edcfc.py --help` exit 0.
- [ ] **Step 5: Commit** `docs: document fleet carrier chatter skill and update shared template` (final commit; ensure full suite green before committing).

---

### Task 11: Skill dry-run evaluation (skill-creator) and fix pass

**Files:**
- Create outside repo: temp workspace `C:\Users\Ian\AppData\Local\Temp\opencode\edcopilot-fleet-carrier-chatter-workspace\` with isolated content roots and output directories.
- Modify (if findings): skill files/tests per findings; no workspace artifacts committed.

**Interfaces:**
- Consumes: the finished skill folder, a temp copy of a realistic content root (minimal `edcopilot-customization-generator.toml`, empty generated/context) and a temp EDCoPilot root containing a copied `working/EDCoPilot.SpeechExtensions.txt` master (read-only fixture) and an empty `User custom files` folder; fresh subagents.
- Produces: dry-run prompts (2-3 realistic scenarios: new owner set with themes + plots; visitor-tier-focused set; top-up update), with-skill run outputs in the temp workspace, recorded evaluation notes, and any fixes folded back with green tests.

Steps:
- [ ] **Step 1: Prepare the isolated temp workspace** — copy the master file from `C:\EDCoPilot\working\EDCoPilot.SpeechExtensions.txt` into `<tmp>\edcopilot\working\` (test fixture only, never written by the skill); create `<tmp>\edcopilot\User custom files\`; create one content root per scenario under `<tmp>\content-<n>` with `edcopilot-customization-generator.toml` containing `[roots] edcopilot = "<tmp>/edcopilot"` and `[commander] name = "CMDR Test"`; create a realistic live fixture for at least one scenario (header + user token + edcg/edcsc blocks) to test push preservation in a temp copy only.
- [ ] **Step 2: Define 2-3 realistic prompts and expected behavior** — e.g. (1) "Build a fleet carrier speech set for my carrier 'Infinite Discovery': themes are daily carrier life and visitor traffic, with a running plot about a child who keeps getting lost and another about the repair officer's tools being borrowed by refuelling; 8 lines per tag with 12 for owner general chatter; replace the shipped lines; tone dry and warm." (2) "Make a set focused on visitor greetings across VIP/wingman/squadron/faction/standard tiers with a plot scoped to visitor tags." (3) "Top up the existing set to 10 lines per tag without trimming." Each prompt tells the subagent to read `skills/edcopilot-fleet-carrier-chatter/SKILL.md` (skill path supplied), treat the supplied answers as the human interview answers at each phase, work only in the supplied temp content root, run the skill's commands, and stop before pushing to any real EDCoPilot root (push allowed only into the temp EDCoPilot root for scenario 1 if a live fixture is provided). Save outputs under `<workspace>\iteration-1\<scenario>\outputs\`.
- [ ] **Step 3: Dispatch fresh-context subagent runs** (skill-creator "with-skill" runs) for each scenario, concurrently where independent. Capture timing/tokens if provided; save run notes.
- [ ] **Step 4: Review outputs against expected behavior** — check: skill triggers and is followed; commands run from the content root; doctor/status/content first; rules persisted with `edcfc.py rules ...`; themes and plots both present with quotas; preview gate respected in transcript; write/validate clean; attribution pair names the skill; surgical push preserves foreign lines (scenario 1 temp live file); no real context-repo/EDCoPilot writes; content makes sense (spot-check tier register, officer voices, token fitness, plot presence). Record findings.
- [ ] **Step 5: Fix gaps and re-run affected checks** — apply any skill/reference/code fixes with tests (red/green), rerun the affected dry-run scenario; commit `fix: address fleet carrier chatter dry-run findings` if anything changed; note results in the handoff (not committed to repo unless a doc fix is needed).

---

### Task 12: Whole-branch review, final verification and UAT install

**Files:**
- Modify (UAT install only, outside repo): copy `skills/edcopilot-fleet-carrier-chatter/` to `F:\Users\Ian\Development\EDCoPilot-customization\CMDR-Skyrunner42-EDCoPilot-Customization-Context\.agents\skills\edcopilot-fleet-carrier-chatter\` (uncommitted working-tree change).

Steps:
- [ ] **Step 1: Whole-branch review** — run a fresh-context reviewer on the branch diff against `main` per `requesting-code-review`; fix Critical/Important findings with tests; commit fixes.
- [ ] **Step 2: Final verification** — run full hermetic suite `python -m pytest tests/ -q -m "not integration"` (all pass), `skills-ref.exe validate skills/edcopilot-fleet-carrier-chatter` (exit 0), smoke `edcfc.py version` (`3.0.0`) and `edcfc.py --help`; confirm sibling skill tests unchanged/behaviour preserved; check `git status --short` clean in worktree.
- [ ] **Step 3: Install for UAT** — remove any pre-existing target folder then copy the skill folder byte-for-byte into `<context repo>\.agents\skills\edcopilot-fleet-carrier-chatter\`; do not modify context rules/generated/`skills-lock.json`; do not commit anything in the context repo. Verify `git -C <context repo> status --short` shows only the new untracked `.agents/skills/edcopilot-fleet-carrier-chatter/` path.
- [ ] **Step 4: Hand over for fresh-context UAT** — report branch/worktree path, commit list, test counts, dry-run results, and a suggested fresh-context UAT prompt (e.g. "Create a fleet carrier speech set for my carrier with themes ..., plots ..., 8 lines per tag, replace shipped; take me through the interview and preview"). Do not merge to `main` or push remotes before UAT passes.
