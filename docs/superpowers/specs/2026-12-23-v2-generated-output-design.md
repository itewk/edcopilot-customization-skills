# v2.0.0 — Generated-output separation design

Date: 2026-12-23
Status: draft for review
Scope: both skills in this repository (`edcopilot-system-content`,
`edcopilot-canned-phrases`) and a one-time migration of the companion
context repository `CMDR-Skyrunner42-EDCoPilot-Customization-Context`.

## Intent and why

Today both skills author directly into EDCoPilot's live
`<EDCoPilot root>\User custom files\EDCoPilot.SpeechExtensions.Custom.txt`.
That live file is a merge of several sources (EDCoPilot's own header, user
tokens, canned-phrase blocks, system-content blocks), so:

- content from different skills cannot be shared or reviewed separately;
- a context repo cannot be handed to someone else as a ready-to-deploy
  bundle — they would have to re-run the generation workflow;
- the live file is both the authored source and the deployed artifact.

v2.0.0 separates **authored sources** (the context repo the skills run in)
from **deployed artifacts** (`generated/` in that repo) from the **live
runtime file** (in EDCoPilot's folder). The skills write only into the
context repo; an explicit, reviewed step copies `generated/` content into
the live file. Anyone can then copy a whole context repo — or just parts of
`generated/` — into their own EDCoPilot setup.

## Decisions already made (by the human partner)

1. **`generated/` layout is nested (option B):** the folder name *is* the
   destination file's basename; each content family is one file inside it:

   ```
   generated/
     README.md                              (skill-written)
     EdCoPilot.SpeechExtensions.Custom/
       NPC-Phrases.txt                        (edcph family)
       System-Colonization.txt                  (edcg family)
   ```

   Future skills add a file here (same destination) or a new folder
   (different destination file). The mapping stays structural, never a
   naming convention inside one flat folder.

2. **Deployment mechanism is both:** each skill gains a `push` command
   (surgical merge into the live file, backup first, EDCoPilot closed),
   and a skill-written `generated/README.md` documents manual copy-paste
   for people who prefer it or lack the tooling. Push is invoked at the
   review gate — never automatically.

3. **The context repo is migrated by extraction, not regeneration.** The
   one-time migration pulls the existing content out of the live
   `C:\EDCoPilot\User custom files` folder and splits it into the family
   files. No content is re-generated, no interview is re-run. The
   migration is a one-time manual task and is **not part of the skills**.

4. **edcg's `push` is per-system.** `edcg.py push --system <name>`
   deploys only that system's blocks; nothing goes live until its own
   system's review gate has run. edcph's `push` stays family-scoped
   (whole family), matching its whole-run unit of work.

## Target context-repository layout

```
<content root>/                          (the repo the skills run in)
├── edcopilot-customization-generator.toml   machine config, gitignored
├── skills-lock.json                         pinned skill dependencies
├── README.md                                  human-authored repo overview
├── context/
│   ├── systems/      edcg: dossiers, per-system rules, all.rules.toml
│   └── npc-phrases/  edcph: edcopilot-canned-phrases.rules.json
└── generated/
    ├── README.md     skill-written: layout, family→destination map,
    │                 manual-copy and push instructions
    └── EdCoPilot.SpeechExtensions.Custom/
        ├── NPC-Phrases.txt        edcph managed blocks
        └── System-Colonization.txt edcg authored blocks
```

`generated/` and `context/` are tracked in git — they are the shareable
source of truth. The machine-specific config file stays gitignored as
today.

## Behaviour changes per skill

### edcopilot-system-content (edcg)

| Area | v1 | v2 |
|---|---|---|
| definitions dir | `<root>/systems/` | `<root>/context/systems/` |
| `write-content` | appends to the **live** custom file, commits the runtime repo | appends to `generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt`, commits the **content** repo (subject unchanged: `edcg: content <system>`) |
| `get-content`, `rewrite-tag` | read/write the live file | read/write the generated family file |
| `push` (new) | — | `push --system <name>` deploys **that system's** blocks into the live custom file (surgical, system-scoped), backs the live file up first, commits the runtime repo (`edcg: deploy <system>`) when it is a git repo |
| `markdb add/remove`, `check-logs` | live file / EDCoPilot logs | unchanged — markers and logs live with the runtime file |
| `init` | writes config + `systems/` | writes config + `context/systems/` + `generated/` + `generated/README.md` |
| `doctor`, `status`, `audit`, `branches` | — | report the new layout; see "Old layout" below |

System attribution for per-system push: edcg's provenance marker gains a
`system=<slug>` field. `PROVENANCE_RE` matches the format, not the
version or field set, so markers from older builds still parse; the new
field is additive. `status` derives its content line from the generated
family file (the authored source of truth) and its marker line from the
live file — the deliberate split: authored state lives in the content
repo, deployment state in the runtime file. The resume-rule wording in
`SKILL.md` changes accordingly ("the generated file shows what is
written, the custom file shows what is deployed").

The provenance marker format is unchanged (`PROVENANCE_RE` matches the
format, not the version), so markers from older builds still parse. The
marker's `version=` field will simply read `2.0.0` on new writes.

### edcopilot-canned-phrases (edcph)

| Area | v1 | v2 |
|---|---|---|
| rules file | `<root>/phrases/edcopilot-canned-phrases.rules.json` | `<root>/context/npc-phrases/edcopilot-canned-phrases.rules.json` |
| generated content | `install` writes payload blocks straight into the **live** file | `write` renders the payload into `generated/EdCoPilot.SpeechExtensions.Custom/NPC-Phrases.txt` (surgical managed-block replacement, reusing the existing writer); `push` deploys that family file into the live file (surgical merge, backup first) |
| `validate` | checks the live custom file | checks the generated family file (structure, counts, tokens); post-push live checking stays available through the same command with a target flag or by pointing it at the live file — builder's choice, see below |
| `install` | payload → live file | **removed** (breaking; 2.0.0). Its surgical-replacement engine is reused by `write`/`push`, not deleted |
| `scan`, `rules`, `doctor`, `version` | — | unchanged behaviour; `doctor` reports the new layout |

Backups: `push` copies the previous live file to the state dir's
`backups/` folder before writing, for both skills (edcph already does
this on install; edcg gains it). State dir resolution is unchanged
(`EDCPH_STATE_DIR`, default beside the live file) — backups are
machine-local, never committed to the context repo.

Committing edcph's generated file: edcph stays stdlib-only and never
shells out to git; its `NPC-Phrases.txt` is committed by the agent as an
explicit workflow step in `SKILL.md` (conventional subject, attribution
trailer). This matches how the context repo's tracked phrases snapshot
was committed in v1, and keeps edcph's no-git guarantee intact. edcg's
scripts keep committing their own family via GitPython.

### Push semantics

Push is surgical: it replaces exactly the target region in the live file
and preserves every other line verbatim (EDCoPilot's header, user-defined
tokens, the sibling skill's blocks). This reuses and generalises the
managed-block replacement that edcph's writer already implements.
Requirements: EDCoPilot closed; the previous live file is backed up first;
exit codes follow the existing conventions (0 success, 1 refusal/findings,
2 usage).

- **edcph `push`** is family-scoped: it deploys the whole
  `NPC-Phrases.txt` family — edcph's unit of work is the whole run, and
  v1 `install` had whole-payload semantics.
- **edcg `push --system <name>`** is system-scoped: it deploys only that
  system's blocks, matched by the `system=<slug>` provenance field (older
  live blocks without the field are matched by tag name). Per-system push
  preserves the review guarantee: a system's content goes live only after
  its own gate has run, even if an earlier cycle was left at "review
  first".

Order between the two skills' pushes does not matter — each touches only
its own region.

### Old layout detection

A v2 skill run against a content root that still has the v1 layout
(top-level `systems/` or `phrases/`) refuses with a clear migration hint
pointing at the one-time migration steps. No automatic migration: the
human partner explicitly wants the migration to be a one-time manual act,
and no other users exist yet.

## `generated/README.md`

Skill-written, refreshed on every write to `generated/` (idempotent —
identical content each time). Both skills ship the same template so
last-writer-wins is harmless. It tells a newcomer:

- what this repo is and the `context/` vs `generated/` split;
- the family → destination-file map (folder name = destination basename;
  `NPC-Phrases.txt` and `System-Colonization.txt` both feed
  `EDCoPilot.SpeechExtensions.Custom.txt`);
- how to deploy: run the owning skill's `push` (preferred), or copy
  manually — family files hold self-contained managed blocks (attribution
  comments + tag + lines); appending them to your live custom file is
  what push does surgically;
- that the live file may also contain EDCoPilot's header and user-defined
  tokens, which push preserves and which are not part of any family file.

## One-time migration of CMDR-Skyrunner42-EDCoPilot-Customization-Context

Manual, outside the skills, extraction-based:

1. `git mv phrases context/npc-phrases` (the rules JSON moves with it).
   The tracked 591 KB snapshot
   `phrases/EDCoPilot.SpeechExtensions.Custom.txt` is **not** moved as-is:
   it is the extraction source alongside the live file.
2. `git mv systems context/systems`.
3. Extract from the live
   `C:\EDCoPilot\User custom files\EDCoPilot.SpeechExtensions.Custom.txt`
   (the authoritative runtime content) into
   `generated/EdCoPilot.SpeechExtensions.Custom/`:
   - edcph-managed blocks (attribution-comment runs + their `@Associate`
     regions) → `NPC-Phrases.txt`;
   - edcg blocks (each opened by a
     `<!-- provenance: generator=edcopilot_customization_generator …`
     comment) → `System-Colonization.txt`;
   - everything else (EDCoPilot header, user-defined tokens such as
     `@RandomShipName`, unmanaged tags) stays only in the live file —
     push preserves it there. Backlog item 26 confirms generated content
     uses only the 18 wiki-global tokens, so the family files are
     token-self-contained; no token definitions need to travel with them.
4. Create `generated/README.md` (hand-write from the skill template, or
   let the first v2 skill run write it).
5. Re-pin `skills-lock.json` to the v2.0.0 commit; add the
   `edcopilot-canned-phrases` skill to the lock as well (the repo
   depends on both).
6. Update the repo's human-authored `README.md` to describe the new
   layout and workflow.
7. Verify: `edcg.py doctor` / `audit`, `edcph.py doctor` pass against the
   migrated repo; an EDCoPilot restart still loads the live file.

The throwaway extraction script is not committed (or, if kept for
provenance, lives under the context repo's `docs/`, not in the skills
repo).

## Version 2.0.0

Version strings to align (the alignment test enforces this): both
`SKILL.md` frontmatter `metadata.version`, both `__init__.py`
`__version__`, `edcg.content.custom_file.VERSION`, and
`tests/test_version_alignment.py`'s assertion. Conventional-commit
subjects and the attribution trailer follow the repo's existing
conventions.

## Tests and docs

- Hermetic tests only (no network, no real EDCoPilot folders; `tmp_path`
  fixtures), per CONTRIBUTING.md. New/updated coverage: layout resolution
  (`context/systems`, `context/npc-phrases`), generated family paths,
  `write`/`push` commands, push surgical-merge semantics (family region
  replaced, non-managed lines preserved), backup creation, old-layout
  refusal, README template idempotence, version alignment at 2.0.0.
- Existing tests that assert v1 paths/behaviour are updated, not deleted.
- Doc sweep: both `SKILL.md` files (process steps, command tables,
  commit conventions), `references/workflow.md`,
  `references/workflow-details.md`, `references/format.md`, the skills
  repo `README.md`, `CONTRIBUTING.md` (adding-a-new-skill section gains
  the generated-family rule), `docs/backlog.md`.
- `skills-ref validate skills/*` passes; CI green.

## Goals

- Skills write only into the repo they run in; the live file changes only
  via an explicit, reviewed push (or documented manual copy).
- `generated/` is a shareable, deployable bundle: copy the whole repo or
  individual family files into another person's setup.
- Families stay separated even though they deploy into the same live file.
- One-time migration of the existing context repo by extraction.
- Version 2.0.0 across every version string.

## Non-goals

- No automatic migration of v1 layout inside the skills (refuse + hint).
- No regeneration or re-interview of existing content.
- No changes to EDCoPilot's runtime semantics: markers, master file
  (read-only), journal scanning, `@Associate` replacement.
- No new third-party dependencies; edcph stays stdlib-only.
- No environment-variable renames (`EDCG_*`/`EDCPH_*` chains stay).

## Anti-goals (what would make this a failure)

- Push silently dropping non-managed live content (header, tokens, the
  sibling family).
- Generated file names that collide with, or masquerade as, EDCoPilot's
  own file names inside `generated/`.
- The skills writing to the live folder anywhere other than `push` (and
  the edcph backup path, which is beside the live file).
- A migration step that re-runs generation instead of extracting.

## Constraints

- Windows, Python 3.14+, httpx/GitPython for edcg only.
- SKILL.md under 500 lines; no `assets` references under `scripts/`.
- Hermetic test suite; CI runs it plus `skills-ref validate`.
- Commit conventions: conventional subjects, exactly one
  `Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>`
  trailer.

## Calls made by the harness agent (my decisions, not the partner's)

- `generated/` and `context/` are git-tracked; backups stay machine-local.
- edcph command names: `write` (payload → generated family file) and
  `push` (generated → live); `install` is removed in 2.0.0.
- edcg keeps `write-content` (retargeted to the generated file) and gains
  `push --system`; `get-content`/`rewrite-tag` follow the retarget.
- Push is a surgical merge for both skills, reusing edcph's managed-block
  replacement engine, generalised to edcg's per-system blocks (matched by
  the new `system=` provenance field; tag-name fallback for older live
  content). edcph push is family-scoped; edcg push is system-scoped (the
  partner's decision).
- `edcg status`/`audit`: the content line derives from the generated
  family file (authored source of truth); the marker line derives from
  the live file. The resume-rule wording follows.
- edcph's generated file is committed by the agent as a SKILL.md workflow
  step; edcph stays stdlib-only and never shells out to git.
- Old-layout detection refuses with a hint; no auto-migration.
- The migration adds edcph to `skills-lock.json` (the repo depends on both
  skills).
- Work happens on `main` of the skills repo (the partner can branch or
  not; history stays linear as today).

## Left to the builder (plan phase)

- Exact managed-region classification for the one-off splitter (edcph
  attribution-comment runs + `@Associate` regions; edcg provenance-marker
  blocks) — the splitter is throwaway, its rules live in the migration
  task, not in the skills.
- Whether `edcph.py validate` gains a target flag for post-push live
  checking, or simply validates the generated file.
- Test-file-by-test-file updates; CI job adjustments if any.
- Wording of `generated/README.md` template and the SKILL.md process
  steps.
