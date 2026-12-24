# Attribution comment format + inter-block blanks — design

Date: 2026-12-24
Status: approved by the human partner (chat, 2026-12-24)
Scope: both skills in this repository (`edcopilot-canned-phrases`,
`edcopilot-system-content`), a one-time migration of the companion context
repository `CMDR-Skyrunner42-EDCoPilot-Customization-Context` and of the live
runtime file, and a squash of the skills-repo history into one 2.0.0 release
commit.

## Intent and why

Two defects were observed in the generated content after the v2.0.0
generated-output work landed:

1. **Missing inter-block blanks.** The edcph family file
   `generated/EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt` has **zero**
   blank lines between its 363 managed blocks, while the live runtime file has
   ~392. The blocks run together wall-to-wall, which is hard to read and does
   not match what the user sees live. Root cause: the Task 8 extraction that
   produced the family file stripped the inter-block blanks on the (wrong)
   premise that "edcph RF#2 would duplicate them on push." That premise is
   false — `writer.py::_rebuild` *preserves* blank lines verbatim and never
   adds them, so the live file's blanks survive push regardless of the family
   file's shape. Stripping them from the authored source was unnecessary and
   made the source diverge from the deployed file.

2. **Wrong Authored-By attribution.** The two skills render the authoring
   agent inconsistently:
   - edcph renders whatever free-text `authored_by` string the agent put in
     the payload (currently
     `lmstudio/qwen/qwen4-35b-a3b #medium (Qwen4 35B A3B, deepimpl tier)`).
   - edcg renders a hardcoded single-line template
     `authored-by=🤖 {model} using edcopilot-system-content@{version}`.

   The user wants **one** attribution convention across both files.

## Decisions already made (by the human partner)

1. **Model string is the full provider/model id:** `lmstudio/qwen/qwen4-35b-a3b`
   (with the `qwen/` namespace), matching the `Co-authored-by:` commit-trailer
   convention — not the shortened `lmstudio/qwen4-35b-a3b`.

2. **System-Colonization.txt switches to the two-line pair shape** — the same
   `<!-- Prompted-By:` / `<!-- Authored-By:` shape NPC-Phrases.txt already
   uses — replacing its single-line `<!-- provenance: … -->` marker. The
   structured fields the single-line marker carried (`generator`, `version`,
   `system`, `timestamp`) are dropped from the rendered comment.

3. **Blank lines between NPC-phrase blocks are a permanent skill behaviour:**
   the edcph writer separates every managed block with exactly one blank line,
   made idempotent so repeated write/push never accumulates them.

4. **The Authored-By value is one convention for both skills:**

   ```
   <!-- Prompted-By: CMDR Skyrunner42
   <!-- Authored-By: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b#<LEVEL>) using <skill>@<version>
   ```

   where `<LEVEL>` is the **thinking level of whatever generated that block**
   (`#medium`, `#low`, `#xhigh`, …) and is **dynamic, not hardcoded** — the
   marker stays truthful as tiers/models change. `<skill>` is
   `edcopilot-canned-phrases` or `edcopilot-system-content`; `<version>` is
   the skill version (`2.0.0`).

5. **System-Colonization drops its `system=` field.** edcg `push` selection
   falls back to tag-name containment — which is **exactly what the live file
   already does today** (its markers carry no `system=`), so push behaviour is
   unchanged for the user's content.

6. **History (settled with the user 2026-12-24): squash scope is *only the
   2.0.0 work*, not the whole repo.** The skills repo has 21 commits: the
   v1.0.0/v1.1.0 history (already on `origin/main` at `10c79d6`, tagged
   `v1.0.0` and `v1.1.0`) plus the unpushed 2.0.0 work. We collapse **only
   the unpushed commits** (everything after `10c79d6`, i.e. the 11 generated-
   output commits plus this attribution round) into **one** 2.0.0 release
   commit sitting on top of `10c79d6`. Consequences: the push to origin is a
   normal **fast-forward** (no force), and the `v1.0.0`/`v1.1.0` tags stay
   intact (they live in the preserved v1.x history). The context repo's
   `skills-lock.json` re-pins to the new single-commit hash. (The user noted
   the work "should have happened on a branch or a worktree, not on main";
   this squash is the agreed remedy. Work continues on `main`.)

## The attribution convention

Both generated family files carry, directly above each managed block:

```
<!-- Prompted-By: CMDR Skyrunner42
<!-- Authored-By: 🤖 OpenCode (lmstudio/qwen/qwen4-35b-a3b#<LEVEL>) using <skill>@<version>
```

- Line 1 (`Prompted-By`) is the commander name (unchanged from today's
  edcph shape).
