# Backlog

Open work for this repository, split by release. Each item is a **seed for the
superpowers process**: when picked up, it starts with brainstorming (unless the
diagnosis is already complete and the fix is a small change), then a plan under
`docs/superpowers/plans/`, then subagent-driven execution.

Items marked **(gate)** must pass before tagging `v1.0.0` but are execution
gates, not code changes.

---

## Before 1.0 — bugs and issues to resolve

All eight items below were resolved by the pre-1.0 fixes batch (commits
`aa02995`…`8d8bdbc`, 2026-11-11; see `docs/superpowers/plans/2026-11-11-pre-1-fixes.md`
and the SDD ledger for the full record). They are kept here as the resolution
record until the `v1.0.0` tag.

1. ~~Journal directory discovery~~ — **resolved** (`aa02995`): `EDCG_JOURNAL_DIR`
   override validated for `Journal.*.log`; doctor reports the resolved journal
   path as `OK`/`WARN` (a WARN never fails doctor); env-var documented and
   guard-tested; the `gather_facts` wiring is pinned end-to-end.
2. ~~Bounds keys matching no tag kind~~ — **resolved** (`2bb83a8`): warning
   findings at kind and station level, base-level pass included; the live
   content's inert keys are asserted by the integration test. The affected
   live rules files will NOT be corrected: the old content repository is being
   archived and the v1 live run uses a freshly bootstrapped repository, so the
   inert keys never reach the new workflow (human decision, 2026-11-12).
3. ~~markdb missing custom file~~ — **resolved** (`35d7580`): exit 1 naming the
   expected file and the resolved root, before any mutation; docs updated.
4. ~~Exit-code semantics at the edges~~ — **resolved** (`fa3fd57`): refused or
   unresolved actions exit 1; `push_status` gains `nothing_to_push`; the
   predicate keys off `push_status`. `--no-merge --push` is rejected at the
   parser (exit 2, `8d8bdbc`). Merge-failure-without-`--push` exits 0 by policy.
5. ~~`Config.edcopilot_root` second authority~~ — **resolved** (`222d538`): field
   removed; a surviving production reader and an env-blanking bug in
   `resolve_runtime_root` were found and fixed; test fixtures migrated.
6. ~~`os.access(W_OK)` unreliability~~ — **resolved** (`015dc15`, `8d8bdbc`):
   real write probe with a unique `mkstemp` name, `finally` cleanup separated
   from the write-failure verdict, deterministic tests including the
   `mkstemp` PermissionError path.
7. ~~Docs accuracy sweep~~ — **resolved** (`0e088ac`): CONTRIBUTING counts
   removed (guarded), update-interview duplication fixed (guarded) and
   taxonomy completed.
8. ~~`skills-ref` pin~~ — **resolved** (`bc5e90d`): CI pins the install to
   commit `83021e2be457a9b6679148719c1f6074f0ad975e`, validated locally.

### Live-run UX fixes (2026-11-15) — shipped, one gate left

The first agent-driven live run failed before `validate-definition`: the
interview reference was skipped, the payload schema was invented, wrong types
answered as tracebacks, and the retry loop ended the session (the chain is
recorded in `docs/live-run-checklist.md` §F; plan
`docs/superpowers/plans/2026-11-15-live-run-ux-fixes.md`). The five fixes that
answer it are shipped on this branch:

- aggregated payload diagnosis — every missing or wrong-typed field in one
  `error:`/`fix:` message on stderr, exit 2, never a traceback;
- `--dossier-file` / `--rules-file` / `--all-rules-file` on
  `validate-definition`, `--dossier-file` / `--rules-file` on
  `save-definition`, so documents need not be embedded in JSON;
- the worked per-system `rules.toml` in `references/rules.md`, tested against
  `validate_definition`;
- the spine's step 3-5 pointers and the rules `read this when` row;
- `save-definition` staging exactly its own files plus the first-save
  house-rules ride-along, with `files_changed` read back from the commit itself
  so an add git refused cannot be over-reported.

Two notes from the final review wave (same branch):

- **Follow-up candidate:** `markdb`'s stdin payload is the last one exempt from
  `_require_fields`, so `{"tags": 5}` reaches the domain layer instead of
  failing at the reader with an `error:`/`fix:` pair.
- **Cleanups shipped:** `save_definition`'s docstring now states its commit
  contract (always commits when the content root is a repository; a tracked,
  modified `all.rules.toml` is deliberately left dirty for its own commit),
  `GitRepo.is_untracked`'s docstring matches what it answers, and the
  `all.rules.toml` literal is the single `ALL_RULES` constant.

Release versioning is semver with `alpha.N` pre-releases until 1.0.0
(alpha.1 = the 2026-11-15 UX-fix batch, `8de3a44`; alpha.2 = next-step hints;
alpha.3 = status, sequencing and the provenance-version alignment;
alpha.4 = the live-run gate findings batch, 2026-12-17).

### Live-run gate findings (2026-12-17) — shipped

The first full gate run (session "Bleia Eohn OB-K b1-8 colonization content",
2026-12-16) exercised the whole workflow and surfaced five findings at the
boundaries: where writes land, how review branches are offered, and what the
provenance marker says. The fixes that answer them are shipped on this branch:

