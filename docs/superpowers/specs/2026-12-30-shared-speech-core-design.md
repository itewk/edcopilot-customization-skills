# Shared Speech-Extension Core — Design

**Date:** 2026-12-30
**Status:** Approved direction; this document records the calls made under it
**Evidence:** [`docs/reviews/2026-12-30-skill-code-overlap-review.md`](../../reviews/2026-12-30-skill-code-overlap-review.md)
**Refines:** the founding spec's layering and its "Adding a second skill"
sharing decision (`docs/superpowers/specs/2026-11-10-repo-design.md`).

## Intent and why

The five skills share large amounts of duplicated Python. The overlap review
measured 10,138 code lines (40.5% of 25,046) in functions with a ≥0.75 body
match elsewhere, with 96% of that inside the edcpe / edcfc / edcsc triad
(`common/attribution.py` 0.988, `write/runtime_git.py` 0.967–0.970,
`write/writer.py` 0.88–0.93, `validate/checks.py` 0.78–0.88,
`common/config.py` 0.80–0.82). `edcph` shares only small utilities and `edcg` is
architecturally separate (~94% unique, httpx + GitPython dependencies).

The review's verdict: a shared library is justified for the events triad plus
small utilities, but **PyPI distribution is not** — `npx skills add/update`
replaces whole skill folders with no pip hook, four skills promise stdlib-only
offline operation, one aligned release version is test-enforced, and CI is
hermetic. The recommended carrier is an in-repo canonical source stamped into
each skill folder, with a hash-based drift test.

The human partner's direction (2026-12-30): perform this work in a worktree,
follow the superpowers development process to the point of merge readiness, use
`opencode/deepseek-v4.1-flash` for all subagents, require no further assistance,
and above all **maintain functionality while reducing code duplication**. The
human opted out of further questions; decisions below are the coordinator's
calls under that direction and are recorded as such.

## Goals

1. Create a canonical, stdlib-only Python package `edcshared` under
   `shared/edcshared/` holding the code genuinely shared by the
   speech-extension skills.
2. Stamp byte-identical copies into
   `skills/<skill>/scripts/edcshared/` for the four speech-extension skills
   (`edcopilot-canned-phrases`, `edcopilot-copilot-events`,
   `edcopilot-fleet-carrier-chatter`, `edcopilot-space-station-chatter`) so
   each installed skill folder remains self-contained.
3. Replace duplicated implementations in the skills with thin per-skill
   adapters/wrappers that preserve every existing module path, exported name,
   signature, error message, output byte and exit code.
4. Add `tools/stamp_shared.py` (copy + `--check` drift mode) and a hash-based
   drift test under `tests/test_shared/`.
5. Extract, in order of confidence: attribution + runtime-git helpers; shared
   file/text helpers; shared config/CLI helpers where semantics are identical;
   the events writer/push engine and events parser/validator engine for the
   edcpe / edcfc / edcsc-events triad (driven by explicit per-family
   parameters/hooks).
6. Record the decision and architecture in `docs/backlog.md`, `CONTRIBUTING.md`
   and `README.md` where they currently state "self-contained / no shared code".

## Non-goals

- Publishing `edcshared` to PyPI, or making any skill depend on `pip install`.
- Touching `edcopilot-system-content` (`edcg`) — its architecture is separate
  and it carries `httpx`/`GitPython`; the review found only small utility
  overlap, not enough to justify coupling.
- Changing any user-visible behaviour: file grammars, attribution format, push
  semantics, rules schemas, tag/voice data, validation codes/order/messages,
  CLI commands/help/exit codes, commit subjects, backup naming.
- Unifying semantically divergent rules or grammars (e.g. edcph's
  `@Associate:` grammar, edcsc space-chatter conversations, edcg TOML rules).
- Moving per-family data registries (`state/tags.py`, `events_tags.py`) or
  schema definitions out of the skills.
- Changing `RELEASE_VERSION` / `metadata.version` (stays `3.2.0`; release
  versioning is a separate release step).
- Changing existing test expectations. Existing hermetic tests are the
  compatibility oracle and must pass unmodified.

## Constraints

- Python ≥3.14, Windows-first; `edcshared` is stdlib-only and imports no
  third-party packages; no network.
- No `.py` file under any skill's `scripts/` may contain the word `assets`
  (existing guard test) — shared code receives asset text/paths from adapters.
