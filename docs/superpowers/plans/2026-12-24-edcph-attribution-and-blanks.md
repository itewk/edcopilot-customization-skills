# edcph Attribution Format + Inter-Block Blanks — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `edcopilot-canned-phrases` (edcph) render the one attribution
convention across both generated files and separate every managed NPC block with
exactly one blank line, idempotently.

**Architecture:** edcph is stdlib-only Python. The writer
(`edcph/install/writer.py`) validates the agent's payload, renders each managed
block as a two-line unclosed attribution comment + `@Associate` lines + `@tag`
header + phrase lines, and rebuilds the family file in place. Two changes land
here: (1) the Authored-By value is built from **structured** `model` +
`thinking_level` inputs instead of free-text `authored_by`; (2) the writer
**emits** exactly one blank line between consecutive managed blocks, made
idempotent.

**Tech Stack:** Python 3.14 (stdlib only), pytest, hermetic `tmp_path` tests.

**Spec:** `docs/superpowers/specs/2026-12-24-attribution-format-design.md`
(decisions 1, 3, 4; the "Inter-block blanks" section; the builder-check flag on
live-file blank doubling).

## Global Constraints

- Version stays `2.0.0` everywhere (already pinned; do not bump).
- Hermetic tests only: no network, no real `C:\EDCoPilot`, `tmp_path` roots only.
- Test command: `.venv\Scripts\python.exe -m pytest -q -m "not integration"`
  (bare `python` is a broken Microsoft Store alias). Baseline: 1277 passed /
  1 skipped / 9 deselected.
- edcph stays stdlib-only; it never shells to git.
- The rendered Authored-By line is exactly:
  `<!-- Authored-By: 🤖 OpenCode (<model>#<level>) using edcopilot-canned-phrases@2.0.0`
  where `<model>` = `lmstudio/qwen/qwen4-35b-a3b` (full id) and `<level>` is
  the generating tier's thinking level (dynamic, supplied by the agent).
- The Prompted-By line is unchanged in shape: `<!-- Prompted-By: <value>`; the
  value normalises to `CMDR Skyrunner42` (an input/config concern, handled in
  the migration plan, not here).
- Backward compatibility is for **consumption**: existing two-line pairs and
  legacy `<!-- provenance: … -->` lines are still consumed. This plan changes
  what edcph **produces**, not what it accepts as input content.

## Review Focus

These are the failure modes most likely to bite a user; each is pinned by a test
in the owning task below.

1. **Free-text attribution leaks through.** If the payload still carries
   `authored_by` and the writer renders it, the old inconsistent value
   (`lmstudio/qwen/qwen4-35b-a3b #medium (…)`) survives. Pinned by Task 1's
   schema tests.
2. **Blank lines double in the live file on push.** The builder check verified
   `_parse_family_file` attaches region blanks to the rendering while `_rebuild`
   preserves the live file's own blanks — a boundary with a pre-existing blank
   can gain a second. Pinned by Task 2's idempotence tests (family file **and**
   a push-into-live-file test).
3. **Blank emission is not idempotent.** Repeated `write` grows or shrinks the
   blank count. Pinned by Task 2's repeated-write test.
4. **Unmanaged blanks are destroyed.** RF#2 requires blanks in unmanaged content
   to be preserved verbatim; boundary normalisation must not touch them. Pinned
   by Task 2's unmanaged-blank test.
5. **The parser stops seeing blocks.** Comments must not become phrase lines;
   `parse_custom_file` must still return the managed tags. Pinned by Task 1's
   existing round-trip assertion (kept green).

---

### Task 1: edcph Authored-By format (structured `model`/`thinking_level`)

**Files:**
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/install/writer.py`
  (`validate_payload` ~144-204, `_PROVENANCE_FIELDS` ~80-87,
  `_provenance_comment` ~287-303, module docstring ~24-25)
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/__init__.py`
  (`__version__ = "2.0.0"` — reuse this symbol for the `@2.0.0`, do not hardcode)
- Modify: `skills/edcopilot-canned-phrases/SKILL.md` (payload-schema section:
  the agent must supply `model` + `thinking_level`)