- **G1 (root semantic):** `EDCG_EDCOPILOT_ROOT` / `roots.edcopilot` name
  EDCoPilot's root (the install directory), and the skill derives the
  custom-files folder as `<root>\User custom files`, refusing when that child is
  missing. The old meaning (a value that is itself the custom-files folder) is
  diagnosed, not reinterpreted.
- **G2 (branch offer):** `init`'s `next:` hint names the branch-for-review
  offer; `start_branch` reports a non-repo runtime root as a stderr `warning:`
  line.
- **G3 (marker authors):** the provenance marker becomes one line with a
  structured body: `generator`, `version`, `prompted-by` (the content repo's
  `[commander] name`, or `unknown`), `authored-by` (the optional `model`
  payload field, or `unknown`) and `timestamp`.
- **G4 (commit hygiene):** `write_content` stages only the custom file, mirroring
  `save-definition`'s commit hygiene.
- **G5 (line endings):** received text is normalised `\r\n` → `\n` before the
  writer applies its own newline policy, so a payload carrying CRLF can no longer
  double them.

**Open question:** the env-var provenance (who set `EDCG_EDCOPILOT_ROOT` outside
OpenCode, and why) is pending the human's recollection; the diagnosis is recorded
in the design spec, not here, until the human answers.

**(gate)** The fresh-session rerun is the remaining item before `v1.0.0`. The
failed run was not salvaged and the content repository was reverted to
`219b17f`, so the live-run gate is a complete `docs/live-run-checklist.md` pass
on a freshly bootstrapped repository, exercising `init --co-author`, the file
flags and the aggregated error message end to end.

### Workflow status and sequencing (2026-11-15) — shipped, same gate

The second answer to the same failure, on the same branch (design
`docs/superpowers/specs/2026-11-15-status-sequencing-design.md`, plan
`docs/superpowers/plans/2026-11-15-status-sequencing.md`):

- `edcg.py status [--system <name>]` prints the workflow checklist derived from
  the repository and files only — the config, `systems/`, the custom file and
  its `UPDATEDB` markers, and git history — as prose on stdout, exit 0 in every
  state, so a report is never read as a stop signal.
- `writing-brief-data`, `validate-content`, `write-content`, `rewrite-tag` and
  `markdb` (add and remove) refuse with exit 1 when the dossier and rules pair
  is missing; the refusal names the missing step, the cost and the override, and
  `--allow-no-definition` lets a human-directed skip proceed with the same cost
  restated as a `warning:` block on stderr. `markdb` reads the system from each
  tag line, so a kind that declares no system part is exempt: a systemless
  marker is never stranded.
- `layout.has_definition` single-homes the definition predicate for the gate,
  `status` and the next-step hints. `save_definition`'s `is_new` still checks
  `.exists()` on the same pair; adopting the predicate there is a deferred
  follow-up (they can differ only where a directory sits at one of the paths).
- Every version string — `SKILL.md` metadata, `edcg.__version__` and the
  provenance `VERSION` — reads `1.0.0-alpha.3`.

Provenance markers written from `1.0.0-alpha.3` onward carry that release
version; markers from earlier builds carry `0.1.0` and still validate, because
`PROVENANCE_RE` matches the comment format, not the version. A rewritten block
therefore moves the marker's version field by design, not by tampering. The
live-run checklist runs `edcg.py status` after `init` and after each gate, and
records the refusal-and-skip rule before the content steps.

### Per-family target counts (2026-12-22) — shipped, canned-phrases 1.1.0

> **2.0.0 note:** the `install` command these entries describe was removed in
> 2.0.0 and replaced by `write` (payload → generated family file) and `push`
> (family file → live custom file). The schema and resolver facts below are
> unchanged; only the command surface moved.

The canned-phrases skill's rules file stored ONE `target_total` applied to
every NPC phrase tag; the player wants different counts per tag family (20
generally, 50 for `CruiseLinerSCPatrol*` / `PassengerLinerPassthrough*`),
remembered across runs. Shipped on this branch as `edcopilot-canned-phrases`
1.1.0:

- the rules schema gains an eleventh key, `target_overrides`: an ORDERED list
  of `{"pattern": <str>, "count": <int>}` objects, placed immediately after
  `target_total`; the list's order IS the precedence. A pre-1.1 (ten-key)
  file loads with the empty list and behaves exactly as before.
- ONE resolver — `Rules.effective_target(tag)` / `Rules.matched_override(tag)`
  in `edcph/state/rules.py` — is the single source of truth for "how many
  phrases does this tag want?": case-insensitive fnmatch glob (both sides
  lowercased, compared with `fnmatchcase`, never `fnmatch`, whose
  `os.path.normcase` differs by platform), first matching pattern wins, else
  `target_total`, else None (nothing to check). The validator's count check
  asks it, so any future top-up logic shares the same answer.
- the CLI gains `rules target-add <pattern> <count>`,
  `rules target-remove <pattern>` and `rules targets`; `target_overrides` is
  deliberately NOT a `rules set` key. Exit codes stay uniform (0 success, 1
  refusal, 2 usage): a negative count is a diagnosed refusal and a malformed
  one a usage error, exactly as `target_total` already behaved.
