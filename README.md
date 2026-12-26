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

### edcopilot-space-chatter

Build and maintain EDCoPilot station space chatter for Elite Dangerous: interview the player for themes, lore, rules and quantities, generate conversations that make sense, validate them, run an independent review, write the generated family file, and push it into EDCoPilot's live `EDCoPilot.SpaceChatter.Custom.txt` (committing the changed live file in the git-backed runtime repository when the custom-files folder is a git repository, otherwise keeping a timestamped backup). The scripts are stdlib-only, like `edcopilot-canned-phrases` (push calls `git` via stdlib `subprocess` for the runtime-repo commit).

**Use when:**
- Create a station space chatter set for conversations at my stations
- Top up the station traffic chatter in my space chatter file
- Replace the shipped space chatter with my own conversations
- Review the generated station chatter themes and conversations

## Installation

Install the skills using:

```bash
npx skills add <your-github-owner>/edcopilot-customization-skills
```

> Note: The `<your-github-owner>` should be replaced with your actual GitHub username or organization name.

The CLI will ask which harness to enable (Claude Code, Cursor, Codex, OpenCode, Gemini CLI and others) and supports global vs project scope. For harnesses without skills-CLI support: copy the relevant `skills/<skill>/` folder into the harness's skills directory.

## Requirements

- Windows with EDCoPilot installed and run at least once
- Python 3.14 or later
- For `edcopilot-system-content` only: `pip install httpx gitpython` (the `edcopilot-canned-phrases` and `edcopilot-space-chatter` scripts are stdlib-only and need no third-party packages)
- Git with `user.name`/`user.email` configured
- A skills-compatible chat client

## Usage

Skills activate on relevant tasks.

**edcopilot-system-content** walks two main flows:

1. **New System Flow**: The six-phase interview process to create new colonisation systems
2. **Update Flow**: The seven-phase flow to update existing systems after play

Each workflow includes human gates: preview, review choice, restart, and listening. The agent asks for your decision at each gate.

**edcopilot-canned-phrases** walks a generation flow: scan your Elite Dangerous journals for fixed NPC phrases, generate themed overrides to a target total per phrase, validate, write the generated family file, and push it into EDCoPilot's custom file with backup.

**edcopilot-space-chatter** walks an authoring flow: interview for themes, lore, rules and quantities, preview samples, generate and validate station conversations, run an independent review, write the generated family file, and push it whole into EDCoPilot's `EDCoPilot.SpaceChatter.Custom.txt`, committing the changed live file in the git-backed runtime repository when applicable and otherwise keeping a timestamped backup.

All three skills author into the context repository they run in: the design sources live under `context/` and the deployable family files under `generated/`. The speech-extension skills write under `generated/EdCoPilot.SpeechExtensions.Custom/` and the space-chatter skill under `generated/EDCoPilot.SpaceChatter.Custom/`. EDCoPilot's live custom files change only via an explicit `push` (surgical for speech extensions; whole-file replace for space chatter, committed in the git-backed runtime repository or backed up otherwise) or a documented manual copy. Each skill's `generated/README.md` documents the layout and the manual-copy option.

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
│   └── edcopilot-space-chatter/             # Third skill folder
│       ├── SKILL.md                         # Skill main documentation
│       ├── references/                      # Detailed reference materials
│       ├── assets/                          # Supporting files
│       └── scripts/                         # Python implementation
└── CONTRIBUTING.md                          # Development guidelines
```

## License

GPL-3.0