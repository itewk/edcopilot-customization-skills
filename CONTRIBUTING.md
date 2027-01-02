# Contributing

This file is for people changing the package's rules, validation, tests or
dossier templates. For using the tool, read [`README.md`](README.md) and
the skill documentation.

## Running the tests

```powershell
# Full test suite (from repository root)
python -m pytest tests/ -q
```

The 10 integration tests are part of the full suite and skip unless their
environment variables are set (see Test Constraints below).

```powershell
# Hermetic subset (no network, no real EDCoPilot folders)
python -m pytest -q -m "not integration"
```

### Test Constraints

- No network access; no real EDCoPilot folders may be read or written.
- Use `tmp_path` fixture for temporary directories.
- Use the fixtures provided in `tests/fixtures/`.
- Integration tests require the test-only `INARA_API_KEY` environment variable
  (not `EDCG_INARA_API_KEY`); they skip when it is not set. The facts-layer
  network tests also use `EDCG_TEST_SYSTEM` (and `EDCG_TEST_STATION` for the
  Inara station lookup) and skip when those are not set.
- Unit tests must stay offline and must not read or write the developer's real
  content roots.
python -m pytest -q -m "not integration"
```

CI runs the hermetic subset and validates all skills:

```powershell
python -m pytest -q -m "not integration"
skills-ref validate skills/*
```

## Modifying a skill

Each installed skill folder is completely self-contained. The four
speech-extension skills' shared helpers live canonically in `shared/edcshared/`
and are stamped into `skills/<skill>/scripts/edcshared/` with
`python tools/stamp_shared.py` (never edit a stamped copy;
`tests/test_shared/test_stamp_drift.py` enforces byte-identity). The structure
follows:
- `SKILL.md` - Main documentation (agent-facing)
- `references/` - Detailed materials  
- `assets/` - Supporting files
- `scripts/` - Implementation code

Rules that guard changes:
- `SKILL.md` should be under 500 lines
- No `assets` references under `scripts/`
- Hermetic tests only (no network, no real EDCoPilot folders)
- `skills-ref validate` is run automatically
- After changing `shared/edcshared/`, run `python tools/stamp_shared.py` and
  commit the stamped copies.
- Shared code under `shared/edcshared/` must not reference `assets` or count
  parent directories (`parents[...]`).

Run the suite before opening a PR.

## Adding a new skill

To add a new skill to this repository:

1. Create a new folder under `skills/` with the same structure as existing skills
2. Include `SKILL.md`, `references/`, `assets/`, and `scripts/` folders
3. The `scripts/` directory should contain Python code implementing the skill's functionality
4. Run `skills-ref validate skills/<skill-name>` to ensure the new skill is valid
5. The tool-wide rules in the skill's `scripts/edcg/rules/data/base.toml` define the rules for all systems

### Generated-output rule (v2 layout)

Every skill authors into the content repository it runs in, never directly into
EDCoPilot's live file. The content root's layout is fixed:

```
<content root>/
├── context/
│   ├── systems/        edcg: dossiers, per-system rules, all.rules.toml
│   ├── npc-phrases/    edcph: edcopilot-canned-phrases.rules.json
│   ├── space-chatter/  edcsc: edcopilot-space-chatter.rules.json,
│   │                   edcopilot-space-chatter.manifest.json
│   ├── station-events/ edcsc: edcopilot-space-station-chatter.events.rules.json
│   ├── fleet-carrier-events/ edcfc: edcopilot-fleet-carrier-chatter.rules.json
│   └── copilot-events/ edcpe: profiles/<slug>.json (one rules file per
│                       personality profile) and active.txt (active-profile
│                       pointer)
└── generated/
    ├── README.md       skill-written: layout, family→destination map,
    │                   manual-copy and push instructions
    ├── EdCoPilot.SpeechExtensions.Custom/
    │   ├── NPC-Phrases.txt         edcph managed blocks
    │   ├── System-Colonization.txt edcg authored blocks
    │   ├── Station-Events.txt      edcsc station-events blocks
    │   ├── Fleet-Carrier-Events.txt edcfc fleet-carrier-events blocks
    │   └── Copilot-Events-<profile>.txt edcpe copilot-events blocks
    └── EDCoPilot.SpaceChatter.Custom/
        └── Station-Chatter.txt     edcsc space-chatter conversations
```

The rules a new skill must follow:

- **New family = new file** under `generated/<destination>/`. The destination
  folder's name *is* the live file's basename, so the family-to-destination
  mapping stays structural. Never name a generated file
  `EDCoPilot.SpeechExtensions.Custom.txt` (that is the live file's name, not a
  family file's).
- **New destination = new folder** under `generated/`, named after the live
  file it deploys into.
- The live custom file changes only via an explicit `push` (surgical merge
  for the speech-extension families — edcg, edcph, the edcsc station-events
  family, the edcfc fleet-carrier-events family and the edcpe copilot-events
  family; whole-file replace for the edcsc space-chatter family; backup or a
  runtime-repository commit first) or a documented manual copy. Authoring
  commands write the generated family file, never the live file. The five
  speech-extension family files (`NPC-Phrases.txt`,
  `System-Colonization.txt`, `Station-Events.txt`,
  `Fleet-Carrier-Events.txt`, `Copilot-Events-<profile>.txt`) feed the same
  `EDCoPilot.SpeechExtensions.Custom.txt`.
- Ship the `generated/README.md` template in `assets/` so every skill writes a
  byte-identical copy into the content root (the mapping stays the same whoever
  wrote it last).

## Commit Conventions

- Use conventional commit subjects (e.g., `feat: add new rule`, `docs: update README`)
- End the commit message with exactly one attribution trailer, in the final
  paragraph separated from the body by one blank line:

  ```
  Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>
  ```

  The parenthesised value names the tool's contributing model(s), using the
  provider/model id actually in use for the session, for example:

  ```
  Co-authored-by: 🤖 OpenCode (provider/model) <noreply@opencode.ai>
  ```

  There is no separate `Models:` trailer — model and role attribution live
  inside that value. Never add the trailer twice if the message already
  carries one.
- Live fixtures require `EDCP_TEST_LIVE_ROOT` (live content repo, read-only),
  `EDCP_TEST_EDCOPILOT_ROOT` (runtime custom file), and companion template sibling path.