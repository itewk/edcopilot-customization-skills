# Review: Cross-Skill Code Overlap and the Shared-Library Question

**Date:** 2026-12-30
**Scope:** all five skills under `skills/` (`edcph` = edcopilot-canned-phrases,
`edcpe` = edcopilot-copilot-events, `edcfc` = edcopilot-fleet-carrier-chatter,
`edcsc` = edcopilot-space-station-chatter, `edcg` = edcopilot-system-content)
**Question:** is there enough overlapping code (direct copies or intent/functionality
overlap) to justify extracting a shared Python library published to PyPI that
skills install and augment with skill-specific scripts or definitions?

## Verdict

There is substantial, real code overlap — but it is concentrated in **three** of
the five skills (`edcpe`, `edcfc`, and `edcsc`'s events family). That justifies
a shared **library** scoped to those three plus small utilities; it does **not**
justify one library for all five skills, and it does **not** justify
distributing it via PyPI. The recommended carrier is an in-repo canonical source
stamped into each skill folder.

| Question | Answer |
|---|---|
| Enough overlap to justify a shared library? | **Yes**, for the edcpe / edcfc / edcsc-events triad + small utilities (~2.5–3.5k LOC shared; ~5–7k duplicated LOC removed) |
| Enough overlap across all five skills? | **No** — edcph shares utilities only; edcg is ~94% unique and dependency-separate |
| Justify publishing to PyPI + skills install it? | **No** — distribution/versioning/offline/CI costs outweigh the saving; use in-repo canonical source + stamped copies + drift test |
| Would any skill reduce to just SKILL.md? | **No** — 40–60% of skill code remains even after extraction |

## Method

Five read-only analyses were run against the repository:

1. **Mechanical duplication scan** — AST/token-level function matching and
   normalized-line file similarity across all 62 non-trivial `.py` files under
   `skills/` (25,046 code lines, 972 functions; code lines exclude blanks,
   comments and docstrings).
2. **Quartet common / CLI / IO comparison** — `common/config.py`,
   `common/attribution.py`, `write/runtime_git.py`, `scan/journal.py`, and the
   `cli.py` skeleton across edcph/edcpe/edcfc/edcsc.
3. **Quartet semantic-core comparison** — `state/rules.py`, `state/tags.py`,
   `validate/checks.py`, `write/writer.py` (+ edcsc `events_*` siblings).
4. **edcg vs the quartet** — `common/`, `content/`, `facts/`, `repo/`,
   `rules/`, `cli.py`.
5. **Distribution viability** — install/update mechanics, versioning, tests/CI,
   offline/hermetic constraints, licensing, publishing, and delivery options.

Load-bearing claims (copy similarity of `runtime_git.py` / `attribution.py` /
`config.py`, third-party import boundary, CI/version-alignment constraints) were
independently spot-checked against the files. Similarity numbers are heuristic:
`SequenceMatcher` ratios and a 0.75 threshold are approximate and do not prove
copying direction or exact API equivalence. No repository files were changed by
the review.

## 1. How much code is duplicated

| Skill | Code lines | Lines in functions with a ≥0.75 body match elsewhere | Share |
|---|---:|---:|---:|
| `edcopilot-canned-phrases` (edcph) | 1,492 | 306 | 20.5% |
| `edcopilot-copilot-events` (edcpe) | 5,813 | 3,009 | 51.8% |
| `edcopilot-fleet-carrier-chatter` (edcfc) | 4,758 | 3,488 | 73.3% |
| `edcopilot-space-station-chatter` (edcsc) | 6,165 | 3,240 | 52.6% |
| `edcopilot-system-content` (edcg) | 6,818 | 95 | 1.4% |
| **Total** | **25,046** | **10,138** | **40.5%** |

**96% of those 10,138 matched lines (9,737) live in the edcpe / edcfc / edcsc
triad.** The number counts each skill's copy (a function in three skills counts
three times), so it measures duplication, not net savings.