- top-up stays ADDITIVE and never trims, now scoped per EFFECTIVE count; the
  validator's "target_total is not set" warning fires only when the default is
  null AND there are no overrides, so a default-only file is unchanged.

### Intrinsic `@Associate` scoping + pools descope (2026-12-22) — shipped, canned-phrases 1.1.0

> **2.0.0 note:** the `install(payload, custom_file, state_dir)` signature
> described in the last bullet was replaced in 2.0.0 by
> `write_family(payload, family_path)` and `push_family(family_path, live_path,
> backup_dir)`. The scoping and schema facts below are unchanged.

The 1.1.0 rules schema persisted a `managed_tags` key: the installer recorded
every tag it wrote, and the validator scoped its count/ASCII checks to that
list. The player ruled that scoping should be intrinsic instead — a block is
in scope iff it carries at least one `@Associate:` line — and 1.1.0 ships it.
In a follow-up ruling the owner descoped the custom-token variety mechanism
entirely, so the `pools`/`pool_provenance` schema keys, the `pool-add`/
`pool-remove`/`pools` CLI subcommands, the payload's `pools` key, and the
whole collision check (it existed only to police pool tag names) are gone:

- the rules schema drops `managed_tags`, `pools`, and `pool_provenance`
  (eleven keys → eight); pre-1.1.0 files carrying any of them load through
  the unknown-key tolerance and drop on the next save — no migration code;
- the count and ASCII checks scope intrinsically: a block with ≥1
  `@Associate:` line is tracked, everything else (sibling-skill content,
  hand-written bare `@tag` blocks, the shape old pool blocks had) is out of
  scope;
- token resolution is flat: a `<token>` resolves to a master-file token or a
  custom-file tag (plus the EDCoPilot core built-ins derived from the master
  file); the pool-member expansion and recursive nesting check are gone with
  the mechanism;
- the collision check is deleted outright: with pools gone there are no pool
  tag names to police, and duplicate tag names within the custom file were
  already tolerated by design (the EDCoPilot master file itself reuses names
  — `wastex2`);
- install no longer writes the rules state and no longer takes a `rules_path`
  parameter (the signature is back to the founding plan's
  `install(payload, custom_file, state_dir)`); `rules set managed_tags`,
  `rules set pools`, and `rules set pool_provenance` are now unknown-key
  usage errors (exit 2), and the pool subcommands are unregistered (argparse
  rejects them, exit 2).

### Generated-output separation (2026-12-23) — shipped, 2.0.0

The breaking release: both skills author only into the context repository they
run in (`context/` + `generated/`) and deploy to EDCoPilot's live file only via
an explicit `push`. Design spec
`docs/superpowers/specs/2026-12-23-v2-generated-output-design.md`, plan
`docs/superpowers/plans/2026-12-23-v2-generated-output.md`:

- **Content-root layout (edcg):** the authored designs move from `<root>/systems/`
  to `<root>/context/systems/`; `init` now writes `context/systems/` plus
  `generated/` plus the skill-written `generated/README.md`. A pre-2.0 root
  (top-level `systems/` or `phrases/`) is refused with a migration hint, never
  read or migrated automatically.
- **Generated family files:** edcg authors into
  `generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt` and
  edcph into `.../NPC-Phrases.txt`. The destination folder's name *is* the live
  file's basename, so the family-to-destination mapping stays structural. The
  live custom file changes only via `push` or a documented manual copy.
- **`push` (new, both skills):** a surgical merge into the live file, backing
  the previous live file up first. edcg's `push --system <name>` is
  system-scoped: blocks written in the current two-line attribution shape
  (which carries no `system=` field) select by tag-name containment — a
  case-insensitive substring of the tag line; only legacy
  `<!-- provenance: … -->` markers that carry `system=<slug>` select by exact
  slug. edcph's `push` is family-scoped. Push commits `edcg: deploy <system>`
  in the runtime repo when it is a git repo; the content repo must not gain a
  commit from push.
- **edcph command surface:** `install` is removed (breaking); `write` renders a
  payload into the generated family file and `push` deploys it. edcph stays
  stdlib-only — no git, no subprocess — so its `NPC-Phrases.txt` is committed by
  the agent as an explicit workflow step.
- **edcg `write-content` retarget:** it appends to the generated family file
  and commits the **content** repo (subject unchanged: `edcg: content
  <system>`); `get-content`/`rewrite-tag` follow the retarget. It renders the
  two-line attribution pair — `<!-- Prompted-By: <commander>` (from config
  `commander_name`) and `<!-- Authored-By: 🤖 OpenCode
  (<model>#<thinking_level>) using edcopilot-system-content@<version>` — and
  drops `system=`. Legacy closed `<!-- provenance: … -->` markers still parse
  (`PROVENANCE_RE` matches the format, not the version), while the pair is
  recognised by `_is_provenance_comment_line`.
- **Dossier declaration contract:** a rules file's `dossier` value is a path
  relative to the content root. The resolver accepts the canonical
  `context/systems/<slug>.md` form, the bare `<slug>.md` shorthand, and the
  pre-v2 `systems/<slug>.md` spelling (backward compatibility).