- Line 2 (`Authored-By`) value: `🤖 OpenCode (<model>#<level>) using
  <skill>@<version>`.
  - `<model>` = `lmstudio/qwen/qwen4-35b-a3b` (full id, decision 1).
  - `<level>` = the generating tier's thinking level, supplied by the
    generating agent (decision 4). It is **not** a fixed constant.
  - `<skill>` = the skill's own name; `<version>` = its version.

### How the value is constructed (builder's call, constrained)

Both skills must render the Authored-By value **uniformly** from structured
inputs rather than trusting free text:

- **edcph:** the writer currently renders `provenance["authored_by"]`
  verbatim (`writer.py::_provenance_comment`). Change the input contract so
  the agent supplies `model` and `thinking_level` (structured), and the skill
  builds `🤖 OpenCode (<model>#<level>) using edcopilot-canned-phrases@<version>`.
  The exact payload-schema shape (new fields vs. a normaliser) is the
  implementer's call, provided the rendered line matches the convention and
  the payload validation reflects it.
- **edcg:** `custom_file.py::write_content` builds the marker from its
  `model` parameter. Add a `thinking_level` input and render the Authored-By
  line to the same convention. edcg's marker becomes the two-line pair
  (decision 2), so the `<!-- provenance: … -->` single-line shape is no
  longer written by edcg.

**Backward compatibility (consumption, not production):** both skills'
`_is_provenance_comment_line` already recognise the two-line shape *and* the
legacy `<!-- provenance: … -->` shape, so previously-written content (live
file, older family files) is still consumed correctly. edcg's *selection*
regex `PROVENANCE_RE` (`^<!--\s*provenance:…-->`) will no longer match edcg's
own new markers — see the push-selection consequence below.

## Consequences for edcg push selection

`push.py::_select_renderings` picks target blocks by the marker's
`system=<slug>` field, falling back to tag-name containment
(`name_lower in stripped.lower()`) when the field is absent. After decision 2,
edcg writes no `system=` field, so **all** edcg push selection uses the
containment fallback.

This is acceptable and is **already the live behaviour** for the user's
content (the extracted family file's markers carry no `system=`). The
containment match is case-insensitive substring of the system name within the
tag line; the user's tags embed the system name (e.g.
`@StationChatter<~>Bleia Eohn OB-K b1-8<~>…`), so per-system selection still
resolves. The implementer must keep the containment path correct and must not
rely on `system=` for edcg any more.

## Consequences for edcg validation / rewrite

`rules/validation.py` matches `PROVENANCE_RE` (the single-line
`<!-- provenance: … -->` shape) in **four** places, per the builder check:
`parse_content` (~line 491, collects markers and attaches them to tags),
`_tag_block_range` (~1026, block-body extent), `rewrite_tag_lines` (~1066,
`first_authored`), and `validate_content` (~1258, extracts the latest
provenance block to validate). Once edcg no longer writes
`<!-- provenance: … -->`, **every one of these stops matching edcg's own new
two-line markers.** The implementer must teach edcg's region/marker detection
to recognise the two-line pair (mirroring edcph's dual-shape
`_is_provenance_comment_line`) so `rewrite-tag`, `validate-content`, and any
audit path keep working on the new shape — and must confirm which of the four
sites actually need the dual-shape recognition versus which can simply stop
relying on a marker that no longer exists. This is the largest blast radius of
the change and must be covered by tests.

**Dead config note (builder-check observation):** `rules/data/base.toml`
declares a `[provenance] pattern = '^<!--\s*provenance:…-->\s*$'` (line ~73)
that **no Python code reads** — `validation.py`, `push.py`, `custom_file.py`,
and `rewrite.py` all use the hardcoded `PROVENANCE_RE` in
`common/layout.py`. It is dead config describing the old shape. The implementer
should update or remove it alongside the shape change so it does not mislead
future readers; it blocks nothing.

## Inter-block blanks (edcph)

Invariant: **the edcph family file separates every two consecutive managed
blocks with exactly one blank line; this is idempotent** — running `write`
repeatedly, or write→push→write, never grows or shrinks the blank count.

- The blanks live in the **family file** (`NPC-Phrases.txt`), the authored
  source, so the source reads like the deployed file.
- Because `_rebuild` preserves blank lines verbatim and never adds them, the
  writer must *emit* the separator (not rely on preservation). The implementer
  must ensure the emission is idempotent against an existing file that already
  has (or lacks) the blanks — i.e. writing a payload whose blocks are already
  present yields the same bytes.
- The live file's pre-existing blanks are preserved by `_rebuild` as today;
  this change does not alter that behaviour, it only ensures the family file
  shape is correct and stable.