- No shared code may read the skill root by parent-counting.
- `skills-ref validate` must still pass for every skill; `SKILL.md` stays under
  500 lines.
- All five hermetic test suites stay green, plus the new shared-package tests.
- Commit attribution trailer required on every commit (repo AGENTS.md).

## Decisions (coordinator calls under the human's direction)

- **D1 — Scope boundary.** The shared engine targets the events triad
  (`edcpe`, `edcfc`, `edcsc`'s events family). `edcph` adopts shared utilities
  where behaviour is identical (file/attribution-normalisation/README helpers
  if clean). `edcg` is excluded.
- **D2 — Distribution.** Canonical `shared/edcshared/` + stamped copies in all
  four speech-extension skills' `scripts/edcshared/` + `tools/stamp_shared.py`
  + file-hash drift test. No PyPI, no build step required to install/run a
  skill. The stamped copies are committed source, not gitignored.
- **D3 — Wrapper pattern.** Skill modules keep their existing module paths and
  public names; they bind skill constants (e.g. `ATTRIBUTION_SKILL`,
  `RUNTIME_COMMIT_SUBJECT`, tool script names, asset paths) and delegate to
  `edcshared`. Existing imports in tests and sibling modules keep working.
- **D4 — Behaviour preservation.** All existing tests must pass without
  modification. Where the three skills genuinely differ, the difference is an
  explicit parameter/hook/flag on the shared implementation, never silently
  normalised. Test-visible monkeypatch points stay live on the skill module:
  `writer._utc_stamp`, `writer._atomic_write_bytes`, `writer._backup`,
  `writer.commit_live_file`, `runtime_git.subprocess`, `config.tempfile`.
- **D5 — Drift test compares bytes, not imports.** Multiple skill `scripts`
  directories are placed on `sys.path` together in tests, so an import-based
  check could mask drift; the test hashes the file sets of each stamped copy
  against `shared/edcshared/`.
- **D6 — Version stays 3.2.0.** No release bump in this change; existing
  version-alignment tests remain untouched.
  **Release note (2026-12-30):** the 4.0.0 release commit that carries this
  change supersedes D6's no-bump call — all version strings, version-pinned
  tests and reference examples are aligned at `4.0.0` (see the backlog's
  shared-core shipped record).
- **D7 — No new third-party dependencies, no pyproject.** `edcshared` is a
  plain package directory copied by the stamp tool, not a distributed wheel.

## Architecture

```
shared/edcshared/                 canonical source (stdlib-only)
  __init__.py
  attribution.py                  two-line attribution render/parse (skill passed in)
  runtime_git.py                  runtime-repo git helpers (tool/subject passed in)
  fileio.py                       newline/atomic-write/backup/readme helpers
  ...                             config/CLI helpers and events engine as planned
tools/stamp_shared.py             copy canonical -> skills/*/scripts/edcshared; --check
skills/<skill>/scripts/edcshared/ stamped byte-identical copies (4 skills)
skills/<skill>/scripts/edc*/...   skill modules: constants + thin adapters
tests/test_shared/                shared unit tests + stamp drift test
```

The shared package is importable whenever a skill's `scripts/` directory is on
`sys.path` (the launcher's normal state, and what every test conftest already
does). `edcshared` must not import any `edc*` skill package; dependencies flow
one way (skill → shared).

## Review focus (behaviours most likely to break)

- Existing tests that monkeypatch writer/config/runtime-git internals must
  still intercept the code path after extraction.
- edcsc carries two distinct runtime commit subjects (space chatter vs events)
  and two event-family rules types; adapters must bind the right one per call.
- edcph has no TOML config file, no attribution parser and no git runtime; its
  behaviour must not gain/lose steps through shared config helpers.
- Error messages embed skill script names (`edcpe.py`, `edcfc.py`, `edcsc.py`);
  parameterisation must reproduce each verbatim.
- Windows newline/encoding/BOM handling in file helpers must be byte-identical.
- Stamped copies in different skill dirs must stay byte-identical while tests
  import whichever copy is first on `sys.path`.

## What is left to the builder

- Exact shared module APIs and per-family hook shapes, specified in the
  implementation plan.
- Which of the `common/config.py` and `cli.py` helpers are clean enough to
  extract after the higher-confidence modules.
- Exact documentation edits in `README.md`, `CONTRIBUTING.md` and
  `docs/backlog.md` recording the sharing decision.