- **Version 2.0.0** in all version strings (both SKILL.md metadata, both
  `__init__.py`, `edcg.content.custom_file.VERSION`).
- **Two-line attribution (2026-12-24):** both skills' family files now render
  the `<!-- Prompted-By: …` / `<!-- Authored-By: 🤖 OpenCode
  (<model>#<thinking_level>) using <skill>@<version>` pair, replacing edcg's
  single-line `<!-- provenance: … -->` marker and dropping `system=`. Legacy
  closed markers remain consumable; `base.toml`'s dead `[provenance]` pattern
  section is kept and documented inert with a dual-shape pattern (no code reads
  it). Design + plans under `docs/superpowers/`.

### Space station chatter rename + station events family (2026-12-27) - shipped, 3.0.0

The third skill is renamed `edcopilot-space-station-chatter` (from
`edcopilot-space-chatter`) and gains a second family, SpeechExtensions station
events (34 owned station-event tags in `Station-Events.txt`, surgical push into
the shared `EDCoPilot.SpeechExtensions.Custom.txt`). Design spec
`docs/superpowers/specs/2026-12-27-space-station-chatter-design.md`, plan
`docs/superpowers/plans/2026-12-27-space-station-chatter.md`:

- **Rename:** the skill folder, `name:`, `SKILL_NAME` and docs become
  `edcopilot-space-station-chatter`; the Space Chatter behaviour, CLI, state
  paths and whole-file push are unchanged.
- **Station-events family:** a complete second workflow in the same
  self-contained stdlib-only skill — `edcsc.py events rules ...` state, a
  34-tag format, validation, writer (`Station-Events.txt`), `events content`
  reader, surgical push (preserve edcg/edcph/user lines, refuse
  `tag_conflict`), `events status` and shared `doctor` checks, plus four events
  references, two events assets and the documented interview/preview/review
  gates.
- **Shared template and docs:** all three skills ship byte-identical
  `generated/README.md` templates with the Station-Events family row and
  `edcsc.py events push`; README, CONTRIBUTING, backlog and CI updated;
  SKILL.md keeps the ten-section spine under 500 lines.
- **Version 3.0.0** across all three skills: all release version strings are
  aligned at `3.0.0` (each skill's SKILL.md `metadata.version` and its
  `__version__`, plus `edcg.content.custom_file.VERSION`).

### Fleet carrier chatter skill (2026-12-28) - shipped, 3.1.0

The fourth skill, `edcopilot-fleet-carrier-chatter`, adds the
fleet-carrier-events family: 43 voice-led SpeechExtensions fleet-carrier tags
in `Fleet-Carrier-Events.txt`, surgically pushed into the shared
`EDCoPilot.SpeechExtensions.Custom.txt` and shipped in the 3.1.0 bundle.
Base skill design spec
`docs/superpowers/specs/2026-12-28-fleet-carrier-chatter-design.md`, plan
`docs/superpowers/plans/2026-12-28-fleet-carrier-chatter.md`; owner/visitor
refactor design spec
`docs/superpowers/specs/2026-12-28-fleet-carrier-chatter-refactor-design.md`,
plan `docs/superpowers/plans/2026-12-28-fleet-carrier-chatter-refactor.md`;
carrier-services feature design spec
`docs/superpowers/specs/2026-12-29-fleet-carrier-chatter-carrier-services-design.md`,
plan `docs/superpowers/plans/2026-12-29-fleet-carrier-chatter-carrier-services.md`:

- **Skill:** a self-contained stdlib-only skill — `edcfc.py` CLI (`doctor`,
  `status`, `rules ...`, `write --payload`, `content`, `validate [--live]`,
  `push [--co-author]`, `version`), a 43-tag format with voice-led lines and
  allowed voice/token sets, rules state (themes, plots, targets, replace
  shipped), validation, payload writer/render, surgical push (append, replace
  in place, remove target-0, conflict/duplicate refusals, preserve
  sibling/user lines), six references, two assets, generated docs and the
  documented interview/preview/review gates.
- **Owner/visitor lanes:** owner-side `FleetCarrierOwner*` and
  `SocialSpaceChatter*OwnFC*` tags carry plots and officer roles; visitor
  tier events use general universe themes/lore; visitor target
  recommendation 5; visitor plots default to no via `visitor_plots`; a
  `visitor_tone` prompt sets the visitor voice.
- **Own-FC Exclusive/Additional modes:** mutually exclusive own-FC ad/chatter
  modes default to Exclusive (`own_fc_ads`/`own_fc_chatter`).
- **Default tone rule:** sci-fi inspiration with no direct reference by
  default.
- **Carrier services:** `edcfc.py carrier-services` scans the journal (latest
  FleetCarrier `CarrierStats` plus later `CarrierCrewServices` replay),
  requires human confirmation, persists `installed_services`, and the
  validator restricts owner-side officer and `fcCaptain` tokens to confirmed
  services.
- **Shared template, docs and CI:** all four skills ship byte-identical
  `generated/README.md` templates with the `Fleet-Carrier-Events.txt` row,
  `context/fleet-carrier-events/` and `edcfc.py push`; README, CONTRIBUTING,
  backlog and CI updated; all four skills' release version strings are
  aligned at `3.1.0`.

