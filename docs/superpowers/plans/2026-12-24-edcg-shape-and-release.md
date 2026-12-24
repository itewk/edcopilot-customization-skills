# edcg Attribution Shape + Release — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put `edcopilot-system-content` (edcg) on the same two-line attribution
convention as edcph, keep its push/validation/rewrite/audit working on the new
shape, then migrate the user's real content and collapse the skills-repo history
to one 2.0.0 release commit.

**Architecture:** edcg writes the generated family file
`generated/…/System-Colonization.txt`. Today `custom_file.py::write_content`
prepends one closed `<!-- provenance: … -->` marker per block. It becomes the
two-line unclosed pair (`<!-- Prompted-By:` / `<!-- Authored-By:`), the Authored-By
value is built from structured `model` + `thinking_level`, and the `system=` field
is dropped (push selection already falls back to tag-name containment). The
consumption side (`rules/validation.py`, `content/push.py`) must recognise the
two-line shape; edcph already does, edcg must too.

**Tech Stack:** Python 3.14 (stdlib only for the skill scripts), pytest, hermetic
`tmp_path` tests.

**Spec:** `docs/superpowers/specs/2026-12-24-attribution-format-design.md`
(decisions 1, 2, 4, 5; "Consequences for edcg push selection"; "Consequences for
edcg validation / rewrite"; "Migration"; "Release / history").

## Global Constraints

- Version stays `2.0.0` (pinned in `tests/test_version_alignment.py:38`,
  `tests/test_cli/test_dispatch.py:184,187`, `tests/test_skill/test_skill_md.py:397`,
  `tests/test_canned_phrases/test_skill_md.py:191`). Do not bump.
- Hermetic tests only; test command
  `.venv\Scripts\python.exe -m pytest -q -m "not integration"`.
- edcg marker produced by `write_content` becomes exactly, per block:
  ```
  <!-- Prompted-By: CMDR Skyrunner42
  <!-- Authored-By: 🤖 OpenCode (<model>#<level>) using edcopilot-system-content@2.0.0
  ```
  `<model>` = `lmstudio/qwen/qwen4-35b-a3b`; `<level>` dynamic (agent-supplied).
- The `system=` field is **dropped** from edcg's rendered marker. Push selection
  must therefore rely on tag-name containment
  (`name_lower in stripped.lower()`, `push.py` ~206-211) — already the live
  behaviour for the user's content.
- Backward compatibility is for **consumption**: edcg must still consume legacy
  `<!-- provenance: … -->` markers (e.g. the pre-existing Y block in
  `test_push.py:425`), even though it no longer produces them.
- Nothing is pushed to origin; the user pushes.

## Review Focus

1. **edcg push selection breaks without `system=`.** Containment must still pick
   the right per-system blocks. Pinned by Task 4's push tests.
2. **edcg validation/rewrite/audit silently mis-locates the authored region** on
   the two-line shape (the four `PROVENANCE_RE` sites). Pinned by Task 3's
   region-detection tests.
3. **Legacy markers stop being consumed.** A live file with old
   `<!-- provenance: … -->` content must still push/validate. Pinned by Task 3/4
   backward-compat tests.
4. **Dead `base.toml` `[provenance]` pattern misleads readers.** Pinned by Task 5
   (update or remove; it is not read by code).
5. **Migration corrupts the user's real files.** Pinned by Task 6's backup +
   round-trip verification.

---

### Task 3: edcg consumption recognises the two-line shape (additive)

Teach edcg's region/marker detection to recognise the two-line pair **while still
recognising the legacy closed marker**. This is additive: edcg still *produces*
the old shape in this task, so all production tests stay green.

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/rules/validation.py`
  (the four `PROVENANCE_RE` sites: `parse_content` ~491, `_tag_block_range`
  ~1026, `rewrite_tag_lines` ~1066, `validate_content` ~1258)
- Modify: `skills/edcopilot-system-content/scripts/edcg/common/layout.py`
  (add a two-line-shape predicate beside `PROVENANCE_RE` ~23; do not remove
  `PROVENANCE_RE` — it is still needed for legacy consumption)
- Modify: `skills/edcopilot-system-content/scripts/edcg/content/push.py`
  (`_is_provenance_comment_line` ~91-104 already accepts the pair — confirm; the
  selection loop ~196-234 must tolerate empty `marker_kv` for pair-shaped markers)
- Test: `tests/test_rules_layer/test_validation.py`,
  `tests/test_content_layer/test_push.py`

**Interfaces:**
- Produces: an edcg-side predicate (name it to mirror edcph, e.g.
  `_is_provenance_comment_line(stripped) -> bool`) that returns True for both the
  legacy closed marker and the two-line pair, plus whatever region-detection
  helper the four sites need. Task 4 relies on this predicate existing.

- [ ] **Step 1: Write the failing tests**

Add tests that feed edcg's validation/rewrite/push a content file using the
**two-line pair** shape and assert the authored region is located correctly:
- `parse_content`/`validate-content` on a two-line-shaped file: the block is
  parsed, its tag recognised, no crash, and (per the spec) the dropped `system=`
  does not break selection.
- `rewrite_tag_lines` / `rewrite-tag` on a two-line-shaped file: the rewrite
  targets the right region.
- A legacy `<!-- provenance: … -->` fixture still parses (backward compat) — keep
  the existing `test_push.py:425` Y-block test green.

- [ ] **Step 2: Run to verify failure**

Run: `.venv\Scripts\python.exe -m pytest tests/test_rules_layer/test_validation.py tests/test_content_layer/test_push.py -q`
Expected: new two-line tests FAIL (region not located / selection empty).

- [ ] **Step 3: Implement dual-shape recognition**

Add the pair predicate in `layout.py` (or `validation.py`) and use it at the four
sites so region detection works for both shapes. Keep `PROVENANCE_RE` for legacy
consumption. Ensure the push selection loop treats a pair-shaped marker as "no
`system=` field" and falls through to containment.

- [ ] **Step 4: Run to verify pass, then full suite**

Run: `.venv\Scripts\python.exe -m pytest -q -m "not integration"`
Expected: PASS (production still old shape, so production tests unaffected).

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-system-content/scripts/edcg tests/test_rules_layer tests/test_content_layer
git commit -m "feat(edcg): recognise two-line attribution shape for region detection"
```

---

### Task 4: edcg production switches to the two-line pair

Change what edcg **writes**: `write_content` emits the two-line pair, takes a
`thinking_level` input, and drops `system=`. Update production tests and confirm
push selection via containment.

**Files:**
- Modify: `skills/edcopilot-system-content/scripts/edcg/content/custom_file.py`
  (`write_content` ~150-229: the provenance template ~187-192, the
  `VERSION`/model handling)
- Modify: `skills/edcopilot-system-content/scripts/edcg/cli.py`
  (`write-content` schema ~207-212: add `thinking_level`; the handler ~838 that
  passes `model=`; the help text ~1280, ~1329-1330 that mentions `system=<slug>`)
- Modify: any edcg `push`/`rewrite` help text that documents `system=` selection.
- Test: `tests/test_content_layer/test_write_content.py`,
  `tests/test_content_layer/test_push.py`

**Interfaces:**
- Consumes: Task 3's pair predicate (region detection already works).
- Produces: `write_content` renders, per block, the two-line pair with Authored-By
  `🤖 OpenCode ({model}#{thinking_level}) using edcopilot-system-content@2.0.0`;
  the `write-content` command accepts an optional `thinking_level` string; the
  rendered marker carries **no** `system=` field.

- [ ] **Step 1: Write the failing tests**

- Update `tests/test_content_layer/test_write_content.py`: the expected marker is
  now the two-line pair; assert the Authored-By value matches the convention;
  assert **no** `system=` field is rendered.
- Update `tests/test_content_layer/test_push.py:437` region: the pre-existing Y
  block may stay legacy-shaped (backward-compat consumption) — keep a test that
  pushes a new system and leaves the legacy Y block byte-identical; add/adjust a
  test that a **pair-shaped** marker with no `system=` is still selected by
  containment.
- Add a CLI/dispatch test (or extend `tests/test_cli/test_dispatch.py`) that
  `write-content` accepts `thinking_level`.

- [ ] **Step 2: Run to verify failure**

Run: `.venv\Scripts\python.exe -m pytest tests/test_content_layer/test_write_content.py tests/test_content_layer/test_push.py tests/test_cli/test_dispatch.py -q`
Expected: FAIL (old single-line marker still produced; `system=` still rendered).

- [ ] **Step 3: Implement the production change**

In `custom_file.py::write_content`, replace the single-line provenance template
(~187-192) with the two-line pair, building the Authored-By value from `model` +
`thinking_level` exactly as edcph does (same convention, different skill name).
Add `thinking_level` to the `write-content` schema in `cli.py` (~207-212) and
thread it through the handler (~838). Drop `system=` from the rendered marker.
Update help text that references `system=<slug>` selection (~1329-1330).

- [ ] **Step 4: Run to verify pass, then full suite + skills-ref validate**

Run: `.venv\Scripts\python.exe -m pytest -q -m "not integration"` and
`skills-ref validate skills/edcopilot-system-content` (and the edcph skill).
Expected: PASS / valid.

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-system-content tests/test_content_layer tests/test_cli
git commit -m "feat(edcg)!: write two-line attribution pair, drop system= field"
```

---

### Task 5: Cross-cutting sweep (version, doctor, dead config, docs)

**Files:**
- Modify: `skills/edcopilot-system-content/rules/data/base.toml` (the dead
  `[provenance] pattern` ~73 — update to describe the pair or remove; confirm no
  code reads it first)
- Modify: both `SKILL.md` files if any still describe the old marker/`system=`.
- Modify: any `doctor`/init v1-layout refusal text that references the marker.
- Test: `tests/test_version_alignment.py` (confirm 2.0.0 pins still pass).

- [ ] **Step 1: Grep for stale references**

Run a repo-wide grep for `provenance:`, `system=`, `authored-by=`, and the old
marker shape across `skills/`, `tests/`, `docs/`. List every hit.

- [ ] **Step 2: Update or remove dead/misleading config + docs**

Update `base.toml`'s `[provenance]` pattern (or delete the dead key) and fix any
SKILL.md / help text that still describes the single-line marker or `system=`
selection. Keep version pins at 2.0.0.

- [ ] **Step 3: Full suite green**

Run: `.venv\Scripts\python.exe -m pytest -q -m "not integration"`
Expected: PASS (baseline 1277 passed / 1 skipped / 9 deselected, ± deliberate
test updates from Tasks 1-4).

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "chore: sweep stale attribution-shape references and dead config"
```

---

### Task 6: One-time migration of the user's real content

Not TDD — a scripted, backed-up rewrite of the user's real files. Perform it
**after** Tasks 1-5 are committed and the suite is green.

**Targets:**
- `F:\Users\Ian\Development\EDCoPilot-customization\CMDR-Skyrunner42-EDCoPilot-Customization-Context\generated\EdCoPilot.SpeechExtensions.Custom\NPC-Phrases.txt`
- `…\generated\EdCoPilot.SpeechExtensions.Custom\System-Colonization.txt`
- `C:\EDCoPilot\User custom files\EDCoPilot.SpeechExtensions.Custom.txt` (live)

- [ ] **Step 1: Back up** all three files (timestamped copies outside the tree,
  machine-local only).

- [ ] **Step 2: Transform NPC-Phrases.txt** — rewrite each block's Authored-By to
  the convention; insert exactly one blank line between consecutive managed blocks
  (idempotent). `<LEVEL>` for these blocks: the tier that produced them
  (NPC blocks are `#medium`/deepimpl) — record the rule used.

- [ ] **Step 3: Transform System-Colonization.txt** — replace each single-line
  `<!-- provenance: … -->` with the two-line pair; Authored-By carries the
  convention; drop `system=`; normalise Prompted-By to `CMDR Skyrunner42`.

- [ ] **Step 4: Transform the live file** via the skills' own push path where
  possible (so the change is exercised end-to-end); otherwise a documented one-time
  rewrite. Confirm the live file's edcph region ends up with one blank per boundary
  (the builder-check doubling concern) and that unmanaged content is untouched.

- [ ] **Step 5: Normalise `commander_name`** in the context repo config to
  `CMDR Skyrunner42` so edcg renders the right Prompted-By going forward.

- [ ] **Step 6: Verify round-trip** — run the skills' write/push against the
  migrated files and confirm byte-stability (no growth, correct shapes). Record
  before/after sha256 of each file.

---

### Task 7: Squash the 2.0.0 work + re-pin the lock

- [ ] **Step 1: Confirm the squash base.** `git log --oneline origin/main..main`
  lists exactly the unpushed 2.0.0 commits (the generated-output round + this
  attribution round). `origin/main` is `10c79d6`; the `v1.0.0`/`v1.1.0` tags live
  in the preserved history and must remain reachable.

- [ ] **Step 2: Squash** everything after `10c79d6` into **one** conventional
  commit on `main` (single
  `Co-authored-by: 🤖 OpenCode (…) <noreply@opencode.ai>` trailer). Use
  `git reset --soft 10c79d6 && git commit` (or equivalent). Verify
  `git log --oneline origin/main..main` now shows exactly one commit and the
  `v1.0.0`/`v1.1.0` tags still resolve.

- [ ] **Step 3: Re-pin** the context repo's `skills-lock.json` to the new single
  commit hash.

- [ ] **Step 4: Final verification.** Full hermetic suite green; `skills-ref
  validate skills/*` passes; live file unchanged by tests; record the final hashes.

- [ ] **Step 5: Report to the user.** Nothing is pushed; the user pushes both
  repos. After pushing the skills repo, `npx skills install` verifies the lock.

---

## Handoff / ordering

Tasks 1-2 (edcph plan) are independent of Tasks 3-5 (edcg) except that both feed
Task 6 (migration) and Task 7 (squash). Recommended order: edcph Tasks 1-2 →
edcg Tasks 3-4 → sweep Task 5 → migration Task 6 → squash Task 7. One subagent at
a time; escalate a tier if a task fails twice.