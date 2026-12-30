# EDCoPilot copilot events Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a new self-contained skill, `edcopilot-copilot-events`, that authors, validates, reviews and surgically deploys personality-driven ship-AI event phrases across 333 owned SpeechExtensions tags, with per-personality profiles, filter share plans and a filter/silence report.

**Architecture:** A single-family stdlib-only Python skill (`edcpe`): `common/config.py` (roots/paths/env), `common/attribution.py` (two-line attribution pair naming the skill), `state/tags.py` (pinned 333-tag registry, wiki tokens, filtered master snapshot tokens, globals, filters), `state/profiles.py` (profile discovery/resolution/active pointer), `state/rules.py` (one profile rules JSON with personality, themes, filter plan, targets and balances), `validate/checks.py` (parser, filtered master observation, validation), `validate/filter_report.py` (isolated-dimension setting simulation and warnings), `write/writer.py` (payload validation, render, write, content read, surgical push, backups), `write/runtime_git.py` (runtime-repo git helpers) and `cli.py` (top-level commands with root `--profile`). SpeechExtensions syntax/validation/push logic is copy/adapted from the `edcfc`/`edcsc` sibling modules into this skill's own package; no cross-skill imports.

**Tech Stack:** Python 3.14 stdlib only (`argparse`, `json`, `re`, `pathlib`, `subprocess` for git in push, `fnmatch`, `fractions`), pytest hermetic tests under `tests/test_copilot_events/`, `skills-ref validate`.

**Spec:** `docs/superpowers/specs/2026-12-29-copilot-events-design.md`

## Global Constraints

- Python 3.14+ stdlib only in skill scripts (no third-party imports; `git` via stdlib `subprocess` only in runtime-repo push). Scripts never commit the content repository.
- Skill folder `skills/edcopilot-copilot-events`; launcher `scripts/edcpe.py`; package `edcpe`; env vars `EDCPE_*` with `EDCG_*` fallbacks (`EDCPE_EDCOPILOT_ROOT`, `EDCG_EDCOPILOT_ROOT`, `EDCPE_CONTENT_ROOT`, `EDCG_CONTENT_DEFINITIONS_ROOT`, `EDCPE_STATE_DIR`, `EDCPE_AUTO_COMMIT`) plus `EDCPE_PROFILE` and the root `--profile <slug>` option.
- Version `3.2.0` in SKILL.md `metadata.version`, `edcpe.__version__`, every sibling skill's version strings (`edcg.__version__`, `edcg.content.custom_file.VERSION`, `edcph.__version__`, `edcsc.__version__`, `edcfc.__version__`), and the attribution line `using edcopilot-copilot-events@3.2.0`.
- Exit codes: 0 success, 1 refused/findings, 2 usage error (usage message on stderr, nothing on stdout).
- Owned tags: exactly the 333 tags pinned in Task 2 (209 unique wiki tags + 35 master-only Edie tags + 90 `@Event<SampleName>` tags with `EventFrameShiftDriveCharging` shared). Excluded non-Edie tags (`EDCoPilotPromotionAnnouncement`, `ShipCorpList`, `WelcomeStrongholdCarrierAllied`, `StationDockedControlledByOwnFaction`, `CustomStationFarewell`, `CustomStationLaunchResponse`, `CustomLinerReminder`, the six `SquadronCarrier*`/`SquadonCarrierExitFireZone` tags, `@Associate:` tags, friend/date variants, user-defined token pools) are never owned.
- All owned tags are plain: no `[<voice>]` tags. Only the 21 wiki filters (`KNOWN_FILTERS`) are allowed; filters lead the line; `<STYLE:...>` and `<LAUGH>`/`<SIGH>`/`<BREATH>`/`<CLEARTHROAT>`/`<COUGH>`/`<YAWN>` are `delivery_token_forbidden`; `{N}` probability prefixes and `UPDATEDB` are forbidden; `[example]`/`[\example]` is `example_wrapper`.
- Paths: profiles `context/copilot-events/profiles/<slug>.json`; active pointer `context/copilot-events/active.txt`; family `generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<slug>.txt`; live `<EDCoPilot root>/User custom files/EDCoPilot.SpeechExtensions.Custom.txt`; master (read-only) `<EDCoPilot root>/working/EDCoPilot.SpeechExtensions.txt`; non-git backups `<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt`.
- Profile slug regex `^[a-z0-9](?:[a-z0-9-]{0,46}[a-z0-9])?$` (1-48 lowercase letters, digits and hyphens, no leading or trailing hyphen). Profile resolution: `--profile` flag > `EDCPE_PROFILE` > `active.txt` > the sole profile when exactly one exists; otherwise refuse with `error:`/`fix:`.
- Output UTF-8 without BOM, dominant newline preserved; reads `utf-8-sig`; content lines printable ASCII 0x20-0x7E; attribution comment lines may carry 🤖; writes atomic (temp sibling + `os.replace`); rules JSON LF UTF-8 no BOM in schema order, indent 2.
- Rules schema key order: `label`, `personality`, `tone`, `themes`, `filters`, `target_total`, `target_overrides`, `replace_shipped`, `banned_words`, `lore_sources`, `canon_as_reality`, `language`; default `target_total` 5; `filter` entries `{name, count, percent}`; `theme` entries `{name, description, lore, count, percent}`; `target_overrides` entries `{pattern, count}` (leading `@` stripped).
- No author identity strings (`skyrunner`, `ii-42`, case-insensitive) anywhere in the skill folder. SKILL.md body < 500 lines, eleven-section spine, every reference/asset linked, every relative link resolves.
- Tests hermetic (no network, no real EDCoPilot folders, `tmp_path` only). Run tests with the repo venv interpreter:
  `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest <args> -q -m "not integration"`.
  `skills-ref` is `F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/skills-ref.exe`.
- Every commit ends with the trailer `Co-authored-by: 🤖 OpenCode (opencode/deepseek-v4.1-flash) <noreply@opencode.ai>` (blank line before it; never add twice).
- Sibling skills (edcg, edcph, edcsc, edcfc) behaviour unchanged; the only shared edits are the identical `assets/generated-readme.md` template, version strings and shared tests/docs.

## Review Focus

1. **Profile swap:** pushing profile B when live holds profile A's attributed blocks must replace shared owned tags, remove A-only owned-tag blocks (target 0 in B), and preserve every unowned line (edcg/edcph/edcsc/edcfc/user lines).
2. **Filter quota and silence model:** a line with `(profanity)(innuendo)` counts toward both quotas; `(allbusiness)` is selectable only when All Business is ON and non-allbusiness lines only when OFF; each silence dimension is isolated (other filter dimensions favourable); unplanned filters are rejected.
3. **Tokens:** `<STYLE:...>`, `<LAUGH>`, `<SIGH>`, `<Custom...>` helper tokens and `none` are rejected; master-observed event tokens (`$coreMaterial`, `$parmSignalType`, `$contentlevel`, `$hostCommander`, `$pirateName`, `$waypointsRemaining`) are accepted; a missing master degrades token findings to warnings with one `master_missing`.
4. **`@Event<SampleName>` tags with spaces/hyphens** (`EventDropAtStation - Coriolis`) parse as blocks, validate, match `Event*` target overrides to 0, and push to live.
5. **File bytes and runtime repo:** CRLF/LF dominance and no-BOM preservation on write/push; unchanged push is a no-op; dirty runtime tree, missing/multiline `--co-author` and foreign owned-tag blocks refuse before any write/backup/commit.

---

### Task 1: Skill skeleton, config, attribution and profiles

**Files:**
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/__init__.py`
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/common/__init__.py`, `state/__init__.py`, `validate/__init__.py`, `write/__init__.py` (empty)
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/common/config.py`
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/common/attribution.py`
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/state/profiles.py`
- Test: `tests/test_copilot_events/__init__.py`, `tests/test_copilot_events/conftest.py`, `tests/test_copilot_events/test_config.py`, `tests/test_copilot_events/test_attribution.py`, `tests/test_copilot_events/test_profiles.py`

**Interfaces:**
- Consumes: nothing.
- Produces in `edcpe.common.config`:
  - Constants: `SKILL_NAME = "edcopilot-copilot-events"`; `EDCOPILOT_ROOT_ENV_NAMES = ("EDCPE_EDCOPILOT_ROOT", "EDCG_EDCOPILOT_ROOT")`; `DEFAULT_EDCOPILOT_ROOT = Path("C:/EDCoPilot")`; `CONTENT_ROOT_ENV_NAMES = ("EDCPE_CONTENT_ROOT", "EDCG_CONTENT_DEFINITIONS_ROOT")`; `PROFILE_ENV_NAME = "EDCPE_PROFILE"`; `CONFIG_FILE_NAME = "edcopilot-customization-generator.toml"`; `CUSTOM_FILES_DIR_NAME = "User custom files"`; `CONTEXT_DIR_FRAGMENT = "context/copilot-events"`; `PROFILES_DIR_NAME = "profiles"`; `ACTIVE_FILE_NAME = "active.txt"`; `GENERATED_DIR_NAME = "generated"`; `DESTINATION_DIR_NAME = "EdCoPilot.SpeechExtensions.Custom"`; `FAMILY_FILE_PREFIX = "Copilot-Events"`; `SPEECH_EXTENSIONS_LIVE_FILE_NAME = "EDCoPilot.SpeechExtensions.Custom.txt"`; `SPEECH_EXTENSIONS_MASTER_FILE_NAME = "EDCoPilot.SpeechExtensions.txt"`; `AUTO_COMMIT_ENV_NAME = "EDCPE_AUTO_COMMIT"`; `PROFILE_SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,46}[a-z0-9])?\Z")`.
  - Functions: `env_value(env, name) -> str | None`; `content_root(env) -> Path`; `content_root_source(env) -> str`; `config_file_path(env) -> Path`; `edcopilot_root(env) -> Path`; `edcopilot_root_source(env) -> str`; `custom_files_dir(env) -> Path`; `state_dir(env) -> Path`; `auto_commit(env) -> bool`; `profiles_dir_path(env) -> Path`; `active_profile_path(env) -> Path`; `profile_rules_path(env, slug: str) -> Path`; `family_file_path(env, slug: str) -> Path`; `generated_readme_path(env) -> Path`; `speech_extensions_custom_file_path(env) -> Path`; `speech_extensions_master_file_path(env) -> Path`; `commander_name(env) -> str | None`; `probe_writable(directory: Path) -> None`; `profile_flag_value(env) -> str | None` (EDCPE_PROFILE trimmed; empty -> None); `class ContentRootError(Exception)`.
  - Copy/adapt `edcfc/common/config.py` (drop journal names; rename env prefix; replace `RULES_FILE_NAME`/`FAMILY_FILE_NAME` with the profile-parameterised path functions; keep `_load_config`, `_configured_edcopilot_root`, `commander_name`, probe logic; probe prefix `.edcpe_probe_`).
- Produces in `edcpe.common.attribution`: copy `edcfc/common/attribution.py` with `ATTRIBUTION_SKILL = "edcopilot-copilot-events"`; same `Attribution`, `render_attribution(prompted_by, model, thinking_level, version) -> tuple[str, str]`, `parse_attribution(comment_run) -> tuple[str, Attribution | None]` (`"none" | "invalid" | "valid"`).
- Produces in `edcpe.state.profiles`:
  - `class ProfileError(Exception)` with `.message` and `.fix` attributes.
  - `validate_slug(slug: str) -> str` — strip surrounding whitespace, require `PROFILE_SLUG_RE.fullmatch`; raise `ProfileError(f"invalid profile slug {slug!r}", "use lowercase letters, digits and hyphens, e.g. grumpy-sailor")` otherwise; return the stripped slug.
  - `list_profiles(env) -> list[str]` — sorted stems of `*.json` files directly in `profiles_dir_path(env)` whose stem is a valid slug; `[]` when directory absent.
  - `read_active_profile(env) -> str | None` — first line of `active_profile_path(env)` stripped; missing/blank `-> None`; invalid slug raises `ProfileError("corrupt active profile pointer <path>: ...", "fix the file or run: edcpe.py profile use <slug>")`.
  - `write_active_profile(env, slug: str) -> Path` — validate slug; atomic UTF-8 no-BOM LF write of `<slug>\n`; create parent; return path.
  - `resolve_profile(env, flag: str | None = None) -> str` — precedence: non-blank `flag` > non-blank `EDCPE_PROFILE` > `read_active_profile` > the sole profile when `len(list_profiles(env)) == 1`; else raise `ProfileError("no active profile", "create one with: edcpe.py profile new <slug>, or pass --profile <slug>")`. Validate the chosen slug; if no profile file exists for it raise `ProfileError(f"profile {slug!r} does not exist", f"create it with: edcpe.py profile new {slug}")`; return the slug.
  - `new_profile(env, slug: str, label: str | None = None) -> Path` — validate slug; refuse existing (`ProfileError(f"profile {slug!r} already exists", "choose another slug or edit it with: edcpe.py --profile <slug> rules ...")`); build `default_rules()` from `edcpe.state.rules`, set `label` when `label` is non-blank; `save_rules(profile_rules_path(env, slug), rules)`; if `read_active_profile(env) is None` call `write_active_profile(env, slug)`; return the path.
  - `use_profile(env, slug: str) -> None` — validate slug; refuse missing profile file (`ProfileError(f"profile {slug!r} does not exist", f"create it with: edcpe.py profile new {slug}")`); `write_active_profile`.
  - `label_for(slug: str, rules) -> str` — `rules.label.strip()` when non-empty else `slug`.
  - `edcpe/__init__.py` exports `__version__ = "3.2.0"`.
- Test fixture `conftest.py`: insert `skills/edcopilot-copilot-events/scripts` on `sys.path`; `clean_env` monkeypatches cwd to `tmp_path` and deletes `EDCPE_EDCOPILOT_ROOT`, `EDCPE_CONTENT_ROOT`, `EDCPE_STATE_DIR`, `EDCPE_AUTO_COMMIT`, `EDCPE_PROFILE`, `EDCG_EDCOPILOT_ROOT`, `EDCG_CONTENT_DEFINITIONS_ROOT`.

- [ ] **Step 1: Write the failing tests**

`tests/test_copilot_events/test_config.py` pins: content root precedence (`EDCPE_CONTENT_ROOT` > `EDCG_CONTENT_DEFINITIONS_ROOT` > cwd, empty value unset); edcopilot root precedence (`EDCPE_EDCOPILOT_ROOT` > `EDCG_EDCOPILOT_ROOT` > content config `[roots].edcopilot` > `C:/EDCoPilot`, with source strings); `state_dir` default `<edcopilot root>/User custom files` and `EDCPE_STATE_DIR` override; `auto_commit` true default and false for `false`/`0`/`no`/`off` (case-insensitive, whitespace); paths `profiles_dir_path`, `active_profile_path`, `profile_rules_path("x")`, `family_file_path("x")` = `<root>/generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-x.txt`, `generated_readme_path`, `speech_extensions_custom_file_path`, `speech_extensions_master_file_path`; `commander_name` from `[commander].name`; `profile_flag_value` trims and treats empty as None; `probe_writable` raises `ContentRootError` on a missing/unwritable directory and succeeds in `tmp_path`.

`tests/test_copilot_events/test_attribution.py` pins: `render_attribution("CMDR Test", "provider/model", "high", "3.2.0")` returns the two exact lines with `using edcopilot-copilot-events@3.2.0`; parse round-trips including a model id containing `#` (split at last `#`); no attribution lines -> `("none", None)`; wrong skill / missing Prompted-By / bad identity -> `("invalid", None)`.

`tests/test_copilot_events/test_profiles.py` pins: slug validation accepts `a`, `grumpy-sailor`, `a1-b2`, rejects `Bad`, `a_b`, `-a`, `a-`, `""`, 49-char slug; `list_profiles` sorted, ignores non-json and invalid stems; `read_active_profile` missing/blank None, corrupt invalid slug raises; `write_active_profile` writes `<slug>\n` LF no BOM; `resolve_profile` precedence flag > env > active > sole profile, refuses with `ProfileError` when none/multiple without pointer and when the selected slug is missing; `new_profile` writes default rules JSON (label from `--label`), refuses existing, sets active only when no active pointer; `use_profile` writes active pointer and refuses missing; `label_for` falls back to slug.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest tests/test_copilot_events/ -q -m "not integration"`
Expected: FAIL (`ModuleNotFoundError: edcpe` / missing attributes).

- [ ] **Step 3: Implement the modules**

Create the package files and `config.py`, `attribution.py`, `profiles.py` as specified. `profiles.py` imports `default_rules`, `save_rules` from `edcpe.state.rules`; to keep Task 1 independently green, Task 1 creates `state/rules.py` with the full `Rules` dataclass (all 12 schema fields, defaults including `target_total=5`), `SCHEMA_KEYS`, `load_rules`, `format_rules_json` and `save_rules`; Task 3 adds the semantic validation, balances, `effective_target`/`matched_override`, `rules_problems` and `resolve_*` functions. `new_profile` and `use_profile` tests then pass in Task 1.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/python.exe" -m pytest tests/test_copilot_events/ -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/scripts/edcpe tests/test_copilot_events
git commit -m "feat(edcpe): add copilot-events skeleton, config, attribution and profiles"
```

### Task 2: Pinned 333-tag registry

**Files:**
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/state/tags.py`
- Test: `tests/test_copilot_events/test_tags.py`

**Interfaces:**
- Consumes: nothing.
- Produces in `edcpe.state.tags`:
  - `OWNED_TAGS: tuple[str, ...]` (333 tags in canonical order: wiki groups first, then master-only tags, then the 89 new `Event*` sample tags).
  - `EVENT_GROUPS: dict[str, str]` (tag -> group label; 25 labels including `User Sample Events`, `Ship Control Events`, `Misc Master-only Events`, `In-game Event Events`).
  - `EVENT_SHAPES: dict[str, str]` = `{tag: "plain" for tag in OWNED_TAGS}`.
  - `WIKI_EVENT_TOKENS: dict[str, tuple[str, ...]]` (per-tag wiki tokens, including gender tokens on the five scan tags).
  - `SNAPSHOT_TOKENS: dict[str, tuple[str, ...]]` (filtered 2026-12-29 master-observed tokens; no delivery/emote/helper/dummy tokens).
  - `WIKI_GLOBAL_TOKENS: frozenset[str]` (31 tokens from the wiki tokens page, including `fcCaptain`, the 13 fleet-carrier crew tokens and `shipAIName`).
  - `KNOWN_FILTERS: frozenset[str]` (the 21 wiki filters).
  - `DELIVERY_TOKENS: frozenset[str]` = `{"BREATH", "CLEARTHROAT", "COUGH", "LAUGH", "SIGH", "YAWN"}`.
  - `EVENT_SAMPLE_TAGS: tuple[str, ...]` (all 90 `Event<SampleName>` names, including `EventFrameShiftDriveCharging`).

Pin the literals exactly as generated below (the block replaces everything from `# owned=333` to the end of Task 2 Step 3):

