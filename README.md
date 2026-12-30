# EDCoPilot Customization Skills

A collection of Agent Skills for authoring and updating EDCoPilot speech content.

## Available skills

### edcopilot-system-content

Author and update EDCoPilot speech content for colonisation systems: greetings, chatter, broadcasts, station facts. 

**Use when:**
- Create speech content for my new colonisation system <name>
- Update the station dialogue after the station finished construction  
- The broadcast mix for my system feels wrong — review and rewrite it
- Add a new station that just became landable

### edcopilot-canned-phrases

Generate canned NPC phrase overrides for EDCoPilot speech extensions: scan the game journal for new fixed NPC phrases, generate overrides with variety, validate them, write the generated family file, and push it into EDCoPilot's live custom file with backup.

**Use when:**
- Generate canned NPC phrase overrides for my speech extensions
- Scan the journal for new fixed NPC phrases I have no override for
- Top phrase families up to a per-family target count so they stop repeating

### edcopilot-space-station-chatter

Build and maintain EDCoPilot station speech content for Elite Dangerous across two families: station space chatter conversations for `EDCoPilot.SpaceChatter.Custom.txt`, and SpeechExtensions station events (station chatter events, station social chatter events, construction chatter events) in the shared `EDCoPilot.SpeechExtensions.Custom.txt`. Interview the player for themes, lore, rules and quantities, generate content that makes sense, validate it, run an independent review, write the generated family file, and push it into the live custom file (whole-file for space chatter, surgical merge for station events; committing the changed live file in the git-backed runtime repository when the custom-files folder is a git repository, otherwise keeping a timestamped backup). The scripts are stdlib-only, like `edcopilot-canned-phrases` (push calls `git` via stdlib `subprocess` for the runtime-repo commit).

**Use when:**
- Create a station space chatter set for conversations at my stations
- Top up the station traffic chatter in my space chatter file
- Rewrite my station space chatter set from updated themes or rules
- Review the generated station chatter themes and conversations
- Add or update station chatter events, station social chatter events or construction chatter events in my speech extension file
- Top up or review the generated station events in my speech extension file

### edcopilot-fleet-carrier-chatter

Build and maintain EDCoPilot fleet carrier speech content for Elite Dangerous: the 43 fleet-carrier-events tags in the shared `EDCoPilot.SpeechExtensions.Custom.txt` (owner events, the VIP, Wingman, Squadron, Faction and Standard visitor tiers, and own-carrier social-space chatter). Interview the player for themes, plots, lore, tone and rules, choose a top-up or full rewrite and supplement or the global REPLACE option, preview samples per major tag, theme and plot, generate content that makes sense, validate it, run an independent review, write the generated family file (`Fleet-Carrier-Events.txt`), and push it surgically into the live custom file (committing the changed live file in the git-backed runtime repository when the custom-files folder is a git repository, otherwise keeping a timestamped backup). The scripts are stdlib-only, like `edcopilot-canned-phrases` and `edcopilot-space-station-chatter`.

**Use when:**
- Create a fleet carrier speech set for my carrier's events
- Define themes, plots and lore for my fleet carrier chatter
- Write visitor tier greetings for VIP, Wingman, Squadron, Faction and Standard pilots
- Remove plots from my fleet carrier chatter plan
- Review or top up the generated fleet carrier chatter
- Push the fleet carrier chatter into my speech extension file

### edcopilot-copilot-events

Build and maintain EDCoPilot copilot events for Elite Dangerous: the 333 Edie-spoken tags in the shared `EDCoPilot.SpeechExtensions.Custom.txt` (209 unique wiki tags across the 21 remaining phrase groups, 35 master-only Edie tags and 90 `@Event<SampleName>` user-sample tags). Define a ship AI personality as one profile rules file under `context/copilot-events/profiles/<slug>.json` with an active-profile pointer, plan a 21-filter mix, run the filter and silence report, interview for themes, tone and lore, generate content that makes sense, validate it, run an independent review, write the generated per-profile family file `Copilot-Events-<profile>.txt`, and push it surgically into the live custom file (replacing this skill's attributed blocks in place, removing owned target-0 blocks so a profile swap replaces the previous personality's blocks, and preserving every other line; committing the changed live file in the git-backed runtime repository when the custom-files folder is a git repository, otherwise keeping a timestamped backup). The scripts are stdlib-only, like `edcopilot-canned-phrases`, `edcopilot-space-station-chatter` and `edcopilot-fleet-carrier-chatter`.

**Use when:**
- Create a ship AI personality for my Edie
- Write copilot event phrases for my ship AI
- Run a filter and silence report on my copilot events
- Swap copilot event personalities
- Top up, review or push my copilot events

## Installation

Install the skills using:

```bash
npx skills add itewk/edcopilot-customization-skills
```

> For a fork, use its GitHub owner instead of `itewk`.

The CLI will ask which harness to enable (Claude Code, Cursor, Codex, OpenCode, Gemini CLI and others) and supports global vs project scope. For harnesses without skills-CLI support: copy the relevant `skills/<skill>/` folder into the harness's skills directory.

## Requirements

