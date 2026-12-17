# Live-run gate findings design (alpha.4)

**Date:** 2026-12-17
**Status:** awaiting human approval
**Version target:** 1.0.0-alpha.4

## Intent and why

The first full gate run (session "Bleia Eohn OB-K b1-8 colonization content",
2026-12-16) exercised the whole workflow and surfaced five findings. The run
reached EDCoPilot and back, so the core loop works; what failed were the
boundaries: where writes land, how review branches are offered, and what the
provenance marker says. Root causes were traced from the session transcript
and the OpenCode session database:

- **A.** `EDCG_EDCOPILOT_ROOT` was set to `C:\EDCoPilot` (the install root)
  instead of `C:\EDCoPilot\User custom files`. No session command set it — the
  value predated the session (set outside OpenCode; the human's recollection is
  pending). The skill's doctor check passed it because `_looks_like_edcopilot_root`
  accepts any directory holding one `EDCoPilot*` file, and the install root is
  full of them. `write-content` then created a fresh custom file at the wrong
  root. **Human ruling:** the env var should name EDCoPilot's root, and the
  skill derives the custom-files folder inside it, erroring when the folder is
  missing.
- **B.** The runtime repo stayed on `main` and the content commit
  (`c68303a edcg: content Bleia Eohn OB-K b1-8`) landed there directly.
  Downstream of A: `branch start` ran while the resolved root was a non-repo,
  so the runtime repo was never branched (the stray file and 0-byte `.bak` at
  `C:\EDCoPilot` came from `start_branch`'s non-repo backup path). The agent
  also ran `branch start` without the documented offer. **Human ruling:**
  branch-for-review is optional but mandatory to offer.
- **C.** The provenance marker's author slot read `unknown`: the write-content
  payload has no model field, so `custom_file.py`'s `model or "unknown"` is the
  only outcome. The human expects a marker naming who prompted and who authored.
- **D.** `write_content` commits with `repo.add_all()` — the same hygiene fault
  `save-definition` already shed.
- **E.** The payload path doubled line endings (`\r\r\n`) when the agent's
  payload preserved `\r` from an on-disk CRLF file; the live agent patched the
  files by hand. The writer must be idempotent.

## Goals

1. **G1 — One root value, derived folder (A).** `EDCG_EDCOPILOT_ROOT` (env) and
   `roots.edcopilot` (config file) name EDCoPilot's **root** — the directory the
   game installs into (e.g. `C:\EDCoPilot`). The skill derives the custom-files
   folder as `<root>\User custom files` and **errors when that folder does not
   exist** (doctor FAIL with the `fix:` hint; runtime commands refuse). The
   install-root value is the only accepted form; a value that already points at
   a custom-files folder (the old meaning) is diagnosed as such, not silently
   reinterpreted. No automatic fallback: a wrong root errors loudly, never
   guesses.
2. **G2 — Branch offer is mandatory (B).** The offer surfaces through tool
   output, not spine prose: `init`'s `next:` hint names it ("offer a feature
   branch for review — `edcg.py branch start <description>`; run only if the
   human accepts"). `start_branch` reports a non-repo runtime root as a stderr
   `warning:` line (the established warning channel), not only inside JSON.
   When the offer is accepted, `branch start` joins both repositories — its
   existing behaviour, previously defeated by G1's failure mode.
3. **G3 — Marker names its authors (C).** The provenance marker becomes one
   line, anchored by the unchanged `provenance:` prefix, with a structured
   body: `generator=`, `version=`, `prompted-by=`, `authored-by=`,
   `timestamp=`. `prompted-by` comes from a new content-repo config key
   `[commander] name`; when absent the field reads `unknown` and doctor warns.
   `authored-by` comes from a new optional `model` field in the write-content
   payload; the skill never hardcodes a harness name. `parse_kv`'s key class
   extends to allow hyphens. Old positional markers keep parsing (the regex is
   format-only); `_collapse_provenance` and the validator are unchanged in
   behaviour.
4. **G4 — Exact-path runtime commits (D).** `write_content` stages only the
   custom file, mirroring `save-definition`'s commit hygiene.
5. **G5 — Idempotent payload line endings (E).** Received text is normalised
   `\r\n` → `\n` before the writer applies its own newline policy, so a payload
   carrying CRLF can no longer double them.

## Non-goals

- No change to the definition-prerequisite family, `status`, or the sequencing
  refusals (alpha.3 stands).
- No migration or rewriting of existing markers in the wild; old formats keep
  parsing.
- No automatic repair of a wrong root value; the error names the fix.
- No change to EDCoPilot itself.

## Rulings (human)

- **R1 (A):** the root env var names EDCoPilot's root; the skill derives the
  custom-files folder and errors when missing. (Supersedes the current
  "root = custom-files folder" meaning of both config sources.)
- **R2 (B):** branch-for-review is optional but mandatory to offer.
- **R3 (C):** marker format — my call, approved in principle: one line,
  `provenance:` anchor, structured body with `prompted-by`/`authored-by`
  fields. The human's original sketch was two comment lines; the single-line
  form keeps `PROVENANCE_RE` untouched.

## Builder decisions (my calls, marked for veto)

- **D1.** `resolve_edcopilot_root` gains a derivation step: a configured value
  that is an existing directory whose `User custom files` child is also an
  existing directory resolves to that child (source reported as e.g. `env` +
  derived note). A configured value with no such child errors. The old config
  key meaning (pointing straight at the custom-files folder) is diagnosed with
  a message naming the fix, not silently accepted.
- **D2.** Doctor's EDCoPilot-root line FAILs (not warns) when the derived
  custom-files folder is missing; the `fix:` hint names the expected path.
- **D3.** `[commander] name` lives in the content repo's config file
  (`edcopilot-customization-generator.toml`); `init` creates the key commented
  or absent; doctor warns when absent. The marker field reads `unknown` when
  unset — honest, and the doctor warn is the nudge to fix it.
- **D4.** The write-content payload gains an optional `model` field; the
  marker's `authored-by` value is `🤖 <model> using edcopilot-system-content@<version>`
  when present, `🤖 unknown using …` when absent. The payload spec, `--help`
  example, and SKILL.md spine naming are updated together.
- **D5.** Line-ending normalisation applies to every text payload the writer
  accepts (`content_block`, dossier/rules via the file flags and stdin), at the
  reader boundary, so no command can double endings again.
- **D6.** Version strings align on `1.0.0-alpha.4` (same alignment rule as
  alpha.3: SKILL.md metadata, `edcg.__version__`, provenance `VERSION`).

## Constraints

- Founding invariants unchanged: advisory gates, no pausing, no state file, no
  MCP, hermetic tests only.
- Existing behaviour outside the five findings must remain unchanged; the test
  suite stays green with no weakened assertions.
- Commit convention: conventional subject, single attribution trailer.

## What is left to the builder

- Exact wording of the doctor/refusal messages (pinned by tests, not here).
- Whether the derived-folder note appears in `EdcopilotRootResult.source`
  text or a separate field.
- Test layout for the new behaviours (targeted modules per existing pattern).