```python
# owned=333 wiki=209 master_only=35 event_new=89
OWNED_TAGS = (
    'DefaultCommanderAddress',
    'AdditionalCommanderAddressMale',
    'AdditionalCommanderAddressFemale',
    'AdditionalCommanderAddressNonGender',
    'ConfirmedCommander',
    'BadSelectionNumber',
    'TimePenaltyAdded',
    'CoPilotStarting',
    'AllSystemsReady',
    'AfterAllSystemsOperational',
    'RestartingUI',
    'BeenAwayAwhile',
    'StartingFactionCheck',
    'TradeMarketHasChanged',
    'TradeMaximisingProfit',
    'TradeAllCommoditiesOK',
    'CantBuyMineralFromStations',
    'SystemIsOneJumpAway',
    'RemainingLightYearsInRoute',
    'RemainingJumpsInRoute',
    'JumpingToNewSystem',
    'AnnounceTargetSystemReached',
    'WhiteDwarfSupercharge',
    'NeutronSupercharge',
    'BadSRVHull',
    'BadShipHull',
    'ParkedShipUnderAttack',
    'HelpParkedShip',
    'FSSTerraformableDiscovered',
    'FSSTerraformableAlreadyDiscovered',
    'FSSTerraformableDiscoveredMilestone',
    'FSSEarthlikeWorldDiscovered',
    'FSSEarthlikeAlreadyDiscovered',
    'FSSLandableWithAtmo',
    'FSSLandableAtmoAlreadyDiscovered',
    'FSSLandableAtmoAlreadyDiscovered_Short',
    'FSSLandableAtmoAlreadyDiscovered_PopulatedSystem',
    'FSSLandableAtmoAlreadyDiscovered_PopulatedSystem_Short',
    'FSSSignalCountAnnouncement',
    'R2RAllDoneInSystem',
    'HighGradeEmissionsCandidate',
    'SystemDiscovery',
    'ReachedHomeSystem',
    'ApproachingBody',
    'ApproachingBodyDetails',
    'ExtremeHighGravityAlert',
    'HighGravityAlert',
    'NthTouchDown',
    'FriendOnline',
    'FriendOffline',
    'FriendRequest',
    'WingInviteReceived',
    'MiningFoundCores',
    'MiningCoreFoundFirstAttempt',
    'MiningCoreFoundAfterFewTries',
    'MiningCoreFinallyFound',
    'MiningCoresFoundXInRow',
    'MiningCoreDetected',
    'DisplayingHotspotSearchResults',
    'NoHotspotsDetectedFromSearch',
    'MiningProspectorReport',
    'MiningProspectorAlsoUnflaggedMinerals',
    'MiningProspectorUnflaggedMinerals',
    'MiningScannedDepletedAsteroid',
    'MiningNoCoresDetected',
    'MiningNoCoresDetectedExtraComment',
    'HighValueCoreHotspotsDetected',
    'AcceptedMiningMission',
    'ExoNonCanonnSpecies',
    'ExoNonCanonnSpeciesNoEDMC',
    'ExoNonCanonnSpeciesNoEDMCValueNotAnnounced',
    'ExoNonCanonnSpeciesValuePreviouslyAnnounced',
    'ExoFirstScanOfSpeciesOnNewBody',
    'ExoNewCodexEntryWithValue',
    'ExoNewCodexEntryWithValueNewBody',
    'ExoFirstSampleCollected',
    'ExoSecondSampleCollected',
    'ExoThirdSampleCompleted',
    'ExoRemainingScansOnThisBody',
    'ExoRemainingUnknownScansOnThisBody',
    'ExoRemainingKnownAndUnknownScansOnThisBody',
    'ExoAllBodyScansCompleted',
    'ExoUnableToCheckBiologicals',
    'ExoNoBodiesOfInterest',
    'ExoNoRemainingBodiesOfInterest',
    'ExoOneBodyMeetsThreshold',
    'ExoOneBodyMeetsThresholdHasFiltered',
    'ExoMultiBodiesOneBest',
    'ExoMultiBodiesMultiBest',
    'ExoSignalsDetectedSixOrLess',
    'ExoSignalsDetectedSevenOrMore',
    'ExoUnconfirmedOneBody',
    'ExoUnconfirmedManyBodies',
    'ExoAtSuitableDistance',
    'ExoFindClosestUnscannedSpeciesClosestSample',
    'SoldExoSample',
    'ExoCommentOnBio-ConchaLabiata',
    'ExoCommentOnBio-OsseusPumice',
    'ExoCommentOnBio-FungoidaStabitis',
    'ExoCommentOnBio-TussockIgnis',
    'ExoCommentOnBio-FonticuluaDigitos',
    'ExoAdditionalCodexLocation',
    'ExoAdditionalCodexValue',
    'ExoAdditionalCodexValueFirstFoot',
    'ExoAdditionalCodexUnknownValueFirstFoot',
    'ExoPartialScanCompletedDistanceNotKnown',
    'ThargoidSystemWarning',
    'ThargoidStillSystemWarning',
    'ThargoidInterdictionDuringJumpFirst',
    'ThargoidInterdictionDuringJumpRepeat',
    'ThargoidInterdictionFirst',
    'ThargoidInterdictionRepeat',
    'ThargoidStateDescription',
    'ThargoidStateClear',
    'InterceptorKill',
    'TitanAttackProgress',
    'TitanMeltdownImminent',
    'TitanDestroyed',
    'UnableToCheckThargoidSystemStatus',
    'VeryLowFuelWarning',
    'LowFuelWarning',
    'Synthesis_Repair',
    'Synthesis_Fuel',
    'Synthesis_Ammo',
    'Synthesis_FSD',
    'Synthesis_LifeSupport',
    'Synthesis_Limpet',
    'Synthesis_HeatSink',
    'Synthesis_Chaff',
    'CrewReminder_Docking',
    'CrewReminder_DockingNag',
    'CrewReminder_Undocking',
    'FighterStillOutThere',
    'LimpetReminder_Docking',
    'LimpetReminder_DockingNag',
    'LimpetReminder_Undocking',
    'LimpetAndCrewReminder_Docking',
    'LimpetAndCrewReminder_DockingNag',
    'LimpetAndCrewReminder_Undocking',
    'LimpetNag_1',
    'LimpetNag_2',
    'LimpetNag_3',
    'LimpetNag_4',
    'LimpetNag_5',
    'LimpetNag_6',
    'LimpetNag_7',
    'LimpetNag_8',
    'OneMoreLimpetNeeded',
    'QtyMoreLimpetsNeeded',
    'TooManyLimpets',
    'ToldOffForIncurringBounty',
    'InformedAboutIncurringBounty',
    'WantedInSystem',
    'HostileInSystem',
    'IllegalCargoInSystem',
    'WarrantInSystem',
    'MurderedWeddingBarge',
    'MurderedFuneralShip',
    'MurderedOnFoot',
    'MurderedFromShip',
    'MurderedFromSRV',
    'MurderedNthTimeToday',
    'OnFootMurder',
    'OnFootKillBond',
    'DockingCancelledRepeatedly',
    'AutomatedDocking',
    'LandingPadDirection',
    'FacilitySystemReminder',
    'FacilitySystemCommodityReminder',
    'ExternalLandingPadAnnounce',
    'StarportPostPadComment',
    'DiedInShipOrSRV-InitialComment',
    'DiedInShip-FollowUpOrdinalComment',
    'DiedInSRV-FollowUpComment',
    'DiedOnFoot-InitialComment',
    'DiedOnFoot-FollowUpOrdinalComment',
    'PirateScanDetectedSingle',
    'PirateScanDetectedMultiple',
    'PirateScanDetected4OrMore',
    'ScannedPilotWeHaveKilledBefore',
    'ScannedPilotHasPreviouslyKilledUs',
    'ScannedPilotWeHaveKilledBeforeAndHasPreviouslyKilledUs',
    'ScannedWantedPilotComment',
    'InsultsForMaleNPC',
    'InsultsForFemaleNPC',
    'InsultsForNonGenderNPC',
    'InsultAdjectives',
    'WeaponSpecificAggressionComment',
    'OwnShipScanned',
    'HateFerDeLances',
    'SmokeMeAClipper',
    'KillTheType10',
    'EnemyStronghold',
    'PledgedStronghold',
    'PowerComment_AislingDuval',
    'PowerComment_ArchonDelaine',
    'PowerComment_A.Lavigny-Duval',
    'PowerSalute_A.Lavigny-Duval',
    'PowerSalute_AislingDuval',
    'PowerSalute_ArchonDelaine',
    'PowerSalute_JeromeArcher',
    'PowerSaluteFeleciaWinters',
    'PowerSalute_ZeminaTorval',
    'PowerSalute_LiYong-Rui',
    'PowerSalute_PranavAntal',
    'PowerSalute_DentonPatreus',
    'PowerSalute_EdmondMahon',
    'PowerSalute_NakatoKaine',
    'PowerSalute_YuriGrom',
    'CustomCoPilotStandBy',
    'WhiteDwarfWarning',
    'EventFrameShiftDriveCharging',
    'EventFrameShiftDriveCooldownComplete',
    'CustomWarning1',
    'CustomWarning2',
    'CustomScanNotification',
    'CustomScanAction',
    'CustomScanDetected',
    'CustomScanDetected2',
    'BoardShipFromSRV',
    'BoardShipFromNomad',
    'JoinedTelepresenceSession',
    'LeftTelepresenceSession',
    'CrewmateLeftTelepresenceSession',
    'ConfirmScanForBios',
    'RecalledShipTouchedDown',
    'cc-initial',
    'cc-nogo',
    'cc-nowwhat',
    'CourseCancelled',
    'CustomDislikesMurderComment',
    'CustomAlreadyDiscoveredProfanity',
    'CustomGuidanceComputerLocked',
    'CustomInterceptorKillsPost',
    'CustomStronghold',
    'BookmarkedMissionSystem',
    'Crime_stationTamperingMinor',
    'RemainingNeutronWaypointsAndJumpsInRoute',
    'FSSTerraformable_AlsoLandableWithAtmo',
    'FSSTerraformableLandable_AlreadyDiscoveredComment',
    'ExoThirdSampleCompletedMultiSample',
    'ExoPartialScanCompletedDistanceNotKnownMultiSample',
    'ExoNonCannonSpecies',
    'ExoNonCannonSpeciesNoEDMC',
    'EventBattleStations',
    'EventBattleStationsStandDown',
    'EventBoardSRVFromOnFoot',
    'EventBoardTaxi',
    'EventCargoScanned',
    'EventCargoScannedHaveStolenCargo',
    'EventCarrierJumpComplete',
    'EventDiedInShipOrVehicle',
    'EventDiedOnFoot',
    'EventDisembarkShipOnFoot',
    'EventDisembarkSRV',
    'EventDisembarkTaxi',
    'EventDocked',
    'EventDockingDenied',
    'EventDockingGranted',
    'EventDockingRequested',
    'EventDockSRV',
    'EventDropAtStation - Asteroid Base',
    'EventDropAtStation - Coriolis',
    'EventDropAtStation - Ocellus',
    'EventDropAtStation - Odyssey Settlement',
    'EventDropAtStation - Orbis',
    'EventDropAtStation - Other',
    'EventDropAtStation - Platform',
    'EventDropAtStation - Surface Outpost',
    'EventDropAtStation - Surface Port',
    'EventEjectCargo',
    'EventFighterDestroyed',
    'EventFighterRebuilt',
    'EventFrameShiftDriveChargeCancelled',
    'EventFSDCooldownComplete',
    'EventHostile',
    'EventHullDamage_now_greaterorequal_40_percent',
    'EventHullDamage_now_less_than_40_percent',
    'EventIllegalCargo',
    'EventInterdiction',
    'EventInterdictionByThargoid',
    'EventKilledByCommander',
    'EventKilledByNPC',
    'EventKilledByWing',
    'EventKilledOnFoot',
    'EventLandingGearDown',
    'EventLandingGearUp',
    'EventLaunchFighter',
    'EventLaunchLimpet',
    'EventLaunchSRV',
    'EventLiftOff',
    'EventLowFuel',
    'EventMassLocked',
    'EventMassLockExitted',
    'EventOdyMatIrrelevant',
    'EventOdyMatRelevant',
    'EventOverheating',
    'EventPirateScan',
    'EventPoliceArrived',
    'EventPoliceArrivedHaveStolenCargo',
    'EventPoliceArrivedWanted',
    'EventPoliceAttack',
    'EventPoliceScannedAllClear',
    'EventRadioBeeps',
    'EventScoopingFuel',
    'EventSelfDestructed',
    'EventShieldsOffline',
    'EventShieldsOnline',
    'EventShipThemeSongs',
    'EventStartJump',
    'EventSwappedShips',
    'EventTakenStolenCargo',
    'EventTimeTrialAltitude',
    'EventTimeTrialEnd',
    'EventTimeTrialInPosition',
    'EventTimeTrialInPositionBoardShip',
    'EventTimeTrialInPositionBoardSLF',
    'EventTimeTrialInPositionBoardSRV',
    'EventTimeTrialInPositionDisembark',
    'EventTimeTrialInPositionDock',
    'EventTimeTrialInPositionEnableShields',
    'EventTimeTrialInPositionLandShip',
    'EventTimeTrialInPositionPutOnHandbrake',
    'EventTimeTrialLastLeg',
    'EventTimeTrialNextWayPoint',
    'EventTimeTrialPenalty',
    'EventTimeTrialPersonalBest',
    'EventTimeTrialPipFault',
    'EventTimeTrialStart',
    'EventTimeTrialTopOfLeaderBoard',
    'EventTouchdown',
    'EventUSSDrop',
    'EventWanted',
)

EVENT_GROUPS = {
    'DefaultCommanderAddress': 'General and Startup Events',
    'AdditionalCommanderAddressMale': 'General and Startup Events',
    'AdditionalCommanderAddressFemale': 'General and Startup Events',
    'AdditionalCommanderAddressNonGender': 'General and Startup Events',
    'ConfirmedCommander': 'General and Startup Events',
    'BadSelectionNumber': 'General and Startup Events',
    'TimePenaltyAdded': 'General and Startup Events',
    'CoPilotStarting': 'Startup & Shutdown Events',
    'AllSystemsReady': 'Startup & Shutdown Events',
    'AfterAllSystemsOperational': 'Startup & Shutdown Events',
    'RestartingUI': 'Startup & Shutdown Events',
    'BeenAwayAwhile': 'Startup & Shutdown Events',
    'StartingFactionCheck': 'Startup & Shutdown Events',
    'TradeMarketHasChanged': 'Trade & Market Events',
    'TradeMaximisingProfit': 'Trade & Market Events',
    'TradeAllCommoditiesOK': 'Trade & Market Events',
    'CantBuyMineralFromStations': 'Trade & Market Events',
    'SystemIsOneJumpAway': 'Route & Plotting Events',
    'RemainingLightYearsInRoute': 'Route & Plotting Events',
    'RemainingJumpsInRoute': 'Route & Plotting Events',
    'JumpingToNewSystem': 'Route & Plotting Events',
    'AnnounceTargetSystemReached': 'Route & Plotting Events',
    'WhiteDwarfSupercharge': 'Supercharging Events',
    'NeutronSupercharge': 'Supercharging Events',
    'BadSRVHull': 'Damage & Hull Warnings',
    'BadShipHull': 'Damage & Hull Warnings',
    'ParkedShipUnderAttack': 'Damage & Hull Warnings',
    'HelpParkedShip': 'Damage & Hull Warnings',
    'FSSTerraformableDiscovered': 'Exploration Events',
    'FSSTerraformableAlreadyDiscovered': 'Exploration Events',
    'FSSTerraformableDiscoveredMilestone': 'Exploration Events',
    'FSSEarthlikeWorldDiscovered': 'Exploration Events',
    'FSSEarthlikeAlreadyDiscovered': 'Exploration Events',
    'FSSLandableWithAtmo': 'Exploration Events',
    'FSSLandableAtmoAlreadyDiscovered': 'Exploration Events',
    'FSSLandableAtmoAlreadyDiscovered_Short': 'Exploration Events',
    'FSSLandableAtmoAlreadyDiscovered_PopulatedSystem': 'Exploration Events',
    'FSSLandableAtmoAlreadyDiscovered_PopulatedSystem_Short': 'Exploration Events',
    'FSSSignalCountAnnouncement': 'Exploration Events',
    'R2RAllDoneInSystem': 'Exploration Events',
    'HighGradeEmissionsCandidate': 'System Info Events',
    'SystemDiscovery': 'System Info Events',
    'ReachedHomeSystem': 'System Info Events',
    'ApproachingBody': 'Body events',
    'ApproachingBodyDetails': 'Body events',
    'ExtremeHighGravityAlert': 'Body events',
    'HighGravityAlert': 'Body events',
    'NthTouchDown': 'Body events',
    'FriendOnline': 'Friends & Social Events',
    'FriendOffline': 'Friends & Social Events',
    'FriendRequest': 'Friends & Social Events',
    'WingInviteReceived': 'Friends & Social Events',
    'MiningFoundCores': 'Mining Events',
    'MiningCoreFoundFirstAttempt': 'Mining Events',
    'MiningCoreFoundAfterFewTries': 'Mining Events',
    'MiningCoreFinallyFound': 'Mining Events',
    'MiningCoresFoundXInRow': 'Mining Events',
    'MiningCoreDetected': 'Mining Events',
    'DisplayingHotspotSearchResults': 'Mining Events',
    'NoHotspotsDetectedFromSearch': 'Mining Events',
    'MiningProspectorReport': 'Mining Events',
    'MiningProspectorAlsoUnflaggedMinerals': 'Mining Events',
    'MiningProspectorUnflaggedMinerals': 'Mining Events',
    'MiningScannedDepletedAsteroid': 'Mining Events',
    'MiningNoCoresDetected': 'Mining Events',
    'MiningNoCoresDetectedExtraComment': 'Mining Events',
    'HighValueCoreHotspotsDetected': 'Mining Events',
    'AcceptedMiningMission': 'Mining Events',
    'ExoNonCanonnSpecies': 'Exo-Biology & Species Scans',
    'ExoNonCanonnSpeciesNoEDMC': 'Exo-Biology & Species Scans',
    'ExoNonCanonnSpeciesNoEDMCValueNotAnnounced': 'Exo-Biology & Species Scans',
    'ExoNonCanonnSpeciesValuePreviouslyAnnounced': 'Exo-Biology & Species Scans',
    'ExoFirstScanOfSpeciesOnNewBody': 'Exo-Biology & Species Scans',
    'ExoNewCodexEntryWithValue': 'Exo-Biology & Species Scans',
    'ExoNewCodexEntryWithValueNewBody': 'Exo-Biology & Species Scans',
    'ExoFirstSampleCollected': 'Exo-Biology & Species Scans',
    'ExoSecondSampleCollected': 'Exo-Biology & Species Scans',
    'ExoThirdSampleCompleted': 'Exo-Biology & Species Scans',
    'ExoRemainingScansOnThisBody': 'Exo-Biology & Species Scans',
    'ExoRemainingUnknownScansOnThisBody': 'Exo-Biology & Species Scans',
    'ExoRemainingKnownAndUnknownScansOnThisBody': 'Exo-Biology & Species Scans',
    'ExoAllBodyScansCompleted': 'Exo-Biology & Species Scans',
    'ExoUnableToCheckBiologicals': 'Exo-Biology & Species Scans',
    'ExoNoBodiesOfInterest': 'Exo-Biology & Species Scans',
    'ExoNoRemainingBodiesOfInterest': 'Exo-Biology & Species Scans',
    'ExoOneBodyMeetsThreshold': 'Exo-Biology & Species Scans',
    'ExoOneBodyMeetsThresholdHasFiltered': 'Exo-Biology & Species Scans',
    'ExoMultiBodiesOneBest': 'Exo-Biology & Species Scans',
    'ExoMultiBodiesMultiBest': 'Exo-Biology & Species Scans',
    'ExoSignalsDetectedSixOrLess': 'Exo-Biology & Species Scans',
    'ExoSignalsDetectedSevenOrMore': 'Exo-Biology & Species Scans',
    'ExoUnconfirmedOneBody': 'Exo-Biology & Species Scans',
    'ExoUnconfirmedManyBodies': 'Exo-Biology & Species Scans',
    'ExoAtSuitableDistance': 'Exo-Biology & Species Scans',
    'ExoFindClosestUnscannedSpeciesClosestSample': 'Exo-Biology & Species Scans',
    'SoldExoSample': 'Exo-Biology & Species Scans',
    'ExoCommentOnBio-ConchaLabiata': 'Exo-Biology & Species Scans',
    'ExoCommentOnBio-OsseusPumice': 'Exo-Biology & Species Scans',
    'ExoCommentOnBio-FungoidaStabitis': 'Exo-Biology & Species Scans',
    'ExoCommentOnBio-TussockIgnis': 'Exo-Biology & Species Scans',
    'ExoCommentOnBio-FonticuluaDigitos': 'Exo-Biology & Species Scans',
    'ExoAdditionalCodexLocation': 'Exo-Biology & Species Scans',
    'ExoAdditionalCodexValue': 'Exo-Biology & Species Scans',
    'ExoAdditionalCodexValueFirstFoot': 'Exo-Biology & Species Scans',
    'ExoAdditionalCodexUnknownValueFirstFoot': 'Exo-Biology & Species Scans',
    'ExoPartialScanCompletedDistanceNotKnown': 'Exo-Biology & Species Scans',
    'ThargoidSystemWarning': 'Thargoid Events',
    'ThargoidStillSystemWarning': 'Thargoid Events',
    'ThargoidInterdictionDuringJumpFirst': 'Thargoid Events',
    'ThargoidInterdictionDuringJumpRepeat': 'Thargoid Events',
    'ThargoidInterdictionFirst': 'Thargoid Events',
    'ThargoidInterdictionRepeat': 'Thargoid Events',
    'ThargoidStateDescription': 'Thargoid Events',
    'ThargoidStateClear': 'Thargoid Events',
    'InterceptorKill': 'Thargoid Events',
    'TitanAttackProgress': 'Thargoid Events',
    'TitanMeltdownImminent': 'Thargoid Events',
    'TitanDestroyed': 'Thargoid Events',
    'UnableToCheckThargoidSystemStatus': 'Thargoid Events',
    'VeryLowFuelWarning': 'Fuel and Synthesis Events',
    'LowFuelWarning': 'Fuel and Synthesis Events',
    'Synthesis_Repair': 'Fuel and Synthesis Events',
    'Synthesis_Fuel': 'Fuel and Synthesis Events',
    'Synthesis_Ammo': 'Fuel and Synthesis Events',
    'Synthesis_FSD': 'Fuel and Synthesis Events',
    'Synthesis_LifeSupport': 'Fuel and Synthesis Events',
    'Synthesis_Limpet': 'Fuel and Synthesis Events',
    'Synthesis_HeatSink': 'Fuel and Synthesis Events',
    'Synthesis_Chaff': 'Fuel and Synthesis Events',
    'CrewReminder_Docking': 'Reminder Events',
    'CrewReminder_DockingNag': 'Reminder Events',
    'CrewReminder_Undocking': 'Reminder Events',
    'FighterStillOutThere': 'Reminder Events',
    'LimpetReminder_Docking': 'Reminder Events',
    'LimpetReminder_DockingNag': 'Reminder Events',
    'LimpetReminder_Undocking': 'Reminder Events',
    'LimpetAndCrewReminder_Docking': 'Reminder Events',
    'LimpetAndCrewReminder_DockingNag': 'Reminder Events',
    'LimpetAndCrewReminder_Undocking': 'Reminder Events',
    'LimpetNag_1': 'Reminder Events',
    'LimpetNag_2': 'Reminder Events',
    'LimpetNag_3': 'Reminder Events',
    'LimpetNag_4': 'Reminder Events',
    'LimpetNag_5': 'Reminder Events',
    'LimpetNag_6': 'Reminder Events',
    'LimpetNag_7': 'Reminder Events',
    'LimpetNag_8': 'Reminder Events',
    'OneMoreLimpetNeeded': 'Reminder Events',
    'QtyMoreLimpetsNeeded': 'Reminder Events',
    'TooManyLimpets': 'Reminder Events',
    'ToldOffForIncurringBounty': 'Bounty & Crime Events',
    'InformedAboutIncurringBounty': 'Bounty & Crime Events',
    'WantedInSystem': 'Bounty & Crime Events',
    'HostileInSystem': 'Bounty & Crime Events',
    'IllegalCargoInSystem': 'Bounty & Crime Events',
    'WarrantInSystem': 'Bounty & Crime Events',
    'MurderedWeddingBarge': 'Bounty & Crime Events',
    'MurderedFuneralShip': 'Bounty & Crime Events',
    'MurderedOnFoot': 'Bounty & Crime Events',
    'MurderedFromShip': 'Bounty & Crime Events',
    'MurderedFromSRV': 'Bounty & Crime Events',
    'MurderedNthTimeToday': 'Bounty & Crime Events',
    'OnFootMurder': 'On-Foot Combat',
    'OnFootKillBond': 'On-Foot Combat',
    'DockingCancelledRepeatedly': 'Docking & Starport Events',
    'AutomatedDocking': 'Docking & Starport Events',
    'LandingPadDirection': 'Docking & Starport Events',
    'FacilitySystemReminder': 'Docking & Starport Events',
    'FacilitySystemCommodityReminder': 'Docking & Starport Events',
    'ExternalLandingPadAnnounce': 'Docking & Starport Events',
    'StarportPostPadComment': 'Docking & Starport Events',
    'DiedInShipOrSRV-InitialComment': 'Death Events',
    'DiedInShip-FollowUpOrdinalComment': 'Death Events',
    'DiedInSRV-FollowUpComment': 'Death Events',
    'DiedOnFoot-InitialComment': 'Death Events',
    'DiedOnFoot-FollowUpOrdinalComment': 'Death Events',
    'PirateScanDetectedSingle': 'Combat & Pilot Scans',
    'PirateScanDetectedMultiple': 'Combat & Pilot Scans',
    'PirateScanDetected4OrMore': 'Combat & Pilot Scans',
    'ScannedPilotWeHaveKilledBefore': 'Combat & Pilot Scans',
    'ScannedPilotHasPreviouslyKilledUs': 'Combat & Pilot Scans',
    'ScannedPilotWeHaveKilledBeforeAndHasPreviouslyKilledUs': 'Combat & Pilot Scans',
    'ScannedWantedPilotComment': 'Combat & Pilot Scans',
    'InsultsForMaleNPC': 'Combat & Pilot Scans',
    'InsultsForFemaleNPC': 'Combat & Pilot Scans',
    'InsultsForNonGenderNPC': 'Combat & Pilot Scans',
    'InsultAdjectives': 'Combat & Pilot Scans',
    'WeaponSpecificAggressionComment': 'Combat & Pilot Scans',
    'OwnShipScanned': 'Combat & Pilot Scans',
    'HateFerDeLances': 'Combat & Pilot Scans',
    'SmokeMeAClipper': 'Combat & Pilot Scans',
    'KillTheType10': 'Combat & Pilot Scans',
    'EnemyStronghold': 'Powerplay Events',
    'PledgedStronghold': 'Powerplay Events',
    'PowerComment_AislingDuval': 'Powerplay Events',
    'PowerComment_ArchonDelaine': 'Powerplay Events',
    'PowerComment_A.Lavigny-Duval': 'Powerplay Events',
    'PowerSalute_A.Lavigny-Duval': 'Powerplay Events',
    'PowerSalute_AislingDuval': 'Powerplay Events',
    'PowerSalute_ArchonDelaine': 'Powerplay Events',
    'PowerSalute_JeromeArcher': 'Powerplay Events',
    'PowerSaluteFeleciaWinters': 'Powerplay Events',
    'PowerSalute_ZeminaTorval': 'Powerplay Events',
    'PowerSalute_LiYong-Rui': 'Powerplay Events',
    'PowerSalute_PranavAntal': 'Powerplay Events',
    'PowerSalute_DentonPatreus': 'Powerplay Events',
    'PowerSalute_EdmondMahon': 'Powerplay Events',
    'PowerSalute_NakatoKaine': 'Powerplay Events',
    'PowerSalute_YuriGrom': 'Powerplay Events',
    'CustomCoPilotStandBy': 'Startup & Shutdown Events',
    'WhiteDwarfWarning': 'Supercharging Events',
    'EventFrameShiftDriveCharging': 'In-game Event Events',
    'EventFrameShiftDriveCooldownComplete': 'In-game Event Events',
    'CustomWarning1': 'Combat & Pilot Scans',
    'CustomWarning2': 'Combat & Pilot Scans',
    'CustomScanNotification': 'Combat & Pilot Scans',
    'CustomScanAction': 'Combat & Pilot Scans',
    'CustomScanDetected': 'Combat & Pilot Scans',
    'CustomScanDetected2': 'Combat & Pilot Scans',
    'BoardShipFromSRV': 'Ship Control Events',
    'BoardShipFromNomad': 'Ship Control Events',
    'JoinedTelepresenceSession': 'Ship Control Events',
    'LeftTelepresenceSession': 'Ship Control Events',
    'CrewmateLeftTelepresenceSession': 'Ship Control Events',
    'ConfirmScanForBios': 'Ship Control Events',
    'RecalledShipTouchedDown': 'Ship Control Events',
    'cc-initial': 'Misc Master-only Events',
    'cc-nogo': 'Misc Master-only Events',
    'cc-nowwhat': 'Misc Master-only Events',
    'CourseCancelled': 'Misc Master-only Events',
    'CustomDislikesMurderComment': 'Misc Master-only Events',
    'CustomAlreadyDiscoveredProfanity': 'Misc Master-only Events',
    'CustomGuidanceComputerLocked': 'Misc Master-only Events',
    'CustomInterceptorKillsPost': 'Misc Master-only Events',
    'CustomStronghold': 'Misc Master-only Events',
    'BookmarkedMissionSystem': 'Misc Master-only Events',
    'Crime_stationTamperingMinor': 'Misc Master-only Events',
    'RemainingNeutronWaypointsAndJumpsInRoute': 'Misc Master-only Events',
    'FSSTerraformable_AlsoLandableWithAtmo': 'Misc Master-only Events',
    'FSSTerraformableLandable_AlreadyDiscoveredComment': 'Misc Master-only Events',
    'ExoThirdSampleCompletedMultiSample': 'Misc Master-only Events',
    'ExoPartialScanCompletedDistanceNotKnownMultiSample': 'Misc Master-only Events',
    'ExoNonCannonSpecies': 'Misc Master-only Events',
    'ExoNonCannonSpeciesNoEDMC': 'Misc Master-only Events',
    'EventBattleStations': 'User Sample Events',
    'EventBattleStationsStandDown': 'User Sample Events',
    'EventBoardSRVFromOnFoot': 'User Sample Events',
    'EventBoardTaxi': 'User Sample Events',
    'EventCargoScanned': 'User Sample Events',
    'EventCargoScannedHaveStolenCargo': 'User Sample Events',
    'EventCarrierJumpComplete': 'User Sample Events',
    'EventDiedInShipOrVehicle': 'User Sample Events',
    'EventDiedOnFoot': 'User Sample Events',
    'EventDisembarkShipOnFoot': 'User Sample Events',
    'EventDisembarkSRV': 'User Sample Events',
    'EventDisembarkTaxi': 'User Sample Events',
    'EventDocked': 'User Sample Events',
    'EventDockingDenied': 'User Sample Events',
    'EventDockingGranted': 'User Sample Events',
    'EventDockingRequested': 'User Sample Events',
    'EventDockSRV': 'User Sample Events',
    'EventDropAtStation - Asteroid Base': 'User Sample Events',
    'EventDropAtStation - Coriolis': 'User Sample Events',
    'EventDropAtStation - Ocellus': 'User Sample Events',
    'EventDropAtStation - Odyssey Settlement': 'User Sample Events',
    'EventDropAtStation - Orbis': 'User Sample Events',
    'EventDropAtStation - Other': 'User Sample Events',
    'EventDropAtStation - Platform': 'User Sample Events',
    'EventDropAtStation - Surface Outpost': 'User Sample Events',
    'EventDropAtStation - Surface Port': 'User Sample Events',
    'EventEjectCargo': 'User Sample Events',
    'EventFighterDestroyed': 'User Sample Events',
    'EventFighterRebuilt': 'User Sample Events',
    'EventFrameShiftDriveChargeCancelled': 'User Sample Events',
    'EventFSDCooldownComplete': 'User Sample Events',
    'EventHostile': 'User Sample Events',
    'EventHullDamage_now_greaterorequal_40_percent': 'User Sample Events',
    'EventHullDamage_now_less_than_40_percent': 'User Sample Events',
    'EventIllegalCargo': 'User Sample Events',
    'EventInterdiction': 'User Sample Events',
    'EventInterdictionByThargoid': 'User Sample Events',
    'EventKilledByCommander': 'User Sample Events',
    'EventKilledByNPC': 'User Sample Events',
    'EventKilledByWing': 'User Sample Events',
    'EventKilledOnFoot': 'User Sample Events',
    'EventLandingGearDown': 'User Sample Events',
    'EventLandingGearUp': 'User Sample Events',
    'EventLaunchFighter': 'User Sample Events',
    'EventLaunchLimpet': 'User Sample Events',
    'EventLaunchSRV': 'User Sample Events',
    'EventLiftOff': 'User Sample Events',
    'EventLowFuel': 'User Sample Events',
    'EventMassLocked': 'User Sample Events',
    'EventMassLockExitted': 'User Sample Events',
    'EventOdyMatIrrelevant': 'User Sample Events',
    'EventOdyMatRelevant': 'User Sample Events',
    'EventOverheating': 'User Sample Events',
    'EventPirateScan': 'User Sample Events',
    'EventPoliceArrived': 'User Sample Events',
    'EventPoliceArrivedHaveStolenCargo': 'User Sample Events',
    'EventPoliceArrivedWanted': 'User Sample Events',
    'EventPoliceAttack': 'User Sample Events',
    'EventPoliceScannedAllClear': 'User Sample Events',
    'EventRadioBeeps': 'User Sample Events',
    'EventScoopingFuel': 'User Sample Events',
    'EventSelfDestructed': 'User Sample Events',
    'EventShieldsOffline': 'User Sample Events',
    'EventShieldsOnline': 'User Sample Events',
    'EventShipThemeSongs': 'User Sample Events',
    'EventStartJump': 'User Sample Events',
    'EventSwappedShips': 'User Sample Events',
    'EventTakenStolenCargo': 'User Sample Events',
    'EventTimeTrialAltitude': 'User Sample Events',
    'EventTimeTrialEnd': 'User Sample Events',
    'EventTimeTrialInPosition': 'User Sample Events',
    'EventTimeTrialInPositionBoardShip': 'User Sample Events',
    'EventTimeTrialInPositionBoardSLF': 'User Sample Events',
    'EventTimeTrialInPositionBoardSRV': 'User Sample Events',
    'EventTimeTrialInPositionDisembark': 'User Sample Events',
    'EventTimeTrialInPositionDock': 'User Sample Events',
    'EventTimeTrialInPositionEnableShields': 'User Sample Events',
    'EventTimeTrialInPositionLandShip': 'User Sample Events',
    'EventTimeTrialInPositionPutOnHandbrake': 'User Sample Events',
    'EventTimeTrialLastLeg': 'User Sample Events',
    'EventTimeTrialNextWayPoint': 'User Sample Events',
    'EventTimeTrialPenalty': 'User Sample Events',
    'EventTimeTrialPersonalBest': 'User Sample Events',
    'EventTimeTrialPipFault': 'User Sample Events',
    'EventTimeTrialStart': 'User Sample Events',
    'EventTimeTrialTopOfLeaderBoard': 'User Sample Events',
    'EventTouchdown': 'User Sample Events',
    'EventUSSDrop': 'User Sample Events',
    'EventWanted': 'User Sample Events',
}

WIKI_EVENT_TOKENS = {
    'BadSelectionNumber': ('item',),
    'TimePenaltyAdded': ('$second', '$penaltyType'),
    'CoPilotStarting': ('shipAIName', '$greeting'),
    'CantBuyMineralFromStations': ('$commodityName',),
    'RemainingLightYearsInRoute': ('$lightyears', '$targetSystem'),
    'RemainingJumpsInRoute': ('$jumpsremaining',),
    'JumpingToNewSystem': ('$targetSystem',),
    'ParkedShipUnderAttack': ('$health',),
    'FSSTerraformableDiscovered': ('$bodyShort', '$nth'),
    'FSSTerraformableAlreadyDiscovered': ('$bodyShort',),
    'FSSTerraformableDiscoveredMilestone': ('$bodyShort', '$nth'),
    'FSSEarthlikeWorldDiscovered': ('$bodyShort', '$nth'),
    'FSSEarthlikeAlreadyDiscovered': ('$bodyShort',),
    'FSSLandableWithAtmo': ('$bodyShort',),
    'FSSLandableAtmoAlreadyDiscovered': ('$bodyShort',),
    'FSSLandableAtmoAlreadyDiscovered_Short': ('$bodyShort',),
    'FSSLandableAtmoAlreadyDiscovered_PopulatedSystem': ('$bodyShort',),
    'FSSLandableAtmoAlreadyDiscovered_PopulatedSystem_Short': ('$bodyShort',),
    'FSSSignalCountAnnouncement': ('$signal_count_string', '$bodyShort'),
    'HighGradeEmissionsCandidate': ('$emissionTypes',),
    'ApproachingBody': ('bodyName',),
    'ApproachingBodyDetails': ('an', 'bodyType', 'gravity', 'surfaceTemp'),
    'ExtremeHighGravityAlert': ('gravity',),
    'NthTouchDown': ('$nth',),
    'FriendOnline': ('friendName',),
    'FriendOffline': ('friendName',),
    'FriendRequest': ('friendName',),
    'WingInviteReceived': ('invitingCommander',),
    'MiningCoreFoundFirstAttempt': ('coreMaterial',),
    'MiningCoreFoundAfterFewTries': ('coreMaterial',),
    'MiningCoreFinallyFound': ('coreMaterial',),
    'MiningCoresFoundXInRow': ('coreMaterial', 'successfulCores'),
    'MiningCoreDetected': ('coreMaterial',),
    'DisplayingHotspotSearchResults': ('parmSignalType',),
    'NoHotspotsDetectedFromSearch': ('parmSignalType',),
    'MiningProspectorReport': ('materialPercentages',),
    'MiningProspectorAlsoUnflaggedMinerals': ('alsoHighUnflaggedMineralPercent', 'alsoHighUnflaggedMineral'),
    'MiningProspectorUnflaggedMinerals': ('alsoHighUnflaggedMineralPercent', 'alsoHighUnflaggedMineral'),
    'HighValueCoreHotspotsDetected': ('$bodyName',),
    'AcceptedMiningMission': ('$cargoType',),
    'ExoNonCanonnSpecies': ('$speciesName', '$scanValue'),
    'ExoNonCanonnSpeciesNoEDMC': ('$speciesName', '$scanValue'),
    'ExoNonCanonnSpeciesNoEDMCValueNotAnnounced': ('$speciesName',),
    'ExoNonCanonnSpeciesValuePreviouslyAnnounced': ('$speciesName',),
    'ExoFirstScanOfSpeciesOnNewBody': ('$speciesName',),
    'ExoNewCodexEntryWithValue': ('$speciesName', '$scanValue'),
    'ExoNewCodexEntryWithValueNewBody': ('$speciesName', '$scanValue'),
    'ExoFirstSampleCollected': ('$speciesRange', '$speciesName'),
    'ExoSecondSampleCollected': ('$speciesRange', '$speciesName'),
    'ExoRemainingScansOnThisBody': ('$speciesCount',),
    'ExoRemainingUnknownScansOnThisBody': ('$unknownSpeciesCount',),
    'ExoRemainingKnownAndUnknownScansOnThisBody': ('$speciesCount', '$unknownSpeciesCount'),
    'ExoOneBodyMeetsThreshold': ('$bodyInterested', '$bodyValueFiltered', '$bodySpeciesCountFiltered', '$bodySpeciesCount'),
    'ExoOneBodyMeetsThresholdHasFiltered': ('$bodyInterested', '$bodyValueFiltered', '$bodySpeciesCountFiltered', '$bodySpeciesCount', '$bodyValue'),
    'ExoMultiBodiesOneBest': ('$bodyInterestedCount', '$bodyBest', '$bodyValueFiltered', '$bodySpeciesCountFiltered'),
    'ExoMultiBodiesMultiBest': ('$bodyInterestedCount', '$bodyBest', '$bodyValueFiltered', '$bodySpeciesCountFiltered'),
    'ExoSignalsDetectedSixOrLess': ('$genusNum', '$genusString'),
    'ExoSignalsDetectedSevenOrMore': ('$genusNum',),
    'ExoUnconfirmedOneBody': ('$bodyName',),
    'ExoUnconfirmedManyBodies': ('$bodyCount',),
    'ExoFindClosestUnscannedSpeciesClosestSample': ('$closestSpecies', '$closestDistance'),
    'ExoAdditionalCodexLocation': ('$speciesName',),
    'ExoAdditionalCodexValue': ('$scanValue',),
    'ExoAdditionalCodexValueFirstFoot': ('$scanValue',),
    'ThargoidStateDescription': ('thargoidSystem', 'an', 'thargoidLevel', 'thargoidProgress'),
    'ThargoidStateClear': ('thargoidSystem',),
    'InterceptorKill': ('$num', '$tharg', 'sm'),
    'TitanAttackProgress': ('titanName', 'heartsRemaining', 'heartProgress'),
    'TitanMeltdownImminent': ('titanName',),
    'TitanDestroyed': ('titanName',),
    'VeryLowFuelWarning': ('fuelLevels',),
    'LowFuelWarning': ('fuelLevels',),
    'QtyMoreLimpetsNeeded': ('$minBuy',),
    'ToldOffForIncurringBounty': ('$bountyType', '$bounty', '$crime'),
    'InformedAboutIncurringBounty': ('$bountyType', '$bounty', '$crime'),
    'MurderedWeddingBarge': ('$murderCount', '$pilotName'),
    'MurderedFuneralShip': ('$murderCount', '$pilotName'),
    'MurderedOnFoot': ('$murderCount', '$pilotName'),
    'MurderedFromShip': ('$murderCount', '$pilotName'),
    'MurderedFromSRV': ('$murderCount', '$pilotName'),
    'MurderedNthTimeToday': ('$murderCount', '$pilotName', '$nth'),
    'OnFootMurder': ('$pilotName', '$bountyIncurred', '$murderCount', 'commanderName'),
    'OnFootKillBond': ('killCountNth', 'killCount'),
    'AutomatedDocking': ('landingPad',),
    'LandingPadDirection': ('landingPad', 'padPos'),
    'FacilitySystemReminder': ('$facilityType', '$facilityStation'),
    'FacilitySystemCommodityReminder': ('$facilityStation', '$tradeType', '$commodity', '$facilityType'),
    'ExternalLandingPadAnnounce': ('landingPad',),
    'DiedInShip-FollowUpOrdinalComment': ('$nth',),
    'DiedOnFoot-FollowUpOrdinalComment': ('$nth',),
    'PirateScanDetectedSingle': ('pirateName', 'myshipname'),
    'PirateScanDetectedMultiple': ('pirateNameList',),
    'PirateScanDetected4OrMore': ('pirateNameList',),
    'ScannedPilotWeHaveKilledBefore': ('n', 'gf', 'gfi', 'gfh', 'gp', 'go', 'gfpast', 'g', 'glike', 'gneed'),
    'ScannedPilotHasPreviouslyKilledUs': ('gf', 'gfi', 'gfh', 'gp', 'go', 'gfpast', 'g', 'glike', 'gneed'),
    'ScannedPilotWeHaveKilledBeforeAndHasPreviouslyKilledUs': ('n', 'gf', 'gfi', 'gfh', 'gp', 'go', 'gfpast', 'g', 'glike', 'gneed'),
    'ScannedWantedPilotComment': ('an', 'insult', 'gf', 'gfi', 'gfh', 'gp', 'go', 'gfpast', 'g', 'glike', 'gneed'),
    'WeaponSpecificAggressionComment': ('weaponType', 'gf', 'gfi', 'gfh', 'gp', 'go', 'gfpast', 'g', 'glike', 'gneed'),
    'EnemyStronghold': ('an', '$power'),
    'PledgedStronghold': ('$powerSalute',),
}

SNAPSHOT_TOKENS = {
    'BadSelectionNumber': ('Commander', 'item'),
    'TimePenaltyAdded': ('$penaltyType', '$second', 'Commander'),
    'CoPilotStarting': ('$greeting', 'Commander', 'shipAIName'),
    'AfterAllSystemsOperational': ('Commander',),
    'BeenAwayAwhile': ('Commander',),
    'StartingFactionCheck': ('Commander',),
    'TradeMaximisingProfit': ('Commander',),
    'TradeAllCommoditiesOK': ('Commander',),
    'CantBuyMineralFromStations': ('$commodityName', 'Commander'),
    'RemainingLightYearsInRoute': ('$lightyears', '$targetSystem'),
    'RemainingJumpsInRoute': ('$jumpsremaining', 'Commander'),
    'JumpingToNewSystem': ('$targetSystem',),
    'AnnounceTargetSystemReached': ('Commander',),
    'BadSRVHull': ('Commander',),
    'BadShipHull': ('Commander',),
    'HelpParkedShip': ('Commander',),
    'FSSTerraformableDiscovered': ('$bodyShort', '$nth'),
    'FSSTerraformableAlreadyDiscovered': ('$bodyShort',),
    'FSSTerraformableDiscoveredMilestone': ('$bodyShort', '$nth', 'Commander'),
    'FSSEarthlikeWorldDiscovered': ('$bodyShort', '$nth', 'Commander'),
    'FSSEarthlikeAlreadyDiscovered': ('$bodyShort',),
    'FSSLandableWithAtmo': ('$bodyShort',),
    'FSSLandableAtmoAlreadyDiscovered': ('$bodyShort',),
    'FSSLandableAtmoAlreadyDiscovered_Short': ('$bodyShort',),
    'FSSLandableAtmoAlreadyDiscovered_PopulatedSystem': ('$bodyShort',),
    'FSSLandableAtmoAlreadyDiscovered_PopulatedSystem_Short': ('$bodyShort',),
    'HighGradeEmissionsCandidate': ('$emissionTypes', 'Commander'),
    'SystemDiscovery': ('Commander',),
    'ReachedHomeSystem': ('Commander',),
    'ApproachingBody': ('Commander', 'bodyName'),
    'ApproachingBodyDetails': ('an', 'bodyType', 'gravity', 'surfaceTemp'),
    'ExtremeHighGravityAlert': ('gravity',),
    'HighGravityAlert': ('Commander',),
    'NthTouchDown': ('$nth', 'Commander'),
    'FriendOnline': ('friendName',),
    'FriendOffline': ('friendName',),
    'FriendRequest': ('friendName',),
    'WingInviteReceived': ('invitingCommander',),
    'MiningFoundCores': ('Nice',),
    'MiningCoreFoundFirstAttempt': ('$coreMaterial', 'Nice'),
    'MiningCoreFoundAfterFewTries': ('coreMaterial',),
    'MiningCoreFinallyFound': ('Commander', 'coreMaterial'),
    'MiningCoresFoundXInRow': ('coreMaterial', 'successfulCores'),
    'MiningCoreDetected': ('$coreMaterial',),
    'DisplayingHotspotSearchResults': ('$parmSignalType',),
    'NoHotspotsDetectedFromSearch': ('$parmSignalType',),
    'MiningProspectorReport': ('$contentlevel', 'Commander', 'materialPercentages'),
    'MiningProspectorAlsoUnflaggedMinerals': ('alsoHighUnflaggedMineral', 'alsoHighUnflaggedMineralPercent'),
    'MiningProspectorUnflaggedMinerals': ('alsoHighUnflaggedMineral', 'alsoHighUnflaggedMineralPercent'),
    'HighValueCoreHotspotsDetected': ('$bodyName',),
    'AcceptedMiningMission': ('$cargoType',),
    'ExoNonCanonnSpecies': ('$scanValue', '$speciesName', 'Commander'),
    'ExoNonCanonnSpeciesNoEDMC': ('$speciesName', 'Commander'),
    'ExoNonCanonnSpeciesNoEDMCValueNotAnnounced': ('$scanValue', '$speciesName', 'Commander'),
    'ExoNonCanonnSpeciesValuePreviouslyAnnounced': ('$speciesName', 'Commander'),
    'ExoFirstScanOfSpeciesOnNewBody': ('$speciesName', 'Commander'),
    'ExoNewCodexEntryWithValue': ('$scanValue', '$speciesName'),
    'ExoNewCodexEntryWithValueNewBody': ('$scanValue', '$speciesName'),
    'ExoFirstSampleCollected': ('$speciesName', '$speciesRange', 'Commander'),
    'ExoSecondSampleCollected': ('$speciesName', '$speciesRange', 'Commander'),
    'ExoThirdSampleCompleted': ('Commander',),
    'ExoRemainingScansOnThisBody': ('$speciesCount', 'Commander'),
    'ExoRemainingUnknownScansOnThisBody': ('$unknownSpeciesCount', 'Commander'),
    'ExoRemainingKnownAndUnknownScansOnThisBody': ('$speciesCount', '$unknownSpeciesCount', 'Commander'),
    'ExoAllBodyScansCompleted': ('Commander',),
    'ExoUnableToCheckBiologicals': ('Commander',),
    'ExoNoBodiesOfInterest': ('Commander',),
    'ExoNoRemainingBodiesOfInterest': ('Commander',),
    'ExoOneBodyMeetsThreshold': ('$bodyInterested', '$bodySpeciesCount', '$bodySpeciesCountFiltered', '$bodyValueFiltered', 'Commander'),
    'ExoOneBodyMeetsThresholdHasFiltered': ('$bodyInterested', '$bodySpeciesCount', '$bodySpeciesCountFiltered', '$bodyValue', '$bodyValueFiltered', 'Commander'),
    'ExoMultiBodiesOneBest': ('$bodyBest', '$bodyInterestedCount', '$bodySpeciesCountFiltered', '$bodyValueFiltered'),
    'ExoMultiBodiesMultiBest': ('$bodyBest', '$bodyInterestedCount', '$bodySpeciesCountFiltered', '$bodyValueFiltered'),
    'ExoSignalsDetectedSixOrLess': ('$genusNum', '$genusString', 'Commander'),
    'ExoSignalsDetectedSevenOrMore': ('$genusNum', 'Commander'),
    'ExoUnconfirmedOneBody': ('$bodyName', 'Commander'),
    'ExoUnconfirmedManyBodies': ('$bodyCount', 'Commander'),
    'ExoAtSuitableDistance': ('Commander',),
    'ExoFindClosestUnscannedSpeciesClosestSample': ('$closestDistance', '$closestSpecies'),
    'SoldExoSample': ('Commander',),
    'ExoCommentOnBio-ConchaLabiata': ('Commander',),
    'ExoCommentOnBio-OsseusPumice': ('Commander',),
    'ExoCommentOnBio-FungoidaStabitis': ('Commander',),
    'ExoCommentOnBio-TussockIgnis': ('Commander',),
    'ExoAdditionalCodexLocation': ('$speciesName', 'Commander'),
    'ExoAdditionalCodexValue': ('$scanValue',),
    'ExoAdditionalCodexValueFirstFoot': ('$scanValue',),
    'ExoPartialScanCompletedDistanceNotKnown': ('Commander',),
    'ThargoidStillSystemWarning': ('Commander',),
    'ThargoidInterdictionDuringJumpFirst': ('Commander',),
    'ThargoidInterdictionDuringJumpRepeat': ('Commander',),
    'ThargoidInterdictionFirst': ('Commander',),
    'ThargoidInterdictionRepeat': ('Commander',),
    'ThargoidStateDescription': ('an', 'thargoidLevel', 'thargoidProgress', 'thargoidSystem'),
    'ThargoidStateClear': ('Commander', 'thargoidSystem'),
    'InterceptorKill': ('$num', '$tharg', 'Nice', 'sm'),
    'TitanAttackProgress': ('heartProgress', 'heartsRemaining', 'titanName'),
    'TitanMeltdownImminent': ('titanName',),
    'TitanDestroyed': ('Commander', 'titanName'),
    'UnableToCheckThargoidSystemStatus': ('Commander',),
    'VeryLowFuelWarning': ('fuelLevels',),
    'LowFuelWarning': ('Commander', 'fuelLevels'),
    'Synthesis_Fuel': ('Commander',),
    'Synthesis_HeatSink': ('Commander',),
    'Synthesis_Chaff': ('Commander',),
    'CrewReminder_DockingNag': ('Commander',),
    'CrewReminder_Undocking': ('Commander',),
    'FighterStillOutThere': ('Commander',),
    'LimpetReminder_Docking': ('Commander',),
    'LimpetReminder_DockingNag': ('Commander',),
    'LimpetReminder_Undocking': ('Commander',),
    'LimpetNag_1': ('Commander',),
    'LimpetNag_3': ('Commander',),
    'QtyMoreLimpetsNeeded': ('$minBuy',),
    'TooManyLimpets': ('Commander',),
    'ToldOffForIncurringBounty': ('$bounty', '$bountyType', '$crime'),
    'InformedAboutIncurringBounty': ('$bounty', '$bountyType', '$crime'),
    'MurderedOnFoot': ('$pilotName', 'Nice'),
    'MurderedFromShip': ('$pilotName',),
    'MurderedFromSRV': ('$pilotName',),
    'MurderedNthTimeToday': ('$murderCount', '$nth', '$pilotName'),
    'OnFootMurder': ('$bountyIncurred', '$murderCount', '$pilotName', 'Commander', 'commanderName'),
    'OnFootKillBond': ('commander', 'killCount', 'killCountNth'),
    'AutomatedDocking': ('landingPad',),
    'LandingPadDirection': ('landingPad', 'padPos'),
    'FacilitySystemReminder': ('$facilityStation', '$facilityType', 'Commander'),
    'FacilitySystemCommodityReminder': ('$commodity', '$facilityStation', '$facilityType', '$tradeType', 'Commander'),
    'ExternalLandingPadAnnounce': ('Commander', 'landingPad'),
    'StarportPostPadComment': ('Commander',),
    'DiedInShip-FollowUpOrdinalComment': ('$nth',),
    'DiedOnFoot-InitialComment': ('Commander',),
    'DiedOnFoot-FollowUpOrdinalComment': ('$nth',),
    'PirateScanDetectedSingle': ('Commander', 'myshipname', 'pirateName'),
    'PirateScanDetectedMultiple': ('Commander', 'pirateNameList'),
    'PirateScanDetected4OrMore': ('pirateNameList',),
    'ScannedPilotWeHaveKilledBefore': ('gfi', 'gp', 'n'),
    'ScannedPilotHasPreviouslyKilledUs': ('gf', 'go'),
    'ScannedPilotWeHaveKilledBeforeAndHasPreviouslyKilledUs': ('go', 'n'),
    'ScannedWantedPilotComment': ('an', 'g', 'gfi', 'gp', 'insult'),
    'WeaponSpecificAggressionComment': ('gf', 'go', 'weaponType'),
    'OwnShipScanned': ('Commander',),
    'HateFerDeLances': ('Commander',),
    'SmokeMeAClipper': ('commander',),
    'KillTheType10': ('Commander',),
    'EnemyStronghold': ('$power', 'Commander', 'an'),
    'PledgedStronghold': ('$powerSalute', 'Commander'),
    'CustomCoPilotStandBy': ('Commander',),
    'CustomScanAction': ('Commander',),
    'CustomScanDetected2': ('pirateName',),
    'BoardShipFromSRV': ('Commander',),
    'BoardShipFromNomad': ('Commander',),
    'JoinedTelepresenceSession': ('$hostCommander',),
    'CrewmateLeftTelepresenceSession': ('$crewmate',),
    'CourseCancelled': ('Commander',),
    'CustomAlreadyDiscoveredProfanity': ('Commander',),
    'CustomGuidanceComputerLocked': ('Commander',),
    'BookmarkedMissionSystem': ('$bookmarkCount', '$systemOrSystems', '$systemsOrSystems'),
    'RemainingNeutronWaypointsAndJumpsInRoute': ('$jumpsremaining', '$waypointsRemaining', 'Commander'),
    'FSSTerraformable_AlsoLandableWithAtmo': ('Commander',),
    'ExoThirdSampleCompletedMultiSample': ('Commander',),
    'ExoPartialScanCompletedDistanceNotKnownMultiSample': ('Commander',),
    'ExoNonCannonSpecies': ('$scanValue', '$speciesName', 'Commander'),
    'ExoNonCannonSpeciesNoEDMC': ('$scanValue', '$speciesName', 'Commander'),
}

WIKI_GLOBAL_TOKENS = frozenset({
    'Commander',
    'Nice',
    'cmdrname',
    'cmdraddress',
    'myshipname',
    'fuellevels',
    'starsystem',
    'randomstarsystem',
    'stationname',
    'fcCaptain',
    'fcRefuel',
    'fcRepair',
    'fcRearm',
    'fcCommodities',
    'fcVoucherRedemption',
    'fcExploration',
    'fcShipyard',
    'fcOutfitting',
    'fcCarrierFuel',
    'fcBlackMarket',
    'fcVistaGenomics',
    'fcPioneerSupplies',
    'fcBartender',
    'shipAIName',
    'mycallsign',
    'callsign',
    'othercallsign',
    'flightnum',
    'shipCorporation',
    'shipCorpShipType',
    'localdestination',
})

KNOWN_FILTERS = frozenset({
    'allbusiness',
    'profanity',
    'dislikesmining',
    'flirt',
    'innuendo',
    'alcohol',
    'vegan',
    'notranslate',
    'crime_neutral',
    'crime_dislike',
    'crime_like',
    'toughlove',
    'CMDRisMale',
    'CMDRisFemale',
    'AIisMale',
    'AIisFemale',
    'XenoStance_Anti',
    'XenoStance_Peace',
    'XenoStance_Pro',
    'homesystem',
    'nothomesystem',
})

DELIVERY_TOKENS = frozenset({
    'BREATH',
    'CLEARTHROAT',
    'COUGH',
    'LAUGH',
    'SIGH',
    'YAWN',
})

EVENT_SAMPLE_TAGS = (
    'EventBattleStations',
    'EventBattleStationsStandDown',
    'EventBoardSRVFromOnFoot',
    'EventBoardTaxi',
    'EventCargoScanned',
    'EventCargoScannedHaveStolenCargo',
    'EventCarrierJumpComplete',
    'EventDiedInShipOrVehicle',
    'EventDiedOnFoot',
    'EventDisembarkShipOnFoot',
    'EventDisembarkSRV',
    'EventDisembarkTaxi',
    'EventDocked',
    'EventDockingDenied',
    'EventDockingGranted',
    'EventDockingRequested',
    'EventDockSRV',
    'EventDropAtStation - Asteroid Base',
    'EventDropAtStation - Coriolis',
    'EventDropAtStation - Ocellus',
    'EventDropAtStation - Odyssey Settlement',
    'EventDropAtStation - Orbis',
    'EventDropAtStation - Other',
    'EventDropAtStation - Platform',
    'EventDropAtStation - Surface Outpost',
    'EventDropAtStation - Surface Port',
    'EventEjectCargo',
    'EventFighterDestroyed',
    'EventFighterRebuilt',
    'EventFrameShiftDriveChargeCancelled',
    'EventFrameShiftDriveCharging',
    'EventFSDCooldownComplete',
    'EventHostile',
    'EventHullDamage_now_greaterorequal_40_percent',
    'EventHullDamage_now_less_than_40_percent',
    'EventIllegalCargo',
    'EventInterdiction',
    'EventInterdictionByThargoid',
    'EventKilledByCommander',
    'EventKilledByNPC',
    'EventKilledByWing',
    'EventKilledOnFoot',
    'EventLandingGearDown',
    'EventLandingGearUp',
    'EventLaunchFighter',
    'EventLaunchLimpet',
    'EventLaunchSRV',
    'EventLiftOff',
    'EventLowFuel',
    'EventMassLocked',
    'EventMassLockExitted',
    'EventOdyMatIrrelevant',
    'EventOdyMatRelevant',
    'EventOverheating',
    'EventPirateScan',
    'EventPoliceArrived',
    'EventPoliceArrivedHaveStolenCargo',
    'EventPoliceArrivedWanted',
    'EventPoliceAttack',
    'EventPoliceScannedAllClear',
    'EventRadioBeeps',
    'EventScoopingFuel',
    'EventSelfDestructed',
    'EventShieldsOffline',
    'EventShieldsOnline',
    'EventShipThemeSongs',
    'EventStartJump',
    'EventSwappedShips',
    'EventTakenStolenCargo',
    'EventTimeTrialAltitude',
    'EventTimeTrialEnd',
    'EventTimeTrialInPosition',
    'EventTimeTrialInPositionBoardShip',
    'EventTimeTrialInPositionBoardSLF',
    'EventTimeTrialInPositionBoardSRV',
    'EventTimeTrialInPositionDisembark',
    'EventTimeTrialInPositionDock',
    'EventTimeTrialInPositionEnableShields',
    'EventTimeTrialInPositionLandShip',
    'EventTimeTrialInPositionPutOnHandbrake',
    'EventTimeTrialLastLeg',
    'EventTimeTrialNextWayPoint',
    'EventTimeTrialPenalty',
    'EventTimeTrialPersonalBest',
    'EventTimeTrialPipFault',
    'EventTimeTrialStart',
    'EventTimeTrialTopOfLeaderBoard',
    'EventTouchdown',
    'EventUSSDrop',
    'EventWanted',
)
```