### Builder-check flag: live-file blank doubling (must be resolved during impl)

The builder check verified a mechanism that can **double** blanks in the live
file after the first post-migration push: `_parse_family_file` attaches every
blank inside a managed region to that region's rendering, and `_rebuild`
preserves the live file's own blanks unconditionally — so a boundary that
already had a blank in the live file can end up with two once the family
file's separator is also emitted. The live file's ~428 blanks are **not**
uniformly at block boundaries, so the doubling is real and user-visible if
left unaddressed.

**Required outcome:** after migration and any subsequent `edcph push`, the
live file has **exactly one blank line between consecutive managed NPC
blocks** (matching the family file), and this is stable under repeated
push (no unbounded growth). The implementer must verify the actual
`_parse_family_file`/`_rebuild` behaviour against a real push and, if blanks
double, normalise them at managed boundaries (one blank between consecutive
managed blocks) while still preserving blanks in unmanaged content (RF#2
must hold for unmanaged regions). Tests pinning the old blank behaviour may
need updating; the invariant above is the contract, not the current code.

## Migration (one-time, extraction-free where possible)

The user wants existing content migrated to the new convention in **both** the
context repo's family files **and** the live runtime file. This is a
targeted rewrite of attribution lines + (for NPC-Phrases) insertion of the
inter-block blanks — **not** a content regeneration.

- **NPC-Phrases.txt:** rewrite each block's `Authored-By` line to the new
  convention; insert one blank line between consecutive blocks.
- **System-Colonization.txt:** replace each single-line `<!-- provenance: … -->`
  marker with the two-line pair, the Authored-By line carrying the new
  convention.
- **Live file:** the same transformation, applied via the skills' own push
  path where possible so the change is exercised end-to-end; otherwise a
  documented one-time rewrite with a backup.
- `<LEVEL>` for migrated blocks reflects the tier that actually produced them
  where known (the NPC blocks are `#medium`/deepimpl); where the origin is
  unknown the builder must pick an honest value and record the rule.

The migration is a one-time task and, like the v2 extraction migration, is
**not part of the skills** — it is performed against the user's real repos.

## Release / history

- All skills-repo commits for this work collapse into **one** conventional
  2.0.0 release commit on `main` (single
  `Co-authored-by: 🤖 OpenCode (…) <noreply@opencode.ai>` trailer).
- The context repo's `skills-lock.json` re-pins to the final squashed hash.
- Nothing is pushed to origin; the user pushes.

## Goals / non-goals

**Goals:** one truthful attribution convention across both files; readable
inter-block blanks in NPC-Phrases.txt; edcg on the two-line shape; correct
push/validation/audit after the shape change; migrated context repo + live
file; single-commit 2.0.0 history.

**Non-goals:** changing EDCoPilot's parser; re-generating content; altering
the `generated/` layout; any new push to origin.

**Note on `Prompted-By` (settled 2026-12-24):** the value **is** normalised
to `CMDR Skyrunner42` in *both* files. NPC-Phrases.txt already carries
`CMDR Skyrunner42`; System-Colonization.txt currently carries `SKYRUNNER42`
(edcg renders it from `config.commander_name`). The two skills' *code* keeps
rendering whatever value it is given — the normalisation is an **input/config
change**, not a code change: the context repo's `commander_name` config (and
the edcph payload's `prompted_by`) must read `CMDR Skyrunner42`. The
migration sets this. This removes the cross-file inconsistency the builder
check flagged.

## Invariants that must not break

- The full hermetic test suite stays green (`.venv\Scripts\python.exe -m
  pytest -q -m "not integration"`), and `skills-ref validate skills/*` passes.
- edcph `push`/`write` and edcg `push` remain surgical: unmanaged content
  (header, user tokens, the sibling skill's blocks, blanks outside managed
  regions) is preserved verbatim.
- Legacy `<!-- provenance: … -->` markers are still *consumed* correctly by
  both skills (backward compatibility), even though edcg no longer *produces*
  them.
- No write to the real `C:\EDCoPilot` during tests (temp roots only).
- Version strings stay aligned at 2.0.0 across both skills.

## Left to the builder

- The exact edcph payload-schema change for `model`/`thinking_level`.
- How edcg's region detection (`_tag_block_range`, `rewrite_tag_lines`, and
  any audit/validate path) recognises the two-line shape.
- The precise idempotent blank-line emission in the edcph writer.
- Test coverage proving: uniform blanks + idempotence; edcg push still selects
  per-system via containment; validation/audit/rewrite-tag still work on the
  two-line shape; legacy markers still consume.