Pairwise signal:

| Pair | Mean best-file sim | Files ≥0.80 | Function pairs ≥0.75 |
|---|---:|---:|---:|
| edcpe–edcfc | 0.61 | 10 | 132 |
| edcpe–edcsc | 0.52 | 6 | 139 |
| edcfc–edcsc | 0.58 | 10 | 150 |
| edcph vs any of the trio | 0.09–0.17 | 0 | 26–46 (small utilities) |
| edcg vs any skill | 0.04–0.07 | 0 | 9–13 (tiny helpers) |

Module-role similarity inside the triad (normalized line ratio):

- `common/attribution.py` **0.988** (three near-identical copies; only the skill slug differs)
- `write/runtime_git.py` **0.967–0.970** (three near-identical copies; only constants/messages differ)
- `write/writer.py` ↔ events writer **0.88 / 0.83 / 0.93**
- `validate/checks.py` ↔ events checks **0.81 / 0.78 / 0.88**
- `common/config.py` **0.80–0.82** (edcph only 0.39–0.49: strict subset, no config file, no git runtime)
- `state/rules.py` 0.67 edcpe–edcfc; lower with edcsc (different schemas)
- `cli.py` 0.55; `state/tags.py` ~0 (pure per-family data)
- edcg's highest whole-file similarity to anything is **0.159**.

## 2. What the overlap actually is

### Literal copies (safe, mechanical extraction)

- `common/attribution.py` — three identical copies (render/parse two-line attribution)
- `write/runtime_git.py` — three identical copies (clean-tree check, co-author validation, commit/rollback)
- `common/config.py` resolver core: `env_value`/`_first_env`, `content_root`, `_load_config`, `edcopilot_root`, `custom_files_dir`, `state_dir`, `probe_writable`, `commander_name` (4 copies with per-skill layout constants)
- File helpers: `_dominant_newline`, `_atomic_write_bytes`, backup naming, `refresh_generated_readme` (4 copies)
- CLI helpers: `_report_line`, `_warn_line`, `_diagnose`, `_read_payload`, `command_version`, `_parse_bool/_int/_percent`, doctor/validate/write/push/status skeletons

### Same-intent, parameterizable (the big prize)

- The events **writer/push** stack across edcpe / edcfc / edcsc-events: payload validation, `render_events_family`, `read_events_content`, `_family_renderings`, `_owned_region_span`, `_rebuild_live`, `_check_live_conflicts`, `_backup_events`, `push_family` — near-literal modulo constants and a few branches
- The events **validator** stack: `parse_events_file`, token/voice extraction, `_check_replace/_probability/_counts/_duplicates/_terms/_ascii`, `_select_live_blocks`, `validate_events_content`
- Rules primitives (`TargetOverride`, `effective_target`, `matched_override`, `resolve_targets`, save format) shared as a base; per-family schemas on top

### Semantically divergent — must stay per-skill (or behind strategy hooks)

- **Three file grammars**: events `@Tag` blocks; edcph `@Associate:` custom-file blocks; edcsc space-chatter `[example]` conversations with a manifest sidecar
- **Five rules schemas** (8 / 12 / 15 / 3-on-disk+9-merged / 9 keys) with different target semantics (caps, forced-zero own-FC tags, per-theme exact sums)
- **Three provenance/push models**: comment attribution + surgical merge with conflict refusal + git commit (events triad); tag-match merge, no conflict check, no git (edcph); manifest JSON + whole-file replace (edcsc space)
- Per-family tag/token/voice data tables (`state/tags.py`, `events_tags.py`), and the whole CLI command surface (edcph 686 → edcsc 2,232 lines)
- **edcg**: TOML rule catalogue/impl engine, dossier validation, httpx facts clients, GitPython repo/branch/audit/status/logs layers — ~93–94% unique; only ~200–600 LOC of generic utilities (env lookup, write probe, newline/BOM IO, backup naming, co-author trailer, README refresh, journal glob) overlap, and it carries `httpx`/`GitPython` dependencies the quartet avoids