- Test: `tests/test_canned_phrases/test_write.py` **and** every other edcph test
  that builds a payload — confirmed present in `test_write.py:22`,
  `test_push.py:20`, and `test_validate.py:947` (each `valid_payload()` /
  payload fixture carries `authored_by` and must move to `model` +
  `thinking_level`). Grep `authored_by` across `tests/test_canned_phrases/`
  before finishing the task.

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces: the payload provenance schema now requires string fields `model` and
  `thinking_level` (in place of free-text `authored_by`); `_provenance_comment`
  renders the Authored-By line as
  `🤖 OpenCode ({model}#{thinking_level}) using edcopilot-canned-phrases@{VERSION}`.
  Downstream (edcg, migration) follow the same convention but are separate code.

- [ ] **Step 1: Write the failing tests**

In `tests/test_canned_phrases/test_write.py`, update the attribution tests to the
new contract and add schema tests. Concretely:

- The shared `valid_payload()` fixture's `provenance` must carry `model` and
  `thinking_level` (e.g. `"model": "lmstudio/qwen/qwen4-35b-a3b"`,
  `"thinking_level": "medium"`) instead of / in addition to `authored_by`.
- `test_write_provenance_comment_per_block` (line ~262): set
  `payload["provenance"]["model"]` / `["thinking_level"]`, then assert the
  rendered Authored-By line is exactly
  `<!-- Authored-By: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b#medium) using edcopilot-canned-phrases@2.0.0`.
- Add `test_write_requires_model_and_thinking_level`: a payload whose
  `provenance` omits `model` or `thinking_level` is refused by `validate_payload`
  / `write_family` with an aggregated `error:`/`fix:` (mirror the existing
  missing-field tests at ~200-204).
- Keep `test_write_consumes_old_two_line_pair_above_managed_run` (~307) and
  `test_write_consumes_old_closed_provenance_line` (~359) green — they test
  **consumption** of pre-existing content and must still pass (the writer still
  consumes old pairs/lines). Update only the payload's provenance fields they set
  if those tests build a payload.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_canned_phrases/test_write.py -q`
Expected: the new/updated assertions FAIL (old `authored_by` verbatim rendering,
missing-field refusal absent).

- [ ] **Step 3: Implement the schema + rendering change**

In `writer.py`:
- Replace `"authored_by"` in `_PROVENANCE_FIELDS` (~81-87) with `"model"` and
  `"thinking_level"` (keep the comment-order intent; the two fields are not
  rendered as separate comment lines — only the combined Authored-By value is).
- Update `validate_payload` (~144-204) so the missing-field messages name
  `model` and `thinking_level` instead of `authored_by`.
- Rewrite `_provenance_comment` (~287-303) so the Authored-By line is built as
  `f"{_AUTHORED_BY_PREFIX} 🤖 OpenCode ({_marker_field(provenance['model'])}#{_marker_field(provenance['thinking_level'])}) using edcopilot-canned-phrases@{VERSION}"`.
  The Prompted-By line is unchanged. Use the skill's existing version constant
  for `2.0.0` (do not hardcode a second copy if one exists; check
  `edcph/__init__.py` / config for the version symbol and reuse it).
- Update the module docstring (~24-25, ~48) to describe the new schema.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv\Scripts\python.exe -m pytest tests/test_canned_phrases/ -q`
Expected: all edcph write tests PASS, including the consumption/back-compat ones.

- [ ] **Step 5: Update SKILL.md and commit**