- [ ] **Step 1: Write the failing tests**

`tests/test_copilot_events/test_tags.py` pins:
- `len(OWNED_TAGS) == 333`, `len(set(OWNED_TAGS)) == 333`, `OWNED_TAGS[0] == "DefaultCommanderAddress"`, `OWNED_TAGS[-1] == "EventWanted"`, `"FSSSignalCountAnnouncement" in OWNED_TAGS`, `"MurderedNthTimeToday" in OWNED_TAGS` and `"MurderedNthToday" not in OWNED_TAGS`, `"ExoNonCanonnSpecies" in OWNED_TAGS` and `"ExoNonCannonSpecies" in OWNED_TAGS`, `"ExoNonCanonnSpeciesNoEDMC"` and `"ExoNonCannonSpeciesNoEDMC"` both present.
- Excluded tags absent: the four wiki non-Edie tags, `CustomStationFarewell`, `CustomStationLaunchResponse`, `CustomLinerReminder`, all six squadron-carrier tags, `NoFireZoneExited`, `TodaysCruise`, `RandomShipName`, `ExoCommentOnBio-`, `FriendOnlineRED ONE-TWO`, `CustomCoPilotStandByIfDateIs02-14`.
- Group membership: `EVENT_GROUPS["FSSEarthlikeWorldDiscovered"] == "Exploration Events"`, `EVENT_GROUPS["CustomCoPilotStandBy"] == "Startup & Shutdown Events"`, `EVENT_GROUPS["WhiteDwarfWarning"] == "Supercharging Events"`, `EVENT_GROUPS["EventFrameShiftDriveCharging"] == "In-game Event Events"`, `EVENT_GROUPS["EventDocked"] == "User Sample Events"`, `EVENT_GROUPS["BoardShipFromSRV"] == "Ship Control Events"`, `EVENT_GROUPS["CustomScanDetected2"] == "Combat & Pilot Scans"`, `EVENT_GROUPS["Crime_stationTamperingMinor"] == "Misc Master-only Events"`; `set(EVENT_GROUPS) == set(OWNED_TAGS)`; exactly 25 distinct group labels.
- `EVENT_SHAPES == {tag: "plain" for tag in OWNED_TAGS}`.
- Tokens: `set(WIKI_EVENT_TOKENS) <= set(OWNED_TAGS)`, `set(SNAPSHOT_TOKENS) <= set(OWNED_TAGS)`; `WIKI_EVENT_TOKENS["FSSEarthlikeWorldDiscovered"] == ("$bodyShort", "$nth")`; `WIKI_EVENT_TOKENS["ScannedWantedPilotComment"]` contains `an`, `insult` and all nine gender tokens; `WIKI_EVENT_TOKENS["MiningProspectorReport"] == ("materialPercentages",)` and `"$contentlevel" in SNAPSHOT_TOKENS["MiningProspectorReport"]`; `"$coreMaterial" in SNAPSHOT_TOKENS["MiningCoreDetected"]`; `"$parmSignalType" in SNAPSHOT_TOKENS["DisplayingHotspotSearchResults"]`; `SNAPSHOT_TOKENS["CustomScanDetected2"] == ("pirateName",)`; `SNAPSHOT_TOKENS["JoinedTelepresenceSession"] == ("$hostCommander",)`; `SNAPSHOT_TOKENS["RemainingNeutronWaypointsAndJumpsInRoute"]` contains `$waypointsRemaining`, `$jumpsremaining`, `Commander`; every `SNAPSHOT_TOKENS` entry contains no delivery token (`LAUGH`, `SIGH`, `BREATH`, `CLEARTHROAT`, `COUGH`, `YAWN`), no helper tag-name token (`CustomCoPilotStandBy`, `CustomStronghold`, `CustomStationFarewell`, `none`, `none2`), and no `STYLE`.
- `WIKI_GLOBAL_TOKENS` has 31 entries including `shipAIName`, `Commander`, `cmdrname`, `cmdraddress`, `fcCaptain`, `fcRefuel`, `fcPioneerSupplies`, `localdestination`.
- `KNOWN_FILTERS == frozenset({...21...})` and `DELIVERY_TOKENS == frozenset({"BREATH", "CLEARTHROAT", "COUGH", "LAUGH", "SIGH", "YAWN"})`.
- `EVENT_SAMPLE_TAGS` has 90 entries, starts with `EventBattleStations`, ends with `EventWanted`, contains `EventDropAtStation - Coriolis`, `EventFSDCooldownComplete`, `EventFrameShiftDriveCharging`; `"EventFrameShiftDriveCooldownComplete" in OWNED_TAGS` (master `@Event` tag, not a sample tag); every sample tag is in `OWNED_TAGS`.