### Copilot events skill (2026-12-29) — shipped, 3.2.0

The fifth skill, `edcopilot-copilot-events`, adds the copilot-events family:
the 333 Edie-spoken tags in the shared `EDCoPilot.SpeechExtensions.Custom.txt`
(209 unique wiki tags across the 21 remaining phrase groups, 35 master-only
Edie tags and 90 `@Event<SampleName>` user-sample tags), shipped in the 3.2.0
bundle:

- **Skill:** a self-contained stdlib-only skill — `edcpe.py` CLI (`doctor`,
  `status`, `profile ...`, `rules ...`, `content`, `validate [--live]`,
  `filter-report [--tag]`, `write --payload`, `push [--co-author]`,
  `version`), the plain-line format (no voice tags), the twelve-key rules
  model (personality, tone, themes, filters, per-tag targets, the global
  `REPLACE` option, banned words, lore sources, canon as reality, language),
  validation, payload writer/render, filter and silence report, surgical push
  (append, replace in place, remove target-0, profile swap, conflict and
  duplicate refusals, preserve sibling/user lines), seven references, three
  assets and the documented interview/preview/review gates.
- **Personality profiles:** one rules file per ship AI personality at
  `context/copilot-events/profiles/<slug>.json` with the active-profile
  pointer `context/copilot-events/active.txt`, and one generated family file
  per profile
  `generated/EdCoPilot.SpeechExtensions.Custom/Copilot-Events-<profile>.txt`.
  A profile swap replaces the previous profile's attributed blocks for shared
  tags and removes its blocks for tags absent from the new profile.
- **Filter plan and report:** the 21 wiki filters with their EDCoPilot
  setting bindings and share quotas; `filter-report` simulates every Ship AI
  Personality setting in isolation and warns on silence (0 lines, under 5%
  of lines, or any tag with content silenced) without failing the command.
- **Audit exclusions:** non-Edie and control/liner tags, user-defined tokens
  and the six squadron-carrier tags are out of scope; the audit in
  `skills/edcopilot-copilot-events/references/audit.md` records the 21-group /
  209-tag coverage table, the 35 master-only Edie tags and the 90
  user-sample tags.
- **Shared template, docs and CI:** all five skills ship byte-identical
  `generated/README.md` templates with the `Copilot-Events-<profile>.txt`
  row, `context/copilot-events/`, `edcpe.py push` and five-skills wording;
  README, CONTRIBUTING, backlog and CI updated; all five skills' release
  version strings are aligned at `3.2.0`.

### Shared speech-extension core (2026-12-30) — shipped, 4.0.0

The overlap review (`docs/reviews/2026-12-30-skill-code-overlap-review.md`)
found 10,138 code lines (40.5%) duplicated via ≥0.75 body matches, 96% of it
inside the edcpe / edcfc / edcsc-events triad; it recommended a shared library
for that triad plus utilities but rejected PyPI distribution in favour of
in-repo canonical source stamped into each skill. Design
`docs/superpowers/specs/2026-12-30-shared-speech-core-design.md`, plan
`docs/superpowers/plans/2026-12-30-shared-speech-core.md`. Shipped as 4.0.0:

- **Canonical `shared/edcshared/`** (stdlib-only, no skill imports, no
  `assets`/`parents[` paths): `attribution`, `runtime_git`, `fileio`, `config`,
  `cli_support`, `events_writer` (`EventsWriterSpec`-driven) and
  `events_checks` (`EventFamilySpec`-driven parser + validator).
- **Stamped copies** in the four speech-extension skills
  (`scripts/edcshared/`, byte-identical) + `tools/stamp_shared.py` (`--check`
  drift mode) + byte-hash drift test and shared unit tests in
  `tests/test_shared/`; the CI smoke step runs the stamp check.
- **Thin adapters** in `edcph`, `edcpe`, `edcfc` and `edcsc`: every module
  path, test-imported name, signature, error message, finding code/order,
  exit code, commit subject, backup convention, newline/BOM rule and live
  monkeypatch point is preserved; every per-family divergence stays an
  explicit spec field or hook (never silently unified).
  `edcopilot-system-content` (`edcg`) is untouched; no PyPI/pip dependency;
  skills remain self-contained with no build step for users.
- **Version 4.0.0** across all five skills: all release version strings
  (SKILL.md `metadata.version`, each `__version__`,
  `edcg.content.custom_file.VERSION`), version-pinned tests and reference
  examples are aligned at `4.0.0`. This release step supersedes the design's
  D6 "no version bump" for the release commit only.
- **Docs:** README, CONTRIBUTING, repo-design note, backlog and CI updated;
  includes the overlap review, design spec and implementation plan.

## After 1.0 — features and improvements

9. **`--dry-run` flags** for the stateful commands (`write-content`,
   `save-definition`, `init`) so an agent can preview state changes (from the
   using-scripts guide).
10. **Output-size policy for data commands:** `get-content` on a large system
    is unbounded; default to a summary with a flag to request more
    (`gather-facts` already caps at 20 bodies).