Edit `skills/edcopilot-canned-phrases/SKILL.md` so the payload-schema guidance
tells the generating agent to supply `model` (full
`provider/model` id) and `thinking_level` (the tier's reasoning effort), and
shows the resulting Authored-By line. Then:

```bash
git add skills/edcopilot-canned-phrases/scripts/edcph/install/writer.py skills/edcopilot-canned-phrases/SKILL.md tests/test_canned_phrases/test_write.py
git commit -m "feat(edcph): render Authored-By from structured model+thinking_level"
```

(Commit trailer per repo convention: end the message with
`Co-authored-by: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b #<tier>) <noreply@opencode.ai>`
— the implementer uses its own tier's level.)

---

### Task 2: edcph inter-block blanks (exactly one, idempotent)

**Files:**
- Modify: `skills/edcopilot-canned-phrases/scripts/edcph/install/writer.py`
  (`_render_block` ~306-322, `_rebuild` ~339-405, `write_family` ~467-523,
  `_parse_family_file` ~660-665)
- Test: `tests/test_canned_phrases/test_write.py`

**Interfaces:**
- Consumes: Task 1's payload schema (unchanged by this task).
- Produces: the family file separates every two consecutive managed blocks with
  exactly one blank line; repeated write/push is byte-stable. The exact
  mechanism (emit in `_render_block`, or normalise boundaries in `_rebuild`/
  `write_family`) is the implementer's choice **provided** the invariant below
  holds and is tested.

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_canned_phrases/test_write.py`:

- `test_write_separates_managed_blocks_with_one_blank`: a payload with 3 managed
  blocks written into an empty family file yields exactly one blank line between
  consecutive blocks (assert the blank sits immediately above each block's
  `<!-- Prompted-By:` line, and there are no double blanks).
- `test_write_blank_emission_is_idempotent`: writing the same payload twice
  yields byte-identical output (`write_family` twice → equal bytes); also
  write→write→write on a file that **already** has the blanks stays stable.
- `test_write_normalises_missing_blanks`: a pre-existing family file whose
  managed blocks run together (no blanks) is rewritten with exactly one blank per
  boundary.
- `test_push_preserves_unmanaged_blanks_and_normalises_managed_boundaries`:
  drive the edcph **push** path (or `_rebuild` against a live-file-shaped input)
  where the live file already has a blank at some managed boundaries; after push,
  each managed boundary has exactly one blank (no doubling) and blanks in
  **unmanaged** content are preserved verbatim (RF#2).

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv\Scripts\python.exe -m pytest tests/test_canned_phrases/test_write.py -q -k blank`
Expected: FAIL (no blanks emitted / doubling / not idempotent).

- [ ] **Step 3: Implement idempotent blank emission**

The invariant to satisfy (from the spec): *the family file separates every two
consecutive managed blocks with exactly one blank line; write→push→write never
grows or shrinks the count; blanks in unmanaged content are preserved.*

Implementer's choice of mechanism, constrained:
- If emitting in `_render_block`/`write_family`: ensure the separator is added
  **between** blocks only (not after the last, not before the first unless the
  file shape requires it), and that re-parsing an already-correct file reproduces
  it byte-identically.
- If normalising in `_rebuild`: collapse runs of blanks at managed boundaries to
  exactly one while leaving unmanaged blanks untouched. Be careful: `_rebuild`
  currently preserves **all** blanks unconditionally (~384-386); the change must
  not regress RF#2 for unmanaged content.
- Verify against the real push path (the builder-check flag): confirm whether
  `_parse_family_file` attaches the boundary blank to the rendering and whether
  `_rebuild` then doubles it. If it does, the normalisation must run on the push
  side too. The test in Step 1 (`test_push_preserves_unmanaged_blanks…`) is the
  guard.

- [ ] **Step 4: Run the full edcph suite + the whole hermetic suite**

Run: `.venv\Scripts\python.exe -m pytest -q -m "not integration"`
Expected: PASS, with the blank-count baseline unchanged or deliberately updated
(if a test asserted "no blanks between blocks", update it to the new invariant
and note it in the commit).

- [ ] **Step 5: Commit**

```bash
git add skills/edcopilot-canned-phrases/scripts/edcph/install/writer.py tests/test_canned_phrases/test_write.py
git commit -m "feat(edcph): emit exactly one idempotent blank line between managed blocks"
```

---

## Handoff

After both tasks: the edcph family file shape is correct and the Authored-By
convention matches the spec. The edcg plan
(`2026-12-24-edcg-shape-and-release.md`) then aligns edcg, and the release plan
handles migration + squash. Run the **full** hermetic suite after the edcg plan
too — edcph and edcg share the live file, and the migration exercises both.