- [ ] **Step 2: Run the test to verify it fails**

Run: `... -m pytest tests/test_copilot_events/test_tags.py -q -m "not integration"`
Expected: FAIL (`ModuleNotFoundError` / missing constants).

- [ ] **Step 3: Create `state/tags.py` with the pinned literal block above**

Add the docstring noting the wiki phrase list page (2026-12-29), the shipped master snapshot (2026-12-29) and the 90 `EDCoPilot\sounds\User Samples` folder names; then paste the literal block verbatim and add `EVENT_SHAPES = {tag: "plain" for tag in OWNED_TAGS}`.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `... -m pytest tests/test_copilot_events/test_tags.py -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/scripts/edcpe/state/tags.py tests/test_copilot_events/test_tags.py
git commit -m "feat(edcpe): pin the 333-tag registry, tokens and 21 filters"
```

### Task 3: Rules model (personality, themes, filters, targets, balances)

**Files:**
- Modify: `skills/edcopilot-copilot-events/scripts/edcpe/state/rules.py` (extend the Task 1 core)
- Test: `tests/test_copilot_events/test_rules.py`

**Interfaces:**
- Consumes: `KNOWN_FILTERS` from `edcpe.state.tags`.
- Produces in `edcpe.state.rules`:
  - `SCHEMA_KEYS = ("label", "personality", "tone", "themes", "filters", "target_total", "target_overrides", "replace_shipped", "banned_words", "lore_sources", "canon_as_reality", "language")`
  - `TARGET_OVERRIDE_KEYS = ("pattern", "count")`; `THEME_KEYS = ("name", "description", "lore", "count", "percent")`; `FILTER_KEYS = ("name", "count", "percent")`; `LIST_KEYS = ("personality", "tone", "banned_words", "lore_sources")`; `SCALAR_KEYS = ("label", "target_total", "replace_shipped", "canon_as_reality", "language")`; `DEFAULT_TARGET_TOTAL = 5`.
  - `class RulesError(Exception)`.
  - `@dataclass TargetOverride(pattern: str, count: int)` with `to_dict()`.
  - `@dataclass Theme(name, description, lore="", count=None, percent=None)` with `to_dict()`.
  - `@dataclass FilterQuota(name, count=None, percent=None)` with `to_dict()`.
  - `@dataclass Rules(label="", personality=[], tone=[], themes=[], filters=[], target_total=5, target_overrides=[], replace_shipped=False, banned_words=[], lore_sources=[], canon_as_reality=True, language="English")` with `to_dict()` in schema order.
  - `default_rules() -> Rules` (same defaults; `target_total=5`).
  - `load_rules(path: Path) -> Rules`: missing -> defaults; corrupt -> `RulesError` naming path and problem; `utf-8-sig`; unknown keys ignored/dropped on save; target override patterns strip a leading `@`; filter names canonicalised case-insensitively to `KNOWN_FILTERS` when they match (unknown names are kept for `rules_problems` to report); `personality`/`tone`/`banned_words`/`lore_sources` are lists of non-blank strings; `target_total` null or int >= 0; `replace_shipped`/`canon_as_reality` bool; `language` non-empty; `label` string (blank allowed).
  - `format_rules_json(rules) -> str` (indent 2, `ensure_ascii=False`, trailing `\n`); `save_rules(path, rules) -> None` (atomic temp sibling + `os.replace`, UTF-8 no BOM, LF).
  - `effective_target(rules, tag) -> int | None` (first matching override, case-insensitive `fnmatchcase` on lowercased sides, else `target_total`); `matched_override(rules, tag) -> str | None`.
  - `rules_problems(rules, tags: Sequence[str] = ()) -> list[tuple[str, str]]`: checks scalar types, `label` string, `target_overrides`, `themes` items, `filters` items, list fields, booleans, `personality` non-empty (`"personality is empty"`), `themes` non-empty (`"no themes are configured"`); when `tags` is given and any tag has no effective target, adds ONE aggregated pair: error `"no effective target for <N> owned tag(s) (e.g. @<first>, @<second>, @<third>)"` (up to 3 examples) and fix `"set target_total with: edcpe.py rules set target_total <count>, or add an override with: edcpe.py rules target-add <pattern> <count>"`.
  - `resolve_targets(rules, tags) -> tuple[dict[str, int], list[tuple[str, str]]]` (intrinsic + per-tag unresolved).
  - `resolve_theme_balance(rules, phrase_total) -> tuple[dict[str, int], list[tuple[str, str]]]` — copy edcfc's algorithm and messages (rename `edcfc` to `edcpe`; empty themes -> `("no themes are configured", ...)`; all-count or all-percent; weight sum > 0; quota = floor with largest fractional remainder, ties in declaration order, summing exactly to `phrase_total`).
  - `resolve_filter_balance(rules, phrase_total) -> tuple[dict[str, int], list[tuple[str, str]]]` — validate `rules.filters` with `_filter_problems`; `phrase_total` must be int >= 0; planned lines per filter (declaration order) = `count` or `floor(phrase_total * percent / 100)` (exact `Fraction`); count and percent entries may mix; no sum cap; empty filters -> `({}, [])`. The returned dict keys are canonical filter names.
  - `_filter_problems(filters)`: list check; each entry non-empty string name that matches `KNOWN_FILTERS` case-insensitively (report unknown as `filters[i] (<name>) is not one of the 21 allowed filters`, fix `use one of: allbusiness, profanity, ...`); duplicate filter names; amount pair exactly one of count int >= 0 / percent number > 0 and <= 100 (same `_amount_problems` wording with `command="filter"`).
  - `_theme_problems`, `_amount_problems`, `_intrinsic_problems`: adapt edcfc; remove all plot/own-FC/visitor/installed_services code and messages.