11. **Boolean parsing parity decision:** `_str_to_bool` rejects `t/y/f/n`
    (accepted by the old pydantic settings) and treats `""` as unset → default
    `True`. Decide whether old spellings must be accepted; test the answer.
12. **`update-scan` coverage:** optionally add Inara/Spansh discrepancy,
    conflict and revision-delta counts the old summary carried.
13. **Test and hermeticity debt:** assertion-free or tautological tests
    (`test_extra_env_vars_ignored`, `test_env_var_prefix_is_edcg`,
    `test_smoke`'s folder-name assertion, `test_existing_root_not_rescaffolded`);
    environment leaks (`os.environ` written without `monkeypatch`); the
    under-asserting non-repo warning test; `GitRepo.push`'s `True/False/None`
    returns never asserted directly; the weak branch-e2e review assertion;
    `markdb`'s `[None]` no-commit path; "matches the code" tests that hardcode
    strings instead of deriving them; live-fixture breadth (all.rules-missing
    skip, rules-less dossier, provenance-before-skip, station sub-keys,
    byte-exactness vs the production writer); `_section`'s weak `ValueError`;
    test-docstring overclaims.
14. **Help-surface blind spots:** the argument-help walker cannot see
    per-subcommand `help=` (a future `add_parser` without help passes
    silently); the guarded-flag count bound is `>= 7` against an inventory of
    12; epilog examples spell `python edcg.py …` while SKILL.md documents
    `python <skill-dir>/scripts/edcg.py …` from the content root; the root
    epilog's command-group block omits `version`; `validate-definition` /
    `validate-content` carry no worked example.
15. **Help example encoding:** epilog examples are ASCII because a literal
    🤖 crashes redirected cp1252 stdout — revisit if the console-encoding
    story changes.
16. **Docs polish:** `references/update-interview.md` is ~2.1K tokens
    (decide whether a sixth reference is worth it); test-docstring overclaims
    in the asset/dossier tests.
17. **CI hardening:** `timeout-minutes`, `concurrency`, pip cache; run `ruff`
    and `mypy` (installed but never run); strip trailing whitespace in
    `ci.yml`; add the missing EOF newline to `ci.yml` (flagged by the
    2026-12-20 canned-phrases whole-branch review; pre-existing on both diff
    sides, not introduced by that branch).
18. **Distribution decision:** whether zip/directory installs are supported
    (untracked `__pycache__` would travel; a clean script or packaging step if
    so). Git-based installs are clean.
28. **Squadron carrier events** (`@SquadronCarrier*`,
    `@SquadonCarrierExitFireZone`): excluded from the copilot-events skill's
    ownership; handle them separately (a dedicated skill/family) after
    auditing the six tags, keeping the spelling of
    `@SquadonCarrierExitFireZone` as shipped.
29. **STYLE and emote delivery tokens** (`<STYLE:...>`, `<LAUGH>`, `<SIGH>`,
    `<BREATH>`, `<CLEARTHROAT>`, `<COUGH>`, `<YAWN>`): currently forbidden by
    the copilot-events validator (`delivery_token_forbidden`); verify with the
    EDCoPilot developers how they behave across speech providers before
    allowing or documenting them.

## Future capability

19. **Additional skills.** Chit-chat, the wider speech-extension surface, and
    space chatter are planned as further skills under `skills/`. When the
    second skill arrives, make the script-sharing decision (shared library,
    promoted service, or stamping build). The founding spec's "Adding a
    second skill" section is the starting point.
    - **Resolved (partially), 2026-12-21:** the second skill,
      `edcopilot-canned-phrases`, arrived under `skills/`. Its script-sharing
      decision is **self-contained** per CONTRIBUTING ("each skill is
      completely self-contained"): the skill is stdlib-only and shares no code
      with `edcg`, so no shared library, promoted service or stamping build
      was introduced. The remaining planned surface (chit-chat, space chatter)
      stays open.
    - **Resolved (partially), 2026-12-25:** the third skill,
      `edcopilot-space-chatter`, arrived for static station Space Chatter
      (stdlib-only, self-contained); chit-chat remains planned. Galnet-news
      chatter is planned as a separate self-contained skill (human decision
      2026-12-25).
    - **Renamed and extended, 2026-12-27 (2.0.0):** the third skill is now
      `edcopilot-space-station-chatter` and adds the SpeechExtensions
      station-events family (station chatter, station social chatter and
      construction chatter events) beside its Space Chatter conversations;
      design `docs/superpowers/specs/2026-12-27-space-station-chatter-design.md`,
      plan `docs/superpowers/plans/2026-12-27-space-station-chatter.md`.
      Chit-chat and Galnet-news chatter remain planned.
    - **Extended, 2026-12-29 (3.2.0):** the fifth skill,
      `edcopilot-copilot-events`, arrived for the copilot-events family
      (stdlib-only, self-contained); the script-sharing decision stays
      **self-contained** and a shared library remains backlog. Chit-chat and
      Galnet-news chatter remain planned.
    - **Extended, 2026-12-30:** the overlap review justified a shared library
      for the edcpe/edcfc/edcsc-events triad plus utilities; implemented as
      canonical `shared/edcshared/` stamped into the four speech-extension
      skills (no PyPI, no pip dependency); design
      `docs/superpowers/specs/2026-12-30-shared-speech-core-design.md`, review
      `docs/reviews/2026-12-30-skill-code-overlap-review.md`.
20. **Promote the facts layer to a standalone capability** only if a second
    consumer appears. Do not build it speculatively.
27. **Unify the sibling skill's provenance comment to the two-line
    convention (`edcopilot-system-content`).** The user's 2026-12-21 ruling:
    ALL comments generated by ALL skills follow the two-line unclosed
    convention — `<!-- Prompted-By: <CMDR name>` then
    `<!-- Authored-By: 🤖 OpenCode (<model>#<thinking>)` — directly above each
    block's first @ line. The canned-phrases skill was converted 2026-12-21
    (commit `627185c`).
    - **Resolved, 2026-12-24 (2.0.0):** the sibling skill now writes the
      two-line pair from `commander_name` and the `model`/`thinking_level`
      payload fields. All four validation sites (`parse_content`,
      `_tag_block_range`, `rewrite_tag_lines`, `validate_content`),
      `_collapse_provenance`, push selection (tag-name containment for the
      pair) and the dead `base.toml` `[provenance]` config (kept, documented
      inert with a dual-shape pattern) were updated. Legacy single-line
      `<!-- provenance: ... -->` markers remain consumable. Design
      `docs/superpowers/specs/2026-12-24-attribution-format-design.md` and
      plans `docs/superpowers/plans/2026-12-24-edcph-attribution-and-blanks.md`
      / `docs/superpowers/plans/2026-12-24-edcg-shape-and-release.md` are
      committed.
26. **User-defined token layer for canned-phrase generation (deferred).**
    The 2026-12-20/21 evening tests dropped user-defined tokens from the
    canned-phrases port: generated content uses only the 18 global tokens from
    the EDCoPilot wiki (`speech_extensions_tokens`). The user-defined mechanism
    (`@RandomShipName`-style definition blocks, `<Token>` references) failed in
    testing because generation invented tokens, fabricated pool members, and had
    no slot contract. A future attempt needs a real plan before any generation:
    a curated vocabulary per token (real ED lore values, never invented pool
    members), an explicit slot contract ("would the sentence still read correctly
    if EDCoPilot substituted every possible value?"), gates that prove declared
    tokens == embedded tokens and that every embedded token is defined, and
    substitution-fitness checks. Do not re-attempt without that plan.

## Release gates

1. **(gate) First GitHub Actions run** — never executed on real Actions.
2. **(gate) Live human-gated run** — `docs/live-run-checklist.md` end-to-end
   on the real machine (blank-dir bootstrap, new system, update of an
   existing system, listening checks, in-game test + database upload). This is
   the fresh-session rerun that replaces the abandoned 2026-11-15 salvage as
   the gate: a new bootstrap (so `init --co-author` runs), the file flags and
   the aggregated payload diagnosis exercised for real (see the Before-1.0
   record and §F of the checklist).
3. **(gate) Publish** — decide GitHub owner/visibility, replace the
   `<your-github-owner>` placeholder, verify `npx skills add` and
   `npx skills update` in a real client. Then tag `v1.0.0`.

## Known limitations

21. **Single-line provenance marker hardening:** `-->`/`<!--` inside a marker
    field, and control characters that `str.splitlines()` treats as line
    boundaries (`\v` `\f` `\x1c`-`\x1e` `\x85` `\u2028` `\u2029`), can still
    corrupt the single-line provenance marker; a whitelist filter on marker
    fields would close both holes.
22. **`markdb` add/remove commit hygiene:** `markdb` still stages with
    `repo.add_all()`, the same hygiene class finding G4 closed for
    `write_content` (exact-path runtime commits). Follow-up: mirror the
    `custom_file.resolve().relative_to(repo.path)` precedent in
    `content/custom_file.py` and assert the committed paths exactly with a
    real-git test in the style of `tests/test_content_layer/test_write_content.py`.
23. **Logs-derivation precedence differs between the two resolvers:**
    `load_config` (common/config.py) tries `<root>/logs` inside the root
    first, then the parent; `repo/logs.py`'s `resolve_logs_dir` tries the
    parent first, then inside. Both land on `<install>\logs` for a normal
    layout; align them or document why they differ.
24. **Cosmetic diagnosis parity:** `command_check_logs`' summary and
    `repo/status.py`'s "not configured" wording could carry the diagnosis and
    missing detail that doctor does. Cosmetic only — `status` always exits 0
    and doctor is the authoritative FAIL surface.
25. **Validator cannot prove EDCoPilot core built-ins the master file never
    references** (found during the 2026-12-20 evening tests): the token
    inventory is derived from the master file (defined tags + content-referenced
    built-ins), but tokens like `<mycallsign>`, `<shipCorporation>`,
    `<powername>` are resolved by EDCoPilot at runtime yet appear in neither
    master headers nor master content — the validator flags them unresolvable
    even though the live file uses them successfully. A user-declared
    extra-built-ins list in rules state (or a documented runtime probe) would
    close the gap; until then, generated content should prefer tokens with
    file evidence, and validate errors naming such tokens are expected.

## Accepted decisions — do not re-open without new evidence

- Advisory gates; no state file; no MCP server; no build step (founding spec).
- Content root = CWD with env override; blank-directory bootstrap requires
  user confirmation; EDCoPilot root precedence env → config file → ask.
  Superseded decision (2026-12-17): the EDCoPilot root env var names the
  custom-files folder itself — the human ruled the env var names EDCoPilot's
  root (the install directory), and the skill derives the custom-files folder
  as `<root>\User custom files`, refusing when that child is missing.
- Provenance format is byte-parity-pinned (comment shape and the historical
  package identifier); em dashes in commit subjects.
  Superseded decision (2026-11-15): the provenance version byte-pin to the old
  implementation's `0.1.0` — the human ruled all version strings align on semver
  pre-releases; provenance blocks from this version onward carry the release
  version (`1.0.0-alpha.3`). `PROVENANCE_RE` format unchanged.
- Wire-protocol strings and the config filename are data, exempt from product
  identity rules.
- `add_all()` in the runtime (content and marker) commits is old-behavior parity;
  the definition commit and `init` alone stage selectively (2026-11-15).
- Inara redirects are not followed (deliberate security deviation).
- Reference-internal bare-sibling links are an accepted deviation (they
  resolve; a resolution test guards them).
- Scripts are self-contained: rule data is package data; `assets/` is
  agent-facing only; `init` is a skeleton command; the agent copies and
  reviews the house rules (script/skill separation, 2026-11-11). Amended
  2026-12-30: sharing was re-opened on the overlap review's new evidence;
  shared stdlib helpers are stamped into each skill (skills still
  self-contained and build-free for users).
- One rule entry point: `validate_content(...)` is the only content oracle, and
  `validate_definition(...)` the only definition oracle. A second, path-based
  engine (`RuleEngine`/`validate()`), its Markdown rule table and the
  zero-caller rule-data accessors (`get_raven_config`, `get_vocab`,
  `get_kinds`, `get_filters`) were deleted rather than kept in parallel
  (maintainability batch 3 + M6 completion, 2026-11-12). Tests call the
  production entry point; the two scope-boundary cases call the rule function
  on a full-payload context because `validate_content` trims the block first.
- Branch state is git state: `branch start` creates and checks out a matching
  branch in both repositories and keeps no system list. "Which systems are
  affected" is answered by reading `systems/` and the branch diff; the review
  report has no `## Systems Affected` section (2026-11-12).
- Usage errors (exit 2) print their message on stderr and no JSON on stdout, so
  a script that parses stdout never mistakes a usage error for a data payload
  (2026-11-12).
- Commit attribution is one trailer, `Co-authored-by: 🤖 <harness> (<models>)
  <email>`, with no separate `Models:` line; model and role live inside the
  co-author value. `init --co-author` is opt-in: without it the scaffolding
  commit is byte-identical to before, and a blank value adds no trailer
  (2026-11-15).
- The EDCoPilot root value (`[roots] edcopilot` in
  `edcopilot-customization-generator.toml`) is machine-specific and must not be
  committed: content repositories gitignore the config file (or use `--no-git`),
  so a clone on another machine resolves its own root instead of inheriting a
  stale committed path. The resolver precedence and staleness detection are
  unchanged (2026-12-19).
- User-defined tokens dropped from the canned-phrases port (2026-12-21): the
  evening tests showed generation inventing tokens, fabricating pool members, and
  ignoring slot fitness. Generated content now uses only the 18 global tokens from
  the wiki `speech_extensions_tokens` page. See backlog item 26 for the plan a
  future user-defined-token attempt requires.
- Attribution-comment format (2026-12-21, user ruling): ALL comments generated
  by ALL skills follow the two-line unclosed convention —
  `<!-- Prompted-By: <CMDR name>` then
  `<!-- Authored-By: 🤖 OpenCode (<model>#<thinking>)` — directly above each
  block's first @ line. The 🤖 emoji and commas inside values are preserved
  verbatim (this supersedes the canned-phrases skill's former ASCII-only
  single-line ruling-7 shape). The canned-phrases skill was converted
  2026-12-21 (commit `627185c`); the sibling skill's conversion is backlog
  item 27. The sibling skill's byte-parity-pinned `PROVENANCE_RE` shape is
  NOT changed by this ruling until item 27 lands.
- NPC-phrase boundary for the canned-phrases scan (2026-12-21, user ruling):
  the ONLY `channel=npc` `ReceiveText` message excluded is the channel-join
  notification — localization key `COMMS_entered` ("Entered Channel: X"), the
  one behind-the-scenes mechanical message. Every other npc-channel text is a
  valid NPC talking to the Commander and is KEPT: station mechanics
  (`STATION_docking_*`, `Docking*`, `STATION_NoFireZone_*`), relations chatter
  (`DockingChatter_*`), power security (`PowersSecurity_*`), emote echoes
  (`HumanoidEmote_*`), and all ship-role dialogue. Do NOT propose excluding
  any of those in future. Enforced by `_CHANNEL_JOIN_KEY` in
  `edcph/scan/journal.py` and the guard test
  `test_iter_npc_texts_excludes_only_channel_join_notifications`; the
  exclusion keys on the raw `Message` localization key, so it is
  locale-independent.