- Windows with EDCoPilot installed and run at least once
- Python 3.14 or later
- For `edcopilot-system-content` only: `pip install httpx gitpython` (the `edcopilot-canned-phrases`, `edcopilot-space-station-chatter`, `edcopilot-fleet-carrier-chatter` and `edcopilot-copilot-events` scripts are stdlib-only and need no third-party packages; push calls `git` via stdlib `subprocess` for the runtime-repo commit)
- Each speech-extension skill ships a stamped byte-identical copy of `edcshared` in `scripts/edcshared/`, so skills remain self-contained with no install step; `edcopilot-system-content`'s `edcg` is unchanged and not stamped
- Git with `user.name`/`user.email` configured
- A skills-compatible chat client

## Usage

Skills activate on relevant tasks.

**edcopilot-system-content** walks two main flows:

1. **New System Flow**: The six-phase interview process to create new colonisation systems
2. **Update Flow**: The seven-phase flow to update existing systems after play

Each workflow includes human gates: preview, review choice, restart, and listening. The agent asks for your decision at each gate.

**edcopilot-canned-phrases** walks a generation flow: scan your Elite Dangerous journals for fixed NPC phrases, generate themed overrides to a target total per phrase, validate, write the generated family file, and push it into EDCoPilot's custom file with backup.

**edcopilot-space-station-chatter** walks an authoring flow for two families: station space chatter conversations and SpeechExtensions station events (station chatter, station social chatter, construction chatter). It interviews for themes, lore, rules and quantities, previews samples per theme or major tag, generates and validates the content, runs an independent review, writes the generated family file, and pushes it into the live custom file — whole-file into `EDCoPilot.SpaceChatter.Custom.txt`, or surgically into the shared `EDCoPilot.SpeechExtensions.Custom.txt` — committing the changed live file in the git-backed runtime repository when applicable and otherwise keeping a timestamped backup.

**edcopilot-fleet-carrier-chatter** walks an authoring flow for the fleet-carrier-events family: 43 voice-led fleet-carrier tags covering owner events, the visitor tiers (VIP, Wingman, Squadron, Faction and Standard) and own-carrier social-space chatter. It interviews for themes, plots, lore, tone and rules, previews samples per major tag, theme and plot, generates and validates the content, runs an independent review, writes the generated family file `Fleet-Carrier-Events.txt`, and pushes it surgically into the shared `EDCoPilot.SpeechExtensions.Custom.txt` — committing the changed live file in the git-backed runtime repository when applicable and otherwise keeping a timestamped backup.

**edcopilot-copilot-events** walks an authoring flow for the copilot-events family: the 333 Edie-spoken tags in the shared `EDCoPilot.SpeechExtensions.Custom.txt`, one personality profile at a time (`context/copilot-events/profiles/<slug>.json`, with `active.txt` naming the active profile). It interviews for personality, update mode, themes, tone, lore, filter mix and per-tag targets, previews samples per major tag, theme and planned filter, generates and validates the content, runs the filter and silence report, runs an independent review, writes the generated per-profile family file `Copilot-Events-<profile>.txt`, and pushes it surgically into the shared `EDCoPilot.SpeechExtensions.Custom.txt` — replacing this skill's attributed blocks in place and removing owned blocks a profile swap no longer covers, committing the changed live file in the git-backed runtime repository when applicable and otherwise keeping a timestamped backup.

All five skills author into the context repository they run in: the design sources live under `context/` and the deployable family files under `generated/`. The speech-extension families write under `generated/EdCoPilot.SpeechExtensions.Custom/` (including the station-events, fleet-carrier-events and per-profile copilot-events families) and the space-chatter family under `generated/EDCoPilot.SpaceChatter.Custom/`. EDCoPilot's live custom files change only via an explicit `push` (surgical for speech extensions, including station events, fleet carrier events and copilot events; whole-file replace for space chatter, committed in the git-backed runtime repository or backed up otherwise) or a documented manual copy. Each skill's `generated/README.md` documents the layout and the manual-copy option.

Refer to each skill's `SKILL.md` as the full agent-facing documentation.

## Skill structure

```
.
├── skills/
│   ├── edcopilot-system-content/            # Main skill folder
│   │   ├── SKILL.md                         # Skill main documentation
│   │   ├── references/                      # Detailed reference materials
│   │   ├── assets/                          # Supporting files
│   │   └── scripts/                         # Python implementation
│   ├── edcopilot-canned-phrases/            # Second skill folder
│   │   ├── SKILL.md                         # Skill main documentation
│   │   ├── references/                      # Detailed reference materials
│   │   ├── assets/                          # Supporting files
│   │   └── scripts/                         # Python implementation
│   ├── edcopilot-space-station-chatter/     # Third skill folder
│   │   ├── SKILL.md                         # Skill main documentation
│   │   ├── references/                      # Detailed reference materials
│   │   ├── assets/                          # Supporting files
│   │   └── scripts/                         # Python implementation
│   ├── edcopilot-fleet-carrier-chatter/     # Fourth skill folder
│   │   ├── SKILL.md                         # Skill main documentation
│   │   ├── references/                      # Detailed reference materials
│   │   ├── assets/                          # Supporting files
│   │   └── scripts/                         # Python implementation
│   └── edcopilot-copilot-events/            # Fifth skill folder
│       ├── SKILL.md                         # Skill main documentation
│       ├── references/                      # Detailed reference materials
│       ├── assets/                          # Supporting files
│       └── scripts/                         # Python implementation
├── shared/
│   └── edcshared/                           # Canonical shared stdlib-only helpers
├── tools/
│   └── stamp_shared.py                      # Stamps edcshared into each skill
└── CONTRIBUTING.md                          # Development guidelines
```

## License

GPL-3.0