- [ ] **Step 1: Write the failing tests**

`tests/test_copilot_events/test_rules.py` pins:
- `default_rules().to_dict()` equals `{"label": "", "personality": [], "tone": [], "themes": [], "filters": [], "target_total": 5, "target_overrides": [], "replace_shipped": False, "banned_words": [], "lore_sources": [], "canon_as_reality": True, "language": "English"}` and `list(default_rules().to_dict()) == list(SCHEMA_KEYS)` (12 keys).
- Round-trip a rules document with a theme, a filter quota, an override pattern with leading `@` (stored without `@`), label/personality/tone/banned_words/lore_sources; save uses LF/no BOM and ends with one newline; load tolerates a BOM and drops unknown keys; missing file loads defaults; corrupt JSON and wrong types (e.g. `target_total: -1`, `personality: "x"`, `themes: {}`) raise `RulesError` whose message names the path.
- Targets: override order wins, case-insensitive fnmatch, `matched_override` returns the pattern, `effective_target` falls back to `target_total`; `rules_problems(rules, ("A", "B"))` with `target_total=None` and one override returns one aggregated error mentioning `1 owned tag(s)` and `@B` (or whichever unmatched); with `target_total=0` no target problems.
- Themes: `resolve_theme_balance` with counts 1/3 and total 8 yields 2/6; with percents 33.3/66.7 and total 10 yields 3/7 (largest remainder, ties in declaration order); mixed count+percent returns the mixed-kind problem; zero weight sum returns the zero-sum problem; empty themes returns `no themes are configured`; `rules_problems` on empty themes includes `no themes are configured` once.
- Filters: load canonicalises `{"name": "cmdrismale"}` to `CMDRisMale` and `{"name": "xenostance_anti"}` to `XenoStance_Anti`; unknown name appears in `rules_problems`; duplicate names appear; empty filters list is valid; `resolve_filter_balance` returns `{"profanity": 2}` for count 2, `{"profanity": 1}` for percent 15 at total 10 (floor), mixed count 3 + percent 20 at total 10 -> `{"profanity": 3, "alcohol": 2}`, count 0 -> 0 and valid; percent 0 / 101 -> problem; `allbusiness` accepted; `notranslate` accepted.
- Personality: empty list -> `rules_problems` includes `personality is empty`; non-empty passes; blank item fails.
- `filters` and `themes` validation messages use `edcpe.py` in fix hints (no `edcfc` anywhere in the file).

- [ ] **Step 2: Run the test to verify it fails**

Run: `... -m pytest tests/test_copilot_events/test_rules.py -q -m "not integration"`
Expected: FAIL on missing functions/behaviour.

- [ ] **Step 3: Implement `state/rules.py`**

Adapt `edcfc/state/rules.py`: keep the load/save/atomic/newline mechanics and the target/theme balance code; drop plots, own-FC modes, visitor flags and installed services; add label/personality/filters and the new schema; replace every `edcfc` string with `edcpe` in fix messages.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `... -m pytest tests/test_copilot_events/test_rules.py tests/test_copilot_events/test_profiles.py -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/scripts/edcpe/state/rules.py tests/test_copilot_events/test_rules.py
git commit -m "feat(edcpe): add the profile rules model with themes, filter plans and targets"
```

### Task 4: CLI skeleton, version, profile and rules commands

**Files:**
- Create: `skills/edcopilot-copilot-events/scripts/edcpe.py`
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/cli.py`
- Test: `tests/test_copilot_events/test_cli_basic.py`, `tests/test_copilot_events/test_profiles_cli.py`, `tests/test_copilot_events/test_rules_cli.py`

**Interfaces:**
- Consumes: config, profiles, rules, tags, `__version__`.
- Produces in `edcpe.cli`:
  - `build_parser() -> argparse.ArgumentParser` with `prog="edcpe"`, epilog `"Exit codes: 0 success, 1 refused/findings, 2 usage error."`, root option `--profile SLUG` (dest `profile`, default `None`), subcommands `profile`, `rules`, `version` (Task 8 adds `doctor`, `status`, `content`, `validate`, `filter-report`, `write`, `push` to the same parser).
  - `main(argv: list[str] | None = None) -> int`: `args = build_parser().parse_args(argv)`; no command -> `parser.print_help()`, return 0; else `return args.func(args)`.
  - `command_version(args) -> int`: `print(__version__)`; return 0.
  - Helpers (adapted from edcfc): `_diagnose(error, fix) -> int` (prints `error: {error}` and `fix: {fix}` to stderr, returns 1), `_rules_usage(message) -> int` (prints `edcpe: {message}` to stderr, returns 2), `_save_rules_or_refuse(rules, path) -> int` (catch OSError -> diagnose, 1), `_parse_bool` (true/false only), `_parse_int` (`^-?\d+$`), `_normalize_percent`, `_format_percent`, `_selected_profile(args) -> str` (calls `resolve_profile(os.environ, args.profile)`, catches `ProfileError` -> prints `error:`/`fix:` and raises `SystemExit`-free sentinel? Implement returning `(slug | None, exit_code)` or wrap handlers: each handler catches `ProfileError` and returns `_diagnose(exc.message, exc.fix)`).
  - `profile` handlers (`_profile(args) -> int`):
    - `profile list`: prints `* <slug> — <label>` for the active profile (or the flag/env-selected profile? use `read_active_profile` for the marker; corrupt pointer -> diagnose 1), `  <slug> — <label>` otherwise; `edcpe: no profiles` when none; exit 0.
    - `profile new <slug> [--label <text>]`: calls `new_profile`; prints `edcpe: created profile: <slug>`; `ProfileError` -> diagnose.
    - `profile use <slug>`: calls `use_profile`; prints `edcpe: active profile: <slug>`; `ProfileError` -> diagnose.
  - `rules` handlers (`_rules(args) -> int`, dispatch on `args.rules_command`, `rules` with no subcommand -> usage exit 2):
    - `show`: resolve profile, `load_rules(profile_rules_path(...))`; `RulesError` -> print `edcpe: {message}` stderr exit 1; print `format_rules_json(rules)` to stdout.
    - `set <key> <value>`: only `SCALAR_KEYS`; unknown key -> usage 2; `label` non-empty string; `target_total` int >= 0 (non-int usage 2, negative diagnose 1); `replace_shipped`/`canon_as_reality` true/false (else usage 2); `language` non-empty (blank diagnose 1); on success print `edcpe: <key> = <json value>`.
    - `list-set <key> [items...]`: only `LIST_KEYS`; unknown key usage 2; blank item diagnose 1; no items clears; on success print `edcpe: <key> = <json list>`.
    - `target-add <pattern> <count>`: strip leading `@` from pattern; blank pattern diagnose 1; non-int count usage 2; negative diagnose 1; append; print `edcpe: target override: <pattern> = <count>`.
    - `target-remove <pattern>`: strip leading `@`; remove first exact pattern match; unknown diagnose 1; print `edcpe: removed target override: <pattern>`.
    - `targets`: resolve profile; load rules; `resolve_targets(rules, OWNED_TAGS)`; if problems -> `_diagnose` each and return 1; compute `tag_count` (targets > 0) and `phrase_total`; `resolve_theme_balance`, `resolve_filter_balance`; if any problems -> diagnose each, exit 1; else print:
      - per tag: `edcpe: <tag>: <target> (<"override: <pattern>"|"default">)`
      - `edcpe: <tag_count> tag(s), <phrase_total> phrase(s)`
      - per theme: `edcpe: theme <name>: <quota> phrase(s) (<"count N"|"percent P">)` and `edcpe: themed phrases: <sum>/<phrase_total>`
      - per filter: `edcpe: filter <name>: <planned> line(s) (<"count N"|"percent P">)` and `edcpe: filtered lines (filters may overlap): <total of planned>/<phrase_total>`
    - `theme-add <name> --description <text> (--count <n> | --percent <p>) [--lore <text>]`, `theme-edit <name> [--description] [--lore] [--count|--percent]`, `theme-remove <name>`: copy edcfc handlers, rename outputs (`edcpe: added theme: <name>`, etc.) and messages.
    - `filter-add <name> (--count <n> | --percent <p>)`: name must match `KNOWN_FILTERS` case-insensitively -> store canonical (`canonical_filter(name) -> str | None` helper in `state/tags.py`? add `filter_canonical(name: str) -> str | None` returning canonical or None; used by rules loader and CLI); unknown -> diagnose 1; duplicate -> diagnose 1; count < 0 / percent range -> diagnose 1; append `FilterQuota`; save; print `edcpe: added filter: <name> = <json value>` (e.g. `edcpe: added filter: profanity = 20` where value is count or percent as JSON).
    - `filter-edit <name> (--count <n> | --percent <p>)`: find by case-insensitive canonical name; unknown diagnose 1; replace amount (`--count` clears percent, `--percent` clears count); save; print `edcpe: updated filter: <name>`.
    - `filter-remove <name>`: remove by case-insensitive canonical name; unknown diagnose 1; save; print `edcpe: removed filter: <name>`.
  - Launcher `scripts/edcpe.py`: copy `edcfc.py` (insert script dir on `sys.path`, import `main` from `edcpe.cli`, `raise SystemExit(main())`).

- [ ] **Step 1: Write the failing tests**

`test_cli_basic.py`: `main(["version"]) == 0` prints `3.2.0`; `main([])` prints help and returns 0; `build_parser().parse_args(["--help"])` raises `SystemExit(0)`; `edcpe.py version` subprocess smoke not needed (CI does it).

`test_profiles_cli.py`: `profile new grumpy-sailor --label "Grumpy Sailor"` creates `context/copilot-events/profiles/grumpy-sailor.json` with default schema + label and sets `active.txt`; second `profile new` same slug exits 1 with `error:`/`fix:` on stderr; `profile list` shows `* grumpy-sailor — Grumpy Sailor` (active) and an inactive `  calm-edie — Calm Edie`; `profile use calm-edie` updates active.txt and prints `edcpe: active profile: calm-edie`; `profile use missing` exits 1; invalid slug exits 1; `--profile calm-edie rules show` works without changing the active pointer; `EDCPE_PROFILE=calm-edie` works; no profiles + `rules show` exits 1 with `no active profile`; corrupt `active.txt` exits 1 with `corrupt active profile pointer`.

`test_rules_cli.py`: `rules show` on a new profile prints schema-ordered JSON; `rules set target_total 3`, `rules set label "Test"`, `rules set replace_shipped true`, `rules set canon_as_reality false`, `rules set language English` persist; `rules set target_total -1` -> 1; `rules set target_total x` -> 2; `rules set unknown 1` -> 2; `rules list-set personality "Statement one" "Statement two"` persists and no items clears; `rules list-set banned_words " "` -> 1; `target-add @Event* 0` stores pattern `Event*` and `target-remove Event*` removes it; `target-add X abc` -> 2; `rules targets` with target_total 5, themes and filter plan prints per-tag lines, theme balance and filter balance (pin a small profile: target_total 0, overrides for two tags, themes count, filters count/percent); missing personality/themes -> exit 1 with `error:`/`fix:` and no stdout; `theme-add/edit/remove` round trip including count<->percent switch; `filter-add profanity --count 2`, `filter-add cmdrismale --percent 10` canonicalises to `CMDRisMale`, duplicate/unknown/percent-range refusals, `filter-edit`, `filter-remove`; all errors go to stderr with exit 1/2 and the output strings start `edcpe:`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `... -m pytest tests/test_copilot_events/test_cli_basic.py tests/test_copilot_events/test_profiles_cli.py tests/test_copilot_events/test_rules_cli.py -q -m "not integration"`
Expected: FAIL.

- [ ] **Step 3: Implement `cli.py` and `scripts/edcpe.py`**

Copy the edcfc CLI helper shapes; add the `--profile` root option and the `profile`/`rules`/`version` surface above. Add `filter_canonical(name: str) -> str | None` to `edcpe/state/tags.py` (case-insensitive lookup into `KNOWN_FILTERS`; returns the canonical spelling or None).

- [ ] **Step 4: Run the tests to verify they pass**

Run: `... -m pytest tests/test_copilot_events/ -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/scripts/edcpe.py skills/edcopilot-copilot-events/scripts/edcpe/cli.py skills/edcopilot-copilot-events/scripts/edcpe/state/tags.py tests/test_copilot_events
git commit -m "feat(edcpe): add CLI skeleton with profile and rules commands"
```

### Task 5: Family parser, filtered master observation and validation checks

**Files:**
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/validate/checks.py`
- Test: `tests/test_copilot_events/test_parser.py`, `tests/test_copilot_events/test_validate.py`