**On the "even just the skill definition" idea:** no skill collapses to `SKILL.md`
only. Even in the events triad, per-skill CLI, rules schema, tag data and
messages remain roughly 40–60% of the code after extraction; edcph, edcsc space,
and edcg keep most of their code regardless.

## 3. Is there enough overlap to justify a shared library?

**Yes — if scoped to the events triad (edcpe, edcfc, edcsc-events) plus shared
utilities; no — if scoped to all five.**

- A `FamilySpec`-driven events engine (spec: owned tags, shapes, token/voice
  tables, feature flags, push policy, messages) plus literal modules
  (`attribution`, `runtime_git`, `files`, `findings`, `readme`, config resolver,
  CLI helpers) is roughly **2.5k–3.5k LOC**.
- That would remove roughly **5k–7k duplicated LOC** from the edcpe/edcfc/edcsc
  triad (≈40–55% of that core), with the existing per-skill test suites (~55k
  test lines, finding codes/ordering/messages pinned) acting as the
  compatibility oracle. Risk is medium: the divergence list above is real
  branching and must be preserved exactly (edcpe's filter plan and leading-blank
  fix, edcfc's services scoping, edcsc-events probability/mixed shapes, backup
  paths, commit subjects, README refresh).
- `edcph` and `edcg` gain only small utility savings (~150–300 and ~200–600 LOC)
  and should not be forced into the engine; including edcg in particular would
  put two architectures and two dependency footprints (stdlib-only vs
  httpx+GitPython) in one library and dilute ROI.

## 4. Should it be built and pushed to PyPI?

**No — not on this evidence.** The distribution costs are fixed, user-facing,
and bigger than the maintenance saving:

- There is **no pip hook**: `npx skills add` / `npx skills update` copy and
  replace skill folders individually; users can install a single skill;
  `skills-ref` validates only `SKILL.md` frontmatter. Every skill would need an
  agent-run `pip install` Setup step, a `doctor` check, and a launcher
  `ImportError` guard.
- It breaks the **stdlib-only, offline promise** of the four newer skills and
  the accepted **"no build step" / self-contained** decisions
  (`docs/backlog.md`, `README.md:77`, the four `__init__.py` docstrings).
- It creates a **second version train** against the test-enforced invariant that
  all five skills ship one aligned `3.2.0` (`tests/test_version_alignment.py`),
  while four skills write the same live custom file.
- CI is hermetic/no-network on `windows-latest` with `contents: read` and no
  packaging/publish pipeline; tests rely on `sys.path` insertion of each skill's
  `scripts/`; five code sites load `assets/generated-readme.md` via
  `parents[3]`, which breaks inside a wheel.
- The founding spec explicitly anticipated the **stamping** route: "if the same
  code is needed in both, that is the moment to make the sharing decision
  (shared library, promoted service, or stamping build)"
  (`docs/superpowers/specs/2026-11-10-repo-design.md`).

**Recommended delivery if proceeding:** keep a canonical shared source in the
repo (e.g. `shared/<pkg>/`, stdlib-only), stamp/copy it into each participating
skill's `scripts/` folder, and add a **hash-based CI drift test** (compare files,
not imports — multiple skill scripts dirs sit on `sys.path` at once and would
mask drift). That keeps installed skill folders self-contained, preserves
`npx skills add/update`, offline operation, single-skill installs, the aligned
version, and the existing tests. If external reuse is later wanted, the same
source can be published to PyPI as a supplementary artifact — with the skills
still carrying stamped copies rather than depending on pip.

## 5. Bottom line

- Build the shared library for the **events triad** plus shared utilities — not
  for all five skills.
- Keep `edcg` self-contained. At most a tiny dependency-free utility module.
- Do not make skills depend on `pip install`; use in-repo canonical source +
  stamped copies + drift test.