**Interfaces:**
- Consumes: `edcpe.common.attribution`; `edcpe.state.rules` (`Rules`, `rules_problems`, `effective_target`, `resolve_filter_balance`); `edcpe.state.tags` (`OWNED_TAGS`, `EVENT_SHAPES`, `WIKI_EVENT_TOKENS`, `SNAPSHOT_TOKENS`, `WIKI_GLOBAL_TOKENS`, `KNOWN_FILTERS`, `DELIVERY_TOKENS`).
- Produces in `edcpe.validate.checks`:
  - `CANON_META_TERMS` (the 14 terms `Elite Dangerous`, `game`, `gamer`, `gaming`, `player`, `players`, `simulation`, `simulated`, `NPC`, `NPCs`, `respawn`, `gameplay`, `developer`, `developers`).
  - `@dataclass Finding(level: str, code: str, message: str)`.
  - `master_event_observations(master_path: Path) -> tuple[dict[str, set[str]], bool]` — `(tokens_by_tag, present)`; missing/unreadable/undecodable -> `({}, False)`; `utf-8-sig`, CRLF normalised; an `@<name>` line opens a block only when the stripped name (after removing `<!--...` comments and a trailing `REPLACE`) is in `OWNED_TAGS`; any other `@` line closes the block; blank closes; `<!--`, `UPDATEDB`, `REPLACE`, `img_url=` skipped; repeated blocks unioned. Token extraction: strip `<STYLE:...>` tags, apply `_TOKEN_RE = re.compile(r"<(\$?[A-Za-z][A-Za-z0-9_]*)>")`, keep tokens except `DELIVERY_TOKENS`, `{"none", "none2"}`, and tokens equal (case-insensitively) to any tag name found in the master file (`@` lines; collected in a first pass). Token names kept as observed; resolution later is case-insensitive.
  - `allowed_event_tokens(tag: str, master_tokens: Mapping[str, set[str]] | None = None) -> set[str]` — lowercased union of `WIKI_EVENT_TOKENS[tag]`, `SNAPSHOT_TOKENS[tag]`, `WIKI_GLOBAL_TOKENS`, and `master_tokens[tag]` when provided.
  - `@dataclass EventsBlock(tag, tag_line, known, attribution_state, attribution, content_lines)` with `phrase_lines` and `replace_lines` properties (copy edcsc).
  - `@dataclass EventsParseResult(blocks, findings)`.
  - `parse_events_file(text: str, *, live: bool = False) -> EventsParseResult` — copy edcsc's parser (CRLF normalise, 1-based line numbers, comment-run attribution tracking, owned-tag check via `OWNED_TAGS`, `tag_unknown` for unknown tag or any tag carrying `<~>`, `tag_duplicate`, `attribution_missing`, `attribution_invalid`, `outside_block`; live mode emits no parser findings). A tag name may contain spaces (`@EventDropAtStation - Coriolis`: `tag = stripped[1:].strip()`).
  - `leading_filter_names(line: str) -> list[str]` — the canonical filter names in the leading parenthesised filter chain (`^\s*((?:\([A-Za-z_]+\))+)`), in order, without dedupe.
  - `validate_events_content(text, rules, *, master_tokens=None, master_present, live=False) -> list[Finding]`:
    - Order: `master_missing` warning when not `master_present`; parser findings; `rules_problems(rules, () if live else OWNED_TAGS)` as `rules` errors; live `_select_live_blocks` conflicts; per-block findings; `count_tag`; `filter_count`/`filter_unplanned`; `duplicate`; `banned_word`/`canon_meta`; `ascii`.
    - `_check_replace` copy edcsc (uses `rules.replace_shipped`; `replace_unexpected` / `replace_missing` / `replace_position`).
    - `_check_block_lines`: `UPDATEDB` -> `updatedb_forbidden`; `_EXAMPLE_RE` (`[example]`/`[\example]`, case-insensitive) -> `example_wrapper`; a line starting (after lstrip) with `{` -> `probability_forbidden`; a `[<...>]` voice tag anywhere -> `voice_shape` (plain lines only); `<STYLE:...>` (case-insensitive) -> `delivery_token_forbidden`; every `_TOKEN_RE` token whose upper() is in `DELIVERY_TOKENS` -> `delivery_token_forbidden` (and skipped by the generic token check); other tokens not in `allowed_event_tokens(tag, master_tokens)` -> `token_unknown` (error when `master_present` else warning); leading filter names: unknown -> `filter_unknown`; known but not in the profile's planned filter names -> `filter_unplanned`; a known filter marker appearing after the leading chain (scan the rest with `_MARKER_RE` and check `KNOWN_FILTERS`) -> `filter_position`; each deduped finding once per line. Multiple leading filters are allowed. `(notranslate)` allowed.
    - `_check_counts` copy edcsc (family: missing block for positive target, block present for target 0, count mismatch; live: counts vs effective target for present blocks only).
    - `_check_filter_counts(checked_blocks, rules, findings)`: count phrase lines carrying each planned filter (a line with `(profanity)(innuendo)` counts once for each; `leading_filter_names` deduped per line); `phrase_total = sum(effective_target(rules, tag) or 0 for tag in OWNED_TAGS)`; `planned, problems = resolve_filter_balance(rules, phrase_total)`; for each planned filter in declaration order whose actual count != planned -> `filter_count` error `"filter (profanity): 1 line(s), planned 2"` (message names filter, actual, planned). This runs in family and live mode (live checks this skill's attributed blocks against the full profile plan).
    - `_check_duplicates`, `_check_terms` (banned words whole-word case-insensitive; canon meta when `rules.canon_as_reality`), `_check_ascii` copy edcsc; strip leading probability/filter chunks and voice tags before word/token scans.
    - `_select_live_blocks`: owned blocks with valid attribution naming `edcopilot-copilot-events` are selected; owned blocks without it (or invalid) -> `tag_conflict`; a second attributed block for the same owned tag -> `tag_conflict`; unowned blocks ignored.
    - `master_present` passed by the caller; missing master degrades `token_unknown` to warnings and emits one `master_missing` warning.

- [ ] **Step 1: Write the failing tests**

`tests/test_copilot_events/test_parser.py` pins: parsing a valid family with attribution pair, `@Tag`, REPLACE and lines; tag with spaces parses (`@EventDropAtStation - Coriolis`); unknown tag and `<~>` tags -> `tag_unknown`; duplicate tag -> `tag_duplicate`; content before first tag / after blank -> `outside_block`; missing/invalid attribution -> `attribution_missing`/`attribution_invalid`; live mode returns the same blocks with no findings; `phrase_lines` excludes REPLACE; CRLF input; comment-run reset rules.

`tests/test_copilot_events/test_validate.py` pins (helper `rules_for(...)` builds a valid profile rules JSON with target_total 0, overrides for the tested tags, one theme, and the filter plan needed):
- Clean family passes with no findings (master present); missing master -> one `master_missing` warning and a `token_unknown` finding degrades from error to warning.
- `master_event_observations` on a synthetic master: unions repeated blocks; skips comments/blank/UPDATEDB/REPLACE/img_url; excludes `<STYLE:amused>`, `<LAUGH>`, `<SIGH>`, `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`, `<YAWN>`, `<none>`, `<none2>` and helper tag-name tokens like `<CustomWarning1>`; keeps `<$coreMaterial>`, `$parmSignalType`, `$contentlevel`, `$hostCommander`, `pirateName`, `$waypointsRemaining`; missing file -> `({}, False)`.
- Every validation code: `rules` (e.g. empty personality), `tag_unknown`, `tag_duplicate`, `outside_block`, `updatedb_forbidden`, `example_wrapper`, `attribution_missing`, `attribution_invalid`, `tag_conflict` (live foreign block and duplicate attributed block), `replace_unexpected`/`replace_missing`/`replace_position`, `voice_shape` (`[<fcCaptain>] Hi`), `filter_unknown` (`(smoke)`), `filter_unplanned` (`(profanity)` when not in plan), `filter_position` (`Hello (profanity) there`), `filter_count` (plan profanity count 2, only 1 line carries it; line carrying `(profanity)(innuendo)` counts toward both), `delivery_token_forbidden` (`<STYLE:amused>`, `<LAUGH>`, `<SIGH>`, `<BREATH>`, lowercase `<laugh>` too), `probability_forbidden` (`{5}Hi`, `{x}Hi`), `token_unknown` (`<CustomStronghold>` helper; `<Bogus>`), `count_tag` (missing block, wrong count, block present for target 0), `duplicate`, `banned_word`, `canon_meta` (true vs false), `ascii`.
- All 21 filters are accepted in leading chains; multiple filters per line allowed; `(allbusiness)` allowed; `(notranslate)` allowed; `(profanity)` after a leading `(allbusiness)` is fine.
- Allowed tokens: `<$coreMaterial>` accepted on `MiningCoreDetected`, `$parmSignalType` on `DisplayingHotspotSearchResults`, `<$contentlevel>` and `<materialPercentages>` on `MiningProspectorReport`, `<$hostCommander>` on `JoinedTelepresenceSession`, `<pirateName>` on `CustomScanDetected2`, `<$waypointsRemaining>`/`<$jumpsremaining>` on `RemainingNeutronWaypointsAndJumpsInRoute`, `<Commander>`, `<shipAIName>`, `<fcCaptain>`, `<fcRefuel>` accepted globally; `<Bogus>` rejected.
- Live mode: unowned blocks (edcg/edcsc/edcph/edcfc-looking tags and user lines) ignored; `tag_conflict` for an owned tag whose block lacks this skill's attribution; partial live (missing owned blocks) does not raise `count_tag`; filter counts still checked over attributed blocks.
- `master_missing` only once; warnings don't make a valid file fail an `any(error)` check.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `... -m pytest tests/test_copilot_events/test_parser.py tests/test_copilot_events/test_validate.py -q -m "not integration"`
Expected: FAIL.

- [ ] **Step 3: Implement `validate/checks.py`**

Copy the edcsc events parser/validation skeleton and adapt: `OWNED_TAGS`/`EVENT_SHAPES` from `edcpe.state.tags`, no voices, add delivery-token and filter-plan checks, filtered master observation (tokens only), new `rules_problems` use.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `... -m pytest tests/test_copilot_events/test_parser.py tests/test_copilot_events/test_validate.py -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/scripts/edcpe/validate/checks.py tests/test_copilot_events/test_parser.py tests/test_copilot_events/test_validate.py
git commit -m "feat(edcpe): add family parser, filtered master observation and validation checks"
```

### Task 6: Payload writer and family content reader

**Files:**
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/write/writer.py` (payload validation, render, write, read content, `refresh_generated_readme`)
- Create: `skills/edcopilot-copilot-events/assets/generated-readme.md` (byte copy of the current shared template from `skills/edcopilot-fleet-carrier-chatter/assets/generated-readme.md`; the shared update to five skills happens in Task 11)
- Test: `tests/test_copilot_events/test_content.py`, `tests/test_copilot_events/test_writer.py`

**Interfaces:**
- Consumes: `edcpe.common.attribution` (`render_attribution`), `edcpe.state.rules` (`Rules`, `rules_problems`, `effective_target`), `edcpe.state.tags` (`OWNED_TAGS`), `edcpe.validate.checks` (`parse_events_file`, `validate_events_content`, `Finding`), `edcpe.__version__`.
- Produces in `edcpe.write.writer`:
  - `class PayloadError(Exception)` carrying a list of `(error, fix)` pairs.
  - `class ContentError(Exception)` carrying a list of `Finding`.
  - `@dataclass WriteResult(file_path: Path, blocks_written: int, tags: dict[str, int])`.
  - `@dataclass ReadBlock(tag: str, lines: list[str], provenance: dict | None)`.
  - `@dataclass ContentResult(present: bool, family_path: Path, blocks: list[ReadBlock], tags: dict[str, int])`.
  - `validate_payload(payload) -> list[tuple[str, str]]` — copy edcfc's `validate_events_payload` (must be a dict; `blocks` a non-empty list; each block a dict with non-empty `tag` string, non-empty `lines` list of non-empty strings without CR/LF and not starting with `<!--` or `@`; duplicate tags rejected; optional `provenance` dict; top-level `provenance` optional; provenance fields strings; unknown keys ignored). Do NOT reject unknown tags here (the writer checks them against `OWNED_TAGS` with a clear fix, and target 0 blocks are rejected there too).
  - `render_family(blocks, *, replace_shipped, version, newline="\n") -> str` — copy edcfc's `render_events_family`: two attribution lines, `@<tag>`, optional `REPLACE`, lines; one blank line between blocks; one trailing newline; empty blocks render `""`.
  - `write_content(payload, *, family_path: Path, rules: Rules, master_tokens: Mapping[str, set[str]] | None, master_present: bool, default_prompted_by: str | None, version: str) -> WriteResult` — validate payload (`PayloadError`); `rules_problems(rules, tags=OWNED_TAGS)` (`PayloadError`); reject blocks whose tag is not in `OWNED_TAGS` (`PayloadError`: `"unknown tag @X"`, fix `"use an owned tag from the registry"`), duplicate tag blocks, and blocks whose effective target is 0 (`PayloadError`: `"tag @X has effective target 0"`, fix `"remove the block or raise its target with edcpe.py rules target-add"`); resolve provenance per block (block provenance else top-level; `_normalize_provenance` with `prompted_by` falling back to `default_prompted_by` then `"unknown"`; require non-empty `model` and `thinking_level`; CR/LF -> space, strip); render with the existing family's dominant newline (`os.linesep` for a new file); run `validate_events_content(rendered, rules, master_tokens=master_tokens, master_present=master_present)` and raise `PayloadError` on any error-level finding (message `finding.message`, fix `"fix the content or rules so this finding clears"`); write atomically UTF-8 no BOM; refresh the shared `generated/README.md` next to the generated family folder (`family_path.parents[1] / "README.md"`) with `refresh_generated_readme`; return `WriteResult`.
  - `read_content(family_path: Path) -> ContentResult` — copy edcfc's `read_events_content`: missing -> `present=False`; BOM tolerated; parser findings (including attribution) raise `ContentError`; blocks carry tag, phrase lines (REPLACE excluded), provenance dict `{"prompted_by", "model", "thinking_level"}`; `tags` counts phrase lines per tag.
  - `refresh_generated_readme(readme_path: Path) -> None` — copy edcfc: read the asset at `Path(__file__).resolve().parents[3] / "assets" / "generated-readme.md"` and write it atomically (UTF-8 no BOM, LF? follow edcfc's bytes; copy exactly), creating parent directories; asset missing -> FileNotFoundError.

- [ ] **Step 1: Write the failing tests**

`test_content.py`: missing family -> `present: False`, empty blocks/tags; valid family -> blocks/lines/provenance/tags with REPLACE excluded; CRLF and BOM tolerated; missing/invalid attribution -> `ContentError` with the finding; unparseable text -> `ContentError`.

`test_writer.py`: `validate_payload` rejects non-dict, missing blocks, empty lines list, blank line, line starting `@` or `<!--`, embedded `\n`, duplicate tags, bad provenance fields, missing model/thinking_level; accepts minimal payload with top-level provenance. `render_family` exact output for two blocks with `replace_shipped` false/true, blank-line separation, trailing newline, custom newline `\r\n`. `write_content` on a valid profile + payload writes `Copilot-Events-<slug>.txt` at the given path (UTF-8 no BOM, LF for new file, existing CRLF preserved), refreshes `<root>/generated/README.md` byte-identical to the asset, returns counts; `default_prompted_by` fallback; top-level provenance fallback; per-block provenance override; invalid payload / unknown tag / duplicate / target 0 / rules problem / validation error raises `PayloadError` and writes nothing (existing family bytes untouched); unknown tag error message; no `edcfc` strings.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `... -m pytest tests/test_copilot_events/test_content.py tests/test_copilot_events/test_writer.py -q -m "not integration"`
Expected: FAIL.

- [ ] **Step 3: Implement `write/writer.py` and copy the README asset**

Adapt `edcfc/write/writer.py` as specified; copy the asset bytes from the sibling.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `... -m pytest tests/test_copilot_events/test_content.py tests/test_copilot_events/test_writer.py -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/scripts/edcpe/write/writer.py skills/edcopilot-copilot-events/assets/generated-readme.md tests/test_copilot_events/test_content.py tests/test_copilot_events/test_writer.py
git commit -m "feat(edcpe): add payload writer, family render and content reader"
```

### Task 7: Surgical push, profile swap and runtime git

**Files:**
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/write/runtime_git.py`
- Modify: `skills/edcopilot-copilot-events/scripts/edcpe/write/writer.py` (add push)
- Test: `tests/test_copilot_events/test_push.py`

**Interfaces:**
- Consumes: `edcpe.common.attribution` (`ATTRIBUTION_SKILL`), `edcpe.validate.checks` (`parse_events_file`), the Task 6 writer helpers.
- Produces:
  - `edcpe.write.runtime_git`: copy `edcfc/write/runtime_git.py` with `RUNTIME_COMMIT_SUBJECT = "feat: deploy copilot events custom file"` and `edcpe` in messages; same interface: `PushError`, `is_git_repo(path)`, `dirty_entries(repo_root)`, `ensure_clean(repo_root)`, `validate_co_author(co_author, repo_root)`, `commit_live_file(repo_root, live_path, co_author) -> str`, `unstage_live_file(repo_root, live_path)`.
  - `edcpe.write.writer`: `@dataclass PushResult(file_path: Path, backup_path: Path | None, bytes_written: int, blocks_written: int, commit_hash: str | None = None, unchanged: bool = False, runtime_repo: bool = False)` (copy edcfc's `EventsPushResult`); `push_family(family_path: Path, live_path: Path, backup_dir: Path, *, auto_commit: bool = True, co_author: str | None = None) -> PushResult` — copy edcfc's `push_events_family` with this skill's attribution and the same owned-region reconciliation:
    - Parse the family into owned tag renderings (tag -> block text), parse live blocks; an owned-tag live block whose attribution is absent/invalid/foreign -> `PushError` (`tag_conflict` naming tag and line); duplicate attributed live block for the same owned tag -> `PushError`; for each family block: replace the attributed live region in place if present else append at EOF (separated by one blank line); for each live attributed owned-tag block absent from the family -> remove the region and collapse the doubled blank separation; every other line preserved verbatim; dominant newline preserved; output UTF-8 no BOM; atomic write.
    - Profile swap comes from the remove-absent rule: family B has no block for an owned tag that family A had -> A's attributed live block is removed.
    - Unchanged rebuilt bytes -> no-op (`unchanged=True`, no write/backup/commit).
    - Git-backed live folder (`is_git_repo(live_path.parent)`): dirty tree refuses (`PushError`), auto-commit on requires valid single-line `co_author` (refuses otherwise), writes live atomically and commits only the live file with subject `feat: deploy copilot events custom file`, blank line, `Co-authored-by: <co_author>`; failed stage/commit restores previous live bytes (or removes a new live file), unstages, refuses; `auto_commit=False` writes without committing.
    - Non-git folder: back up non-empty existing live bytes to `<backup_dir>/EDCoPilot.SpeechExtensions.Custom.<YYYYMMDDTHHMMSS>.txt` (UTC; same-second collision `-1`, `-2`, ...); missing/0-byte live not backed up.
    - Returns `PushResult` with `blocks_written` = family block count (or 0 for no-op? edcfc uses blocks_written count of family blocks; unchanged no-op sets unchanged True and blocks_written = count of live owned blocks? Let me pin: no-op `blocks_written` = len(family blocks), `unchanged=True`, `bytes_written=0`; push success `bytes_written=len(new bytes)`, `blocks_written=len(family blocks)`.

- [ ] **Step 1: Write the failing tests**

`tests/test_copilot_events/test_push.py` (hermetic; git-backed tests use `git init` through the repo's `tests/support.py` `run_git` helper or subprocess with env `GIT_AUTHOR_*`/`GIT_COMMITTER_*` like the sibling push tests):
- Append missing block at EOF with attribution pair + tag + lines separated by one blank line.
- Replace an attributed live block in place (family rendering wins; surrounding user header and other skills' blocks preserved byte-for-byte including edcg `System-Colonization`, edcph `NPC-Phrases`, edcsc `Station-Events`, edcfc `Fleet-Carrier-Events` blocks, user tokens `@RandomShipName`, comments and blank lines).
- Remove an owned attributed block absent from the family (target 0) and collapse the blank separation.
- **Profile swap:** live holds profile A's blocks for `FSSEarthlikeWorldDiscovered` and `MiningCoreDetected` plus an edcfc block; push family B (only `FSSEarthlikeWorldDiscovered`) -> that block replaced with B's lines, `MiningCoreDetected` block removed, edcfc block untouched.
- Foreign owned-tag live block (no attribution) refuses `PushError` naming the tag and line, live bytes unchanged; duplicate attributed blocks refuse.
- Unchanged push is a no-op: no write/backup/commit, `unchanged=True`.
- Non-git backup: non-empty live backed up with UTC timestamp name, collision suffix `-1`; 0-byte/missing live not backed up; backup content equals previous live bytes.
- Git-backed: dirty tree refuses before writing; missing/multiline `--co-author` refuses when auto_commit on; commit subject `feat: deploy copilot events custom file` with `Co-authored-by: ...` trailer and only the live file staged; failed commit restores previous live bytes; `auto_commit=False` writes without commit.
- Newline/BOM: CRLF live stays CRLF, no BOM; `@EventDropAtStation - Coriolis` block round-trips and pushes.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `... -m pytest tests/test_copilot_events/test_push.py -q -m "not integration"`
Expected: FAIL.

- [ ] **Step 3: Implement `runtime_git.py` and `push_family`**

Adapt `edcfc/write/runtime_git.py` and the push half of `edcfc/write/writer.py`; change the attribution skill, commit subject and messages to `edcpe`/copilot events.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `... -m pytest tests/test_copilot_events/test_push.py -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/scripts/edcpe/write/runtime_git.py skills/edcopilot-copilot-events/scripts/edcpe/write/writer.py tests/test_copilot_events/test_push.py
git commit -m "feat(edcpe): add surgical push, profile swap and runtime-repo commit"
```

### Task 8: Filter and silence report (isolated-dimension setting simulation)

**Files:**
- Create: `skills/edcopilot-copilot-events/scripts/edcpe/validate/filter_report.py`
- Test: `tests/test_copilot_events/test_filter_report.py`

**Interfaces:**
- Consumes: `edcpe.state.rules` (`Rules`, `effective_target`, `resolve_filter_balance`), `edcpe.state.tags` (`OWNED_TAGS`, `KNOWN_FILTERS`), `edcpe.validate.checks` (`EventsBlock`, `leading_filter_names`).
- Produces in `edcpe.validate.filter_report`:
  - `@dataclass(frozen=True) SettingResult(label: str, eligible: int, total: int, silenced_tags: tuple[str, ...])`; property `percent -> int` = `(eligible * 100 // total) if total else 0`; property `percent_frac -> float` = `eligible / total if total else 0.0`.
  - `SETTING_LABELS: tuple[str, ...]` pinning the exact row order and labels:
    `("All Business ON", "All Business OFF", "Profanity ON", "Profanity OFF", "Dislikes Mining ON", "Dislikes Mining OFF", "Sweetheart Mode ON", "Sweetheart Mode OFF", "Innuendo ON", "Innuendo OFF", "Alcohol Free OFF", "Alcohol Free ON", "Vegan OFF", "Vegan ON", "Tough Love ON", "Tough Love OFF", "Crime attitude Neutral", "Crime attitude Dislikes", "Crime attitude Likes", "Commander gender Male", "Commander gender Female", "Commander gender Non-specific", "AI gender Male", "AI gender Female", "AI gender Non-specific", "Xeno stance Anti", "Xeno stance Peace", "Xeno stance Pro", "Home system In home system", "Home system Not in home system")`.
  - `simulate_settings(blocks: Sequence[EventsBlock], rules: Rules) -> list[SettingResult]` — for each label in `SETTING_LABELS` compute eligible phrase lines and silenced tags across the given blocks (each block's `phrase_lines`; total = all phrase lines). Rules:
    - All Business dimension (special, complement rule): `All Business ON` = lines whose leading filters include `allbusiness`; `All Business OFF` = lines whose leading filters do not include `allbusiness`. Other filter dimensions are ignored (favourable).
    - Boolean dimensions (single filter, two states): the state that permits the filter counts every line (e.g. `Profanity ON`, `Alcohol Free OFF`, `Vegan OFF`, `Tough Love ON`, `Sweetheart Mode ON`, `Innuendo ON`, `Dislikes Mining ON`); the restrictive state counts lines whose leading filters do not include the filter (`Profanity OFF`, `Alcohol Free ON`, `Vegan ON`, `Tough Love OFF`, `Sweetheart Mode OFF`, `Innuendo OFF`, `Dislikes Mining OFF`). Other dimensions ignored.
    - Enumerated dimensions: crime (`crime_neutral` -> Neutral, `crime_dislike` -> Dislikes, `crime_like` -> Likes), commander gender (`CMDRisMale`/`CMDRisFemale`; `Non-specific` matches only lines with no commander-gender filter), AI gender (`AIisMale`/`AIisFemale`; `Non-specific` matches only lines with no AI-gender filter), xeno stance (`XenoStance_Anti`/`_Peace`/`_Pro`), home system (`homesystem` -> In home system, `nothomesystem` -> Not in home system). A line is eligible in a state when every leading filter of the line that belongs to that dimension maps to that state (or the line carries none of the dimension's filters). Other dimensions ignored.
    - `(notranslate)` is in no dimension (never affects eligibility).
    - `silenced_tags`: sorted tag names (without `@`) of blocks with at least one phrase line and zero eligible lines under the state.
  - `filter_usage(blocks: Sequence[EventsBlock]) -> dict[str, int]` — phrase lines per leading filter name (each filter counted once per line; dedupe names per line; only names in `KNOWN_FILTERS`).
  - `planned_filter_lines(rules: Rules) -> dict[str, int]` — `resolve_filter_balance(rules, sum(effective_target(rules, tag) or 0 for tag in OWNED_TAGS))[0]`.
  - `filter_report_warnings(results: Sequence[SettingResult], total: int) -> list[str]` — `[]` when total == 0; else one string per result where `eligible == 0`, or `eligible * 20 < total` (<5%), or `silenced_tags` is non-empty:
    - with silenced tags: `"setting {label} leaves {eligible}/{total} line(s) ({percent}%) and silences {n} tag(s): {', '.join('@' + t for t in silenced_tags)}"`
    - without: `"setting {label} leaves {eligible}/{total} line(s) ({percent}%)"`
  - `render_filter_report(slug: str, label: str, rules: Rules, blocks: Sequence[EventsBlock], *, only_tag: str | None = None) -> list[str]` — returns stdout lines:
    - `edcpe: filter report: profile {slug} — {label}` (append ` (tag @{only_tag})` when `only_tag` is given)
    - if `only_tag` is given, the caller has already filtered `blocks` to that tag.
    - `edcpe: lines: {total} across {tag_count} tag(s)`
    - per filter: planned filters in plan order, then any extra used filters sorted: `edcpe: filter ({name}): {actual} line(s), planned {planned}` or for an unplanned extra `edcpe: filter ({name}): {actual} line(s), unplanned`; when there are no filters planned or used: `edcpe: filter usage: none`.
    - per setting result: `edcpe: setting {label}: {eligible}/{total} line(s) ({percent}%) — ok` or `... — WARNING` (same warning predicate as above).
    - warnings: `edcpe: warning: {text}` each, or `edcpe: no silence warnings: every setting state leaves at least 5% of lines eligible and at least one line in every tag with content`.

- [ ] **Step 1: Write the failing tests**

`tests/test_copilot_events/test_filter_report.py` (build `EventsBlock` values via `parse_events_file` on a small valid family with attribution, or construct them directly with `content_lines=[(1, "...")]`):
- All Business: two tags (one `(allbusiness)` line, one unfiltered line) -> `All Business ON` eligible 1 and silences the unfiltered tag; `All Business OFF` eligible 1 and silences the allbusiness tag; a tag with both kinds is not silenced in either.
- Profanity: `Profanity ON` eligible == total; `Profanity OFF` excludes `(profanity)`; a line with `(profanity)(innuendo)` is excluded by either OFF and counted in both `filter_usage` entries.
- Alcohol Free: ON excludes `(alcohol)`; OFF == total. Vegan, flirt/Sweetheart, innuendo, dislikes mining, tough love rows follow the same pattern.
- Enumerated: crime Neutral/Dislikes/Likes each include unfiltered lines plus the matching crime line; commander gender Non-specific excludes `(CMDRisMale)`/`(CMDRisFemale)` lines; AI gender; xeno Anti/Peace/Pro; home in/out.
- `(notranslate)` line is eligible in every row.
- `silenced_tags` sorted; total 0 -> `filter_report_warnings` == `[]`.
- Warnings: 0% -> warning; 4% (1 of 26) -> warning; 5% (1 of 20) -> no overall warning; any silently-tagged block -> warning even when overall is healthy; text format pinned.
- `filter_usage` counts once per filter per line; `planned_filter_lines` with count and percent floor; `render_filter_report` exact lines for a two-filter, two-tag scenario (header, lines, filter usage, setting rows with ok/WARNING, warnings or the no-warnings line) and the `(tag @X)` header variant.

- [ ] **Step 2: Run the test to verify it fails**

Run: `... -m pytest tests/test_copilot_events/test_filter_report.py -q -m "not integration"`
Expected: FAIL.

- [ ] **Step 3: Implement `validate/filter_report.py`**

Implement the dimension table and simulation exactly as specified; keep the row list as a module constant so the CLI and tests share it.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `... -m pytest tests/test_copilot_events/test_filter_report.py -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/scripts/edcpe/validate/filter_report.py tests/test_copilot_events/test_filter_report.py
git commit -m "feat(edcpe): add the filter and silence report simulation"
```

### Task 9: CLI family commands, status, doctor and end-to-end

**Files:**
- Modify: `skills/edcopilot-copilot-events/scripts/edcpe/cli.py`
- Test: `tests/test_copilot_events/test_cli.py`, `tests/test_copilot_events/test_status.py`, `tests/test_copilot_events/test_doctor.py`, `tests/test_copilot_events/test_end_to_end.py`

**Interfaces:**
- Consumes: config, profiles, rules, tags, attribution, checks, filter_report, writer (`read_content`, `write_content`, `push_family`), runtime_git (`is_git_repo`, `PushError`), `__version__`.
- Produces (extending `edcpe.cli`):
  - `build_parser()` gains `doctor`, `status`, `content`, `validate [--live]`, `filter-report [--tag TAG]`, `write --payload <file|->`, `push [--co-author VALUE]`.
  - `_validate(args)`: resolve profile (ProfileError -> diagnose 1); target = live custom file when `--live` else `family_file_path(env, slug)`; read `utf-8-sig` (FileNotFoundError -> `""`, OSError -> diagnose 1, UnicodeDecodeError -> `encoding` finding); load rules (RulesError -> print accumulated findings then `edcpe: <exc>` stderr, exit 1); `master_event_observations` -> `(tokens, present)`; `validate_events_content(text, rules, master_tokens=tokens, master_present=present, live=live)`; print each finding as `f"{level}: {message}"` stderr; return 1 if any error else 0.
  - `_content(args)`: resolve profile; `read_content(family_file_path(env, slug))`; `ContentError` -> print each finding `error: {message}` stderr then diagnose 1; success prints JSON `{"present": bool, "profile": slug, "family_path": str, "blocks": [{"tag", "lines", "provenance"}], "tags": {...}}` (`json.dumps(..., indent=2)` + newline); exit 0.
  - `_filter_report(args)`: resolve profile; load rules; `rules_problems(rules, OWNED_TAGS)` -> diagnose each, exit 1; `read_content` (ContentError -> findings + diagnose 1); missing family -> diagnose 1; `--tag`: strip leading `@`, refuse unknown tag (`unknown tag @X`) and an owned tag absent from the family (`tag @X has no content in the family file`), filter blocks to that tag; print `render_filter_report(...)` lines; exit 0 (warnings never change the exit code).
  - `_write(args)`: resolve profile; read payload file or stdin `-` (missing/unreadable/JSON error -> diagnose 1); load rules; `master_event_observations`; `write_content(payload, family_path=family_file_path(env, slug), rules=rules, master_tokens=tokens, master_present=present, default_prompted_by=commander_name(env), version=__version__)`; `PayloadError` -> diagnose each `(error, fix)`, exit 1; `ContentError` -> findings + diagnose 1; success prints `edcpe: wrote {blocks_written} tag block(s), {sum(tags.values())} phrase(s); file: {file_path}`; exit 0.
  - `_push(args)`: resolve profile; load rules; master observations; validate the family file first (same as `_validate` family mode); if any error -> print findings then diagnose `"refusing to push: the generated copilot family file does not validate"`, exit 1; `push_family(family, live, state_dir/backups, auto_commit=auto_commit(env), co_author=args.co_author)` catching `FileNotFoundError` -> diagnose 1 and `PushError` -> diagnose 1; print exactly one line:
    - unchanged: `edcpe: live copilot blocks already up to date ({blocks_written} block(s)); no backup or commit`
    - commit_hash: `edcpe: pushed {blocks_written} tag block(s); runtime commit: {commit_hash}`
    - backup_path: `edcpe: pushed {blocks_written} tag block(s); backup: {backup_path}`
    - runtime_repo and not auto_commit(env): `edcpe: pushed {blocks_written} tag block(s); auto-commit disabled: commit the live file in the runtime repository`
    - otherwise: `edcpe: pushed {blocks_written} tag block(s); no previous live content to back up`
  - `_status(args)`: always exit 0; lines:
    - `content root: {path} (source: {source})`
    - `edcopilot root: {path} (source: {source})`
    - `profiles: {N} profile(s), active: {slug|none|invalid (<message>)}` (catches ProfileError from `read_active_profile`)
    - determine the selected profile via `resolve_profile`; if none: `rules: not configured (no profile)`, `generated: missing (no profile)`, `live: missing (no profile)`;
    - else `rules: ...` (invalid path message / invalid first problem / configured with targeted tag count, override count, theme count, filter count, replace|supplement), `generated: ...` (missing / invalid first finding / `<N> tag(s), <M> phrase(s)`), `live: ...` (missing / in sync with generated (`<N> block(s)`) / differs from generated; owned attributed live blocks vs family renderings, conflict -> differs).
  - `_doctor(args)`: mirror edcfc doctor with `edcpe` strings and checks: python, content root, edcopilot root, custom files folder, runtime repo (git + auto-commit on/off or WARN non-git backups), speech extensions master (WARN missing), profiles (FAIL corrupt active pointer with fix; OK `<N> profile(s), active: <slug|none>`; WARN none), rules (no profile -> WARN `no profile selected`; corrupt -> FAIL with fix; valid -> OK `<path>`; configured with problems -> WARN first problem), generated (selected profile family: OK path / WARN not found), speech extensions live (WARN not found); any FAIL exits 1.
  - `test_status.py` pins the line shapes for no profiles, one active profile with rules/generated/live in sync and differing, corrupt rules, corrupt active pointer, and that status always exits 0.
  - `test_doctor.py` pins OK/FAIL/WARN lines and exit codes in a hermetic `tmp_path` EDCoPilot root (working/master/live/user custom files), non-git runtime repo WARN, missing master WARN, missing profiles WARN, corrupt profile JSON FAIL with `fix:`, corrupt active pointer FAIL, all-good exit 0.
  - `test_end_to_end.py` walks the full lifecycle in a `tmp_path` content root + EDCoPilot root with a fake master file: `profile new grumpy-sailor --label "Grumpy Sailor"` -> `rules set target_total 0`, `target-add FSSEarthlikeWorldDiscovered 2`, `target-add "Event*" 0`, `list-set personality ...`, `theme-add ... --count 2`, `filter-add allbusiness --count 1`, `filter-add profanity --count 1`, `filter-add innuendo --count 1` -> `rules targets` clean -> `write --payload` a 2-line block (`(allbusiness)...`, `(profanity)(innuendo)...`) -> `validate` clean -> `filter-report` prints warnings (Innuendo OFF / Profanity OFF / All Business OFF silence tags) -> `push` to non-git live with backup -> `validate --live` clean -> create second profile `calm-edie`, generate a different block set, push -> live now holds only calm-edie's copilot blocks while edcg/edcph/edcsc/edcfc/user lines are preserved -> `status` reports in sync for active profile.
  - `test_cli.py` pins validate/content/write/push/filter-report exit codes and stderr/stdout separation (0/1/2), missing family handling, `--profile` override, invalid payload JSON, and the push output lines.

- [ ] **Step 1: Write the failing tests**

Write the four test files described above; they fail until the handlers exist.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `... -m pytest tests/test_copilot_events/ -q -m "not integration"`
Expected: FAIL (missing parser commands/handlers).

- [ ] **Step 3: Implement the handlers and parser additions**

Copy the edcfc CLI family handlers (`_validate`, `_content`, `_write`, `_push`, `_status`, `_doctor`, status helpers) and adapt to profiles (`resolve_profile`, `family_file_path(env, slug)`), master tokens only, filter-report, and the `edcpe` strings/output lines above.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `... -m pytest tests/test_copilot_events/ -q -m "not integration"`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/scripts/edcpe/cli.py tests/test_copilot_events
git commit -m "feat(edcpe): add family CLI commands, status, doctor and end-to-end flow"
```

### Task 10: SKILL.md, references and assets

**Files:**
- Create: `skills/edcopilot-copilot-events/SKILL.md`
- Create: `skills/edcopilot-copilot-events/references/format.md`, `audit.md`, `workflow.md`, `interview.md`, `writing-brief.md`, `review.md`, `lore-sources.md`
- Create: `skills/edcopilot-copilot-events/assets/rules-example.json`, `assets/reviewer-prompt.md`
- Test: `tests/test_copilot_events/test_skill_md.py`, `tests/test_copilot_events/test_references.py`, `tests/test_copilot_events/test_assets.py`

**Interfaces:**
- `SKILL.md`: frontmatter `name: edcopilot-copilot-events`; `description` (third-person triggering conditions naming copilot events, ship AI/Edie personality, event phrases, speech extensions, speaker filters, filter/silence report, personality profiles, EDCoPilot, Elite Dangerous, validate, review, push, replace, update, top-up, custom); `license: GPL-3.0`; `compatibility: Requires Windows (EDCoPilot), Python 3.14+, and git`; `metadata.version: "3.2.0"`. Body < 500 lines with the eleven `##` sections in order: `Setup`, `Process`, `Resume rule`, `Interview`, `Preview gate`, `Filter report`, `Independent review`, `Write and push`, `Commit conventions`, `Human gates`, `References`.
  - Setup: env table (`EDCPE_CONTENT_ROOT`/`EDCG_CONTENT_DEFINITIONS_ROOT`/cwd; `EDCPE_EDCOPILOT_ROOT`/`EDCG_EDCOPILOT_ROOT`/config/`C:/EDCoPilot`; `EDCPE_STATE_DIR`; `EDCPE_AUTO_COMMIT`; `EDCPE_PROFILE` + `--profile`), doctor/status/content first, master read-only, close EDCoPilot before push.
  - Process: 11 numbered steps: Resume and check environment; Interview; Rules; Preview gate; Compose; Write; Validate; Filter report; Independent review loop; Review gate and push; Commit, push, restart and test. Name the commands inline (`edcpe.py doctor`, `profile list`, `profile new`, `profile use`, `rules show`, `rules set`, `rules list-set`, `rules target-add`, `rules target-remove`, `rules targets`, `rules theme-add/edit/remove`, `rules filter-add/edit/remove`, `status`, `content`, `write --payload`, `validate`, `validate --live`, `filter-report`, `push --co-author`).
  - Resume rule, Interview (four phases), Preview gate (samples per major tag/theme/filter, filter-mix approval), Filter report (relay every warning; human decides), Independent review (max 3 rounds, fresh reviewer, inputs incl. filter-report, fallback), Write and push (payload, top-up, profile swap, push/backup/runtime commit, EDCoPilot closed), Commit conventions (content repo subject `feat: copilot events — <summary>` / `fix: copilot events — <summary>`, trailer; runtime commit by push), Human gates, References table linking all seven references and three assets.
- `references/format.md` must document: the 333-tag ownership summary and audit pointer; plain shape (no voice tags); the 21 filters in a table with EDCoPilot setting bindings and All Business special semantics; filter plan/quota semantics and `filter_count`/`filter_unplanned`/`filter_position`; allowed tokens formula (31 wiki globals, per-tag wiki tokens, filtered master snapshot tokens, master observation with exclusions; `$` part of token name; case-insensitive) and the writing rule; delivery tokens forbidden; user-defined tokens out of scope; attribution pair verbatim; REPLACE global option; no `{N}`, no `UPDATEDB`, no `[example]`; encoding/line endings; canon meta terms; duplicate/count rules; master read-only quirks; the complete validation-code table (every code including `delivery_token_forbidden`, `filter_unplanned`, `filter_count`) and levels/live mode; links to audit.md/writing-brief.md.
- `references/audit.md` must document: coverage matrix (21 wiki groups + counts = 209 unique), the excluded non-Edie table (the 4 wiki tags + 3 master-only control/liner tags with reasons), the included master-only extras list (35) and spelling/alias notes (`@MurderedNthTimeToday`, both `Canonn`/`Cannon` spellings, `@FSSSignalCountAnnouncement` wiki-only), the 90 `@Event<SampleName>` tags (source folder, `@EventFrameShiftDriveCharging` shared, `@EventFSDCooldownComplete` vs `@EventFrameShiftDriveCooldownComplete`), out-of-scope surfaces (associate, friend/date variants, user-defined tokens, squadron carrier tags with backlog note), snapshot dates.
- `references/workflow.md` must document: env resolution chains, paths table, profile slug rules and resolution precedence, `--profile` placement, rules schema block and defaults, targets/themes/filters balance rules (`floor` percents, mixed filters allowed, overlap), the filter report model and output lines, commands table with exit codes, payload shape, write/read, push/profile-swap/surgical merge/runtime repo/backups/output lines, top-up preconditions and provenance ruling, status/doctor lines, closed-before-push/restart/test gate, git flow, and that every env var the code reads is documented.
- `references/interview.md`: four phases in order (`## PHASE 1: PROFILE & UPDATE MODE`, `## PHASE 2: PERSONALITY & CONTENT PLAN`, `## PHASE 3: TONE, LANGUAGE & LORE RULES`, `## PHASE 4: PREVIEW`), pre-fill from `profile list`/`rules show`/`content`, one phase at a time, persistence commands, qualitative-to-quota mapping guidance (examples "mostly all business but sometimes toughlove and profanity", "almost always profanity and innuendo"), `target_total` 5 recommendation and `Event*`→0 example, packet of commands to run, preview gate samples incl. one per planned filter, never invent lore facts.
- `references/writing-brief.md`: make-sense checklist per event group; personality voice; special-shape tags (`@DefaultCommanderAddress`/`@AdditionalCommanderAddress*` names, `@InsultsFor*`/`@InsultAdjectives` fragments, `@Crime_stationTamperingMinor` gerund description, `@PowerSalute_*`/`@PowerComment_*`, `@Event*` one-liners, `@EventDropAtStation - Coriolis` style names); token substitution fitness; documented + master-observed event tokens only, no `STYLE`/emote/helper tokens; filter mix spread across tags; theme pacing; no duplicates; ASCII; canon as reality; good and bad examples (bad examples show `(STYLE:...)` rejection, unplanned filter, `{N}`, "game"/"player" canon meta).
- `references/review.md`: reviewer dispatch, inputs (profile rules, `rules targets`, `filter-report`, family file, format/writing-brief/lore-sources/audit), checklist (personality, event fit, special shapes, tokens, no delivery tokens, filter plan/mix spread, theme balance, near-duplicates, tone, banned words, canon), severities, verdicts, max 3 rounds, fallback.
- `references/lore-sources.md`: where Elite Dangerous lore facts may come from (this profile's rules/lore_sources, the context repository, play history, stable canon), what must never be invented, and the no-user-defined-tokens note.
- `assets/rules-example.json`: the exact default rules document (12 keys in schema order, `target_total: 5`, empty lists, `replace_shipped: false`, `canon_as_reality: true`, `language: "English"`), no first-person voice, no example creative content.
- `assets/reviewer-prompt.md`: fill-in template with placeholders `<profile-slug>`, `<rules-file>`, `<rules-show-output>`, `<rules-targets-output>`, `<filter-report-output>`, `<generated-file>`, `<format-reference>`, `<writing-brief-reference>`, `<lore-sources-reference>`, `<audit-reference>`; finding fields `Severity`, `Tag`, `Line`, `Issue`, `Fix`; severities `Critical`/`Important`/`Minor`; `Verdict: PASS` / `Verdict: CHANGES REQUIRED`; checks: every tag block, plain lines (no voice tags), personality, event fit, special shapes, token fitness, delivery tokens, filters (leading chain, the 21, plan/quotas, mix spread), near-duplicates, theme balance, canon as reality, tone, banned words, probability, ASCII.
- Tests:
  - `test_skill_md.py`: frontmatter fields, name == folder, activation keywords, license, compatibility, metadata.version == `3.2.0`, body < 500 lines, eleven sections in order, every linked reference/asset exists, Process names the 11 steps and every listed command is registered in `build_parser`, documented flags accepted, no `skyrunner`/`ii-42` strings.
  - `test_references.py`: one class per reference pinning the content points above (including every validation code, env var, command, filter name, filter-report row labels, audit exclusions, interview phase headings, writing-brief special shapes and bad-example markers), every relative markdown link resolves.
  - `test_assets.py`: assets exist/non-empty, no identity strings anywhere in the skill folder, rules-example is the exact defaults document and `load_rules`+`rules_problems` clean, reviewer prompt placeholders/fields/severities/verdicts/checks, and generated-readme matches the current shared template bytes (the shared five-skills template update and its new-row assertions belong to Task 11).

- [ ] **Step 1: Write the failing tests**

Write `test_skill_md.py`, `test_references.py`, `test_assets.py` pinning the content above (they fail: files missing).

- [ ] **Step 2: Run the tests to verify they fail**

Run: `... -m pytest tests/test_copilot_events/test_skill_md.py tests/test_copilot_events/test_references.py tests/test_copilot_events/test_assets.py -q -m "not integration"`
Expected: FAIL.

- [ ] **Step 3: Write SKILL.md, the seven references and the three assets**

Follow the sibling docs' style: each reference is the single home for its subject, SKILL.md stays a short spine linking to them, ASCII content lines in examples, no `edcfc`/`edcsc` strings except where naming sibling skills as out-of-scope families (allowed), no author identity.

- [ ] **Step 4: Run the tests and `skills-ref validate`**

Run: `... -m pytest tests/test_copilot_events/ -q -m "not integration"`
Run: `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/skills-ref.exe" validate skills/edcopilot-copilot-events`
Expected: all PASS; skills-ref clean.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-copilot-events/SKILL.md skills/edcopilot-copilot-events/references skills/edcopilot-copilot-events/assets tests/test_copilot_events
git commit -m "docs(edcpe): add SKILL.md, references and assets"
```

### Task 11: Repo integration, shared template, versions, docs and full verification

**Files:**
- Modify: all five `skills/*/assets/generated-readme.md` (byte-identical update)
- Modify: `skills/edcopilot-system-content/SKILL.md`, `scripts/edcg/__init__.py`, `scripts/edcg/content/custom_file.py`; `skills/edcopilot-canned-phrases/SKILL.md`, `scripts/edcph/__init__.py`; `skills/edcopilot-space-station-chatter/SKILL.md`, `scripts/edcsc/__init__.py`; `skills/edcopilot-fleet-carrier-chatter/SKILL.md`, `scripts/edcfc/__init__.py` (version 3.2.0)
- Modify: `skills/edcopilot-copilot-events/SKILL.md` (already 3.2.0), `scripts/edcpe/__init__.py` (already 3.2.0)
- Modify: `README.md`, `CONTRIBUTING.md`, `docs/backlog.md`, `.github/workflows/ci.yml`
- Modify: `tests/test_version_alignment.py`, `tests/test_assets/test_generated_readme.py`
- Test: the whole hermetic suite + `skills-ref validate`

**Interfaces:**
- Shared `generated/README.md` template (all five byte-identical): update "all four skills" -> "all five skills"; add `context/copilot-events/` mention and the family row `EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<profile>.txt` (edcpe, copilot events, one file per personality profile) -> `EDCoPilot.SpeechExtensions.Custom.txt`; add `edcpe.py push` surgical-merge text (profile swap replaces/removes the skill's attributed blocks, preserves other lines, runtime commit/backup semantics); manual-copy note for profile files; "five speech-extension family files"/"five skills" wording (keep the existing "four speech-extension family files" phrase updated consistently).
- Versions: set `RELEASE_VERSION = "3.2.0"` in `tests/test_version_alignment.py`, add `"edcopilot-copilot-events"` to `SKILL_NAMES`, add `test_copilot_events_version_strings_are_aligned` (`edcpe.__version__ == "3.2.0"`); update each skill's `SKILL.md` `metadata.version`, `__init__.__version__` and `edcg.content.custom_file.VERSION` to `3.2.0`.
- `tests/test_assets/test_generated_readme.py`: add the edcpe scripts dir to `sys.path`; import `edcpe` cli and refresh; assert five assets byte-identical; assert the new substrings (`Copilot-Events-<profile>.txt`, `edcpe.py push`, `context/copilot-events/`, `all five skills`, `five speech-extension family files`, "profile"); extend the idempotence test to create `context/copilot-events/profiles/demo.json` + family write payload via `edcpe` CLI and assert the README bytes stay identical and sibling families untouched.
- `README.md`: new Available skills entry `### edcopilot-copilot-events` with description, use-when bullets (personality for my Edie, event phrases for my ship AI, filter/silence report, swap personalities, top-up/review/push), requirements note (`edcpe` stdlib-only), usage paragraph, skill structure tree entry.
- `CONTRIBUTING.md`: layout adds `context/copilot-events/` (profiles + active pointer) and `generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<profile>.txt`; five-skills wording where it enumerates skills/families; the live-file family list gains the copilot-events family.
- `docs/backlog.md`: add a shipped record section "Copilot events skill (2026-12-29) — shipped, 3.2.0" summarizing the skill, 333 tags, profiles, filter plan/report, audit exclusions; add backlog items: (a) squadron carrier events (`@SquadronCarrier*`, `@SquadonCarrierExitFireZone`) handled separately; (b) STYLE/emote delivery tokens (`<STYLE:...>`, `<LAUGH>`, `<SIGH>`, `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`, `<YAWN>`) after verifying with the EDCoPilot developers how they behave across speech providers; update the "Additional skills" item to note the fifth skill and that code stays self-contained (shared library remains backlog).
- `.github/workflows/ci.yml`: add smoke checks `python skills/edcopilot-copilot-events/scripts/edcpe.py version`, `--help`, `profile --help`.
- Verification: full hermetic suite (`tests/ -q -m "not integration"`), `skills-ref validate skills/*` for all five, `git status` clean after commits.

- [ ] **Step 1: Write the failing/updated shared tests**

Update `tests/test_version_alignment.py` and `tests/test_assets/test_generated_readme.py` first; run them to see the expected failures (version mismatch, asset mismatch, missing new substrings).

- [ ] **Step 2: Update the shared README template bytes in all five skills**

Copy the updated template to every `skills/*/assets/generated-readme.md` (byte-identical).

- [ ] **Step 3: Bump versions, update README/CONTRIBUTING/backlog/CI**

Apply the edits above.

- [ ] **Step 4: Run the shared tests, the full suite and skills-ref**

Run: `... -m pytest tests/test_version_alignment.py tests/test_assets/test_generated_readme.py -q -m "not integration"`
Run: `... -m pytest tests/ -q -m "not integration"`
Run: for each skill dir: `"F:/Users/Ian/Development/EDCoPilot-customization/edcopilot-customization-skills/.venv/Scripts/skills-ref.exe" validate <dir>`
Expected: all PASS; skills-ref clean; existing sibling tests (edcg/edcph/edcsc/edcfc) still pass.

- [ ] **Step 5: Commit**

```bash
git add skills README.md CONTRIBUTING.md docs/backlog.md .github/workflows/ci.yml tests
git commit -m "chore(release): add edcopilot-copilot-events and align the bundle at 3.2.0"
```

### Task 12: Skill dry-run evaluation (skill-creator) and fix pass

**Files:**
- Read: the whole skill folder; no repository files changed unless fixes are needed (then committed in the skill folder).
- Workspace: a temporary directory under `C:\Users\Ian\AppData\Local\Temp\opencode\` (outside the repository).

**Steps:**
- [ ] **Step 1: Build an isolated dry-run root and fake EDCoPilot root**

Create a temp content root + EDCoPilot root (`working/EDCoPilot.SpeechExtensions.txt` with a few owned-tag samples, `User custom files/EDCoPilot.SpeechExtensions.Custom.txt` with synthetic edcg/edcph/edcsc/edcfc blocks and user tokens, settings-free) and three realistic prompts:
  1. "Create a copilot personality for my Edie that is mostly all business but sometimes uses tough love and profanity."
  2. "Make me a drunk-sailor ship AI that almost always uses profanity and innuendo; keep the event phrases in my speech extensions."
  3. "Top up my existing grumpy-sailor personality profile's exploration events."

- [ ] **Step 2: Run each prompt with a fresh-context subagent using the new skill**

Point each subagent at the skill folder (`skills/edcopilot-copilot-events/SKILL.md`) and the temp root via `EDCPE_CONTENT_ROOT`/`EDCPE_EDCOPILOT_ROOT`; record triggering, workflow order (doctor/status/resume, interview phase order, rules persistence, preview gate before generation, write/validate, filter-report warnings relayed, reviewer role, push gated), output quality and token/filter/theme adherence. Keep the outputs in the temp dir; do not commit them.

- [ ] **Step 3: Fold findings back and re-run the affected tests**

Fix any skill gaps (docs, validation, CLI) in the skill folder with the matching tests updated; re-run the full hermetic suite and `skills-ref validate`.

- [ ] **Step 4: Commit fixes (if any)**

```bash
git add skills/edcopilot-copilot-events tests/test_copilot_events
git commit -m "fix(edcpe): fold skill dry-run findings back into the skill"
```

### Task 13: Whole-branch review, final verification and handover

**Files:**
- No new files; verify the branch.

**Steps:**
- [ ] **Step 1: Generate the whole-branch review package**

Use the fleet-carrier baseline commit `14986ae` as the merge base: write `git log --oneline 14986ae..HEAD`, `git diff --stat 14986ae..HEAD` and `git diff -U10 14986ae..HEAD` to a unique file under the plan workspace, then dispatch the final whole-branch reviewer (fresh context, deepseek v4.1 flash only) with the spec, the review package, and the deferred-minor/parked ledger lines.

- [ ] **Step 2: Fix any whole-branch findings**

Dispatch ONE fix subagent with the complete findings list, then one scoped re-review; adjudicate residuals in the ledger.

- [ ] **Step 3: Final verification**

Run the full hermetic suite, `skills-ref validate` on all five skills, `git status` (clean), and `git log --oneline 14986ae..HEAD` (review the commits). Confirm no commit was made in any context repository or outside the worktree, and the worktree branch is `feat/edcopilot-copilot-events`.

- [ ] **Step 4: Hand over**

Report to the human: branch/worktree path, commit list, test summary, skills-ref result, rulings made (audit exclusions incl. the 3 master-only control/liner tags, builder-check clarifications, any fix-loop rulings), backlog items added (squadron carriers, STYLE/emote tokens), and a suggested fresh-context UAT prompt. Do not merge to `main` or push remotes.
